;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Common Lisp port of MakeTiles.java: compiles graphics/tiles.rc + PNG sheets
;;;; into vertical tiles.png atlases and tiles.idx files for 3x3 (sm), 8x8,
;;;; 16x16, and 32x32 resolutions using SDL2_image + SDL2 surfaces.

(in-package #:micropolis-cl.assets)

(defconstant +std-tile-size+ 16)

(defstruct (%source-img (:constructor make-%source-img (surface basis-size)))
  surface
  (basis-size 16 :type fixnum))

(defun %load-source-image (cache gdir file-name tile-size)
  "Matches MakeTiles.loadImageReal PNG lookup order (dedicated _LxL first, then base)."
  (or (gethash file-name cache)
      (let* ((sized-path (merge-pathnames
                          (format nil "~A_~Dx~D.png" file-name tile-size tile-size) gdir))
             (base-path (merge-pathnames (format nil "~A.png" file-name) gdir))
             (entry
               (cond
                 ((probe-file sized-path)
                  (let ((surf (img-load sized-path)))
                    (unless surf (error "Failed to load ~A: ~A" sized-path (sdl-get-error)))
                    (sdl-set-surface-blend-mode surf +sdl-blendmode-blend+)
                    (make-%source-img surf tile-size)))
                 ((probe-file base-path)
                  (let ((surf (img-load base-path)))
                    (unless surf (error "Failed to load ~A: ~A" base-path (sdl-get-error)))
                    (sdl-set-surface-blend-mode surf +sdl-blendmode-blend+)
                    (make-%source-img surf +std-tile-size+)))
                 (t (error "Missing source image ~A in ~A" file-name gdir)))))
        (setf (gethash file-name cache) entry)
        entry)))

(defun %parse-layer-spec (layer-str)
  "Parses 'file@ox,oy' or 'file' -> (values file ox oy)."
  (let ((at-pos (position #\@ layer-str)))
    (if (null at-pos)
        (values layer-str 0 0)
        (let* ((file (subseq layer-str 0 at-pos))
               (coords (subseq layer-str (1+ at-pos)))
               (comma (position #\, coords)))
          (if comma
              (values file
                      (parse-integer coords :end comma)
                      (parse-integer coords :start (1+ comma)))
              (values file 0 0))))))

(defun generate-tile-atlas (tile-size output-dir &key (recipe-path (default-tiles-rc-path))
                                                      (gdir (graphics-dir)))
  "Generates tiles.png (vertical strip) and tiles.idx in OUTPUT-DIR for TILE-SIZE."
  (ensure-sdl2-libraries-loaded)
  (img-init +img-init-png+)
  (let* ((tiles (load-tiles-rc recipe-path))
         (ntiles (length tiles))
         (cache (make-hash-table :test #'equal))
         (out-surf (sdl-create-rgb-surface-with-format tile-size (* tile-size ntiles))))
    (unless out-surf
      (error "Failed to allocate tile atlas surface (~Dx~D): ~A"
             tile-size (* tile-size ntiles) (sdl-get-error)))
    (unwind-protect
         (progn
           ;; Fill opaque black background
           (sdl-fill-rect-surface out-surf nil nil nil nil #xFF000000)
           (dotimes (i ntiles)
             (let ((spec (aref tiles i)))
               (when (and spec (tile-spec-images spec))
                 (dolist (layer-str (tile-spec-images spec))
                   (multiple-value-bind (fname ox oy) (%parse-layer-spec layer-str)
                     (let* ((src (%load-source-image cache gdir fname tile-size))
                            (basis (%source-img-basis-size src))
                            (sx (truncate (* ox basis) +std-tile-size+))
                            (sy (truncate (* oy basis) +std-tile-size+))
                            (sw basis)
                            (sh basis))
                       (sdl-blit-scaled (%source-img-surface src) sx sy sw sh
                                        out-surf 0 (* i tile-size) tile-size tile-size)))))))
           (ensure-directories-exist (merge-pathnames "tiles.png" output-dir))
           (let ((png-path (merge-pathnames "tiles.png" output-dir))
                 (idx-path (merge-pathnames "tiles.idx" output-dir)))
             (unless (= 0 (img-save-png out-surf png-path))
               (error "IMG_SavePNG failed for ~A: ~A" png-path (sdl-get-error)))
             (with-open-file (out idx-path :direction :output :if-exists :supersede
                                           :if-does-not-exist :create :external-format :utf-8)
               (dotimes (i ntiles)
                 (format out "~A ~D~%" (tile-spec-name (aref tiles i)) i)))
             (values png-path idx-path)))
      (maphash (lambda (k v)
                 (declare (ignore k))
                 (sdl-free-surface (%source-img-surface v)))
               cache)
      (sdl-free-surface out-surf))))

(defun build-all-tile-atlases (&optional (base-dir (built-tiles-dir)))
  "Generates sm (3x3), 8x8, 16x16, and 32x32 tile atlases."
  (dolist (spec '((16 . "16x16/")
                  (8  . "8x8/")
                  (32 . "32x32/")
                  (3  . "sm/")))
    (let ((sz (car spec))
          (sub (merge-pathnames (cdr spec) base-dir)))
      (format t "~&==> Generating ~Dx~D tile atlas in ~A...~%" sz sz sub)
      (generate-tile-atlas sz sub)))
  base-dir)

(defun ensure-tile-atlases-built (&optional (base-dir (built-tiles-dir)))
  "Builds tile atlases only if any of sm/8x8/16x16/32x32 tiles.png is missing."
  (let ((required '("sm/tiles.png" "8x8/tiles.png" "16x16/tiles.png" "32x32/tiles.png")))
    (unless (every (lambda (rel) (probe-file (merge-pathnames rel base-dir))) required)
      (build-all-tile-atlases base-dir)))
  base-dir)
