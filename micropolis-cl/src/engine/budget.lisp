;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; RCI demand valves, monthly/annual census history, budget generation, and
;;;; partial/annual tax collection matching Micropolis.java.

(in-package #:micropolis-cl.engine)

(defparameter +tax-table+
  #(200 150 120 100 80 50 30 0 -10 -40 -100
    -150 -200 -250 -300 -350 -400 -450 -500 -550 -600))

(defparameter +r-levels+ #(0.7d0 0.9d0 1.2d0))
(defparameter +f-levels+ #(1.4d0 1.2d0 0.8d0))

(defconstant +police-station-maintenance+ 100)
(defconstant +fire-station-maintenance+ 100)

(declaim (inline jround))
(defun jround (x)
  "Matches Java Math.round(double): floor(x + 0.5)."
  (floor (+ (float x 1.0d0) 0.5d0)))

;;; ============================================================================
;;; RCI Demand Valves (setValves)
;;; ============================================================================

(defun set-valves (city)
  (let* ((res-pop (city-res-pop city))
         (com-pop (city-com-pop city))
         (ind-pop (city-ind-pop city))
         (hist (city-history city))
         (norm-res-pop (/ (float res-pop 1.0d0) 8.0d0))
         (total-pop (truncate (+ norm-res-pop com-pop ind-pop))))
    (setf (city-total-pop city) total-pop)
    (let* ((h-com1 (aref (city-history-com hist) 1))
           (h-ind1 (aref (city-history-ind hist) 1))
           (h-res1 (aref (city-history-res hist) 1))
           (employment (if (/= norm-res-pop 0.0d0)
                           (/ (float (+ h-com1 h-ind1) 1.0d0) norm-res-pop)
                           1.0d0))
           (migration (* norm-res-pop (- employment 1.0d0)))
           (births (* norm-res-pop 0.02d0))
           (projected-res-pop (+ norm-res-pop migration births))
           (temp (float (+ h-com1 h-ind1) 1.0d0))
           (labor-base (max 0.0d0 (min 1.3d0
                                       (if (/= temp 0.0d0)
                                           (/ (float h-res1 1.0d0) temp)
                                           1.0d0))))
           (internal-market (/ (+ norm-res-pop com-pop ind-pop) 3.7d0))
           (projected-com-pop (* internal-market labor-base))
           (ind-mult (case (city-game-level city)
                       (0 1.2d0)
                       (1 1.1d0)
                       (2 0.98d0)
                       (otherwise 1.0d0)))
           (projected-ind-pop (max 5.0d0 (* ind-pop labor-base ind-mult)))
           (res-ratio (min 2.0d0 (if (/= norm-res-pop 0.0d0)
                                     (/ projected-res-pop norm-res-pop)
                                     1.3d0)))
           (com-ratio (min 2.0d0 (if (/= com-pop 0)
                                     (/ projected-com-pop (float com-pop 1.0d0))
                                     projected-com-pop)))
           (ind-ratio (min 2.0d0 (if (/= ind-pop 0)
                                     (/ projected-ind-pop (float ind-pop 1.0d0))
                                     projected-ind-pop)))
           (z2 (min 20 (+ (city-tax-effect city) (city-game-level city))))
           (tax-adj (aref +tax-table+ z2)))
      (setf res-ratio (+ (* (- res-ratio 1.0d0) 600.0d0) tax-adj)
            com-ratio (+ (* (- com-ratio 1.0d0) 600.0d0) tax-adj)
            ind-ratio (+ (* (- ind-ratio 1.0d0) 600.0d0) tax-adj))
      (let ((rv (max -2000 (min 2000 (+ (city-res-valve city) (truncate res-ratio)))))
            (cv (max -1500 (min 1500 (+ (city-com-valve city) (truncate com-ratio)))))
            (iv (max -1500 (min 1500 (+ (city-ind-valve city) (truncate ind-ratio))))))
        (when (and (city-res-cap city) (> rv 0)) (setf rv 0))
        (when (and (city-com-cap city) (> cv 0)) (setf cv 0))
        (when (and (city-ind-cap city) (> iv 0)) (setf iv 0))
        (setf (city-res-valve city) rv
              (city-com-valve city) cv
              (city-ind-valve city) iv)
        (fire-demand-changed city)))))

;;; ============================================================================
;;; Census Recording (takeCensus & takeCensus2)
;;; ============================================================================

(defun take-census (city)
  (let* ((hist (city-history city))
         (h-res (city-history-res hist))
         (h-com (city-history-com hist))
         (h-ind (city-history-ind hist))
         (h-crm (city-history-crime hist))
         (h-pol (city-history-pollution hist))
         (h-mon (city-history-money hist))
         (res-max 0) (com-max 0) (ind-max 0))
    (loop for i from 118 downto 0 do
      (when (> (aref h-res i) res-max) (setf res-max (aref h-res i)))
      (when (> (aref h-com i) com-max) (setf com-max (aref h-res i)))
      (when (> (aref h-ind i) ind-max) (setf ind-max (aref h-ind i)))
      (setf (aref h-res (1+ i)) (aref h-res i)
            (aref h-com (1+ i)) (aref h-com i)
            (aref h-ind (1+ i)) (aref h-ind i)
            (aref h-crm (1+ i)) (aref h-crm i)
            (aref h-pol (1+ i)) (aref h-pol i)
            (aref h-mon (1+ i)) (aref h-mon i)))
    (setf (city-history-res-max hist) res-max
          (city-history-com-max hist) com-max
          (city-history-ind-max hist) ind-max
          (aref h-res 0) (truncate (city-res-pop city) 8)
          (aref h-com 0) (city-com-pop city)
          (aref h-ind 0) (city-ind-pop city))
    (incf (city-crime-ramp city)
          (truncate (- (city-crime-average city) (city-crime-ramp city)) 4))
    (setf (aref h-crm 0) (min 255 (city-crime-ramp city)))
    (incf (city-pollute-ramp city)
          (truncate (- (city-pollution-average city) (city-pollute-ramp city)) 4))
    (setf (aref h-pol 0) (min 255 (city-pollute-ramp city)))
    (let ((money-scaled (max 0 (min 255 (+ (truncate (city-cash-flow city) 20) 128)))))
      (setf (aref h-mon 0) money-scaled))
    (setf (city-history-city-time hist) (city-time city))
    (let ((need-target (truncate (city-res-pop city) 256)))
      (setf (city-need-hospital city)
            (cond ((< (city-hospital-count city) need-target) 1)
                  ((> (city-hospital-count city) need-target) -1)
                  (t 0))
            (city-need-church city)
            (cond ((< (city-church-count city) need-target) 1)
                  ((> (city-church-count city) need-target) -1)
                  (t 0))))))

(defun take-census-2 (city)
  (let* ((hist (city-history city))
         (h-res (city-history-res hist))
         (h-com (city-history-com hist))
         (h-ind (city-history-ind hist))
         (h-crm (city-history-crime hist))
         (h-pol (city-history-pollution hist))
         (h-mon (city-history-money hist)))
    (loop for i from 238 downto 120 do
      (setf (aref h-res (1+ i)) (aref h-res i)
            (aref h-com (1+ i)) (aref h-com i)
            (aref h-ind (1+ i)) (aref h-ind i)
            (aref h-crm (1+ i)) (aref h-crm i)
            (aref h-pol (1+ i)) (aref h-pol i)
            (aref h-mon (1+ i)) (aref h-mon i)))
    (setf (aref h-res 120) (truncate (city-res-pop city) 8)
          (aref h-com 120) (city-com-pop city)
          (aref h-ind 120) (city-ind-pop city)
          (aref h-crm 120) (aref h-crm 0)
          (aref h-pol 120) (aref h-pol 0)
          (aref h-mon 120) (aref h-mon 0))))

;;; ============================================================================
;;; Budget & Tax Collection
;;; ============================================================================

(defun generate-budget (city)
  "Computes annual budget forecast with strict priority: Roads -> Fire -> Police."
  (let* ((b (make-budget-numbers))
         (bg (city-budget city))
         (lvl (city-game-level city))
         (tax-rate (max 0 (city-tax city)))
         (road-pct (max 0.0d0 (city-road-percent city)))
         (fire-pct (max 0.0d0 (city-fire-percent city)))
         (pol-pct  (max 0.0d0 (city-police-percent city)))
         ;; Note: Java integer division (lastTotalPop * landValueAverage / 120) before double mult!
         (tax-base (truncate (* (city-last-total-pop city) (city-land-value-average city)) 120))
         (tax-income (jround (* tax-base tax-rate (aref +f-levels+ lvl))))
         (road-req (jround (* (+ (city-last-road-total city) (* (city-last-rail-total city) 2))
                              (aref +r-levels+ lvl))))
         (fire-req (* +fire-station-maintenance+ (city-last-fire-station-count city)))
         (pol-req  (* +police-station-maintenance+ (city-last-police-count city)))
         (road-funded (jround (* road-req road-pct)))
         (fire-funded (jround (* fire-req fire-pct)))
         (pol-funded  (jround (* pol-req pol-pct)))
         (yum-duckets (+ (city-budget-total-funds bg) tax-income)))
    (cond
      ((>= yum-duckets road-funded)
       (decf yum-duckets road-funded)
       (cond
         ((>= yum-duckets fire-funded)
          (decf yum-duckets fire-funded)
          (if (>= yum-duckets pol-funded)
              (decf yum-duckets pol-funded)
              (progn
                (setf pol-funded yum-duckets
                      pol-pct (if (/= pol-req 0)
                                  (/ (float pol-funded 1.0d0) (float pol-req 1.0d0))
                                  0.0d0)
                      yum-duckets 0))))
         (t
          (setf fire-funded yum-duckets
                fire-pct (if (/= fire-req 0)
                             (/ (float fire-funded 1.0d0) (float fire-req 1.0d0))
                             0.0d0)
                pol-funded 0
                pol-pct 0.0d0
                yum-duckets 0))))
      (t
       (setf road-funded yum-duckets
             road-pct (if (/= road-req 0)
                          (/ (float road-funded 1.0d0) (float road-req 1.0d0))
                          0.0d0)
             fire-funded 0
             fire-pct 0.0d0
             pol-funded 0
             pol-pct 0.0d0)))
    (let ((opex (+ road-funded fire-funded pol-funded)))
      (setf (budget-numbers-tax-rate b) tax-rate
            (budget-numbers-tax-income b) tax-income
            (budget-numbers-operating-expenses b) opex
            (budget-numbers-previous-balance b) (city-budget-total-funds bg)
            (budget-numbers-new-balance b) (- (+ (city-budget-total-funds bg) tax-income) opex)
            (budget-numbers-road-request b) road-req
            (budget-numbers-road-funded b) road-funded
            (budget-numbers-road-percent b) road-pct
            (budget-numbers-fire-request b) fire-req
            (budget-numbers-fire-funded b) fire-funded
            (budget-numbers-fire-percent b) fire-pct
            (budget-numbers-police-request b) pol-req
            (budget-numbers-police-funded b) pol-funded
            (budget-numbers-police-percent b) pol-pct)
      b)))

(defun collect-tax-partial (city)
  (setf (city-last-road-total city) (city-road-total city)
        (city-last-rail-total city) (city-rail-total city)
        (city-last-total-pop city) (city-total-pop city)
        (city-last-fire-station-count city) (city-fire-station-count city)
        (city-last-police-count city) (city-police-count city))
  (let ((b (generate-budget city))
        (bg (city-budget city)))
    (incf (city-budget-tax-fund bg) (budget-numbers-tax-income b))
    (decf (city-budget-road-fund-escrow bg) (budget-numbers-road-funded b))
    (decf (city-budget-fire-fund-escrow bg) (budget-numbers-fire-funded b))
    (decf (city-budget-police-fund-escrow bg) (budget-numbers-police-funded b))
    (setf (city-tax-effect city) (budget-numbers-tax-rate b)
          (city-road-effect city)
          (if (/= (budget-numbers-road-request b) 0)
              (floor (/ (* 32.0d0 (budget-numbers-road-funded b))
                        (float (budget-numbers-road-request b) 1.0d0)))
              32)
          (city-police-effect city)
          (if (/= (budget-numbers-police-request b) 0)
              (floor (/ (* 1000.0d0 (budget-numbers-police-funded b))
                        (float (budget-numbers-police-request b) 1.0d0)))
              1000)
          (city-fire-effect city)
          (if (/= (budget-numbers-fire-request b) 0)
              (floor (/ (* 1000.0d0 (budget-numbers-fire-funded b))
                        (float (budget-numbers-fire-request b) 1.0d0)))
              1000))))

(defun collect-tax (city)
  (let* ((bg (city-budget city))
         (revenue (truncate (city-budget-tax-fund bg) +tax-freq+))
         (expenses (truncate (- (+ (city-budget-road-fund-escrow bg)
                                   (city-budget-fire-fund-escrow bg)
                                   (city-budget-police-fund-escrow bg)))
                             +tax-freq+))
         (cf (- revenue expenses)))
    (setf (city-cash-flow city) cf)
    (spend-funds city (- cf))
    (push (make-financial-history-entry
           :city-time (city-time city)
           :total-funds (city-budget-total-funds bg)
           :tax-income revenue
           :operating-expenses expenses)
          (city-financial-history city))
    (setf (city-budget-tax-fund bg) 0
          (city-budget-road-fund-escrow bg) 0
          (city-budget-fire-fund-escrow bg) 0
          (city-budget-police-fund-escrow bg) 0)))
