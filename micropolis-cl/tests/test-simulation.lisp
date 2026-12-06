;;;; Unit tests for the full headless simulation engine: power grid, zone growth,
;;;; budget, evaluation, sprites, disasters, and query tool.

(in-package #:micropolis-cl.tests)

(deftest test-power-and-zone-growth ()
  (let ((city (make-city :prng (make-java-random 42))))
    (set-funds city 20000)
    (setf (city-no-disasters city) t)
    ;; Build coal power plant, residential, commercial, industrial, roads, wires
    (check (eq (apply-tool city :powerplant 10 10) :success))
    (check (eq (apply-tool city :residential 16 10) :success))
    (check (eq (apply-tool city :commercial 16 14) :success))
    (check (eq (apply-tool city :industrial 20 10) :success))
    ;; Connect power wires from power plant (10,10) to residential (16,10) and industrial (20,10)
    (let ((w1 (begin-tool-stroke city :wire 13 10)))
      (drag-tool-to w1 19 10)
      (check (eq (apply-tool-stroke w1) :success)))
    (let ((w2 (begin-tool-stroke city :wire 16 12)))
      (drag-tool-to w2 16 13)
      (check (eq (apply-tool-stroke w2) :success)))
    ;; Connect road perimeter between residential, commercial, industrial
    (let ((r1 (begin-tool-stroke city :roads 14 12)))
      (drag-tool-to r1 22 12)
      (check (eq (apply-tool-stroke r1) :success)))
    ;; Run simulation for 1554 animate ticks (ends on phase 9 after census recount)
    (loop repeat 1554 do (animate city))
    (check (tile-powered-p city 16 10) "Residential zone receives power")
    (check (tile-powered-p city 16 14) "Commercial zone receives power")
    (check (tile-powered-p city 20 10) "Industrial zone receives power")
    (check (> (city-time city) 0) "city-time advances")
    (check (> (+ (city-res-pop city) (city-com-pop city) (city-ind-pop city)) 0)
           "City develops population when powered and connected by roads")
    ;; Query tool returns valid ZoneStatus
    (let ((zs (query-zone-status city 16 10)))
      (check (>= (zone-status-building zs) 0))
      (check (<= 1 (zone-status-pop-density zs) 4))
      (check (<= 5 (zone-status-land-value zs) 8))
      (check (<= 9 (zone-status-crime-level zs) 12))
      (check (<= 13 (zone-status-pollution zs) 16))
      (check (<= 17 (zone-status-growth-rate zs) 20)))))

(deftest test-disasters-and-sprites ()
  (let ((city (make-city :prng (make-java-random 77)))
        (quake-fired nil)
        (messages nil))
    (set-funds city 20000)
    (add-earthquake-listener city (lambda () (setf quake-fired t)))
    (add-city-listener city (lambda (ev &rest args)
                              (when (eq ev :city-message) (push (first args) messages))))
    ;; Tornado
    (make-tornado city)
    (check (has-sprite-p city :tor) "Tornado sprite spawned")
    (check (member :tornado-report messages))
    ;; Monster
    (make-monster city)
    (check (has-sprite-p city :god) "Monster sprite spawned")
    ;; Earthquake
    (make-earthquake city)
    (check quake-fired "Earthquake listener fired")
    ;; Nuclear meltdown
    (check (not (make-meltdown city)) "Meltdown returns NIL without nuclear plant")
    (check (eq (apply-tool city :nuclear 30 30) :success))
    (check (make-meltdown city) "Meltdown succeeds when nuclear plant exists")
    (check (member :meltdown-report messages))
    ;; Animate sprites cleanly without errors
    (loop repeat 40 do (animate city))
    (check t "40 animation frames with active disaster sprites completed cleanly")))
