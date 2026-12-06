;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Internationalization (5 languages from strings/*.properties & *.utf8),
;;;; MessageFormat helpers, ColorParser, and user preferences persistence.

(defpackage #:micropolis-cl.assets
  (:use #:cl #:micropolis-cl.engine #:micropolis-cl.sdl2)
  (:nicknames #:mp-assets)
  (:export
   ;; Paths
   #:project-root-dir
   #:strings-dir
   #:graphics-dir
   #:resources-dir
   #:built-tiles-dir
   #:default-font-path

   ;; i18n
   #:+supported-languages+
   #:*current-language*
   #:load-language
   #:gui-str
   #:city-str
   #:city-msg-str
   #:status-str
   #:format-funds
   #:format-game-date
   #:format-integer-with-commas
   #:parse-color
   #:keyword->java-enum-name

   ;; Preferences
   #:prefs-path
   #:load-preferences
   #:save-preferences
   #:get-pref
   #:set-pref

   ;; MakeTiles asset pipeline
   #:generate-tile-atlas
   #:build-all-tile-atlases
   #:ensure-tile-atlases-built))

(in-package #:micropolis-cl.assets)

;;; ============================================================================
;;; Asset directory resolution
;;; ============================================================================

(defun project-root-dir ()
  "Returns the parent repository directory containing graphics/, resources/, strings/."
  (let* ((cl-dir (asdf:system-source-directory "micropolis-cl/assets"))
         (parent (truename (merge-pathnames "../" cl-dir))))
    parent))

(defun strings-dir () (merge-pathnames "strings/" (project-root-dir)))
(defun graphics-dir () (merge-pathnames "graphics/" (project-root-dir)))
(defun resources-dir () (merge-pathnames "resources/" (project-root-dir)))

(defun built-tiles-dir ()
  (merge-pathnames "build-assets/" (asdf:system-source-directory "micropolis-cl/assets")))

(defun default-font-path ()
  (or (find-if #'probe-file
               '("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
                 "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
                 "/usr/share/fonts/TTF/DejaVuSans.ttf"))
      (error "No TrueType font found on system")))

;;; ============================================================================
;;; Supported languages & bundle storage
;;; ============================================================================

(defparameter +supported-languages+
  '(("en"    . "English")
    ("pt-BR" . "Português (Brasil)")
    ("de"    . "Deutsch")
    ("fr"    . "Français")
    ("sv"    . "Svenska")))

(defvar *current-language* "en")
(defvar *gui-strings* nil)
(defvar *city-strings* nil)
(defvar *city-msg-strings* nil)
(defvar *status-strings* nil)

(defun %normalize-lang-suffix (lang-code)
  (let ((c (string-downcase (string-trim '(#\Space #\Tab) (or lang-code "")))))
    (cond
      ((or (string= c "") (string= c "en") (uiop:string-prefix-p "en-" c) (uiop:string-prefix-p "en_" c))
       nil)
      ((or (string= c "pt") (uiop:string-prefix-p "pt-" c) (uiop:string-prefix-p "pt_" c))
       "pt")
      ((or (string= c "de") (uiop:string-prefix-p "de-" c)) "de")
      ((or (string= c "fr") (uiop:string-prefix-p "fr-" c)) "fr")
      ((or (string= c "sv") (uiop:string-prefix-p "sv-" c)) "sv")
      (t c))))

(defun %load-bundle-with-fallback (bundle-name lang-code)
  (let* ((dir (strings-dir))
         (base-file (merge-pathnames (format nil "~A.properties" bundle-name) dir))
         (result (read-properties-file base-file))
         (suffix (%normalize-lang-suffix lang-code)))
    (when suffix
      (let* ((cand1 (merge-pathnames (format nil "~A_~A.properties" bundle-name suffix) dir))
             (cand2 (merge-pathnames (format nil "~A_~A.utf8" bundle-name suffix) dir))
             (user-dir (merge-pathnames "micropolis-translations/micropolisj/" (user-homedir-pathname)))
             (cand-user (merge-pathnames (format nil "~A_~A.properties" bundle-name suffix) user-dir))
             (file (or (and (probe-file cand-user) cand-user)
                       (and (probe-file cand1) cand1)
                       (and (probe-file cand2) cand2))))
        (when file
          (let ((overlay (read-properties-file file)))
            (maphash (lambda (k v) (setf (gethash k result) v)) overlay)))))
    result))

(defun load-language (&optional (lang-code "en"))
  "Loads all 4 i18n resource bundles for LANG-CODE with English fallback."
  (let ((code (if (or (null lang-code) (string= lang-code "")) "en" lang-code)))
    (setf *current-language* code
          *gui-strings*      (%load-bundle-with-fallback "GuiStrings" code)
          *city-strings*     (%load-bundle-with-fallback "CityStrings" code)
          *city-msg-strings* (%load-bundle-with-fallback "CityMessages" code)
          *status-strings*   (%load-bundle-with-fallback "StatusMessages" code))
    code))

(defun %ensure-i18n ()
  (unless *gui-strings*
    (load-language *current-language*)))

(defun gui-str (key &optional (default key))
  (%ensure-i18n)
  (or (gethash key *gui-strings*) default))

(defun city-str (key &optional (default key))
  (%ensure-i18n)
  (or (gethash key *city-strings*) default))

(defun city-msg-str (key &optional (default key))
  (%ensure-i18n)
  (or (gethash key *city-msg-strings*) default))

(defun status-str (key &optional (default key))
  (%ensure-i18n)
  (or (gethash key *status-strings*) default))

(defun keyword->java-enum-name (kw)
  "Converts :POPDEN-OVERLAY -> \"POPDEN_OVERLAY\"."
  (substitute #\_ #\- (string-upcase (symbol-name kw))))

;;; ============================================================================
;;; Formatting helpers (funds, game date, commas, ColorParser)
;;; ============================================================================

(defun format-integer-with-commas (n)
  (let* ((neg (< n 0))
         (s (write-to-string (abs n)))
         (len (length s)))
    (with-output-to-string (out)
      (when neg (write-char #\- out))
      (loop for i from 0 below len do
        (when (and (> i 0) (= (mod (- len i) 3) 0))
          (write-char #\, out))
        (write-char (char s i) out)))))

(defun format-funds (amount)
  (format nil "$~A" (format-integer-with-commas amount)))

(defparameter +month-names-en+
  #("Jan" "Feb" "Mar" "Apr" "May" "Jun" "Jul" "Aug" "Sep" "Oct" "Nov" "Dec"))
(defparameter +month-names-pt+
  #("Jan" "Fev" "Mar" "Abr" "Mai" "Jun" "Jul" "Ago" "Set" "Out" "Nov" "Dez"))
(defparameter +month-names-de+
  #("Jan" "Feb" "Mär" "Apr" "Mai" "Jun" "Jul" "Aug" "Sep" "Okt" "Nov" "Dez"))
(defparameter +month-names-fr+
  #("Jan" "Fév" "Mar" "Avr" "Mai" "Juin" "Juil" "Aoû" "Sep" "Oct" "Nov" "Déc"))
(defparameter +month-names-sv+
  #("Jan" "Feb" "Mar" "Apr" "Maj" "Jun" "Jul" "Aug" "Sep" "Okt" "Nov" "Dec"))

(defun format-game-date (city-time)
  "Formats cityTime (48 ticks/year starting Jan 1900) as 'MMM YYYY'."
  (let* ((year (+ 1900 (truncate city-time 48)))
         (month-idx (mod (truncate (mod city-time 48) 4) 12))
         (suffix (%normalize-lang-suffix *current-language*))
         (months (cond ((equal suffix "pt") +month-names-pt+)
                       ((equal suffix "de") +month-names-de+)
                       ((equal suffix "fr") +month-names-fr+)
                       ((equal suffix "sv") +month-names-sv+)
                       (t +month-names-en+))))
    (format nil "~A ~D" (aref months month-idx) year)))

(defun parse-color (str)
  "Matches ColorParser.java: parses #RRGGBB or rgba(r,g,b,a) -> (values r g b a)."
  (let ((s (string-trim '(#\Space #\Tab) (or str ""))))
    (cond
      ((and (= (length s) 7) (char= (char s 0) #\#))
       (values (parse-integer s :start 1 :end 3 :radix 16)
               (parse-integer s :start 3 :end 5 :radix 16)
               (parse-integer s :start 5 :end 7 :radix 16)
               255))
      ((and (uiop:string-prefix-p "rgba(" s)
            (char= (char s (1- (length s))) #\)))
       (let* ((inner (subseq s 5 (1- (length s))))
              (parts (loop for start = 0 then (1+ pos)
                           for pos = (position #\, inner :start start)
                           collect (string-trim '(#\Space #\Tab) (subseq inner start pos))
                           while pos))
              (r (parse-integer (first parts)))
              (g (parse-integer (second parts)))
              (b (parse-integer (third parts)))
              (af (let ((*read-eval* nil)) (read-from-string (fourth parts))))
              (a (min 255 (max 0 (floor (* (float af 1.0d0) 256.0d0))))))
         (values r g b a)))
      (t (values 255 255 255 255)))))

;;; ============================================================================
;;; User Preferences (~/.config/micropolis-cl/prefs.sexp)
;;; ============================================================================

(defvar *prefs* nil)

(defun prefs-path ()
  (merge-pathnames ".config/micropolis-cl/prefs.sexp" (user-homedir-pathname)))

(defun load-preferences ()
  (let ((p (prefs-path)))
    (setf *prefs*
          (if (probe-file p)
              (handler-case
                  (with-open-file (in p :direction :input :external-format :utf-8)
                    (let ((*read-eval* nil))
                      (read in nil '(:language "pt-BR" :enable-sounds t))))
                (error () '(:language "pt-BR" :enable-sounds t)))
              (list :language "pt-BR" :enable-sounds t)))
    *prefs*))

(defun save-preferences ()
  (let ((p (prefs-path)))
    (ensure-directories-exist p)
    (with-open-file (out p :direction :output :if-exists :supersede
                           :if-does-not-exist :create :external-format :utf-8)
      (prin1 *prefs* out)
      (terpri out))))

(defun get-pref (key &optional default)
  (unless *prefs* (load-preferences))
  (getf *prefs* key default))

(defun set-pref (key value)
  (unless *prefs* (load-preferences))
  (setf (getf *prefs* key) value)
  (save-preferences)
  value)
