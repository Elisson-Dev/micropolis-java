;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Tipos Geométricos, Tabelas de Enumeração e DTOs do Motor
;;;; ==========================================================================
;;;;
;;;; Papel na arquitetura:
;;;;   Este módulo reúne os tipos de valor (*value objects*), enumerações e
;;;;   DTOs (*Data Transfer Objects*) usados em todo o motor e na interface
;;;;   gráfica, espelhando diretamente as classes/enums de `micropolisj.engine`
;;;;   (`CityLocation`, `CityDimension`, `CityRect`, `Speed`, `MapState`,
;;;;   `Disaster`, `GameLevel`, `Sound`, `SpriteKind`, `MicropolisTool`,
;;;;   `ToolResult`, `CityProblem`, `MicropolisMessage`, `ZoneStatus`,
;;;;   `BudgetNumbers`, `CityBudget`, `FinancialHistory` e `CityHistory`).
;;;;
;;;; Conceitos de Common Lisp / SBCL aplicados:
;;;;
;;;; 1. `defstruct` vs `defclass` (CLOS):
;;;;    Em Common Lisp existem dois sistemas principais de registros/objetos:
;;;;    - `defclass` (CLOS) oferece herança múltipla, despacho múltiplo e
;;;;      redefinição dinâmica de instâncias (usado em `tools.lisp` e
;;;;      `sprites.lisp` onde há polimorfismo).
;;;;    - `defstruct` produz estruturas de layout fixo e compacto, acesso a
;;;;      slots em tempo constante O(1) via deslocamento direto em memória e
;;;;      geração automática de construtor (`make-*`), predicado (`*-p`),
;;;;      copiador (`copy-*`) e acessores. Combinado com anotações `:type`,
;;;;      permite ao compilador SBCL otimizar acessos sem *boxing*. Por isso,
;;;;      `defstruct` é a escolha idiomática para objetos de valor e DTOs.
;;;;
;;;; 2. Construtores posicionais customizados (BOA constructors):
;;;;    Em `city-location`, `city-dimension` e `city-rect`, usamos a cláusula
;;;;    `(:constructor make-city-location (&optional (x 0) (y 0)))` para criar
;;;;    construtores *By Order of Arguments* (BOA), permitindo construir
;;;;    coordenadas com `(make-city-location 10 20)` em vez de keywords longas.
;;;;
;;;; 3. Enumerações com `keywords` e listas de associação (*alists*):
;;;;    Em vez de classes `enum` do Java, Common Lisp representa conjuntos
;;;;    fechados de opções como símbolos do pacote `:keyword` (ex.: `:normal`,
;;;;    `:bulldozer`, `:monster`), que são auto-avaliáveis e comparados por
;;;;    identidade de ponteiro (`eq`). Metadados associados a cada enumerador
;;;;    ficam em *alists* (`((:chave . valor) ...)`) consultadas com `assoc`,
;;;;    `cadr`/`cddr` e `position`.
;;;;
;;;; 4. Arrays especializados de inteiros de 32 bits:
;;;;    Em `city-history`, cada série temporal (10 anos + 120 anos = 240 pontos)
;;;;    usa `(make-array 240 :element-type '(signed-byte 32))`, criando um
;;;;    vetor contíguo na memória equivalente a `int[240]` no Java.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Tipos geométricos (CityLocation, CityDimension, CityRect)
;;; ============================================================================

(defstruct (city-location (:constructor make-city-location (&optional (x 0) (y 0))))
  "Coordenada inteira (X, Y) no grid do mapa da cidade (equivale a `CityLocation`)."
  (x 0 :type fixnum)
  (y 0 :type fixnum))

(defun city-location-equal (a b)
  "Retorna T se A e B forem instâncias de `city-location` com mesmos X e Y."
  (and (typep a 'city-location)
       (typep b 'city-location)
       (= (city-location-x a) (city-location-x b))
       (= (city-location-y a) (city-location-y b))))

(defstruct (city-dimension (:constructor make-city-dimension (&optional (width 0) (height 0))))
  "Dimensão inteira (WIDTH x HEIGHT) em tiles (equivale a `CityDimension`)."
  (width 0 :type fixnum)
  (height 0 :type fixnum))

(defun city-dimension-equal (a b)
  "Retorna T se A e B forem instâncias de `city-dimension` com mesma largura e altura."
  (and (typep a 'city-dimension)
       (typep b 'city-dimension)
       (= (city-dimension-width a) (city-dimension-width b))
       (= (city-dimension-height a) (city-dimension-height b))))

(defstruct (city-rect (:constructor make-city-rect (&optional (x 0) (y 0) (width 0) (height 0))))
  "Retângulo inteiro (X, Y, WIDTH, HEIGHT) no grid da cidade (equivale a `CityRect`)."
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (width 0 :type fixnum)
  (height 0 :type fixnum))

(defun city-rect-equal (a b)
  "Retorna T se A e B forem instâncias de `city-rect` com mesma origem e dimensões."
  (and (typep a 'city-rect)
       (typep b 'city-rect)
       (= (city-rect-x a) (city-rect-x b))
       (= (city-rect-y a) (city-rect-y b))
       (= (city-rect-width a) (city-rect-width b))
       (= (city-rect-height a) (city-rect-height b))))

;;; ============================================================================
;;; Velocidade da simulação — Speed (PAUSED, SLOW, NORMAL, FAST, SUPER_FAST)
;;; ============================================================================

(defparameter +speeds+
  '((:paused     . (999 . 0))
    (:slow       . (625 . 1))
    (:normal     . (125 . 1))
    (:fast       . (25  . 1))
    (:super-fast . (25  . 5)))
  "Alist de velocidades da simulação (espelho de `Speed.java`).
Cada entrada tem a forma `(keyword-velocidade . (atraso-animacao-ms . passos-sim-por-tick))`,
onde o atraso em milissegundos controla o timer da GUI e o segundo número indica
quantos passos de `step-sim` são executados a cada atualização.")

(defun speed-animation-delay (speed)
  "Retorna o atraso de animação em milissegundos configurado para a velocidade SPEED."
  (let ((entry (assoc speed +speeds+)))
    (unless entry (error "Unknown speed: ~S" speed))
    (cadr entry)))

(defun speed-sim-steps-per-update (speed)
  "Retorna a quantidade de passos de simulação executados por ciclo na velocidade SPEED."
  (let ((entry (assoc speed +speeds+)))
    (unless entry (error "Unknown speed: ~S" speed))
    (cddr entry)))

(defun speed-ordinal (speed)
  "Retorna o índice ordinal (0..4) de SPEED na tabela `+speeds+`, compatível
com `Speed.ordinal()` em Java."
  (or (position speed +speeds+ :key #'car)
      (error "Unknown speed: ~S" speed)))

(defun ordinal-to-speed (ord)
  "Converte um índice ordinal inteiro ORD (0..4) para a keyword de velocidade
correspondente, retornando `:normal` caso ORD esteja fora da faixa válida."
  (if (and (integerp ord) (<= 0 ord (1- (length +speeds+))))
      (car (nth ord +speeds+))
      :normal))

;;; ============================================================================
;;; Modos de visualização do mapa — MapState (14 filtros/overlays)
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
    :police-overlay)
  "Lista dos 14 modos de filtragem e sobreposição (overlays) do minimapa,
espelhando `MapState.java`: 5 filtros de camada (tudo, zonas R/C/I, transporte)
e 9 overlays analíticos (população, crescimento, valor do terreno, crime,
poluição, tráfego, energia, cobertura de bombeiros e cobertura policial).")

;;; ============================================================================
;;; Desastres — Disaster (6 desastres acionáveis)
;;; ============================================================================

(defparameter +disasters+
  '(:monster :fire :flood :meltdown :tornado :earthquake)
  "Lista dos 6 tipos de desastres disponíveis no motor (`Disaster.java`):
monstro, incêndio, enchente, colapso nuclear, tornado e terremoto.")

;;; ============================================================================
;;; Nível de dificuldade — GameLevel (0=Fácil, 1=Médio, 2=Difícil)
;;; ============================================================================

;; Limites numéricos válidos de dificuldade (compatíveis com o formato .cty).
(defconstant +min-game-level+ 0)
(defconstant +max-game-level+ 2)

(defun game-level-valid-p (level)
  "Retorna T se LEVEL for um inteiro dentro da faixa válida [0, 2]."
  (and (integerp level)
       (<= +min-game-level+ level +max-game-level+)))

(defun game-level-starting-funds (level)
  "Retorna o orçamento inicial da cidade para o nível LEVEL:
0 (Fácil) = $20.000, 1 (Médio) = $10.000, 2 (Difícil) = $5.000.
Usa `ecase` (case exaustivo) para sinalizar erro caso LEVEL seja inválido."
  (ecase level
    (0 20000)
    (1 10000)
    (2 5000)))

;;; ============================================================================
;;; Efeitos sonoros — Sound (14 identificadores de áudio)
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
    (:monster        . "zombie-roar-5"))
  "Alist que mapeia cada keyword de efeito sonoro (`Sound.java`) ao nome-base
do arquivo `.wav` correspondente (ou `nil` para `:bulldoze`, que é silencioso
no MicropolisJ).")

(defun sound-wav-name (sound)
  "Retorna o nome-base do arquivo `.wav` associado a SOUND (ou `nil` se mudo)."
  (let ((entry (assoc sound +sounds+)))
    (unless entry (error "Unknown sound: ~S" sound))
    (cdr entry)))

;;; ============================================================================
;;; Tipos de sprites móveis — SpriteKind (8 tipos: objectId . numFrames)
;;; ============================================================================

(defparameter +sprite-kinds+
  '((:tra . (1 . 5))
    (:cop . (2 . 8))
    (:air . (3 . 11))
    (:shi . (4 . 8))
    (:god . (5 . 16))
    (:tor . (6 . 3))
    (:exp . (7 . 6))
    (:bus . (8 . 4)))
  "Alist de metadados dos 8 tipos de sprites (`SpriteKind.java`):
trem (`:tra`), helicóptero (`:cop`), avião (`:air`), navio (`:shi`), monstro
(`:god`), tornado (`:tor`), explosão (`:exp`) e ônibus (`:bus`).
Cada entrada tem o formato `(kind . (object-id . num-frames))`, usado tanto
na simulação quanto para localizar sprites `obj<id>-<frame>.png`.")

(defun sprite-kind-object-id (kind)
  "Retorna o identificador numérico `objectId` (1..8) do tipo de sprite KIND."
  (let ((entry (assoc kind +sprite-kinds+)))
    (unless entry (error "Unknown sprite kind: ~S" kind))
    (cadr entry)))

(defun sprite-kind-num-frames (kind)
  "Retorna o número total de quadros de animação do tipo de sprite KIND."
  (let ((entry (assoc kind +sprite-kinds+)))
    (unless entry (error "Unknown sprite kind: ~S" kind))
    (cddr entry)))

;;; ============================================================================
;;; Ferramentas de construção — MicropolisTool (16 ferramentas: tamanho . custo)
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
    (:query       . (1 . 0)))
  "Alist das 16 ferramentas disponíveis na barra lateral (`MicropolisTool.java`).
Cada entrada tem o formato `(tool-keyword . (tamanho-em-tiles . custo-base))`.
Todas as ferramentas têm pegada quadrada (1x1, 3x3, 4x4 ou 6x6).")

(defun tool-size (tool)
  "Retorna a dimensão lateral (em tiles) da ferramenta quadrada TOOL."
  (let ((entry (assoc tool +tools+)))
    (unless entry (error "Unknown tool: ~S" tool))
    (cadr entry)))

(defun tool-width (tool)
  "Retorna a largura (em tiles) da ferramenta TOOL (igual a `tool-size`)."
  (tool-size tool))

(defun tool-height (tool)
  "Retorna a altura (em tiles) da ferramenta TOOL (igual a `tool-size`)."
  (tool-size tool))

(defun tool-cost (tool)
  "Retorna o custo base em dólares de aplicação da ferramenta TOOL."
  (let ((entry (assoc tool +tools+)))
    (unless entry (error "Unknown tool: ~S" tool))
    (cddr entry)))

;;; ============================================================================
;;; Resultados de ferramenta e problemas da cidade — ToolResult & CityProblem
;;; ============================================================================

(defparameter +tool-results+
  '(:success :none :uh-oh :insufficient-funds)
  "Códigos de retorno da aplicação de uma ferramenta (`ToolResult.java`):
`:success` (aplicada), `:none` (sem efeito), `:uh-oh` (terreno inválido ou
obstruído) e `:insufficient-funds` (saldo insuficiente).")

(defparameter +city-problems+
  '(:crime :pollution :housing :taxes :traffic :unemployment :fire)
  "Os 7 problemas urbanos votados pelos cidadãos na avaliação anual
(`CityProblem.java`): crime, poluição, moradia, impostos, tráfego,
desemprego e incêndios.")

;;; ============================================================================
;;; Mensagens do motor — MicropolisMessage (45 mensagens; 17 no NotificationPane)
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
    :planecrash-report)
  "Subconjunto das 17 mensagens críticas (marcos populacionais, alertas graves
e relatórios de desastres/acidentes) marcadas em `MicropolisMessage.java` para
abrir o painel visual `NotificationPane` com localização no mapa.")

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
    :rioting-report :no-nuclear-plants)
  "Lista completa das 45 mensagens que o motor de simulação pode disparar para
os observadores/GUI (`MicropolisMessage.java`).")

(defun message-use-notification-pane-p (msg)
  "Retorna T se a mensagem MSG deve ser apresentada no `NotificationPane`
(além da barra de mensagens padrão), ou NIL caso contrário."
  (not (null (member msg +notification-pane-messages+))))

;;; ============================================================================
;;; DTOs: ZoneStatus, BudgetNumbers, CityBudget, FinancialHistory, CityHistory
;;; ============================================================================

(defstruct zone-status
  "Relatório de inspeção retornado pela ferramenta Query (`ZoneStatus.java`).
Todos os campos numéricos são índices de categoria traduzidos via bundles i18n:
`building` (ID de descrição do tile), `pop-density` (0..3), `land-value` (0..3),
`crime-level` (0..3), `pollution` (0..3) e `growth-rate` (0..3)."
  (building 0 :type fixnum)
  (pop-density 0 :type fixnum)
  (land-value 0 :type fixnum)
  (crime-level 0 :type fixnum)
  (pollution 0 :type fixnum)
  (growth-rate 0 :type fixnum))

(defstruct budget-numbers
  "Resumo calculado do orçamento anual exibido no diálogo Budget (`BudgetNumbers.java`).
Agrupa alíquota de impostos, arrecadação, despesas operacionais, saldo anterior
e projetado, além dos valores solicitados, financiados e percentuais de repasse
(`double-float` em [0.0d0, 1.0d0]) para estradas, bombeiros e polícia."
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
  "Estado financeiro vivo da cidade (`CityBudget.java`): caixa disponível
(`total-funds`), imposto acumulado no ano (`tax-fund`) e reservas (escrow)
mensais acumuladas para estradas, bombeiros e polícia."
  (total-funds 0 :type fixnum)
  (tax-fund 0 :type fixnum)
  (road-fund-escrow 0 :type fixnum)
  (fire-fund-escrow 0 :type fixnum)
  (police-fund-escrow 0 :type fixnum))

(defstruct financial-history-entry
  "Registro histórico anual de finanças da cidade (`FinancialHistory` em
`Micropolis.java`), mantido em uma lista para relatórios e inspeção."
  (city-time 0 :type fixnum)
  (total-funds 0 :type fixnum)
  (tax-income 0 :type fixnum)
  (operating-expenses 0 :type fixnum))

(defun make-history-vector ()
  "Aloca um vetor especializado de 240 inteiros de 32 bits com sinal
(`(signed-byte 32)`), preenchido com zeros. Os índices 0..119 guardam o
histórico mensal dos últimos 10 anos e 120..239 o histórico de 120 anos."
  (make-array 240 :element-type '(signed-byte 32) :initial-element 0))

(defstruct city-history
  "Séries temporais usadas na janela de gráficos históricos (`CityHistory.java`)
e serializadas diretamente no arquivo binário `.cty`.
Armazena 6 vetores de 240 amostras (residencial, comercial, industrial, caixa,
poluição e crime) mais os picos máximos históricos R/C/I para normalização."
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
