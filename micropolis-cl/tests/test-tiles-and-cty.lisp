;;;; Tests for tiles.rc parsing, TileConstants predicates, and .cty binary I/O.

(in-package #:micropolis-cl.tests)

(deftest test-tiles-rc-loading ()
  (let ((tiles (load-tiles-rc)))
    (check (= (length tiles) 960) "tiles.rc must load 960 tile specs")
    ;; Tile 0: DIRT (noburn, description=#0)
    (let ((t0 (get-tile-spec +dirt+)))
      (check (not (tile-spec-can-burn t0)) "DIRT is noburn")
      (check (not (tile-spec-can-bulldoze t0)) "DIRT is not bulldozable")
      (check (= (tile-description-number +dirt+) 0) "DIRT description is #0"))
    ;; Tile 56: FIRE (behavior=FIRE, becomes=57, pollution=90)
    (let ((t56 (get-tile-spec +fire+)))
      (check (not (null t56)) "Tile 56 exists")
      (when t56
        (check (eq (tile-behavior +fire+) :fire))
        (check (= (tile-spec-tile-number (tile-spec-anim-next t56)) 57))
        (check (= (tile-pollution-value +fire+) 90))
        (check (tile-animated-p +fire+))))
    ;; Tile 80: light traffic road inherits (64) attributes and image!
    (let ((t80 (get-tile-spec 80)))
      (check (tile-spec-can-bulldoze t80) "Tile 80 inherits bulldozable from (64)")
      (check (tile-spec-over-water t80) "Tile 80 inherits overwater from (64)")
      (check (eq (tile-behavior 80) :road) "Tile 80 inherits behavior=ROAD from (64)")
      (check (= (tile-pollution-value 80) 50))
      (check (= (length (tile-spec-images t80)) 2) "Tile 80 has inherited + traffic image layers"))
    ;; Tile 244: RESCLR (zone, 3x3 building, peripheral tiles point to owner 244)
    (let ((t244 (get-tile-spec +resclr+))
          (t240 (get-tile-spec +resbase+)))
      (check (tile-zone-center-p +resclr+))
      (check (eq (tile-behavior +resclr+) :residential))
      (check (city-dimension-equal (zone-size-for +resclr+) (make-city-dimension 3 3)))
      (check (eq (tile-spec-owner t240) t244) "Tile 240 owner is RESCLR (244)")
      (check (= (tile-spec-owner-offset-x t240) -1))
      (check (= (tile-spec-owner-offset-y t240) -1))
      (check (tile-residential-zone-any-p +resbase+)))
    ;; Tile 916: coal plant smoke (building-part=750,1,-1, becomes=917, onshutdown=747)
    (let ((t916 (get-tile-spec 916)))
      (check (tile-conductive-p 916))
      (check (= (tile-spec-tile-number (tile-spec-owner t916)) +powerplant+))
      (check (= (tile-spec-owner-offset-x t916) 1))
      (check (= (tile-spec-owner-offset-y t916) -1))
      (check (= (tile-spec-tile-number (tile-spec-anim-next t916)) 917))
      (check (= (tile-spec-tile-number (tile-spec-on-shutdown t916)) 747))
      (check (not (tile-industrial-zone-p 916)) "Coal smoke is NOT industrial zone"))))

(deftest test-cty-round-trip ()
  (let* ((city (make-city))
         (tmp-path (merge-pathnames "micropolis-cl-test-roundtrip.cty"
                                    (uiop:temporary-directory)))
         (tmp-path2 (merge-pathnames "micropolis-cl-test-legacy.cty"
                                     (uiop:temporary-directory))))
    (unwind-protect
         (progn
           ;; Populate representative state
           (setf (city-res-pop city) 123
                 (city-com-pop city) 45
                 (city-ind-pop city) 67
                 (city-res-valve city) -500
                 (city-com-valve city) 750
                 (city-ind-valve city) 1200
                 (city-time city) 480
                 (city-game-level city) 1
                 (city-tax city) 9
                 (city-sim-speed city) :fast
                 (city-auto-bulldoze city) t
                 (city-auto-budget city) t
                 (city-police-percent city) 0.75d0
                 (city-fire-percent city) 0.5d0
                 (city-road-percent city) 1.0d0
                 (eval-city-class (city-evaluation city)) 2
                 (eval-city-score (city-evaluation city)) 777)
           (set-funds city 15432)
           (setf (aref (city-history-res (city-history city)) 0) 321
                 (aref (city-history-money (city-history city)) 239) -42)
           (set-tile-raw city 10 20 (logior +resclr+ +pwrbit+))
           (set-tile-raw city 11 20 +roads+)
           (set-tile-raw city 50 50 +powerplant+)

           (save-city-file city tmp-path)
           ;; Verify exact file size = 27120 bytes
           (with-open-file (in tmp-path :element-type '(unsigned-byte 8))
             (check (= (file-length in) +cty-standard-size+) "Saved .cty must be 27,120 bytes"))

           ;; Reload and verify state
           (let ((c2 (make-city)))
             (load-city-file c2 tmp-path)
             (check (= (city-res-pop c2) 123))
             (check (= (city-res-valve c2) -500))
             (check (= (city-time c2) 480))
             (check (= (city-budget-total-funds (city-budget c2)) 15432))
             (check (eq (city-sim-speed c2) :fast))
             (check (= (city-police-percent c2) 0.75d0))
             (check (= (eval-city-score (city-evaluation c2)) 777))
             (check (= (aref (city-history-res (city-history c2)) 0) 321))
             (check (= (aref (city-history-money (city-history c2)) 239) -42))
             (check (= (get-tile-raw c2 10 20) (logior +resclr+ +pwrbit+)) "PWRBIT preserved, legacy bits stripped")
             (check (= (get-tile-raw c2 11 20) +roads+))
             (check (= (city-coal-count c2) 1)))

           ;; Verify 128-byte legacy header detection
           (with-open-file (in tmp-path :element-type '(unsigned-byte 8))
             (with-open-file (out tmp-path2 :direction :output :if-exists :supersede
                                            :element-type '(unsigned-byte 8))
               (dotimes (i 128) (write-byte 0 out))
               (loop for b = (read-byte in nil nil) while b do (write-byte b out))))
           (let ((c3 (make-city)))
             (load-city-file c3 tmp-path2)
             (check (= (city-time c3) 480) "128-byte legacy header skipped properly")
             (check (= (get-tile c3 50 50) +powerplant+))))
      (when (probe-file tmp-path) (delete-file tmp-path))
      (when (probe-file tmp-path2) (delete-file tmp-path2)))))
