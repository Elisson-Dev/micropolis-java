;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; ARQUITETURA DE SPRITES EM CLOS (ENTIDADES MÓVEIS DA SIMULAÇÃO)
;;;; ==========================================================================
;;;;
;;;; Este módulo implementa todas as entidades móveis (sprites) do motor
;;;; MicropolisCL, portadas fielmente do MicropolisJ/SimCity clássico:
;;;;   1. `airplane-sprite`   (:air) — Aviões comerciais que decolam de aeroportos.
;;;;   2. `helicopter-sprite` (:cop) — Helicóptero de trânsito/reportagem.
;;;;   3. `ship-sprite`       (:shi) — Navios cargueiros navegando por canais/rios.
;;;;   4. `train-sprite`      (:tra) — Trens que percorrem a malha ferroviária.
;;;;   5. `monster-sprite`    (:god) — Monstro (estilo Godzilla) atraído por poluição.
;;;;   6. `tornado-sprite`    (:tor) — Tornado de trajetória errática e destrutiva.
;;;;   7. `explosion-sprite`  (:exp) — Animação de explosão que ateia fogo ao redor.
;;;;
;;;; Sistema de coordenadas em sub-tiles (1/16 de tile):
;;;;   - Diferentemente da grade do mapa (indexada em tiles inteiros `xpos`, `ypos`),
;;;;     os sprites operam em coordenadas de pixel/sub-tile com resolução 1/16:
;;;;     cada tile equivale a 16 unidades.
;;;;   - O centro do tile `(xpos, ypos)` corresponde a `(+ (* xpos 16) 8)` e
;;;;     `(+ (* ypos 16) 8)`. A conversão inversa de sub-tile para tile é feita via
;;;;     `(truncate coord 16)`.
;;;;   - Os deslocamentos `offx`/`offy` e dimensões `width`/`height` posicionam o
;;;;     retângulo de renderização em torno da âncora `(x, y)`.
;;;;
;;;; Padrão Template Method idiomático em CLOS (`:around` em `move-sprite`):
;;;;   - No Java (MicropolisJ), o padrão Template Method usa uma classe abstrata
;;;;     com método `final move()` que salva a posição anterior, chama um hook
;;;;     protegido `moveImpl()` e notifica observadores.
;;;;   - Em Common Lisp/CLOS, o mesmo padrão surge naturalmente com combinação
;;;;     padrão de métodos (*standard method combination*): o método `:around`
;;;;     definido na superclasse `sprite` envolve todos os métodos primários de
;;;;     `move-sprite` nas subclasses. Ele registra `last-x`/`last-y`, invoca
;;;;     `(call-next-method)` para executar a lógica específica de cada sprite e,
;;;;     por fim, dispara o evento `fire-sprite-moved`.
;;;;
;;;; Rosa dos ventos (`+gd-tab+`), rotação suave e colisões:
;;;;   - As direções seguem uma rosa dos ventos de 8 pontos numerados de 1 a 8
;;;;     no sentido horário: 1=Norte, 2=Nordeste, 3=Leste, 4=Sudeste, 5=Sul,
;;;;     6=Sudoeste, 7=Oeste, 8=Noroeste (0 indica indefinido/parado).
;;;;   - `sprite-get-dir` quantiza o vetor deslocamento `(dx, dy)` em um dos 8
;;;;     setores usando a tabela `+gd-tab+`; `sprite-turn-to` gira gradualmente
;;;;     1 passo (45°) pelo arco mais curto até a direção alvo.
;;;;   - `sprite-check-collision` detecta colisões entre dois sprites visíveis
;;;;     quando a distância de Manhattan entre eles é menor que 30 sub-tiles.
;;;;
;;;; Ciclo de vida (`frame == 0`):
;;;;   - O slot `frame` acumula dois papéis: índice de quadro/direção visual e
;;;;     indicador de vida. Quando `frame` passa a 0, o sprite torna-se invisível
;;;;     (`sprite-visible-p` retorna NIL) e é removido da lista `(city-sprites city)`
;;;;     ao final de sua iteração em `move-objects`.
;;;;
;;;; Peculiaridade histórica preservada em `generate-ship`:
;;;;   - No caso `(= edge 1)` (borda esquerda/oeste do mapa, `x = 0`), a função
;;;;     cria o navio com `+ship-east-edge+` (direção 7) em vez de `+ship-west-edge+`,
;;;;     reproduzindo exatamente a linha 2045 de `Micropolis.java` para garantir
;;;;     paridade determinística com a simulação original.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Classe Base Sprite e Utilitários Compartilhados
;;; ============================================================================

(defclass sprite ()
  ((city   :initarg :city   :reader sprite-city)
   (kind   :initarg :kind   :reader sprite-kind   :type keyword)
   (offx   :initarg :offx   :initform 0  :accessor sprite-offx   :type fixnum)
   (offy   :initarg :offy   :initform 0  :accessor sprite-offy   :type fixnum)
   (width  :initarg :width  :initform 32 :accessor sprite-width  :type fixnum)
   (height :initarg :height :initform 32 :accessor sprite-height :type fixnum)
   (frame  :initarg :frame  :initform 0  :accessor sprite-frame  :type fixnum)
   (x      :initarg :x      :initform 0  :accessor sprite-x      :type fixnum)
   (y      :initarg :y      :initform 0  :accessor sprite-y      :type fixnum)
   (last-x :initarg :last-x :initform 0  :accessor sprite-last-x :type fixnum)
   (last-y :initarg :last-y :initform 0  :accessor sprite-last-y :type fixnum)
   (dir    :initarg :dir    :initform 0  :accessor sprite-dir    :type fixnum))
  (:documentation "Classe base CLOS para todas as entidades móveis (sprites) da cidade.
Mantém referência à `city`, o identificador simbólico `kind` (:air, :cop, :shi, :tra,
:god, :tor, :exp), coordenadas atuais e anteriores em sub-tiles (1/16 de tile),
dimensões/deslocamentos gráficos, direção lógica `dir` e quadro atual `frame`
(onde `frame = 0` indica que o sprite está inativo/invisível e deve ser removido)."))

(defun sprite-visible-p (s)
  "Retorna verdadeiro se o sprite S estiver ativo e visível (`frame /= 0`)."
  (/= (sprite-frame s) 0))

(defun sprite-get-char (s x y)
  "Retorna o código do tile sob a coordenada em sub-tiles (X, Y) do sprite S,
ou -1 caso a posição convertida para tiles esteja fora dos limites do mapa."
  (let ((city (sprite-city s))
        (xpos (truncate x 16))
        (ypos (truncate y 16)))
    (if (test-bounds city xpos ypos)
        (get-tile city xpos ypos)
        -1)))

(defparameter +gd-tab+ #(0 3 2 1 3 4 5 7 6 5 7 8 1)
  "Tabela de consulta da rosa dos ventos usada por `sprite-get-dir`.
Mapeia o índice de setor 1..12 (calculado a partir dos sinais e proporção 2:1
entre `|dx|` e `|dy|`) para as 8 direções cardeais/colaterais (1=N .. 8=NO).")

(defun sprite-get-dir (org-x org-y des-x des-y)
  "Calcula a direção discreta (1..8 no sentido horário, iniciando no Norte)
que aponta de (ORG-X, ORG-Y) para (DES-X, DES-Y), consultando `+gd-tab+`."
  (let* ((disp-x (- des-x org-x))
         (disp-y (- des-y org-y))
         ;; Seleciona o setor base conforme o quadrante de (disp-x, disp-y).
         (z (if (< disp-x 0)
                (if (< disp-y 0) 11 8)
                (if (< disp-y 0) 2 5)))
         (ax (abs disp-x))
         (ay (abs disp-y)))
    ;; Ajusta o setor quando um eixo domina o outro por fator superior a 2:1.
    (cond
      ((< (* ax 2) ay) (incf z))
      ((< (* ay 2) ax) (decf z)))
    (if (<= 1 z 12) (aref +gd-tab+ z) 0)))

(defun sprite-get-dis (x0 y0 x1 y1)
  "Calcula a distância de Manhattan (`|x0 - x1| + |y0 - y1|`) entre dois pontos."
  (+ (abs (- x0 x1)) (abs (- y0 y1))))

(defun sprite-turn-to (p d)
  "Rotaciona gradualmente a direção atual P (1..8) em direção ao alvo D (1..8),
avançando 1 passo (45°) pelo caminho angular mais curto com envolvimento circular."
  (when (= p d) (return-from sprite-turn-to p))
  (let ((np (if (< p d)
                (if (< (- d p) 4) (1+ p) (1- p))
                (if (< (- p d) 4) (1- p) (1+ p)))))
    (cond ((> np 8) 1)
          ((< np 1) 8)
          (t np))))

(defun sprite-check-collision (s1 s2)
  "Retorna verdadeiro se os sprites S1 e S2 estiverem ambos visíveis e a uma
distância de Manhattan inferior a 30 sub-tiles (~1,875 tiles)."
  (and (sprite-visible-p s1)
       (sprite-visible-p s2)
       (< (sprite-get-dis (sprite-x s1) (sprite-y s1) (sprite-x s2) (sprite-y s2)) 30)))

(defun %add-sprite (city sprite)
  "Anexa SPRITE ao final da lista ativa de sprites de CITY e o retorna."
  (setf (city-sprites city) (nconc (city-sprites city) (list sprite)))
  sprite)

(defun all-sprites (city)
  "Retorna uma cópia rasa da lista de sprites de CITY, segura para iteração
mesmo quando sprites são adicionados ou removidos durante o passo."
  (copy-list (city-sprites city)))

(defun get-sprite (city kind)
  "Busca e retorna o primeiro sprite ativo em CITY cujo `sprite-kind` seja KIND,
ou NIL caso não exista nenhum."
  (find kind (city-sprites city) :key #'sprite-kind))

(defun has-sprite-p (city kind)
  "Retorna verdadeiro se existir ao menos um sprite do tipo KIND ativo em CITY."
  (not (null (get-sprite city kind))))

(defun sprite-destroy-tile (s xpos ypos)
  "Aplica destruição ao tile em (XPOS, YPOS) causada pelo sprite S (como monstro,
tornado ou naufrágio). Pontes viram rio; zonas destruídas invocam `kill-zone` e
podem gerar explosões; demais tiles combustíveis viram rio (se úmidos) ou `+tinyexp+`."
  (let ((city (sprite-city s)))
    (unless (test-bounds city xpos ypos) (return-from sprite-destroy-tile))
    (let ((tile (get-tile city xpos ypos)))
      (when (>= tile +treebase+)
        (when (tile-bridge-p tile)
          (set-tile city xpos ypos +river+)
          (return-from sprite-destroy-tile))
        (unless (tile-combustible-p tile)
          (return-from sprite-destroy-tile))
        (when (tile-zone-center-p tile)
          (kill-zone city xpos ypos tile)
          (when (> tile +rzb+)
            (make-explosion city xpos ypos)))
        (if (tile-wet-p tile)
            (set-tile city xpos ypos +river+)
            (set-tile city xpos ypos +tinyexp+))))))

(defun explode-sprite (s)
  "Destrói o sprite S zerando seu `frame`, cria um `explosion-sprite` na sua
posição em sub-tiles, registra o local do acidente/notificação específica do tipo
de veículo e dispara o efeito sonoro `:explosion-high`."
  (let* ((city (sprite-city s))
         (x (sprite-x s))
         (y (sprite-y s))
         (xpos (truncate x 16))
         (ypos (truncate y 16)))
    (setf (sprite-frame s) 0)
    (make-explosion-at city x y)
    (case (sprite-kind s)
      (:air
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :planecrash-report (make-city-location xpos ypos)))
      (:shi
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :shipwreck-report (make-city-location xpos ypos)))
      ((:tra :bus)
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :train-crash-report (make-city-location xpos ypos)))
      (:cop
       (setf (city-crash-location city) (make-city-location xpos ypos))
       (fire-city-message city :copter-crash-report (make-city-location xpos ypos))))
    (fire-city-sound city :explosion-high (make-city-location xpos ypos))))

;;; Padrão Template Method via qualificador `:around` do CLOS.
(defgeneric move-sprite (sprite)
  (:documentation "Avança o estado e a posição de SPRITE em um tick de animação.
O método `:around` em `sprite` garante o protocolo comum (salvar `last-x`/`last-y`,
chamar o método primário especializado na subclasse e emitir `fire-sprite-moved`)."))

(defmethod move-sprite :around ((s sprite))
  "Envolve o movimento de qualquer sprite: preserva coordenadas anteriores antes
de delegar a `(call-next-method)` e notifica a camada de apresentação ao término."
  (setf (sprite-last-x s) (sprite-x s)
        (sprite-last-y s) (sprite-y s))
  (call-next-method)
  (fire-sprite-moved (sprite-city s) s))

(defun move-objects (city)
  "Atualiza todos os sprites ativos de CITY em um tick e remove da lista os que
encerraram seu ciclo de vida (`frame == 0`). Itera sobre uma cópia para tolerar
criação de novos sprites (ex.: explosões) durante o laço."
  (dolist (s (all-sprites city))
    (move-sprite s)
    (when (= (sprite-frame s) 0)
      (setf (city-sprites city) (delete s (city-sprites city) :count 1)))))

;;; ============================================================================
;;; 1. AirplaneSprite (:air) — Avião Comercial
;;; ============================================================================

(defparameter +air-cdx+ #(0  0  6  8  6  0 -6 -8 -6  8  8  8)
  "Deslocamento horizontal em sub-tiles por tick do avião, indexado por `frame`
(1..8 = voo normal na rosa dos ventos; 9..11 = sequência de decolagem para leste).")

(defparameter +air-cdy+ #(0 -8 -6  0  6  8  6  0 -6  0  0  0)
  "Deslocamento vertical em sub-tiles por tick do avião, indexado por `frame`.")

(defclass airplane-sprite (sprite)
  ((dest-x :initarg :dest-x :accessor sprite-dest-x :type fixnum)
   (dest-y :initarg :dest-y :accessor sprite-dest-y :type fixnum))
  (:documentation "Sprite de avião comercial (:air) gerado por aeroportos energizados.
Voa de destino aleatório em destino aleatório, pode decolar em três quadros
iniciais (11 -> 10 -> 9 -> 3) e colide no ar com outros aviões ou helicópteros
quando desastres estão habilitados."))

(defun make-airplane-sprite (city xpos ypos)
  "Constrói um `airplane-sprite` centralizado no tile (XPOS, YPOS). Se o aeroporto
estiver próximo à borda leste (`xpos > width - 20`), decola voando para oeste
(`frame 7`); caso contrário inicia a animação de decolagem para leste (`frame 11`)."
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (west-p (> xpos (- (city-width city) 20))))
    (make-instance 'airplane-sprite
                   :city city :kind :air
                   :x x :y y :width 48 :height 48 :offx -24 :offy -24
                   :dest-x (if west-p (- x 200) (+ x 200))
                   :dest-y y
                   :frame (if west-p 7 11))))

(defmethod move-sprite ((s airplane-sprite))
  "Movimenta o avião: conclui a sequência de decolagem (quadros > 8) ou ajusta
a proa a cada 5 ticks rumo a `(dest-x, dest-y)`, sorteia novo destino ao chegar
a menos de 50 sub-tiles, verifica colisões aéreas com `:air`/`:cop` e aplica
o passo de velocidade em `+air-cdx+`/`+air-cdy+`."
  (let ((city (sprite-city s))
        (z (sprite-frame s)))
    ;; A cada 5 ticks de animação, progride na decolagem ou corrige a direção de voo.
    (when (= (mod (city-acycle city) 5) 0)
      (if (> z 8)
          (progn
            (decf z)
            (when (< z 9) (setf z 3))
            (setf (sprite-frame s) z))
          (let ((d (sprite-get-dir (sprite-x s) (sprite-y s)
                                   (sprite-dest-x s) (sprite-dest-y s))))
            (setf z (sprite-turn-to z d)
                  (sprite-frame s) z))))
    ;; Ao se aproximar do destino atual (< 50 sub-tiles), sorteia outro ponto no mapa.
    (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                             (sprite-dest-x s) (sprite-dest-y s))
             50)
      (setf (sprite-dest-x s) (+ (* (jrand-next-int (city-prng city) (city-width city)) 16) 8)
            (sprite-dest-y s) (+ (* (jrand-next-int (city-prng city) (city-height city)) 16) 8)))
    ;; Com desastres ativos, verifica colisão aérea com outros aviões ou helicópteros.
    (unless (city-no-disasters city)
      (let ((explode nil))
        (dolist (other (all-sprites city))
          (when (and (not (eq other s))
                     (member (sprite-kind other) '(:air :cop))
                     (sprite-check-collision s other))
            (explode-sprite other)
            (setf explode t)))
        (when explode
          (explode-sprite s))))
    (incf (sprite-x s) (aref +air-cdx+ z))
    (incf (sprite-y s) (aref +air-cdy+ z))))

;;; ============================================================================
;;; 2. HelicopterSprite (:cop) — Helicóptero de Trânsito e Reportagem
;;; ============================================================================

(defparameter +cop-cdx+ #(0  0  3  5  3  0 -3 -5 -3)
  "Deslocamento horizontal em sub-tiles por tick do helicóptero (direções 1..8).")

(defparameter +cop-cdy+ #(0 -5 -3  0  3  5  3  0 -3)
  "Deslocamento vertical em sub-tiles por tick do helicóptero (direções 1..8).")

(defconstant +cop-sound-freq+ 200
  "Intervalo em ticks de `acycle` entre verificações de congestionamento pelo helicóptero.")

(defclass helicopter-sprite (sprite)
  ((count  :initarg :count  :accessor sprite-count  :type fixnum)
   (dest-x :initarg :dest-x :accessor sprite-dest-x :type fixnum)
   (dest-y :initarg :dest-y :accessor sprite-dest-y :type fixnum)
   (orig-x :initarg :orig-x :accessor sprite-orig-x :type fixnum)
   (orig-y :initarg :orig-y :accessor sprite-orig-y :type fixnum))
  (:documentation "Sprite de helicóptero (:cop) que patrulha a cidade durante `count`
ticks reportando trânsito pesado, persegue monstros ou tornados quando a patrulha
expira e retorna ao aeroporto de origem `(orig-x, orig-y)` para pousar (`frame = 0`)."))

(defun make-helicopter-sprite (city xpos ypos)
  "Constrói um `helicopter-sprite` no aeroporto (XPOS, YPOS) com autonomia inicial
de 1500 ticks e um primeiro ponto de patrulha aleatório no mapa."
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (rng (city-prng city)))
    (make-instance 'helicopter-sprite
                   :city city :kind :cop
                   :x x :y y :width 32 :height 32 :offx -16 :offy -16
                   :dest-x (+ (* (jrand-next-int rng (city-width city)) 16) 8)
                   :dest-y (+ (* (jrand-next-int rng (city-height city)) 16) 8)
                   :orig-x x :orig-y y
                   :count 1500 :frame 5)))

(defmethod redirect-helicopter-to-traffic ((city city) map-x map-y)
  "Redireciona o helicóptero ativo em CITY (se houver) para inspecionar o ponto
de tráfego intenso nas coordenadas em sub-tiles (MAP-X, MAP-Y)."
  (let ((copter (get-sprite city :cop)))
    (when copter
      (setf (sprite-dest-x copter) map-x
            (sprite-dest-y copter) map-y))))

(defmethod move-sprite ((s helicopter-sprite))
  "Movimenta o helicóptero: decrementa a autonomia `count`; ao chegar a zero,
acompanha um monstro/tornado ativo ou regressa à base `(orig-x, orig-y)` até
pousar (< 30 sub-tiles). Periodicamente reporta trânsito pesado (> 170) e gira
suavemente a cada 3 ticks."
  (let ((city (sprite-city s)))
    (when (> (sprite-count s) 0)
      (decf (sprite-count s)))
    ;; Autonomia encerrada: cobre desastre em andamento ou retorna ao aeroporto.
    (when (= (sprite-count s) 0)
      (let ((monster (get-sprite city :god))
            (tornado (get-sprite city :tor)))
        (cond
          (monster
           (setf (sprite-dest-x s) (sprite-x monster)
                 (sprite-dest-y s) (sprite-y monster)))
          (tornado
           (setf (sprite-dest-x s) (sprite-x tornado)
                 (sprite-dest-y s) (sprite-y tornado)))
          (t
           (setf (sprite-dest-x s) (sprite-orig-x s)
                 (sprite-dest-y s) (sprite-orig-y s)))))
      (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                               (sprite-orig-x s) (sprite-orig-y s))
               30)
        (setf (sprite-frame s) 0)
        (return-from move-sprite)))
    ;; Reportagem de trânsito pesado sob a posição atual.
    (when (= (mod (city-acycle city) +cop-sound-freq+) 0)
      (let ((xpos (truncate (sprite-x s) 16))
            (ypos (truncate (sprite-y s) 16)))
        (when (and (> (get-traffic-density city xpos ypos) 170)
                   (= (jrand-next-int (city-prng city) 8) 0))
          (fire-city-message city :heavy-traffic-report (make-city-location xpos ypos))
          (fire-city-sound city :heavytraffic (make-city-location xpos ypos)))))
    (let ((z (sprite-frame s)))
      (when (= (mod (city-acycle city) 3) 0)
        (let ((d (sprite-get-dir (sprite-x s) (sprite-y s)
                                 (sprite-dest-x s) (sprite-dest-y s))))
          (setf z (sprite-turn-to z d)
                (sprite-frame s) z)))
      (incf (sprite-x s) (aref +cop-cdx+ z))
      (incf (sprite-y s) (aref +cop-cdy+ z)))))

;;; ============================================================================
;;; 3. ShipSprite (:shi) — Navio Cargueiro
;;; ============================================================================

(defconstant +ship-north-edge+ 5
  "Direção inicial de entrada pela borda norte (navegando para o sul = 5).")
(defconstant +ship-east-edge+  7
  "Direção inicial de entrada pela borda leste (navegando para o oeste = 7).")
(defconstant +ship-south-edge+ 1
  "Direção inicial de entrada pela borda sul (navegando para o norte = 1).")
(defconstant +ship-west-edge+  3
  "Direção inicial de entrada pela borda oeste (navegando para o leste = 3).")

(defparameter +ship-bdx+ #(0  0  1  1  1  0 -1 -1 -1)
  "Deslocamento horizontal em tiles (1 unidade = 1 tile) para sondagem de canal.")
(defparameter +ship-bdy+ #(0 -1 -1  0  1  1  1  0 -1)
  "Deslocamento vertical em tiles (1 unidade = 1 tile) para sondagem de canal.")
(defparameter +ship-bpx+ #(0  0  2  2  2  0 -2 -2 -2)
  "Passo horizontal em sub-tiles por tick de navegação do navio.")
(defparameter +ship-bpy+ #(0 -2 -2  0  2  2  2  0 -2)
  "Passo vertical em sub-tiles por tick de navegação do navio.")
(defparameter +bt-clr-tab+
  (vector +river+ +channel+ +powerbase+ (1+ +powerbase+)
          +railbase+ (1+ +railbase+) +brwh+ +brwv+)
  "Conjunto de tiles navegáveis sem colisão para o navio (rio, canal, travessias
de linha de energia/ferrovia sobre água e pontes levadiças abertas).")

(defclass ship-sprite (sprite)
  ((new-dir     :initarg :new-dir     :accessor sprite-new-dir     :type fixnum)
   (count       :initarg :count       :accessor sprite-count       :type fixnum)
   (sound-count :initarg :sound-count :initform 0 :accessor sprite-sound-count :type fixnum))
  (:documentation "Sprite de navio cargueiro (:shi) que segue canais navegáveis
(`+channel+`) e pontes levadiças abertas (`+brwh+`/`+brwv+`). Guarda a direção
alvo `new-dir` para manobras graduais, o contador `count` de ticks entre sondagens
de rota e `sound-count` para intervalos de buzina (`:honkhonk-low`)."))

(defun make-ship-sprite (city xpos ypos edge)
  "Constrói um `ship-sprite` entrando no mapa em (XPOS, YPOS) com proa inicial EDGE."
  (make-instance 'ship-sprite
                 :city city :kind :shi
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 48 :height 48 :offx -24 :offy -24
                 :frame edge :new-dir edge :dir 10 :count 1 :sound-count 0))

(defun %ship-try-other (tile old-dir new-dir)
  "Permite que o navio atravesse em linha reta (direção oposta a OLD-DIR, isto é,
continuando no mesmo rumo) sob travessias de energia ou ferrovia sobre a água."
  (let ((z (+ old-dir 4)))
    (when (> z 8) (decf z 8))
    (and (= new-dir z)
         (or (= tile +powerbase+) (= tile (1+ +powerbase+))
             (= tile +railbase+)  (= tile (1+ +railbase+))))))

(defmethod move-sprite ((s ship-sprite))
  "Movimenta o navio: emite buzina ocasional, sonda a cada 9 ticks um tile de
canal ou ponte aberta adjacente (evitando dar meia-volta via `sprite-dir`), gira
suavemente até `new-dir` antes de avançar, desaparece ao sair do mapa e naufraga
caso colida com tile fora de `+bt-clr-tab+` (com desastres habilitados)."
  (let ((city (sprite-city s))
        (tile +river+))
    ;; Temporizador da buzina do navio.
    (decf (sprite-sound-count s))
    (when (<= (sprite-sound-count s) 0)
      (when (= (jrand-next-int (city-prng city) 4) 0)
        (fire-city-sound city :honkhonk-low
                         (make-city-location (truncate (sprite-x s) 16)
                                             (truncate (sprite-y s) 16))))
      (setf (sprite-sound-count s) 200))
    (decf (sprite-count s))
    (if (<= (sprite-count s) 0)
        (progn
          (setf (sprite-count s) 9)
          ;; Se ainda está girando para `new-dir`, completa um passo de rotação sem avançar.
          (when (/= (sprite-new-dir s) (sprite-frame s))
            (setf (sprite-frame s) (sprite-turn-to (sprite-frame s) (sprite-new-dir s)))
            (return-from move-sprite))
          ;; Sonda as 8 direções a partir de um ângulo aleatório buscando o canal.
          (let ((tem (jrand-next-int (city-prng city) 8))
                (found-dir nil))
            (loop for pem from tem below (+ tem 8) do
              (let ((z (1+ (mod pem 8))))
                ;; Evita retornar pela direção de onde acabou de vir (`sprite-dir`).
                (unless (= z (sprite-dir s))
                  (let ((xpos (+ (truncate (sprite-x s) 16) (aref +ship-bdx+ z)))
                        (ypos (+ (truncate (sprite-y s) 16) (aref +ship-bdy+ z))))
                    (when (test-bounds city xpos ypos)
                      (setf tile (get-tile city xpos ypos))
                      (when (or (= tile +channel+) (= tile +brwh+) (= tile +brwv+)
                                (%ship-try-other tile (sprite-dir s) z))
                        (setf (sprite-new-dir s) z
                              (sprite-frame s) (sprite-turn-to (sprite-frame s) z))
                        ;; Registra a direção oposta para impedir inversão imediata.
                        (let ((opp (+ z 4)))
                          (when (> opp 8) (decf opp 8))
                          (setf (sprite-dir s) opp))
                        (setf found-dir t)
                        (return)))))))
            ;; Beco sem saída: libera restrição de retorno e escolhe rumo aleatório.
            (unless found-dir
              (setf (sprite-dir s) 10
                    (sprite-new-dir s) (1+ (jrand-next-int (city-prng city) 8))))))
        (let ((z (sprite-frame s)))
          (when (= z (sprite-new-dir s))
            (incf (sprite-x s) (aref +ship-bpx+ z))
            (incf (sprite-y s) (aref +ship-bpy+ z)))))
    ;; Saiu dos limites do mapa: encerra o sprite normalmente.
    (unless (test-bounds city (truncate (sprite-x s) 16) (truncate (sprite-y s) 16))
      (setf (sprite-frame s) 0)
      (return-from move-sprite))
    ;; Encalhou/colidiu com obstáculo não navegável (ex.: ponte fechada ou terra).
    (unless (find tile +bt-clr-tab+)
      (unless (city-no-disasters city)
        (explode-sprite s)
        (sprite-destroy-tile s (truncate (sprite-x s) 16) (truncate (sprite-y s) 16))))))

;;; ============================================================================
;;; 4. TrainSprite (:tra) — Trem Ferroviário
;;; ============================================================================

(defparameter +tra-cx+ #(0 16 0 -16)
  "Deslocamento horizontal de 1 tile (em sub-tiles) para sondagem de trilhos: N, L, S, O.")
(defparameter +tra-cy+ #(-16 0 16 0)
  "Deslocamento vertical de 1 tile (em sub-tiles) para sondagem de trilhos: N, L, S, O.")
(defparameter +tra-dx+ #(0 4 0 -4 0)
  "Velocidade horizontal em sub-tiles por tick (4 ticks = 1 tile); índice 4 = parado.")
(defparameter +tra-dy+ #(-4 0 4 0 0)
  "Velocidade vertical em sub-tiles por tick (4 ticks = 1 tile); índice 4 = parado.")
(defparameter +train-pic2+ #(1 2 1 2 5)
  "Quadro visual reto correspondente a cada direção cardinal (N/S=1, L/O=2, túnel/água=5).")
(defconstant +tra-dir-none+ 4
  "Sentinela indicando que o trem não tem direção definida (início ou fim de linha).")

(defclass train-sprite (sprite) ()
  (:documentation "Sprite de trem ferroviário (:tra) que se move sobre trilhos
em passos de 4 sub-tiles por tick (1 tile a cada 4 ticks de `acycle`), escolhendo
aleatoriamente ramificações disponíveis sem dar meia-volta imediata."))

(defun make-train-sprite (city xpos ypos)
  "Constrói um `train-sprite` no tile de trilho (XPOS, YPOS), iniciando com
`dir = +tra-dir-none+` e `frame = 0` até selecionar a primeira direção válida."
  (make-instance 'train-sprite
                 :city city :kind :tra
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 32 :height 32 :offx -16 :offy -16
                 :frame 0 :dir +tra-dir-none+))

(defmethod move-sprite ((s train-sprite))
  "Movimenta o trem sobre trilhos: alinha o quadro após curvas (3/4), avança
4 sub-tiles e, a cada 4 ticks de `acycle` (ao atingir o centro de um tile),
centraliza a posição e sonda as 4 direções cardinais por trilhos válidos. Em
fim de linha, aguarda um ciclo em `+tra-dir-none+` e remove-se se continuar preso."
  (let ((city (sprite-city s)))
    ;; Após um quadro de curva (3 ou 4), restaura o quadro reto da direção atual.
    (when (or (= (sprite-frame s) 3) (= (sprite-frame s) 4))
      (setf (sprite-frame s) (aref +train-pic2+ (sprite-dir s))))
    (incf (sprite-x s) (aref +tra-dx+ (sprite-dir s)))
    (incf (sprite-y s) (aref +tra-dy+ (sprite-dir s)))
    ;; A cada 4 ticks (16 sub-tiles = 1 tile completo), decide o próximo segmento.
    (when (= (mod (city-acycle city) 4) 0)
      (setf (sprite-x s) (+ (* (truncate (sprite-x s) 16) 16) 8)
            (sprite-y s) (+ (* (truncate (sprite-y s) 16) 16) 8))
      (let ((d1 (jrand-next-int (city-prng city) 4)))
        (loop for z from d1 below (+ d1 4) do
          (let ((d2 (mod z 4)))
            ;; Não retorna imediatamente na direção oposta `(dir + 2) mod 4`.
            (unless (and (/= (sprite-dir s) +tra-dir-none+)
                         (= d2 (mod (+ (sprite-dir s) 2) 4)))
              (let ((c (sprite-get-char s (+ (sprite-x s) (aref +tra-cx+ d2))
                                          (+ (sprite-y s) (aref +tra-cy+ d2)))))
                (when (or (<= +railbase+ c +lastrail+)
                          (= c +railvpowerh+)
                          (= c +railhpowerv+))
                  ;; Seleciona quadro diagonal de curva (3 ou 4) se houve mudança de direção.
                  (if (and (/= (sprite-dir s) d2) (/= (sprite-dir s) +tra-dir-none+))
                      (setf (sprite-frame s) (if (= (+ (sprite-dir s) d2) 3) 3 4))
                      (setf (sprite-frame s) (aref +train-pic2+ d2)))
                  ;; Travessia ferroviária sobre água/túnel usa o quadro especial 5.
                  (when (or (= c +railbase+) (= c (1+ +railbase+)))
                    (setf (sprite-frame s) 5))
                  (setf (sprite-dir s) d2)
                  (return-from move-sprite))))))
        ;; Sem trilho adjacente: se já estava parado, desaparece; senão permite reversão.
        (when (= (sprite-dir s) +tra-dir-none+)
          (setf (sprite-frame s) 0)
          (return-from move-sprite))
        (setf (sprite-dir s) +tra-dir-none+)))))

;;; ============================================================================
;;; 5. MonsterSprite (:god) — Monstro (Estilo Godzilla)
;;; ============================================================================

(defparameter +god-gx+ #(2 2 -2 -2 0)
  "Deslocamento horizontal em sub-tiles das 4 diagonais de marcha (0..3) e parado (4).")
(defparameter +god-gy+ #(-2 2 2 -2 0)
  "Deslocamento vertical em sub-tiles das 4 diagonais de marcha (0..3) e parado (4).")
(defparameter +god-nd1+ #(0 1 2 3)
  "Subquadro de transição/rugido primário (estado d=4) a partir da diagonal 0..3.")
(defparameter +god-nd2+ #(1 2 3 0)
  "Subquadro de transição/rugido secundário (estado d=4) a partir da diagonal 0..3.")
(defparameter +god-nn1+ #(2 5 8 11)
  "Quadro de saída primário ao retomar a marcha diagonal após o estado de pausa.")
(defparameter +god-nn2+ #(11 2 5 8)
  "Quadro de saída secundário ao retomar a marcha diagonal após o estado de pausa.")

(defclass monster-sprite (sprite)
  ((count       :initarg :count       :accessor sprite-count       :type fixnum)
   (sound-count :initarg :sound-count :initform 0 :accessor sprite-sound-count :type fixnum)
   (dest-x      :initarg :dest-x      :accessor sprite-dest-x      :type fixnum)
   (dest-y      :initarg :dest-y      :accessor sprite-dest-y      :type fixnum)
   (orig-x      :initarg :orig-x      :accessor sprite-orig-x      :type fixnum)
   (orig-y      :initarg :orig-y      :accessor sprite-orig-y      :type fixnum)
   (step        :initarg :step        :initform 1 :accessor sprite-step :type fixnum)
   (flag        :initarg :flag        :initform nil :accessor sprite-flag :type boolean))
  (:documentation "Sprite de monstro (:god) que emerge próximo a um rio, marcha
em diagonais até o pico de poluição `(dest-x, dest-y)` destruindo tiles e veículos
pelo caminho e, após alcançar o objetivo (`flag = T`), retorna à origem `(orig-x, orig-y)`
onde desaparece (`frame = 0`)."))

(defun make-monster-sprite (city xpos ypos)
  "Constrói um `monster-sprite` em (XPOS, YPOS) mirando o ponto de maior poluição
retornado por `location-of-max-pollution`, com quadro inicial voltado para o centro."
  (let* ((x (+ (* xpos 16) 8))
         (y (+ (* ypos 16) 8))
         (p (location-of-max-pollution city))
         (frame (if (> xpos (truncate (city-width city) 2))
                    (if (> ypos (truncate (city-height city) 2)) 10 7)
                    (if (> ypos (truncate (city-height city) 2)) 1 4))))
    (make-instance 'monster-sprite
                   :city city :kind :god
                   :x x :y y :width 48 :height 48 :offx -24 :offy -24
                   :orig-x x :orig-y y
                   :dest-x (+ (* (city-location-x p) 16) 8)
                   :dest-y (+ (* (city-location-y p) 16) 8)
                   :count 1000 :frame frame :flag nil :step 1)))

(defmethod move-sprite ((s monster-sprite))
  "Movimenta o monstro: decodifica `frame` em direção diagonal `d` (0..3 marcha,
4 transição/rugido) e fase de passo `z` (0..2), oscila a animação de caminhada,
inverte o destino para a origem ao chegar a menos de 60 sub-tiles do alvo, explode
veículos colididos (`:air`, `:cop`, `:shi`, `:tra`) e destrói o tile sob seus pés."
  (when (= (sprite-frame s) 0) (return-from move-sprite))
  (let ((city (sprite-city s)))
    (when (> (sprite-sound-count s) 0)
      (decf (sprite-sound-count s)))
    ;; Quadros 1..12 agrupam-se em 4 direções diagonais x 3 quadros de passada;
    ;; quadros >= 13 representam a pose intermediária de giro/rugido (d = 4).
    (let* ((d (truncate (1- (sprite-frame s)) 3))
           (z (mod (1- (sprite-frame s)) 3)))
      (if (< d 4)
          (progn
            ;; Movimento pendular de passada: 0 -> 1 -> 2 -> 1 -> 0.
            (when (= z 2) (setf (sprite-step s) -1))
            (when (= z 0) (setf (sprite-step s) 1))
            (incf z (sprite-step s))
            ;; Ao atingir o destino, muda para retorno à origem; na volta, encerra.
            (when (< (sprite-get-dis (sprite-x s) (sprite-y s)
                                     (sprite-dest-x s) (sprite-dest-y s))
                     60)
              (if (not (sprite-flag s))
                  (setf (sprite-flag s) t
                        (sprite-dest-x s) (sprite-orig-x s)
                        (sprite-dest-y s) (sprite-orig-y s))
                  (progn
                    (setf (sprite-frame s) 0)
                    (return-from move-sprite))))
            ;; Quando desalinhado em relação ao destino, tem chance 1/11 de entrar em giro.
            (let ((c (truncate (1- (sprite-get-dir (sprite-x s) (sprite-y s)
                                                   (sprite-dest-x s) (sprite-dest-y s)))
                               2)))
              (when (and (/= c d) (= (jrand-next-int (city-prng city) 11) 0))
                (setf z (if (= (jrand-next-int (city-prng city) 2) 0)
                            (aref +god-nd1+ d)
                            (aref +god-nd2+ d))
                      d 4)
                (when (= (sprite-sound-count s) 0)
                  (fire-city-sound city :monster
                                   (make-city-location (truncate (sprite-x s) 16)
                                                       (truncate (sprite-y s) 16)))
                  (setf (sprite-sound-count s) (+ 50 (jrand-next-int (city-prng city) 101)))))))
          ;; Estado de giro (d = 4): chance 1/4 de retomar a marcha numa nova diagonal.
          (let ((z2 (mod (- (sprite-frame s) 13) 4)))
            (if (= (jrand-next-int (city-prng city) 4) 0)
                (let ((nf (if (= (jrand-next-int (city-prng city) 2) 0)
                              (aref +god-nn1+ z2)
                              (aref +god-nn2+ z2))))
                  (setf d (truncate (1- nf) 3)
                        z (mod (1- nf) 3)))
                (setf d 4))))
      (setf (sprite-frame s) (1+ (+ (* d 3) z)))
      (incf (sprite-x s) (aref +god-gx+ d))
      (incf (sprite-y s) (aref +god-gy+ d))
      (when (> (sprite-count s) 0) (decf (sprite-count s)))
      (when (= (sprite-get-char s (sprite-x s) (sprite-y s)) -1)
        (setf (sprite-frame s) 0))
      (dolist (other (all-sprites city))
        (when (and (sprite-check-collision s other)
                   (member (sprite-kind other) '(:air :cop :shi :tra)))
          (explode-sprite other)))
      (sprite-destroy-tile s (truncate (sprite-x s) 16) (truncate (sprite-y s) 16)))))

;;; ============================================================================
;;; 6. TornadoSprite (:tor) — Tornado
;;; ============================================================================

(defparameter +tor-cdx+ #(2 3 2 0 -2 -3)
  "Possíveis deslocamentos horizontais aleatórios por tick do tornado (sub-tiles).")
(defparameter +tor-cdy+ #(-2 0 2 3 2 0)
  "Possíveis deslocamentos verticais aleatórios por tick do tornado (sub-tiles).")

(defclass tornado-sprite (sprite)
  ((flag  :initarg :flag  :initform nil :accessor sprite-flag  :type boolean)
   (count :initarg :count :initform 200 :accessor sprite-count :type fixnum))
  (:documentation "Sprite de tornado (:tor) com animação pendular de 3 quadros
(1 <-> 2 <-> 3 controlada por `flag`), deslocamento aleatório em `+tor-cdx+`/`+tor-cdy+`,
duração mínima `count` ticks (após a qual pode se dissipar aleatoriamente) e
destruição contínua de veículos e tiles ao longo da trajetória."))

(defun make-tornado-sprite (city xpos ypos)
  "Constrói um `tornado-sprite` no tile (XPOS, YPOS) com vida garantida de 200 ticks."
  (make-instance 'tornado-sprite
                 :city city :kind :tor
                 :x (+ (* xpos 16) 8) :y (+ (* ypos 16) 8)
                 :width 48 :height 48 :offx -24 :offy -40
                 :frame 1 :count 200 :flag nil))

(defmethod move-sprite ((s tornado-sprite))
  "Movimenta o tornado: oscila os quadros 1-2-3-2-1, explode veículos colididos,
desloca-se aleatoriamente, encerra se sair do mapa ou se dissipar (1/501 após
`count = 0`) e destrói o tile sob o funil."
  (let ((city (sprite-city s))
        (z (sprite-frame s)))
    ;; Animação pendular 1 -> 2 -> 3 -> 2 -> 1.
    (if (= z 2)
        (setf z (if (sprite-flag s) 3 1))
        (setf (sprite-flag s) (= z 1)
              z 2))
    (when (> (sprite-count s) 0) (decf (sprite-count s)))
    (setf (sprite-frame s) z)
    (dolist (other (all-sprites city))
      (when (and (sprite-check-collision s other)
                 (member (sprite-kind other) '(:air :cop :shi :tra)))
        (explode-sprite other)))
    (let ((zz (jrand-next-int (city-prng city) (length +tor-cdx+))))
      (incf (sprite-x s) (aref +tor-cdx+ zz))
      (incf (sprite-y s) (aref +tor-cdy+ zz)))
    (let ((tx (truncate (sprite-x s) 16))
          (ty (truncate (sprite-y s) 16)))
      (unless (test-bounds city tx ty)
        (setf (sprite-frame s) 0)
        (return-from move-sprite))
      (when (and (= (sprite-count s) 0)
                 (= (jrand-next-int (city-prng city) 501) 0))
        (setf (sprite-frame s) 0)
        (return-from move-sprite))
      (sprite-destroy-tile s tx ty))))

;;; ============================================================================
;;; 7. ExplosionSprite (:exp) — Explosão
;;; ============================================================================

(defclass explosion-sprite (sprite) ()
  (:documentation "Sprite de explosão (:exp) com sequência de 6 quadros que
emite som/relatório no primeiro quadro e, ao terminar (`frame > 6`), encerra-se
e incendeia o tile central e suas quatro diagonais adjacentes."))

(defun make-explosion-sprite (city x y)
  "Constrói um `explosion-sprite` já em coordenadas de sub-tiles (X, Y)."
  (make-instance 'explosion-sprite
                 :city city :kind :exp
                 :x x :y y :width 48 :height 48 :offx -24 :offy -24
                 :frame 1))

(defun %exp-start-fire (city xpos ypos)
  "Ateia fogo em (XPOS, YPOS) caso esteja dentro do mapa, não seja centro de zona
e seja combustível ou terreno limpo (`+dirt+`)."
  (when (test-bounds city xpos ypos)
    (let ((tile (get-tile city xpos ypos)))
      (when (and (or (tile-combustible-p tile) (= tile +dirt+))
                 (not (tile-zone-center-p tile)))
        (set-tile city xpos ypos (+ +fire+ (jrand-next-int (city-prng city) 4)))))))

(defmethod move-sprite ((s explosion-sprite))
  "Avança a animação da explosão em 1 quadro a cada 2 ticks de `acycle`. No
quadro 1 dispara som e mensagem; após o quadro 6 encerra o sprite (`frame = 0`)
e inicia focos de incêndio em X (centro + 4 diagonais)."
  (let ((city (sprite-city s))
        (tx (truncate (sprite-x s) 16))
        (ty (truncate (sprite-y s) 16)))
    (when (= (mod (city-acycle city) 2) 0)
      (when (= (sprite-frame s) 1)
        (fire-city-sound city :explosion-high (make-city-location tx ty))
        (fire-city-message city :explosion-report (make-city-location tx ty)))
      (incf (sprite-frame s)))
    (when (> (sprite-frame s) 6)
      (setf (sprite-frame s) 0)
      (%exp-start-fire city tx ty)
      (%exp-start-fire city (1- tx) (1- ty))
      (%exp-start-fire city (1+ tx) (1- ty))
      (%exp-start-fire city (1- tx) (1+ ty))
      (%exp-start-fire city (1+ tx) (1+ ty)))))

;;; ============================================================================
;;; Geradores de Sprites (chamados pela simulação, zonas e terrenos)
;;; ============================================================================

(defun make-explosion-at (city x y)
  "Cria e registra um `explosion-sprite` nas coordenadas em sub-tiles (X, Y)."
  (%add-sprite city (make-explosion-sprite city x y)))

(defun make-explosion (city xpos ypos)
  "Cria e registra um `explosion-sprite` centralizado no tile (XPOS, YPOS)."
  (make-explosion-at city (+ (* xpos 16) 8) (+ (* ypos 16) 8)))

(defun make-ship-at (city xpos ypos edge)
  "Cria e registra o único `ship-sprite` permitido em CITY no tile (XPOS, YPOS)
com direção inicial EDGE. Impõe por `assert` a unicidade do sprite `:shi`."
  (assert (not (has-sprite-p city :shi)))
  (%add-sprite city (make-ship-sprite city xpos ypos edge)))

(defun generate-ship (city)
  "Sorteia uma das 4 bordas do mapa e procura o primeiro tile `+channel+` ao
longo dessa borda para gerar um navio cargueiro.
Nota histórica preservada: no ramo `(= edge 1)` (borda esquerda, `x = 0`), passa
`+ship-east-edge+` em vez de `+ship-west-edge+`, replicando fielmente a linha
2045 do `Micropolis.java` original."
  (let ((edge (jrand-next-int (city-prng city) 4))
        (w (city-width city))
        (h (city-height city)))
    (cond
      ((= edge 0)
       (loop for x from 4 below (- w 2) do
         (when (= (get-tile city x 0) +channel+)
           (make-ship-at city x 0 +ship-north-edge+)
           (return-from generate-ship))))
      ((= edge 1)
       (loop for y from 1 below (- h 2) do
         (when (= (get-tile city 0 y) +channel+)
           ;; Preserva exatamente o valor de borda da linha 2045 de MicropolisJ
           ;; (+ship-east-edge+ na borda oeste x=0) para paridade determinística.
           (make-ship-at city 0 y +ship-east-edge+)
           (return-from generate-ship))))
      ((= edge 2)
       (loop for x from 4 below (- w 2) do
         (when (= (get-tile city x (1- h)) +channel+)
           (make-ship-at city x (1- h) +ship-south-edge+)
           (return-from generate-ship))))
      (t
       (loop for y from 1 below (- h 2) do
         (when (= (get-tile city (1- w) y) +channel+)
           (make-ship-at city (1- w) y +ship-east-edge+)
           (return-from generate-ship)))))))

(defun generate-copter (city xpos ypos)
  "Gera um `helicopter-sprite` no aeroporto (XPOS, YPOS) se não houver outro ativo."
  (unless (has-sprite-p city :cop)
    (%add-sprite city (make-helicopter-sprite city xpos ypos))))

(defun generate-plane (city xpos ypos)
  "Gera um `airplane-sprite` no aeroporto (XPOS, YPOS) se não houver outro ativo."
  (unless (has-sprite-p city :air)
    (%add-sprite city (make-airplane-sprite city xpos ypos))))

(defun generate-train (city xpos ypos)
  "Gera um `train-sprite` sobre o trilho (XPOS, YPOS) com chance 1/26, desde que
a população total exceda 20 e não exista outro trem ativo em CITY."
  (when (and (> (city-total-pop city) 20)
             (not (has-sprite-p city :tra))
             (= (jrand-next-int (city-prng city) 26) 0))
    (%add-sprite city (make-train-sprite city xpos ypos))))
