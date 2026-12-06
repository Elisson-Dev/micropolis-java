;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Electrical power grid propagation (iterative DFS powerScan) and zone power
;;;; transitions (powerZone, shutdownZone, killZone).

(in-package #:micropolis-cl.engine)

(defun %move-power-location (city loc dir)
  (ecase dir
    (0 (if (> (city-location-y loc) 0)
           (progn (decf (city-location-y loc)) t)
           nil))
    (1 (if (< (1+ (city-location-x loc)) (city-width city))
           (progn (incf (city-location-x loc)) t)
           nil))
    (2 (if (< (1+ (city-location-y loc)) (city-height city))
           (progn (incf (city-location-y loc)) t)
           nil))
    (3 (if (> (city-location-x loc) 0)
           (progn (decf (city-location-x loc)) t)
           nil))
    (4 t)))

(defun %test-for-cond (city loc dir)
  (let ((xsave (city-location-x loc))
        (ysave (city-location-y loc))
        (rv nil))
    (when (%move-power-location city loc dir)
      (let ((tile (get-tile city (city-location-x loc) (city-location-y loc))))
        (setf rv (and (tile-conductive-p tile)
                      (/= tile +nuclear+)
                      (/= tile +powerplant+)
                      (not (has-power-p city (city-location-x loc) (city-location-y loc)))))))
    (setf (city-location-x loc) xsave
          (city-location-y loc) ysave)
    rv))

(defun power-scan (city)
  "Rebuilds power-map by iterative DFS from city-power-plants stack."
  (let ((pmap (city-power-map city))
        (h (city-height city))
        (w (city-width city)))
    ;; Clear power-map
    (dotimes (y h)
      (dotimes (x w)
        (setf (aref pmap y x) 0)))
    (let ((max-power (+ (* (city-coal-count city) 700)
                        (* (city-nuclear-count city) 2000)))
          (num-power 0))
      (loop while (city-power-plants city) do
        (let ((loc (pop (city-power-plants city)))
              (a-dir 4)
              (con-num 0))
          (loop
            (incf num-power)
            (when (> num-power max-power)
              (fire-city-message city :brownouts-report nil)
              (return-from power-scan))
            (%move-power-location city loc a-dir)
            (setf (aref pmap (city-location-y loc) (city-location-x loc)) 1)
            (setf con-num 0)
            (let ((dir 0))
              (loop while (and (< dir 4) (< con-num 2)) do
                (when (%test-for-cond city loc dir)
                  (incf con-num)
                  (setf a-dir dir))
                (incf dir)))
            (when (> con-num 1)
              (push (make-city-location (city-location-x loc) (city-location-y loc))
                    (city-power-plants city)))
            (when (= con-num 0)
              (return))))))))

(defmethod check-power-map ((city city))
  "Scans map for coal/nuclear plants, populates stack, and executes power-scan."
  (setf (city-coal-count city) 0
        (city-nuclear-count city) 0
        (city-power-plants city) nil)
  (dotimes (y (city-height city))
    (dotimes (x (city-width city))
      (let ((tile (get-tile city x y)))
        (cond
          ((= tile +nuclear+)
           (incf (city-nuclear-count city))
           (push (make-city-location x y) (city-power-plants city)))
          ((= tile +powerplant+)
           (incf (city-coal-count city))
           (push (make-city-location x y) (city-power-plants city)))))))
  (power-scan city)
  (setf (city-new-power city) t))

(defun power-zone (city xpos ypos zone-size)
  "Transitions all tiles of a zone to their on-power variants preserving flags."
  (let ((w (city-dimension-width zone-size))
        (h (city-dimension-height zone-size)))
    (assert (and (>= w 3) (>= h 3)))
    (dotimes (dx w)
      (dotimes (dy h)
        (let* ((x (+ (1- xpos) dx))
               (y (+ (1- ypos) dy))
               (raw (get-tile-raw city x y))
               (ts (get-tile-spec (logand raw +lomask+))))
          (when (and ts (tile-spec-on-power ts))
            (set-tile-raw city x y
                          (logior (tile-spec-tile-number (tile-spec-on-power ts))
                                  (logand raw +allbits+)))))))))

(defun shutdown-zone (city xpos ypos zone-size)
  "Transitions all tiles of a zone to their on-shutdown variants preserving flags."
  (let ((w (city-dimension-width zone-size))
        (h (city-dimension-height zone-size)))
    (assert (and (>= w 3) (>= h 3)))
    (dotimes (dx w)
      (dotimes (dy h)
        (let* ((x (+ (1- xpos) dx))
               (y (+ (1- ypos) dy))
               (raw (get-tile-raw city x y))
               (ts (get-tile-spec (logand raw +lomask+))))
          (when (and ts (tile-spec-on-shutdown ts))
            (set-tile-raw city x y
                          (logior (tile-spec-tile-number (tile-spec-on-shutdown ts))
                                  (logand raw +allbits+)))))))))

(defun kill-zone (city xpos ypos zone-tile)
  "Handles destruction of a zone center tile."
  (decf (aref (city-rate-og-mem city) (truncate ypos 8) (truncate xpos 8)) 20)
  (assert (tile-zone-center-p (logand zone-tile +lomask+)))
  (let ((dim (zone-size-for (logand zone-tile +lomask+))))
    (assert (and dim (>= (city-dimension-width dim) 3) (>= (city-dimension-height dim) 3)))
    (shutdown-zone city xpos ypos dim)))
