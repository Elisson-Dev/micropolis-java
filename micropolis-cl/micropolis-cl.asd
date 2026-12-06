;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms (see COPYING/README.md).

(asdf:defsystem "micropolis-cl"
  :description "MicropolisCL — Common Lisp (SBCL + SDL2) port of MicropolisJ"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui"
               "micropolis-cl/util"))

(asdf:defsystem "micropolis-cl/engine"
  :description "Headless Micropolis urban simulation engine (pure ANSI Common Lisp)"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :pathname "src/engine/"
  :serial t
  :components ((:file "package")
               (:file "java-prng")
               (:file "types")
               (:file "tile-spec")
               (:file "tile-constants")
               (:file "city-state")
               (:file "cty-io")
               (:file "map-generator")
               (:file "tools")
               (:file "power")
               (:file "scans")
               (:file "budget")
               (:file "evaluation")
               (:file "traffic")
               (:file "sprites")
               (:file "disasters")
               (:file "behaviors-terrain")
               (:file "behaviors-zones")
               (:file "simulation")))

(asdf:defsystem "micropolis-cl/assets"
  :description "SDL2 FFI bindings, MakeTiles atlas compiler, and 5-language i18n loader"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine")
  :pathname "src/assets/"
  :serial t
  :components ((:file "sdl2-ffi")
               (:file "i18n")
               (:file "make-tiles")))

(asdf:defsystem "micropolis-cl/gui"
  :description "Interactive SDL2 GUI, overlays, audio mixer, and dialogs"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets")
  :pathname "src/gui/"
  :serial t
  :components ((:file "package")
               (:file "resources")
               (:file "ui-widgets")
               (:file "map-views")
               (:file "panels")
               (:file "main-window")))

(asdf:defsystem "micropolis-cl/util"
  :description "SDL2 TranslationTool for editing localized .properties bundles"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui")
  :pathname "src/util/"
  :serial t
  :components ((:file "translation-tool")))

(asdf:defsystem "micropolis-cl/tests"
  :description "Unit, GUI smoke, and Golden Master parity test suite for MicropolisCL"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui"
               "micropolis-cl/util")
  :pathname "tests/"
  :serial t
  :components ((:file "package")
               (:file "test-prng")
               (:file "test-tiles-and-cty")
               (:file "test-mapgen-and-tools")
               (:file "test-simulation")
               (:file "test-assets-i18n")
               (:file "test-gui-and-util"))
  :perform (asdf:test-op (o c)
             (uiop:symbol-call :micropolis-cl.tests :run-all-tests)))
