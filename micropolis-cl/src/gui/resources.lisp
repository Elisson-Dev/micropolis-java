;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Gerenciador de Recursos da GUI — Padrão Flyweight / Cache e Pool de Áudio
;;;; ==========================================================================
;;;;
;;;; Este módulo centraliza o carregamento, cache e ciclo de vida de todos os
;;;; recursos nativos da SDL2 usados pela interface gráfica através da classe
;;;; CLOS `gui-resources`.
;;;;
;;;; Conceitos-chave de arquitetura / Common Lisp / SDL2 neste arquivo:
;;;;
;;;; 1. Padrão Flyweight / Cache (`gui-resources`):
;;;;    - Texturas gráficas (`SDL_Texture`), fontes TrueType (`TTF_Font`) e
;;;;      efeitos sonoros (`Mix_Chunk`) são recursos pesados alocados fora do
;;;;      heap gerenciado do Lisp. Em vez de recarregar imagens a cada quadro,
;;;;      `gui-resources` carrega uma única instância compartilhada de cada
;;;;      atlas de tiles (3x3, 8x8, 16x16, 32x32), frame de sprite, ícone de UI,
;;;;      tamanho de fonte (11..18 pt) e som WAV, indexando-os em hash tables.
;;;;    - Cada textura é encapsulada na estrutura leve `cached-tex`, guardando
;;;;      o ponteiro SAP e suas dimensões pré-consultadas `(w, h)` para evitar
;;;;      chamadas FFI repetidas a `SDL_QueryTexture` durante o render loop.
;;;;
;;;; 2. Gerenciamento determinístico de memória nativa:
;;;;    - Ao converter uma `SDL_Surface` (RAM) em `SDL_Texture` (GPU/renderer),
;;;;      `%load-texture-file` e `%get-text-tex` usam `unwind-protect` para
;;;;      liberar a superfície intermediária imediatamente, mesmo em caso de
;;;;      exceção.
;;;;    - `destroy-gui-resources` percorre todas as tabelas hash e invoca
;;;;      explicitamente `sdl-destroy-texture`, `ttf-close-font`,
;;;;      `mix-free-chunk` e `mix-close-audio`, garantindo encerramento limpo
;;;;      sem vazamentos de memória C/GPU.
;;;;
;;;; 3. Cache de texturas de texto com política de evicção em 800 entradas:
;;;;    - Renderizar glifos TrueType via `TTF_RenderUTF8_Blended` em todo quadro
;;;;      seria custoso. `%get-text-tex` armazena texturas rasterizadas pela
;;;;      chave composta `(list text ptsize r g b)`.
;;;;    - Como a HUD exibe strings dinâmicas (datas, população, saldos), o cache
;;;;      cresceria indefinidamente; ao ultrapassar 800 entradas, todas as
;;;;      texturas em cache são destruídas na GPU e a tabela é limpa (`clrhash`),
;;;;      recriando sob demanda apenas os textos realmente visíveis no quadro.

(in-package #:micropolis-cl.gui)

(defstruct cached-tex
  "Par imutável em cache contendo uma `SDL_Texture` (SAP) e suas dimensões em pixels (`w`, `h`)."
  texture
  (w 0 :type fixnum)
  (h 0 :type fixnum))

(defclass gui-resources ()
  ((renderer :initarg :renderer :reader res-renderer)
   (tile-atlases :initform (make-hash-table :test #'eql) :accessor res-tile-atlases)
   (sprite-textures :initform (make-hash-table :test #'equal) :accessor res-sprite-textures)
   (icon-textures :initform (make-hash-table :test #'equal) :accessor res-icon-textures)
   (fonts :initform (make-hash-table :test #'eql) :accessor res-fonts)
   (text-cache :initform (make-hash-table :test #'equal) :accessor res-text-cache)
   (sound-chunks :initform (make-hash-table :test #'eq) :accessor res-sound-chunks)
   (audio-ready :initform nil :accessor res-audio-ready))
  (:documentation "Repositório Flyweight/Cache que detém todos os recursos SDL2 da sessão gráfica:
atlas de tiles por resolução, frames de sprites, ícones de UI, fontes TrueType,
cache limitado de texturas de texto e pool de efeitos sonoros WAV."))

(defun %load-texture-file (ren path)
  "Carrega a imagem em PATH como `SDL_Texture` com blending alfa no renderizador REN,
retornando um `cached-tex` ou NIL se o arquivo não existir ou falhar.
A `SDL_Surface` temporária é sempre liberada em `unwind-protect`."
  (when (probe-file path)
    (let ((surf (img-load path)))
      (when surf
        (unwind-protect
             (let ((tex (sdl-create-texture-from-surface ren surf)))
               (when tex
                 (sdl-set-texture-blend-mode tex +sdl-blendmode-blend+)
                 (multiple-value-bind (w h) (sdl-query-texture tex)
                   (make-cached-tex :texture tex :w w :h h))))
          (sdl-free-surface surf))))))

(defun make-gui-resources (renderer &key (enable-audio t))
  "Constrói e pré-carrega um objeto `gui-resources` vinculado a RENDERER:
1. Garante que os atlas de tiles (`sm`, `8x8`, `16x16`, `32x32`) existam e os carrega.
2. Abre a fonte TrueType padrão nos tamanhos 11, 12, 13, 14, 16 e 18 pt.
3. Carrega todos os frames de sprites (`obj<id>-<frame>.png`) declarados em `+sprite-kinds+`.
4. Pré-carrega os demais PNGs de `resources/` como ícones de UI (`ic*`, `gr*`, `demandg`, etc.).
5. Se ENABLE-AUDIO for verdadeiro, inicializa o SDL2_mixer (16 canais) e carrega os 14 WAVs."
  (ensure-tile-atlases-built)
  (let ((res (make-instance 'gui-resources :renderer renderer))
        (atlas-dir (built-tiles-dir))
        (rdir (resources-dir))
        (font-path (default-font-path)))
    ;; Carrega os atlas verticais de tiles nas resoluções 3, 8, 16 e 32 pixels
    (dolist (pair '((3 . "sm/tiles.png")
                    (8 . "8x8/tiles.png")
                    (16 . "16x16/tiles.png")
                    (32 . "32x32/tiles.png")))
      (let ((ct (%load-texture-file renderer (merge-pathnames (cdr pair) atlas-dir))))
        (when ct
          (setf (gethash (car pair) (res-tile-atlases res)) ct))))
    ;; Carrega as fontes TrueType nos tamanhos usados pelos painéis e diálogos
    (dolist (sz '(11 12 13 14 16 18))
      (let ((f (ttf-open-font font-path sz)))
        (when f (setf (gethash sz (res-fonts res)) f))))
    ;; Carrega todos os quadros de animação dos sprites dinâmicos (`obj<id>-<frame>.png`)
    (dolist (entry +sprite-kinds+)
      (let* ((kind (car entry))
             (obj-id (cadr entry))
             (nframes (cddr entry)))
        (dotimes (i nframes)
          (let* ((fname (format nil "obj~D-~D.png" obj-id i))
                 (ct (%load-texture-file renderer (merge-pathnames fname rdir))))
            (when ct
              (setf (gethash (cons kind i) (res-sprite-textures res)) ct))))))
    ;; Pré-carrega ícones da interface (`ic*`, `gr*`, `demandg`, `legend*`, `micropolism`)
    (dolist (p (directory (merge-pathnames "*.png" rdir)))
      (let* ((name (file-namestring p)))
        (unless (uiop:string-prefix-p "obj" name)
          (let ((ct (%load-texture-file renderer p)))
            (when ct
              (setf (gethash name (res-icon-textures res)) ct))))))
    ;; Inicializa o mixer de áudio e pré-carrega todos os 14 efeitos sonoros WAV
    (when enable-audio
      (when (= 0 (mix-open-audio))
        (mix-allocate-channels 16)
        (setf (res-audio-ready res) t)
        (let ((sdir (merge-pathnames "sounds/" rdir)))
          (dolist (entry +sounds+)
            (let ((snd (car entry))
                  (wname (cdr entry)))
              (when wname
                (let* ((p (merge-pathnames (format nil "~A.wav" wname) sdir))
                       (ch (and (probe-file p) (mix-load-wav p))))
                  (when ch
                    (setf (gethash snd (res-sound-chunks res)) ch)))))))))
    res))

(defun destroy-gui-resources (res)
  "Libera explicitamente todas as texturas, fontes TTF, chunks WAV e o dispositivo de áudio
associados a RES. Deve ser chamada antes de destruir o renderizador SDL2."
  (when res
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-tile-atlases res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-sprite-textures res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-icon-textures res))
    (maphash (lambda (k v) (declare (ignore k)) (sdl-destroy-texture (cached-tex-texture v)))
             (res-text-cache res))
    (maphash (lambda (k v) (declare (ignore k)) (ttf-close-font v))
             (res-fonts res))
    (maphash (lambda (k v) (declare (ignore k)) (mix-free-chunk v))
             (res-sound-chunks res))
    (when (res-audio-ready res)
      (mix-close-audio)
      (setf (res-audio-ready res) nil))))

(defun res-tile-atlas (res tile-size)
  "Retorna o `cached-tex` do atlas vertical de tiles para TILE-SIZE (3, 8, 16 ou 32), ou NIL."
  (gethash tile-size (res-tile-atlases res)))

(defun res-sprite-texture (res kind frame-index-0)
  "Retorna o `cached-tex` correspondente ao tipo de sprite KIND e índice de quadro base-0 FRAME-INDEX-0."
  (gethash (cons kind frame-index-0) (res-sprite-textures res)))

(defun res-icon-texture (res filename)
  "Retorna o `cached-tex` de um ícone da UI identificado por FILENAME (removendo `/` inicial se houver)."
  (let ((clean (string-left-trim '(#\/) filename)))
    (gethash clean (res-icon-textures res))))

(defun res-font (res &optional (ptsize 13))
  "Retorna a `TTF_Font` pré-carregada para PTSIZE, com fallback para 13 pt se o tamanho não estiver no cache."
  (or (gethash ptsize (res-fonts res))
      (gethash 13 (res-fonts res))))

(defun play-city-sound (res sound &optional (enabled t))
  "Reproduz o efeito sonoro SOUND (keyword de `+sounds+`) em um canal livre caso ENABLED e áudio estejam ativos."
  (when (and enabled (res-audio-ready res))
    (let ((ch (gethash sound (res-sound-chunks res))))
      (when ch
        (mix-play-channel ch -1 0)))))

(defun %get-text-tex (res text ptsize r g b)
  "Obtém ou rasteriza sob demanda a `cached-tex` para TEXT no tamanho PTSIZE e cor RGB.
Quando o cache ultrapassa 800 entradas, realiza evicção total destruindo todas as texturas
anteriores na GPU e limpando a tabela para impedir crescimento ilimitado de memória."
  (when (or (null text) (zerop (length text)))
    (return-from %get-text-tex nil))
  (let* ((key (list text ptsize r g b))
         (cache (res-text-cache res)))
    (or (gethash key cache)
        (progn
          ;; Evita crescimento ilimitado do cache de texturas de texto (> 800 entradas)
          (when (> (hash-table-count cache) 800)
            (maphash (lambda (k v) (declare (ignore k))
                       (sdl-destroy-texture (cached-tex-texture v)))
                     cache)
            (clrhash cache))
          (let* ((font (res-font res ptsize))
                 (surf (and font (ttf-render-utf8-blended font text r g b 255))))
            (when surf
              (unwind-protect
                   (let ((tex (sdl-create-texture-from-surface (res-renderer res) surf)))
                     (when tex
                       (sdl-set-texture-blend-mode tex +sdl-blendmode-blend+)
                       (multiple-value-bind (w h) (sdl-query-texture tex)
                         (let ((ct (make-cached-tex :texture tex :w w :h h)))
                           (setf (gethash key cache) ct)
                           ct))))
                (sdl-free-surface surf))))))))

(defun measure-text (res text &optional (ptsize 13))
  "Mede as dimensões em pixels de TEXT no tamanho PTSIZE, retornando `(values largura altura)`.
Usa estimativa de fallback (7 px por caractere) se a fonte não estiver disponível."
  (if (or (null text) (zerop (length text)))
      (values 0 ptsize)
      (let ((font (res-font res ptsize)))
        (if font (ttf-size-utf8 font text) (values (* (length text) 7) ptsize)))))

(defun draw-text (res text x y &key (size 13) (r 230) (g 230) (b 230) (align :left) max-w)
  "Desenha TEXT na posição (X, Y) usando o cache de texturas de texto de RES.
Suporta alinhamento (`:left`, `:center`, `:right`) e recorte horizontal por `MAX-W`.
Retorna `(values largura-desenhada altura)` ou NIL para string vazia."
  (let ((ct (%get-text-tex res text size r g b)))
    (when ct
      (let* ((w (cached-tex-w ct))
             (h (cached-tex-h ct))
             (draw-w (if (and max-w (> w max-w)) max-w w))
             (dx (ecase align
                   (:left x)
                   (:center (- x (truncate draw-w 2)))
                   (:right (- x draw-w)))))
        (sdl-render-copy (res-renderer res) (cached-tex-texture ct)
                         0 0 draw-w h dx y draw-w h)
        (values draw-w h)))))
