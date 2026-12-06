;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Annual city evaluation matching CityEval.java.

(in-package #:micropolis-cl.engine)

(defun eval-init (city)
  (let ((ev (city-evaluation city)))
    (setf (eval-city-yes ev) 0
          (eval-city-no ev) 0
          (eval-city-ass-value ev) 0
          (eval-city-class ev) 0
          (eval-city-score ev) 500
          (eval-delta-city-score ev) 0
          (eval-problem-order ev) nil)
    (clrhash (eval-problem-votes ev))))

(defun %eval-calculate-ass-value (city)
  (let ((z 0))
    (incf z (* (city-road-total city) 5))
    (incf z (* (city-rail-total city) 10))
    (incf z (* (city-police-count city) 1000))
    (incf z (* (city-fire-station-count city) 1000))
    (incf z (* (city-hospital-count city) 400))
    (incf z (* (city-stadium-count city) 3000))
    (incf z (* (city-seaport-count city) 5000))
    (incf z (* (city-airport-count city) 10000))
    (incf z (* (city-coal-count city) 3000))
    (incf z (* (city-nuclear-count city) 6000))
    (setf (eval-city-ass-value (city-evaluation city)) (* z 1000))))

(defun %eval-do-pop-num (city)
  (let* ((ev (city-evaluation city))
         (old-pop (eval-city-pop ev))
         (pop (city-last-city-pop city)))
    (setf (eval-city-pop ev) pop
          (eval-delta-city-pop ev) (- pop old-pop)
          (eval-city-class ev)
          (cond ((> pop 500000) 5)
                ((> pop 100000) 4)
                ((> pop 50000)  3)
                ((> pop 10000)  2)
                ((> pop 2000)   1)
                (t 0)))))

(defun %eval-average-trf (city)
  (let ((count 1)
        (total 0)
        (h (city-height city))
        (w (city-width city)))
    (dotimes (y h)
      (dotimes (x w)
        (when (/= (get-land-value city x y) 0)
          (incf total (get-traffic-density city x y))
          (incf count))))
    (let ((avg (jround (* (/ (float total 1.0d0) (float count 1.0d0)) 2.4d0))))
      (setf (city-traffic-average city) avg)
      avg)))

(defun %eval-get-unemployment (city)
  (let ((b (* (+ (city-com-pop city) (city-ind-pop city)) 8)))
    (if (= b 0)
        0
        (let* ((r (/ (float (city-res-pop city) 1.0d0) (float b 1.0d0)))
               (v (floor (* (- r 1.0d0) 255.0d0))))
          (min 255 v)))))

(defun %eval-get-fire (city)
  (min 255 (* (city-fire-pop city) 5)))

(defun %eval-vote-problems (city prob-table)
  (let* ((pp (coerce +city-problems+ 'vector))
         (n (length pp))
         (votes (make-array n :element-type 'fixnum :initial-element 0))
         (count-votes 0)
         (rng (city-prng city)))
    (dotimes (i 600)
      (let ((idx (mod i n)))
        (when (< (jrand-next-int rng 301) (gethash (aref pp idx) prob-table 0))
          (incf (aref votes idx))
          (incf count-votes)
          (when (>= count-votes 100)
            (return)))))
    (let ((rv (make-hash-table :test #'eq)))
      (dotimes (i n)
        (setf (gethash (aref pp i) rv) (aref votes i)))
      rv)))

(defun %eval-do-problems (city)
  (let ((ev (city-evaluation city))
        (pt (make-hash-table :test #'eq)))
    (setf (gethash :crime pt)        (city-crime-average city)
          (gethash :pollution pt)    (city-pollution-average city)
          (gethash :housing pt)      (jround (* (city-land-value-average city) 0.7d0))
          (gethash :taxes pt)        (* (city-tax city) 10)
          (gethash :traffic pt)      (%eval-average-trf city)
          (gethash :unemployment pt) (%eval-get-unemployment city)
          (gethash :fire pt)         (%eval-get-fire city))
    (let* ((votes (%eval-vote-problems city pt))
           (ordered (stable-sort (copy-list +city-problems+)
                                 (lambda (a b)
                                   (> (gethash a votes 0) (gethash b votes 0))))))
      (setf (eval-problem-votes ev) votes
            (eval-problem-order ev)
            (loop for p in ordered
                  for c from 0 below 4
                  while (/= (gethash p votes 0) 0)
                  collect p)))
    pt))

(defun %eval-calculate-score (city prob-table)
  (let* ((ev (city-evaluation city))
         (old-score (eval-city-score ev))
         (x 0))
    (maphash (lambda (k v) (declare (ignore k)) (incf x v)) prob-table)
    (setf x (min 256 (truncate x 3)))
    (let ((z (max 0.0d0 (min 1000.0d0 (float (* (- 256 x) 4) 1.0d0)))))
      (when (city-res-cap city) (setf z (* 0.85d0 z)))
      (when (city-com-cap city) (setf z (* 0.85d0 z)))
      (when (city-ind-cap city) (setf z (* 0.85d0 z)))
      (when (< (city-road-effect city) 32)
        (decf z (- 32 (city-road-effect city))))
      (when (< (city-police-effect city) 1000)
        (setf z (* z (+ 0.9d0 (/ (city-police-effect city) 10000.1d0)))))
      (when (< (city-fire-effect city) 1000)
        (setf z (* z (+ 0.9d0 (/ (city-fire-effect city) 10000.1d0)))))
      (when (< (city-res-valve city) -1000) (setf z (* z 0.85d0)))
      (when (< (city-com-valve city) -1000) (setf z (* z 0.85d0)))
      (when (< (city-ind-valve city) -1000) (setf z (* z 0.85d0)))
      (let* ((cpop (eval-city-pop ev))
             (dpop (eval-delta-city-pop ev))
             (sm (cond
                   ((and (= cpop 0) (= dpop 0)) 1.0d0)
                   ((= dpop cpop) 1.0d0)
                   ((> dpop 0) (+ (/ (float dpop 1.0d0) (float cpop 1.0d0)) 1.0d0))
                   ((< dpop 0) (+ 0.95d0 (/ (float dpop 1.0d0) (float (- cpop dpop) 1.0d0))))
                   (t 1.0d0))))
        (setf z (* z sm))
        (decf z (%eval-get-fire city))
        (decf z (city-tax city))
        (let* ((tm (+ (city-unpowered-zone-count city) (city-powered-zone-count city)))
               (pwr-sm (if (/= tm 0)
                           (/ (float (city-powered-zone-count city) 1.0d0) (float tm 1.0d0))
                           1.0d0)))
          (setf z (max 0.0d0 (min 1000.0d0 (* z pwr-sm))))
          (let ((new-score (jround (/ (+ (float old-score 1.0d0) z) 2.0d0))))
            (setf (eval-city-score ev) new-score
                  (eval-delta-city-score ev) (- new-score old-score))))))))

(defun %eval-do-votes (city)
  (let ((ev (city-evaluation city))
        (rng (city-prng city))
        (yes 0)
        (no 0))
    (let ((score (eval-city-score ev)))
      (loop repeat 100 do
        (if (< (jrand-next-int rng 1001) score)
            (incf yes)
            (incf no))))
    (setf (eval-city-yes ev) yes
          (eval-city-no ev) no)))

(defun run-city-evaluation (city)
  "Executes annual city evaluation and fires :evaluation-changed."
  (if (/= (city-total-pop city) 0)
      (progn
        (%eval-calculate-ass-value city)
        (%eval-do-pop-num city)
        (let ((pt (%eval-do-problems city)))
          (%eval-calculate-score city pt))
        (%eval-do-votes city))
      (eval-init city))
  (fire-evaluation-changed city))
