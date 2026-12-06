;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Core geometric types, enum keyword tables, and DTO structs matching
;;;; micropolisj.engine value types.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Geometric types (CityLocation, CityDimension, CityRect)
;;; ============================================================================

(defstruct (city-location (:constructor make-city-location (&optional (x 0) (y 0))))
  (x 0 :type fixnum)
  (y 0 :type fixnum))

(defun city-location-equal (a b)
  (and (typep a 'city-location)
       (typep b 'city-location)
       (= (city-location-x a) (city-location-x b))
       (= (city-location-y a) (city-location-y b))))

(defstruct (city-dimension (:constructor make-city-dimension (&optional (width 0) (height 0))))
  (width 0 :type fixnum)
  (height 0 :type fixnum))

(defun city-dimension-equal (a b)
  (and (typep a 'city-dimension)
       (typep b 'city-dimension)
       (= (city-dimension-width a) (city-dimension-width b))
       (= (city-dimension-height a) (city-dimension-height b))))

(defstruct (city-rect (:constructor make-city-rect (&optional (x 0) (y 0) (width 0) (height 0))))
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (width 0 :type fixnum)
  (height 0 :type fixnum))

(defun city-rect-equal (a b)
  (and (typep a 'city-rect)
       (typep b 'city-rect)
       (= (city-rect-x a) (city-rect-x b))
       (= (city-rect-y a) (city-rect-y b))
       (= (city-rect-width a) (city-rect-width b))
       (= (city-rect-height a) (city-rect-height b))))

;;; ============================================================================
;;; Speed (PAUSED, SLOW, NORMAL, FAST, SUPER_FAST)
;;; ============================================================================

(defparameter +speeds+
  '((:paused     . (999 . 0))
    (:slow       . (625 . 1))
    (:normal     . (125 . 1))
    (:fast       . (25  . 1))
    (:super-fast . (25  . 5)))
  "Alist of (speed-keyword . (animation-delay-ms . sim-steps-per-update)).")

(defun speed-animation-delay (speed)
  (let ((entry (assoc speed +speeds+)))
    (unless entry (error "Unknown speed: ~S" speed))
    (cadr entry)))

(defun speed-sim-steps-per-update (speed)
  (let ((entry (assoc speed +speeds+)))
    (unless entry (error "Unknown speed: ~S" speed))
    (cddr entry)))

(defun speed-ordinal (speed)
  (or (position speed +speeds+ :key #'car)
      (error "Unknown speed: ~S" speed)))

(defun ordinal-to-speed (ord)
  (if (and (integerp ord) (<= 0 ord (1- (length +speeds+))))
      (car (nth ord +speeds+))
      :normal))

;;; ============================================================================
;;; MapState (14 overlay/filter modes)
;;; ============================================================================

(defparameter +map-states+
  '(:all
    :residential
    :commercial
    :industrial
    :transport
    :popden-overlay
    :growthrate-overlay
    :landvalue-overlay
    :crime-overlay
    :pollute-overlay
    :traffic-overlay
    :power-overlay
    :fire-overlay
    :police-overlay))

;;; ============================================================================
;;; Disaster (6 disasters)
;;; ============================================================================

(defparameter +disasters+
  '(:monster :fire :flood :meltdown :tornado :earthquake))

;;; ============================================================================
;;; GameLevel (0=Easy, 1=Medium, 2=Hard)
;;; ============================================================================

(defconstant +min-game-level+ 0)
(defconstant +max-game-level+ 2)

(defun game-level-valid-p (level)
  (and (integerp level)
       (<= +min-game-level+ level +max-game-level+)))

(defun game-level-starting-funds (level)
  (ecase level
    (0 20000)
    (1 10000)
    (2 5000)))

;;; ============================================================================
;;; Sound (14 sound effects)
;;; ============================================================================

(defparameter +sounds+
  '((:explosion-low  . "explosion-low")
    (:explosion-high . "explosion-high")
    (:explosion-both . "explosion-low")
    (:uhuh           . "bop")
    (:sorry          . "bop")
    (:build          . "layzone")
    (:bulldoze       . nil)
    (:honkhonk-low   . "honkhonk-low")
    (:honkhonk-med   . "honkhonk-med")
    (:honkhonk-high  . "honkhonk-high")
    (:honkhonk-hi    . "honkhonk-hi")
    (:siren          . "siren")
    (:heavytraffic   . "heavytraffic")
    (:monster        . "zombie-roar-5")))

(defun sound-wav-name (sound)
  (let ((entry (assoc sound +sounds+)))
    (unless entry (error "Unknown sound: ~S" sound))
    (cdr entry)))

;;; ============================================================================
;;; SpriteKind (8 kinds: objectId . numFrames)
;;; ============================================================================

(defparameter +sprite-kinds+
  '((:tra . (1 . 5))
    (:cop . (2 . 8))
    (:air . (3 . 11))
    (:shi . (4 . 8))
    (:god . (5 . 16))
    (:tor . (6 . 3))
    (:exp . (7 . 6))
    (:bus . (8 . 4))))

(defun sprite-kind-object-id (kind)
  (let ((entry (assoc kind +sprite-kinds+)))
    (unless entry (error "Unknown sprite kind: ~S" kind))
    (cadr entry)))

(defun sprite-kind-num-frames (kind)
  (let ((entry (assoc kind +sprite-kinds+)))
    (unless entry (error "Unknown sprite kind: ~S" kind))
    (cddr entry)))

;;; ============================================================================
;;; MicropolisTool (16 tools: size . base-cost)
;;; ============================================================================

(defparameter +tools+
  '((:bulldozer   . (1 . 1))
    (:wire        . (1 . 5))
    (:roads       . (1 . 10))
    (:rail        . (1 . 20))
    (:residential . (3 . 100))
    (:commercial  . (3 . 100))
    (:industrial  . (3 . 100))
    (:fire        . (3 . 500))
    (:police      . (3 . 500))
    (:stadium     . (4 . 5000))
    (:park        . (1 . 10))
    (:seaport     . (4 . 3000))
    (:powerplant  . (4 . 3000))
    (:nuclear     . (4 . 5000))
    (:airport     . (6 . 10000))
    (:query       . (1 . 0))))

(defun tool-size (tool)
  (let ((entry (assoc tool +tools+)))
    (unless entry (error "Unknown tool: ~S" tool))
    (cadr entry)))

(defun tool-width (tool) (tool-size tool))
(defun tool-height (tool) (tool-size tool))

(defun tool-cost (tool)
  (let ((entry (assoc tool +tools+)))
    (unless entry (error "Unknown tool: ~S" tool))
    (cddr entry)))

;;; ============================================================================
;;; ToolResult & CityProblem
;;; ============================================================================

(defparameter +tool-results+
  '(:success :none :uh-oh :insufficient-funds))

(defparameter +city-problems+
  '(:crime :pollution :housing :taxes :traffic :unemployment :fire))

;;; ============================================================================
;;; MicropolisMessage (45 messages; 17 flagged for NotificationPane)
;;; ============================================================================

(defparameter +notification-pane-messages+
  '(:pop-2k-reached
    :pop-10k-reached
    :pop-50k-reached
    :pop-100k-reached
    :pop-500k-reached
    :high-crime
    :high-pollution
    :flood-report
    :fire-report
    :monster-report
    :tornado-report
    :meltdown-report
    :earthquake-report
    :train-crash-report
    :shipwreck-report
    :copter-crash-report
    :planecrash-report))

(defparameter +micropolis-messages+
  '(:need-res :need-com :need-ind :need-roads :need-rails :need-power
    :need-stadium :need-seaport :need-airport :high-pollution :high-crime
    :high-traffic :need-firestation :need-police :blackouts :high-taxes
    :roads-need-funding :fire-need-funding :police-need-funding :fire-report
    :monster-report :tornado-report :earthquake-report :planecrash-report
    :shipwreck-report :train-crash-report :copter-crash-report
    :high-unemployment :out-of-funds-report :firebombing-report :need-parks
    :explosion-report :insufficient-funds :bulldoze-first :pop-2k-reached
    :pop-10k-reached :pop-50k-reached :pop-100k-reached :pop-500k-reached
    :brownouts-report :heavy-traffic-report :flood-report :meltdown-report
    :rioting-report :no-nuclear-plants))

(defun message-use-notification-pane-p (msg)
  (not (null (member msg +notification-pane-messages+))))

;;; ============================================================================
;;; DTOs: ZoneStatus, BudgetNumbers, CityBudget, FinancialHistory, CityHistory
;;; ============================================================================

(defstruct zone-status
  (building 0 :type fixnum)
  (pop-density 0 :type fixnum)
  (land-value 0 :type fixnum)
  (crime-level 0 :type fixnum)
  (pollution 0 :type fixnum)
  (growth-rate 0 :type fixnum))

(defstruct budget-numbers
  (tax-rate 0 :type fixnum)
  (tax-income 0 :type fixnum)
  (operating-expenses 0 :type fixnum)
  (previous-balance 0 :type fixnum)
  (new-balance 0 :type fixnum)
  (road-request 0 :type fixnum)
  (road-funded 0 :type fixnum)
  (road-percent 1.0d0 :type double-float)
  (fire-request 0 :type fixnum)
  (fire-funded 0 :type fixnum)
  (fire-percent 1.0d0 :type double-float)
  (police-request 0 :type fixnum)
  (police-funded 0 :type fixnum)
  (police-percent 1.0d0 :type double-float))

(defstruct city-budget
  (total-funds 0 :type fixnum)
  (tax-fund 0 :type fixnum)
  (road-fund-escrow 0 :type fixnum)
  (fire-fund-escrow 0 :type fixnum)
  (police-fund-escrow 0 :type fixnum))

(defstruct financial-history-entry
  (city-time 0 :type fixnum)
  (total-funds 0 :type fixnum)
  (tax-income 0 :type fixnum)
  (operating-expenses 0 :type fixnum))

(defun make-history-vector ()
  (make-array 240 :element-type '(signed-byte 32) :initial-element 0))

(defstruct city-history
  (city-time 0 :type fixnum)
  (res (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (com (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (ind (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (money (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (pollution (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (crime (make-history-vector) :type (simple-array (signed-byte 32) (240)))
  (res-max 0 :type fixnum)
  (com-max 0 :type fixnum)
  (ind-max 0 :type fixnum))
