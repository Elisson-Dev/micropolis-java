;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Generic function PROCESS-TILE and the 6 TerrainBehavior strategies:
;;;; :fire, :flood, :radioactive, :road, :rail, :explosion.

(in-package #:micropolis-cl.engine)

(defgeneric process-tile (behavior city xpos ypos tile)
  (:documentation "Dispatches per-tile simulation behavior by keyword from tiles.rc."))

(defparameter +tb-dx+ #(0 1 0 -1))
(defparameter +tb-dy+ #(-1 0 1 0))
(defparameter +traffic-density-tab+ (vector +roadbase+ +ltrfbase+ +htrfbase+))

;;; ============================================================================
;;; :fire
;;; ============================================================================

(defmethod process-tile ((b (eql :fire)) city xpos ypos tile)
  (declare (ignore tile))
  (incf (city-fire-pop city))
  (let ((rng (city-prng city)))
    (when (/= (jrand-next-int rng 4) 0)
      (return-from process-tile))
    (dotimes (dir 4)
      (when (= (jrand-next-int rng 8) 0)
        (let ((xtem (+ xpos (aref +tb-dx+ dir)))
              (ytem (+ ypos (aref +tb-dy+ dir))))
          (when (test-bounds city xtem ytem)
            (let ((c (get-tile city xtem ytem)))
              (when (tile-combustible-p c)
                (when (tile-zone-center-p c)
                  (kill-zone city xtem ytem c)
                  (when (> c +izb+)
                    (make-explosion city xtem ytem)))
                (set-tile city xtem ytem (+ +fire+ (jrand-next-int rng 4)))))))))
    (let* ((cov (get-fire-station-coverage city xpos ypos))
           (rate (cond ((> cov 100) 1)
                       ((> cov 20)  2)
                       ((/= cov 0)  3)
                       (t 10))))
      (when (= (jrand-next-int rng (1+ rate)) 0)
        (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4)))))))

;;; ============================================================================
;;; :flood
;;; ============================================================================

(defmethod process-tile ((b (eql :flood)) city xpos ypos tile)
  (declare (ignore tile))
  (let ((rng (city-prng city)))
    (if (/= (city-flood-cnt city) 0)
        (dotimes (z 4)
          (when (= (jrand-next-int rng 8) 0)
            (let ((xx (+ xpos (aref +tb-dx+ z)))
                  (yy (+ ypos (aref +tb-dy+ z))))
              (when (test-bounds city xx yy)
                (let ((tt (get-tile city xx yy)))
                  (when (or (tile-combustible-p tt)
                            (= tt +dirt+)
                            (and (>= tt +woods5+) (< tt +flood+)))
                    (when (tile-zone-center-p tt)
                      (kill-zone city xx yy tt))
                    (set-tile city xx yy (+ +flood+ (jrand-next-int rng 3)))))))))
        (when (= (jrand-next-int rng 16) 0)
          (set-tile city xpos ypos +dirt+)))))

;;; ============================================================================
;;; :radioactive
;;; ============================================================================

(defmethod process-tile ((b (eql :radioactive)) city xpos ypos tile)
  (declare (ignore tile))
  (when (= (jrand-next-int (city-prng city) 4096) 0)
    (set-tile city xpos ypos +dirt+)))

;;; ============================================================================
;;; :road (including drawbridges)
;;; ============================================================================

(defparameter +h-bridge-dx+ #(-2 2 -2 -1 0 1 2))
(defparameter +h-bridge-dy+ #(-1 -1 0 0 0 0 0))
(defparameter +h-br-tab+
  (vector +hbrdg1+ +hbrdg3+ +hbrdg0+ +river+ +brwh+ +river+ +hbrdg2+))
(defparameter +h-br-tab2+
  (vector +river+ +river+ +hbridge+ +hbridge+ +hbridge+ +hbridge+ +hbridge+))

(defparameter +v-bridge-dx+ #(0 1 0 0 0 0 1))
(defparameter +v-bridge-dy+ #(-2 -2 -1 0 1 2 2))
(defparameter +v-br-tab+
  (vector +vbrdg0+ +vbrdg1+ +river+ +brwv+ +river+ +vbrdg2+ +vbrdg3+))
(defparameter +v-br-tab2+
  (vector +vbridge+ +river+ +vbridge+ +vbridge+ +vbridge+ +vbridge+ +river+))

(defun %get-boat-dis (city xpos ypos)
  (let ((dist 99999))
    (dolist (s (city-sprites city))
      (when (and (sprite-visible-p s) (eq (sprite-kind s) :shi))
        (let* ((sx (truncate (sprite-x s) 16))
               (sy (truncate (sprite-y s) 16))
               (d (+ (abs (- xpos sx)) (abs (- ypos sy)))))
          (when (< d dist) (setf dist d)))))
    dist))

(defun %apply-bridge-change (city xpos ypos dx dy from-tab to-tab)
  (dotimes (z 7)
    (let ((x (+ xpos (aref dx z)))
          (y (+ ypos (aref dy z))))
      (when (test-bounds city x y)
        (let ((cur (get-tile city x y)))
          (when (or (= cur (aref from-tab z)) (= cur +channel+))
            (set-tile city x y (aref to-tab z))))))))

(defun %do-bridge (city xpos ypos tile)
  (let ((rng (city-prng city)))
    (cond
      ((= tile +brwv+)
       (when (and (= (jrand-next-int rng 4) 0)
                  (> (%get-boat-dis city xpos ypos) (truncate 340 16)))
         (%apply-bridge-change city xpos ypos +v-bridge-dx+ +v-bridge-dy+ +v-br-tab+ +v-br-tab2+))
       t)
      ((= tile +brwh+)
       (when (and (= (jrand-next-int rng 4) 0)
                  (> (%get-boat-dis city xpos ypos) (truncate 340 16)))
         (%apply-bridge-change city xpos ypos +h-bridge-dx+ +h-bridge-dy+ +h-br-tab+ +h-br-tab2+))
       t)
      ((and (< (%get-boat-dis city xpos ypos) (truncate 300 16))
            (= (jrand-next-int rng 8) 0))
       (if (/= (logand tile 1) 0)
           (when (and (< xpos (1- (city-width city)))
                      (= (get-tile city (1+ xpos) ypos) +channel+))
             (%apply-bridge-change city xpos ypos +v-bridge-dx+ +v-bridge-dy+ +v-br-tab2+ +v-br-tab+)
             t)
           (when (and (> ypos 0)
                      (= (get-tile city xpos (1- ypos)) +channel+))
             (%apply-bridge-change city xpos ypos +h-bridge-dx+ +h-bridge-dy+ +h-br-tab2+ +h-br-tab+)
             t)))
      (t nil))))

(defmethod process-tile ((b (eql :road)) city xpos ypos tile)
  (incf (city-road-total city))
  (let ((rng (city-prng city)))
    (when (and (< (city-road-effect city) 30)
               (= (jrand-next-int rng 512) 0)
               (not (tile-conductive-p tile))
               (< (city-road-effect city) (jrand-next-int rng 32)))
      (if (tile-over-water-p tile)
          (set-tile city xpos ypos +river+)
          (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4))))
      (return-from process-tile))
    (unless (tile-combustible-p tile)
      (incf (city-road-total city) 4)
      (when (%do-bridge city xpos ypos tile)
        (return-from process-tile)))
    (let* ((tden (cond ((< tile +ltrfbase+) 0)
                       ((< tile +htrfbase+) 1)
                       (t (incf (city-road-total city)) 2)))
           (trf (get-traffic-density city xpos ypos))
           (new-level (cond ((< trf 64) 0)
                            ((< trf 192) 1)
                            (t 2))))
      (when (/= tden new-level)
        (let ((z (+ (logand (- tile +roadbase+) 15)
                    (aref +traffic-density-tab+ new-level))))
          (set-tile city xpos ypos z))))))

;;; ============================================================================
;;; :rail
;;; ============================================================================

(defmethod process-tile ((b (eql :rail)) city xpos ypos tile)
  (incf (city-rail-total city))
  (generate-train city xpos ypos)
  (let ((rng (city-prng city)))
    (when (and (< (city-road-effect city) 30)
               (= (jrand-next-int rng 512) 0)
               (not (tile-conductive-p tile))
               (< (city-road-effect city) (jrand-next-int rng 32)))
      (if (tile-over-water-p tile)
          (set-tile city xpos ypos +river+)
          (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4)))))))

;;; ============================================================================
;;; :explosion
;;; ============================================================================

(defmethod process-tile ((b (eql :explosion)) city xpos ypos tile)
  (declare (ignore tile))
  (set-tile city xpos ypos (+ +rubble+ (jrand-next-int (city-prng city) 4))))
