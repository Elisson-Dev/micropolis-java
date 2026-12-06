;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; CLOS sprite hierarchy (Template Method via :around on MOVE-SPRITE) and
;;;; all 7 concrete sprites: Airplane, Helicopter, Ship, Train, Monster,
;;;; Tornado, and Explosion.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Base Sprite Class & Shared Utilities
;;; ============================================================================

(defclass sprite ()
  ((city   :initarg :city   :reader sprite-city)
   (kind   :initarg :kind   :reader sprite-kind   :type keyword)
   (offx   :initarg :offx   :initform 0  :accessor sprite-offx   :type fixnum)
   (offy   :initarg :offy   :initform 0  :accessor sprite-offy   :type fixnum)
   (width  :initarg :width  :initform 32 :accessor sprite-width  :type fixnum)
   (height :initarg :height :initform 32 :accessor sprite-height :type fixnum)
   (frame  :initarg :frame  :initform 0  :accessor sprite-frame  :type fixnum)
   (x      :initarg :x      :initform 0  :accessor sprite-x      :type fixnum)
   (y      :initarg :y      :initform 0  :accessor sprite-y      :type fixnum)
   (last-x :initarg :last-x :initform 0  :accessor sprite-last-x :type fixnum)
   (last-y :initarg :last-y :initform 0  :accessor sprite-last-y :type fixnum)
   (dir    :initarg :dir    :initform 0  :accessor sprite-dir    :type fixnum)))

(defun sprite-visible-p (s)
  (/= (sprite-frame s) 0))

(defun sprite-get-char (s x y)
  (let ((city (sprite-city s))
        (xpos (truncate x 16))
        (ypos (truncate y 16)))
    (if (test-bounds city xpos ypos)
        (get-tile city xpos ypos)
        -1)))

(defparameter +gd-tab+ #(0 3 2 1 3 4 5 7 6 5 7 8 1))

(defun sprite-get-dir (org-x org-y des-x des-y)
  (let* ((disp-x (- des-x org-x))
         (disp-y (- des-y org-y))
         (z (if (< disp-x 0)
                (if (< disp-y 0) 11 8)
                (if (< disp-y 0) 2 5)))
         (ax (abs disp-x))
         (ay (abs disp-y)))
    (cond
      ((< (* ax 2) ay) (incf z))
      ((< (* ay 2) ax) (decf z)))
    (if (<= 1 z 12) (aref +gd-tab+ z) 0)))

(defun sprite-get-dis (x0 y0 x1 y1)
  (+ (abs (- x0 x1)) (abs (- y0 y1))))

(defun sprite-turn-to (p d)
  (when (= p d) (return-from sprite-turn-to p))
  (let ((np (if (< p d)
                (if (< (- d p) 4) (1+ p) (1- p))
                (if (< (- p d) 4) (1- p) (1+ p)))))
    (cond ((> np 8) 1)
          ((< np 1) 8)
          (t np))))

(defun sprite-check-collision (s1 s2)
  (and (sprite-visible-p s1)
       (sprite-visible-p s2)
       (< (sprite-get-dis (sprite-x s1) (sprite-y s1) (sprite-x s2) (sprite-y s2)) 30)))

(defun %add-sprite (city sprite)
  (setf (city-sprites city) (nconc (city-sprites city) (list sprite)))
  sprite)

(defun all-sprites (city)
  (copy-list (city-sprites city)))

(defun get-sprite (city kind)
  (find kind (city-sprites city) :key #'sprite-kind))

(defun has-sprite-p (city kind)
  (not (null (get-sprite city kind))))

(defun sprite-destroy-tile (s xpos ypos)
  (let ((city (sprite-city s)))
    (unless (test-bounds city xpos ypos) (return-from sprite-destroy-tile))
    (let ((tile (get-tile city xpos ypos)))
      (when (>= tile +treebase+)
        (when (tile-bridge-p tile)
          (set-tile city xpos ypos +river+)
          (return-from sprite-destroy-tile))
        (unless (tile-combustible-p tile)
          (return-from sprite-destroy-tile))
        (when (tile-zone-center-p tile)
          (kill-zone city xpos ypos tile)
          (when (> tile +rzb+)
            (make-explosion city xpos ypos)))
        (if (tile-wet-p tile)
            (set-tile city xpos ypos +river+)
            (set-tile city xpos ypos +tinyexp+))))))

(defun explode-sprite (s)
  (let* ((city (sprite-city s))
         (x (sprite-x s))
         (y (sprite-y s))
         (xpos (truncate x 16))
         (ypos (truncate y 16)))
    (setf (sprite-frame s) 0)
    (make-explosion-at city x y)
    (case (sprite-kind s)
      (:air
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :planecrash-report (make-city-location xpos ypos)))
      (:shi
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :shipwreck-report (make-city-location xpos ypos)))
      ((:tra :bus)
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :train-crash-report (make-city-location xpos ypos)))
      (:cop
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :copter-crash-report (make-city-location xpos ypos))))
    (fire-city-sound city :explosion-high (make-city-location xpos ypos))))

;;; Template Method via CLOS :around qualifier
(defgeneric move-sprite (sprite))

(defmethod move-sprite :around ((s sprite))
  (setf (sprite-last-x s) (sprite-x s)
        (sprite-last-y s) (sprite-y s))
  (call-next-method)
  (fire-sprite-moved (sprite-city s) s))

(defun move-objects (city)
  (dolist (s (all-sprites city))
    (move-sprite s)
    (when (= (sprite-frame s) 0)
      (setf (city-sprites city) (delete s (city-sprites city) :count 1)))))

;;; ============================================================================
;;; 1. AirplaneSprite (:air)
;;; ============================================================================

(defparameter +air-cdx+ #(0  0  6  8  6  0 -6 -8 -6  8  8  8))
(defparameter +air-cdy+ #(0 -8 -6  0  6  8  6  0 -6  0  0  0))

(defclass airplane-sprite (sprite)
  ((dest-x :initarg :dest-x :accessor sprite-dest-x :type fixnum)
   (dest-y :initarg :dest-y :accessor sprite-dest-y :type fixnum)))

(defun make-airplane-sprite (city xpos ypos)
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (west-p (> xpos (- (city-width city) 20))))
    (make-instance 'airplane-sprite
                   :city city :kind :air
                   :x x :y y :width 48 :height 48 :offx -24 :offy -24
                   :dest-x (if west-p (- x 200) (+ x 200))
                   :dest-y y
                   :frame (if west-p 7 11))))

(defmethod move-sprite ((s airplane-sprite))
  (let ((city (sprite-city s))
        (z (sprite-frame s)))
    (when (= (mod (city-acycle city) 5) 0)
      (if (> z 8)
          (progn
            (decf z)
            (when (< z 9) (setf z 3))
            (setf (sprite-frame s) z))
          (let ((d (sprite-get-dir (sprite-x s) (sprite-y s)
                                   (sprite-dest-x s) (sprite-dest-y s))))
            (setf z (sprite-turn-to z d)
                  (sprite-frame s) z))))
    (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                             (sprite-dest-x s) (sprite-dest-y s))
             50)
      (setf (sprite-dest-x s) (+ (* (jrand-next-int (city-prng city) (city-width city)) 16) 8)
            (sprite-dest-y s) (+ (* (jrand-next-int (city-prng city) (city-height city)) 16) 8)))
    (unless (city-no-disasters city)
      (let ((explode nil))
        (dolist (other (all-sprites city))
          (when (and (not (eq other s))
                     (member (sprite-kind other) '(:air :cop))
                     (sprite-check-collision s other))
            (explode-sprite other)
            (setf explode t)))
        (when explode
          (explode-sprite s))))
    (incf (sprite-x s) (aref +air-cdx+ z))
    (incf (sprite-y s) (aref +air-cdy+ z))))

;;; ============================================================================
;;; 2. HelicopterSprite (:cop)
;;; ============================================================================

(defparameter +cop-cdx+ #(0  0  3  5  3  0 -3 -5 -3))
(defparameter +cop-cdy+ #(0 -5 -3  0  3  5  3  0 -3))
(defconstant +cop-sound-freq+ 200)

(defclass helicopter-sprite (sprite)
  ((count  :initarg :count  :accessor sprite-count  :type fixnum)
   (dest-x :initarg :dest-x :accessor sprite-dest-x :type fixnum)
   (dest-y :initarg :dest-y :accessor sprite-dest-y :type fixnum)
   (orig-x :initarg :orig-x :accessor sprite-orig-x :type fixnum)
   (orig-y :initarg :orig-y :accessor sprite-orig-y :type fixnum)))

(defun make-helicopter-sprite (city xpos ypos)
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (rng (city-prng city)))
    (make-instance 'helicopter-sprite
                   :city city :kind :cop
                   :x x :y y :width 32 :height 32 :offx -16 :offy -16
                   :dest-x (+ (* (jrand-next-int rng (city-width city)) 16) 8)
                   :dest-y (+ (* (jrand-next-int rng (city-height city)) 16) 8)
                   :orig-x x :orig-y y
                   :count 1500 :frame 5)))

(defmethod redirect-helicopter-to-traffic ((city city) map-x map-y)
  (let ((copter (get-sprite city :cop)))
    (when copter
      (setf (sprite-dest-x copter) map-x
            (sprite-dest-y copter) map-y))))

(defmethod move-sprite ((s helicopter-sprite))
  (let ((city (sprite-city s)))
    (when (> (sprite-count s) 0)
      (decf (sprite-count s)))
    (when (= (sprite-count s) 0)
      (let ((monster (get-sprite city :god))
            (tornado (get-sprite city :tor)))
        (cond
          (monster
           (setf (sprite-dest-x s) (sprite-x monster)
                 (sprite-dest-y s) (sprite-y monster)))
          (tornado
           (setf (sprite-dest-x s) (sprite-x tornado)
                 (sprite-dest-y s) (sprite-y tornado)))
          (t
           (setf (sprite-dest-x s) (sprite-orig-x s)
                 (sprite-dest-y s) (sprite-orig-y s)))))
      (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                               (sprite-orig-x s) (sprite-orig-y s))
               30)
        (setf (sprite-frame s) 0)
        (return-from move-sprite)))
    (when (= (mod (city-acycle city) +cop-sound-freq+) 0)
      (let ((xpos (truncate (sprite-x s) 16))
            (ypos (truncate (sprite-y s) 16)))
        (when (and (> (get-traffic-density city xpos ypos) 170)
                   (= (jrand-next-int (city-prng city) 8) 0))
          (fire-city-message city :heavy-traffic-report (make-city-location xpos ypos))
          (fire-city-sound city :heavytraffic (make-city-location xpos ypos)))))
    (let ((z (sprite-frame s)))
      (when (= (mod (city-acycle city) 3) 0)
        (let ((d (sprite-get-dir (sprite-x s) (sprite-y s)
                                 (sprite-dest-x s) (sprite-dest-y s))))
          (setf z (sprite-turn-to z d)
                (sprite-frame s) z)))
      (incf (sprite-x s) (aref +cop-cdx+ z))
      (incf (sprite-y s) (aref +cop-cdy+ z)))))

;;; ============================================================================
;;; 3. ShipSprite (:shi)
;;; ============================================================================

(defconstant +ship-north-edge+ 5)
(defconstant +ship-east-edge+  7)
(defconstant +ship-south-edge+ 1)
(defconstant +ship-west-edge+  3)

(defparameter +ship-bdx+ #(0  0  1  1  1  0 -1 -1 -1))
(defparameter +ship-bdy+ #(0 -1 -1  0  1  1  1  0 -1))
(defparameter +ship-bpx+ #(0  0  2  2  2  0 -2 -2 -2))
(defparameter +ship-bpy+ #(0 -2 -2  0  2  2  2  0 -2))
(defparameter +bt-clr-tab+
  (vector +river+ +channel+ +powerbase+ (1+ +powerbase+)
          +railbase+ (1+ +railbase+) +brwh+ +brwv+))

(defclass ship-sprite (sprite)
  ((new-dir     :initarg :new-dir     :accessor sprite-new-dir     :type fixnum)
   (count       :initarg :count       :accessor sprite-count       :type fixnum)
   (sound-count :initarg :sound-count :initform 0 :accessor sprite-sound-count :type fixnum)))

(defun make-ship-sprite (city xpos ypos edge)
  (make-instance 'ship-sprite
                 :city city :kind :shi
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 48 :height 48 :offx -24 :offy -24
                 :frame edge :new-dir edge :dir 10 :count 1 :sound-count 0))

(defun %ship-try-other (tile old-dir new-dir)
  (let ((z (+ old-dir 4)))
    (when (> z 8) (decf z 8))
    (and (= new-dir z)
         (or (= tile +powerbase+) (= tile (1+ +powerbase+))
             (= tile +railbase+)  (= tile (1+ +railbase+))))))

(defmethod move-sprite ((s ship-sprite))
  (let ((city (sprite-city s))
        (tile +river+))
    (decf (sprite-sound-count s))
    (when (<= (sprite-sound-count s) 0)
      (when (= (jrand-next-int (city-prng city) 4) 0)
        (fire-city-sound city :honkhonk-low
                         (make-city-location (truncate (sprite-x s) 16)
                                             (truncate (sprite-y s) 16))))
      (setf (sprite-sound-count s) 200))
    (decf (sprite-count s))
    (if (<= (sprite-count s) 0)
        (progn
          (setf (sprite-count s) 9)
          (when (/= (sprite-new-dir s) (sprite-frame s))
            (setf (sprite-frame s) (sprite-turn-to (sprite-frame s) (sprite-new-dir s)))
            (return-from move-sprite))
          (let ((tem (jrand-next-int (city-prng city) 8))
                (found-dir nil))
            (loop for pem from tem below (+ tem 8) do
              (let ((z (1+ (mod pem 8))))
                (unless (= z (sprite-dir s))
                  (let ((xpos (+ (truncate (sprite-x s) 16) (aref +ship-bdx+ z)))
                        (ypos (+ (truncate (sprite-y s) 16) (aref +ship-bdy+ z))))
                    (when (test-bounds city xpos ypos)
                      (setf tile (get-tile city xpos ypos))
                      (when (or (= tile +channel+) (= tile +brwh+) (= tile +brwv+)
                                (%ship-try-other tile (sprite-dir s) z))
                        (setf (sprite-new-dir s) z
                              (sprite-frame s) (sprite-turn-to (sprite-frame s) z))
                        (let ((opp (+ z 4)))
                          (when (> opp 8) (decf opp 8))
                          (setf (sprite-dir s) opp))
                        (setf found-dir t)
                        (return)))))))
            (unless found-dir
              (setf (sprite-dir s) 10
                    (sprite-new-dir s) (1+ (jrand-next-int (city-prng city) 8))))))
        (let ((z (sprite-frame s)))
          (when (= z (sprite-new-dir s))
            (incf (sprite-x s) (aref +ship-bpx+ z))
            (incf (sprite-y s) (aref +ship-bpy+ z)))))
    (unless (test-bounds city (truncate (sprite-x s) 16) (truncate (sprite-y s) 16))
      (setf (sprite-frame s) 0)
      (return-from move-sprite))
    (unless (find tile +bt-clr-tab+)
      (unless (city-no-disasters city)
        (explode-sprite s)
        (sprite-destroy-tile s (truncate (sprite-x s) 16) (truncate (sprite-y s) 16))))))

;;; ============================================================================
;;; 4. TrainSprite (:tra)
;;; ============================================================================

(defparameter +tra-cx+ #(0 16 0 -16))
(defparameter +tra-cy+ #(-16 0 16 0))
(defparameter +tra-dx+ #(0 4 0 -4 0))
(defparameter +tra-dy+ #(-4 0 4 0 0))
(defparameter +train-pic2+ #(1 2 1 2 5))
(defconstant +tra-dir-none+ 4)

(defclass train-sprite (sprite) ())

(defun make-train-sprite (city xpos ypos)
  (make-instance 'train-sprite
                 :city city :kind :tra
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 32 :height 32 :offx -16 :offy -16
                 :frame 0 :dir +tra-dir-none+))

(defmethod move-sprite ((s train-sprite))
  (let ((city (sprite-city s)))
    (when (or (= (sprite-frame s) 3) (= (sprite-frame s) 4))
      (setf (sprite-frame s) (aref +train-pic2+ (sprite-dir s))))
    (incf (sprite-x s) (aref +tra-dx+ (sprite-dir s)))
    (incf (sprite-y s) (aref +tra-dy+ (sprite-dir s)))
    (when (= (mod (city-acycle city) 4) 0)
      (setf (sprite-x s) (+ (* (truncate (sprite-x s) 16) 16) 8)
            (sprite-y s) (+ (* (truncate (sprite-y s) 16) 16) 8))
      (let ((d1 (jrand-next-int (city-prng city) 4)))
        (loop for z from d1 below (+ d1 4) do
          (let ((d2 (mod z 4)))
            (unless (and (/= (sprite-dir s) +tra-dir-none+)
                         (= d2 (mod (+ (sprite-dir s) 2) 4)))
              (let ((c (sprite-get-char s (+ (sprite-x s) (aref +tra-cx+ d2))
                                          (+ (sprite-y s) (aref +tra-cy+ d2)))))
                (when (or (<= +railbase+ c +lastrail+)
                          (= c +railvpowerh+)
                          (= c +railhpowerv+))
                  (if (and (/= (sprite-dir s) d2) (/= (sprite-dir s) +tra-dir-none+))
                      (setf (sprite-frame s) (if (= (+ (sprite-dir s) d2) 3) 3 4))
                      (setf (sprite-frame s) (aref +train-pic2+ d2)))
                  (when (or (= c +railbase+) (= c (1+ +railbase+)))
                    (setf (sprite-frame s) 5))
                  (setf (sprite-dir s) d2)
                  (return-from move-sprite))))))
        (when (= (sprite-dir s) +tra-dir-none+)
          (setf (sprite-frame s) 0)
          (return-from move-sprite))
        (setf (sprite-dir s) +tra-dir-none+)))))

;;; ============================================================================
;;; 5. MonsterSprite (:god)
;;; ============================================================================

(defparameter +god-gx+ #(2 2 -2 -2 0))
(defparameter +god-gy+ #(-2 2 2 -2 0))
(defparameter +god-nd1+ #(0 1 2 3))
(defparameter +god-nd2+ #(1 2 3 0))
(defparameter +god-nn1+ #(2 5 8 11))
(defparameter +god-nn2+ #(11 2 5 8))

(defclass monster-sprite (sprite)
  ((count       :initarg :count       :accessor sprite-count       :type fixnum)
   (sound-count :initarg :sound-count :initform 0 :accessor sprite-sound-count :type fixnum)
   (dest-x      :initarg :dest-x      :accessor sprite-dest-x      :type fixnum)
   (dest-y      :initarg :dest-y      :accessor sprite-dest-y      :type fixnum)
   (orig-x      :initarg :orig-x      :accessor sprite-orig-x      :type fixnum)
   (orig-y      :initarg :orig-y      :accessor sprite-orig-y      :type fixnum)
   (step        :initarg :step        :initform 1 :accessor sprite-step :type fixnum)
   (flag        :initarg :flag        :initform nil :accessor sprite-flag :type boolean)))

(defun make-monster-sprite (city xpos ypos)
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (p (location-of-max-pollution city))
         (frame (if (> xpos (truncate (city-width city) 2))
                    (if (> ypos (truncate (city-height city) 2)) 10 7)
                    (if (> ypos (truncate (city-height city) 2)) 1 4))))
    (make-instance 'monster-sprite
                   :city city :kind :god
                   :x x :y y :width 48 :height 48 :offx -24 :offy -24
                   :orig-x x :orig-y y
                   :dest-x (+ (* (city-location-x p) 16) 8)
                   :dest-y (+ (* (city-location-y p) 16) 8)
                   :count 1000 :frame frame :flag nil :step 1)))

(defmethod move-sprite ((s monster-sprite))
  (when (= (sprite-frame s) 0) (return-from move-sprite))
  (let ((city (sprite-city s)))
    (when (> (sprite-sound-count s) 0)
      (decf (sprite-sound-count s)))
    (let* ((d (truncate (1- (sprite-frame s)) 3))
           (z (mod (1- (sprite-frame s)) 3)))
      (if (< d 4)
          (progn
            (when (= z 2) (setf (sprite-step s) -1))
            (when (= z 0) (setf (sprite-step s) 1))
            (incf z (sprite-step s))
            (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                                     (sprite-dest-x s) (sprite-dest-y s))
                     60)
              (if (not (sprite-flag s))
                  (setf (sprite-flag s) t
                        (sprite-dest-x s) (sprite-orig-x s)
                        (sprite-dest-y s) (sprite-orig-y s))
                  (progn
                    (setf (sprite-frame s) 0)
                    (return-from move-sprite))))
            (let ((c (truncate (1- (sprite-get-dir (sprite-x s) (sprite-y s)
                                                   (sprite-dest-x s) (sprite-dest-y s)))
                               2)))
              (when (and (/= c d) (= (jrand-next-int (city-prng city) 11) 0))
                (setf z (if (= (jrand-next-int (city-prng city) 2) 0)
                            (aref +god-nd1+ d)
                            (aref +god-nd2+ d))
                      d 4)
                (when (= (sprite-sound-count s) 0)
                  (fire-city-sound city :monster
                                   (make-city-location (truncate (sprite-x s) 16)
                                                       (truncate (sprite-y s) 16)))
                  (setf (sprite-sound-count s) (+ 50 (jrand-next-int (city-prng city) 101)))))))
          (let ((z2 (mod (- (sprite-frame s) 13) 4)))
            (if (= (jrand-next-int (city-prng city) 4) 0)
                (let ((nf (if (= (jrand-next-int (city-prng city) 2) 0)
                              (aref +god-nn1+ z2)
                              (aref +god-nn2+ z2))))
                  (setf d (truncate (1- nf) 3)
                        z (mod (1- nf) 3)))
                (setf d 4))))
      (setf (sprite-frame s) (1+ (+ (* d 3) z)))
      (incf (sprite-x s) (aref +god-gx+ d))
      (incf (sprite-y s) (aref +god-gy+ d))
      (when (> (sprite-count s) 0) (decf (sprite-count s)))
      (when (= (sprite-get-char s (sprite-x s) (sprite-y s)) -1)
        (setf (sprite-frame s) 0))
      (dolist (other (all-sprites city))
        (when (and (sprite-check-collision s other)
                   (member (sprite-kind other) '(:air :cop :shi :tra)))
          (explode-sprite other)))
      (sprite-destroy-tile s (truncate (sprite-x s) 16) (truncate (sprite-y s) 16)))))

;;; ============================================================================
;;; 6. TornadoSprite (:tor)
;;; ============================================================================

(defparameter +tor-cdx+ #(2 3 2 0 -2 -3))
(defparameter +tor-cdy+ #(-2 0 2 3 2 0))

(defclass tornado-sprite (sprite)
  ((flag  :initarg :flag  :initform nil :accessor sprite-flag  :type boolean)
   (count :initarg :count :initform 200 :accessor sprite-count :type fixnum)))

(defun make-tornado-sprite (city xpos ypos)
  (make-instance 'tornado-sprite
                 :city city :kind :tor
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 48 :height 48 :offx -24 :offy -40
                 :frame 1 :count 200 :flag nil))

(defmethod move-sprite ((s tornado-sprite))
  (let ((city (sprite-city s))
        (z (sprite-frame s)))
    (if (= z 2)
        (setf z (if (sprite-flag s) 3 1))
        (setf (sprite-flag s) (= z 1)
              z 2))
    (when (> (sprite-count s) 0) (decf (sprite-count s)))
    (setf (sprite-frame s) z)
    (dolist (other (all-sprites city))
      (when (and (sprite-check-collision s other)
                 (member (sprite-kind other) '(:air :cop :shi :tra)))
        (explode-sprite other)))
    (let ((zz (jrand-next-int (city-prng city) (length +tor-cdx+))))
      (incf (sprite-x s) (aref +tor-cdx+ zz))
      (incf (sprite-y s) (aref +tor-cdy+ zz)))
    (let ((tx (truncate (sprite-x s) 16))
          (ty (truncate (sprite-y s) 16)))
      (unless (test-bounds city tx ty)
        (setf (sprite-frame s) 0)
        (return-from move-sprite))
      (when (and (= (sprite-count s) 0)
                 (= (jrand-next-int (city-prng city) 501) 0))
        (setf (sprite-frame s) 0)
        (return-from move-sprite))
      (sprite-destroy-tile s tx ty))))

;;; ============================================================================
;;; 7. ExplosionSprite (:exp)
;;; ============================================================================

(defclass explosion-sprite (sprite) ())

(defun make-explosion-sprite (city x y)
  (make-instance 'explosion-sprite
                 :city city :kind :exp
                 :x x :y y :width 48 :height 48 :offx -24 :offy -24
                 :frame 1))

(defun %exp-start-fire (city xpos ypos)
  (when (test-bounds city xpos ypos)
    (let ((tile (get-tile city xpos ypos)))
      (when (and (or (tile-combustible-p tile) (= tile +dirt+))
                 (not (tile-zone-center-p tile)))
        (set-tile city xpos ypos (+ +fire+ (jrand-next-int (city-prng city) 4)))))))

(defmethod move-sprite ((s explosion-sprite))
  (let ((city (sprite-city s))
        (tx (truncate (sprite-x s) 16))
        (ty (truncate (sprite-y s) 16)))
    (when (= (mod (city-acycle city) 2) 0)
      (when (= (sprite-frame s) 1)
        (fire-city-sound city :explosion-high (make-city-location tx ty))
        (fire-city-message city :explosion-report (make-city-location tx ty)))
      (incf (sprite-frame s)))
    (when (> (sprite-frame s) 6)
      (setf (sprite-frame s) 0)
      (%exp-start-fire city tx ty)
      (%exp-start-fire city (1- tx) (1- ty))
      (%exp-start-fire city (1+ tx) (1- ty))
      (%exp-start-fire city (1- tx) (1+ ty))
      (%exp-start-fire city (1+ tx) (1+ ty)))))

;;; ============================================================================
;;; Sprite Spawners (called by Micropolis / MapScanner / TerrainBehavior)
;;; ============================================================================

(defun make-explosion-at (city x y)
  (%add-sprite city (make-explosion-sprite city x y)))

(defun make-explosion (city xpos ypos)
  (make-explosion-at city (+ (* xpos 16) 8) (+ (* ypos 16) 8)))

(defun make-ship-at (city xpos ypos edge)
  (assert (not (has-sprite-p city :shi)))
  (%add-sprite city (make-ship-sprite city xpos ypos edge)))

(defun generate-ship (city)
  (let ((edge (jrand-next-int (city-prng city) 4))
        (w (city-width city))
        (h (city-height city)))
    (cond
      ((= edge 0)
       (loop for x from 4 below (- w 2) do
         (when (= (get-tile city x 0) +channel+)
           (make-ship-at city x 0 +ship-north-edge+)
           (return-from generate-ship))))
      ((= edge 1)
       (loop for y from 1 below (- h 2) do
         (when (= (get-tile city 0 y) +channel+)
           ;; Preserves MicropolisJ line 2045 exact edge value
           (make-ship-at city 0 y +ship-east-edge+)
           (return-from generate-ship))))
      ((= edge 2)
       (loop for x from 4 below (- w 2) do
         (when (= (get-tile city x (1- h)) +channel+)
           (make-ship-at city x (1- h) +ship-south-edge+)
           (return-from generate-ship))))
      (t
       (loop for y from 1 below (- h 2) do
         (when (= (get-tile city (1- w) y) +channel+)
           (make-ship-at city (1- w) y +ship-east-edge+)
           (return-from generate-ship)))))))

(defun generate-copter (city xpos ypos)
  (unless (has-sprite-p city :cop)
    (%add-sprite city (make-helicopter-sprite city xpos ypos))))

(defun generate-plane (city xpos ypos)
  (unless (has-sprite-p city :air)
    (%add-sprite city (make-airplane-sprite city xpos ypos))))

(defun generate-train (city xpos ypos)
  (when (and (> (city-total-pop city) 20)
             (not (has-sprite-p city :tra))
             (= (jrand-next-int (city-prng city) 26) 0))
    (%add-sprite city (make-train-sprite city xpos ypos))))
