;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ============================================================================
;;;; SUBSISTEMA TRANSACIONAL DE FERRAMENTAS DO PREFEITO (tools.lisp)
;;;; ============================================================================
;;;;
;;;; Papel do módulo:
;;;;   Implementa todas as ferramentas interativas de construção e demolição
;;;;   (zonas R/C/I, edifícios públicos, parques, estradas, trilhos, fiação
;;;;   elétrica e trator/demolidor), reproduzindo a arquitetura transacional do
;;;;   MicropolisJ (`ToolEffectIfc`, `ToolPreview`, `ToolEffect`,
;;;;   `TranslatedToolEffect`, `ToolStroke`, `BuildingTool`, `RoadLikeTool` e
;;;;   `Bulldozer`).
;;;;
;;;; Arquitetura, padrões de projeto e recursos CLOS destacados:
;;;;
;;;; 1. Protocolo Genérico CLOS (substituindo a interface Java `ToolEffectIfc`):
;;;;    Cinco funções genéricas (`defgeneric`) definem o contrato polimórfico de
;;;;    um alvo de edição: `tool-get-tile`, `tool-set-tile`, `tool-spend`,
;;;;    `tool-make-sound` e `tool-set-result`. Qualquer objeto que implemente
;;;;    esses `defmethod`s — `tool-preview`, `tool-effect` ou
;;;;    `translated-tool-effect` — pode ser manipulado de modo transparente pelas
;;;;    rotinas de construção e auto-conexão.
;;;;
;;;; 2. Padrão Command / Staging-Preview com semântica *Read-Your-Own-Writes* e
;;;;    commit atômico:
;;;;    - `tool-preview` atua como um buffer bidimensional que cresce sob demanda
;;;;      nas quatro direções (`%tool-preview-expand-to`), guardando apenas as
;;;;      células tocadas (as demais permanecem `+clear+`), o custo acumulado,
;;;;      os sons pendentes e o código de resultado. Serve tanto para desenhar a
;;;;      pré-visualização na tela quanto como área de preparação (*staging*).
;;;;    - `tool-effect` associa um `tool-preview` a uma `city` real e implementa
;;;;      *read-your-own-writes*: `tool-get-tile` lê primeiro do `tool-preview` e
;;;;      só consulta a cidade quando a célula ainda é `+clear+`. Assim, etapas
;;;;      intermediárias (como `fix-zone` ou construção de pontes) já enxergam os
;;;;      tiles recém-colocados antes de qualquer mutação real no mapa.
;;;;    - `commit-tool-effect` valida atomicamente os limites do mapa (`:uh-oh`) e
;;;;      o saldo do tesouro (`:insufficient-funds`); somente se tudo estiver
;;;;      válido aplica os tiles na cidade, dispara os sons e debita o custo.
;;;;
;;;; 3. Padrão Decorator + Macro higiênica (`translated-tool-effect` e
;;;;    `with-translated-effect`):
;;;;    `translated-tool-effect` encapsula outro efeito somando um deslocamento
;;;;    fixo `(dx, dy)` a todas as coordenadas. Isso permite que funções como
;;;;    `fix-single`, `%lay-road` e `%doze-field` trabalhem sempre na origem
;;;;    local `(0, 0)` com vizinhos em `(-1, 0)`, `(1, 0)`, `(0, -1)`, `(0, 1)`.
;;;;    A macro `with-translated-effect` encapsula a criação desse decorador num
;;;;    bloco léxico conciso.
;;;;
;;;; 4. Padrão Factory Method e especialização CLOS (`begin-tool-stroke`):
;;;;    `begin-tool-stroke` instancia a subclasse correta de `tool-stroke`
;;;;    (`bulldozer-tool`, `road-like-tool`, `building-tool` ou `tool-stroke`)
;;;;    conforme a ferramenta escolhida. Métodos especializados personalizam o
;;;;    arraste (`drag-tool-to`), o retângulo de atuação (`tool-stroke-bounds`) e
;;;;    a execução (`apply-tool-area` / `apply-tool-1`).
;;;;
;;;; 5. Convergência bidirecional em `road-like-tool`:
;;;;    Pontes de estrada, trilho e fios sobre água exigem um segmento já
;;;;    construído em um vizinho ortogonal para saber sua orientação. Ao arrastar
;;;;    um segmento que cruza um rio, `apply-tool-area` alterna passadas para
;;;;    frente (`%road-like-apply-forward`) e para trás (`%road-like-apply-backward`),
;;;;    aplicando UM único tile por passada até convergir — permitindo que a ponte
;;;;    avance célula por célula a partir de qualquer uma das margens.
;;;;
;;;; 6. Demolição em duas passadas em `bulldozer-tool`:
;;;;    Passada 1 limpa todos os tiles individualmente demolíveis (`%doze-field`),
;;;;    restaurando água ou terra e corrigindo conexões vizinhas; Passada 2
;;;;    localiza centros de zonas multi-tile (`tile-zone-center-p`), emite o som
;;;;    de explosão adequado à área e preenche o footprint com entulho (`%put-rubble`).

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Protocolo Genérico CLOS: ToolEffectIfc
;;; ============================================================================

(defgeneric tool-get-tile (eff dx dy)
  (:documentation "Lê o tile visível no deslocamento relativo `(DX, DY)` do efeito `EFF`."))

(defgeneric tool-set-tile (eff dx dy tile-value)
  (:documentation "Registra o novo tile `TILE-VALUE` no deslocamento relativo `(DX, DY)` de `EFF`."))

(defgeneric tool-spend (eff amount)
  (:documentation "Acumula o custo financeiro `AMOUNT` na transação de ferramenta `EFF`."))

(defgeneric tool-make-sound (eff dx dy sound)
  (:documentation "Agenda a reprodução do efeito sonoro `SOUND` na posição `(DX, DY)` de `EFF`."))

(defgeneric tool-set-result (eff result)
  (:documentation "Define o código de resultado simbólico `RESULT` (ex.: `:uh-oh`, `:none`) em `EFF`."))

;;; ============================================================================
;;; ToolPreview (buffer de staging expansível dinamicamente nas 4 direções)
;;; ============================================================================

(defstruct sound-info
  "Registro de um efeito sonoro agendado em `(x, y)` durante uma operação de ferramenta."
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (sound nil :type keyword))

(defclass tool-preview ()
  ((offset-x :initform 0 :accessor tool-preview-offset-x :type fixnum)
   (offset-y :initform 0 :accessor tool-preview-offset-y :type fixnum)
   (width    :initform 0 :accessor tool-preview-width :type fixnum)
   (height   :initform 0 :accessor tool-preview-height :type fixnum)
   (tiles    :initform nil :accessor tool-preview-tiles)
   (cost     :initform 0 :accessor tool-preview-cost :type fixnum)
   (result   :initform :none :accessor tool-preview-result :type keyword)
   (sounds   :initform nil :accessor tool-preview-sounds :type list))
  (:documentation "Buffer bidimensional expansível que armazena tiles modificados, custo e sons de uma ferramenta.
A célula lógica `(dx, dy)` é mapeada para o índice físico `(+ offset-y dy)` e `(+ offset-x dx)`
na matriz `tiles`. Células não modificadas contêm a sentinela `+clear+` (-1)."))

(defun make-tool-preview ()
  "Cria um `tool-preview` inicialmente vazio."
  (make-instance 'tool-preview))

(defun tool-preview-bounds (pv)
  "Retorna um `city-rect` descrevendo a caixa delimitadora lógica atualmente alocada em `PV`."
  (make-city-rect (- (tool-preview-offset-x pv))
                  (- (tool-preview-offset-y pv))
                  (tool-preview-width pv)
                  (tool-preview-height pv)))

(defun %tool-preview-in-range-p (pv dx dy)
  "Retorna verdadeiro se a coordenada lógica `(DX, DY)` cair dentro da matriz já alocada em `PV`."
  (let ((ix (+ (tool-preview-offset-x pv) dx))
        (iy (+ (tool-preview-offset-y pv) dy)))
    (and (<= 0 iy) (< iy (tool-preview-height pv))
         (<= 0 ix) (< ix (tool-preview-width pv)))))

(defun %tool-preview-expand-to (pv dx dy)
  "Expande dinamicamente a matriz interna de `PV` para incluir `(DX, DY)`, se necessário.
Na primeira escrita, aloca uma matriz 1×1 centrada em `(dx, dy)`. Em escritas seguintes fora
dos limites atuais, calcula o acréscimo nas 4 bordas (`add-left`, `add-right`, `add-top`,
`add-bottom`), copia os tiles anteriores para a nova matriz e ajusta `offset-x`/`offset-y`."
  (when (or (null (tool-preview-tiles pv)) (zerop (tool-preview-height pv)))
    (setf (tool-preview-tiles pv)
          (make-array '(1 1) :element-type '(signed-byte 16) :initial-element +clear+)
          (tool-preview-width pv) 1
          (tool-preview-height pv) 1
          (tool-preview-offset-x pv) (- dx)
          (tool-preview-offset-y pv) (- dy))
    (return-from %tool-preview-expand-to))
  (let* ((ox (tool-preview-offset-x pv))
         (oy (tool-preview-offset-y pv))
         (old-w (tool-preview-width pv))
         (old-h (tool-preview-height pv))
         (add-left (max 0 (- (+ ox dx))))
         (add-right (max 0 (- (1+ (+ ox dx)) old-w)))
         (add-top (max 0 (- (+ oy dy))))
         (add-bottom (max 0 (- (1+ (+ oy dy)) old-h))))
    (when (or (> add-left 0) (> add-right 0) (> add-top 0) (> add-bottom 0))
      (let* ((new-w (+ old-w add-left add-right))
             (new-h (+ old-h add-top add-bottom))
             (old-arr (tool-preview-tiles pv))
             (new-arr (make-array (list new-h new-w)
                                  :element-type '(signed-byte 16)
                                  :initial-element +clear+)))
        ;; Copia o conteúdo anterior deslocado pelo espaço adicionado acima e à esquerda.
        (dotimes (y old-h)
          (dotimes (x old-w)
            (setf (aref new-arr (+ y add-top) (+ x add-left))
                  (aref old-arr y x))))
        (setf (tool-preview-tiles pv) new-arr
              (tool-preview-width pv) new-w
              (tool-preview-height pv) new-h
              (tool-preview-offset-x pv) (+ ox add-left)
              (tool-preview-offset-y pv) (+ oy add-top))))))

(defmethod tool-get-tile ((pv tool-preview) dx dy)
  "Retorna o tile gravado em `(DX, DY)` no buffer `PV`, ou `+clear+` se fora do intervalo."
  (if (%tool-preview-in-range-p pv dx dy)
      (aref (tool-preview-tiles pv)
            (+ (tool-preview-offset-y pv) dy)
            (+ (tool-preview-offset-x pv) dx))
      +clear+))

(defmethod tool-set-tile ((pv tool-preview) dx dy tile-value)
  "Expande `PV` se necessário e grava `TILE-VALUE` em `(DX, DY)`."
  (%tool-preview-expand-to pv dx dy)
  (setf (aref (tool-preview-tiles pv)
              (+ (tool-preview-offset-y pv) dy)
              (+ (tool-preview-offset-x pv) dx))
        tile-value))

(defmethod tool-spend ((pv tool-preview) amount)
  "Soma `AMOUNT` ao custo total acumulado em `PV`."
  (incf (tool-preview-cost pv) amount))

(defmethod tool-make-sound ((pv tool-preview) dx dy sound)
  "Enfileira um `sound-info` em ordem FIFO na lista de sons de `PV`."
  (setf (tool-preview-sounds pv)
        (nconc (tool-preview-sounds pv) (list (make-sound-info :x dx :y dy :sound sound)))))

(defmethod tool-set-result ((pv tool-preview) result)
  "Armazena o código de resultado `RESULT` em `PV`."
  (setf (tool-preview-result pv) result))

;;; ============================================================================
;;; ToolEffect (transação read-your-own-writes + commit atômico)
;;; ============================================================================

(defclass tool-effect ()
  ((city :initarg :city :reader tool-effect-city)
   (preview :initform (make-tool-preview) :reader tool-effect-preview)
   (origin-x :initarg :origin-x :initform 0 :reader tool-effect-origin-x :type fixnum)
   (origin-y :initarg :origin-y :initform 0 :reader tool-effect-origin-y :type fixnum))
  (:documentation "Transação de edição sobre `city` apoiada por um `tool-preview` interno.
Implementa leitura *read-your-own-writes* (enxergando alterações ainda em staging) e
aplicação atômica via `commit-tool-effect`."))

(defun make-tool-effect (city &optional (origin-x 0) (origin-y 0))
  "Cria um `tool-effect` vinculado a `CITY` com origem opcional `(ORIGIN-X, ORIGIN-Y)`."
  (make-instance 'tool-effect :city city :origin-x origin-x :origin-y origin-y))

(defmethod tool-get-tile ((eff tool-effect) dx dy)
  "Implementa *read-your-own-writes*: consulta primeiro o `preview` e, se a célula ainda
for `+clear+`, recorre ao mapa real de `city` (retornando `+dirt+` fora dos limites)."
  (let ((c (tool-get-tile (tool-effect-preview eff) dx dy)))
    (if (/= c +clear+)
        c
        (let ((city (tool-effect-city eff))
              (x (+ (tool-effect-origin-x eff) dx))
              (y (+ (tool-effect-origin-y eff) dy)))
          (if (test-bounds city x y)
              (get-tile city x y)
              +dirt+)))))

(defmethod tool-set-tile ((eff tool-effect) dx dy tile-value)
  "Delega a escrita de `TILE-VALUE` em `(DX, DY)` ao `tool-preview` de `EFF`."
  (tool-set-tile (tool-effect-preview eff) dx dy tile-value))

(defmethod tool-spend ((eff tool-effect) amount)
  "Delega a acumulação de custo `AMOUNT` ao `tool-preview` de `EFF`."
  (tool-spend (tool-effect-preview eff) amount))

(defmethod tool-make-sound ((eff tool-effect) dx dy sound)
  "Delega o agendamento do som `SOUND` ao `tool-preview` de `EFF`."
  (tool-make-sound (tool-effect-preview eff) dx dy sound))

(defmethod tool-set-result ((eff tool-effect) result)
  "Delega a gravação do código `RESULT` ao `tool-preview` de `EFF`."
  (tool-set-result (tool-effect-preview eff) result))

(defun commit-tool-effect (eff)
  "Valida atomicamente limites do mapa e saldo disponível e então confirma `EFF` em `city`.
Retorna `:uh-oh` se qualquer tile em staging sair do mapa, `:insufficient-funds` se o
tesouro não cobrir o custo, `:success` se ao menos um tile foi alterado com custo não nulo,
ou o `result` registrado no preview caso contrário."
  (let* ((city (tool-effect-city eff))
         (pv (tool-effect-preview eff))
         (ox (tool-effect-origin-x eff))
         (oy (tool-effect-origin-y eff))
         (px (tool-preview-offset-x pv))
         (py (tool-preview-offset-y pv))
         (pw (tool-preview-width pv))
         (ph (tool-preview-height pv)))
    ;; 1) Validação atômica de limites antes de qualquer mutação na cidade
    (when (and (> pw 0) (> ph 0)
               (or (< (- ox px) 0)
                   (> (+ (- ox px) pw) (city-width city))
                   (< (- oy py) 0)
                   (> (+ (- oy py) ph) (city-height city))))
      (return-from commit-tool-effect :uh-oh))
    ;; 2) Validação atômica de saldo disponível
    (when (< (city-budget-total-funds (city-budget city)) (tool-preview-cost pv))
      (return-from commit-tool-effect :insufficient-funds))
    ;; 3) Aplicação efetiva dos tiles, sons e cobrança financeira
    (let ((any-found nil)
          (tiles (tool-preview-tiles pv)))
      (when tiles
        (dotimes (y ph)
          (dotimes (x pw)
            (let ((c (aref tiles y x)))
              (when (/= c +clear+)
                (set-tile city (+ ox x (- px)) (+ oy y (- py)) c)
                (setf any-found t))))))
      (dolist (si (tool-preview-sounds pv))
        (fire-city-sound city (sound-info-sound si)
                         (make-city-location (sound-info-x si) (sound-info-y si))))
      (if (and any-found (/= (tool-preview-cost pv) 0))
          (progn
            (spend-funds city (tool-preview-cost pv))
            :success)
          (tool-preview-result pv)))))

;;; ============================================================================
;;; TranslatedToolEffect (Padrão Decorator de Coordenadas + Macro)
;;; ============================================================================

(defclass translated-tool-effect ()
  ((base :initarg :base :reader translated-base)
   (dx :initarg :dx :reader translated-dx :type fixnum)
   (dy :initarg :dy :reader translated-dy :type fixnum))
  (:documentation "Decorator CLOS que envolve um efeito `base` transladando todas as coordenadas por `(dx, dy)`.
Permite compor operações locais em `(0, 0)` sem propagar deslocamentos absolutos manualmente."))

(defun make-translated-tool-effect (base dx dy)
  "Instancia um `translated-tool-effect` sobre `BASE` deslocado por `(DX, DY)`."
  (make-instance 'translated-tool-effect :base base :dx dx :dy dy))

(defmacro with-translated-effect ((var base dx dy) &body body)
  "Vincula `VAR` a um `translated-tool-effect` sobre `BASE` deslocado por `(DX, DY)` durante `BODY`."
  `(let ((,var (make-translated-tool-effect ,base ,dx ,dy)))
     ,@body))

(defmethod tool-get-tile ((eff translated-tool-effect) x y)
  "Lê o tile em `(X + dx, Y + dy)` no efeito base."
  (tool-get-tile (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff))))

(defmethod tool-set-tile ((eff translated-tool-effect) x y tile-value)
  "Grava `TILE-VALUE` em `(X + dx, Y + dy)` no efeito base."
  (tool-set-tile (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff)) tile-value))

(defmethod tool-make-sound ((eff translated-tool-effect) x y sound)
  "Agenda `SOUND` em `(X + dx, Y + dy)` no efeito base."
  (tool-make-sound (translated-base eff) (+ x (translated-dx eff)) (+ y (translated-dy eff)) sound))

(defmethod tool-spend ((eff translated-tool-effect) amount)
  "Repassa a cobrança `AMOUNT` diretamente ao efeito base."
  (tool-spend (translated-base eff) amount))

(defmethod tool-set-result ((eff translated-tool-effect) result)
  "Repassa o código de resultado `RESULT` diretamente ao efeito base."
  (tool-set-result (translated-base eff) result))

(defun effect-tile-dozeable-p (eff)
  "Versão transacional de `tile-dozeable-at-p` operando na origem `(0, 0)` de `EFF`.
Equivale a `Micropolis.isTileDozeable(ToolEffectIfc eff)` e consulta a visão
*read-your-own-writes* de `EFF` para detectar tiles órfãos de zonas já modificadas."
  (let* ((my-tile (tool-get-tile eff 0 0))
         (ts (get-tile-spec my-tile)))
    (cond
      ((null ts) nil)
      ((tile-spec-can-bulldoze ts) t)
      ((tile-spec-owner ts)
       (let ((base-tile (tool-get-tile eff (- (tile-spec-owner-offset-x ts))
                                           (- (tile-spec-owner-offset-y ts)))))
         (/= (tile-spec-tile-number (tile-spec-owner ts)) base-tile)))
      (t nil))))

;;; ============================================================================
;;; Hierarquia ToolStroke (base, BuildingTool, RoadLikeTool, Bulldozer)
;;; ============================================================================

(defclass tool-stroke ()
  ((city :initarg :city :reader tool-stroke-city)
   (tool :initarg :tool :reader tool-stroke-tool :type keyword)
   (xpos :initarg :xpos :accessor tool-stroke-xpos :type fixnum)
   (ypos :initarg :ypos :accessor tool-stroke-ypos :type fixnum)
   (xdest :initarg :xdest :accessor tool-stroke-xdest :type fixnum)
   (ydest :initarg :ydest :accessor tool-stroke-ydest :type fixnum)
   (in-preview :initform nil :accessor tool-stroke-in-preview :type boolean))
  (:documentation "Classe base CLOS que representa um gesto interativo (clique ou arraste) de ferramenta.
Mantém o ponto inicial `(xpos, ypos)`, o destino atual `(xdest, ydest)` e a flag
`in-preview` (usada para suprimir aleatoriedade durante pré-visualizações na UI)."))

(defclass building-tool (tool-stroke) ()
  (:documentation "Subclasse de `tool-stroke` para edifícios únicos (bombeiros, polícia, usinas, estádio, porto, aeroporto).
Ao arrastar, move a âncora junto com o cursor em vez de desenhar um retângulo de múltiplos edifícios."))

(defclass road-like-tool (tool-stroke) ()
  (:documentation "Subclasse de `tool-stroke` para infraestrutura linear (`:roads`, `:rail`, `:wire`).
Restringe o arraste ao eixo horizontal ou vertical predominante e usa convergência bidirecional."))

(defclass bulldozer-tool (tool-stroke) ()
  (:documentation "Subclasse de `tool-stroke` para demolição (`:bulldozer`) em duas passadas: tiles simples e centros de zona."))

(defun begin-tool-stroke (city tool xpos ypos)
  "Factory Method que cria a subclasse CLOS apropriada de `tool-stroke` para `TOOL` em `(XPOS, YPOS)`.
Espelha `MicropolisTool.beginStroke`."
  (let ((cls (case tool
               (:bulldozer 'bulldozer-tool)
               ((:wire :roads :rail) 'road-like-tool)
               ((:fire :police :stadium :seaport :powerplant :nuclear :airport) 'building-tool)
               (otherwise 'tool-stroke))))
    (make-instance cls :city city :tool tool :xpos xpos :ypos ypos :xdest xpos :ydest ypos)))

(defgeneric drag-tool-to (stroke xdest ydest)
  (:documentation "Atualiza o gesto `STROKE` enquanto o usuário arrasta o cursor até `(XDEST, YDEST)`."))

(defgeneric tool-stroke-bounds (stroke)
  (:documentation "Calcula o `city-rect` abrangido pelo gesto `STROKE` segundo a geometria da ferramenta."))

(defgeneric apply-tool-area (stroke eff)
  (:documentation "Aplica o gesto `STROKE` em toda a sua área sobre o efeito transacional `EFF`."))

(defgeneric apply-tool-1 (stroke eff)
  (:documentation "Aplica uma única unidade da ferramenta de `STROKE` na origem `(0, 0)` de `EFF`."))

(defmethod drag-tool-to ((s tool-stroke) xdest ydest)
  "Estende o retângulo de arraste mantendo `(xpos, ypos)` fixo e atualizando `(xdest, ydest)`."
  (setf (tool-stroke-xdest s) xdest
        (tool-stroke-ydest s) ydest)
  s)

(defmethod drag-tool-to ((s building-tool) xdest ydest)
  "Reposiciona o edifício único diretamente para `(XDEST, YDEST)` (sem multiplicação por arraste)."
  (setf (tool-stroke-xpos s) xdest
        (tool-stroke-ypos s) ydest
        (tool-stroke-xdest s) xdest
        (tool-stroke-ydest s) ydest)
  s)

(defun tool-stroke-location (stroke)
  "Retorna a `city-location` correspondente ao ponto inicial `(xpos, ypos)` de `STROKE`."
  (make-city-location (tool-stroke-xpos stroke) (tool-stroke-ypos stroke)))

(defmethod tool-stroke-bounds ((s tool-stroke))
  "Calcula o retângulo múltiplo do footprint `(tw × th)` da ferramenta entre origem e destino.
Para ferramentas de largura/altura `>= 3` (como zonas 3×3 ou usinas 4×4), desloca o canto
superior esquerdo em `-1` para que o clique fique no centro visual da zona."
  (let* ((tool (tool-stroke-tool s))
         (tw (tool-width tool))
         (th (tool-height tool))
         (xpos (tool-stroke-xpos s))
         (ypos (tool-stroke-ypos s))
         (xdest (tool-stroke-xdest s))
         (ydest (tool-stroke-ydest s))
         (rx (if (>= tw 3) (1- xpos) xpos))
         (rw 0)
         (ry (if (>= th 3) (1- ypos) ypos))
         (rh 0))
    (if (>= xdest xpos)
        (setf rw (* (1+ (truncate (- xdest xpos) tw)) tw))
        (progn
          (setf rw (* (1+ (truncate (- xpos xdest) tw)) th))
          (incf rx (- tw rw))))
    (if (>= ydest ypos)
        (setf rh (* (1+ (truncate (- ydest ypos) th)) th))
        (progn
          (setf rh (* (1+ (truncate (- ypos ydest) th)) th))
          (incf ry (- th rh))))
    (make-city-rect rx ry rw rh)))

(defmethod tool-stroke-bounds ((s road-like-tool))
  "Restringe o traçado de estradas, trilhos e fios a uma linha reta de espessura 1
no eixo (horizontal ou vertical) com maior deslocamento absoluto."
  (let ((xpos (tool-stroke-xpos s))
        (ypos (tool-stroke-ypos s))
        (xdest (tool-stroke-xdest s))
        (ydest (tool-stroke-ydest s)))
    (if (>= (abs (- xdest xpos)) (abs (- ydest ypos)))
        (make-city-rect (min xpos xdest) ypos (1+ (abs (- xdest xpos))) 1)
        (make-city-rect xpos (min ypos ydest) 1 (1+ (abs (- ydest ypos)))))))

(defun get-tool-preview (stroke)
  "Executa `STROKE` em modo pré-visualização (sem alterar a cidade) e retorna o `tool-preview`.
Usa `unwind-protect` para garantir que `in-preview` volte a `nil` mesmo sob exceção."
  (let ((eff (make-tool-effect (tool-stroke-city stroke))))
    (setf (tool-stroke-in-preview stroke) t)
    (unwind-protect
         (apply-tool-area stroke eff)
      (setf (tool-stroke-in-preview stroke) nil))
    (tool-effect-preview eff)))

(defun apply-tool-stroke (stroke)
  "Executa `STROKE` em um `tool-effect` transacional e realiza o commit atômico na cidade."
  (let ((eff (make-tool-effect (tool-stroke-city stroke))))
    (apply-tool-area stroke eff)
    (commit-tool-effect eff)))

(defun apply-tool (city tool xpos ypos)
  "Atalho para aplicar `TOOL` em um único ponto `(XPOS, YPOS)` de `CITY` (equivale a `MicropolisTool.apply`)."
  (apply-tool-stroke (begin-tool-stroke city tool xpos ypos)))

;;; ============================================================================
;;; Auxiliares de Auto-Conexão de Redes: fix-single, fix-zone, fix-border
;;; ============================================================================

(defun fix-single (eff)
  "Recalcula a variante gráfica do tile dinâmico (estrada, trilho ou fio) em `(0, 0)` de `EFF`.
Constrói uma máscara de 4 bits de adjacência (1=Norte, 2=Leste, 4=Sul, 8=Oeste) testando se
cada vizinho se conecta de volta ao centro, e consulta `+road-table+`, `+rail-table+` ou `+wire-table+`."
  (let ((tile (tool-get-tile eff 0 0)))
    (cond
      ((tile-road-dynamic-p tile)
       (let ((adj 0))
         (when (road-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (road-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (road-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (road-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +road-table+ adj))))
      ((tile-rail-dynamic-p tile)
       (let ((adj 0))
         (when (rail-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (rail-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (rail-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (rail-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +rail-table+ adj))))
      ((tile-wire-dynamic-p tile)
       (let ((adj 0))
         (when (wire-connects-south-p (tool-get-tile eff 0 -1)) (setf adj (logior adj 1)))
         (when (wire-connects-west-p  (tool-get-tile eff 1 0))  (setf adj (logior adj 2)))
         (when (wire-connects-north-p (tool-get-tile eff 0 1))  (setf adj (logior adj 4)))
         (when (wire-connects-east-p  (tool-get-tile eff -1 0)) (setf adj (logior adj 8)))
         (tool-set-tile eff 0 0 (aref +wire-table+ adj)))))))

(defun fix-zone (eff)
  "Atualiza as auto-conexões da célula `(0, 0)` e dos seus 4 vizinhos ortogonais."
  (fix-single eff)
  (with-translated-effect (e eff 0 -1) (fix-single e))
  (with-translated-effect (e eff -1 0) (fix-single e))
  (with-translated-effect (e eff 1 0)  (fix-single e))
  (with-translated-effect (e eff 0 1)  (fix-single e)))

(defun fix-border (eff width height)
  "Chama `fix-zone` ao longo de todo o perímetro de um retângulo `WIDTH × HEIGHT` em `EFF`,
reconectando estradas, trilhos e fios adjacentes após construir ou demolir um edifício."
  (dotimes (x width)
    (with-translated-effect (e eff x 0) (fix-zone e))
    (with-translated-effect (e eff x (1- height)) (fix-zone e)))
  (loop for y from 1 below (1- height) do
    (with-translated-effect (e eff 0 y) (fix-zone e))
    (with-translated-effect (e eff (1- width) y) (fix-zone e))))

;;; ============================================================================
;;; ToolStroke Base: Zonas (R/C/I), Edifícios e Parques
;;; ============================================================================

(defun %apply-zone (stroke eff base)
  "Constrói uma zona ou edifício multi-tile identificado pelo tile central `BASE`.
Verifica todas as células do footprint (`building-info`): permite auto-demolição (+$1 por
tile demolível) se `auto-bulldoze` estiver ativo; caso contrário marca `:uh-oh` e aborta.
Ao final, grava todos os tiles membros e ajusta conexões no perímetro com `fix-border`."
  (assert (tile-zone-center-p base))
  (let* ((city (tool-stroke-city stroke))
         (bi (tile-spec-building-info (get-tile-spec base)))
         (cost (tool-cost (tool-stroke-tool stroke)))
         (can-build t))
    (unless bi (error "Cannot apply-zone to #~D" base))
    (let ((w (building-info-width bi))
          (h (building-info-height bi))
          (members (building-info-members bi)))
      ;; Fase 1: verifica desimpedimento do terreno e acumula custos de auto-demolição
      (dotimes (row h)
        (dotimes (col w)
          (let ((tv (logand (tool-get-tile eff col row) +lomask+)))
            (when (/= tv +dirt+)
              (if (and (city-auto-bulldoze city) (can-auto-bulldoze-z-p tv))
                  (incf cost)
                  (setf can-build nil))))))
      (unless can-build
        (tool-set-result eff :uh-oh)
        (return-from %apply-zone nil))
      ;; Fase 2: cobra custo, grava a grade de tiles membros e ajusta bordas
      (tool-spend eff cost)
      (let ((idx 0))
        (dotimes (row h)
          (dotimes (col w)
            (tool-set-tile eff col row (aref members idx))
            (incf idx))))
      (fix-border eff w h)
      t)))

(defun %apply-park-tool (stroke eff)
  "Constrói um parque (4 variantes de árvores ou chafariz) em `(0, 0)` de `EFF`.
Em modo pré-visualização (`in-preview`), fixa a variante `z = 0` para evitar cintilação."
  (let* ((city (tool-stroke-city stroke))
         (cost (tool-cost (tool-stroke-tool stroke)))
         (cur (tool-get-tile eff 0 0)))
    (when (/= cur +dirt+)
      (unless (city-auto-bulldoze city)
        (tool-set-result eff :uh-oh)
        (return-from %apply-park-tool nil))
      (if (tile-rubble-p cur)
          (incf cost)
          (progn
            (tool-set-result eff :uh-oh)
            (return-from %apply-park-tool nil))))
    (let* ((z (if (tool-stroke-in-preview stroke)
                  0
                  (jrand-next-int (city-prng city) 5)))
           (tile (if (< z 4) (+ +woods2+ z) +fountain+)))
      (tool-spend eff cost)
      (tool-set-tile eff 0 0 tile)
      t)))

(defmethod apply-tool-area ((s tool-stroke) eff)
  "Percorre a grade do `tool-stroke-bounds` em passos `(tw, th)`, invocando `apply-tool-1`
com um `translated-tool-effect` posicionado em cada célula-base."
  (let* ((r (tool-stroke-bounds s))
         (tw (tool-width (tool-stroke-tool s)))
         (th (tool-height (tool-stroke-tool s))))
    (loop for i from 0 below (city-rect-height r) by th do
      (loop for j from 0 below (city-rect-width r) by tw do
        (with-translated-effect (sub eff (+ (city-rect-x r) j) (+ (city-rect-y r) i))
          (apply-tool-1 s sub))))))

(defmethod apply-tool-1 ((s tool-stroke) eff)
  "Despacha ferramentas de parque e zonas R/C/I na posição local `(0, 0)` de `EFF`."
  (ecase (tool-stroke-tool s)
    (:park        (%apply-park-tool s eff))
    (:residential (%apply-zone s eff +resclr+))
    (:commercial  (%apply-zone s eff +comclr+))
    (:industrial  (%apply-zone s eff +indclr+))))

(defmethod apply-tool-1 ((s building-tool) eff)
  "Despacha a construção dos edifícios públicos e infraestrutura pesada via `%apply-zone`."
  (ecase (tool-stroke-tool s)
    (:fire       (%apply-zone s eff +firestation+))
    (:police     (%apply-zone s eff +policestation+))
    (:powerplant (%apply-zone s eff +powerplant+))
    (:stadium    (%apply-zone s eff +stadium+))
    (:seaport    (%apply-zone s eff +port+))
    (:nuclear    (%apply-zone s eff +nuclear+))
    (:airport    (%apply-zone s eff +airport+))))

;;; ============================================================================
;;; RoadLikeTool: Estradas, Trilhos e Fios (com convergência bidirecional)
;;; ============================================================================

(defun %lay-rail (stroke eff)
  "Assenta um segmento de ferrovia em `(0, 0)` de `EFF` (custo $20 em terra, $100 sobre água).
Trata pontes ferroviárias (`+hrail+`/`+vrail+`) verificando vizinhos compatíveis nas 4
direções, cruzamentos com fios elétricos ou estradas e auto-demolição de terreno leve."
  (let* ((city (tool-stroke-city stroke))
         (cost 20)
         (tile (neutralize-road (tool-get-tile eff 0 0))))
    (cond
      ;; Caso 1: construção de ponte ferroviária sobre água (exige conexão adjacente)
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 100)
       (let ((et (neutralize-road (tool-get-tile eff 1 0))))
         (when (or (= et +railhpowerv+) (= et +hrail+) (<= +lhrail+ et +hrailroad+))
           (tool-set-tile eff 0 0 +hrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((wt (neutralize-road (tool-get-tile eff -1 0))))
         (when (or (= wt +railhpowerv+) (= wt +hrail+) (and (> wt +vrail+) (< wt +vrailroad+)))
           (tool-set-tile eff 0 0 +hrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((st (neutralize-road (tool-get-tile eff 0 1))))
         (when (or (= st +railvpowerh+) (= st +vrailroad+) (and (> st +hrail+) (< st +hrailroad+)))
           (tool-set-tile eff 0 0 +vrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (let ((nt (neutralize-road (tool-get-tile eff 0 -1))))
         (when (or (= nt +railvpowerh+) (= nt +vrailroad+) (and (> nt +hrail+) (< nt +hrailroad+)))
           (tool-set-tile eff 0 0 +vrail+)
           (tool-spend eff cost)
           (return-from %lay-rail t)))
       (return-from %lay-rail nil))
      ;; Caso 2: cruzamentos em nível com fios elétricos ou estradas existentes
      ((= tile +lhpower+) (tool-set-tile eff 0 0 +railvpowerh+))
      ((= tile +lvpower+) (tool-set-tile eff 0 0 +railhpowerv+))
      ((= tile +roads+)   (tool-set-tile eff 0 0 +vrailroad+))
      ((= tile +roads2+)  (tool-set-tile eff 0 0 +hrailroad+))
      ;; Caso 3: terreno comum (com auto-demolição opcional de árvores/entulho)
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-rail nil)))
       (tool-set-tile eff 0 0 +lhrail+)))
    (tool-spend eff cost)
    t))

(defun %lay-road (stroke eff)
  "Assenta um segmento de estrada em `(0, 0)` de `EFF` (custo $10 em terra, $50 sobre água).
Constrói pontes rodoviárias (`+hbridge+`/`+vbridge+`) quando há estrada adjacente,
cruzamentos com fios elétricos ou trilhos, ou estrada comum em terra."
  (let* ((city (tool-stroke-city stroke))
         (cost 10)
         (tile (tool-get-tile eff 0 0)))
    (cond
      ;; Caso 1: ponte rodoviária sobre água
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 50)
       (let ((et (neutralize-road (tool-get-tile eff 1 0))))
         (when (or (= et +vrailroad+) (= et +hbridge+) (<= +roads+ et +hroadpower+))
           (tool-set-tile eff 0 0 +hbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((wt (neutralize-road (tool-get-tile eff -1 0))))
         (when (or (= wt +vrailroad+) (= wt +hbridge+) (<= +roads+ wt +intersection+))
           (tool-set-tile eff 0 0 +hbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((st (neutralize-road (tool-get-tile eff 0 1))))
         (when (or (= st +hrailroad+) (= st +vroadpower+) (<= +vbridge+ st +intersection+))
           (tool-set-tile eff 0 0 +vbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (let ((nt (neutralize-road (tool-get-tile eff 0 -1))))
         (when (or (= nt +hrailroad+) (= nt +vroadpower+) (<= +vbridge+ nt +intersection+))
           (tool-set-tile eff 0 0 +vbridge+)
           (tool-spend eff cost)
           (return-from %lay-road t)))
       (return-from %lay-road nil))
      ;; Caso 2: cruzamentos com fios elétricos ou trilhos
      ((= tile +lhpower+) (tool-set-tile eff 0 0 +vroadpower+))
      ((= tile +lvpower+) (tool-set-tile eff 0 0 +hroadpower+))
      ((= tile +lhrail+)  (tool-set-tile eff 0 0 +hrailroad+))
      ((= tile +lvrail+)  (tool-set-tile eff 0 0 +vrailroad+))
      ;; Caso 3: terreno comum
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-road nil)))
       (tool-set-tile eff 0 0 +roads+)))
    (tool-spend eff cost)
    t))

(defun %lay-wire (stroke eff)
  "Assenta uma linha de transmissão elétrica em `(0, 0)` de `EFF` ($5 em terra, $25 sobre água).
Sobre água, escolhe travessia `+vpower+` ou `+hpower+` conforme vizinho condutor compatível;
sobre estradas ou trilhos, cria os respectivos tiles de cruzamento."
  (let* ((city (tool-stroke-city stroke))
         (cost 5)
         (tile (neutralize-road (tool-get-tile eff 0 0))))
    (cond
      ;; Caso 1: travessia de linha de energia sobre água
      ((or (= tile +river+) (= tile +redge+) (= tile +channel+))
       (setf cost 25)
       (let* ((tmp (tool-get-tile eff 1 0))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +hroadpower+) (/= tmpn +railhpowerv+) (/= tmpn +hpower+))
           (tool-set-tile eff 0 0 +vpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff -1 0))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +hroadpower+) (/= tmpn +railhpowerv+) (/= tmpn +hpower+))
           (tool-set-tile eff 0 0 +vpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff 0 1))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +vroadpower+) (/= tmpn +railvpowerh+) (/= tmpn +vpower+))
           (tool-set-tile eff 0 0 +hpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (let* ((tmp (tool-get-tile eff 0 -1))
              (tmpn (neutralize-road tmp)))
         (when (and (tile-conductive-p tmp)
                    (/= tmpn +vroadpower+) (/= tmpn +railvpowerh+) (/= tmpn +vpower+))
           (tool-set-tile eff 0 0 +hpower+)
           (tool-spend eff cost)
           (return-from %lay-wire t)))
       (return-from %lay-wire nil))
      ;; Caso 2: cruzamentos com estradas ou trilhos
      ((= tile +roads+)  (tool-set-tile eff 0 0 +hroadpower+))
      ((= tile +roads2+) (tool-set-tile eff 0 0 +vroadpower+))
      ((= tile +lhrail+) (tool-set-tile eff 0 0 +railhpowerv+))
      ((= tile +lvrail+) (tool-set-tile eff 0 0 +railvpowerh+))
      ;; Caso 3: terreno comum
      (t
       (when (/= tile +dirt+)
         (if (and (city-auto-bulldoze city) (can-auto-bulldoze-rrw-p tile))
             (incf cost)
             (return-from %lay-wire nil)))
       (tool-set-tile eff 0 0 +lhpower+)))
    (tool-spend eff cost)
    t))

(defun %road-like-apply-single (stroke eff)
  "Tenta aplicar uma célula de `:rail`, `:roads` ou `:wire` e, se tiver sucesso,
atualiza imediatamente as auto-conexões da vizinhança via `fix-zone`."
  (let ((ok (ecase (tool-stroke-tool stroke)
              (:rail  (%lay-rail stroke eff))
              (:roads (%lay-road stroke eff))
              (:wire  (%lay-wire stroke eff)))))
    (when ok
      (fix-zone eff))
    ok))

(defun %road-like-apply-forward (stroke eff)
  "Varre o traçado do início ao fim e aplica no máximo UM tile válido, retornando `T` se progrediu."
  (let ((any-change nil)
        (b (tool-stroke-bounds stroke)))
    (dotimes (i (city-rect-height b))
      (dotimes (j (city-rect-width b))
        (unless any-change
          (with-translated-effect (tte eff (+ (city-rect-x b) j) (+ (city-rect-y b) i))
            (when (%road-like-apply-single stroke tte)
              (setf any-change t))))))
    any-change))

(defun %road-like-apply-backward (stroke eff)
  "Varre o traçado do fim ao início e aplica no máximo UM tile válido, retornando `T` se progrediu."
  (let ((any-change nil)
        (b (tool-stroke-bounds stroke)))
    (loop for i from (1- (city-rect-height b)) downto 0 do
      (loop for j from (1- (city-rect-width b)) downto 0 do
        (unless any-change
          (with-translated-effect (tte eff (+ (city-rect-x b) j) (+ (city-rect-y b) i))
            (when (%road-like-apply-single stroke tte)
              (setf any-change t))))))
    any-change))

(defmethod apply-tool-area ((s road-like-tool) eff)
  "Convergência bidirecional de `RoadLikeTool`: alterna passadas para frente e para trás
(um tile por passada) até estabilizar. Isso garante que pontes sobre água cresçam
corretamente independentemente de qual margem o jogador começou a arrastar."
  (loop
    (unless (%road-like-apply-forward s eff) (return))
    (unless (%road-like-apply-backward s eff) (return))))

;;; ============================================================================
;;; BulldozerTool (demolição em 2 passadas: terreno individual + zonas multi-tile)
;;; ============================================================================

(defun %doze-field (eff)
  "Demole um único tile em `(0, 0)` de `EFF` ao custo de $1.
Restaura `+river+` se o tile estava sobre água (ex.: ponte) ou `+dirt+` caso contrário,
e recalcula as conexões vizinhas com `fix-zone`."
  (let ((tile (tool-get-tile eff 0 0)))
    (if (tile-over-water-p tile)
        (tool-set-tile eff 0 0 +river+)
        (tool-set-tile eff 0 0 +dirt+))
    (fix-zone eff)
    (tool-spend eff 1)))

(defun %put-rubble (stroke eff w h)
  "Substitui todas as células demolíveis de um retângulo `W × H` por entulho (`+tinyexp+` + 0..2),
preservando tiles vazios, terra e radiação (`+radtile+`), e ajusta conexões na borda.
Em `in-preview`, fixa `z = 0` para manter a pré-visualização estável."
  (let ((city (tool-stroke-city stroke)))
    (dotimes (yy h)
      (dotimes (xx w)
        (let ((tile (tool-get-tile eff xx yy)))
          (when (and (/= tile +clear+) (/= tile +radtile+) (/= tile +dirt+))
            (let ((z (if (tool-stroke-in-preview stroke)
                         0
                         (jrand-next-int (city-prng city) 3))))
              (tool-set-tile eff xx yy (+ +tinyexp+ z)))))))
    (fix-border eff w h)))

(defun %doze-zone (stroke eff)
  "Demole uma zona/edifício multi-tile cujo centro reside em `(0, 0)` de `EFF`.
Cobra $1, escolhe o som de explosão conforme a área (<16 agudo, <36 grave, >=36 ambos) e
preenche o footprint deslocado em `(-1, -1)` com entulho via `%put-rubble`."
  (let* ((curr (tool-get-tile eff 0 0))
         (dim (zone-size-for curr))
         (area (* (city-dimension-width dim) (city-dimension-height dim))))
    (assert (tile-zone-center-p curr))
    (assert (and (>= (city-dimension-width dim) 3) (>= (city-dimension-height dim) 3)))
    (tool-spend eff 1)
    (cond
      ((< area 16) (tool-make-sound eff 0 0 :explosion-high))
      ((< area 36) (tool-make-sound eff 0 0 :explosion-low))
      (t           (tool-make-sound eff 0 0 :explosion-both)))
    (with-translated-effect (sub eff -1 -1)
      (%put-rubble stroke sub (city-dimension-width dim) (city-dimension-height dim)))))

(defmethod apply-tool-area ((s bulldozer-tool) eff)
  "Executa demolição em duas passadas sobre o retângulo de arraste:
1) Passada 1: limpa todos os tiles individualmente demolíveis (`effect-tile-dozeable-p`).
2) Passada 2: localiza centros de zonas multi-tile (`tile-zone-center-p`) e os explode
   em entulho com `%doze-zone`."
  (let ((b (tool-stroke-bounds s)))
    ;; Passada 1: tiles individualmente demolíveis (árvores, estradas, entulho, pontes, etc.)
    (dotimes (y (city-rect-height b))
      (dotimes (x (city-rect-width b))
        (with-translated-effect (sub eff (+ (city-rect-x b) x) (+ (city-rect-y b) y))
          (when (effect-tile-dozeable-p sub)
            (%doze-field sub)))))
    ;; Passada 2: centros de zonas/edifícios multi-tile (3×3, 4×4, 6×6)
    (dotimes (y (city-rect-height b))
      (dotimes (x (city-rect-width b))
        (let ((tx (+ (city-rect-x b) x))
              (ty (+ (city-rect-y b) y)))
          (when (tile-zone-center-p (tool-get-tile eff tx ty))
            (with-translated-effect (sub eff tx ty)
              (%doze-zone s sub))))))))
