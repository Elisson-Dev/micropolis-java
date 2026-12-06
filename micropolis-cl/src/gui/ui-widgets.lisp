;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Widgets de Interface em Modo Imediato (Immediate-Mode UI) sobre SDL2
;;;; ==========================================================================
;;;;
;;;; Em vez de manter uma árvore pesada de componentes retidos (como Swing ou
;;;; GTK), o MicropolisCL desenha sua interface em modo imediato: a cada quadro,
;;;; funções puramente imperativas pintam caixas, botões, checkboxes e sliders
;;;; diretamente a partir do estado atual da aplicação, enquanto o controlador
;;;; realiza testes de colisão geométrica (`point-in-rect-p`) com o cursor.
;;;;
;;;; Recursos implementados neste arquivo:
;;;;
;;;; 1. Geometria e hit-testing (`ui-rect`, `point-in-rect-p`):
;;;;    - Retângulo de tela leve com campos `fixnum` e teste semiaberto
;;;;      `[x, x+w) x [y, y+h)` para evitar sobreposição de bordas entre controles.
;;;;
;;;; 2. Bordas chanfradas 3D (`draw-bevel-box`):
;;;;    - Simula relevo clássico de interfaces desktop desenhando linhas claras
;;;;      nas arestas superior/esquerda e escuras nas arestas inferior/direita;
;;;;      quando `:sunken t`, inverte luz e sombra para criar efeito rebaixado.
;;;;
;;;; 3. Controles interativos (`draw-button`, `draw-checkbox`, `draw-slider`
;;;;    e `slider-value-from-mouse`):
;;;;    - Botões com estados visuais (`:hovered`, `:active`, `:disabled`,
;;;;      `:accent`), caixas de marcação e barras deslizantes com conversão
;;;;      bidirecional entre valor numérico e posição horizontal do mouse.
;;;;
;;;; 4. Tratamento de texto rico e quebra de linhas (`strip-html-tags`,
;;;;    `wrap-text-lines`):
;;;;    - Os arquivos `GuiStrings.properties` herdados do Java Swing contêm
;;;;      marcação simples (`<html>`, `<p>`, `</p>`, `<br>`). `strip-html-tags`
;;;;      remove essas tags preservando quebras de parágrafo, e `wrap-text-lines`
;;;;      divide o texto palavra por palavra respeitando a largura real em pixels
;;;;      calculada via `measure-text` (`TTF_SizeUTF8`).

(in-package #:micropolis-cl.gui)

(defstruct ui-rect
  "Retângulo 2D em coordenadas de tela (pixels) usado para layout e hitboxes de widgets."
  (x 0 :type fixnum)
  (y 0 :type fixnum)
  (w 0 :type fixnum)
  (h 0 :type fixnum))

(defun point-in-rect-p (px py x y w h)
  "Retorna T se o ponto (PX, PY) estiver dentro do retângulo semiaberto [X, X+W) x [Y, Y+H)."
  (and (<= x px) (< px (+ x w))
       (<= y py) (< py (+ y h))))

(defun draw-bevel-box (ren x y w h &key (bg-r 52) (bg-g 56) (bg-b 64) (bg-a 255)
                                        (sunken nil))
  "Desenha uma caixa retangular preenchida em (X, Y, W, H) com borda chanfrada 3D de 1 pixel.
Com SUNKEN = NIL a caixa aparece elevada (luz em cima/esquerda); com SUNKEN = T aparece afundada."
  (sdl-set-render-draw-color ren bg-r bg-g bg-b bg-a)
  (sdl-render-fill-rect ren x y w h)
  (let ((hi (if sunken 28 96))
        (lo (if sunken 96 24)))
    ;; Arestas superior e esquerda (realce quando elevado, sombra quando afundado)
    (sdl-set-render-draw-color ren hi hi (+ hi 6) 255)
    (sdl-render-draw-line ren x y (+ x w -1) y)
    (sdl-render-draw-line ren x y x (+ y h -1))
    ;; Arestas inferior e direita (sombra quando elevado, realce quando afundado)
    (sdl-set-render-draw-color ren lo lo (+ lo 4) 255)
    (sdl-render-draw-line ren x (+ y h -1) (+ x w -1) (+ y h -1))
    (sdl-render-draw-line ren (+ x w -1) y (+ x w -1) (+ y h -1))))

(defun draw-button (res x y w h label &key (hovered nil) (active nil) (disabled nil)
                                           (size 12) (accent nil))
  "Desenha um botão chanfrado com rótulo centralizado LABEL em (X, Y, W, H).
Ajusta a paleta de cores e o relevo conforme os estados DISABLED, ACTIVE, ACCENT e HOVERED."
  (let ((ren (res-renderer res)))
    (multiple-value-bind (r g b)
        (cond
          (disabled (values 42 44 48))
          (active   (values 58 110 175))
          (accent   (if hovered (values 64 138 92) (values 48 116 74)))
          (hovered  (values 84 92 106))
          (t        (values 64 70 80)))
      (draw-bevel-box ren x y w h :bg-r r :bg-g g :bg-b b :sunken active))
    (let ((tr (if disabled 130 242)))
      (multiple-value-bind (tw th) (measure-text res label size)
        (declare (ignore tw))
        (draw-text res label (+ x (truncate w 2)) (+ y (truncate (- h th) 2))
                   :size size :r tr :g tr :b tr :align :center :max-w (- w 8))))))

(defun draw-checkbox (res x y label checked-p &key (size 12))
  "Desenha uma caixa de seleção 14x14 px em (X, Y) seguida do rótulo LABEL.
Quando CHECKED-P é verdadeiro, preenche o interior com um marcador verde."
  (let ((ren (res-renderer res))
        (box 14))
    (draw-bevel-box ren x (+ y 1) box box :bg-r 34 :bg-g 38 :bg-b 44 :sunken t)
    (when checked-p
      (sdl-set-render-draw-color ren 90 210 120 255)
      (sdl-render-fill-rect ren (+ x 3) (+ y 4) (- box 6) (- box 6)))
    (draw-text res label (+ x box 6) y :size size :r 230 :g 230 :b 235)))

(defun draw-slider (res x y w h value min-v max-v)
  "Desenha um controle deslizante (slider) horizontal em (X, Y, W, H) representando VALUE
no intervalo [MIN-V, MAX-V], com trilha preenchida até o cursor (knob) chanfrado de 12 px."
  (let* ((ren (res-renderer res))
         (ratio (if (> max-v min-v)
                    (/ (float (- value min-v) 1.0d0) (float (- max-v min-v) 1.0d0))
                    0.0d0))
         (clamped (max 0.0d0 (min 1.0d0 ratio)))
         (track-y (+ y (truncate h 2) -2))
         (knob-x (+ x (round (* clamped (- w 12))))))
    ;; Trilha de fundo + trecho preenchido em azul + botão deslizante (knob)
    (sdl-set-render-draw-color ren 30 34 40 255)
    (sdl-render-fill-rect ren x track-y w 5)
    (sdl-set-render-draw-color ren 76 142 215 255)
    (sdl-render-fill-rect ren x track-y (+ (- knob-x x) 6) 5)
    (draw-bevel-box ren knob-x (+ y 2) 12 (- h 4) :bg-r 175 :bg-g 182 :bg-b 192)))

(defun slider-value-from-mouse (mx x w min-v max-v)
  "Converte a coordenada horizontal MX do mouse sobre um slider em [X, X+W)
para o valor inteiro correspondente (limitado a [MIN-V, MAX-V])."
  (let* ((ratio (max 0.0d0 (min 1.0d0 (/ (float (- mx x 6) 1.0d0) (float (max 1 (- w 12)) 1.0d0))))))
    (+ min-v (round (* ratio (- max-v min-v))))))

(defun strip-html-tags (str)
  "Remove tags HTML simples (`<html>`, `<p>`, `</p>`, `<br>`) dos textos de notificação e Sobre
provenientes de `GuiStrings.properties`, convertendo `<br>` e `</p>` em quebras de linha."
  (when (null str) (return-from strip-html-tags ""))
  (with-output-to-string (out)
    (let ((in-tag nil)
          (len (length str))
          (i 0))
      (loop while (< i len) do
        (let ((c (char str i)))
          (cond
            ((char= c #\<)
             (when (or (and (<= (+ i 4) len)
                            (string-equal (subseq str i (+ i 4)) "<br>"))
                       (and (<= (+ i 4) len)
                            (string-equal (subseq str i (+ i 4)) "</p>")))
               (write-char #\Newline out))
             (setf in-tag t))
            ((char= c #\>) (setf in-tag nil))
            ((not in-tag)
             (unless (or (char= c #\Tab) (char= c #\Return))
               (write-char c out)))))
        (incf i)))))

(defun wrap-text-lines (res text max-w &optional (size 12))
  "Limpa tags HTML de TEXT e quebra cada parágrafo em uma lista de linhas cuja largura
medida por `measure-text` na fonte de tamanho SIZE caiba em até MAX-W pixels."
  (let ((lines nil)
        (clean (strip-html-tags text)))
    (dolist (para (loop for start = 0 then (1+ pos)
                        for pos = (position #\Newline clean :start start)
                        collect (subseq clean start pos)
                        while pos))
      (let ((words (remove-if (lambda (s) (zerop (length s)))
                              (loop for start = 0 then (1+ pos)
                                    for pos = (position #\Space para :start start)
                                    collect (subseq para start pos)
                                    while pos)))
            (cur ""))
        (if (null words)
            (push "" lines)
            (progn
              (dolist (w words)
                (let ((cand (if (zerop (length cur)) w (concatenate 'string cur " " w))))
                  (if (<= (measure-text res cand size) max-w)
                      (setf cur cand)
                      (progn
                        (unless (zerop (length cur)) (push cur lines))
                        (setf cur w)))))
              (unless (zerop (length cur)) (push cur lines))))))
    (nreverse lines)))
