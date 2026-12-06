;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Definição do Pacote da Interface Gráfica (`micropolis-cl.gui`)
;;;; ==========================================================================
;;;;
;;;; Este arquivo declara o pacote Common Lisp `micropolis-cl.gui` (apelido
;;;; `mp-gui`), que reúne toda a camada visual e interativa do MicropolisCL
;;;; construída sobre SDL2:
;;;;
;;;; - Gerenciador de recursos (`resources.lisp`): padrão Flyweight/Cache para
;;;;   atlas de tiles, frames de sprites, ícones, fontes TTF, cache de texturas
;;;;   de texto e pool de áudio WAV via `gui-resources`.
;;;; - Widgets de modo imediato (`ui-widgets.lisp`): caixas chanfradas, botões,
;;;;   checkboxes, sliders e utilitários de quebra de texto.
;;;; - Visualizações do mapa (`map-views.lisp`): mapa principal com zoom/pan,
;;;;   piscamento de falta de energia, tremor de terremoto e minimapa 3x3 com
;;;;   os 14 modos de sobreposição (`MapState`).
;;;; - Painéis HUD e diálogos modais (`panels.lisp`): barra de ferramentas,
;;;;   indicador de demanda, gráficos históricos, avaliação, orçamento, nova
;;;;   cidade, arquivos e diálogo Sobre.
;;;; - Controlador principal e loop de eventos (`main-window.lisp`): `app-state`,
;;;;   ponto de entrada `run-micropolis` e teste de fumaça `run-gui-smoke-test`.
;;;;
;;;; O pacote importa (`:use`) os símbolos exportados de `cl`, do motor de
;;;; simulação (`micropolis-cl.engine`), dos bindings SDL2 (`micropolis-cl.sdl2`)
;;;; e da camada de ativos/i18n (`micropolis-cl.assets`), mantendo uma fronteira
;;;; de API enxuta na cláusula `:export`.

(defpackage #:micropolis-cl.gui
  (:use #:cl #:micropolis-cl.engine #:micropolis-cl.sdl2 #:micropolis-cl.assets)
  (:nicknames #:mp-gui)
  (:documentation "Interface gráfica SDL2 do MicropolisCL: gerenciador Flyweight de recursos (`gui-resources`), widgets imediatos, renderizadores de mapa/minimapa, painéis HUD, diálogos modais e controlador principal da janela.")
  (:export
   ;; Gerenciador de recursos (Flyweight/Cache) e áudio
   #:gui-resources #:make-gui-resources #:destroy-gui-resources
   #:res-tile-atlas #:res-sprite-texture #:res-icon-texture #:res-font
   #:play-city-sound #:draw-text #:measure-text

   ;; Utilitários de geometria e widgets de UI em modo imediato
   #:ui-rect #:make-ui-rect #:ui-rect-x #:ui-rect-y #:ui-rect-w #:ui-rect-h
   #:point-in-rect-p #:draw-bevel-box #:draw-button #:draw-checkbox #:draw-slider

   ;; Controlador da aplicação e pontos de entrada
   #:app-state #:make-app-state
   #:*translation-tool-hook*
   #:run-micropolis
   #:run-gui-smoke-test))
