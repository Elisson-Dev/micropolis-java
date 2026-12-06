;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.

(defpackage #:micropolis-cl.gui
  (:use #:cl #:micropolis-cl.engine #:micropolis-cl.sdl2 #:micropolis-cl.assets)
  (:nicknames #:mp-gui)
  (:export
   ;; Resource manager & audio
   #:gui-resources #:make-gui-resources #:destroy-gui-resources
   #:res-tile-atlas #:res-sprite-texture #:res-icon-texture #:res-font
   #:play-city-sound #:draw-text #:measure-text

   ;; UI helpers
   #:ui-rect #:make-ui-rect #:ui-rect-x #:ui-rect-y #:ui-rect-w #:ui-rect-h
   #:point-in-rect-p #:draw-bevel-box #:draw-button #:draw-checkbox #:draw-slider

   ;; Application controller & entry points
   #:app-state #:make-app-state
   #:*translation-tool-hook*
   #:run-micropolis
   #:run-gui-smoke-test))
