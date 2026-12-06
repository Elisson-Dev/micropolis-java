;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ============================================================================
;;;; ESTADO CENTRAL DA CIDADE (city-state.lisp)
;;;; ============================================================================
;;;;
;;;; Papel do módulo:
;;;;   Define a representação central do estado mutável de uma cidade no motor
;;;;   MicropolisCL — equivalente às classes Java `Micropolis` e `CityEval` do
;;;;   MicropolisJ. Concentra as grades espaciais do mapa, contadores de censo,
;;;;   finanças, parâmetros de simulação, acessores básicos de tiles e o barramento
;;;;   de eventos para interface gráfica e testes.
;;;;
;;;; Conceitos de Common Lisp / CLOS e padrões de projeto empregados:
;;;;
;;;; 1. Classes CLOS (`defclass` para `city` e `city-eval`):
;;;;    Em CLOS (Common Lisp Object System), classes agrupam slots com opções
;;;;    declarativas como `:initarg` (argumento nomeado passado a `make-instance`),
;;;;    `:initform` (valor inicial padrão), `:reader` (leitor somente-leitura),
;;;;    `:accessor` (leitor + escritor `setf`) e `:type` (dica de tipo para o
;;;;    compilador). Métodos não pertencem ao corpo da classe: são definidos fora
;;;;    dela via funções genéricas (`defgeneric` / `defmethod`).
;;;;
;;;; 2. Inicialização pós-construção (`initialize-instance :after`):
;;;;    Em vez de um construtor monolítico como em Java, CLOS utiliza o protocolo
;;;;    de combinação de métodos de `initialize-instance`. O método auxiliar
;;;;    `:after` roda automaticamente logo após todos os slots receberem seus
;;;;    valores iniciais, garantindo aqui que a tabela global de especificações
;;;;    de tiles esteja carregada (`ensure-tiles-loaded`) e que todas as grades
;;;;    espaciais sejam alocadas com as dimensões corretas da cidade.
;;;;
;;;; 3. Grades tipadas em 4 escalas espaciais (1×1, 2×2, 4×4 e 8×8):
;;;;    Para manter fidelidade à arquitetura original do SimCity/Micropolis e
;;;;    otimizar memória e velocidade dos varredores de simulação, diferentes
;;;;    camadas do mapa usam resoluções distintas (indexadas sempre como
;;;;    `(aref grade y x)`, ou seja, linha `y` e coluna `x`):
;;;;      - Escala 1×1 (H × W): `map-grid` em `(unsigned-byte 16)` (ID do tile
;;;;        nos 10 bits inferiores + bits de status nos bits superiores) e
;;;;        `power-map` em `bit` (matriz compactada de 1 bit por célula).
;;;;      - Escala 2×2 (⌈H/2⌉ × ⌈W/2⌉, `(signed-byte 32)`): valor da terra,
;;;;        poluição, crime, densidade populacional e densidade de tráfego.
;;;;      - Escala 4×4 (⌈H/4⌉ × ⌈W/4⌉, `(signed-byte 32)`): `terrain-mem`
;;;;        (influência de árvores e água sobre o valor do solo).
;;;;      - Escala 8×8 (⌈H/8⌉ × ⌈W/8⌉, `(signed-byte 32)`): taxa de crescimento
;;;;        (`rate-og-mem`), cobertura de bombeiros e polícia, e taxa comercial.
;;;;
;;;; 4. Padrão Observer via closures:
;;;;    Em Java, ouvintes exigem interfaces formais (`Micropolis.Listener`,
;;;;    `MapListener`). Em Common Lisp, funções são cidadãos de primeira classe:
;;;;    qualquer closure pode ser registrada em `listeners`, `map-listeners` ou
;;;;    `earthquake-listeners` e invocada via `apply`/`funcall` com palavras-chave
;;;;    de evento (`:tile-changed`, `:funds-changed`, etc.), mantendo o motor
;;;;    totalmente desacoplado da interface gráfica.
;;;;
;;;; 5. Declaração adiantada de função genérica (`defgeneric check-power-map`):
;;;;    Como o carregamento do sistema ASDF segue ordem topológica, `cty-io.lisp`
;;;;    precisa recalcular o mapa elétrico ao carregar um arquivo `.cty`, mas a
;;;;    implementação do algoritmo de energia vive em `power.lisp` (carregado
;;;;    depois). Declarar `(defgeneric check-power-map (city))` aqui quebra o
;;;;    ciclo de dependências de forma limpa e idiomática em CLOS.

(in-package #:micropolis-cl.engine)

;;; Dimensões padrão do mapa clássico de Micropolis (120 colunas × 100 linhas).
(defconstant +default-width+ 120)
(defconstant +default-height+ 100)
;;; Frequências cíclicas do motor (em passos de simulação) para censo,
;;; arrecadação de impostos e atualização das válvulas de demanda R/C/I.
(defconstant +census-rate+ 4)
(defconstant +tax-freq+ 48)
(defconstant +valve-rate+ 2)

;;; ============================================================================
;;; Estado de Avaliação Municipal (CityEval)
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
   (problem-order :initform nil :accessor eval-problem-order))
  (:documentation "Armazena o resultado periódico da avaliação anual da cidade (equivalente a `CityEval`).
Inclui aprovação popular (`city-yes`/`city-no`), valor venal (`city-ass-value`),
categoria urbana (`city-class` de 0=Vila a 5=Megalópole), população e pontuação
com seus deltas anuais, além da votação e ordenação dos principais problemas."))

;;; ============================================================================
;;; Classe Principal da Cidade (Micropolis)
;;; ============================================================================

(defclass city ()
  (;; Gerador pseudoaleatório compatível com java.util.Random e dimensões da grade
   (prng :initarg :prng :initform (make-java-random) :accessor city-prng)
   (width :initarg :width :initform +default-width+ :reader city-width :type fixnum)
   (height :initarg :height :initform +default-height+ :reader city-height :type fixnum)

   ;; Grades em escala total 1×1 (height × width)
   (map-grid :accessor city-map)
   (power-map :accessor city-power-map)

   ;; Grades em meia escala 2×2 (⌈height/2⌉ × ⌈width/2⌉)
   (land-value-mem :accessor city-land-value-mem)
   (pollution-mem :accessor city-pollution-mem)
   (crime-mem :accessor city-crime-mem)
   (pop-density :accessor city-pop-density)
   (trf-density :accessor city-trf-density)

   ;; Grade em um quarto de escala 4×4 (⌈height/4⌉ × ⌈width/4⌉)
   (terrain-mem :accessor city-terrain-mem)

   ;; Grades em um oitavo de escala 8×8 (⌈height/8⌉ × ⌈width/8⌉)
   (rate-og-mem :accessor city-rate-og-mem)
   (fire-st-map :accessor city-fire-st-map)
   (fire-rate :accessor city-fire-rate)
   (police-map :accessor city-police-map)
   (police-map-effect :accessor city-police-map-effect)
   (com-rate :accessor city-com-rate)

   ;; Subestruturas financeiras, avaliação, históricos e opções do jogo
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

   ;; Contadores acumulados durante a varredura de censo do mapa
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

   ;; Retratos estáveis do último censo concluído (usados no cálculo do orçamento)
   (last-road-total :initform 0 :accessor city-last-road-total :type fixnum)
   (last-rail-total :initform 0 :accessor city-last-rail-total :type fixnum)
   (last-total-pop :initform 0 :accessor city-last-total-pop :type fixnum)
   (last-fire-station-count :initform 0 :accessor city-last-fire-station-count :type fixnum)
   (last-police-count :initform 0 :accessor city-last-police-count :type fixnum)

   ;; Pontos críticos (hotspots) e centro de massa populacional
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

   ;; Médias globais, válvulas de demanda R/C/I, tetos (caps) e rampas suavizadas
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

   ;; Tributação, fluxo de caixa e níveis de financiamento de serviços públicos
   (city-tax :initform 7 :accessor city-tax :type fixnum)
   (tax-effect :initform 7 :accessor city-tax-effect :type fixnum)
   (cash-flow :initform 0 :accessor city-cash-flow :type fixnum)
   (road-percent :initform 1.0d0 :accessor city-road-percent :type double-float)
   (police-percent :initform 1.0d0 :accessor city-police-percent :type double-float)
   (fire-percent :initform 1.0d0 :accessor city-fire-percent :type double-float)
   (road-effect :initform 32 :accessor city-road-effect :type fixnum)
   (police-effect :initform 1000 :accessor city-police-effect :type fixnum)
   (fire-effect :initform 1000 :accessor city-fire-effect :type fixnum)

   ;; Relógio interno da cidade e contadores cíclicos de simulação/animação
   (city-time :initform 0 :accessor city-time :type fixnum)
   (scycle :initform 0 :accessor city-scycle :type fixnum)
   (fcycle :initform 0 :accessor city-fcycle :type fixnum)
   (acycle :initform 0 :accessor city-acycle :type fixnum)

   ;; Estado de enchentes e desastres ativos
   (flood-cnt :initform 0 :accessor city-flood-cnt :type fixnum)
   (flood-x :initform 0 :accessor city-flood-x :type fixnum)
   (flood-y :initform 0 :accessor city-flood-y :type fixnum)

   ;; Coleções dinâmicas: entidades móveis (sprites) e pilha de usinas de energia
   (sprites :initform nil :accessor city-sprites :type list)
   (power-plants :initform nil :accessor city-power-plants :type list)

   ;; Listas de callbacks do padrão Observer (closures Common Lisp)
   (listeners :initform nil :accessor city-listeners :type list)
   (map-listeners :initform nil :accessor city-map-listeners :type list)
   (earthquake-listeners :initform nil :accessor city-earthquake-listeners :type list))
  (:documentation "Classe CLOS central que encapsula todo o estado de uma cidade em MicropolisCL.
Espelha a classe `Micropolis` do MicropolisJ, contendo as grades multiescala
(1×1, 2×2, 4×4 e 8×8), contadores de censo, finanças, demanda R/C/I, sprites,
pilha de usinas elétricas e listas de ouvintes de eventos (padrão Observer)."))

(defun %make-i32-grid (rows cols)
  "Aloca uma matriz 2D tipada de inteiros com sinal de 32 bits (`ROWS` × `COLS`) zerada."
  (make-array (list rows cols) :element-type '(signed-byte 32) :initial-element 0))

(defun init-city-grids (city width height)
  "Aloca e inicializa todas as grades espaciais de `CITY` nas 4 escalas (1×1, 2×2, 4×4 e 8×8).
Usa divisão inteira arredondada para cima — `(truncate (+ n (1- k)) k)` — para que
mapas de dimensões arbitrárias cubram completamente as bordas. Também centraliza o
centro de massa inicial em `(⌈width/2⌉, ⌈height/2⌉)`."
  ;; Dimensões reduzidas por escala:
  ;;   hx, hy   -> escala 2×2 (meia resolução)
  ;;   qx, qy   -> escala 4×4 (um quarto de resolução)
  ;;   smx, smy -> escala 8×8 (um oitavo de resolução)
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
  "Método auxiliar `:after` de CLOS executado automaticamente após `make-instance`.
Garante que a tabela de especificações de tiles esteja carregada e aloca todas as
grades multiescala conforme `width` e `height` da instância `C`."
  (ensure-tiles-loaded)
  (init-city-grids c (city-width c) (city-height c)))

(defun make-city (&key (width +default-width+) (height +default-height+) prng)
  "Construtor conveniente para criar uma instância da classe `city`.
Aceita dimensões opcionais `WIDTH` e `HEIGHT` (padrão 120×100) e um `PRNG` customizado
para execuções determinísticas; quando `PRNG` é omitido, utiliza o `:initform` padrão."
  (if prng
      (make-instance 'city :width width :height height :prng prng)
      (make-instance 'city :width width :height height)))

;;; ============================================================================
;;; Protocolo Observer de Eventos (via closures)
;;; ============================================================================
;;;
;;; Nota de implementação:
;;;   Os registradores usam `nconc` ao final da lista para preservar a ordem FIFO
;;;   de inscrição (mesmo comportamento de `ArrayList.add` no MicropolisJ).

(defun add-city-listener (city fn)
  "Registra a closure `FN` com assinatura `(fn event-type &rest args)` para eventos gerais da cidade."
  (setf (city-listeners city) (nconc (city-listeners city) (list fn)))
  fn)

(defun remove-city-listener (city fn)
  "Remove a closure `FN` da lista de ouvintes de eventos gerais de `CITY`."
  (setf (city-listeners city) (delete fn (city-listeners city))))

(defun add-map-listener (city fn)
  "Registra a closure `FN` com assinatura `(fn event-type &rest args)` para eventos de mapa, sprites e overlays."
  (setf (city-map-listeners city) (nconc (city-map-listeners city) (list fn)))
  fn)

(defun remove-map-listener (city fn)
  "Remove a closure `FN` da lista de ouvintes de mapa de `CITY`."
  (setf (city-map-listeners city) (delete fn (city-map-listeners city))))

(defun add-earthquake-listener (city fn)
  "Registra a closure `FN` sem argumentos `(fn)` chamada quando um terremoto começa."
  (setf (city-earthquake-listeners city) (nconc (city-earthquake-listeners city) (list fn)))
  fn)

(defun remove-earthquake-listener (city fn)
  "Remove a closure `FN` da lista de ouvintes de terremoto de `CITY`."
  (setf (city-earthquake-listeners city) (delete fn (city-earthquake-listeners city))))

(defun fire-city-event (city event-type &rest args)
  "Notifica todos os ouvintes gerais de `CITY`, repassando `EVENT-TYPE` e `ARGS`."
  (dolist (fn (city-listeners city))
    (apply fn event-type args)))

(defun fire-map-event (city event-type &rest args)
  "Notifica todos os ouvintes de mapa de `CITY`, repassando `EVENT-TYPE` e `ARGS`."
  (dolist (fn (city-map-listeners city))
    (apply fn event-type args)))

(defun fire-earthquake-started (city)
  "Notifica todos os ouvintes de terremoto de `CITY` que um tremor foi iniciado."
  (dolist (fn (city-earthquake-listeners city))
    (funcall fn)))

;;; Disparadores especializados para eventos gerais da cidade.
(defun fire-census-changed (city)
  "Dispara o evento `:census-changed` após atualização do censo."
  (fire-city-event city :census-changed))

(defun fire-city-message (city msg loc)
  "Dispara o evento `:city-message` com a mensagem `MSG` e localização opcional `LOC`."
  (fire-city-event city :city-message msg loc))

(defun fire-city-sound (city sound loc)
  "Dispara o evento `:city-sound` para reproduzir `SOUND` na localização `LOC`."
  (fire-city-event city :city-sound sound loc))

(defun fire-demand-changed (city)
  "Dispara o evento `:demand-changed` quando as válvulas R/C/I mudam."
  (fire-city-event city :demand-changed))

(defun fire-evaluation-changed (city)
  "Dispara o evento `:evaluation-changed` após a avaliação anual da cidade."
  (fire-city-event city :evaluation-changed))

(defun fire-funds-changed (city)
  "Dispara o evento `:funds-changed` quando o saldo do tesouro é alterado."
  (fire-city-event city :funds-changed))

(defun fire-options-changed (city)
  "Dispara o evento `:options-changed` quando nível, velocidade ou opções mudam."
  (fire-city-event city :options-changed))

;;; Disparadores especializados para eventos de mapa, sprites e camadas (overlays).
(defun fire-map-overlay-data-changed (city map-state)
  "Dispara `:map-overlay-data-changed` indicando que os dados da camada `MAP-STATE` mudaram."
  (fire-map-event city :map-overlay-data-changed map-state))

(defun fire-sprite-moved (city sprite)
  "Dispara `:sprite-moved` quando `SPRITE` muda de posição ou estado."
  (fire-map-event city :sprite-moved sprite))

(defun fire-tile-changed (city x y)
  "Dispara `:tile-changed` informando redesenho da célula `(X, Y)`."
  (fire-map-event city :tile-changed x y))

(defun fire-whole-map-changed (city)
  "Dispara `:whole-map-changed` solicitando redesenho completo do mapa."
  (fire-map-event city :whole-map-changed))

;;; ============================================================================
;;; Verificação de Limites e Acessores de Tiles
;;; ============================================================================

;; Declaração `inline` elimina sobrecarga de chamada em laços quentes de simulação.
(declaim (inline test-bounds get-tile-raw get-tile tile-powered-p has-power-p))

(defun test-bounds (city x y)
  "Retorna verdadeiro se `(X, Y)` estiver dentro dos limites `[0, width) × [0, height)` de `CITY`."
  (and (<= 0 x) (< x (city-width city))
       (<= 0 y) (< y (city-height city))))

(defun get-tile-raw (city x y)
  "Lê a palavra bruta de 16 bits armazenada em `(X, Y)`, incluindo bits de status superiores."
  (aref (city-map city) y x))

(defun get-tile (city x y)
  "Lê apenas o ID do tile em `(X, Y)`, aplicando a máscara `+lomask+` (10 bits inferiores)."
  (logand (aref (city-map city) y x) +lomask+))

(defun tile-powered-p (city x y)
  "Retorna verdadeiro se o bit `+pwrbit+` da célula `(X, Y)` em `map-grid` estiver ligado."
  (= (logand (aref (city-map city) y x) +pwrbit+) +pwrbit+))

(defun has-power-p (city x y)
  "Retorna verdadeiro se a célula `(X, Y)` estiver energizada na grade booleana `power-map`."
  (= (aref (city-power-map city) y x) 1))

(defun set-tile-raw (city x y raw-value)
  "Grava `RAW-VALUE` (mascarado para 16 bits) em `(X, Y)` e dispara `:tile-changed` se houve mudança."
  (let ((val (logand raw-value #xFFFF)))
    (unless (= (aref (city-map city) y x) val)
      (setf (aref (city-map city) y x) val)
      (fire-tile-changed city x y))))

(defun set-tile (city x y new-tile)
  "Grava o tile `NEW-TILE` em `(X, Y)` preservando a semântica exata de `Micropolis.setTile`.
Só notifica os ouvintes de mapa quando o valor efetivamente muda."
  (let ((val (logand new-tile #xFFFF)))
    (unless (= (aref (city-map city) y x) val)
      (setf (aref (city-map city) y x) val)
      (fire-tile-changed city x y))))

(defun set-tile-power (city x y power-p)
  "Liga ou desliga apenas o bit `+pwrbit+` em `(X, Y)` sem alterar o ID do tile nem disparar eventos."
  (let* ((old (aref (city-map city) y x))
         (new (if power-p
                  (logior old +pwrbit+)
                  (logand old (lognot +pwrbit+)))))
    (setf (aref (city-map city) y x) new)))

(defun tile-dozeable-at-p (city x y)
  "Verifica se a célula `(X, Y)` pode ser demolida individualmente (espelha `Micropolis.isTileDozeable`).
Além de consultar a flag `:can-bulldoze` em `tile-spec`, trata o caso especial de
tiles pertencentes a uma estrutura multi-tile (`owner`): se o tile-dono esperado no
deslocamento `(ox, oy)` já não estiver lá (tile órfão após um desastre ou corte),
a célula passa a ser demolível individualmente."
  (let* ((my-tile (if (test-bounds city x y) (get-tile city x y) +dirt+))
         (ts (get-tile-spec my-tile)))
    (cond
      ((null ts) nil)
      ((tile-spec-can-bulldoze ts) t)
      ((tile-spec-owner ts)
       ;; Recua até a posição onde deveria residir o tile central (dono) do edifício.
       (let* ((ox (- x (tile-spec-owner-offset-x ts)))
              (oy (- y (tile-spec-owner-offset-y ts)))
              (base-tile (if (test-bounds city ox oy) (get-tile city ox oy) +dirt+)))
         (/= (tile-spec-tile-number (tile-spec-owner ts)) base-tile)))
      (t nil))))

(defun set-funds (city amount)
  "Define diretamente o saldo do tesouro de `CITY` para `AMOUNT` (sem disparar evento)."
  (setf (city-budget-total-funds (city-budget city)) amount))

(defun spend-funds (city amount)
  "Debita `AMOUNT` do saldo do tesouro de `CITY` e dispara o evento `:funds-changed`."
  (decf (city-budget-total-funds (city-budget city)) amount)
  (fire-funds-changed city))

(defun set-game-level (city new-level)
  "Altera o nível de dificuldade de `CITY` (0=Fácil, 1=Médio, 2=Difícil) e dispara `:options-changed`."
  (assert (game-level-valid-p new-level))
  (setf (city-game-level city) new-level)
  (fire-options-changed city))

(defun set-speed (city new-speed)
  "Altera a velocidade da simulação de `CITY` (keyword presente em `+speeds+`) e dispara `:options-changed`."
  (assert (assoc new-speed +speeds+))
  (setf (city-sim-speed city) new-speed)
  (fire-options-changed city))

;;; ============================================================================
;;; Gancho Adiantado para Varredura Elétrica (implementado em power.lisp)
;;; ============================================================================

(defgeneric check-power-map (city)
  (:documentation "Reconstrói a pilha de usinas (`power-plants`) e executa a varredura elétrica após carregar uma cidade.
Declarada antecipadamente aqui para que `cty-io.lisp` possa invocá-la antes do
carregamento do método especializado em `power.lisp`."))
