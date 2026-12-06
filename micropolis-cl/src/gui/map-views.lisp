;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Main interactive map renderer (MicropolisDrawingArea equivalent) and
;;;; 3x3 minimap with all 14 overlay/filter modes (OverlayMapView equivalent).

(in-package #:micropolis-cl.gui)

(defconstant +shake-steps+ 40)

(defun get-shake-modifier (shake-step row)
  (if (= shake-step 0)
      0
      (round (* 4.0d0 (sin (/ (float (+ shake-step (truncate row 2)) 1.0d0) 2.0d0))))))

;;; ============================================================================
;;; Main City Map Drawing Area (8x8 / 16x16 / 32x32 zoom, blink, shake, sprites,
;;; tool preview, tool cursor)
;;; ============================================================================

(defun draw-main-map (res city vx vy vw vh scroll-x scroll-y tile-size
                      &key (blink nil) (blink-unpowered t) (shake-step 0)
                           (tool-preview nil) (cursor-rect nil) (cursor-tool nil))
  (let* ((ren (res-renderer res))
         (atlas (res-tile-atlas res tile-size))
         (map-w (city-width city))
         (map-h (city-height city)))
    (unless atlas (return-from draw-main-map))
    (sdl-render-set-clip-rect ren vx vy vw vh)
    (sdl-set-render-draw-color ren 20 24 30 255)
    (sdl-render-fill-rect ren vx vy vw vh)

    (let* ((tex (cached-tex-texture atlas))
           (ntiles (truncate (cached-tex-h atlas) tile-size))
           (min-x (max 0 (truncate scroll-x tile-size)))
           (min-y (max 0 (truncate scroll-y tile-size)))
           (max-x (min map-w (1+ (truncate (+ scroll-x vw) tile-size))))
           (max-y (min map-h (1+ (truncate (+ scroll-y vh) tile-size)))))
      ;; Layer 1: Visible tiles (clip-culled) + unpowered blink + tool preview + shake
      (loop for y from min-y below max-y do
        (let ((shake-dx (get-shake-modifier shake-step y))
              (dy (+ vy (- (* y tile-size) scroll-y))))
          (loop for x from min-x below max-x do
            (let ((cell (get-tile-raw city x y)))
              (when (and blink-unpowered blink
                         (tile-zone-center-p (logand cell +lomask+))
                         (not (tile-powered-p city x y)))
                (setf cell +lightningbolt+))
              (when tool-preview
                (let ((pv-tile (tool-get-tile tool-preview x y)))
                  (when (/= pv-tile +clear+)
                    (setf cell pv-tile))))
              (let* ((tid (mod (logand cell +lomask+) ntiles))
                     (dx (+ vx (- (* x tile-size) scroll-x) shake-dx)))
                (sdl-render-copy ren tex 0 (* tid tile-size) tile-size tile-size
                                 dx dy tile-size tile-size))))))

      ;; Layer 2: Dynamic sprites
      (dolist (s (city-sprites city))
        (when (sprite-visible-p s)
          (let* ((frame-idx (1- (sprite-frame s)))
                 (stex (res-sprite-texture res (sprite-kind s) frame-idx))
                 (sx (+ vx (- (truncate (* (+ (sprite-x s) (sprite-offx s)) tile-size) 16) scroll-x)))
                 (sy (+ vy (- (truncate (* (+ (sprite-y s) (sprite-offy s)) tile-size) 16) scroll-y))))
            (if stex
                (let ((sw (truncate (* (cached-tex-w stex) tile-size) 16))
                      (sh (truncate (* (cached-tex-h stex) tile-size) 16)))
                  (sdl-render-copy-full ren (cached-tex-texture stex) sx sy sw sh))
                (progn
                  (sdl-set-render-draw-color ren 220 40 40 255)
                  (sdl-render-fill-rect ren sx sy tile-size tile-size))))))

      ;; Layer 3: Tool cursor frame (matching MicropolisDrawingArea.ToolCursor)
      (when cursor-rect
        (let* ((rx (+ vx (- (* (city-rect-x cursor-rect) tile-size) scroll-x)))
               (ry (+ vy (- (* (city-rect-y cursor-rect) tile-size) scroll-y)))
               (rw (* (city-rect-width cursor-rect) tile-size))
               (rh (* (city-rect-height cursor-rect) tile-size))
               (tname (if cursor-tool (keyword->java-enum-name cursor-tool) "*"))
               (bstr (gui-str (format nil "tool.~A.border" tname)
                              (gui-str "tool.*.border" "#ffff00")))
               (fstr (gui-str (format nil "tool.~A.bgcolor" tname)
                              (gui-str "tool.*.bgcolor" "rgba(255,255,0,0.2)"))))
          (multiple-value-bind (fr fg fb fa) (parse-color fstr)
            (when (> fa 0)
              (sdl-set-render-draw-color ren fr fg fb fa)
              (sdl-render-fill-rect ren rx ry rw rh)))
          (multiple-value-bind (br bg bb ba) (parse-color bstr)
            (sdl-set-render-draw-color ren 0 0 0 255)
            (sdl-render-draw-rect ren (- rx 3) (- ry 3) (+ rw 6) (+ rh 6))
            (sdl-set-render-draw-color ren br bg bb ba)
            (sdl-render-draw-rect ren (- rx 2) (- ry 2) (+ rw 4) (+ rh 4))
            (sdl-render-draw-rect ren (- rx 1) (- ry 1) (+ rw 2) (+ rh 2))
            (sdl-set-render-draw-color ren 255 255 255 255)
            (sdl-render-draw-rect ren rx ry rw rh)))))

    (sdl-render-clear-clip-rect ren)))

;;; ============================================================================
;;; 3x3 Overlay Minimap (OverlayMapView equivalent, all 14 MapState modes)
;;; ============================================================================

(defun %overlay-ci-color (x)
  "Matches OverlayMapView.getCI(int x) -> (values r g b a) or NIL."
  (cond
    ((< x 50)  nil)
    ((< x 100) (values #xBF #xBF #xBF 190))
    ((< x 150) (values #xFF #xFF #x00 200))
    ((< x 200) (values #xFF #x7F #x00 210))
    (t         (values #xFF #x00 #x00 220))))

(defun %overlay-rog-color (x)
  "Matches OverlayMapView.getCI_rog(int x) -> (values r g b a) or NIL."
  (cond
    ((> x 100)  (values #x00 #xE6 #x00 210))
    ((> x 20)   (values #x00 #x7F #x00 190))
    ((< x -100) (values #xFF #xFF #x00 210))
    ((< x -20)  (values #xFF #x7F #x00 190))
    (t nil)))

(defun %filter-minimap-tile (tile map-state)
  "Applies zone/transport filtering matching OverlayMapView."
  (ecase map-state
    (:all tile)
    (:residential
     (if (and (tile-zone-any-p tile) (not (tile-residential-zone-any-p tile)))
         +dirt+ tile))
    (:commercial
     (if (and (tile-zone-any-p tile) (not (tile-commercial-zone-p tile)))
         +dirt+ tile))
    (:industrial
     (if (and (tile-zone-any-p tile) (not (tile-industrial-zone-p tile)))
         +dirt+ tile))
    ((:transport :traffic-overlay)
     (if (and (tile-constructed-p tile) (not (tile-road-any-p tile)) (not (tile-rail-any-p tile)))
         +dirt+ tile))
    ((:popden-overlay :growthrate-overlay :landvalue-overlay :crime-overlay
      :pollute-overlay :power-overlay :fire-overlay :police-overlay)
     tile)))

(defun draw-overlay-map (res city ox oy map-state &key (view-rect nil) (tile-size 16))
  "Draws the 3x3 minimap (360x300 for 120x100) at (OX, OY) with overlay and viewport indicator."
  (let* ((ren (res-renderer res))
         (atlas (res-tile-atlas res 3))
         (map-w (city-width city))
         (map-h (city-height city))
         (mw (* map-w 3))
         (mh (* map-h 3)))
    (unless atlas (return-from draw-overlay-map))
    (sdl-render-set-clip-rect ren ox oy mw mh)
    (let* ((tex (cached-tex-texture atlas))
           (ntiles (truncate (cached-tex-h atlas) 3)))
      ;; Pass 1: 3x3 base tiles + 1x1 overlays (:power-overlay, :traffic-overlay, :landvalue-overlay)
      (dotimes (y map-h)
        (let ((dy (+ oy (* y 3))))
          (dotimes (x map-w)
            (let* ((raw (get-tile-raw city x y))
                   (tid (logand raw +lomask+))
                   (dx (+ ox (* x 3))))
              (if (eq map-state :power-overlay)
                  (cond
                    ((<= tid 63)
                     (sdl-render-copy ren tex 0 (* (mod tid ntiles) 3) 3 3 dx dy 3 3))
                    ((tile-zone-center-p tid)
                     (if (/= (logand raw +pwrbit+) 0)
                         (sdl-set-render-draw-color ren 255 0 0 255)
                         (sdl-set-render-draw-color ren 102 102 230 255))
                     (sdl-render-fill-rect ren dx dy 3 3))
                    ((tile-conductive-p tid)
                     (sdl-set-render-draw-color ren 191 191 191 255)
                     (sdl-render-fill-rect ren dx dy 3 3))
                    (t
                     (sdl-render-copy ren tex 0 0 3 3 dx dy 3 3)))
                  (let ((ftid (mod (%filter-minimap-tile tid map-state) ntiles)))
                    (sdl-render-copy ren tex 0 (* ftid 3) 3 3 dx dy 3 3)
                    (cond
                      ((eq map-state :traffic-overlay)
                       (multiple-value-bind (r g b a) (%overlay-ci-color (get-traffic-density city x y))
                         (when r
                           (sdl-set-render-draw-color ren r g b a)
                           (sdl-render-fill-rect ren dx dy 3 3))))
                      ((eq map-state :landvalue-overlay)
                       (multiple-value-bind (r g b a) (%overlay-ci-color (get-land-value city x y))
                         (when r
                           (sdl-set-render-draw-color ren r g b a)
                           (sdl-render-fill-rect ren dx dy 3 3)))))))))))

      ;; Pass 2: Coarse grid overlays (2x2 = 6x6 px, 8x8 = 24x24 px)
      (case map-state
        ((:pollute-overlay :crime-overlay :popden-overlay)
         (let ((grid (ecase map-state
                       (:pollute-overlay (city-pollution-mem city))
                       (:crime-overlay   (city-crime-mem city))
                       (:popden-overlay  (city-pop-density city))))
               (bias (if (eq map-state :pollute-overlay) 10 0)))
           (dotimes (gy (array-dimension grid 0))
             (dotimes (gx (array-dimension grid 1))
               (multiple-value-bind (r g b a) (%overlay-ci-color (+ bias (aref grid gy gx)))
                 (when r
                   (sdl-set-render-draw-color ren r g b a)
                   (sdl-render-fill-rect ren (+ ox (* gx 6)) (+ oy (* gy 6)) 6 6)))))))
        ((:growthrate-overlay :fire-overlay :police-overlay)
         (let ((grid (ecase map-state
                       (:growthrate-overlay (city-rate-og-mem city))
                       (:fire-overlay       (city-fire-rate city))
                       (:police-overlay     (city-police-map-effect city))))
               (rog-p (eq map-state :growthrate-overlay)))
           (dotimes (gy (array-dimension grid 0))
             (dotimes (gx (array-dimension grid 1))
               (multiple-value-bind (r g b a)
                   (if rog-p
                       (%overlay-rog-color (aref grid gy gx))
                       (%overlay-ci-color (aref grid gy gx)))
                 (when r
                   (sdl-set-render-draw-color ren r g b a)
                   (sdl-render-fill-rect ren (+ ox (* gx 24)) (+ oy (* gy 24)) 24 24))))))))

      ;; Pass 3: Triple-bordered viewport indicator (white / black / yellow)
      (when view-rect
        (let ((vx (+ ox (truncate (* (city-rect-x view-rect) 3) tile-size)))
              (vy (+ oy (truncate (* (city-rect-y view-rect) 3) tile-size)))
              (vw (max 4 (truncate (* (city-rect-width view-rect) 3) tile-size)))
              (vh (max 4 (truncate (* (city-rect-height view-rect) 3) tile-size))))
          (sdl-set-render-draw-color ren 255 255 255 255)
          (sdl-render-draw-rect ren (- vx 1) (- vy 1) (+ vw 2) (+ vh 2))
          (sdl-set-render-draw-color ren 0 0 0 255)
          (sdl-render-draw-rect ren vx vy vw vh)
          (sdl-set-render-draw-color ren 255 255 0 255)
          (sdl-render-draw-rect ren (+ vx 1) (+ vy 1) (max 1 (- vw 2)) (max 1 (- vh 2))))))

    (sdl-render-clear-clip-rect ren)))
