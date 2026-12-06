;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Data-driven loader for graphics/tiles.rc matching Tiles.java and TileSpec.java.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Minimal Java .properties reader (UTF-8, comments, continuations, escapes)
;;; ============================================================================

(defun %whitespace-char-p (ch)
  (or (char= ch #\Space)
      (char= ch #\Tab)
      (char= ch #\Return)
      (char= ch #\Newline)
      (char= ch #\Page)))

(defun %unescape-properties-string (str)
  "Processes Java .properties escape sequences (\\n, \\t, \\r, \\f, \\uXXXX, \\x)."
  (with-output-to-string (out)
    (let ((len (length str))
          (i 0))
      (loop while (< i len) do
        (let ((c (char str i)))
          (if (and (char= c #\\) (< (1+ i) len))
              (let ((next (char str (1+ i))))
                (incf i 2)
                (case next
                  (#\n (write-char #\Newline out))
                  (#\r (write-char #\Return out))
                  (#\t (write-char #\Tab out))
                  (#\f (write-char #\Page out))
                  (#\u
                   (if (<= (+ i 4) len)
                       (let ((code (parse-integer str :start i :end (+ i 4) :radix 16)))
                         (write-char (code-char code) out)
                         (incf i 4))
                       (write-char #\u out)))
                  (otherwise (write-char next out))))
              (progn
                (write-char c out)
                (incf i))))))))

(defun %trailing-backslashes-odd-p (line)
  (let ((count 0))
    (loop for i from (1- (length line)) downto 0
          while (char= (char line i) #\\)
          do (incf count))
    (oddp count)))

(defun read-properties-file (pathname)
  "Reads a Java .properties file (UTF-8) and returns an EQUAL hash-table of key -> value."
  (let ((table (make-hash-table :test #'equal)))
    (with-open-file (in pathname :direction :input :external-format :utf-8)
      (loop for raw-line = (read-line in nil nil)
            while raw-line do
              (let* ((line (string-right-trim '(#\Return) raw-line))
                     (trimmed (string-left-trim '(#\Space #\Tab #\Page) line)))
                (unless (or (zerop (length trimmed))
                            (char= (char trimmed 0) #\#)
                            (char= (char trimmed 0) #\!))
                  ;; Handle backslash line continuations
                  (loop while (%trailing-backslashes-odd-p trimmed) do
                    (let ((next-raw (read-line in nil nil)))
                      (setf trimmed
                            (concatenate 'string
                                         (subseq trimmed 0 (1- (length trimmed)))
                                         (if next-raw
                                             (string-left-trim '(#\Space #\Tab #\Page)
                                                               (string-right-trim '(#\Return) next-raw))
                                             "")))))
                  ;; Split key and value (first unescaped '=', ':', or whitespace)
                  (let* ((len (length trimmed))
                         (pos 0)
                         (escaped nil))
                    (loop while (< pos len) do
                      (let ((c (char trimmed pos)))
                        (cond
                          (escaped (setf escaped nil) (incf pos))
                          ((char= c #\\) (setf escaped t) (incf pos))
                          ((or (char= c #\=) (char= c #\:) (%whitespace-char-p c))
                           (return))
                          (t (incf pos)))))
                    (let ((key (%unescape-properties-string (subseq trimmed 0 pos)))
                          (val-start pos))
                      ;; Skip whitespace after key
                      (loop while (and (< val-start len)
                                       (%whitespace-char-p (char trimmed val-start)))
                            do (incf val-start))
                      ;; Skip optional '=' or ':' separator
                      (when (and (< val-start len)
                                 (or (char= (char trimmed val-start) #\=)
                                     (char= (char trimmed val-start) #\:)))
                        (incf val-start)
                        (loop while (and (< val-start len)
                                         (%whitespace-char-p (char trimmed val-start)))
                              do (incf val-start)))
                      (let ((val (%unescape-properties-string (subseq trimmed val-start))))
                        (setf (gethash key table) val))))))))
    table))

;;; ============================================================================
;;; TileSpec & BuildingInfo structures
;;; ============================================================================

(defstruct building-info
  (width 0 :type fixnum)
  (height 0 :type fixnum)
  (members #() :type (simple-array (signed-byte 16) (*))))

(defstruct tile-spec
  (tile-number 0 :type fixnum)
  (name "" :type string)
  (anim-next nil)
  (on-power nil)
  (on-shutdown nil)
  (can-bulldoze nil :type boolean)
  (can-burn t :type boolean)
  (can-conduct nil :type boolean)
  (over-water nil :type boolean)
  (zone nil :type boolean)
  (owner nil)
  (owner-offset-x 0 :type fixnum)
  (owner-offset-y 0 :type fixnum)
  (building-info nil)
  (behavior nil :type (or null keyword))
  (attributes (make-hash-table :test #'equal) :type hash-table)
  (images nil :type list))

(defun tile-spec-attribute (spec key)
  (gethash key (tile-spec-attributes spec)))

(defun tile-spec-boolean-attribute (spec key)
  (let ((v (tile-spec-attribute spec key)))
    (and v (string= v "true"))))

(defun tile-spec-building-size (spec)
  (let ((bi (tile-spec-building-info spec)))
    (when bi
      (make-city-dimension (building-info-width bi)
                           (building-info-height bi)))))

(defun tile-spec-description-number (spec)
  (let ((v (tile-spec-attribute spec "description")))
    (cond
      ((and v (> (length v) 1) (char= (char v 0) #\#))
       (parse-integer v :start 1))
      ((tile-spec-owner spec)
       (tile-spec-description-number (tile-spec-owner spec)))
      (t -1))))

(defun tile-spec-pollution-value (spec)
  (let ((v (tile-spec-attribute spec "pollution")))
    (cond
      (v (parse-integer v))
      ((tile-spec-owner spec)
       (tile-spec-pollution-value (tile-spec-owner spec)))
      (t 0))))

(defun tile-spec-population (spec)
  (let ((v (tile-spec-attribute spec "population")))
    (if v (parse-integer v) 0)))

;;; ============================================================================
;;; Lexical scanner matching TileSpec.Scanner
;;; ============================================================================

(defstruct (%rc-scanner (:constructor %make-rc-scanner (str)))
  (str "" :type string)
  (off 0 :type fixnum))

(defun %scan-skip-ws (sc)
  (let ((s (%rc-scanner-str sc))
        (len (length (%rc-scanner-str sc))))
    (loop while (and (< (%rc-scanner-off sc) len)
                     (%whitespace-char-p (char s (%rc-scanner-off sc))))
          do (incf (%rc-scanner-off sc)))))

(defun %scan-peek (sc)
  (%scan-skip-ws sc)
  (if (< (%rc-scanner-off sc) (length (%rc-scanner-str sc)))
      (char (%rc-scanner-str sc) (%rc-scanner-off sc))
      nil))

(defun %scan-eat (sc ch)
  (%scan-skip-ws sc)
  (let ((actual (char (%rc-scanner-str sc) (%rc-scanner-off sc))))
    (unless (char= actual ch)
      (error "Expected ~S at offset ~D in ~S, got ~S"
             ch (%rc-scanner-off sc) (%rc-scanner-str sc) actual))
    (incf (%rc-scanner-off sc))))

(defun %scan-read-attr-key (sc)
  (%scan-skip-ws sc)
  (let* ((s (%rc-scanner-str sc))
         (len (length s))
         (start (%rc-scanner-off sc)))
    (loop while (and (< (%rc-scanner-off sc) len)
                     (let ((c (char s (%rc-scanner-off sc))))
                       (or (char= c #\-) (alphanumericp c))))
          do (incf (%rc-scanner-off sc)))
    (when (/= (%rc-scanner-off sc) start)
      (subseq s start (%rc-scanner-off sc)))))

(defun %scan-read-string (sc)
  (%scan-skip-ws sc)
  (let* ((s (%rc-scanner-str sc))
         (len (length s))
         (end-quote nil))
    (when (eql (%scan-peek sc) #\")
      (incf (%rc-scanner-off sc))
      (setf end-quote #\"))
    (let ((start (%rc-scanner-off sc)))
      (loop while (< (%rc-scanner-off sc) len) do
        (let ((c (char s (%rc-scanner-off sc))))
          (cond
            ((and end-quote (char= c end-quote))
             (let ((end (%rc-scanner-off sc)))
               (incf (%rc-scanner-off sc))
               (return-from %scan-read-string (subseq s start end))))
            ((and (null end-quote)
                  (or (%whitespace-char-p c) (char= c #\)) (char= c #\|)))
             (return-from %scan-read-string (subseq s start (%rc-scanner-off sc))))
            (t (incf (%rc-scanner-off sc))))))
      (subseq s start))))

(defun %behavior-string->keyword (str)
  "Converts a tiles.rc behavior name (e.g. \"HOSPITAL_CHURCH\") to keyword :HOSPITAL-CHURCH."
  (when str
    (intern (substitute #\- #\_ (string-upcase str)) :keyword)))

(defun %load-tile-spec-str (spec in-str recipe)
  (let ((sc (%make-rc-scanner in-str)))
    (loop for ch = (%scan-peek sc)
          while ch do
            (cond
              ((char= ch #\()
               (%scan-eat sc #\()
               (let ((k (%scan-read-attr-key sc))
                     (v "true"))
                 (when (eql (%scan-peek sc) #\=)
                   (%scan-eat sc #\=)
                   (setf v (%scan-read-string sc)))
                 (%scan-eat sc #\))
                 (multiple-value-bind (existing present-p)
                     (gethash k (tile-spec-attributes spec))
                   (declare (ignore existing))
                   (setf (gethash k (tile-spec-attributes spec)) v)
                   (unless present-p
                     (let ((sup (gethash k recipe)))
                       (when sup
                         (%load-tile-spec-str spec sup recipe)))))))
              ((or (char= ch #\|) (char= ch #\,))
               (%scan-eat sc ch))
              (t
               (let ((img (%scan-read-string sc)))
                 (setf (tile-spec-images spec)
                       (nconc (tile-spec-images spec) (list img))))))))
  (setf (tile-spec-can-bulldoze spec) (tile-spec-boolean-attribute spec "bulldozable")
        (tile-spec-can-burn spec)     (not (tile-spec-boolean-attribute spec "noburn"))
        (tile-spec-can-conduct spec)  (tile-spec-boolean-attribute spec "conducts")
        (tile-spec-over-water spec)   (tile-spec-boolean-attribute spec "overwater")
        (tile-spec-zone spec)         (tile-spec-boolean-attribute spec "zone")
        (tile-spec-behavior spec)     (%behavior-string->keyword
                                       (tile-spec-attribute spec "behavior")))
  spec)

(defun %split-by-char (str delim)
  (loop for start = 0 then (1+ pos)
        for pos = (position delim str :start start)
        collect (subseq str start pos)
        while pos))

(defun %resolve-building-info (spec)
  (let ((tmp (tile-spec-attribute spec "building")))
    (when tmp
      (let* ((parts (%split-by-char tmp #\x))
             (w (parse-integer (first parts)))
             (h (parse-integer (second parts)))
             (members (make-array (* w h) :element-type '(signed-byte 16)))
             (start-tile (tile-spec-tile-number spec)))
        (when (>= w 3) (decf start-tile))
        (when (>= h 3) (decf start-tile w))
        (dotimes (row h)
          (dotimes (col w)
            (setf (aref members (+ (* row w) col)) start-tile)
            (incf start-tile)))
        (setf (tile-spec-building-info spec)
              (make-building-info :width w :height h :members members))))))

(defun %resolve-tile-references (spec tile-map)
  (let ((tmp (tile-spec-attribute spec "becomes")))
    (when tmp (setf (tile-spec-anim-next spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "onpower")))
    (when tmp (setf (tile-spec-on-power spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "onshutdown")))
    (when tmp (setf (tile-spec-on-shutdown spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "building-part")))
    (when tmp
      (let ((parts (%split-by-char tmp #\,)))
        (unless (= (length parts) 3)
          (error "Invalid building-part specification: ~S" tmp))
        (let ((owner (gethash (first parts) tile-map))
              (ox (parse-integer (second parts)))
              (oy (parse-integer (third parts))))
          (assert owner)
          (assert (or (/= ox 0) (/= oy 0)))
          (setf (tile-spec-owner spec) owner
                (tile-spec-owner-offset-x spec) ox
                (tile-spec-owner-offset-y spec) oy)))))
  (%resolve-building-info spec))

(defun %digits-only-p (str)
  (and (> (length str) 0)
       (every #'digit-char-p str)))

(defun generate-tile-names (recipe)
  "Returns a vector of tile names: contiguous 0, 1, 2, ... first, then remaining keys."
  (let* ((total (hash-table-count recipe))
         (names (make-array total :initial-element nil))
         (ntiles 0))
    (loop for i from 0
          for key = (write-to-string i)
          while (nth-value 1 (gethash key recipe))
          do (setf (aref names ntiles) key)
             (incf ntiles))
    (let ((natural-count ntiles))
      (maphash (lambda (k v)
                 (declare (ignore v))
                 (unless (and (%digits-only-p k)
                              (let ((x (parse-integer k)))
                                (and (<= 0 x) (< x natural-count))))
                   (setf (aref names ntiles) k)
                   (incf ntiles)))
               recipe))
    names))

;;; ============================================================================
;;; Global tile repository (*tiles* and *tiles-by-name*)
;;; ============================================================================

(defvar *tiles* nil
  "Vector of tile-spec structs indexed by tile number (0..N-1).")

(defvar *tiles-by-name* (make-hash-table :test #'equal)
  "Hash-table mapping tiles.rc entry names to tile-spec structs.")

(defun default-tiles-rc-path ()
  "Locates graphics/tiles.rc relative to the micropolis-cl ASDF system."
  (let* ((sys-dir (asdf:system-source-directory "micropolis-cl/engine"))
         (candidates (list (merge-pathnames "../graphics/tiles.rc" sys-dir)
                           (merge-pathnames "assets/graphics/tiles.rc" sys-dir)
                           (merge-pathnames "graphics/tiles.rc" sys-dir))))
    (or (find-if #'probe-file candidates)
        (error "Could not locate graphics/tiles.rc in ~S" candidates))))

(defun load-tiles-rc (&optional (pathname (default-tiles-rc-path)))
  "Two-pass loader for tiles.rc populating *tiles* and *tiles-by-name*."
  (let* ((recipe (read-properties-file pathname))
         (tile-names (generate-tile-names recipe))
         (count (length tile-names))
         (tiles-vec (make-array count :initial-element nil))
         (by-name (make-hash-table :test #'equal)))
    ;; Pass 1: parse each entry with recursive inheritance
    (dotimes (i count)
      (let* ((name (aref tile-names i))
             (raw-spec (gethash name recipe)))
        (when raw-spec
          (let ((spec (make-tile-spec :tile-number i :name name)))
            (%load-tile-spec-str spec raw-spec recipe)
            (setf (gethash name by-name) spec
                  (aref tiles-vec i) spec)))))
    ;; Pass 2: resolve references and propagate building owners
    (dotimes (i count)
      (let ((spec (aref tiles-vec i)))
        (when spec
          (%resolve-tile-references spec by-name)
          (let ((bi (tile-spec-building-info spec)))
            (when bi
              (let ((w (building-info-width bi))
                    (h (building-info-height bi))
                    (members (building-info-members bi)))
                (dotimes (j (length members))
                  (let* ((tid (aref members j))
                         (offx (+ (if (>= w 3) -1 0) (mod j w)))
                         (offy (+ (if (>= h 3) -1 0) (truncate j w)))
                         (member-spec (aref tiles-vec tid)))
                    (when (and member-spec
                               (null (tile-spec-owner member-spec))
                               (or (/= offx 0) (/= offy 0)))
                      (setf (tile-spec-owner member-spec) spec
                            (tile-spec-owner-offset-x member-spec) offx
                            (tile-spec-owner-offset-y member-spec) offy))))))))))
    (setf *tiles* tiles-vec
          *tiles-by-name* by-name)
    tiles-vec))

(defun ensure-tiles-loaded ()
  (unless *tiles*
    (load-tiles-rc))
  *tiles*)

(declaim (inline get-tile-spec))
(defun get-tile-spec (tile-number)
  "Returns the tile-spec for TILE-NUMBER (already masked with +lomask+), or NIL."
  (let ((tiles (or *tiles* (load-tiles-rc))))
    (when (and (<= 0 tile-number) (< tile-number (length tiles)))
      (aref tiles tile-number))))

(defun find-tile-spec (tile-name)
  "Looks up a tile-spec by its string name in tiles.rc."
  (ensure-tiles-loaded)
  (gethash tile-name *tiles-by-name*))
