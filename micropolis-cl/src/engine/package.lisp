;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Definição do Pacote do Motor de Simulação (micropolis-cl.engine)
;;;; ==========================================================================
;;;;
;;;; Papel na arquitetura:
;;;;   Este arquivo é o primeiro componente carregado pelo subsistema
;;;;   "micropolis-cl/engine" e define o contrato público (API exportada) de
;;;;   todo o motor headless de simulação urbana, equivalente ao pacote Java
;;;;   `micropolisj.engine`. Todos os arquivos seguintes em `src/engine/`
;;;;   iniciam com `(in-package #:micropolis-cl.engine)` para declarar que seus
;;;;   símbolos pertencem a este espaço de nomes.
;;;;
;;;; Conceitos de Common Lisp aplicados:
;;;;
;;;; 1. Pacotes (`defpackage`):
;;;;    Em Common Lisp, pacotes são tabelas que associam strings (nomes) a
;;;;    símbolos, isolando nomes entre módulos. Diferentemente de Java, pacotes
;;;;    em CL não precisam espelhar a árvore de diretórios nem limitar uma
;;;;    classe por arquivo.
;;;;
;;;; 2. Símbolos não internados (`#:nome`):
;;;;    A sintaxe de leitor `#:` cria um símbolo sem pacote (uninterned symbol),
;;;;    do qual `defpackage` utiliza apenas o nome textual (`symbol-name`).
;;;;    Usar `#:` em vez de `:nome` (keyword) ou `'nome` evita poluir o pacote
;;;;    `:keyword` ou o pacote corrente (`CL-USER`) com centenas de símbolos
;;;;    desnecessários e mantém portabilidade em modos sensíveis a maiúsculas.
;;;;
;;;; 3. `(:use #:cl)` e `(:nicknames #:mp-engine)`:
;;;;    - `:use #:cl` torna acessíveis sem prefixo todos os símbolos padrão do
;;;;      ANSI Common Lisp (`defun`, `defstruct`, `loop`, `logand`, etc.).
;;;;    - `:nicknames #:mp-engine` registra um apelido curto para facilitar
;;;;      chamadas qualificadas na GUI, nos testes e no REPL (por exemplo,
;;;;      `mp-engine:make-city` em vez de `micropolis-cl.engine:make-city`).
;;;;
;;;; 4. Encapsulamento via `(:export ...)`:
;;;;    Apenas os símbolos listados em `:export` fazem parte da interface
;;;;    pública (acessíveis com um dois-pontos `mp-engine:foo`). Funções
;;;;    auxiliares internas — convencionadas com prefixo `%` (como
;;;;    `%scramble-seed`) — permanecem privadas ao pacote.
;;;;
;;;; 5. Convenções idiomáticas de nomenclatura em Common Lisp:
;;;;    - `+nome+` (*plus-earmuffs*): constantes e tabelas de consulta fixas;
;;;;    - `*nome*` (*earmuffs*): variáveis globais especiais (`defvar`);
;;;;    - `nome-p`: predicados que retornam valor booleano (`t` ou `nil`).

(defpackage #:micropolis-cl.engine
  (:documentation "Motor de simulação urbana headless do MicropolisCL, portado do pacote Java micropolisj.engine em ANSI Common Lisp puro, com paridade determinística bit a bit.")
  (:use #:cl)
  (:nicknames #:mp-engine)
  (:export
   ;; PRNG determinístico compatível bit a bit com java.util.Random (java-prng.lisp)
   #:java-random #:make-java-random #:java-random-seed #:jrand-set-seed
   #:jrand-next #:jrand-next-int #:jrand-next-long #:jrand-next-double #:jrand-next-boolean

   ;; Tipos geométricos de valor: coordenadas, dimensões e retângulos (types.lisp)
   #:city-location #:make-city-location #:city-location-x #:city-location-y #:city-location-equal
   #:city-dimension #:make-city-dimension #:city-dimension-width #:city-dimension-height #:city-dimension-equal
   #:city-rect #:make-city-rect #:city-rect-x #:city-rect-y #:city-rect-width #:city-rect-height #:city-rect-equal

   ;; Enumerações baseadas em keywords e tabelas de metadados (types.lisp)
   #:+speeds+ #:speed-animation-delay #:speed-sim-steps-per-update #:speed-ordinal #:ordinal-to-speed
   #:+map-states+ #:+disasters+
   #:+min-game-level+ #:+max-game-level+ #:game-level-valid-p #:game-level-starting-funds
   #:+sounds+ #:sound-wav-name
   #:+sprite-kinds+ #:sprite-kind-object-id #:sprite-kind-num-frames
   #:+tools+ #:tool-size #:tool-width #:tool-height #:tool-cost
   #:+tool-results+ #:+city-problems+
   #:+micropolis-messages+ #:message-use-notification-pane-p

   ;; DTOs (Data Transfer Objects) e estruturas financeiras/históricas (types.lisp)
   #:zone-status #:make-zone-status #:zone-status-building #:zone-status-pop-density
   #:zone-status-land-value #:zone-status-crime-level #:zone-status-pollution #:zone-status-growth-rate
   #:budget-numbers #:make-budget-numbers #:budget-numbers-tax-rate #:budget-numbers-tax-income
   #:budget-numbers-operating-expenses #:budget-numbers-previous-balance #:budget-numbers-new-balance
   #:budget-numbers-road-request #:budget-numbers-road-funded #:budget-numbers-road-percent
   #:budget-numbers-fire-request #:budget-numbers-fire-funded #:budget-numbers-fire-percent
   #:budget-numbers-police-request #:budget-numbers-police-funded #:budget-numbers-police-percent
   #:city-budget #:make-city-budget #:city-budget-total-funds #:city-budget-tax-fund
   #:city-budget-road-fund-escrow #:city-budget-fire-fund-escrow #:city-budget-police-fund-escrow
   #:financial-history-entry #:make-financial-history-entry #:financial-history-city-time
   #:financial-history-total-funds #:financial-history-tax-income #:financial-history-operating-expenses
   #:city-history #:make-city-history #:city-history-city-time #:city-history-res #:city-history-com
   #:city-history-ind #:city-history-money #:city-history-pollution #:city-history-crime
   #:city-history-res-max #:city-history-com-max #:city-history-ind-max

   ;; Leitor de arquivos .properties e repositório orientado a dados TileSpec (tile-spec.lisp)
   #:read-properties-file
   #:building-info #:make-building-info #:building-info-width #:building-info-height #:building-info-members
   #:tile-spec #:tile-spec-tile-number #:tile-spec-name #:tile-spec-anim-next
   #:tile-spec-on-power #:tile-spec-on-shutdown #:tile-spec-can-bulldoze #:tile-spec-can-burn
   #:tile-spec-can-conduct #:tile-spec-over-water #:tile-spec-zone
   #:tile-spec-owner #:tile-spec-owner-offset-x #:tile-spec-owner-offset-y
   #:tile-spec-building-info #:tile-spec-behavior #:tile-spec-attributes #:tile-spec-images
   #:tile-spec-attribute #:tile-spec-boolean-attribute #:tile-spec-building-size
   #:tile-spec-description-number #:tile-spec-pollution-value #:tile-spec-population
   #:generate-tile-names #:*tiles* #:*tiles-by-name*
   #:default-tiles-rc-path #:load-tiles-rc #:ensure-tiles-loaded #:get-tile-spec #:find-tile-spec

   ;; Constantes de IDs de tiles, máscaras de bits, tabelas de conexão e predicados (tile-constants.lisp)
   #:+clear+ #:+dirt+ #:+river+ #:+redge+ #:+channel+ #:+rivedge+
   #:+firstrivedge+ #:+lastrivedge+ #:+treebase+ #:+woods-low+ #:+woods+ #:+woods-high+
   #:+woods2+ #:+woods5+ #:+rubble+ #:+lastrubble+ #:+flood+ #:+lastflood+ #:+radtile+ #:+fire+
   #:+roadbase+ #:+hbridge+ #:+vbridge+ #:+roads+ #:+roads2+ #:+roads3+ #:+roads4+ #:+roads5+
   #:+roads6+ #:+roads7+ #:+roads8+ #:+roads9+ #:+roads10+ #:+intersection+
   #:+hroadpower+ #:+vroadpower+ #:+brwh+ #:+ltrfbase+ #:+brwv+ #:+htrfbase+ #:+lastroad+
   #:+powerbase+ #:+hpower+ #:+vpower+ #:+lhpower+ #:+lvpower+ #:+lvpower2+ #:+lvpower3+
   #:+lvpower4+ #:+lvpower5+ #:+lvpower6+ #:+lvpower7+ #:+lvpower8+ #:+lvpower9+ #:+lvpower10+
   #:+railhpowerv+ #:+railvpowerh+ #:+lastpower+
   #:+railbase+ #:+hrail+ #:+vrail+ #:+lhrail+ #:+lvrail+ #:+lvrail2+ #:+lvrail3+ #:+lvrail4+
   #:+lvrail5+ #:+lvrail6+ #:+lvrail7+ #:+lvrail8+ #:+lvrail9+ #:+lvrail10+
   #:+hrailroad+ #:+vrailroad+ #:+lastrail+
   #:+resbase+ #:+resclr+ #:+house+ #:+lhthr+ #:+hhthr+ #:+rzb+ #:+hospital+ #:+church+
   #:+combase+ #:+comclr+ #:+czb+ #:+indbase+ #:+indclr+ #:+izb+
   #:+portbase+ #:+port+ #:+airport+ #:+powerplant+ #:+firestation+ #:+policestation+
   #:+stadium+ #:+fullstadium+ #:+nuclear+ #:+lastzone+
   #:+lightningbolt+ #:+hbrdg0+ #:+hbrdg1+ #:+hbrdg2+ #:+hbrdg3+ #:+fountain+
   #:+tinyexp+ #:+lasttinyexp+ #:+footballgame1+ #:+footballgame2+
   #:+vbrdg0+ #:+vbrdg1+ #:+vbrdg2+ #:+vbrdg3+ #:+last-tile+
   #:+pwrbit+ #:+condbit+ #:+burnbit+ #:+bullbit+ #:+animbit+ #:+zonebit+ #:+allbits+ #:+lomask+
   #:+road-table+ #:+rail-table+ #:+wire-table+
   #:can-auto-bulldoze-rrw-p #:can-auto-bulldoze-z-p #:tile-behavior #:tile-description-number
   #:tile-pollution-value #:tile-animated-p #:tile-zone-center-p #:tile-arsonable-p
   #:tile-combustible-p #:tile-road-p #:tile-bridge-p #:tile-conductive-p
   #:tile-indestructible-p #:tile-indestructible2-p #:tile-over-water-p #:tile-rubble-p
   #:tile-tree-p #:tile-vulnerable-p #:tile-wet-p #:zone-size-for #:tile-constructed-p
   #:tile-river-edge-p #:tile-dozeable-p #:tile-floodable-p #:tile-road-any-p
   #:neutralize-road #:tile-road-dynamic-p
   #:road-connects-east-p #:road-connects-west-p #:road-connects-north-p #:road-connects-south-p
   #:tile-rail-p #:tile-rail-any-p #:tile-rail-dynamic-p
   #:rail-connects-east-p #:rail-connects-west-p #:rail-connects-north-p #:rail-connects-south-p
   #:tile-wire-dynamic-p
   #:wire-connects-east-p #:wire-connects-west-p #:wire-connects-north-p #:wire-connects-south-p
   #:tile-commercial-zone-p #:tile-hospital-or-church-p #:tile-industrial-zone-p
   #:tile-residential-clear-p #:tile-residential-zone-p #:tile-residential-zone-any-p
   #:tile-zone-any-p #:residential-zone-pop #:commercial-zone-pop #:industrial-zone-pop

   ;; Estado central da cidade, avaliação, acessores e protocolo Observer (city-state.lisp)
   #:+default-width+ #:+default-height+ #:+census-rate+ #:+tax-freq+ #:+valve-rate+
   #:city-eval #:eval-city-yes #:eval-city-no #:eval-city-ass-value #:eval-city-class
   #:eval-city-pop #:eval-delta-city-pop #:eval-city-score #:eval-delta-city-score
   #:eval-problem-votes #:eval-problem-order
   #:city #:make-city #:init-city-grids
   #:city-prng #:city-width #:city-height
   #:city-map #:city-power-map #:city-land-value-mem #:city-pollution-mem #:city-crime-mem
   #:city-pop-density #:city-trf-density #:city-terrain-mem #:city-rate-og-mem
   #:city-fire-st-map #:city-fire-rate #:city-police-map #:city-police-map-effect #:city-com-rate
   #:city-budget #:city-evaluation #:city-history #:city-financial-history
   #:city-auto-bulldoze #:city-auto-budget #:city-sim-speed #:city-no-disasters
   #:city-game-level #:city-auto-go #:city-new-power
   #:city-powered-zone-count #:city-unpowered-zone-count #:city-road-total #:city-rail-total
   #:city-fire-pop #:city-res-zone-count #:city-com-zone-count #:city-ind-zone-count
   #:city-res-pop #:city-com-pop #:city-ind-pop #:city-hospital-count #:city-church-count
   #:city-police-count #:city-fire-station-count #:city-stadium-count #:city-coal-count
   #:city-nuclear-count #:city-seaport-count #:city-airport-count #:city-total-pop #:city-last-city-pop
   #:city-last-road-total #:city-last-rail-total #:city-last-total-pop
   #:city-last-fire-station-count #:city-last-police-count
   #:city-traffic-max-x #:city-traffic-max-y #:city-pollution-max-x #:city-pollution-max-y
   #:city-crime-max-x #:city-crime-max-y #:city-center-mass-x #:city-center-mass-y
   #:city-meltdown-location #:city-crash-location
   #:city-need-hospital #:city-need-church #:city-crime-average #:city-pollution-average
   #:city-land-value-average #:city-traffic-average
   #:city-res-valve #:city-com-valve #:city-ind-valve
   #:city-res-cap #:city-com-cap #:city-ind-cap #:city-crime-ramp #:city-pollute-ramp
   #:city-tax #:city-tax-effect #:city-road-percent #:city-police-percent #:city-fire-percent
   #:city-road-effect #:city-police-effect #:city-fire-effect
   #:city-time #:city-scycle #:city-fcycle #:city-acycle
   #:city-flood-cnt #:city-flood-x #:city-flood-y
   #:city-sprites #:city-power-plants
   #:add-city-listener #:remove-city-listener #:add-map-listener #:remove-map-listener
   #:add-earthquake-listener #:remove-earthquake-listener
   #:fire-census-changed #:fire-city-message #:fire-city-sound #:fire-demand-changed
   #:fire-evaluation-changed #:fire-funds-changed #:fire-options-changed
   #:fire-map-overlay-data-changed #:fire-sprite-moved #:fire-tile-changed
   #:fire-whole-map-changed #:fire-earthquake-started
   #:test-bounds #:get-tile-raw #:get-tile #:tile-powered-p #:has-power-p
   #:set-tile-raw #:set-tile #:set-tile-power #:tile-dozeable-at-p
   #:set-funds #:spend-funds #:set-game-level #:set-speed
   #:check-power-map

   ;; Serialização binária do formato clássico .cty (cty-io.lisp)
   #:+cty-standard-size+ #:+cty-legacy-header-size+
   #:load-city-stream #:load-city-file #:save-city-stream #:save-city-file

   ;; Gerador procedural de mapas/terrenos (map-generator.lisp)
   #:map-generator #:make-map-generator #:generate-map #:generate-some-city #:generate-new-city

   ;; Subsistema de ferramentas, pré-visualização e auto-conexão (tools.lisp)
   #:tool-get-tile #:tool-set-tile #:tool-spend #:tool-make-sound #:tool-set-result
   #:sound-info #:sound-info-x #:sound-info-y #:sound-info-sound
   #:tool-preview #:make-tool-preview #:tool-preview-offset-x #:tool-preview-offset-y
   #:tool-preview-width #:tool-preview-height #:tool-preview-tiles
   #:tool-preview-cost #:tool-preview-result #:tool-preview-sounds #:tool-preview-bounds
   #:tool-effect #:make-tool-effect #:tool-effect-preview #:commit-tool-effect
   #:translated-tool-effect #:make-translated-tool-effect #:with-translated-effect
   #:effect-tile-dozeable-p
   #:tool-stroke #:building-tool #:road-like-tool #:bulldozer-tool
   #:begin-tool-stroke #:drag-tool-to #:tool-stroke-bounds #:tool-stroke-location
   #:tool-stroke-tool #:tool-stroke-city
   #:get-tool-preview #:apply-tool-stroke #:apply-tool
   #:fix-single #:fix-zone #:fix-border

   ;; Rede elétrica, varreduras espaciais, orçamento, avaliação e tráfego
   ;; (power.lisp, scans.lisp, budget.lisp, evaluation.lisp, traffic.lisp)
   #:power-scan #:power-zone #:shutdown-zone #:kill-zone
   #:get-fire-station-coverage #:get-land-value #:get-traffic-density
   #:get-population-density #:location-of-max-pollution #:get-dis-cc
   #:do-smooth #:smooth-terrain #:smooth-fire-police-map
   #:do-free-pop #:pop-den-scan #:calculate-center-mass #:ptl-scan #:crime-scan
   #:fire-analysis #:dec-rog-mem #:dec-traffic-mem #:add-traffic
   #:jround #:set-valves #:take-census #:take-census-2
   #:generate-budget #:collect-tax-partial #:collect-tax
   #:eval-init #:run-city-evaluation
   #:traffic-gen #:make-traffic-gen #:make-traffic #:traffic-find-perimeter-road

   ;; Entidades móveis animadas / Sprites (sprites.lisp)
   #:sprite #:sprite-city #:sprite-kind #:sprite-offx #:sprite-offy
   #:sprite-width #:sprite-height #:sprite-frame #:sprite-x #:sprite-y
   #:sprite-last-x #:sprite-last-y #:sprite-dir #:sprite-visible-p
   #:airplane-sprite #:helicopter-sprite #:ship-sprite #:train-sprite
   #:monster-sprite #:tornado-sprite #:explosion-sprite
   #:all-sprites #:get-sprite #:has-sprite-p #:move-sprite #:move-objects
   #:make-explosion #:make-explosion-at #:generate-ship #:generate-copter
   #:generate-plane #:generate-train

   ;; Desastres naturais e acidentes (disasters.lisp)
   #:do-meltdown #:make-meltdown #:make-earthquake #:set-fire #:make-fire
   #:make-monster #:make-tornado #:make-flood #:do-disasters

   ;; Comportamentos por tile e laço principal de simulação
   ;; (behaviors-terrain.lisp, behaviors-zones.lisp, simulation.lisp)
   #:process-tile #:clear-census #:map-scan #:map-scan-tile #:animate-tiles
   #:check-growth #:do-messages #:simulate-phase #:step-sim #:budget-time-p
   #:animate #:city-population #:query-zone-status
   #:toggle-auto-budget #:toggle-auto-bulldoze #:toggle-disasters
   #:city-cash-flow))
