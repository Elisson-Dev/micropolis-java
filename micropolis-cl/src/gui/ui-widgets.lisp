;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Lightweight immediate/retained SDL2 UI widgets: rects, beveled panels,
;;;; buttons, checkboxes, sliders, and word-wrapping text.

(in-package #:micropolis-cl.gui)

(defstruct ui-rect
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (w 0 :type fixnum)
  (h 0 :type fixnum))

(defun point-in-rect-p (px py x y w h)
  (and (<= x px) (< px (+ x w))
       (<= y py) (< py (+ y h))))

(defun draw-bevel-box (ren x y w h &key (bg-r 52) (bg-g 56) (bg-b 64) (bg-a 255)
                                        (sunken nil))
  (sdl-set-render-draw-color ren bg-r bg-g bg-b bg-a)
  (sdl-render-fill-rect ren x y w h)
  (let ((hi (if sunken 28 96))
        (lo (if sunken 96 24)))
    (sdl-set-render-draw-color ren hi hi (+ hi 6) 255)
    (sdl-render-draw-line ren x y (+ x w -1) y)
    (sdl-render-draw-line ren x y x (+ y h -1))
    (sdl-set-render-draw-color ren lo lo (+ lo 4) 255)
    (sdl-render-draw-line ren x (+ y h -1) (+ x w -1) (+ y h -1))
    (sdl-render-draw-line ren (+ x w -1) y (+ x w -1) (+ y h -1))))

(defun draw-button (res x y w h label &key (hovered nil) (active nil) (disabled nil)
                                           (size 12) (accent nil))
  (let ((ren (res-renderer res)))
    (multiple-value-bind (r g b)
        (cond
          (disabled (values 42 44 48))
          (active   (values 58 110 175))
          (accent   (if hovered (values 64 138 92) (values 48 116 74)))
          (hovered  (values 84 92 106))
          (t        (values 64 70 80)))
      (draw-bevel-box ren x y w h :bg-r r :bg-g g :bg-b b :sunken active))
    (let ((tr (if disabled 130 242)))
      (multiple-value-bind (tw th) (measure-text res label size)
        (declare (ignore tw))
        (draw-text res label (+ x (truncate w 2)) (+ y (truncate (- h th) 2))
                   :size size :r tr :g tr :b tr :align :center :max-w (- w 8))))))

(defun draw-checkbox (res x y label checked-p &key (size 12))
  (let ((ren (res-renderer res))
        (box 14))
    (draw-bevel-box ren x (+ y 1) box box :bg-r 34 :bg-g 38 :bg-b 44 :sunken t)
    (when checked-p
      (sdl-set-render-draw-color ren 90 210 120 255)
      (sdl-render-fill-rect ren (+ x 3) (+ y 4) (- box 6) (- box 6)))
    (draw-text res label (+ x box 6) y :size size :r 230 :g 230 :b 235)))

(defun draw-slider (res x y w h value min-v max-v)
  (let* ((ren (res-renderer res))
         (ratio (if (> max-v min-v)
                    (/ (float (- value min-v) 1.0d0) (float (- max-v min-v) 1.0d0))
                    0.0d0))
         (clamped (max 0.0d0 (min 1.0d0 ratio)))
         (track-y (+ y (truncate h 2) -2))
         (knob-x (+ x (round (* clamped (- w 12))))))
    (sdl-set-render-draw-color ren 30 34 40 255)
    (sdl-render-fill-rect ren x track-y w 5)
    (sdl-set-render-draw-color ren 76 142 215 255)
    (sdl-render-fill-rect ren x track-y (+ (- knob-x x) 6) 5)
    (draw-bevel-box ren knob-x (+ y 2) 12 (- h 4) :bg-r 175 :bg-g 182 :bg-b 192)))

(defun slider-value-from-mouse (mx x w min-v max-v)
  (let* ((ratio (max 0.0d0 (min 1.0d0 (/ (float (- mx x 6) 1.0d0) (float (max 1 (- w 12)) 1.0d0))))))
    (+ min-v (round (* ratio (- max-v min-v))))))

(defun strip-html-tags (str)
  "Strips simple <html>/<p>/<br> tags from GuiStrings about/notification texts."
  (when (null str) (return-from strip-html-tags ""))
  (with-output-to-string (out)
    (let ((in-tag nil)
          (len (length str))
          (i 0))
      (loop while (< i len) do
        (let ((c (char str i)))
          (cond
            ((char= c #\<)
             (when (or (and (<= (+ i 4) len)
                            (string-equal (subseq str i (+ i 4)) "<br>"))
                       (and (<= (+ i 4) len)
                            (string-equal (subseq str i (+ i 4)) "</p>")))
               (write-char #\Newline out))
             (setf in-tag t))
            ((char= c #\>) (setf in-tag nil))
            ((not in-tag)
             (unless (or (char= c #\Tab) (char= c #\Return))
               (write-char c out)))))
        (incf i)))))

(defun wrap-text-lines (res text max-w &optional (size 12))
  "Splits TEXT into wrapped lines fitting within MAX-W pixels."
  (let ((lines nil)
        (clean (strip-html-tags text)))
    (dolist (para (loop for start = 0 then (1+ pos)
                        for pos = (position #\Newline clean :start start)
                        collect (subseq clean start pos)
                        while pos))
      (let ((words (remove-if (lambda (s) (zerop (length s)))
                              (loop for start = 0 then (1+ pos)
                                    for pos = (position #\Space para :start start)
                                    collect (subseq para start pos)
                                    while pos)))
            (cur ""))
        (if (null words)
            (push "" lines)
            (progn
              (dolist (w words)
                (let ((cand (if (zerop (length cur)) w (concatenate 'string cur " " w))))
                  (if (<= (measure-text res cand size) max-w)
                      (setf cur cand)
                      (progn
                        (unless (zerop (length cur)) (push cur lines))
                        (setf cur w)))))
              (unless (zerop (length cur)) (push cur lines))))))
    (nreverse lines)))
