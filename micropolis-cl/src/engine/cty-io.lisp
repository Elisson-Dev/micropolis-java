;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Classic 27,120-byte big-endian binary .cty save/load format matching
;;;; Micropolis.java (including 128-byte legacy header detection and 16.16 fixed point).

(in-package #:micropolis-cl.engine)

(defconstant +cty-standard-size+ 27120)
(defconstant +cty-legacy-header-size+ 128)
(defconstant +cty-clear-bits-mask+
  (lognot (logior +zonebit+ +animbit+ +bullbit+ +burnbit+ +condbit+)))

;;; ============================================================================
;;; Big-endian binary helpers
;;; ============================================================================

(defun %read-be-u16 (stream)
  (let ((b0 (read-byte stream))
        (b1 (read-byte stream)))
    (logior (ash b0 8) b1)))

(defun %read-be-s16 (stream)
  (let ((u (%read-be-u16 stream)))
    (if (logbitp 15 u) (- u 65536) u)))

(defun %read-be-s32 (stream)
  (let* ((b0 (read-byte stream))
         (b1 (read-byte stream))
         (b2 (read-byte stream))
         (b3 (read-byte stream))
         (u (logior (ash b0 24) (ash b1 16) (ash b2 8) b3)))
    (if (logbitp 31 u) (- u #x100000000) u)))

(defun %write-be-s16 (stream val)
  (let ((u (logand val #xFFFF)))
    (write-byte (ldb (byte 8 8) u) stream)
    (write-byte (ldb (byte 8 0) u) stream)))

(defun %write-be-s32 (stream val)
  (let ((u (logand val #xFFFFFFFF)))
    (write-byte (ldb (byte 8 24) u) stream)
    (write-byte (ldb (byte 8 16) u) stream)
    (write-byte (ldb (byte 8 8) u) stream)
    (write-byte (ldb (byte 8 0) u) stream)))

;;; ============================================================================
;;; Section readers & writers
;;; ============================================================================

(defun %load-history-array (vec stream)
  (dotimes (i 240)
    (setf (aref vec i) (%read-be-s16 stream))))

(defun %write-history-array (vec stream)
  (dotimes (i 240)
    (%write-be-s16 stream (aref vec i))))

(defun %load-misc (city stream)
  (let ((ev (city-evaluation city))
        (bg (city-budget city)))
    (%read-be-s16 stream) ; [0] reserved
    (%read-be-s16 stream) ; [1] externalMarket (ignored)
    (setf (city-res-pop city) (%read-be-s16 stream)
          (city-com-pop city) (%read-be-s16 stream)
          (city-ind-pop city) (%read-be-s16 stream)
          (city-res-valve city) (%read-be-s16 stream)
          (city-com-valve city) (%read-be-s16 stream)
          (city-ind-valve city) (%read-be-s16 stream)
          (city-time city) (%read-be-s32 stream)
          (city-crime-ramp city) (%read-be-s16 stream)
          (city-pollute-ramp city) (%read-be-s16 stream)
          (city-land-value-average city) (%read-be-s16 stream)
          (city-crime-average city) (%read-be-s16 stream)
          (city-pollution-average city) (%read-be-s16 stream)
          (city-game-level city) (%read-be-s16 stream)
          (eval-city-class ev) (%read-be-s16 stream)
          (eval-city-score ev) (%read-be-s16 stream))
    ;; [18..49] padding
    (loop repeat (- 50 18) do (%read-be-s16 stream))
    (setf (city-budget-total-funds bg) (%read-be-s32 stream)
          (city-auto-bulldoze city) (/= 0 (%read-be-s16 stream))
          (city-auto-budget city) (/= 0 (%read-be-s16 stream))
          (city-auto-go city) (/= 0 (%read-be-s16 stream)))
    (%read-be-s16 stream) ; [55] userSoundOn (ignored on load)
    (let ((tax (%read-be-s16 stream))
          (speed-ord (%read-be-s16 stream)))
      (setf (city-tax city) tax
            (city-tax-effect city) tax
            (city-sim-speed city) (ordinal-to-speed speed-ord)))
    ;; [58..63] 16.16 fixed-point percents
    (setf (city-police-percent city) (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0)
          (city-fire-percent city)   (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0)
          (city-road-percent city)   (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0))
    ;; [64..119] padding
    (loop repeat (- 120 64) do (%read-be-s16 stream))
    ;; Defensive sanitization matching Micropolis.loadMisc
    (when (< (city-time city) 0) (setf (city-time city) 0))
    (when (or (< (city-tax city) 0) (> (city-tax city) 20))
      (setf (city-tax city) 7
            (city-tax-effect city) 7))
    (when (or (< (city-game-level city) 0) (> (city-game-level city) 2))
      (setf (city-game-level city) 0))
    (when (or (< (eval-city-class ev) 0) (> (eval-city-class ev) 5))
      (setf (eval-city-class ev) 0))
    (when (or (< (eval-city-score ev) 1) (> (eval-city-score ev) 999))
      (setf (eval-city-score ev) 500))
    (setf (city-res-cap city) nil
          (city-com-cap city) nil
          (city-ind-cap city) nil)))

(defun %write-misc (city stream)
  (let ((ev (city-evaluation city))
        (bg (city-budget city)))
    (%write-be-s16 stream 0)
    (%write-be-s16 stream 0)
    (%write-be-s16 stream (city-res-pop city))
    (%write-be-s16 stream (city-com-pop city))
    (%write-be-s16 stream (city-ind-pop city))
    (%write-be-s16 stream (city-res-valve city))
    (%write-be-s16 stream (city-com-valve city))
    (%write-be-s16 stream (city-ind-valve city))
    (%write-be-s32 stream (city-time city))
    (%write-be-s16 stream (city-crime-ramp city))
    (%write-be-s16 stream (city-pollute-ramp city))
    (%write-be-s16 stream (city-land-value-average city))
    (%write-be-s16 stream (city-crime-average city))
    (%write-be-s16 stream (city-pollution-average city))
    (%write-be-s16 stream (city-game-level city))
    (%write-be-s16 stream (eval-city-class ev))
    (%write-be-s16 stream (eval-city-score ev))
    (loop repeat (- 50 18) do (%write-be-s16 stream 0))
    (%write-be-s32 stream (city-budget-total-funds bg))
    (%write-be-s16 stream (if (city-auto-bulldoze city) 1 0))
    (%write-be-s16 stream (if (city-auto-budget city) 1 0))
    (%write-be-s16 stream (if (city-auto-go city) 1 0))
    (%write-be-s16 stream 1) ; userSoundOn always written as 1
    (%write-be-s16 stream (city-tax city))
    (%write-be-s16 stream (speed-ordinal (city-sim-speed city)))
    (%write-be-s32 stream (truncate (* (city-police-percent city) 65536.0d0)))
    (%write-be-s32 stream (truncate (* (city-fire-percent city) 65536.0d0)))
    (%write-be-s32 stream (truncate (* (city-road-percent city) 65536.0d0)))
    (loop repeat (- 120 64) do (%write-be-s16 stream 0))))

(defun %load-map (city stream)
  (let ((grid (city-map city)))
    (dotimes (x +default-width+)
      (dotimes (y +default-height+)
        (let* ((z (%read-be-u16 stream))
               (cleaned (logand z +cty-clear-bits-mask+)))
          (setf (aref grid y x) cleaned))))))

(defun %write-map (city stream)
  (let ((grid (city-map city)))
    (dotimes (x +default-width+)
      (dotimes (y +default-height+)
        (let* ((z (aref grid y x))
               (tid (logand z +lomask+)))
          (when (tile-conductive-p tid)     (setf z (logior z +condbit+)))
          (when (tile-combustible-p tid)    (setf z (logior z +burnbit+)))
          (when (tile-dozeable-at-p city x y) (setf z (logior z +bullbit+)))
          (when (tile-animated-p tid)       (setf z (logior z +animbit+)))
          (when (tile-zone-center-p tid)    (setf z (logior z +zonebit+)))
          (%write-be-s16 stream z))))))

;;; ============================================================================
;;; Public API: load-city-stream / load-city-file / save-city-stream / save-city-file
;;; ============================================================================

(defun load-city-stream (city stream)
  "Loads a 27,120-byte .cty binary stream into CITY."
  (let ((hist (city-history city)))
    (%load-history-array (city-history-res hist) stream)
    (%load-history-array (city-history-com hist) stream)
    (%load-history-array (city-history-ind hist) stream)
    (%load-history-array (city-history-crime hist) stream)
    (%load-history-array (city-history-pollution hist) stream)
    (%load-history-array (city-history-money hist) stream)
    (%load-misc city stream)
    (%load-map city stream))
  (check-power-map city)
  (fire-whole-map-changed city)
  (fire-demand-changed city)
  (fire-funds-changed city)
  city)

(defun load-city-file (city pathname)
  "Loads a .cty file from disk into CITY, skipping a 128-byte legacy header if present."
  (with-open-file (in pathname :direction :input :element-type '(unsigned-byte 8))
    (when (> (file-length in) +cty-standard-size+)
      (loop repeat +cty-legacy-header-size+ do (read-byte in)))
    (load-city-stream city in)))

(defun save-city-stream (city stream)
  "Serializes CITY in classic 27,120-byte big-endian .cty format to STREAM."
  (let ((hist (city-history city)))
    (%write-history-array (city-history-res hist) stream)
    (%write-history-array (city-history-com hist) stream)
    (%write-history-array (city-history-ind hist) stream)
    (%write-history-array (city-history-crime hist) stream)
    (%write-history-array (city-history-pollution hist) stream)
    (%write-history-array (city-history-money hist) stream)
    (%write-misc city stream)
    (%write-map city stream))
  city)

(defun save-city-file (city pathname)
  "Writes CITY to PATHNAME in classic 27,120-byte big-endian .cty format."
  (with-open-file (out pathname
                       :direction :output
                       :if-exists :supersede
                       :if-does-not-exist :create
                       :element-type '(unsigned-byte 8))
    (save-city-stream city out)))
