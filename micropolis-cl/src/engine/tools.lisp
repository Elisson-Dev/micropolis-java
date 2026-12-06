;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Transactional Command/Staging-Preview tool subsystem matching
;;;; ToolEffectIfc, ToolPreview, ToolEffect, TranslatedToolEffect, ToolStroke,
;;;; BuildingTool, RoadLikeTool, and Bulldozer.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; ToolEffect protocol
;;; ============================================================================

(defgeneric tool-get-tile (eff dx dy))
(defgeneric tool-set-tile (eff dx dy tile-value))
(defgeneric tool-spend (eff amount))
(defgeneric tool-make-sound (eff dx dy sound))
(defgeneric tool-set-result (eff result))

;;; ============================================================================
;;; ToolPreview (dynamically expanding staging buffer)
;;; ============================================================================

(defstruct sound-info
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (sound nil :type keyword))

(defclass tool-preview ()
  ((offset-x :initform 0 :accessor tool-preview-offset-x :type fixnum)
   (offset-y :initform 0 :accessor tool-preview-offset-y :type fixnum)
   (width    :initform 0 :accessor tool-preview-width :type fixnum)
   (height   :initform 0 :accessor tool-preview-height :type fixnum)
   (tiles    :initform nil :accessor tool-preview-tiles)
   (cost     :initform 0 :accessor tool-preview-cost :type fixnum)
   (result   :initform :none :accessor tool-preview-result :type keyword)
   (sounds   :initform nil :accessor tool-preview-sounds :type list)))

(defun make-tool-preview ()
  (make-instance 'tool-preview))

(defun tool-preview-bounds (pv)
  (make-city-rect (- (tool-preview-offset-x pv))
                  (- (tool-preview-offset-y pv))
                  (tool-preview-width pv)
                  (tool-preview-height pv)))

(defun %tool-preview-in-range-p (pv dx dy)
  (let ((ix (+ (tool-preview-offset-x pv) dx))
        (iy (+ (tool-preview-offset-y pv) dy)))
    (and (<= 0 iy) (< iy (tool-preview-height pv))
         (<= 0 ix) (< ix (tool-preview-width pv)))))

(defun %tool-preview-expand-to (pv dx dy)
  (when (or (null (tool-preview-tiles pv)) (zerop (tool-preview-height pv)))
    (setf (tool-preview-tiles pv)
          (make-array '(1 1) :element-type '(signed-byte 16) :initial-element +clear+)
          (tool-preview-width pv) 1
          (tool-preview-height pv) 1
          (tool-preview-offset-x pv) (- dx)
          (tool-preview-offset-y pv) (- dy))
    (return-from %tool-preview-expand-to))
  (let* ((ox (tool-preview-offset-x pv))
         (oy (tool-preview-offset-y pv))
         (old-w (tool-preview-width pv))
         (old-h (tool-preview-height pv))
         (add-left (max 0 (- (+ ox dx))))
         (add-right (max 0 (- (1+ (+ ox dx)) old-w)))
         (add-top (max 0 (- (+ oy dy))))
         (add-bottom (max 0 (- (1+ (+ oy dy)) old-h))))
    (when (or (> add-left 0) (> add-right 0) (> add-top 0) (> add-bottom 0))
      (let* ((new-w (+ old-w add-left add-right))
             (new-h (+ old-h add-top add-bottom))
             (old-arr (tool-preview-tiles pv))
             (new-arr (make-array (list new-h new-w)
                                  :element-type '(signed-byte 16)
                                  :initial-element +clear+)))
        (dotimes (y old-h)
          (dotimes (x old-w)
            (setf (aref new-arr (+ y add-top) (+ x add-left))
                  (aref old-arr y x))))
        (setf (tool-preview-tiles pv) new-arr
              (tool-preview-width pv) new-w
              (tool-preview-height pv) new-h
              (tool-preview-offset-x pv) (+ ox add-left)
              (tool-preview-offset-y pv) (+ oy add-top))))))

(defmethod tool-get-tile ((pv tool-preview) dx dy)
  (if (%tool-preview-in-range-p pv dx dy)
      (aref (tool-preview-tiles pv)
            (+ (tool-preview-offset-y pv) dy)
            (+ (tool-preview-offset-x pv) dx))
      +clear+))

(defmethod tool-set-tile ((pv tool-preview) dx dy tile-value)
  (%tool-preview-expand-to pv dx dy)
  (setf (aref (tool-preview-tiles pv)
              (+ (tool-preview-offset-y pv) dy)
              (+ (tool-preview-offset-x pv) dx))
        tile-value))

(defmethod tool-spend ((pv tool-preview) amount)
  (incf (tool-preview-cost pv) amount))

(defmethod tool-make-sound ((pv tool-preview) dx dy sound)
  (setf (tool-preview-sounds pv)
        (nconc (tool-preview-sounds pv) (list (make-sound-info :x dx :y dy :sound sound)))))

(defmethod tool-set-result ((pv tool-preview) result)
  (setf (tool-preview-result pv) result))

;;; ============================================================================
;;; ToolEffect (read-your-own-writes transaction + atomic commit)
;;; ============================================================================

(defclass tool-effect ()
  ((city :initarg :city :reader tool-effect-city)
   (preview :initform (make-tool-preview) :reader tool-effect-preview)
   (origin-x :initarg :origin-x :initform 0 :reader tool-effect-origin-x :type fixnum)
   (origin-y :initarg :origin-y :initform 0 :reader tool-effect-origin-y :type fixnum)))

(defun make-tool-effect (city &optional (origin-x 0) (origin-y 0))
  (make-instance 'tool-effect :city city :origin-x origin-x :origin-y origin-y))

(defmethod tool-get-tile ((eff tool-effect) dx dy)
  (let ((c (tool-get-tile (tool-effect-preview eff) dx dy)))
    (if (/= c +clear+)
        c
        (let ((city (tool-effect-city eff))
              (x (+ (tool-effect-origin-x eff) dx))
              (y (+ (tool-effect-origin-y eff) dy)))
          (if (test-bounds city x y)
              (get-tile city x y)
              +dirt+)))))

(defmethod tool-set-tile ((eff tool-effect) dx dy tile-value)
  (tool-set-tile (tool-effect-preview eff) dx dy tile-value))

(defmethod tool-spend ((eff tool-effect) amount)
  (tool-spend (tool-effect-preview eff) amount))

(defmethod tool-make-sound ((eff tool-effect) dx dy sound)
  (tool-make-sound (tool-effect-preview eff) dx dy sound))

(defmethod tool-set-result ((eff tool-effect) result)
  (tool-set-result (tool-effect-preview eff) result))

(defun commit-tool-effect (eff)
  "Atomically validates bounds and funds, then commits staged tiles, sounds, and cost."
  (let* ((city (tool-effect-city eff))
         (pv (tool-effect-preview eff))
         (ox (tool-effect-origin-x eff))
         (oy (tool-effect-origin-y eff))
         (px (tool-preview-offset-x pv))
         (py (tool-preview-offset-y pv))
         (pw (tool-preview-width pv))
         (ph (tool-preview-height pv)))
    (when (and (> pw 0) (> ph 0)
               (or (< (- ox px) 0)
                   (> (+ (- ox px) pw) (city-width city))
                   (< (- oy py) 0)
                   (> (+ (- oy py) ph) (city-height city))))
      (return-from commit-tool-effect :uh-oh))
    (when (< (city-budget-total-funds (city-budget city)) (tool-preview-cost pv))
      (return-from commit-tool-effect :insufficient-funds))
    (let ((any-found nil)
          (tiles (tool-preview-tiles pv)))
      (when tiles
        (dotimes (y ph)
          (dotimes (x pw)
            (let ((c (aref tiles y x)))
              (when (/= c +clear+)
                (set-tile city (+ ox x (- px)) (+ oy y (- py)) c)
                (setf any-found t))))))
      (dolist (si (tool-preview-sounds pv))
        (fire-city-sound city (sound-info-sound si)
                         (make-city-location (sound-info-x si) (sound-info-y si))))
      (if (and any-found (/= (tool-preview-cost pv) 0))
          (progn
            (spend-funds city (tool-preview-cost pv))
            :success)
          (tool-preview-result pv)))))

;;; ============================================================================
;;; TranslatedToolEffect (Coordinate Decorator)
;;; ============================================================================

(defclass translated-tool-effect ()
  ((base :initarg :base :reader translated-base)
   (dx :initarg :dx :reader translated-dx :type fixnum)
   (dy :initarg :dy :reader translated-dy :type fixnum)))

(defun make-translated-tool-effect (base dx dy)
  (make-instance 'translated-tool-effect :base base :dx dx :dy dy))

(defmacro with-translated-effect ((var base dx dy) &body body)
  `(let ((,var (make-translated-tool-effect ,base ,dx ,dy)))
     ,@body))

(defmethod tool-get-tile ((eff translated-tool-effect) x y)
  (tool-get-tile (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff))))

(defmethod tool-set-tile ((eff translated-tool-effect) x y tile-value)
  (tool-set-tile (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff)) tile-value))

(defmethod tool-make-sound ((eff translated-tool-effect) x y sound)
  (tool-make-sound (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff)) sound))

(defmethod tool-spend ((eff translated-tool-effect) amount)
  (tool-spend (translated-base eff) amount))

(defmethod tool-set-result ((eff translated-tool-effect) result)
  (tool-set-result (translated-base eff) result))

(defun effect-tile-dozeable-p (eff)
  "Matches Micropolis.isTileDozeable(ToolEffectIfc eff)."
  (let* ((my-tile (tool-get-tile eff 0 0))
         (ts (get-tile-spec my-tile)))
    (cond
      ((null ts) nil)
      ((tile-spec-can-bulldoze ts) t)
      ((tile-spec-owner ts)
       (let ((base-tile (tool-get-tile eff (- (tile-spec-owner-offset-x ts))
                                           (- (tile-spec-owner-offset-y ts)))))
         (/= (tile-spec-tile-number (tile-spec-owner ts)) base-tile)))
      (t nil))))

;;; ============================================================================
;;; ToolStroke hierarchy (base, BuildingTool, RoadLikeTool, Bulldozer)
;;; ============================================================================

(defclass tool-stroke ()
  ((city :initarg :city :reader tool-stroke-city)
   (tool :initarg :tool :reader tool-stroke-tool :type keyword)
   (xpos :initarg :xpos :accessor tool-stroke-xpos :type fixnum)
   (ypos :initarg :ypos :accessor tool-stroke-ypos :type fixnum)
   (xdest :initarg :xdest :accessor tool-stroke-xdest :type fixnum)
   (ydest :initarg :ydest :accessor tool-stroke-ydest :type fixnum)
   (in-preview :initform nil :accessor tool-stroke-in-preview :type boolean)))

(defclass building-tool (tool-stroke) ())
(defclass road-like-tool (tool-stroke) ())
(defclass bulldozer-tool (tool-stroke) ())

(defun begin-tool-stroke (city tool xpos ypos)
  "Factory Method matching MicropolisTool.beginStroke."
  (let ((cls (case tool
               (:bulldozer 'bulldozer-tool)
               ((:wire :roads :rail) 'road-like-tool)
               ((:fire :police :stadium :seaport :powerplant :nuclear :airport) 'building-tool)
               (otherwise 'tool-stroke))))
    (make-instance cls :city city :tool tool :xpos xpos :ypos ypos :xdest xpos :ydest ypos)))

(defgeneric drag-tool-to (stroke xdest ydest))
(defgeneric tool-stroke-bounds (stroke))
(defgeneric apply-tool-area (stroke eff))
(defgeneric apply-tool-1 (stroke eff))

(defmethod drag-tool-to ((s tool-stroke) xdest ydest)
  (setf (tool-stroke-xdest s) xdest
        (tool-stroke-ydest s) ydest)
  s)

(defmethod drag-tool-to ((s building-tool) xdest ydest)
  (setf (tool-stroke-xpos s) xdest
        (tool-stroke-ypos s) ydest
        (tool-stroke-xdest s) xdest
        (tool-stroke-ydest s) ydest)
  s)

(defun tool-stroke-location (stroke)
  (make-city-location (tool-stroke-xpos stroke) (tool-stroke-ypos stroke)))

(defmethod tool-stroke-bounds ((s tool-stroke))
  (let* ((tool (tool-stroke-tool s))
         (tw (tool-width tool))
         (th (tool-height tool))
         (xpos (tool-stroke-xpos s))
         (ypos (tool-stroke-ypos s))
         (xdest (tool-stroke-xdest s))
         (ydest (tool-stroke-ydest s))
         (rx (if (>= tw 3) (1- xpos) xpos))
         (rw 0)
         (ry (if (>= th 3) (1- ypos) ypos))
         (rh 0))
    (if (>= xdest xpos)
        (setf rw (* (1+ (truncate (- xdest xpos) tw)) tw))
        (progn
          (setf rw (* (1+ (truncate (- xpos xdest) tw)) th))
          (incf rx (- tw rw))))
    (if (>= ydest ypos)
        (setf rh (* (1+ (truncate (- ydest ypos) th)) th))
        (progn
          (setf rh (* (1+ (truncate (- ypos ydest) th)) th))
          (incf ry (- th rh))))
    (make-city-rect rx ry rw rh)))

(defmethod tool-stroke-bounds ((s road-like-tool))
  (let ((xpos (tool-stroke-xpos s))
        (ypos (tool-stroke-ypos s))
        (xdest (tool-stroke-xdest s))
        (ydest (tool-stroke-ydest s)))
    (if (>= (abs (- xdest xpos)) (abs (- ydest ypos)))
        (make-city-rect (min xpos xdest) ypos (1+ (abs (- xdest xpos))) 1)
        (make-city-rect xpos (min ypos ydest) 1 (1+ (abs (- ydest ypos)))))))

(defun get-tool-preview (stroke)
  (let ((eff (make-tool-effect (tool-stroke-city stroke))))
    (setf (tool-stroke-in-preview stroke) t)
    (unwind-protect
         (apply-tool-area stroke eff)
      (setf (tool-stroke-in-preview stroke) nil))
    (tool-effect-preview eff)))

(defun apply-tool-stroke (stroke)
  (let ((eff (make-tool-effect (tool-stroke-city stroke))))
    (apply-tool-area stroke eff)
    (commit-tool-effect eff)))

(defun apply-tool (city tool xpos ypos)
  "Convenience single-point tool application matching MicropolisTool.apply."
  (apply-tool-stroke (begin-tool-stroke city tool xpos ypos)))

;;; ============================================================================
;;; Auto-connection helpers: fix-single, fix-zone, fix-border
;;; ============================================================================

(defun fix-single (eff)
  (let ((tile (tool-get-tile eff 0 0)))
    (cond
      ((tile-road-dynamic-p tile)
       (let ((adj 0))
         (when (road-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (road-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (road-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (road-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +road-table+ adj))))
      ((tile-rail-dynamic-p tile)
       (let ((adj 0))
         (when (rail-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (rail-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (rail-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (rail-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +rail-table+ adj))))
      ((tile-wire-dynamic-p tile)
       (let ((adj 0))
         (when (wire-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (wire-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (wire-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (wire-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +wire-table+ adj)))))))

(defun fix-zone (eff)
  (fix-single eff)
  (with-translated-effect (e eff 0 -1) (fix-single e))
  (with-translated-effect (e eff -1 0) (fix-single e))
  (with-translated-effect (e eff 1 0)  (fix-single e))
  (with-translated-effect (e eff 0 1)  (fix-single e)))

(defun fix-border (eff width height)
  (dotimes (x width)
    (with-translated-effect (e eff x 0) (fix-zone e))
    (with-translated-effect (e eff x (1- height)) (fix-zone e)))
  (loop for y from 1 below (1- height) do
    (with-translated-effect (e eff 0 y) (fix-zone e))
    (with-translated-effect (e eff (1- width) y) (fix-zone e))))

;;; ============================================================================
;;; Base ToolStroke: zones & parks
;;; ============================================================================

(defun %apply-zone (stroke eff base)
  (assert (tile-zone-center-p base))
  (let* ((city (tool-stroke-city stroke))
         (bi (tile-spec-building-info (get-tile-spec base)))
         (cost (tool-cost (tool-stroke-tool stroke)))
         (can-build t))
    (unless bi (error "Cannot apply-zone to #~D" base))
    (let ((w (building-info-width bi))
          (h (building-info-height bi))
          (members (building-info-members bi)))
      (dotimes (row h)
        (dotimes (col w)
          (let ((tv (logand (tool-get-tile eff col row) +lomask+)))
            (when (/= tv +dirt+)
              (if (and (city-auto-bulldoze city) (can-auto-bulldoze-z-p tv))
                  (incf cost)
                  (setf can-build nil))))))
      (unless can-build
        (tool-set-result eff :uh-oh)
        (return-from %apply-zone nil))
      (tool-spend eff cost)
      (let ((idx 0))
        (dotimes (row h)
          (dotimes (col w)
            (tool-set-tile eff col row (aref members idx))
            (incf idx))))
      (fix-border eff w h)
      t)))

(defun %apply-park-tool (stroke eff)
  (let* ((city (tool-stroke-city stroke))
         (cost (tool-cost (tool-stroke-tool stroke)))
         (cur (tool-get-tile eff 0 0)))
    (when (/= cur +dirt+)
      (unless (city-auto-bulldoze city)
        (tool-set-result eff :uh-oh)
        (return-from %apply-park-tool nil))
      (if (tile-rubble-p cur)
          (incf cost)
          (progn
            (tool-set-result eff :uh-oh)
            (return-from %apply-park-tool nil))))
    (let* ((z (if (tool-stroke-in-preview stroke)
                  0
                  (jrand-next-int (city-prng city) 5)))
           (tile (if (< z 4) (+ +woods2+ z) +fountain+)))
      (tool-spend eff cost)
      (tool-set-tile eff 0 0 tile)
      t)))

(defmethod apply-tool-area ((s tool-stroke) eff)
  (let* ((r (tool-stroke-bounds s))
         (tw (tool-width (tool-stroke-tool s)))
         (th (tool-height (tool-stroke-tool s))))
    (loop for i from 0 below (city-rect-height r) by th do
      (loop for j from 0 below (city-rect-width r) by tw do
        (with-translated-effect (sub eff (+ (city-rect-x r) j) (+ (city-rect-y r) i))
          (apply-tool-1 s sub))))))

(defmethod apply-tool-1 ((s tool-stroke) eff)
  (ecase (tool-stroke-tool s)
    (:park        (%apply-park-tool s eff))
    (:residential (%apply-zone s eff +resclr+))
    (:commercial  (%apply-zone s eff +comclr+))
    (:industrial  (%apply-zone s eff +indclr+))))

(defmethod apply-tool-1 ((s building-tool) eff)
  (ecase (tool-stroke-tool s)
    (:fire       (%apply-zone s eff +firestation+))
    (:police     (%apply-zone s eff +policestation+))
    (:powerplant (%apply-zone s eff +powerplant+))
    (:stadium    (%apply-zone s eff +stadium+))
    (:seaport    (%apply-zone s eff +port+))
    (:nuclear    (%apply-zone s eff +nuclear+))
    (:airport    (%apply-zone s eff +airport+))))

;;; ============================================================================
;;; RoadLikeTool: roads, rails, wires (with bidirectional convergence)
;;; ============================================================================

(defun %lay-rail (stroke eff)
  (let* ((city (tool-stroke-city stroke))
         (cost 20)
         (tile (neutralize-road (tool-get-tile eff 0 0))))
    (cond
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 100)
       (let ((et (neutralize-road (tool-get-tile eff 1 0))))
         (when (or (= et +railhpowerv+) (= et +hrail+) (<= +lhrail+ et +hrailroad+))
           (tool-set-tile eff 0 0 +hrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((wt (neutralize-road (tool-get-tile eff -1 0))))
         (when (or (= wt +railhpowerv+) (= wt +hrail+) (and (> wt +vrail+) (< wt +vrailroad+)))
           (tool-set-tile eff 0 0 +hrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((st (neutralize-road (tool-get-tile eff 0 1))))
         (when (or (= st +railvpowerh+) (= st +vrailroad+) (and (> st +hrail+) (< st +hrailroad+)))
           (tool-set-tile eff 0 0 +vrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((nt (neutralize-road (tool-get-tile eff 0 -1))))
         (when (or (= nt +railvpowerh+) (= nt +vrailroad+) (and (> nt +hrail+) (< nt +hrailroad+)))
           (tool-set-tile eff 0 0 +vrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (return-from %lay-rail nil))
      ((= tile +lhpower+) (tool-set-tile eff 0 0 +railvpowerh+))
      ((= tile +lvpower+) (tool-set-tile eff 0 0 +railhpowerv+))
      ((= tile +roads+)   (tool-set-tile eff 0 0 +vrailroad+))
      ((= tile +roads2+)  (tool-set-tile eff 0 0 +hrailroad+))
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-rail nil)))
       (tool-set-tile eff 0 0 +lhrail+)))
    (tool-spend eff cost)
    t))

(defun %lay-road (stroke eff)
  (let* ((city (tool-stroke-city stroke))
         (cost 10)
         (tile (tool-get-tile eff 0 0)))
    (cond
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 50)
       (let ((et (neutralize-road (tool-get-tile eff 1 0))))
         (when (or (= et +vrailroad+) (= et +hbridge+) (<= +roads+ et +hroadpower+))
           (tool-set-tile eff 0 0 +hbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((wt (neutralize-road (tool-get-tile eff -1 0))))
         (when (or (= wt +vrailroad+) (= wt +hbridge+) (<= +roads+ wt +intersection+))
           (tool-set-tile eff 0 0 +hbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((st (neutralize-road (tool-get-tile eff 0 1))))
         (when (or (= st +hrailroad+) (= st +vroadpower+) (<= +vbridge+ st +intersection+))
           (tool-set-tile eff 0 0 +vbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((nt (neutralize-road (tool-get-tile eff 0 -1))))
         (when (or (= nt +hrailroad+) (= nt +vroadpower+) (<= +vbridge+ nt +intersection+))
           (tool-set-tile eff 0 0 +vbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (return-from %lay-road nil))
      ((= tile +lhpower+) (tool-set-tile eff 0 0 +vroadpower+))
      ((= tile +lvpower+) (tool-set-tile eff 0 0 +hroadpower+))
      ((= tile +lhrail+)  (tool-set-tile eff 0 0 +hrailroad+))
      ((= tile +lvrail+)  (tool-set-tile eff 0 0 +vrailroad+))
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-road nil)))
       (tool-set-tile eff 0 0 +roads+)))
    (tool-spend eff cost)
    t))

(defun %lay-wire (stroke eff)
  (let* ((city (tool-stroke-city stroke))
         (cost 5)
         (tile (neutralize-road (tool-get-tile eff 0 0))))
    (cond
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 25)
       (let* ((tmp (tool-get-tile eff 1 0))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +hroadpower+) (/= tmpn +railhpowerv+) (/= tmpn +hpower+))
           (tool-set-tile eff 0 0 +vpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff -1 0))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +hroadpower+) (/= tmpn +railhpowerv+) (/= tmpn +hpower+))
           (tool-set-tile eff 0 0 +vpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff 0 1))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +vroadpower+) (/= tmpn +railvpowerh+) (/= tmpn +vpower+))
           (tool-set-tile eff 0 0 +hpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff 0 -1))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +vroadpower+) (/= tmpn +railvpowerh+) (/= tmpn +vpower+))
           (tool-set-tile eff 0 0 +hpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (return-from %lay-wire nil))
      ((= tile +roads+)  (tool-set-tile eff 0 0 +hroadpower+))
      ((= tile +roads2+) (tool-set-tile eff 0 0 +vroadpower+))
      ((= tile +lhrail+) (tool-set-tile eff 0 0 +railhpowerv+))
      ((= tile +lvrail+) (tool-set-tile eff 0 0 +railvpowerh+))
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-wire nil)))
       (tool-set-tile eff 0 0 +lhpower+)))
    (tool-spend eff cost)
    t))

(defun %road-like-apply-single (stroke eff)
  (let ((ok (ecase (tool-stroke-tool stroke)
              (:rail  (%lay-rail stroke eff))
              (:roads (%lay-road stroke eff))
              (:wire  (%lay-wire stroke eff)))))
    (when ok
      (fix-zone eff))
    ok))

(defun %road-like-apply-forward (stroke eff)
  (let ((any-change nil)
        (b (tool-stroke-bounds stroke)))
    (dotimes (i (city-rect-height b))
      (dotimes (j (city-rect-width b))
        (unless any-change
          (with-translated-effect (tte eff (+ (city-rect-x b) j) (+ (city-rect-y b) i))
            (when (%road-like-apply-single stroke tte)
              (setf any-change t))))))
    any-change))

(defun %road-like-apply-backward (stroke eff)
  (let ((any-change nil)
        (b (tool-stroke-bounds stroke)))
    (loop for i from (1- (city-rect-height b)) downto 0 do
      (loop for j from (1- (city-rect-width b)) downto 0 do
        (unless any-change
          (with-translated-effect (tte eff (+ (city-rect-x b) j) (+ (city-rect-y b) i))
            (when (%road-like-apply-single stroke tte)
              (setf any-change t))))))
    any-change))

(defmethod apply-tool-area ((s road-like-tool) eff)
  (loop
    (unless (%road-like-apply-forward s eff) (return))
    (unless (%road-like-apply-backward s eff) (return))))

;;; ============================================================================
;;; BulldozerTool (2-pass field + multi-tile zone demolition)
;;; ============================================================================

(defun %doze-field (eff)
  (let ((tile (tool-get-tile eff 0 0)))
    (if (tile-over-water-p tile)
        (tool-set-tile eff 0 0 +river+)
        (tool-set-tile eff 0 0 +dirt+))
    (fix-zone eff)
    (tool-spend eff 1)))

(defun %put-rubble (stroke eff w h)
  (let ((city (tool-stroke-city stroke)))
    (dotimes (yy h)
      (dotimes (xx w)
        (let ((tile (tool-get-tile eff xx yy)))
          (when (and (/= tile +clear+) (/= tile +radtile+) (/= tile +dirt+))
            (let ((z (if (tool-stroke-in-preview stroke)
                         0
                         (jrand-next-int (city-prng city) 3))))
              (tool-set-tile eff xx yy (+ +tinyexp+ z)))))))
    (fix-border eff w h)))

(defun %doze-zone (stroke eff)
  (let* ((curr (tool-get-tile eff 0 0))
         (dim (zone-size-for curr))
         (area (* (city-dimension-width dim) (city-dimension-height dim))))
    (assert (tile-zone-center-p curr))
    (assert (and (>= (city-dimension-width dim) 3) (>= (city-dimension-height dim) 3)))
    (tool-spend eff 1)
    (cond
      ((< area 16) (tool-make-sound eff 0 0 :explosion-high))
      ((< area 36) (tool-make-sound eff 0 0 :explosion-low))
      (t           (tool-make-sound eff 0 0 :explosion-both)))
    (with-translated-effect (sub eff -1 -1)
      (%put-rubble stroke sub (city-dimension-width dim) (city-dimension-height dim)))))

(defmethod apply-tool-area ((s bulldozer-tool) eff)
  (let ((b (tool-stroke-bounds s)))
    ;; Pass 1: individual bulldozable tiles
    (dotimes (y (city-rect-height b))
      (dotimes (x (city-rect-width b))
        (with-translated-effect (sub eff (+ (city-rect-x b) x) (+ (city-rect-y b) y))
          (when (effect-tile-dozeable-p sub)
            (%doze-field sub)))))
    ;; Pass 2: multi-tile zone centers
    (dotimes (y (city-rect-height b))
      (dotimes (x (city-rect-width b))
        (let ((tx (+ (city-rect-x b) x))
              (ty (+ (city-rect-y b) y)))
          (when (tile-zone-center-p (tool-get-tile eff tx ty))
            (with-translated-effect (sub eff tx ty)
              (%doze-zone s sub))))))))
