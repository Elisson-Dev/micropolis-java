;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Traffic route finder and density generator matching TrafficGen.java.

(in-package #:micropolis-cl.engine)

(defconstant +max-traffic-distance+ 30)

(defparameter +perim-x+ #(-1 0 1  2 2 2  1 0 -1 -2 -2 -2))
(defparameter +perim-y+ #(-2 -2 -2 -1 0 1 2 2 2  1  0 -1))
(defparameter +trf-dx+  #(0 1 0 -1))
(defparameter +trf-dy+  #(-1 0 1 0))

(defstruct (traffic-gen (:constructor make-traffic-gen (city)))
  (city nil)
  (map-x 0 :type fixnum)
  (map-y 0 :type fixnum)
  (source-zone :residential :type keyword)
  (last-dir 5 :type fixnum)
  (positions nil :type list))

(defun traffic-road-test (tg tx ty)
  (let ((city (traffic-gen-city tg)))
    (when (test-bounds city tx ty)
      (let ((c (get-tile city tx ty)))
        (and (>= c +roadbase+)
             (<= c +lastrail+)
             (not (and (>= c +powerbase+) (< c +lastpower+))))))))

(defun traffic-find-perimeter-road (tg)
  (let ((mx (traffic-gen-map-x tg))
        (my (traffic-gen-map-y tg)))
    (dotimes (z 12)
      (let ((tx (+ mx (aref +perim-x+ z)))
            (ty (+ my (aref +perim-y+ z))))
        (when (traffic-road-test tg tx ty)
          (setf (traffic-gen-map-x tg) tx
                (traffic-gen-map-y tg) ty)
          (return-from traffic-find-perimeter-road t))))
    nil))

(defun %traffic-drive-done (tg)
  (let ((city (traffic-gen-city tg))
        (mx (traffic-gen-map-x tg))
        (my (traffic-gen-map-y tg))
        (low 0)
        (high 0))
    (ecase (traffic-gen-source-zone tg)
      (:residential (setf low +combase+ high +nuclear+))
      (:commercial  (setf low +lhthr+   high +port+))
      (:industrial  (setf low +lhthr+   high +combase+)))
    (or (and (> my 0)
             (<= low (get-tile city mx (1- my)) high))
        (and (< (1+ mx) (city-width city))
             (<= low (get-tile city (1+ mx) my) high))
        (and (< (1+ my) (city-height city))
             (<= low (get-tile city mx (1+ my)) high))
        (and (> mx 0)
             (<= low (get-tile city (1- mx) my) high)))))

(defun %traffic-try-go (tg z)
  (let* ((city (traffic-gen-city tg))
         (rdir (jrand-next-int (city-prng city) 4))
         (lastdir (traffic-gen-last-dir tg))
         (mx (traffic-gen-map-x tg))
         (my (traffic-gen-map-y tg)))
    (loop for d from rdir below (+ rdir 4) do
      (let ((realdir (mod d 4)))
        (unless (= realdir lastdir)
          (let ((nx (+ mx (aref +trf-dx+ realdir)))
                (ny (+ my (aref +trf-dy+ realdir))))
            (when (traffic-road-test tg nx ny)
              (setf (traffic-gen-map-x tg) nx
                    (traffic-gen-map-y tg) ny
                    (traffic-gen-last-dir tg) (mod (+ realdir 2) 4))
              (when (= (mod z 2) 1)
                (push (make-city-location nx ny) (traffic-gen-positions tg)))
              (return-from %traffic-try-go t))))))
    nil))

(defun %traffic-try-drive (tg)
  (setf (traffic-gen-last-dir tg) 5
        (traffic-gen-positions tg) nil)
  (let ((z 0))
    (loop while (< z +max-traffic-distance+) do
      (if (%traffic-try-go tg z)
          (when (%traffic-drive-done tg)
            (return-from %traffic-try-drive t))
          (if (traffic-gen-positions tg)
              (progn
                (pop (traffic-gen-positions tg))
                (incf z 3))
              (return-from %traffic-try-drive nil)))
      (incf z)))
  nil)

(defun %traffic-set-mem (tg)
  (let ((city (traffic-gen-city tg)))
    (loop while (traffic-gen-positions tg) do
      (let* ((pos (pop (traffic-gen-positions tg)))
             (mx (city-location-x pos))
             (my (city-location-y pos)))
        (setf (traffic-gen-map-x tg) mx
              (traffic-gen-map-y tg) my)
        (let ((tile (get-tile city mx my)))
          (when (and (>= tile +roadbase+) (< tile +powerbase+))
            (add-traffic city mx my 50)))))))

(defun make-traffic (tg)
  "Returns 1 (success), 0 (road found, no destination), or -1 (no perimeter road)."
  (if (traffic-find-perimeter-road tg)
      (if (%traffic-try-drive tg)
          (progn
            (%traffic-set-mem tg)
            1)
          0)
      -1))
