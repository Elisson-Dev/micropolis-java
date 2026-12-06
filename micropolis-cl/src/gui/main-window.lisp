;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Main SDL2 application window, event loop, top menu bar, timers, zoom/pan,
;;;; tool drag/preview, overlays, audio, language switching, and smoke test.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo implementa o controlador principal da interface gráfica SDL2
;;;; do MicropolisCL (equivalente a `MainWindow.java` no MicropolisJ). Ele liga
;;;; o motor de simulação headless (`micropolis-cl.engine`) à camada de recursos
;;;; e renderização 2D (`micropolis-cl.assets`, `micropolis-cl.sdl2` e os demais
;;;; arquivos de `micropolis-cl.gui`).
;;;;
;;;; Principais conceitos de Common Lisp, CLOS e SDL2 presentes neste módulo:
;;;;
;;;; 1. Estado centralizado com CLOS (`app-state`):
;;;;    A classe `app-state` concentra todo o estado mutável da janela em um
;;;;    único objeto CLOS, usando `:initarg`, `:initform`, `:accessor` e
;;;;    anotações `:type`. Isso evita espalhar variáveis globais pela interface
;;;;    e facilita criar instâncias limpas tanto no app interativo quanto no
;;;;    smoke test offscreen.
;;;;
;;;; 2. Inversão de dependência com variável especial (`*translation-tool-hook*`):
;;;;    O menu "Ajuda -> Ferramenta de Tradução" precisa abrir o editor definido
;;;;    no pacote `micropolis-cl.util`, que por sua vez depende de
;;;;    `micropolis-cl.gui`. Para evitar dependência circular entre sistemas
;;;;    ASDF, este módulo expõe a variável especial (dinâmica)
;;;;    `*translation-tool-hook*` inicialmente como `NIL`, e `translation-tool.lisp`
;;;;    injeta nela a função `(lambda (window renderer res) ...)` ao ser carregado.
;;;;
;;;; 3. Cálculo reativo de layout (`%layout-rects`, `%clamp-scroll`,
;;;;    `%center-map-on-tile`):
;;;;    Em vez de armazenar retângulos fixos, `%layout-rects` recalcula toda a
;;;;    geometria da janela (barra lateral esquerda, minimapa, paleta de
;;;;    ferramentas, área principal do mapa e faixa inferior retrátil de
;;;;    Gráficos/Avaliação) a partir de `(app-win-w app)`, `(app-win-h app)` e
;;;;    das flags de visibilidade. Qualquer redimensionamento ou abertura de
;;;;    painel se reflete imediatamente na renderização e no hit-testing.
;;;;
;;;; 4. Padrão Observer com closures léxicas (`%attach-city`):
;;;;    Ao associar uma cidade à janela, `%attach-city` registra duas funções
;;;;    anônimas (`lambda`) no motor via `add-city-listener` e
;;;;    `add-earthquake-listener`. Como closures em Common Lisp capturam o
;;;;    ambiente léxico (`app`), o motor notifica mensagens, sons e terremotos
;;;;    sem conhecer absolutamente nada sobre SDL2 ou janelas.
;;;;
;;;; 5. Menus suspensos declarativos (`%top-menus`, `%draw-menubar`,
;;;;    `%draw-open-dropdown`, `%execute-menu-action`):
;;;;    A árvore de menus é reconstruída como listas puras a cada uso, já
;;;;    traduzida no idioma ativo e com o estado atual dos marcadores booleanos
;;;;    (dificuldade, velocidade, som, desastres, idioma, painéis abertos).
;;;;
;;;; 6. Zoom centrado no cursor (`%do-zoom`):
;;;;    Ao alternar entre os tamanhos de tile 8, 16 e 32 px, o deslocamento de
;;;;    rolagem (`scroll-x`, `scroll-y`) é reescalado proporcionalmente em torno
;;;;    do ponto focal `(focal-x, focal-y)` (posição do mouse na roda ou centro
;;;;    do mapa via menu/teclado), mantendo o mesmo ponto geográfico sob o cursor.
;;;;
;;;; 7. Arraste transacional de ferramentas (`begin-tool-stroke`, `drag-tool-to`,
;;;;    `get-tool-preview`, `%finish-tool-stroke`):
;;;;    Enquanto o usuário arrasta o botão esquerdo sobre o mapa, apenas um
;;;;    objeto de traço (`active-stroke`) e sua pré-visualização (`active-preview`)
;;;;    são atualizados. A mutação real na cidade só ocorre ao soltar o botão
;;;;    (`apply-tool-stroke`), tratando áudio, mensagens de erro e abertura
;;;;    adiada do diálogo de orçamento (`budget-auto-pending`).
;;;;
;;;; 8. Máquina de eventos SDL2 (`%process-event`, `%handle-modal-click`,
;;;;    `%handle-main-click`):
;;;;    Cada evento SDL2 é despachado por tipo (`quit`, `window`, `textinput`,
;;;;    `keydown`, `mousewheel`, `mousemotion`, `mousebuttondown`,
;;;;    `mousebuttonup`). Modais bloqueiam interações na janela principal e
;;;;    dropdowns abertos têm prioridade no clique antes dos painéis inferiores.
;;;;
;;;; 9. Temporizadores cooperativos (`%tick-timers`):
;;;;    Com base no relógio monotônico `sdl-get-ticks`, controla três cadências
;;;;    independentes: piscamento de zonas sem energia (500 ms), tremor de
;;;;    terremoto (75 ms × 40 passos = 3 s) e passos da simulação conforme a
;;;;    velocidade selecionada (`speed-animation-delay` e
;;;;    `speed-sim-steps-per-update`), pausando a simulação enquanto houver
;;;;    diálogo modal aberto.
;;;;
;;;; 10. Ciclo de vida seguro com `unwind-protect` (`run-micropolis` e
;;;;     `run-gui-smoke-test`):
;;;;     Recursos nativos C/SDL2 (buffer de eventos, texturas/fontes/áudio,
;;;;     renderer, janela e subsistemas TTF/IMG/SDL) não são coletados pelo
;;;;     garbage collector do Lisp. O bloco `unwind-protect` garante sua
;;;;     liberação em ordem inversa tanto em saídas normais quanto em exceções.

(in-package #:micropolis-cl.gui)

(defvar *translation-tool-hook* nil
  "Hook opcional (lambda (window renderer res)) instalado por `micropolis-cl.util'.
Implementa inversão de dependência: permite que o menu Ajuda -> Ferramenta de
Tradução abra o editor de traduções sem criar dependência circular entre
`micropolis-cl.gui' e `micropolis-cl.util'.")

(defclass app-state ()
  (;; Recursos gráficos e estado da janela SDL2
   (window   :initarg :window   :accessor app-window)
   (renderer :initarg :renderer :accessor app-renderer)
   (res      :initarg :res      :accessor app-res)
   (win-w    :initform 1280 :accessor app-win-w :type fixnum)
   (win-h    :initform 820  :accessor app-win-h :type fixnum)
   (running  :initform t    :accessor app-running :type boolean)

   ;; Estado do motor da cidade, arquivo atual e áudio
   (city         :initarg :city :accessor app-city)
   (current-file :initform nil  :accessor app-current-file)
   (do-sounds    :initform t    :accessor app-do-sounds :type boolean)

   ;; Estado de visualização do mapa, camadas e temporizadores
   (tile-size    :initform 16   :accessor app-tile-size :type fixnum)
   (scroll-x     :initform 300  :accessor app-scroll-x  :type fixnum)
   (scroll-y     :initform 200  :accessor app-scroll-y  :type fixnum)
   (map-state    :initform :all :accessor app-map-state :type keyword)
   (blink        :initform nil  :accessor app-blink     :type boolean)
   (last-blink-ms :initform 0   :accessor app-last-blink-ms)
   (last-sim-ms  :initform 0    :accessor app-last-sim-ms)
   (shake-step   :initform 0    :accessor app-shake-step :type fixnum)
   (last-shake-ms :initform 0   :accessor app-last-shake-ms)

   ;; Estado de interação com ferramentas, pan e arraste no minimapa
   (current-tool :initform :bulldozer :accessor app-current-tool :type keyword)
   (active-stroke :initform nil :accessor app-active-stroke)
   (active-preview :initform nil :accessor app-active-preview)
   (hover-tile-x :initform nil :accessor app-hover-tile-x)
   (hover-tile-y :initform nil :accessor app-hover-tile-y)
   (panning      :initform nil :accessor app-panning :type boolean)
   (pan-last-x   :initform 0   :accessor app-pan-last-x :type fixnum)
   (pan-last-y   :initform 0   :accessor app-pan-last-y :type fixnum)
   (minimap-dragging :initform nil :accessor app-minimap-dragging :type boolean)

   ;; Posição atual do ponteiro do mouse e menus suspensos abertos
   (mouse-x      :initform 0   :accessor app-mouse-x :type fixnum)
   (mouse-y      :initform 0   :accessor app-mouse-y :type fixnum)
   (open-menu    :initform nil :accessor app-open-menu)
   (open-overlay-menu :initform nil :accessor app-open-overlay-menu)

   ;; Painéis laterais/inferiores, histórico de mensagens e notificações
   (messages     :initform nil :accessor app-messages :type list)
   (notification :initform nil :accessor app-notification)
   (show-graphs  :initform nil :accessor app-show-graphs :type boolean)
   (show-eval    :initform nil :accessor app-show-eval :type boolean)
   (graph-120    :initform nil :accessor app-graph-120 :type boolean)
   (graph-series :initform '(:res :com :ind :money :crime :pollution) :accessor app-graph-series)

   ;; Diálogo modal ativo (:new-city, :budget, :file, :about ou NIL) e estado do orçamento
   (modal        :initform nil :accessor app-modal)
   (budget-auto-pending :initform nil :accessor app-budget-auto-pending :type boolean)
   (budget-saved-speed :initform :normal :accessor app-budget-saved-speed :type keyword)
   (budget-dragging-slider :initform nil :accessor app-budget-dragging-slider)
   (budget-orig-tax :initform 7 :accessor app-budget-orig-tax :type fixnum)
   (budget-orig-road :initform 1.0d0 :accessor app-budget-orig-road :type double-float)
   (budget-orig-fire :initform 1.0d0 :accessor app-budget-orig-fire :type double-float)
   (budget-orig-police :initform 1.0d0 :accessor app-budget-orig-police :type double-float)

   ;; Estado do diálogo de Nova Cidade (pilhas de histórico de mapas e dificuldade)
   (nc-preview-city :initform nil :accessor app-nc-preview-city)
   (nc-prev-stack   :initform nil :accessor app-nc-prev-stack :type list)
   (nc-next-stack   :initform nil :accessor app-nc-next-stack :type list)
   (nc-level        :initform 0   :accessor app-nc-level :type fixnum)
   (nc-is-startup   :initform nil :accessor app-nc-is-startup :type boolean)

   ;; Estado do diálogo de Abrir/Salvar Arquivo .cty
   (file-mode    :initform :load :accessor app-file-mode :type keyword)
   (file-text    :initform "city.cty" :accessor app-file-text :type string)
   (file-list    :initform nil :accessor app-file-list :type list)
   (file-sel-idx :initform nil :accessor app-file-sel-idx))
  (:documentation "Estado central da aplicação desktop SDL2 do MicropolisCL.
Reúne referências à janela, renderer, recursos gráficos, instância da cidade,
câmera do mapa (zoom e scroll), temporizadores de simulação/piscamento/terremoto,
ferramenta selecionada, traço transacional ativo, painéis retráteis e estado dos
quatro diálogos modais (:new-city, :budget, :file e :about)."))

;;; ============================================================================
;;; Cálculos de geometria e layout reativo
;;; ============================================================================

(defconstant +menubar-h+ 26
  "Altura fixa em pixels da barra de menus superior.")
(defconstant +left-w+ 376
  "Largura fixa em pixels da barra lateral esquerda (demanda, status, minimapa e mensagens).")
(defconstant +toolbar-w+ 132
  "Largura fixa em pixels da paleta vertical de ferramentas.")

(defun %layout-rects (app)
  "Calcula reativamente os retângulos (`ui-rect') e coordenadas dos painéis da janela.
Retorna uma plist com as chaves `:left', `:minimap', `:toolbar', `:map',
`:bottom-y', `:bottom-x' e `:bottom-w', ajustando a altura disponível do mapa
conforme os painéis inferiores de Gráficos e Avaliação estejam abertos."
  (let* ((ww (app-win-w app))
         (wh (app-win-h app))
         (content-y +menubar-h+)
         (content-h (- wh +menubar-h+))
         (bottom-h (+ (if (app-show-graphs app) 172 0)
                      (if (app-show-eval app) 186 0)))
         (map-x (+ +left-w+ +toolbar-w+))
         (map-y content-y)
         (map-w (max 100 (- ww map-x)))
         (map-h (max 100 (- content-h bottom-h)))
         (minimap-x 8)
         (minimap-y (+ content-y 88)))
    (list :left (make-ui-rect :x 0 :y content-y :w +left-w+ :h content-h)
          :minimap (make-ui-rect :x minimap-x :y minimap-y :w 360 :h 300)
          :toolbar (make-ui-rect :x +left-w+ :y content-y :w +toolbar-w+ :h map-h)
          :map (make-ui-rect :x map-x :y map-y :w map-w :h map-h)
          :bottom-y (+ map-y map-h)
          :bottom-x +left-w+
          :bottom-w (- ww +left-w+))))

(defun %clamp-scroll (app)
  "Restringe `app-scroll-x' e `app-scroll-y' aos limites válidos do mapa em pixels.
Evita que a câmera ultrapasse as bordas da cidade após pan, zoom ou
redimensionamento da janela."
  (let* ((rects (%layout-rects app))
         (mr (getf rects :map))
         (ts (app-tile-size app))
         (city (app-city app))
         (max-x (max 0 (- (* (city-width city) ts) (ui-rect-w mr))))
         (max-y (max 0 (- (* (city-height city) ts) (ui-rect-h mr)))))
    (setf (app-scroll-x app) (max 0 (min max-x (app-scroll-x app)))
          (app-scroll-y app) (max 0 (min max-y (app-scroll-y app))))))

(defun %center-map-on-tile (app tx ty)
  "Centraliza a área visível do mapa principal sobre a coordenada de tile (TX, TY)
e aplica `%clamp-scroll' para respeitar as bordas da cidade."
  (let* ((rects (%layout-rects app))
         (mr (getf rects :map))
         (ts (app-tile-size app)))
    (setf (app-scroll-x app) (- (* tx ts) (truncate (ui-rect-w mr) 2))
          (app-scroll-y app) (- (* ty ts) (truncate (ui-rect-h mr) 2)))
    (%clamp-scroll app)))

;;; ============================================================================
;;; Listeners (Observer) do motor e vínculo de cidade
;;; ============================================================================

(defun %attach-city (app new-city)
  "Associa NEW-CITY à aplicação APP, limpa traços/mensagens antigos e registra
closures Observer para eventos de cidade (mensagens e áudio) e terremotos.
Ao final, calcula o centro de massa da cidade e centraliza a câmera sobre ele."
  (setf (app-city app) new-city
        (app-active-stroke app) nil
        (app-active-preview app) nil
        (app-messages app) nil
        (app-notification app) nil)
  ;; Closure léxica que captura APP para receber eventos :city-message e :city-sound do motor
  (add-city-listener new-city
                     (lambda (ev &rest args)
                       (case ev
                         (:city-message
                          (let* ((msg (first args))
                                 (loc (second args))
                                 (key (keyword->java-enum-name msg))
                                 (short (city-msg-str key key)))
                            (push short (app-messages app))
                            ;; Mantém histórico limitado às 60 mensagens mais recentes
                            (when (> (length (app-messages app)) 60)
                              (setf (app-messages app) (subseq (app-messages app) 0 60)))
                            (when (message-use-notification-pane-p msg)
                              (let* ((title (city-msg-str (format nil "~A.title" key) short))
                                     (detail (city-msg-str (format nil "~A.detail" key) short))
                                     (col-str (city-msg-str (format nil "~A.color" key) "#ffd040")))
                                (multiple-value-bind (r g b a) (parse-color col-str)
                                  (setf (app-notification app)
                                        (list :title title :body detail :loc loc
                                              :color (list r g b a))))))))
                         (:city-sound
                          (let ((snd (first args)))
                            (play-city-sound (app-res app) snd (app-do-sounds app)))))))
  ;; Closure léxica para disparar o efeito visual de tremor ao receber evento de terremoto
  (add-earthquake-listener new-city
                           (lambda ()
                             (setf (app-shake-step app) 1
                                   (app-last-shake-ms app) (sdl-get-ticks))))
  (calculate-center-mass new-city)
  (%center-map-on-tile app (city-center-mass-x new-city) (city-center-mass-y new-city))
  new-city)

(defun %update-window-title (app)
  "Atualiza o título da janela SDL2 exibindo o nome do arquivo `.cty' aberto, se houver."
  (let ((title (if (app-current-file app)
                   (format nil "~A - MicropolisCL" (file-namestring (app-current-file app)))
                   "MicropolisCL")))
    (sdl-set-window-title (app-window app) title)))

;;; ============================================================================
;;; Abertura e fechamento de diálogos modais
;;; ============================================================================

(defun %open-new-city-dialog (app &optional (is-startup nil))
  "Abre o diálogo modal de geração de Nova Cidade com um mapa inicial de prévia.
Quando IS-STARTUP é verdadeiro, o botão de saída encerra a aplicação em vez de
apenas fechar o modal."
  (let ((nc (make-city)))
    (generate-new-city nc)
    (setf (app-nc-preview-city app) nc
          (app-nc-prev-stack app) nil
          (app-nc-next-stack app) nil
          (app-nc-level app) (city-game-level (app-city app))
          (app-nc-is-startup app) is-startup
          (app-modal app) :new-city
          (app-open-menu app) nil)))

(defun %open-budget-dialog (app)
  "Abre o diálogo modal de Orçamento, salvando uma cópia dos percentuais e imposto
originais para permitir a ação de restauração (Reset)."
  (let ((city (app-city app)))
    (setf (app-budget-orig-tax app) (city-tax city)
          (app-budget-orig-road app) (city-road-percent city)
          (app-budget-orig-fire app) (city-fire-percent city)
          (app-budget-orig-police app) (city-police-percent city)
          (app-budget-saved-speed app) (city-sim-speed city)
          (app-modal app) :budget
          (app-open-menu app) nil)))

(defun %open-file-dialog (app mode)
  "Abre o diálogo modal de arquivos `.cty' em MODE (`:load' ou `:save'), lista os
arquivos do diretório corrente ordenados por nome e ativa `SDL_TEXTINPUT'."
  (let* ((cwd (uiop:getcwd))
         (files (sort (directory (merge-pathnames "*.cty" cwd))
                      #'string< :key #'file-namestring)))
    (setf (app-file-mode app) mode
          (app-file-list app) files
          (app-file-sel-idx app) nil
          (app-file-text app) (if (app-current-file app)
                                  (file-namestring (app-current-file app))
                                  "mycity.cty")
          (app-modal app) :file
          (app-open-menu app) nil)
    (sdl-start-text-input)))

(defun %close-file-dialog (app)
  "Desativa o modo de entrada de texto SDL2 e fecha o diálogo modal de arquivos."
  (sdl-stop-text-input)
  (setf (app-modal app) nil))

;;; ============================================================================
;;; Definições de menus suspensos (equivalente a MainWindow.makeMenu)
;;; ============================================================================

(defun %top-menus (app)
  "Constrói a estrutura declarativa dos menus superiores já localizados.
Cada entrada tem o formato `(menu-id rotulo ((item-id texto marcado-p) ...))',
refletindo em tempo real as configurações da cidade, idioma e painéis abertos."
  (let ((city (app-city app)))
    (list
     (list :game (gui-str "menu.game" "Game")
           (list (list :new     (gui-str "menu.game.new" "New City...")     nil)
                 (list :load    (gui-str "menu.game.load" "Load City...")   nil)
                 (list :save    (gui-str "menu.game.save" "Save City")      nil)
                 (list :save-as (gui-str "menu.game.save_as" "Save As...")  nil)
                 (list :exit    (gui-str "menu.game.exit" "Exit")           nil)))
     (list :options (gui-str "menu.options" "Options")
           (list (list :lvl-0 (format nil "  ~A" (gui-str "menu.difficulty.0" "Easy"))   (= (city-game-level city) 0))
                 (list :lvl-1 (format nil "  ~A" (gui-str "menu.difficulty.1" "Medium")) (= (city-game-level city) 1))
                 (list :lvl-2 (format nil "  ~A" (gui-str "menu.difficulty.2" "Hard"))   (= (city-game-level city) 2))
                 (list :auto-budget   (gui-str "menu.options.auto_budget" "Auto-Budget")     (city-auto-budget city))
                 (list :auto-bulldoze (gui-str "menu.options.auto_bulldoze" "Auto-Bulldoze") (city-auto-bulldoze city))
                 (list :disasters     (gui-str "menu.options.disasters" "Disasters")         (not (city-no-disasters city)))
                 (list :sound         (gui-str "menu.options.sound" "Sound")                 (app-do-sounds app))
                 (list :zoom-in       (gui-str "menu.options.zoom_in" "Zoom In (+)")         nil)
                 (list :zoom-out      (gui-str "menu.options.zoom_out" "Zoom Out (-)")       nil)))
     (list :language (gui-str "menu.language" "Language")
           (mapcar (lambda (pair)
                     (list (intern (string-upcase (car pair)) :keyword)
                           (cdr pair)
                           (string-equal *current-language* (car pair))))
                   +supported-languages+))
     (list :disasters (gui-str "menu.disasters" "Disasters")
           (list (list :monster    (gui-str "menu.disasters.MONSTER" "Monster")       nil)
                 (list :fire       (gui-str "menu.disasters.FIRE" "Fire")             nil)
                 (list :flood      (gui-str "menu.disasters.FLOOD" "Flood")           nil)
                 (list :meltdown   (gui-str "menu.disasters.MELTDOWN" "Meltdown")     nil)
                 (list :tornado    (gui-str "menu.disasters.TORNADO" "Tornado")       nil)
                 (list :earthquake (gui-str "menu.disasters.EARTHQUAKE" "Earthquake") nil)))
     (list :speed (gui-str "menu.speed" "Speed")
           (list (list :super-fast (gui-str "menu.speed.SUPER_FAST" "Super Fast") (eq (city-sim-speed city) :super-fast))
                 (list :fast       (gui-str "menu.speed.FAST" "Fast")             (eq (city-sim-speed city) :fast))
                 (list :normal     (gui-str "menu.speed.NORMAL" "Normal")         (eq (city-sim-speed city) :normal))
                 (list :slow       (gui-str "menu.speed.SLOW" "Slow")             (eq (city-sim-speed city) :slow))
                 (list :paused     (gui-str "menu.speed.PAUSED" "Paused")         (eq (city-sim-speed city) :paused))))
     (list :windows (gui-str "menu.windows" "Windows")
           (list (list :budget (gui-str "menu.windows.budget" "Budget...")     nil)
                 (list :eval   (gui-str "menu.windows.evaluation" "Evaluation") (app-show-eval app))
                 (list :graph  (gui-str "menu.windows.graph" "Graphs")          (app-show-graphs app))))
     (list :help (gui-str "menu.help" "Help")
           (list (list :translate (gui-str "menu.help.launch-translation-tool" "Translation Tool...") nil)
                 (list :about     (gui-str "menu.help.about" "About MicropolisCL")                    nil))))))

(defun %do-zoom (app dir &optional focal-x focal-y)
  "Altera o nível de zoom do mapa (8, 16 ou 32 px/tile) conforme o sinal de DIR.
Preserva o ponto focal em tela (FOCAL-X, FOCAL-Y) — tipicamente a posição do
cursor na roda do mouse, ou o centro da viewport quando omitido — ajustando
`scroll-x' e `scroll-y' proporcionalmente à razão de escala."
  (let* ((old-ts (app-tile-size app))
         (new-ts (cond ((and (> dir 0) (< old-ts 32)) (* old-ts 2))
                       ((and (< dir 0) (> old-ts 8))  (truncate old-ts 2))
                       (t old-ts))))
    (when (/= new-ts old-ts)
      (let* ((rects (%layout-rects app))
             (mr (getf rects :map))
             (fx (if focal-x (- focal-x (ui-rect-x mr)) (truncate (ui-rect-w mr) 2)))
             (fy (if focal-y (- focal-y (ui-rect-y mr)) (truncate (ui-rect-h mr) 2)))
             (ratio (/ (float new-ts 1.0d0) (float old-ts 1.0d0))))
        (setf (app-tile-size app) new-ts
              (app-scroll-x app) (round (- (* (+ (app-scroll-x app) fx) ratio) fx))
              (app-scroll-y app) (round (- (* (+ (app-scroll-y app) fy) ratio) fy)))
        (%clamp-scroll app)))))

(defun %do-query-tool (app tx ty)
  "Executa a ferramenta de consulta (Query) no tile (TX, TY) e exibe o resultado
`ZoneStatus' no painel de notificações da barra lateral."
  (let ((city (app-city app)))
    (when (test-bounds city tx ty)
      (let ((zs (query-zone-status city tx ty)))
        (setf (app-notification app)
              (list :title (gui-str "notification.query_hdr" "Zone Status")
                    :color '(255 165 0 255)
                    :loc (make-city-location tx ty)
                    :zone-status zs))))))

(defun %execute-menu-action (app menu-id item-id)
  "Despacha a ação escolhida em um item dos menus superiores (MENU-ID, ITEM-ID).
Cobre operações de arquivo, opções de jogo, troca de idioma em tempo real,
disparo de desastres, velocidade, janelas auxiliares e ferramenta de tradução."
  (let ((city (app-city app)))
    (setf (app-open-menu app) nil)
    (ecase menu-id
      (:game
       (ecase item-id
         (:new (%open-new-city-dialog app nil))
         (:load (%open-file-dialog app :load))
         (:save
          (if (app-current-file app)
              (save-city-file city (app-current-file app))
              (%open-file-dialog app :save)))
         (:save-as (%open-file-dialog app :save))
         (:exit (setf (app-running app) nil))))
      (:options
       (case item-id
         (:lvl-0 (set-game-level city 0))
         (:lvl-1 (set-game-level city 1))
         (:lvl-2 (set-game-level city 2))
         (:auto-budget (toggle-auto-budget city))
         (:auto-bulldoze (toggle-auto-bulldoze city))
         (:disasters (toggle-disasters city))
         (:sound
          (setf (app-do-sounds app) (not (app-do-sounds app)))
          (set-pref :enable-sounds (app-do-sounds app)))
         (:zoom-in (%do-zoom app 1))
         (:zoom-out (%do-zoom app -1))))
      (:language
       (let ((code (or (car (find (symbol-name item-id) +supported-languages+
                                  :key #'car :test #'string-equal))
                       "en")))
         (load-language code)
         (set-pref :language code)))
      (:disasters
       (ecase item-id
         (:monster    (make-monster city))
         (:fire       (make-fire city))
         (:flood      (make-flood city))
         (:meltdown   (unless (make-meltdown city)
                        (fire-city-message city :no-nuclear-plants nil)))
         (:tornado    (make-tornado city))
         (:earthquake (make-earthquake city))))
      (:speed
       (set-speed city item-id))
      (:windows
       (ecase item-id
         (:budget (%open-budget-dialog app))
         (:eval   (setf (app-show-eval app) (not (app-show-eval app))))
         (:graph  (setf (app-show-graphs app) (not (app-show-graphs app))))))
      (:help
       (ecase item-id
         (:translate
          (when *translation-tool-hook*
            (funcall *translation-tool-hook* (app-window app) (app-renderer app) (app-res app))
            (load-language *current-language*)))
         (:about (setf (app-modal app) :about)))))))

;;; ============================================================================
;;; Renderização da interface principal, menus e diálogos modais
;;; ============================================================================

(defun %draw-menubar (app)
  "Renderiza a barra de menus superior com destaque visual de hover e menu ativo."
  (let* ((res (app-res app))
         (ren (app-renderer app))
         (menus (%top-menus app))
         (mx (app-mouse-x app))
         (my (app-mouse-y app))
         (cx 6))
    (draw-bevel-box ren 0 0 (app-win-w app) +menubar-h+ :bg-r 38 :bg-g 42 :bg-b 50)
    (dolist (m menus)
      (let* ((id (first m))
             (label (second m))
             (bw (+ (measure-text res label 12) 18))
             (open-p (eq (app-open-menu app) id))
             (hov (point-in-rect-p mx my cx 2 bw 22)))
        (when (or open-p hov)
          (sdl-set-render-draw-color ren (if open-p 62 72) (if open-p 112 78) (if open-p 175 90) 255)
          (sdl-render-fill-rect ren cx 2 bw 22))
        (draw-text res label (+ cx 9) 6 :size 12 :r 240 :g 242 :b 248)
        (incf cx (+ bw 2))))))

(defun %draw-open-dropdown (app)
  "Desenha o menu suspenso atualmente aberto (barra superior ou seletor de
Zonas/Overlays do minimapa) sobre o conteúdo principal da janela."
  (when (app-open-menu app)
    (let* ((res (app-res app))
           (ren (app-renderer app))
           (menus (%top-menus app))
           (mx (app-mouse-x app))
           (my (app-mouse-y app))
           (cx 6))
      (dolist (m menus)
        (let* ((id (first m))
               (label (second m))
               (items (third m))
               (bw (+ (measure-text res label 12) 18)))
          (when (eq id (app-open-menu app))
            (let* ((dw 210)
                   (dh (+ (* (length items) 24) 8)))
              (draw-bevel-box ren cx +menubar-h+ dw dh :bg-r 44 :bg-g 48 :bg-b 58)
              (loop for item in items
                    for idx from 0 do
                      (let ((iy (+ +menubar-h+ 4 (* idx 24))))
                        (when (point-in-rect-p mx my (+ cx 2) iy (- dw 4) 22)
                          (sdl-set-render-draw-color ren 62 112 175 255)
                          (sdl-render-fill-rect ren (+ cx 2) iy (- dw 4) 22))
                        (when (third item)
                          (draw-text res "*" (+ cx 8) (+ iy 4) :size 12 :r 120 :g 240 :b 140))
                        (draw-text res (second item) (+ cx 22) (+ iy 4) :size 12 :r 238 :g 242 :b 248)))))
          (incf cx (+ bw 2))))))
  ;; Menu suspenso de seleção de Zonas/Overlays do minimapa
  (when (app-open-overlay-menu app)
    (let* ((res (app-res app))
           (ren (app-renderer app))
           (items (if (eq (app-open-overlay-menu app) :zones)
                      '(:all :residential :commercial :industrial :transport)
                      '(:popden-overlay :growthrate-overlay :landvalue-overlay :crime-overlay
                        :pollute-overlay :traffic-overlay :power-overlay :fire-overlay :police-overlay)))
           (dx (if (eq (app-open-overlay-menu app) :zones) 8 86))
           (dy (+ +menubar-h+ 86))
           (dw 190)
           (dh (+ (* (length items) 22) 8)))
      (draw-bevel-box ren dx dy dw dh :bg-r 44 :bg-g 48 :bg-b 58)
      (loop for st in items
            for idx from 0 do
              (let* ((iy (+ dy 4 (* idx 22)))
                     (prefix (if (eq (app-open-overlay-menu app) :zones) "menu.zones." "menu.overlays."))
                     (lbl (gui-str (format nil "~A~A" prefix (keyword->java-enum-name st))
                                   (symbol-name st))))
                (when (point-in-rect-p (app-mouse-x app) (app-mouse-y app) (+ dx 2) iy (- dw 4) 20)
                  (sdl-set-render-draw-color ren 62 112 175 255)
                  (sdl-render-fill-rect ren (+ dx 2) iy (- dw 4) 20))
                (when (eq st (app-map-state app))
                  (draw-text res "*" (+ dx 6) (+ iy 3) :size 11 :r 120 :g 240 :b 140))
                (draw-text res lbl (+ dx 18) (+ iy 3) :size 11 :r 238 :g 242 :b 248))))))

(defun render-app (app)
  "Desenha um quadro completo da aplicação SDL2 em ordem de profundidade (painter's algorithm):
barra lateral, minimapa, mensagens/notificações, paleta de ferramentas, mapa
principal com cursor/prévia, painéis inferiores, menus suspensos e modais."
  (let* ((ren (app-renderer app))
         (res (app-res app))
         (city (app-city app))
         (rects (%layout-rects app))
         (lr (getf rects :left))
         (mmr (getf rects :minimap))
         (tr (getf rects :toolbar))
         (mr (getf rects :map))
         (mx (app-mouse-x app))
         (my (app-mouse-y app)))
    (sdl-set-render-draw-blend-mode ren +sdl-blendmode-blend+)
    (sdl-set-render-draw-color ren 34 38 44 255)
    (sdl-render-clear ren)

    ;; Fundo da barra lateral esquerda
    (draw-bevel-box ren (ui-rect-x lr) (ui-rect-y lr) (ui-rect-w lr) (ui-rect-h lr)
                    :bg-r 42 :bg-g 46 :bg-b 54)
    ;; Indicador de demanda R/C/I e caixa de status (data, fundos e população)
    (draw-demand-indicator res city 10 (+ +menubar-h+ 8))
    (draw-status-box res city 60 (+ +menubar-h+ 4) 308 60)

    ;; Botões de cabeçalho do minimapa (Zonas / Overlays + ícone de legenda)
    (let ((my0 (+ +menubar-h+ 66)))
      (draw-button res 8 my0 74 20 (gui-str "menu.zones" "Zones")
                   :active (eq (app-open-overlay-menu app) :zones)
                   :hovered (point-in-rect-p mx my 8 my0 74 20) :size 11)
      (draw-button res 86 my0 82 20 (gui-str "menu.overlays" "Overlays")
                   :active (eq (app-open-overlay-menu app) :overlays)
                   :hovered (point-in-rect-p mx my 86 my0 82 20) :size 11)
      (let* ((leg-name (cond
                         ((eq (app-map-state app) :growthrate-overlay) "legendpm.png")
                         ((member (app-map-state app) '(:popden-overlay :landvalue-overlay
                                                        :crime-overlay :pollute-overlay
                                                        :traffic-overlay :fire-overlay :police-overlay))
                          "legendmm.png")
                         (t nil)))
             (ltex (and leg-name (res-icon-texture res leg-name))))
        (when ltex
          (sdl-render-copy-full ren (cached-tex-texture ltex)
                                (- 368 (cached-tex-w ltex)) (+ my0 2)
                                (cached-tex-w ltex) (min 18 (cached-tex-h ltex))))))

    ;; Minimapa (OverlayMapView) com retângulo da viewport atual
    (draw-bevel-box ren (- (ui-rect-x mmr) 2) (- (ui-rect-y mmr) 2) 364 304 :bg-r 0 :bg-g 0 :bg-b 0 :sunken t)
    (draw-overlay-map res city (ui-rect-x mmr) (ui-rect-y mmr) (app-map-state app)
                      :view-rect (make-city-rect (app-scroll-x app) (app-scroll-y app)
                                                 (ui-rect-w mr) (ui-rect-h mr))
                      :tile-size (app-tile-size app))

    ;; Painel de mensagens e painel de notificação abaixo do minimapa
    (let* ((msg-y (+ (ui-rect-y mmr) 308))
           (notif-h (if (app-notification app) 152 0))
           (msg-h (max 60 (- (app-win-h app) msg-y notif-h 10))))
      (draw-messages-pane res 8 msg-y 360 msg-h (app-messages app))
      (when (app-notification app)
        (draw-notification-pane res city 8 (+ msg-y msg-h 4) 360 (- notif-h 4)
                                (app-notification app) mx my)))

    ;; Paleta vertical de ferramentas
    (draw-toolbar res (ui-rect-x tr) (ui-rect-y tr) (ui-rect-w tr) (ui-rect-h tr)
                  (app-current-tool app) mx my)

    ;; Área principal do mapa + cursor/pré-visualização da ferramenta
    (let ((cursor-rect
            (cond
              ((app-active-stroke app) (tool-stroke-bounds (app-active-stroke app)))
              ((and (app-hover-tile-x app) (app-hover-tile-y app))
               (let* ((tw (tool-width (app-current-tool app)))
                      (th (tool-height (app-current-tool app)))
                      (cx (- (app-hover-tile-x app) (if (>= tw 3) 1 0)))
                      (cy (- (app-hover-tile-y app) (if (>= th 3) 1 0))))
                 (make-city-rect cx cy tw th)))
              (t nil))))
      (draw-main-map res city (ui-rect-x mr) (ui-rect-y mr) (ui-rect-w mr) (ui-rect-h mr)
                     (app-scroll-x app) (app-scroll-y app) (app-tile-size app)
                     :blink (app-blink app)
                     :shake-step (app-shake-step app)
                     :tool-preview (app-active-preview app)
                     :cursor-rect cursor-rect
                     :cursor-tool (app-current-tool app)))

    ;; Painéis inferiores retráteis (Gráficos e Avaliação)
    (let ((by (getf rects :bottom-y))
          (bx (getf rects :bottom-x))
          (bw (getf rects :bottom-w)))
      (when (app-show-graphs app)
        (draw-graphs-pane res city bx by bw 172 (app-graph-120 app) (app-graph-series app) mx my)
        (incf by 172))
      (when (app-show-eval app)
        (draw-evaluation-pane res city bx by bw 186 mx my)))

    ;; Barra de menus superior e dropdowns abertos
    (%draw-menubar app)
    (%draw-open-dropdown app)

    ;; Diálogos modais (sempre renderizados na camada mais alta)
    (case (app-modal app)
      (:new-city
       (draw-new-city-dialog res (app-nc-preview-city app) (app-win-w app) (app-win-h app)
                             (app-nc-level app) (not (null (app-nc-prev-stack app)))
                             (not (app-nc-is-startup app)) mx my))
      (:budget
       (draw-budget-dialog res city (app-win-w app) (app-win-h app)
                           (eq (city-sim-speed city) :paused) mx my))
      (:file
       (draw-file-dialog res (app-win-w app) (app-win-h app)
                         (app-file-mode app) (app-file-text app) (app-file-list app)
                         (app-file-sel-idx app) mx my))
      (:about
       (draw-about-dialog res (app-win-w app) (app-win-h app) mx my)))

    (sdl-render-present ren)))

;;; ============================================================================
;;; Tratamento de eventos SDL2 (cliques, teclado, mouse e ferramentas)
;;; ============================================================================

(defun %handle-modal-click (app mx my)
  "Processa cliques do botão esquerdo quando há um diálogo modal ativo
(`:about', `:new-city', `:budget' ou `:file'), executando hit-testing nos
botões, seletores de dificuldade, sliders e lista de arquivos."
  (let ((ww (app-win-w app))
        (wh (app-win-h app)))
    (ecase (app-modal app)
      (:about
       (let ((dx (truncate (- ww 460) 2)) (dy (truncate (- wh 240) 2)))
         (when (point-in-rect-p mx my (+ dx 460 -106) (+ dy 240 -40) 90 26)
           (setf (app-modal app) nil))))
      (:new-city
       (let* ((dw 560) (dh 400)
              (dx (truncate (- ww dw) 2))
              (dy (truncate (- wh dh) 2))
              (by (+ dy dh -42)))
         ;; Seletores de dificuldade (Fácil / Médio / Difícil)
         (dotimes (lvl 3)
           (when (point-in-rect-p mx my (+ dx 392) (+ dy 74 (* lvl 32)) 155 24)
             (setf (app-nc-level app) lvl)))
         ;; Mapa anterior (desempilha de nc-prev-stack)
         (when (and (app-nc-prev-stack app) (point-in-rect-p mx my (+ dx 16) by 100 28))
           (push (app-nc-preview-city app) (app-nc-next-stack app))
           (setf (app-nc-preview-city app) (pop (app-nc-prev-stack app))))
         ;; Jogar neste mapa
         (when (point-in-rect-p mx my (+ dx 124) by 112 28)
           (let ((nc (app-nc-preview-city app)))
             (set-game-level nc (app-nc-level app))
             (set-funds nc (game-level-starting-funds (app-nc-level app)))
             (setf (app-current-file app) nil
                   (app-modal app) nil)
             (%attach-city app nc)
             (%update-window-title app)))
         ;; Próximo mapa (reaproveita nc-next-stack ou gera nova cidade)
         (when (point-in-rect-p mx my (+ dx 244) by 96 28)
           (push (app-nc-preview-city app) (app-nc-prev-stack app))
           (if (app-nc-next-stack app)
               (setf (app-nc-preview-city app) (pop (app-nc-next-stack app)))
               (let ((nc (make-city)))
                 (generate-new-city nc)
                 (setf (app-nc-preview-city app) nc))))
         ;; Carregar cidade existente
         (when (point-in-rect-p mx my (+ dx 348) by 96 28)
           (%open-file-dialog app :load))
         ;; Cancelar ou Sair (se aberto na inicialização)
         (when (point-in-rect-p mx my (+ dx 452) by 92 28)
           (if (app-nc-is-startup app)
               (setf (app-running app) nil)
               (setf (app-modal app) nil)))))
      (:budget
       (let* ((dw 480) (dh 380)
              (dx (truncate (- ww dw) 2))
              (dy (truncate (- wh dh) 2))
              (city (app-city app)))
         ;; Botões - / + da alíquota de imposto (0% a 20%)
         (when (point-in-rect-p mx my (+ dx 170) (+ dy 42) 26 24)
           (setf (city-tax city) (max 0 (1- (city-tax city)))))
         (when (point-in-rect-p mx my (+ dx 248) (+ dy 42) 26 24)
           (setf (city-tax city) (min 20 (1+ (city-tax city)))))
         ;; Sliders de financiamento (estradas, bombeiros e polícia)
         (when (point-in-rect-p mx my (+ dx 130) (+ dy 84) 140 22)
           (setf (app-budget-dragging-slider app) :road
                 (city-road-percent city) (/ (slider-value-from-mouse mx (+ dx 130) 140 0 100) 100.0d0)))
         (when (point-in-rect-p mx my (+ dx 130) (+ dy 118) 140 22)
           (setf (app-budget-dragging-slider app) :fire
                 (city-fire-percent city) (/ (slider-value-from-mouse mx (+ dx 130) 140 0 100) 100.0d0)))
         (when (point-in-rect-p mx my (+ dx 130) (+ dy 152) 140 22)
           (setf (app-budget-dragging-slider app) :police
                 (city-police-percent city) (/ (slider-value-from-mouse mx (+ dx 130) 140 0 100) 100.0d0)))
         ;; Caixas de seleção (Orçamento Automático e Pausar Jogo)
         (when (point-in-rect-p mx my (+ dx 16) (+ dy 298) 170 20)
           (toggle-auto-budget city))
         (when (point-in-rect-p mx my (+ dx 210) (+ dy 298) 170 20)
           (set-speed city (if (eq (city-sim-speed city) :paused) :normal :paused)))
         ;; Restaurar valores originais (Reset)
         (when (point-in-rect-p mx my (+ dx dw -210) (+ dy dh -40) 92 28)
           (setf (city-tax city) (app-budget-orig-tax app)
                 (city-road-percent city) (app-budget-orig-road app)
                 (city-fire-percent city) (app-budget-orig-fire app)
                 (city-police-percent city) (app-budget-orig-police app)))
         ;; Continuar (fecha o diálogo mantendo as alterações)
         (when (point-in-rect-p mx my (+ dx dw -108) (+ dy dh -40) 92 28)
           (setf (app-modal app) nil))))
      (:file
       (let* ((dw 520) (dh 360)
              (dx (truncate (- ww dw) 2))
              (dy (truncate (- wh dh) 2)))
         ;; Clique em item da lista de arquivos `.cty'
         (loop for f in (app-file-list app)
               for idx from 0 below 9 do
                 (when (point-in-rect-p mx my (+ dx 18) (+ dy 46 (* idx 22)) (- dw 36) 20)
                   (setf (app-file-sel-idx app) idx
                         (app-file-text app) (file-namestring f))))
         ;; Botão Cancelar
         (when (point-in-rect-p mx my (+ dx dw -204) (+ dy dh -42) 90 28)
           (%close-file-dialog app))
         ;; Botão Confirmar (Abrir ou Salvar)
         (when (point-in-rect-p mx my (+ dx dw -106) (+ dy dh -42) 90 28)
           (%confirm-file-dialog app)))))))

(defun %confirm-file-dialog (app)
  "Executa a operação de leitura (`:load') ou gravação (`:save') do diálogo de
arquivos `.cty', normalizando a extensão e tratando erros de E/S via `handler-case'."
  (let* ((raw (string-trim '(#\Space #\Tab) (app-file-text app)))
         (fname (if (uiop:string-suffix-p raw ".cty") raw (concatenate 'string raw ".cty")))
         (path (merge-pathnames fname (uiop:getcwd))))
    (handler-case
        (if (eq (app-file-mode app) :save)
            (progn
              (save-city-file (app-city app) path)
              (setf (app-current-file app) path)
              (%update-window-title app)
              (%close-file-dialog app))
            (when (probe-file path)
              (let ((c (make-city)))
                (load-city-file c path)
                (setf (app-current-file app) path)
                (%attach-city app c)
                (%update-window-title app)
                (%close-file-dialog app))))
      (error (e)
        (push (format nil "I/O error: ~A" e) (app-messages app))
        (%close-file-dialog app)))))

(defun %handle-main-click (app button mx my)
  "Processa cliques do mouse na janela principal (sem modal aberto), respeitando
a ordem de prioridade: dropdowns abertos, barra de menus, controles do minimapa,
minimapa, notificação, paleta de ferramentas, painéis inferiores e mapa principal."
  ;; 1. Clique em item de menu superior suspenso já aberto?
  (when (app-open-menu app)
    (let ((cx 6))
      (dolist (m (%top-menus app))
        (let* ((id (first m))
               (label (second m))
               (items (third m))
               (bw (+ (measure-text (app-res app) label 12) 18)))
          (when (eq id (app-open-menu app))
            (loop for item in items
                  for idx from 0 do
                    (when (point-in-rect-p mx my (+ cx 2) (+ +menubar-h+ 4 (* idx 24)) 206 22)
                      (%execute-menu-action app id (first item))
                      (return-from %handle-main-click))))
          (incf cx (+ bw 2)))))
    (setf (app-open-menu app) nil))

  ;; 2. Clique em item do menu suspenso de Zonas/Overlays do minimapa?
  (when (app-open-overlay-menu app)
    (let* ((items (if (eq (app-open-overlay-menu app) :zones)
                      '(:all :residential :commercial :industrial :transport)
                      '(:popden-overlay :growthrate-overlay :landvalue-overlay :crime-overlay
                        :pollute-overlay :traffic-overlay :power-overlay :fire-overlay :police-overlay)))
           (dx (if (eq (app-open-overlay-menu app) :zones) 8 86))
           (dy (+ +menubar-h+ 86)))
      (loop for st in items
            for idx from 0 do
              (when (point-in-rect-p mx my (+ dx 2) (+ dy 4 (* idx 22)) 186 20)
                (setf (app-map-state app) st
                      (app-open-overlay-menu app) nil)
                (return-from %handle-main-click))))
    (setf (app-open-overlay-menu app) nil))

  ;; 3. Clique na barra de menus superior?
  (when (< my +menubar-h+)
    (let ((cx 6))
      (dolist (m (%top-menus app))
        (let* ((id (first m))
               (bw (+ (measure-text (app-res app) (second m) 12) 18)))
          (when (point-in-rect-p mx my cx 0 bw +menubar-h+)
            (setf (app-open-menu app) (if (eq (app-open-menu app) id) nil id))
            (return-from %handle-main-click))
          (incf cx (+ bw 2)))))
    (return-from %handle-main-click))

  (let* ((rects (%layout-rects app))
         (mmr (getf rects :minimap))
         (tr (getf rects :toolbar))
         (mr (getf rects :map)))
    ;; 4. Botões Zonas / Overlays acima do minimapa
    (let ((my0 (+ +menubar-h+ 66)))
      (when (point-in-rect-p mx my 8 my0 74 20)
        (setf (app-open-overlay-menu app) :zones)
        (return-from %handle-main-click))
      (when (point-in-rect-p mx my 86 my0 82 20)
        (setf (app-open-overlay-menu app) :overlays)
        (return-from %handle-main-click)))

    ;; 5. Clique no minimapa -> centraliza a câmera e inicia arraste
    (when (point-in-rect-p mx my (ui-rect-x mmr) (ui-rect-y mmr) (ui-rect-w mmr) (ui-rect-h mmr))
      (setf (app-minimap-dragging app) t)
      (%center-map-on-tile app (truncate (- mx (ui-rect-x mmr)) 3)
                               (truncate (- my (ui-rect-y mmr)) 3))
      (return-from %handle-main-click))

    ;; 6. Botão de fechar (Dismiss) do painel de notificação
    (when (app-notification app)
      (let* ((msg-y (+ (ui-rect-y mmr) 308))
             (msg-h (max 60 (- (app-win-h app) msg-y 152 10)))
             (ny (+ msg-y msg-h 4)))
        (when (point-in-rect-p mx my (+ 8 360 -68) (+ ny 3) 64 20)
          (setf (app-notification app) nil)
          (return-from %handle-main-click))))

    ;; 7. Botões da paleta vertical de ferramentas
    (when (point-in-rect-p mx my (ui-rect-x tr) (ui-rect-y tr) (ui-rect-w tr) (ui-rect-h tr))
      (dolist (item (compute-toolbar-buttons (ui-rect-x tr) (ui-rect-y tr) (ui-rect-w tr)))
        (destructuring-bind (tool bx by bw bh) item
          (when (point-in-rect-p mx my bx by bw bh)
            (setf (app-current-tool app) tool)
            (return-from %handle-main-click))))
      (return-from %handle-main-click))

    ;; 8. Controles dos painéis inferiores de Gráficos e Avaliação
    (let ((by (getf rects :bottom-y))
          (bx (getf rects :bottom-x))
          (bw (getf rects :bottom-w)))
      (when (app-show-graphs app)
        (when (point-in-rect-p mx my (+ bx bw -76) (+ by 3) 68 20)
          (setf (app-show-graphs app) nil)
          (return-from %handle-main-click))
        (when (point-in-rect-p mx my (+ bx 10) (+ by 26) 56 22)
          (setf (app-graph-120 app) nil)
          (return-from %handle-main-click))
        (when (point-in-rect-p mx my (+ bx 70) (+ by 26) 60 22)
          (setf (app-graph-120 app) t)
          (return-from %handle-main-click))
        (loop for entry in +graph-series+
              for idx from 0 do
                (let ((sbx (+ bx 10 (* (mod idx 2) 62)))
                      (sby (+ by 54 (* (truncate idx 2) 34))))
                  (when (point-in-rect-p mx my sbx sby 58 30)
                    (let ((sk (first entry)))
                      (if (member sk (app-graph-series app))
                          (setf (app-graph-series app) (remove sk (app-graph-series app)))
                          (push sk (app-graph-series app))))
                    (return-from %handle-main-click))))
        (incf by 172))
      (when (app-show-eval app)
        (when (point-in-rect-p mx my (+ bx bw -76) (+ by 4) 68 20)
          (setf (app-show-eval app) nil)
          (return-from %handle-main-click))))

    ;; 9. Clique no mapa principal (Esquerdo = ferramenta/consulta, Meio = pan, Direito = consulta)
    (when (point-in-rect-p mx my (ui-rect-x mr) (ui-rect-y mr) (ui-rect-w mr) (ui-rect-h mr))
      (let* ((ts (app-tile-size app))
             (tx (truncate (+ (- mx (ui-rect-x mr)) (app-scroll-x app)) ts))
             (ty (truncate (+ (- my (ui-rect-y mr)) (app-scroll-y app)) ts)))
        (cond
          ((= button 2) ; Botão do meio: inicia pan da câmera
           (setf (app-panning app) t
                 (app-pan-last-x app) mx
                 (app-pan-last-y app) my))
          ((= button 3) ; Botão direito: consulta rápida de zona
           (%do-query-tool app tx ty))
          ((= button 1) ; Botão esquerdo: inicia traço transacional ou consulta
           (if (eq (app-current-tool app) :query)
               (%do-query-tool app tx ty)
               (let ((st (begin-tool-stroke (app-city app) (app-current-tool app) tx ty)))
                 (setf (app-active-stroke app) st
                       (app-active-preview app) (get-tool-preview st))))))))))

(defun %finish-tool-stroke (app)
  "Conclui (comita) o traço transacional ativo ao soltar o botão esquerdo do mouse.
Aplica as alterações na cidade via `apply-tool-stroke', dispara o efeito sonoro
e eventual mensagem de erro (`:uh-oh' ou `:insufficient-funds') e abre o diálogo
de orçamento caso ele estivesse pendente durante o arraste."
  (when (app-active-stroke app)
    (let* ((st (app-active-stroke app))
           (tool (tool-stroke-tool st))
           (res (apply-tool-stroke st)))
      (setf (app-active-stroke app) nil
            (app-active-preview app) nil)
      (case res
        (:success
         (play-city-sound (app-res app) (if (eq tool :bulldozer) :bulldoze :build)
                          (app-do-sounds app)))
        (:uh-oh
         (play-city-sound (app-res app) :uhuh (app-do-sounds app))
         (fire-city-message (app-city app) :bulldoze-first nil))
        (:insufficient-funds
         (play-city-sound (app-res app) :sorry (app-do-sounds app))
         (fire-city-message (app-city app) :insufficient-funds nil)))
      (when (app-budget-auto-pending app)
        (setf (app-budget-auto-pending app) nil)
        (%open-budget-dialog app)))))

(defun %process-event (app ev)
  "Máquina de estados de eventos SDL2: traduz cada evento bruto EV (fechamento,
redimensionamento, entrada de texto, teclado, roda do mouse, movimento e botões)
em atualizações do estado de APP e ações do motor."
  (let ((etype (event-type ev)))
    (cond
      ((= etype +sdl-event-quit+)
       (setf (app-running app) nil))
      ((= etype +sdl-event-window+)
       (let ((we (event-window-event ev)))
         (when (or (= we +sdl-windowevent-resized+) (= we +sdl-windowevent-size-changed+))
           (setf (app-win-w app) (max 800 (event-window-data1 ev))
                 (app-win-h app) (max 600 (event-window-data2 ev)))
           (%clamp-scroll app))))
      ((= etype +sdl-event-textinput+)
       (when (eq (app-modal app) :file)
         (setf (app-file-text app)
               (concatenate 'string (app-file-text app) (event-text-string ev)))))
      ((= etype +sdl-event-keydown+)
       (let ((sym (event-key-sym ev))
             (mod (event-key-mod ev)))
         (cond
           ((eq (app-modal app) :file)
            (cond
              ((= sym +sdlk-escape+) (%close-file-dialog app))
              ((= sym +sdlk-return+) (%confirm-file-dialog app))
              ((= sym +sdlk-backspace+)
               (let ((s (app-file-text app)))
                 (when (> (length s) 0)
                   (setf (app-file-text app) (subseq s 0 (1- (length s)))))))))
           ((= sym +sdlk-escape+)
            (cond
              ((app-modal app)
               (unless (and (eq (app-modal app) :new-city) (app-nc-is-startup app))
                 (setf (app-modal app) nil)))
              ((app-active-stroke app)
               (setf (app-active-stroke app) nil
                     (app-active-preview app) nil))
              ((app-open-menu app) (setf (app-open-menu app) nil))
              ((app-notification app) (setf (app-notification app) nil))))
           ((and (/= (logand mod +kmod-ctrl+) 0) (= sym (char-code #\n)))
            (%open-new-city-dialog app nil))
           ((and (/= (logand mod +kmod-ctrl+) 0) (= sym (char-code #\o)))
            (%open-file-dialog app :load))
           ((and (/= (logand mod +kmod-ctrl+) 0) (= sym (char-code #\s)))
            (%execute-menu-action app :game :save))
           ((or (= sym +sdlk-plus+) (= sym +sdlk-equals+) (= sym +sdlk-kp-plus+))
            (%do-zoom app 1))
           ((or (= sym +sdlk-minus+) (= sym +sdlk-kp-minus+))
            (%do-zoom app -1))
           ((= sym +sdlk-left+)  (decf (app-scroll-x app) 48) (%clamp-scroll app))
           ((= sym +sdlk-right+) (incf (app-scroll-x app) 48) (%clamp-scroll app))
           ((= sym +sdlk-up+)    (decf (app-scroll-y app) 48) (%clamp-scroll app))
           ((= sym +sdlk-down+)  (incf (app-scroll-y app) 48) (%clamp-scroll app)))))
      ((= etype +sdl-event-mousewheel+)
       (unless (app-modal app)
         (let ((wy (event-wheel-y ev)))
           (when (/= wy 0)
             (%do-zoom app wy (app-mouse-x app) (app-mouse-y app))))))
      ((= etype +sdl-event-mousemotion+)
       (let ((mx (event-motion-x ev))
             (my (event-motion-y ev)))
         (setf (app-mouse-x app) mx (app-mouse-y app) my)
         ;; Arraste de sliders no diálogo de Orçamento
         (when (and (eq (app-modal app) :budget) (app-budget-dragging-slider app))
           (let* ((dx (truncate (- (app-win-w app) 480) 2))
                  (val (/ (slider-value-from-mouse mx (+ dx 130) 140 0 100) 100.0d0))
                  (city (app-city app)))
             (ecase (app-budget-dragging-slider app)
               (:road   (setf (city-road-percent city) val))
               (:fire   (setf (city-fire-percent city) val))
               (:police (setf (city-police-percent city) val)))))
         ;; Pan da câmera do mapa com o botão do meio
         (when (app-panning app)
           (decf (app-scroll-x app) (- mx (app-pan-last-x app)))
           (decf (app-scroll-y app) (- my (app-pan-last-y app)))
           (setf (app-pan-last-x app) mx (app-pan-last-y app) my)
           (%clamp-scroll app))
         ;; Arraste contínuo da viewport sobre o minimapa
         (when (app-minimap-dragging app)
           (let ((mmr (getf (%layout-rects app) :minimap)))
             (%center-map-on-tile app (truncate (- mx (ui-rect-x mmr)) 3)
                                      (truncate (- my (ui-rect-y mmr)) 3))))
         ;; Rastreamento do tile sob o cursor e arraste transacional de ferramentas
         (unless (app-modal app)
           (let ((mr (getf (%layout-rects app) :map)))
             (if (point-in-rect-p mx my (ui-rect-x mr) (ui-rect-y mr) (ui-rect-w mr) (ui-rect-h mr))
                 (let* ((ts (app-tile-size app))
                        (tx (truncate (+ (- mx (ui-rect-x mr)) (app-scroll-x app)) ts))
                        (ty (truncate (+ (- my (ui-rect-y mr)) (app-scroll-y app)) ts)))
                   (setf (app-hover-tile-x app) tx
                         (app-hover-tile-y app) ty)
                   (when (app-active-stroke app)
                     (drag-tool-to (app-active-stroke app) tx ty)
                     (setf (app-active-preview app) (get-tool-preview (app-active-stroke app)))))
                 (setf (app-hover-tile-x app) nil
                       (app-hover-tile-y app) nil))))))
      ((= etype +sdl-event-mousebuttondown+)
       (let ((btn (event-button-button ev))
             (mx (event-button-x ev))
             (my (event-button-y ev)))
         (setf (app-mouse-x app) mx (app-mouse-y app) my)
         (if (app-modal app)
             (when (= btn 1) (%handle-modal-click app mx my))
             (%handle-main-click app btn mx my))))
      ((= etype +sdl-event-mousebuttonup+)
       (let ((btn (event-button-button ev)))
         (setf (app-budget-dragging-slider app) nil
               (app-minimap-dragging app) nil)
         (when (= btn 2) (setf (app-panning app) nil))
         (when (= btn 1) (%finish-tool-stroke app)))))))

;;; ============================================================================
;;; Temporizadores de simulação, piscamento e terremoto
;;; ============================================================================

(defun %tick-timers (app)
  "Atualiza os três temporizadores cooperativos da janela com base em `sdl-get-ticks':
1) Piscamento a cada 500 ms dos ícones de zonas sem energia;
2) Tremor de terremoto (75 ms por passo em `+shake-steps+' passos = ~3 s);
3) Avanço da simulação conforme a velocidade atual, pausando durante modais e
   adiando a abertura automática do Orçamento se houver ferramenta sendo arrastada."
  (let ((now (sdl-get-ticks))
        (city (app-city app)))
    ;; Piscamento a cada 500 ms para zonas sem energia elétrica
    (when (>= (- now (app-last-blink-ms app)) 500)
      (setf (app-blink app) (not (app-blink app))
            (app-last-blink-ms app) now))
    ;; Não avança a simulação enquanto um diálogo modal estiver aberto
    (when (app-modal app)
      (setf (app-last-sim-ms app) now)
      (return-from %tick-timers))
    ;; Animação de tremor de terremoto (75 ms por passo × 40 passos = 3 s)
    (when (> (app-shake-step app) 0)
      (when (>= (- now (app-last-shake-ms app)) 75)
        (setf (app-last-shake-ms app) now
              (app-shake-step app) (mod (1+ (app-shake-step app)) +shake-steps+)))
      (return-from %tick-timers))
    ;; Temporizador principal da velocidade de simulação
    (let* ((spd (city-sim-speed city))
           (delay (speed-animation-delay spd))
           (steps (speed-sim-steps-per-update spd)))
      (when (and (> steps 0) (>= (- now (app-last-sim-ms app)) delay))
        (setf (app-last-sim-ms app) now)
        (loop repeat steps do
          (animate city)
          (when (and (not (city-auto-budget city)) (budget-time-p city))
            (if (app-active-stroke app)
                (setf (app-budget-auto-pending app) t)
                (%open-budget-dialog app))
            (return)))))))

;;; ============================================================================
;;; Ponto de entrada público e smoke test offscreen (headless)
;;; ============================================================================

(defun run-micropolis (&key (startup-dialog t) (max-frames nil) (enable-audio t))
  "Inicia a aplicação desktop SDL2 do MicropolisCL.
Carrega bibliotecas nativas, preferências e idioma do usuário, cria janela,
renderer e recursos gráficos/áudio, gera uma cidade inicial e executa o loop
principal (~60 FPS) até fechamento ou atingir MAX-FRAMES.
Usa `unwind-protect' para garantir a liberação determinística de todos os
recursos SDL2/IMG/TTF mesmo em caso de erro."
  (ensure-sdl2-libraries-loaded)
  (load-preferences)
  (load-language (get-pref :language "pt-BR"))
  (let ((init-flags (if enable-audio
                        (logior +sdl-init-video+ +sdl-init-audio+ +sdl-init-timer+)
                        (logior +sdl-init-video+ +sdl-init-timer+))))
    (when (< (sdl-init init-flags) 0)
      (error "SDL_Init failed: ~A" (sdl-get-error))))
  (img-init +img-init-png+)
  (ttf-init)
  (let* ((win (sdl-create-window "MicropolisCL" +sdl-windowpos-centered+ +sdl-windowpos-centered+
                                 1280 820 (logior +sdl-window-shown+ +sdl-window-resizable+)))
         (ren (and win (sdl-create-renderer win)))
         (res (and ren (make-gui-resources ren :enable-audio enable-audio)))
         (ev-buf (make-sdl-event-buffer)))
    (unless (and win ren res)
      (error "Failed to initialize SDL2 window/renderer/resources: ~A" (sdl-get-error)))
    (unwind-protect
         (let* ((icon-surf (img-load (merge-pathnames "micropolism.png" (resources-dir))))
                (city (make-city))
                (app (make-instance 'app-state :window win :renderer ren :res res :city city)))
           (when icon-surf
             (sdl-set-window-icon win icon-surf)
             (sdl-free-surface icon-surf))
           (setf (app-do-sounds app) (get-pref :enable-sounds t))
           (generate-new-city city)
           (set-funds city (game-level-starting-funds 0))
           (%attach-city app city)
           (when startup-dialog
             (%open-new-city-dialog app t))
           (let ((frame 0))
             (loop while (and (app-running app)
                              (or (null max-frames) (< frame max-frames)))
                   do
                      (loop while (sdl-poll-event ev-buf) do
                        (%process-event app ev-buf))
                      (%tick-timers app)
                      (render-app app)
                      (incf frame)
                      (sdl-delay 16)))
           t)
      ;; Limpeza garantida em ordem inversa à inicialização
      (free-sdl-event-buffer ev-buf)
      (destroy-gui-resources res)
      (sdl-destroy-renderer ren)
      (sdl-destroy-window win)
      (ttf-quit)
      (img-quit)
      (sdl-quit))))

(defun run-gui-smoke-test ()
  "Exercita offscreen todas as visões e modais da GUI (compatível com SDL_VIDEODRIVER=dummy).
Usa renderer por software, gera uma cidade determinística e renderiza todas as
14 camadas do minimapa, 3 níveis de zoom (8/16/32 px), painéis de Gráficos e
Avaliação, consulta de zona e todos os 4 diálogos modais, liberando os recursos
SDL2 de forma segura via `unwind-protect'."
  (ensure-sdl2-libraries-loaded)
  (load-language "pt-BR")
  (when (< (sdl-init (logior +sdl-init-video+ +sdl-init-timer+)) 0)
    (error "SDL_Init failed: ~A" (sdl-get-error)))
  (img-init +img-init-png+)
  (ttf-init)
  (let* ((win (sdl-create-window "MicropolisCL Smoke" 0 0 1280 820 +sdl-window-shown+))
         (ren (and win (sdl-create-renderer win +sdl-renderer-software+)))
         (res (and ren (make-gui-resources ren :enable-audio nil))))
    (unwind-protect
         (let* ((city (make-city :prng (make-java-random 42)))
                (app (make-instance 'app-state :window win :renderer ren :res res :city city)))
           (generate-some-city city 12345)
           (set-funds city 20000)
           (%attach-city app city)
           ;; Exercita todas as 14 camadas/overlays, 3 níveis de zoom, painéis e os 4 modais
           (dolist (ms +map-states+)
             (setf (app-map-state app) ms)
             (render-app app))
           (dolist (sz '(8 16 32))
             (setf (app-tile-size app) sz)
             (render-app app))
           (setf (app-show-graphs app) t
                 (app-show-eval app) t)
           (%do-query-tool app 60 50)
           (render-app app)
           (%open-new-city-dialog app nil) (render-app app)
           (%open-budget-dialog app)       (render-app app)
           (%open-file-dialog app :load)   (render-app app) (%close-file-dialog app)
           (setf (app-modal app) :about)   (render-app app)
           t)
      ;; Limpeza garantida dos subsistemas SDL2/IMG/TTF
      (destroy-gui-resources res)
      (sdl-destroy-renderer ren)
      (sdl-destroy-window win)
      (ttf-quit)
      (img-quit)
      (sdl-quit))))
