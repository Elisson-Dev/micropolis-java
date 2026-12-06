;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Disaster triggers and handlers matching Micropolis.java.

(in-package #:micropolis-cl.engine)

(defparameter +mltdwn-tab+ #(30000 20000 10000))
(defparameter +dis-chance+ #(480 240 60))

(defun do-meltdown (city xpos ypos)
  (let ((rng (city-prng city)))
    (setf (city-meltdown-location city) (make-city-location xpos ypos))
    (make-explosion city (1- xpos) (1- ypos))
    (make-explosion city (1- xpos) (+ ypos 2))
    (make-explosion city (+ xpos 2) (1- ypos))
    (make-explosion city (+ xpos 2) (+ ypos 2))
    (loop for x from (1- xpos) below (+ xpos 3) do
      (loop for y from (1- ypos) below (+ ypos 3) do
        (when (test-bounds city x y)
          (set-tile city x y (+ +fire+ (jrand-next-int rng 4))))))
    (loop repeat 200 do
      (let ((x (+ (- xpos 20) (jrand-next-int rng 41)))
            (y (+ (- ypos 15) (jrand-next-int rng 31))))
        (when (test-bounds city x y)
          (let ((tile (get-tile city x y)))
            (unless (tile-zone-center-p tile)
              (when (or (tile-combustible-p tile) (= tile +dirt+))
                (set-tile city x y +radtile+)))))))
    (fire-city-message city :meltdown-report (make-city-location xpos ypos))))

(defun make-meltdown (city)
  (let ((candidates nil))
    (dotimes (y (city-height city))
      (dotimes (x (city-width city))
        (when (= (get-tile city x y) +nuclear+)
          (push (make-city-location x y) candidates))))
    (setf candidates (nreverse candidates))
    (when (null candidates)
      (return-from make-meltdown nil))
    (let ((p (nth (jrand-next-int (city-prng city) (length candidates)) candidates)))
      (do-meltdown city (city-location-x p) (city-location-y p))
      t)))

(defun make-earthquake (city)
  (let ((rng (city-prng city))
        (cx (city-center-mass-x city))
        (cy (city-center-mass-y city)))
    (fire-city-sound city :explosion-low (make-city-location cx cy))
    (fire-earthquake-started city)
    (fire-city-message city :earthquake-report (make-city-location cx cy))
    (let ((time (+ (jrand-next-int rng 701) 300)))
      (loop repeat time do
        (let ((x (jrand-next-int rng (city-width city)))
              (y (jrand-next-int rng (city-height city))))
          (when (tile-vulnerable-p (get-tile city x y))
            (if (/= (jrand-next-int rng 4) 0)
                (set-tile city x y (+ +rubble+ (jrand-next-int rng 4)))
                (set-tile city x y (+ +fire+ (jrand-next-int rng 8))))))))))

(defun set-fire (city)
  (let* ((rng (city-prng city))
         (x (jrand-next-int rng (city-width city)))
         (y (jrand-next-int rng (city-height city)))
         (tile (get-tile city x y)))
    (when (tile-arsonable-p tile)
      (set-tile city x y (+ +fire+ (jrand-next-int rng 8)))
      (setf (city-crash-location city) (make-city-location x y))
      (fire-city-message city :fire-report (make-city-location x y)))))

(defun make-fire (city)
  (let ((rng (city-prng city)))
    (loop repeat 40 do
      (let* ((x (jrand-next-int rng (city-width city)))
             (y (jrand-next-int rng (city-height city)))
             (tile (get-tile city x y)))
        (when (and (not (tile-zone-center-p tile))
                   (tile-combustible-p tile)
                   (> tile 21)
                   (< tile +lastzone+))
          (set-tile city x y (+ +fire+ (jrand-next-int rng 8)))
          (fire-city-message city :fire-report (make-city-location x y))
          (return))))))

(defun make-monster-at (city xpos ypos)
  (assert (not (has-sprite-p city :god)))
  (%add-sprite city (make-monster-sprite city xpos ypos))
  (fire-city-message city :monster-report (make-city-location xpos ypos)))

(defun make-monster (city)
  (let ((monster (get-sprite city :god)))
    (when monster
      (setf (sprite-sound-count monster) 1
            (sprite-count monster) 1000
            (sprite-flag monster) nil
            (sprite-dest-x monster) (city-pollution-max-x city)
            (sprite-dest-y monster) (city-pollution-max-y city))
      (return-from make-monster)))
  (let ((rng (city-prng city)))
    (loop repeat 300 do
      (let ((x (+ (jrand-next-int rng (- (city-width city) 19)) 10))
            (y (+ (jrand-next-int rng (- (city-height city) 9)) 5)))
        (when (= (get-tile city x y) +river+)
          (make-monster-at city x y)
          (return-from make-monster))))
    (make-monster-at city (truncate (city-width city) 2) (truncate (city-height city) 2))))

(defun make-tornado (city)
  (let ((tornado (get-sprite city :tor)))
    (when tornado
      (setf (sprite-count tornado) 200)
      (return-from make-tornado)))
  (let* ((rng (city-prng city))
         (xpos (+ (jrand-next-int rng (- (city-width city) 19)) 10))
         (ypos (+ (jrand-next-int rng (- (city-height city) 19)) 10)))
    (%add-sprite city (make-tornado-sprite city xpos ypos))
    (fire-city-message city :tornado-report (make-city-location xpos ypos))))

(defun make-flood (city)
  (let ((rng (city-prng city))
        (dx #(0 1 0 -1))
        (dy #(-1 0 1 0)))
    (loop repeat 300 do
      (let* ((x (jrand-next-int rng (city-width city)))
             (y (jrand-next-int rng (city-height city)))
             (tile (get-tile city x y)))
        (when (tile-river-edge-p tile)
          (dotimes (i 4)
            (let ((xx (+ x (aref dx i)))
                  (yy (+ y (aref dy i))))
              (when (test-bounds city xx yy)
                (let ((c (get-tile city xx yy)))
                  (when (tile-floodable-p c)
                    (set-tile city xx yy +flood+)
                    (setf (city-flood-cnt city) 30
                          (city-flood-x city) xx
                          (city-flood-y city) yy)
                    (fire-city-message city :flood-report (make-city-location xx yy))
                    (return-from make-flood)))))))))))

(defun do-disasters (city)
  (when (> (city-flood-cnt city) 0)
    (decf (city-flood-cnt city)))
  (when (city-no-disasters city)
    (return-from do-disasters))
  (let ((rng (city-prng city)))
    (when (/= (jrand-next-int rng (1+ (aref +dis-chance+ (city-game-level city)))) 0)
      (return-from do-disasters))
    (case (jrand-next-int rng 9)
      ((0 1) (set-fire city))
      ((2 3) (make-flood city))
      (4     nil)
      (5     (make-tornado city))
      (6     (make-earthquake city))
      ((7 8) (when (> (city-pollution-average city) 60)
               (make-monster city))))))
