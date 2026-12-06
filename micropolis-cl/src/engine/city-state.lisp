;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Core city state (CLOS class CITY), evaluation state, multiscale grids,
;;;; basic tile accessors, and observer event hooks.

(in-package #:micropolis-cl.engine)

(defconstant +default-width+ 120)
(defconstant +default-height+ 100)
(defconstant +census-rate+ 4)
(defconstant +tax-freq+ 48)
(defconstant +valve-rate+ 2)

;;; ============================================================================
;;; City Evaluation State (CityEval)
;;; ============================================================================

(defclass city-eval ()
  ((city-yes :initform 0 :accessor eval-city-yes :type fixnum)
   (city-no :initform 0 :accessor eval-city-no :type fixnum)
   (city-ass-value :initform 0 :accessor eval-city-ass-value :type fixnum)
   (city-class :initform 0 :accessor eval-city-class :type fixnum)
   (city-pop :initform 0 :accessor eval-city-pop :type fixnum)
   (delta-city-pop :initform 0 :accessor eval-delta-city-pop :type fixnum)
   (city-score :initform 0 :accessor eval-city-score :type fixnum)
   (delta-city-score :initform 0 :accessor eval-delta-city-score :type fixnum)
   (problem-votes :initform (make-hash-table :test #'eq) :accessor eval-problem-votes)
   (problem-order :initform nil :accessor eval-problem-order)))

;;; ============================================================================
;;; Core City Class (Micropolis)
;;; ============================================================================

(defclass city ()
  ((prng :initarg :prng :initform (make-java-random) :accessor city-prng)
   (width :initarg :width :initform +default-width+ :reader city-width :type fixnum)
   (height :initarg :height :initform +default-height+ :reader city-height :type fixnum)

   ;; 1x1 full-scale grids
   (map-grid :accessor city-map)
   (power-map :accessor city-power-map)

   ;; 2x2 half-scale grids
   (land-value-mem :accessor city-land-value-mem)
   (pollution-mem :accessor city-pollution-mem)
   (crime-mem :accessor city-crime-mem)
   (pop-density :accessor city-pop-density)
   (trf-density :accessor city-trf-density)

   ;; 4x4 quarter-scale grid
   (terrain-mem :accessor city-terrain-mem)

   ;; 8x8 eighth-scale grids
   (rate-og-mem :accessor city-rate-og-mem)
   (fire-st-map :accessor city-fire-st-map)
   (fire-rate :accessor city-fire-rate)
   (police-map :accessor city-police-map)
   (police-map-effect :accessor city-police-map-effect)
   (com-rate :accessor city-com-rate)

   ;; Options & finances
   (budget :initform (make-city-budget) :accessor city-budget)
   (evaluation :initform (make-instance 'city-eval) :accessor city-evaluation)
   (history :initform (make-city-history) :accessor city-history)
   (financial-history :initform nil :accessor city-financial-history)

   (auto-bulldoze :initform t :accessor city-auto-bulldoze :type boolean)
   (auto-budget :initform nil :accessor city-auto-budget :type boolean)
   (sim-speed :initform :normal :accessor city-sim-speed :type keyword)
   (no-disasters :initform nil :accessor city-no-disasters :type boolean)
   (game-level :initform 0 :accessor city-game-level :type fixnum)
   (auto-go :initform nil :accessor city-auto-go :type boolean)
   (new-power :initform nil :accessor city-new-power :type boolean)

   ;; Census counters
   (powered-zone-count :initform 0 :accessor city-powered-zone-count :type fixnum)
   (unpowered-zone-count :initform 0 :accessor city-unpowered-zone-count :type fixnum)
   (road-total :initform 0 :accessor city-road-total :type fixnum)
   (rail-total :initform 0 :accessor city-rail-total :type fixnum)
   (fire-pop :initform 0 :accessor city-fire-pop :type fixnum)
   (res-zone-count :initform 0 :accessor city-res-zone-count :type fixnum)
   (com-zone-count :initform 0 :accessor city-com-zone-count :type fixnum)
   (ind-zone-count :initform 0 :accessor city-ind-zone-count :type fixnum)
   (res-pop :initform 0 :accessor city-res-pop :type fixnum)
   (com-pop :initform 0 :accessor city-com-pop :type fixnum)
   (ind-pop :initform 0 :accessor city-ind-pop :type fixnum)
   (hospital-count :initform 0 :accessor city-hospital-count :type fixnum)
   (church-count :initform 0 :accessor city-church-count :type fixnum)
   (police-count :initform 0 :accessor city-police-count :type fixnum)
   (fire-station-count :initform 0 :accessor city-fire-station-count :type fixnum)
   (stadium-count :initform 0 :accessor city-stadium-count :type fixnum)
   (coal-count :initform 0 :accessor city-coal-count :type fixnum)
   (nuclear-count :initform 0 :accessor city-nuclear-count :type fixnum)
   (seaport-count :initform 0 :accessor city-seaport-count :type fixnum)
   (airport-count :initform 0 :accessor city-airport-count :type fixnum)
   (total-pop :initform 0 :accessor city-total-pop :type fixnum)
   (last-city-pop :initform 0 :accessor city-last-city-pop :type fixnum)

   ;; Stable budget snapshots
   (last-road-total :initform 0 :accessor city-last-road-total :type fixnum)
   (last-rail-total :initform 0 :accessor city-last-rail-total :type fixnum)
   (last-total-pop :initform 0 :accessor city-last-total-pop :type fixnum)
   (last-fire-station-count :initform 0 :accessor city-last-fire-station-count :type fixnum)
   (last-police-count :initform 0 :accessor city-last-police-count :type fixnum)

   ;; Hotspots & center of mass
   (traffic-max-x :initform 0 :accessor city-traffic-max-x :type fixnum)
   (traffic-max-y :initform 0 :accessor city-traffic-max-y :type fixnum)
   (pollution-max-x :initform 0 :accessor city-pollution-max-x :type fixnum)
   (pollution-max-y :initform 0 :accessor city-pollution-max-y :type fixnum)
   (crime-max-x :initform 0 :accessor city-crime-max-x :type fixnum)
   (crime-max-y :initform 0 :accessor city-crime-max-y :type fixnum)
   (center-mass-x :initform 0 :accessor city-center-mass-x :type fixnum)
   (center-mass-y :initform 0 :accessor city-center-mass-y :type fixnum)
   (meltdown-location :initform nil :accessor city-meltdown-location)
   (crash-location :initform nil :accessor city-crash-location)

   ;; Averages, valves, caps, ramps
   (need-hospital :initform 0 :accessor city-need-hospital :type fixnum)
   (need-church :initform 0 :accessor city-need-church :type fixnum)
   (crime-average :initform 0 :accessor city-crime-average :type fixnum)
   (pollution-average :initform 0 :accessor city-pollution-average :type fixnum)
   (land-value-average :initform 0 :accessor city-land-value-average :type fixnum)
   (traffic-average :initform 0 :accessor city-traffic-average :type fixnum)
   (res-valve :initform 0 :accessor city-res-valve :type fixnum)
   (com-valve :initform 0 :accessor city-com-valve :type fixnum)
   (ind-valve :initform 0 :accessor city-ind-valve :type fixnum)
   (res-cap :initform nil :accessor city-res-cap :type boolean)
   (com-cap :initform nil :accessor city-com-cap :type boolean)
   (ind-cap :initform nil :accessor city-ind-cap :type boolean)
   (crime-ramp :initform 0 :accessor city-crime-ramp :type fixnum)
   (pollute-ramp :initform 0 :accessor city-pollute-ramp :type fixnum)

   ;; Taxes & funding
   (city-tax :initform 7 :accessor city-tax :type fixnum)
   (tax-effect :initform 7 :accessor city-tax-effect :type fixnum)
   (cash-flow :initform 0 :accessor city-cash-flow :type fixnum)
   (road-percent :initform 1.0d0 :accessor city-road-percent :type double-float)
   (police-percent :initform 1.0d0 :accessor city-police-percent :type double-float)
   (fire-percent :initform 1.0d0 :accessor city-fire-percent :type double-float)
   (road-effect :initform 32 :accessor city-road-effect :type fixnum)
   (police-effect :initform 1000 :accessor city-police-effect :type fixnum)
   (fire-effect :initform 1000 :accessor city-fire-effect :type fixnum)

   ;; Time & cyclic counters
   (city-time :initform 0 :accessor city-time :type fixnum)
   (scycle :initform 0 :accessor city-scycle :type fixnum)
   (fcycle :initform 0 :accessor city-fcycle :type fixnum)
   (acycle :initform 0 :accessor city-acycle :type fixnum)

   ;; Flood & disasters
   (flood-cnt :initform 0 :accessor city-flood-cnt :type fixnum)
   (flood-x :initform 0 :accessor city-flood-x :type fixnum)
   (flood-y :initform 0 :accessor city-flood-y :type fixnum)

   ;; Dynamic collections
   (sprites :initform nil :accessor city-sprites :type list)
   (power-plants :initform nil :accessor city-power-plants :type list)

   ;; Observer callbacks
   (listeners :initform nil :accessor city-listeners :type list)
   (map-listeners :initform nil :accessor city-map-listeners :type list)
   (earthquake-listeners :initform nil :accessor city-earthquake-listeners :type list)))

(defun %make-i32-grid (rows cols)
  (make-array (list rows cols) :element-type '(signed-byte 32) :initial-element 0))

(defun init-city-grids (city width height)
  (let* ((hx (truncate (+ width 1) 2))
         (hy (truncate (+ height 1) 2))
         (qx (truncate (+ width 3) 4))
         (qy (truncate (+ height 3) 4))
         (smx (truncate (+ width 7) 8))
         (smy (truncate (+ height 7) 8)))
    (setf (city-map city)
          (make-array (list height width) :element-type '(unsigned-byte 16) :initial-element 0)
          (city-power-map city)
          (make-array (list height width) :element-type 'bit :initial-element 0)
          (city-land-value-mem city)    (%make-i32-grid hy hx)
          (city-pollution-mem city)     (%make-i32-grid hy hx)
          (city-crime-mem city)         (%make-i32-grid hy hx)
          (city-pop-density city)       (%make-i32-grid hy hx)
          (city-trf-density city)       (%make-i32-grid hy hx)
          (city-terrain-mem city)       (%make-i32-grid qy qx)
          (city-rate-og-mem city)       (%make-i32-grid smy smx)
          (city-fire-st-map city)       (%make-i32-grid smy smx)
          (city-fire-rate city)         (%make-i32-grid smy smx)
          (city-police-map city)        (%make-i32-grid smy smx)
          (city-police-map-effect city) (%make-i32-grid smy smx)
          (city-com-rate city)          (%make-i32-grid smy smx)
          (city-center-mass-x city)     hx
          (city-center-mass-y city)     hy)))

(defmethod initialize-instance :after ((c city) &key)
  (ensure-tiles-loaded)
  (init-city-grids c (city-width c) (city-height c)))

(defun make-city (&key (width +default-width+) (height +default-height+) prng)
  (if prng
      (make-instance 'city :width width :height height :prng prng)
      (make-instance 'city :width width :height height)))

;;; ============================================================================
;;; Observer event protocol
;;; ============================================================================

(defun add-city-listener (city fn)
  "Registers FN with signature (fn event-type &rest args) for general city events."
  (setf (city-listeners city) (nconc (city-listeners city) (list fn)))
  fn)

(defun remove-city-listener (city fn)
  (setf (city-listeners city) (delete fn (city-listeners city))))

(defun add-map-listener (city fn)
  "Registers FN with signature (fn event-type &rest args) for map/sprite/overlay events."
  (setf (city-map-listeners city) (nconc (city-map-listeners city) (list fn)))
  fn)

(defun remove-map-listener (city fn)
  (setf (city-map-listeners city) (delete fn (city-map-listeners city))))

(defun add-earthquake-listener (city fn)
  "Registers FN with signature (fn) called when an earthquake starts."
  (setf (city-earthquake-listeners city) (nconc (city-earthquake-listeners city) (list fn)))
  fn)

(defun remove-earthquake-listener (city fn)
  (setf (city-earthquake-listeners city) (delete fn (city-earthquake-listeners city))))

(defun fire-city-event (city event-type &rest args)
  (dolist (fn (city-listeners city))
    (apply fn event-type args)))

(defun fire-map-event (city event-type &rest args)
  (dolist (fn (city-map-listeners city))
    (apply fn event-type args)))

(defun fire-earthquake-started (city)
  (dolist (fn (city-earthquake-listeners city))
    (funcall fn)))

(defun fire-census-changed (city) (fire-city-event city :census-changed))
(defun fire-city-message (city msg loc) (fire-city-event city :city-message msg loc))
(defun fire-city-sound (city sound loc) (fire-city-event city :city-sound sound loc))
(defun fire-demand-changed (city) (fire-city-event city :demand-changed))
(defun fire-evaluation-changed (city) (fire-city-event city :evaluation-changed))
(defun fire-funds-changed (city) (fire-city-event city :funds-changed))
(defun fire-options-changed (city) (fire-city-event city :options-changed))

(defun fire-map-overlay-data-changed (city map-state)
  (fire-map-event city :map-overlay-data-changed map-state))
(defun fire-sprite-moved (city sprite)
  (fire-map-event city :sprite-moved sprite))
(defun fire-tile-changed (city x y)
  (fire-map-event city :tile-changed x y))
(defun fire-whole-map-changed (city)
  (fire-map-event city :whole-map-changed))

;;; ============================================================================
;;; Bounds & Tile Accessors
;;; ============================================================================

(declaim (inline test-bounds get-tile-raw get-tile tile-powered-p has-power-p))

(defun test-bounds (city x y)
  (and (<= 0 x) (< x (city-width city))
       (<= 0 y) (< y (city-height city))))

(defun get-tile-raw (city x y)
  (aref (city-map city) y x))

(defun get-tile (city x y)
  (logand (aref (city-map city) y x) +lomask+))

(defun tile-powered-p (city x y)
  (= (logand (aref (city-map city) y x) +pwrbit+) +pwrbit+))

(defun has-power-p (city x y)
  (= (aref (city-power-map city) y x) 1))

(defun set-tile-raw (city x y raw-value)
  (let ((val (logand raw-value #xFFFF)))
    (unless (= (aref (city-map city) y x) val)
      (setf (aref (city-map city) y x) val)
      (fire-tile-changed city x y))))

(defun set-tile (city x y new-tile)
  "Sets tile at (X, Y) preserving exact Micropolis.setTile semantics."
  (let ((val (logand new-tile #xFFFF)))
    (unless (= (aref (city-map city) y x) val)
      (setf (aref (city-map city) y x) val)
      (fire-tile-changed city x y))))

(defun set-tile-power (city x y power-p)
  (let* ((old (aref (city-map city) y x))
         (new (if power-p
                  (logior old +pwrbit+)
                  (logand old (lognot +pwrbit+)))))
    (setf (aref (city-map city) y x) new)))

(defun tile-dozeable-at-p (city x y)
  "Matches Micropolis.isTileDozeable(int xpos, int ypos)."
  (let* ((my-tile (if (test-bounds city x y) (get-tile city x y) +dirt+))
         (ts (get-tile-spec my-tile)))
    (cond
      ((null ts) nil)
      ((tile-spec-can-bulldoze ts) t)
      ((tile-spec-owner ts)
       (let* ((ox (- x (tile-spec-owner-offset-x ts)))
              (oy (- y (tile-spec-owner-offset-y ts)))
              (base-tile (if (test-bounds city ox oy) (get-tile city ox oy) +dirt+)))
         (/= (tile-spec-tile-number (tile-spec-owner ts)) base-tile)))
      (t nil))))

(defun set-funds (city amount)
  (setf (city-budget-total-funds (city-budget city)) amount))

(defun spend-funds (city amount)
  (decf (city-budget-total-funds (city-budget city)) amount)
  (fire-funds-changed city))

(defun set-game-level (city new-level)
  (assert (game-level-valid-p new-level))
  (setf (city-game-level city) new-level)
  (fire-options-changed city))

(defun set-speed (city new-speed)
  (assert (assoc new-speed +speeds+))
  (setf (city-sim-speed city) new-speed)
  (fire-options-changed city))

;;; ============================================================================
;;; Forward hook for power scan (overridden by power.lisp in Phase 3)
;;; ============================================================================

(defgeneric check-power-map (city)
  (:documentation "Rebuilds power-plants stack and runs power-scan after loading a city."))
