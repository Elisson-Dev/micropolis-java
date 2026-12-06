;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Texture atlas cache (Flyweight), TTF font & text-texture cache, and
;;;; SDL2_mixer WAV sound pool.

(in-package #:micropolis-cl.gui)

(defstruct cached-tex
  texture
  (w 0 :type fixnum)
  (h 0 :type fixnum))

(defclass gui-resources ()
  ((renderer :initarg :renderer :reader res-renderer)
   (tile-atlases :initform (make-hash-table :test #'eql) :accessor res-tile-atlases)
   (sprite-textures :initform (make-hash-table :test #'equal) :accessor res-sprite-textures)
   (icon-textures :initform (make-hash-table :test #'equal) :accessor res-icon-textures)
   (fonts :initform (make-hash-table :test #'eql) :accessor res-fonts)
   (text-cache :initform (make-hash-table :test #'equal) :accessor res-text-cache)
   (sound-chunks :initform (make-hash-table :test #'eq) :accessor res-sound-chunks)
   (audio-ready :initform nil :accessor res-audio-ready)))

(defun %load-texture-file (ren path)
  (when (probe-file path)
    (let ((surf (img-load path)))
      (when surf
        (unwind-protect
             (let ((tex (sdl-create-texture-from-surface ren surf)))
               (when tex
                 (sdl-set-texture-blend-mode tex +sdl-blendmode-blend+)
                 (multiple-value-bind (w h) (sdl-query-texture tex)
                   (make-cached-tex :texture tex :w w :h h))))
          (sdl-free-surface surf))))))

(defun make-gui-resources (renderer &key (enable-audio t))
  (ensure-tile-atlases-built)
  (let ((res (make-instance 'gui-resources :renderer renderer))
        (atlas-dir (built-tiles-dir))
        (rdir (resources-dir))
        (font-path (default-font-path)))
    ;; Load tile atlases for 3, 8, 16, 32
    (dolist (pair '((3 . "sm/tiles.png")
                    (8 . "8x8/tiles.png")
                    (16 . "16x16/tiles.png")
                    (32 . "32x32/tiles.png")))
      (let ((ct (%load-texture-file renderer (merge-pathnames (cdr pair) atlas-dir))))
        (when ct
          (setf (gethash (car pair) (res-tile-atlases res)) ct))))
    ;; Load fonts
    (dolist (sz '(11 12 13 14 16 18))
      (let ((f (ttf-open-font font-path sz)))
        (when f (setf (gethash sz (res-fonts res)) f))))
    ;; Load all sprite frames (obj<id>-<frame>.png)
    (dolist (entry +sprite-kinds+)
      (let* ((kind (car entry))
             (obj-id (cadr entry))
             (nframes (cddr entry)))
        (dotimes (i nframes)
          (let* ((fname (format nil "obj~D-~D.png" obj-id i))
                 (ct (%load-texture-file renderer (merge-pathnames fname rdir))))
            (when ct
              (setf (gethash (cons kind i) (res-sprite-textures res)) ct))))))
    ;; Preload UI icons (ic*, gr*, demandg, legend*, micropolism)
    (dolist (p (directory (merge-pathnames "*.png" rdir)))
      (let* ((name (file-namestring p)))
        (unless (uiop:string-prefix-p "obj" name)
          (let ((ct (%load-texture-file renderer p)))
            (when ct
              (setf (gethash name (res-icon-textures res)) ct))))))
    ;; Initialize audio mixer and preload all 14 WAVs
    (when enable-audio
      (when (= 0 (mix-open-audio))
        (mix-allocate-channels 16)
        (setf (res-audio-ready res) t)
        (let ((sdir (merge-pathnames "sounds/" rdir)))
          (dolist (entry +sounds+)
            (let ((snd (car entry))
                  (wname (cdr entry)))
              (when wname
                (let* ((p (merge-pathnames (format nil "~A.wav" wname) sdir))
                       (ch (and (probe-file p) (mix-load-wav p))))
                  (when ch
                    (setf (gethash snd (res-sound-chunks res)) ch)))))))))
    res))

(defun destroy-gui-resources (res)
  (when res
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-tile-atlases res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-sprite-textures res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-icon-textures res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-text-cache res))
    (maphash (lambda (k v) (declare (ignore k)) (ttf-close-font v))
             (res-fonts res))
    (maphash (lambda (k v) (declare (ignore k)) (mix-free-chunk v))
             (res-sound-chunks res))
    (when (res-audio-ready res)
      (mix-close-audio)
      (setf (res-audio-ready res) nil))))

(defun res-tile-atlas (res tile-size)
  (gethash tile-size (res-tile-atlases res)))

(defun res-sprite-texture (res kind frame-index-0)
  (gethash (cons kind frame-index-0) (res-sprite-textures res)))

(defun res-icon-texture (res filename)
  (let ((clean (string-left-trim '(#\/) filename)))
    (gethash clean (res-icon-textures res))))

(defun res-font (res &optional (ptsize 13))
  (or (gethash ptsize (res-fonts res))
      (gethash 13 (res-fonts res))))

(defun play-city-sound (res sound &optional (enabled t))
  (when (and enabled (res-audio-ready res))
    (let ((ch (gethash sound (res-sound-chunks res))))
      (when ch
        (mix-play-channel ch -1 0)))))

(defun %get-text-tex (res text ptsize r g b)
  (when (or (null text) (zerop (length text)))
    (return-from %get-text-tex nil))
  (let* ((key (list text ptsize r g b))
         (cache (res-text-cache res)))
    (or (gethash key cache)
        (progn
          ;; Prevent unbounded cache growth
          (when (> (hash-table-count cache) 800)
            (maphash (lambda (k v) (declare (ignore k))
                       (sdl-destroy-texture (cached-tex-texture v)))
                     cache)
            (clrhash cache))
          (let* ((font (res-font res ptsize))
                 (surf (and font (ttf-render-utf8-blended font text r g b 255))))
            (when surf
              (unwind-protect
                   (let ((tex (sdl-create-texture-from-surface (res-renderer res) surf)))
                     (when tex
                       (sdl-set-texture-blend-mode tex +sdl-blendmode-blend+)
                       (multiple-value-bind (w h) (sdl-query-texture tex)
                         (let ((ct (make-cached-tex :texture tex :w w :h h)))
                           (setf (gethash key cache) ct)
                           ct))))
                (sdl-free-surface surf))))))))

(defun measure-text (res text &optional (ptsize 13))
  (if (or (null text) (zerop (length text)))
      (values 0 ptsize)
      (let ((font (res-font res ptsize)))
        (if font (ttf-size-utf8 font text) (values (* (length text) 7) ptsize)))))

(defun draw-text (res text x y &key (size 13) (r 230) (g 230) (b 230) (align :left) max-w)
  (let ((ct (%get-text-tex res text size r g b)))
    (when ct
      (let* ((w (cached-tex-w ct))
             (h (cached-tex-h ct))
             (draw-w (if (and max-w (> w max-w)) max-w w))
             (dx (ecase align
                   (:left x)
                   (:center (- x (truncate draw-w 2)))
                   (:right (- x draw-w)))))
        (sdl-render-copy (res-renderer res) (cached-tex-texture ct)
                         0 0 draw-w h dx y draw-w h)
        (values draw-w h)))))
