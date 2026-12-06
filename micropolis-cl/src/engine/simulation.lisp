;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Main 16-phase simulation loop, tile animation, periodic city messages,
;;;; query tool inspection, and option toggles matching Micropolis.java.

(in-package #:micropolis-cl.engine)

(defun clear-census (city)
  (setf (city-powered-zone-count city) 0
        (city-unpowered-zone-count city) 0
        (city-fire-pop city) 0
        (city-road-total city) 0
        (city-rail-total city) 0
        (city-res-pop city) 0
        (city-com-pop city) 0
        (city-ind-pop city) 0
        (city-res-zone-count city) 0
        (city-com-zone-count city) 0
        (city-ind-zone-count city) 0
        (city-hospital-count city) 0
        (city-church-count city) 0
        (city-police-count city) 0
        (city-fire-station-count city) 0
        (city-stadium-count city) 0
        (city-coal-count city) 0
        (city-nuclear-count city) 0
        (city-seaport-count city) 0
        (city-airport-count city) 0
        (city-power-plants city) nil)
  (let* ((fm (city-fire-st-map city))
         (pm (city-police-map city))
         (h (array-dimension fm 0))
         (w (array-dimension fm 1)))
    (dotimes (y h)
      (dotimes (x w)
        (setf (aref fm y x) 0
              (aref pm y x) 0)))))

(defun map-scan-tile (city xpos ypos)
  (let* ((tile (get-tile city xpos ypos))
         (behavior (tile-behavior tile)))
    (when behavior
      (process-tile behavior city xpos ypos tile))))

(defun map-scan (city x0 x1)
  (let ((h (city-height city)))
    (loop for x from x0 below x1 do
      (dotimes (y h)
        (map-scan-tile city x y)))))

(defun animate-tiles (city)
  (let ((grid (city-map city))
        (h (city-height city))
        (w (city-width city)))
    (dotimes (y h)
      (dotimes (x w)
        (let* ((raw (aref grid y x))
               (spec (get-tile-spec (logand raw +lomask+))))
          (when (and spec (tile-spec-anim-next spec))
            (let ((flags (logand raw +allbits+)))
              (set-tile-raw city x y
                            (logior (tile-spec-tile-number (tile-spec-anim-next spec))
                                    flags)))))))))

(defun check-growth (city)
  (when (= (mod (city-time city) 4) 0)
    (let ((new-pop (* (+ (city-res-pop city)
                         (* (city-com-pop city) 8)
                         (* (city-ind-pop city) 8))
                      20))
          (old-pop (city-last-city-pop city)))
      (when (/= old-pop 0)
        (let ((msg (cond
                     ((and (< old-pop 500000) (>= new-pop 500000)) :pop-500k-reached)
                     ((and (< old-pop 100000) (>= new-pop 100000)) :pop-100k-reached)
                     ((and (< old-pop 50000)  (>= new-pop 50000))  :pop-50k-reached)
                     ((and (< old-pop 10000)  (>= new-pop 10000))  :pop-10k-reached)
                     ((and (< old-pop 2000)   (>= new-pop 2000))   :pop-2k-reached)
                     (t nil))))
          (when msg
            (fire-city-message city msg nil))))
      (setf (city-last-city-pop city) new-pop))))

(defun do-messages (city)
  (check-growth city)
  (let ((total-zone-count (+ (city-res-zone-count city)
                             (city-com-zone-count city)
                             (city-ind-zone-count city)))
        (power-count (+ (city-nuclear-count city) (city-coal-count city)))
        (z (mod (city-time city) 64)))
    (case z
      (1  (when (>= (truncate total-zone-count 4) (city-res-zone-count city))
            (fire-city-message city :need-res nil)))
      (5  (when (>= (truncate total-zone-count 8) (city-com-zone-count city))
            (fire-city-message city :need-com nil)))
      (10 (when (>= (truncate total-zone-count 8) (city-ind-zone-count city))
            (fire-city-message city :need-ind nil)))
      (14 (when (and (> total-zone-count 10) (> (* total-zone-count 2) (city-road-total city)))
            (fire-city-message city :need-roads nil)))
      (18 (when (and (> total-zone-count 50) (> total-zone-count (city-rail-total city)))
            (fire-city-message city :need-rails nil)))
      (22 (when (and (> total-zone-count 10) (= power-count 0))
            (fire-city-message city :need-power nil)))
      (26 (setf (city-res-cap city) (and (> (city-res-pop city) 500) (= (city-stadium-count city) 0)))
          (when (city-res-cap city)
            (fire-city-message city :need-stadium nil)))
      (28 (setf (city-ind-cap city) (and (> (city-ind-pop city) 70) (= (city-seaport-count city) 0)))
          (when (city-ind-cap city)
            (fire-city-message city :need-seaport nil)))
      (30 (setf (city-com-cap city) (and (> (city-com-pop city) 100) (= (city-airport-count city) 0)))
          (when (city-com-cap city)
            (fire-city-message city :need-airport nil)))
      (32 (let ((tm (+ (city-unpowered-zone-count city) (city-powered-zone-count city))))
            (when (and (/= tm 0)
                       (< (/ (float (city-powered-zone-count city) 1.0d0) (float tm 1.0d0)) 0.7d0))
              (fire-city-message city :blackouts nil))))
      (35 (when (> (city-pollution-average city) 60)
            (fire-city-message city :high-pollution nil)))
      (42 (when (> (city-crime-average city) 100)
            (fire-city-message city :high-crime nil)))
      (45 (when (and (> (city-total-pop city) 60) (= (city-fire-station-count city) 0))
            (fire-city-message city :need-firestation nil)))
      (48 (when (and (> (city-total-pop city) 60) (= (city-police-count city) 0))
            (fire-city-message city :need-police nil)))
      (51 (when (> (city-tax city) 12)
            (fire-city-message city :high-taxes nil)))
      (54 (when (and (< (city-road-effect city) 20) (> (city-road-total city) 30))
            (fire-city-message city :roads-need-funding nil)))
      (57 (when (and (< (city-fire-effect city) 700) (> (city-total-pop city) 20))
            (fire-city-message city :fire-need-funding nil)))
      (60 (when (and (< (city-police-effect city) 700) (> (city-total-pop city) 20))
            (fire-city-message city :police-need-funding nil)))
      (63 (when (> (city-traffic-average city) 60)
            (fire-city-message city :high-traffic nil))))))

(defun simulate-phase (city mod16)
  "Executes phase 0..15 of the urban simulation cycle."
  (let ((band (truncate (city-width city) 8)))
    (ecase mod16
      (0
       (setf (city-scycle city) (mod (1+ (city-scycle city)) 1024))
       (incf (city-time city))
       (when (= (mod (city-scycle city) 2) 0)
         (set-valves city))
       (clear-census city))
      (1 (map-scan city (* 0 band) (* 1 band)))
      (2 (map-scan city (* 1 band) (* 2 band)))
      (3 (map-scan city (* 2 band) (* 3 band)))
      (4 (map-scan city (* 3 band) (* 4 band)))
      (5 (map-scan city (* 4 band) (* 5 band)))
      (6 (map-scan city (* 5 band) (* 6 band)))
      (7 (map-scan city (* 6 band) (* 7 band)))
      (8 (map-scan city (* 7 band) (city-width city)))
      (9
       (when (= (mod (city-time city) +census-rate+) 0)
         (take-census city)
         (when (= (mod (city-time city) (* +census-rate+ 12)) 0)
           (take-census-2 city))
         (fire-census-changed city))
       (collect-tax-partial city)
       (when (= (mod (city-time city) +tax-freq+) 0)
         (collect-tax city)
         (run-city-evaluation city)))
      (10
       (when (= (mod (city-scycle city) 5) 0)
         (dec-rog-mem city))
       (dec-traffic-mem city)
       (fire-map-overlay-data-changed city :traffic-overlay)
       (fire-map-overlay-data-changed city :transport)
       (fire-map-overlay-data-changed city :all)
       (fire-map-overlay-data-changed city :residential)
       (fire-map-overlay-data-changed city :commercial)
       (fire-map-overlay-data-changed city :industrial)
       (do-messages city))
      (11
       (power-scan city)
       (fire-map-overlay-data-changed city :power-overlay)
       (setf (city-new-power city) t))
      (12 (ptl-scan city))
      (13 (crime-scan city))
      (14 (pop-den-scan city))
      (15
       (fire-analysis city)
       (do-disasters city)))))

(defun step-sim (city)
  (setf (city-fcycle city) (mod (1+ (city-fcycle city)) 1024))
  (simulate-phase city (mod (city-fcycle city) 16)))

(defun budget-time-p (city)
  (and (/= (city-time city) 0)
       (= (mod (city-time city) +tax-freq+) 0)
       (= (mod (1+ (city-fcycle city)) 16) 10)
       (= (mod (1+ (city-acycle city)) 2) 0)))

(defun animate (city)
  "Main front-end tick entry point matching Micropolis.animate()."
  (setf (city-acycle city) (mod (1+ (city-acycle city)) 960))
  (when (= (mod (city-acycle city) 2) 0)
    (step-sim city))
  (move-objects city)
  (animate-tiles city))

(defun city-population (city)
  (city-last-city-pop city))

(defun query-zone-status (city xpos ypos)
  "Returns a ZONE-STATUS DTO for the Query Tool at (XPOS, YPOS)."
  (let* ((hx (truncate xpos 2))
         (hy (truncate ypos 2))
         (sx (truncate xpos 8))
         (sy (truncate ypos 8))
         (building (tile-description-number (get-tile city xpos ypos)))
         (pd (1+ (mod (truncate (aref (city-pop-density city) hy hx) 64) 4)))
         (lv-raw (aref (city-land-value-mem city) hy hx))
         (lv (1+ (cond ((< lv-raw 30) 4)
                       ((< lv-raw 80) 5)
                       ((< lv-raw 150) 6)
                       (t 7))))
         (cr (1+ (+ (mod (truncate (aref (city-crime-mem city) hy hx) 64) 4) 8)))
         (pol (1+ (max 13 (+ (mod (truncate (aref (city-pollution-mem city) hy hx) 64) 4) 12))))
         (rog-raw (aref (city-rate-og-mem city) sy sx))
         (rog (1+ (cond ((< rog-raw 0) 16)
                        ((= rog-raw 0) 17)
                        ((<= rog-raw 100) 18)
                        (t 19)))))
    (make-zone-status :building building
                      :pop-density pd
                      :land-value lv
                      :crime-level cr
                      :pollution pol
                      :growth-rate rog)))

(defun toggle-auto-budget (city)
  (setf (city-auto-budget city) (not (city-auto-budget city)))
  (fire-options-changed city))

(defun toggle-auto-bulldoze (city)
  (setf (city-auto-bulldoze city) (not (city-auto-bulldoze city)))
  (fire-options-changed city))

(defun toggle-disasters (city)
  (setf (city-no-disasters city) (not (city-no-disasters city)))
  (fire-options-changed city))
