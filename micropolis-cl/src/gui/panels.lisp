;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Painéis da HUD e Diálogos Modais do MicropolisCL
;;;; ==========================================================================
;;;;
;;;; Este arquivo reúne todas as rotinas de renderização em modo imediato dos
;;;; painéis acoplados (HUD) e dos diálogos modais centrais, espelhando os
;;;; equivalentes Java Swing do MicropolisJ:
;;;;
;;;; Painéis da HUD:
;;;; - `draw-demand-indicator` (`demand`): barras verticais das válvulas de
;;;;   demanda Residencial (verde), Comercial (azul) e Industrial (amarelo).
;;;; - `draw-status-box` (`status`): caixa com data simulada, fundos e população.
;;;; - `draw-toolbar` / `compute-toolbar-buttons` (`toolbar`): paleta vertical
;;;;   com as 16 ferramentas de construção/inspeção agrupadas em 7 linhas,
;;;;   exibindo nome traduzido, custo e ícone selecionado/normal.
;;;; - `draw-messages-pane` (`messages`): log rolável das notícias e alertas
;;;;   recentes da cidade com recorte (clipping) e quebra automática de linhas.
;;;; - `draw-notification-pane` (`notification` / inspeção Query): banner
;;;;   colorido com botão de dispensa, mini-recorte do mapa centralizado na
;;;;   coordenada do evento (quando disponível) e tabela `ZoneStatus` ou corpo
;;;;   textual.
;;;; - `draw-graphs-pane` (`graphs`): gráficos históricos nas escalas de 10 e
;;;;   120 anos com 6 séries alternáveis (R, C, I, Dinheiro, Crime, Poluição),
;;;;   normalização vertical dinâmica (>= 256) e ordenação cronológica da
;;;;   esquerda (mais antigo, índice 119) para a direita (mais recente, índice 0).
;;;; - `draw-evaluation-pane` (`evaluation`): avaliação anual do prefeito em duas
;;;;   colunas (opinião pública + 4 piores problemas à esquerda; população,
;;;;   migração líquida, valor avaliado, categoria, dificuldade e pontuação à
;;;;   direita).
;;;;
;;;; Diálogos Modais (desenhados sobre um fundo semitransparente escurecido):
;;;; - `draw-budget-dialog` (`budget`): ajuste de alíquota de imposto (-/+),
;;;;   sliders de financiamento de Transporte, Bombeiros e Polícia, resumo de
;;;;   balanço financeiro e checkboxes de Auto-Orçamento e Pausa.
;;;; - `draw-new-city-dialog` (`new-city`): tela de boas-vindas com prévia 3x3
;;;;   do terreno gerado, seleção de dificuldade (3 níveis e capital inicial) e
;;;;   navegação entre mapas anteriores/próximos.
;;;; - `draw-file-dialog` (`file`): seletor modal de abertura e salvamento de
;;;;   cidades `.cty` com listagem do diretório corrente e campo editável.
;;;; - `draw-about-dialog` (`about`): créditos, direitos autorais e termos GPLv3.
;;;;
;;;; Padrão de projeto em Common Lisp:
;;;; - As funções de diálogo retornam múltiplos valores `(values dx dy dw dh)`
;;;;   com a geometria centralizada do modal, permitindo que `main-window.lisp`
;;;;   calcule hitboxes de clique coerentes com o layout desenhado.

(in-package #:micropolis-cl.gui)

;;; ============================================================================
;;; Indicador de Demanda R/C/I (equivalente a `DemandIndicator.java`)
;;; ============================================================================

(defun draw-demand-indicator (res city x y)
  "Desenha o indicador de demanda Residencial (verde), Comercial (azul) e Industrial (amarelo)
em (X, Y), escalando cada válvula para barras verticais entre -16 e +16 pixels."
  (let* ((ren (res-renderer res))
         (bg (res-icon-texture res "demandg.png")))
    (if bg
        (sdl-render-copy-full ren (cached-tex-texture bg) x y (cached-tex-w bg) (cached-tex-h bg))
        (draw-bevel-box ren x y 40 48 :bg-r 220 :bg-g 220 :bg-b 220 :sunken t))
    (flet ((draw-bar (left-off valve r g b)
             (let* ((len (max -16 (min 16 (truncate valve 100))))
                    (bx (+ x left-off))
                    (by (if (>= len 0) (- (+ y 19) len) (+ y 28)))
                    (bh (abs len)))
               (when (> bh 0)
                 (sdl-set-render-draw-color ren r g b 255)
                 (sdl-render-fill-rect ren bx by 6 bh)
                 (sdl-set-render-draw-color ren 0 0 0 255)
                 (sdl-render-draw-rect ren bx by 6 bh)))))
      (draw-bar 8  (city-res-valve city) 0 200 0)
      (draw-bar 17 (city-com-valve city) 0 90 255)
      (draw-bar 26 (city-ind-valve city) 240 220 0))))

;;; ============================================================================
;;; Caixa de Status (Data / Fundos / População)
;;; ============================================================================

(defun draw-status-box (res city x y w h)
  "Desenha o painel de status em (X, Y, W, H) com a data atual da simulação,
o saldo disponível formatado em dólares e a população total da cidade."
  (let ((ren (res-renderer res)))
    (draw-bevel-box ren x y w h :bg-r 44 :bg-g 48 :bg-b 56 :sunken t)
    (draw-text res (gui-str "main.date_label") (+ x 8) (+ y 6) :size 12 :r 170 :g 180 :b 195)
    (draw-text res (format-game-date (city-time city)) (+ x w -8) (+ y 6)
               :size 12 :r 255 :g 245 :b 190 :align :right)
    (draw-text res (gui-str "main.funds_label") (+ x 8) (+ y 24) :size 12 :r 170 :g 180 :b 195)
    (draw-text res (format-funds (city-budget-total-funds (city-budget city))) (+ x w -8) (+ y 24)
               :size 12 :r 130 :g 240 :b 150 :align :right)
    (draw-text res (gui-str "main.population_label") (+ x 8) (+ y 42) :size 12 :r 170 :g 180 :b 195)
    (draw-text res (format-integer-with-commas (city-population city)) (+ x w -8) (+ y 42)
               :size 12 :r 230 :g 235 :b 245 :align :right)))

;;; ============================================================================
;;; Paleta de Ferramentas (16 ferramentas agrupadas como em `MainWindow.makeToolbar`)
;;; ============================================================================

(defparameter +tool-rows+
  '((:bulldozer :wire :park)
    (:roads :rail)
    (:residential :commercial :industrial)
    (:fire :query :police)
    (:powerplant :nuclear)
    (:stadium :seaport)
    (:airport))
  "Disposição em 7 linhas das 16 ferramentas da barra lateral, fiel ao agrupamento do MicropolisJ.")

(defun %tool-icon-name (tool selected-p)
  "Resolve o nome do arquivo PNG do ícone de TOOL (normal ou selecionado) a partir de `GuiStrings`."
  (let* ((ename (keyword->java-enum-name tool))
         (key (format nil "tool.~A.~A" ename (if selected-p "selected_icon" "icon")))
         (val (gui-str key nil)))
    (when val (string-left-trim '(#\/) val))))

(defun compute-toolbar-buttons (tx ty tw)
  "Calcula e retorna a lista de hitboxes `(tool x y w h)` centralizadas por linha para a paleta
vertical de ferramentas posicionada em (TX, TY) com largura TW."
  (let ((res nil)
        (cy (+ ty 46)))
    (dolist (row +tool-rows+)
      (let* ((n (length row))
             (btn-w (min 40 (truncate (- tw 12 (* (1- n) 4)) n)))
             (btn-h 36)
             (row-w (+ (* n btn-w) (* (1- n) 4)))
             (start-x (+ tx (truncate (- tw row-w) 2))))
        (loop for tool in row
              for idx from 0 do
                (push (list tool (+ start-x (* idx (+ btn-w 4))) cy btn-w btn-h) res))
        (incf cy (+ btn-h 6))))
    (nreverse res)))

(defun draw-toolbar (res x y w h current-tool mouse-x mouse-y)
  "Desenha a paleta de ferramentas em (X, Y, W, H): cabeçalho com nome/custo da ferramenta
CURRENT-TOOL e os 16 botões com ícones (com destaque de seleção e hover para MOUSE-X/MOUSE-Y)."
  (let ((ren (res-renderer res)))
    (draw-bevel-box ren x y w h :bg-r 48 :bg-g 52 :bg-b 60)
    ;; Cabeçalho: nome localizado e custo da ferramenta selecionada
    (let* ((ename (keyword->java-enum-name current-tool))
           (tname (gui-str (format nil "tool.~A.name" ename) ename))
           (tcost (tool-cost current-tool)))
      (draw-text res tname (+ x (truncate w 2)) (+ y 6)
                 :size 12 :r 250 :g 250 :b 255 :align :center :max-w (- w 8))
      (draw-text res (if (> tcost 0) (format-funds tcost) " ") (+ x (truncate w 2)) (+ y 22)
                 :size 11 :r 140 :g 235 :b 160 :align :center))
    ;; Grade dos 16 botões de ferramenta
    (dolist (item (compute-toolbar-buttons x y w))
      (destructuring-bind (tool bx by bw bh) item
        (let* ((sel (eq tool current-tool))
               (hov (point-in-rect-p mouse-x mouse-y bx by bw bh))
               (iname (%tool-icon-name tool sel))
               (tex (and iname (res-icon-texture res iname))))
          (draw-bevel-box ren bx by bw bh
                          :bg-r (cond (sel 70) (hov 78) (t 58))
                          :bg-g (cond (sel 115) (hov 84) (t 62))
                          :bg-b (cond (sel 175) (hov 96) (t 70))
                          :sunken sel)
          (if tex
              (let* ((iw (min (- bw 4) (cached-tex-w tex)))
                     (ih (min (- bh 4) (cached-tex-h tex)))
                     (ix (+ bx (truncate (- bw iw) 2)))
                     (iy (+ by (truncate (- bh ih) 2))))
                (sdl-render-copy-full ren (cached-tex-texture tex) ix iy iw ih))
              (draw-text res (subseq (symbol-name tool) 0 (min 3 (length (symbol-name tool))))
                         (+ bx (truncate bw 2)) (+ by 10) :size 11 :align :center)))))))

;;; ============================================================================
;;; Painel de Log de Mensagens (equivalente a `MessagesPane.java`)
;;; ============================================================================

(defun draw-messages-pane (res x y w h messages)
  "Desenha o painel de mensagens recentes da cidade em (X, Y, W, H), exibindo até as
14 entradas mais novas de MESSAGES com quebra automática de linhas e clipping."
  (let ((ren (res-renderer res)))
    (draw-bevel-box ren x y w h :bg-r 30 :bg-g 34 :bg-b 40 :sunken t)
    (sdl-render-set-clip-rect ren (+ x 4) (+ y 4) (- w 8) (- h 8))
    (let ((cy (+ y 6)))
      (dolist (msg (subseq messages 0 (min (length messages) 14)))
        (dolist (line (wrap-text-lines res msg (- w 16) 11))
          (when (< cy (+ y h -12))
            (draw-text res line (+ x 8) cy :size 11 :r 215 :g 222 :b 232)
            (incf cy 15)))
        (incf cy 2)))
    (sdl-render-clear-clip-rect ren)))

;;; ============================================================================
;;; Painel de Notificação / Inspeção de Zona (equivalente a `NotificationPane.java`)
;;; ============================================================================

(defun draw-notification-pane (res city x y w h notif mouse-x mouse-y)
  "Desenha o painel de notificação ou inspeção Query representado pela plist NOTIF
(`:title`, `:color`, `:loc`, `:body`, `:zone-status`) em (X, Y, W, H).
Quando `:loc` está presente, inclui uma mini-janela do mapa centrada na coordenada.
Retorna o `ui-rect` do botão Dispensar (ou NIL se NOTIF for NIL)."
  (when (null notif) (return-from draw-notification-pane nil))
  (let* ((ren (res-renderer res))
         (title (getf notif :title ""))
         (color (or (getf notif :color) '(255 165 0 255)))
         (loc (getf notif :loc))
         (body (getf notif :body))
         (zs (getf notif :zone-status))
         (dismiss-x (+ x w -68))
         (dismiss-y (+ y 3)))
    (draw-bevel-box ren x y w h :bg-r 44 :bg-g 48 :bg-b 56)
    ;; Barra de cabeçalho colorida + botão Dispensar
    (sdl-set-render-draw-color ren (first color) (second color) (third color) 255)
    (sdl-render-fill-rect ren (+ x 2) (+ y 2) (- w 4) 22)
    (draw-text res title (+ x 8) (+ y 6) :size 12 :r 15 :g 15 :b 20 :max-w (- w 82))
    (draw-button res dismiss-x dismiss-y 64 20 (gui-str "notification.dismiss" "Dismiss")
                 :hovered (point-in-rect-p mouse-x mouse-y dismiss-x dismiss-y 64 20)
                 :size 11)
    ;; Mini-recorte do mapa à esquerda quando há coordenada associada ao evento/inspeção
    (let ((text-x (+ x 8)))
      (when loc
        (let* ((px (+ x 6))
               (py (+ y 28))
               (pw 120)
               (ph (- h 34))
               (sx (max 0 (- (* (city-location-x loc) 16) (truncate pw 2))))
               (sy (max 0 (- (* (city-location-y loc) 16) (truncate ph 2)))))
          (draw-main-map res city px py pw ph sx sy 16 :blink-unpowered nil)
          (sdl-set-render-draw-color ren 255 255 0 255)
          (sdl-render-draw-rect ren px py pw ph)
          (setf text-x (+ px pw 8))))
      ;; Conteúdo: tabela estruturada de `ZoneStatus` (Query) ou corpo textual com quebra de linha
      (let ((cy (+ y 30))
            (tw (- (+ x w) text-x 6)))
        (if zs
            (dolist (row (list
                          (cons (gui-str "notification.zone_lbl" "Zone:")
                                (status-str (format nil "zone.~D" (zone-status-building zs)) "-"))
                          (cons (gui-str "notification.density_lbl" "Density:")
                                (status-str (format nil "status.~D" (zone-status-pop-density zs)) "-"))
                          (cons (gui-str "notification.value_lbl" "Value:")
                                (status-str (format nil "status.~D" (zone-status-land-value zs)) "-"))
                          (cons (gui-str "notification.crime_lbl" "Crime:")
                                (status-str (format nil "status.~D" (zone-status-crime-level zs)) "-"))
                          (cons (gui-str "notification.pollution_lbl" "Pollution:")
                                (status-str (format nil "status.~D" (zone-status-pollution zs)) "-"))
                          (cons (gui-str "notification.growth_lbl" "Growth:")
                                (status-str (format nil "status.~D" (zone-status-growth-rate zs)) "-"))))
              (draw-text res (car row) text-x cy :size 11 :r 175 :g 185 :b 200)
              (draw-text res (cdr row) (+ text-x tw) cy :size 11 :r 245 :g 245 :b 250 :align :right)
              (incf cy 18))
            (dolist (line (wrap-text-lines res (or body "") tw 11))
              (when (< cy (+ y h -14))
                (draw-text res line text-x cy :size 11 :r 230 :g 235 :b 242)
                (incf cy 15))))))
    (make-ui-rect :x dismiss-x :y dismiss-y :w 64 :h 20)))

;;; ============================================================================
;;; Painel de Gráficos Históricos (equivalente a `GraphsPane.java`: 10/120 anos, 6 séries)
;;; ============================================================================

(defparameter +graph-series+
  '((:res       "graph_button.RESPOP"    "grres.png"  "grreshi.png"  (60 220 80))
    (:com       "graph_button.COMPOP"    "grcom.png"  "grcomhi.png"  (70 140 255))
    (:ind       "graph_button.INDPOP"    "grind.png"  "grindhi.png"  (245 215 50))
    (:money     "graph_button.MONEY"     "grmony.png" "grmonyhi.png" (190 120 255))
    (:crime     "graph_button.CRIME"     "grcrim.png" "grcrimhi.png" (245 75 75))
    (:pollution "graph_button.POLLUTION" "grpoll.png" "grpollhi.png" (165 130 70)))
  "Metadados das 6 séries históricas do painel de gráficos:
`(chave chave-i18n ícone-normal ícone-ativo (r g b))`.")

(defun %history-vec-for-series (hist series-key)
  "Retorna o vetor de 240 amostras (0..119 = 10 anos; 120..239 = 120 anos) de HIST para SERIES-KEY."
  (ecase series-key
    (:res (city-history-res hist))
    (:com (city-history-com hist))
    (:ind (city-history-ind hist))
    (:money (city-history-money hist))
    (:crime (city-history-crime hist))
    (:pollution (city-history-pollution hist))))

(defun draw-graphs-pane (res city x y w h range-120 active-series mouse-x mouse-y)
  "Desenha o painel de gráficos históricos em (X, Y, W, H), com alternância entre 10 e 120 anos
(RANGE-120), botões para ativar/desativar as 6 séries em ACTIVE-SERIES e plotagem normalizada."
  (let* ((ren (res-renderer res))
         (hist (city-history city))
         (offset (if range-120 120 0))
         (gx (+ x 140))
         (gy (+ y 26))
         (gw (- w 152))
         (gh (- h 38)))
    (draw-bevel-box ren x y w h :bg-r 44 :bg-g 48 :bg-b 56)
    (draw-text res (gui-str "dismiss_graph" "Graphs") (+ x 10) (+ y 5) :size 13 :r 240 :g 245 :b 255)
    ;; Botões de escala temporal (10 ANOS / 120 ANOS) e botão Fechar/Dispensar
    (draw-button res (+ x 10) (+ y 26) 56 22 (gui-str "ten_years" "10 YRS")
                 :active (not range-120)
                 :hovered (point-in-rect-p mouse-x mouse-y (+ x 10) (+ y 26) 56 22) :size 11)
    (draw-button res (+ x 70) (+ y 26) 60 22 (gui-str "onetwenty_years" "120 YRS")
                 :active range-120
                 :hovered (point-in-rect-p mouse-x mouse-y (+ x 70) (+ y 26) 60 22) :size 11)
    (draw-button res (+ x w -76) (+ y 3) 68 20 (gui-str "dismiss_graph" "Dismiss")
                 :hovered (point-in-rect-p mouse-x mouse-y (+ x w -76) (+ y 3) 68 20) :size 11)
    ;; 6 botões alternadores de séries (grade de 2 colunas x 3 linhas)
    (loop for entry in +graph-series+
          for idx from 0 do
            (let* ((sk (first entry))
                   (on (member sk active-series))
                   (icon-name (if on (fourth entry) (third entry)))
                   (tex (res-icon-texture res icon-name))
                   (bx (+ x 10 (* (mod idx 2) 62)))
                   (by (+ y 54 (* (truncate idx 2) 34))))
              (draw-bevel-box ren bx by 58 30
                              :bg-r (if on 72 48) :bg-g (if on 82 52) :bg-b (if on 96 60)
                              :sunken (not (null on)))
              (when tex
                (sdl-render-copy-full ren (cached-tex-texture tex)
                                      (+ bx (truncate (- 58 (min 52 (cached-tex-w tex))) 2))
                                      (+ by (truncate (- 30 (min 26 (cached-tex-h tex))) 2))
                                      (min 52 (cached-tex-w tex))
                                      (min 26 (cached-tex-h tex))))))
    ;; Área de plotagem afundada
    (draw-bevel-box ren gx gy gw gh :bg-r 22 :bg-g 26 :bg-b 32 :sunken t)
    ;; Calcula a escala máxima do eixo Y (>= 256) considerando apenas as séries ativas
    (let ((max-val 256))
      (dolist (entry +graph-series+)
        (when (member (first entry) active-series)
          (let ((vec (%history-vec-for-series hist (first entry))))
            (loop for i from offset below (+ offset 120) do
              (when (> (aref vec i) max-val) (setf max-val (aref vec i)))))))
      ;; Linhas verticais de grade
      (sdl-set-render-draw-color ren 48 54 64 255)
      (loop for k from 1 below 10 do
        (let ((lx (+ gx (truncate (* k gw) 10))))
          (sdl-render-draw-line ren lx gy lx (+ gy gh))))
      ;; Traçado das curvas com espessura de 2 px (índice 0 = mais recente à direita, 119 = mais antigo à esquerda)
      (dolist (entry +graph-series+)
        (let ((sk (first entry))
              (col (fifth entry)))
          (when (member sk active-series)
            (let ((vec (%history-vec-for-series hist sk)))
              (sdl-set-render-draw-color ren (first col) (second col) (third col) 255)
              (loop for i from 0 below 119 do
                (let* ((v0 (max 0 (aref vec (+ offset i))))
                       (v1 (max 0 (aref vec (+ offset i 1))))
                       (x0 (+ gx (round (* (/ (- 119 i) 119.0d0) (- gw 8))) 4))
                       (x1 (+ gx (round (* (/ (- 118 i) 119.0d0) (- gw 8))) 4))
                       (y0 (+ gy gh -4 (- (round (* (/ (float v0 1.0d0) (float max-val 1.0d0)) (- gh 8))))))
                       (y1 (+ gy gh -4 (- (round (* (/ (float v1 1.0d0) (float max-val 1.0d0)) (- gh 8)))))))
                  (sdl-render-draw-line ren x0 y0 x1 y1)
                  (sdl-render-draw-line ren x0 (1+ y0) x1 (1+ y1)))))))))))

;;; ============================================================================
;;; Painel de Avaliação da Cidade (equivalente a `EvaluationPane.java`)
;;; ============================================================================

(defun draw-evaluation-pane (res city x y w h mouse-x mouse-y)
  "Desenha o painel de avaliação anual da cidade em (X, Y, W, H): aprovação do prefeito e
os 4 maiores problemas na coluna esquerda; estatísticas demográficas, valor avaliado,
categoria, nível de jogo e pontuação geral (com variação) na coluna direita."
  (let* ((ren (res-renderer res))
         (ev (city-evaluation city))
         (mid-x (+ x (truncate w 2))))
    (draw-bevel-box ren x y w h :bg-r 44 :bg-g 48 :bg-b 56)
    (draw-text res (gui-str "ctyeval.title" "City Evaluation") (+ x 10) (+ y 6)
               :size 14 :r 245 :g 245 :b 255)
    (draw-button res (+ x w -76) (+ y 4) 68 20 (gui-str "ctyeval.dismiss" "Dismiss")
                 :hovered (point-in-rect-p mouse-x mouse-y (+ x w -76) (+ y 4) 68 20) :size 11)
    ;; Coluna esquerda: Opinião Pública e os 4 principais problemas votados
    (draw-text res (gui-str "ctyeval.public_opinion" "Public Opinion") (+ x 12) (+ y 30)
               :size 13 :r 255 :g 225 :b 120)
    (draw-text res (gui-str "ctyeval.good_job" "Is the mayor doing a good job?") (+ x 12) (+ y 50)
               :size 11 :r 200 :g 208 :b 220)
    (draw-text res (format nil "~A ~D%   ~A ~D%"
                           (gui-str "ctyeval.yes" "YES") (eval-city-yes ev)
                           (gui-str "ctyeval.no" "NO") (eval-city-no ev))
               (+ x 12) (+ y 68) :size 12 :r 135 :g 240 :b 155)
    (draw-text res (gui-str "ctyeval.worst_problems" "What are the worst problems?") (+ x 12) (+ y 92)
               :size 11 :r 200 :g 208 :b 220)
    (let ((py (+ y 110)))
      (dolist (p (eval-problem-order ev))
        (let* ((pname (city-str (format nil "problem.~A" (keyword->java-enum-name p)) (symbol-name p)))
               (votes (gethash p (eval-problem-votes ev) 0)))
          (draw-text res pname (+ x 16) py :size 11 :r 240 :g 190 :b 160)
          (draw-text res (format nil "~D%" votes) (- mid-x 18) py :size 11 :r 245 :g 245 :b 250 :align :right)
          (incf py 16))))
    ;; Linha divisória vertical entre as duas colunas
    (sdl-set-render-draw-color ren 80 86 96 255)
    (sdl-render-draw-line ren mid-x (+ y 28) mid-x (+ y h -8))
    ;; Coluna direita: Estatísticas gerais e pontuação
    (draw-text res (gui-str "ctyeval.statistics" "Statistics") (+ mid-x 12) (+ y 30)
               :size 13 :r 255 :g 225 :b 120)
    (let ((sy (+ y 52))
          (rx (+ x w -14)))
      (dolist (row (list
                    (cons (gui-str "ctyeval.population" "Population:")
                          (format-integer-with-commas (eval-city-pop ev)))
                    (cons (gui-str "ctyeval.net_migration" "Net Migration:")
                          (format-integer-with-commas (eval-delta-city-pop ev)))
                    (cons (gui-str "ctyeval.assessed_value" "Assessed Value:")
                          (format-funds (eval-city-ass-value ev)))
                    (cons (gui-str "ctyeval.category" "Category:")
                          (city-str (format nil "class.~D" (eval-city-class ev)) "VILLAGE"))
                    (cons (gui-str "ctyeval.game_level" "Game Level:")
                          (city-str (format nil "level.~D" (city-game-level city)) "Easy"))
                    (cons (gui-str "ctyeval.score" "Overall Score:")
                          (format nil "~D (~@D)" (eval-city-score ev) (eval-delta-city-score ev)))))
        (draw-text res (car row) (+ mid-x 12) sy :size 11 :r 185 :g 195 :b 210)
        (draw-text res (cdr row) rx sy :size 11 :r 242 :g 245 :b 250 :align :right)
        (incf sy 18)))))

;;; ============================================================================
;;; Diálogos Modais: BudgetDialog, NewCityDialog, FileDialog e AboutDialog
;;; ============================================================================

(defun draw-budget-dialog (res city win-w win-h paused-p mouse-x mouse-y)
  "Desenha o diálogo modal de Orçamento centralizado na janela WIN-W x WIN-H, com controle
de alíquota tributária (-/+), sliders de Transporte/Bombeiros/Polícia, balanço projetado,
checkboxes de Auto-Orçamento/Pausa e botões Redefinir/Continuar.
Retorna `(values dx dy dw dh)` com a geometria do diálogo."
  (let* ((ren (res-renderer res))
         (dw 480) (dh 380)
         (dx (truncate (- win-w dw) 2))
         (dy (truncate (- win-h dh) 2))
         (b (generate-budget city)))
    ;; Fundo semitransparente escurecido (backdrop modal)
    (sdl-set-render-draw-color ren 0 0 0 150)
    (sdl-render-fill-rect ren 0 0 win-w win-h)
    (draw-bevel-box ren dx dy dw dh :bg-r 48 :bg-g 52 :bg-b 60)
    (draw-text res (gui-str "budgetdlg.title" "Budget") (+ dx 16) (+ dy 12)
               :size 16 :r 255 :g 240 :b 160)
    ;; Seletor incremental de alíquota de imposto (- [taxa%] +) e receita estimada
    (draw-text res (gui-str "budgetdlg.tax_rate_hdr" "Tax Rate:") (+ dx 16) (+ dy 46) :size 13)
    (draw-button res (+ dx 170) (+ dy 42) 26 24 "-"
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx 170) (+ dy 42) 26 24))
    (draw-text res (format nil "~D%" (city-tax city)) (+ dx 222) (+ dy 46)
               :size 14 :r 255 :g 245 :b 180 :align :center)
    (draw-button res (+ dx 248) (+ dy 42) 26 24 "+"
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx 248) (+ dy 42) 26 24))
    (draw-text res (format nil "~A ~A" (gui-str "budgetdlg.tax_revenue" "Tax Revenue:")
                           (format-funds (budget-numbers-tax-income b)))
               (+ dx dw -16) (+ dy 46) :size 12 :r 130 :g 240 :b 150 :align :right)

    ;; Sliders de financiamento departamental: Transporte, Bombeiros e Polícia
    (flet ((draw-row (row-y label pct req funded)
             (draw-text res label (+ dx 16) (+ row-y 4) :size 12 :r 220 :g 225 :b 235)
             (draw-slider res (+ dx 130) row-y 140 22 (round (* pct 100.0d0)) 0 100)
             (draw-text res (format nil "~D%" (round (* pct 100.0d0))) (+ dx 282) (+ row-y 4)
                        :size 12 :r 240 :g 240 :b 245)
             (draw-text res (format nil "~A / ~A" (format-funds funded) (format-funds req))
                        (+ dx dw -16) (+ row-y 4) :size 12 :r 210 :g 220 :b 235 :align :right)))
      (draw-row (+ dy 84)  (gui-str "budgetdlg.road_fund" "Transportation:")
                (city-road-percent city) (budget-numbers-road-request b) (budget-numbers-road-funded b))
      (draw-row (+ dy 118) (gui-str "budgetdlg.fire_fund" "Fire:")
                (city-fire-percent city) (budget-numbers-fire-request b) (budget-numbers-fire-funded b))
      (draw-row (+ dy 152) (gui-str "budgetdlg.police_fund" "Police:")
                (city-police-percent city) (budget-numbers-police-request b) (budget-numbers-police-funded b)))

    ;; Resumo do balanço financeiro
    (sdl-set-render-draw-color ren 80 86 96 255)
    (sdl-render-draw-line ren (+ dx 16) (+ dy 190) (+ dx dw -16) (+ dy 190))
    (let ((sy (+ dy 202)))
      (dolist (row (list
                    (cons (gui-str "budgetdlg.balance" "Previous Balance:") (format-funds (budget-numbers-previous-balance b)))
                    (cons (gui-str "budgetdlg.tax_revenue" "Tax Income:") (format-funds (budget-numbers-tax-income b)))
                    (cons (gui-str "budgetdlg.operating_expenses" "Operating Expenses:") (format-funds (budget-numbers-operating-expenses b)))
                    (cons (gui-str "budgetdlg.new_balance" "Projected Balance:") (format-funds (budget-numbers-new-balance b)))))
        (draw-text res (car row) (+ dx 16) sy :size 12 :r 195 :g 205 :b 218)
        (draw-text res (cdr row) (+ dx dw -16) sy :size 12 :r 250 :g 250 :b 255 :align :right)
        (incf sy 22)))

    ;; Caixas de seleção (Auto-Orçamento e Pausar Jogo)
    (draw-checkbox res (+ dx 16) (+ dy 300) (gui-str "budgetdlg.auto_budget" "Auto-Budget")
                   (city-auto-budget city))
    (draw-checkbox res (+ dx 210) (+ dy 300) (gui-str "budgetdlg.pause_game" "Pause Game")
                   paused-p)

    ;; Botões de ação (Redefinir / Continuar)
    (draw-button res (+ dx dw -210) (+ dy dh -40) 92 28 (gui-str "budgetdlg.reset" "Reset")
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx dw -210) (+ dy dh -40) 92 28))
    (draw-button res (+ dx dw -108) (+ dy dh -40) 92 28 (gui-str "budgetdlg.continue" "Continue")
                 :accent t
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx dw -108) (+ dy dh -40) 92 28))
    (values dx dy dw dh)))

(defun draw-new-city-dialog (res preview-city win-w win-h selected-level can-prev show-cancel mouse-x mouse-y)
  "Desenha o diálogo modal de Nova Cidade / Boas-vindas com prévia 3x3 de PREVIEW-CITY,
seletor de nível de dificuldade (SELECTED-LEVEL) e botões de navegação/início/carga.
SHOW-CANCEL alterna o último botão entre Cancelar (durante partida) e Sair (na tela inicial).
Retorna `(values dx dy dw dh)`."
  (let* ((ren (res-renderer res))
         (dw 560) (dh 400)
         (dx (truncate (- win-w dw) 2))
         (dy (truncate (- win-h dh) 2)))
    (sdl-set-render-draw-color ren 0 0 0 170)
    (sdl-render-fill-rect ren 0 0 win-w win-h)
    (draw-bevel-box ren dx dy dw dh :bg-r 46 :bg-g 50 :bg-b 58)
    (draw-text res (gui-str "welcome.caption" "Welcome to MicropolisCL") (+ dx 16) (+ dy 12)
               :size 16 :r 255 :g 240 :b 160)
    ;; Prévia 3x3 do terreno gerado (360x300 px)
    (draw-bevel-box ren (+ dx 14) (+ dy 42) 364 304 :bg-r 20 :bg-g 24 :bg-b 30 :sunken t)
    (draw-overlay-map res preview-city (+ dx 16) (+ dy 44) :all)
    ;; Coluna direita: seleção de dificuldade com fundos iniciais
    (let ((rx (+ dx 392)))
      (draw-text res (gui-str "menu.difficulty" "Difficulty") rx (+ dy 48) :size 13 :r 230 :g 235 :b 245)
      (dotimes (lvl 3)
        (let ((ly (+ dy 76 (* lvl 32))))
          (draw-checkbox res rx ly
                         (format nil "~A (~A)"
                                 (city-str (format nil "level.~D" lvl) (write-to-string lvl))
                                 (format-funds (game-level-starting-funds lvl)))
                         (= lvl selected-level)))))
    ;; Barra inferior de botões de ação
    (let ((by (+ dy dh -42)))
      (draw-button res (+ dx 16)  by 100 28 (gui-str "welcome.previous_map" "Previous Map")
                   :disabled (not can-prev)
                   :hovered (point-in-rect-p mouse-x mouse-y (+ dx 16) by 100 28))
      (draw-button res (+ dx 124) by 112 28 (gui-str "welcome.play_this_map" "Play This Map")
                   :accent t
                   :hovered (point-in-rect-p mouse-x mouse-y (+ dx 124) by 112 28))
      (draw-button res (+ dx 244) by 96 28 (gui-str "welcome.next_map" "Next Map")
                   :hovered (point-in-rect-p mouse-x mouse-y (+ dx 244) by 96 28))
      (draw-button res (+ dx 348) by 96 28 (gui-str "welcome.load_city" "Load City")
                   :hovered (point-in-rect-p mouse-x mouse-y (+ dx 348) by 96 28))
      (draw-button res (+ dx 452) by 92 28
                   (if show-cancel (gui-str "welcome.cancel" "Cancel") (gui-str "welcome.quit" "Quit"))
                   :hovered (point-in-rect-p mouse-x mouse-y (+ dx 452) by 92 28)))
    (values dx dy dw dh)))

(defun draw-file-dialog (res win-w win-h mode path-text files selected-idx mouse-x mouse-y)
  "Desenha o diálogo modal de arquivo para abrir (`:load`) ou salvar (`:save`) cidades `.cty`,
exibindo até 9 arquivos encontrados em FILES, campo de texto editável PATH-TEXT com cursor `_`
e botões Cancelar / Abrir-Salvar. Retorna `(values dx dy dw dh)`."
  (let* ((ren (res-renderer res))
         (dw 520) (dh 360)
         (dx (truncate (- win-w dw) 2))
         (dy (truncate (- win-h dh) 2))
         (title (if (eq mode :save)
                    (gui-str "menu.game.save_as" "Save City As...")
                    (gui-str "menu.game.load" "Load City..."))))
    (sdl-set-render-draw-color ren 0 0 0 165)
    (sdl-render-fill-rect ren 0 0 win-w win-h)
    (draw-bevel-box ren dx dy dw dh :bg-r 46 :bg-g 50 :bg-b 58)
    (draw-text res title (+ dx 16) (+ dy 12) :size 15 :r 255 :g 240 :b 160)
    ;; Caixa de listagem de arquivos `.cty`
    (draw-bevel-box ren (+ dx 16) (+ dy 42) (- dw 32) 210 :bg-r 28 :bg-g 32 :bg-b 38 :sunken t)
    (if (null files)
        (draw-text res "(No .cty files in current directory — type a filename below)"
                   (+ dx 26) (+ dy 56) :size 12 :r 150 :g 160 :b 175)
        (loop for f in files
              for idx from 0 below 9 do
                (let ((fy (+ dy 46 (* idx 22))))
                  (when (eql idx selected-idx)
                    (sdl-set-render-draw-color ren 60 110 175 255)
                    (sdl-render-fill-rect ren (+ dx 18) fy (- dw 36) 20))
                  (draw-text res (file-namestring f) (+ dx 26) (+ fy 3) :size 12 :r 235 :g 240 :b 245))))
    ;; Campo de entrada de caminho editável
    (draw-text res "File (.cty):" (+ dx 16) (+ dy 264) :size 12 :r 190 :g 200 :b 215)
    (draw-bevel-box ren (+ dx 96) (+ dy 260) (- dw 112) 26 :bg-r 22 :bg-g 26 :bg-b 32 :sunken t)
    (draw-text res (concatenate 'string path-text "_") (+ dx 102) (+ dy 266)
               :size 12 :r 255 :g 255 :b 255 :max-w (- dw 124))
    ;; Botões de confirmação e cancelamento
    (draw-button res (+ dx dw -204) (+ dy dh -42) 90 28 (gui-str "welcome.cancel" "Cancel")
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx dw -204) (+ dy dh -42) 90 28))
    (draw-button res (+ dx dw -106) (+ dy dh -42) 90 28 (if (eq mode :save) "Save" "Open")
                 :accent t
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx dw -106) (+ dy dh -42) 90 28))
    (values dx dy dw dh)))

(defun draw-about-dialog (res win-w win-h mouse-x mouse-y)
  "Desenha o diálogo modal Sobre o MicropolisCL com informações de port, autoria, licença GPLv3
e aviso de marca registrada. Retorna `(values dx dy dw dh)`."
  (let* ((ren (res-renderer res))
         (dw 460) (dh 240)
         (dx (truncate (- win-w dw) 2))
         (dy (truncate (- win-h dh) 2)))
    (sdl-set-render-draw-color ren 0 0 0 165)
    (sdl-render-fill-rect ren 0 0 win-w win-h)
    (draw-bevel-box ren dx dy dw dh :bg-r 46 :bg-g 50 :bg-b 58)
    (draw-text res "MicropolisCL — Common Lisp (SBCL + SDL2)" (+ dx 16) (+ dy 14)
               :size 15 :r 255 :g 240 :b 160)
    (let ((cy (+ dy 46)))
      (dolist (line (list
                     "Derived Common Lisp port of MicropolisJ 1.7."
                     "Copyright (C) 2013 Jason Long (MicropolisJ)"
                     "Portions Copyright (C) 1989-2007 Electronic Arts Inc."
                     "Licensed under the GNU GPLv3 with Section 7 additional terms."
                     "No rights to the SimCity trademark are granted."))
        (draw-text res line (+ dx 16) cy :size 12 :r 225 :g 230 :b 240)
        (incf cy 22)))
    (draw-button res (+ dx dw -106) (+ dy dh -40) 90 26 "OK"
                 :accent t
                 :hovered (point-in-rect-p mouse-x mouse-y (+ dx dw -106) (+ dy dh -40) 90 26))
    (values dx dy dw dh)))
