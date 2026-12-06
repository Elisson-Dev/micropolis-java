;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Bindings FFI Zero-Dependência para SDL2 via SBCL `sb-alien`
;;;; ==========================================================================
;;;;
;;;; Este arquivo expõe a camada de interface com bibliotecas nativas em C
;;;; (SDL2, SDL2_image, SDL2_ttf e SDL2_mixer) utilizando exclusivamente a FFI
;;;; embutida do SBCL (`sb-alien` e `sb-sys`), sem depender de Quicklisp ou CFFI.
;;;;
;;;; Conceitos-chave de SBCL / Common Lisp / SDL2 presentes neste módulo:
;;;;
;;;; 1. FFI nativa com `sb-alien`:
;;;;    - `load-shared-object`: carrega dinamicamente objetos compartilhados
;;;;      (`.so`) no espaço de endereçamento do processo Lisp.
;;;;    - `define-alien-type`: declara layouts de structs C (como `SDL_Rect`)
;;;;      para alocação em pilha e acesso tipado a campos via `(slot r 'x)`.
;;;;    - `define-alien-routine`: vincula símbolos C exportados (ex.:
;;;;      `"SDL_CreateWindow"`) a funções Lisp internas prefixadas com `%`.
;;;;    - `with-alien`: aloca variáveis ou structs C temporárias na pilha
;;;;      (stack) com tempo de vida léxico, evitando alocações no heap C e
;;;;      vazamentos de memória; `(addr x)` obtém o ponteiro alienígena e
;;;;      `(alien-sap x)` extrai o `system-area-pointer` (SAP) bruto.
;;;;    - `system-area-pointer` (SAP): representa um endereço de memória nativo
;;;;      opaco (equivalente a `void*`), manipulado pelas primitivas de `sb-sys`.
;;;;
;;;; 2. Controle de tempo de avaliação (`eval-when (:load-toplevel :execute)`):
;;;;    - Garante que `ensure-sdl2-libraries-loaded` seja executado tanto ao
;;;;      carregar um arquivo compilado (`.fasl`) quanto ao avaliar/carregar o
;;;;      código-fonte diretamente, evitando chamadas prematuras em tempo de
;;;;      compilação (`:compile-toplevel`) quando apenas os stubs FFI são gerados.
;;;;
;;;; 3. Offsets verificados para a ABI Linux x86-64 (System V AMD64):
;;;;    - `SDL_Surface`: leitura direta dos campos na memória via `sb-sys` sem
;;;;      redeclarar a struct completa (`w` em +16, `h` em +20, `pitch` em +24 e
;;;;      ponteiro `pixels` em +32 bytes).
;;;;    - `SDL_Event`: união C de 56 bytes alocada em um buffer bruto de 64 bytes
;;;;      (`make-alien unsigned-char 64`); campos de tipo (+0), eventos de janela
;;;;      (+12, +16, +20), teclado (+20, +24), mouse (+16, +18, +20, +24), roda
;;;;      (+16, +20) e texto UTF-8 (+12, até 32 bytes terminados em NUL) são
;;;;      lidos diretamente nos offsets da ABI x86-64.
;;;;
;;;; 4. Conversão de ponteiro nulo (null-SAP) para `NIL`:
;;;;    - Em C, falhas retornam `NULL` (endereço 0). Os wrappers Lisp testam
;;;;      `%null-sap-p` e convertem o SAP nulo para `NIL`, permitindo uso
;;;;      idiomático em condicionais Lisp (`when`, `if`, `or`) e evitando
;;;;      dereferências inválidas ao destruir recursos.
;;;;
;;;; 5. Passagem de `SDL_Color` por valor em `TTF_RenderUTF8_Blended`:
;;;;    - Em C, `SDL_Color` é uma struct de 4 bytes `{ uint8_t r, g, b, a; }`.
;;;;      Na ABI System V AMD64 little-endian, structs de até 8 bytes são
;;;;      passadas por valor em registradores inteiros; por isso empacotamos
;;;;      `r`, `g`, `b` e `a` em um `unsigned-int` de 32 bits (`r | g<<8 | b<<16 | a<<24`).
;;;;
;;;; 6. Fallback automático para renderer por software:
;;;;    - `sdl-create-renderer` tenta primeiro um renderer acelerado com VSync
;;;;      e, se falhar (por exemplo, sem GPU disponível ou em testes headless com
;;;;      `SDL_VIDEODRIVER=dummy`), recua automaticamente para
;;;;      `+sdl-renderer-software+`.

(defpackage #:micropolis-cl.sdl2
  (:use #:cl #:sb-alien)
  (:nicknames #:mp-sdl2)
  (:documentation "Bindings FFI zero-dependência para SDL2, SDL2_image, SDL2_ttf e SDL2_mixer usando `sb-alien` do SBCL (verificados para ABI Linux x86-64).")
  (:export
   ;; Carregador de bibliotecas compartilhadas
   #:ensure-sdl2-libraries-loaded

   ;; Constantes da ABI SDL2 (flags, formatos, eventos e teclas)
   #:+sdl-init-timer+ #:+sdl-init-audio+ #:+sdl-init-video+
   #:+sdl-window-shown+ #:+sdl-window-resizable+ #:+sdl-windowpos-centered+
   #:+sdl-renderer-software+ #:+sdl-renderer-accelerated+ #:+sdl-renderer-presentvsync+
   #:+sdl-blendmode-none+ #:+sdl-blendmode-blend+
   #:+sdl-pixelformat-rgba32+ #:+img-init-png+ #:+mix-default-format+
   #:+sdl-event-quit+ #:+sdl-event-window+ #:+sdl-event-keydown+ #:+sdl-event-textinput+
   #:+sdl-event-mousemotion+ #:+sdl-event-mousebuttondown+ #:+sdl-event-mousebuttonup+
   #:+sdl-event-mousewheel+
   #:+sdl-windowevent-resized+ #:+sdl-windowevent-size-changed+ #:+sdl-windowevent-close+
   #:+sdlk-escape+ #:+sdlk-return+ #:+sdlk-backspace+ #:+sdlk-tab+
   #:+sdlk-plus+ #:+sdlk-equals+ #:+sdlk-minus+ #:+sdlk-kp-plus+ #:+sdlk-kp-minus+
   #:+sdlk-up+ #:+sdlk-down+ #:+sdlk-left+ #:+sdlk-right+
   #:+kmod-ctrl+ #:+kmod-shift+

   ;; Núcleo SDL2 (subsistemas, janelas, renderizador e texturas)
   #:sdl-init #:sdl-quit #:sdl-get-error #:sdl-get-ticks #:sdl-delay
   #:sdl-start-text-input #:sdl-stop-text-input
   #:sdl-create-window #:sdl-destroy-window #:sdl-set-window-title #:sdl-set-window-icon
   #:sdl-get-window-size
   #:sdl-create-renderer #:sdl-destroy-renderer
   #:sdl-set-render-draw-blend-mode #:sdl-set-render-draw-color
   #:sdl-render-clear #:sdl-render-present
   #:sdl-render-fill-rect #:sdl-render-draw-rect #:sdl-render-draw-line
   #:sdl-render-set-clip-rect #:sdl-render-clear-clip-rect
   #:sdl-render-copy #:sdl-render-copy-full
   #:sdl-create-texture-from-surface #:sdl-destroy-texture #:sdl-query-texture
   #:sdl-set-texture-alpha-mod #:sdl-set-texture-blend-mode

   ;; Superfícies (surfaces em RAM para manipulação de pixels e blitting)
   #:sdl-create-rgb-surface-with-format #:sdl-free-surface #:sdl-fill-rect-surface
   #:sdl-blit-scaled #:sdl-set-surface-blend-mode
   #:sdl-surface-width #:sdl-surface-height #:sdl-surface-pitch #:sdl-surface-pixels

   ;; Fila de eventos e decodificadores de campos do buffer `SDL_Event`
   #:sdl-event-buffer #:make-sdl-event-buffer #:free-sdl-event-buffer #:sdl-poll-event
   #:event-type #:event-window-event #:event-window-data1 #:event-window-data2
   #:event-key-sym #:event-key-mod #:event-text-string
   #:event-motion-x #:event-motion-y #:event-motion-state
   #:event-button-button #:event-button-x #:event-button-y #:event-button-clicks
   #:event-wheel-x #:event-wheel-y

   ;; SDL2_image (carregamento e salvamento de imagens PNG)
   #:img-init #:img-quit #:img-load #:img-save-png

   ;; SDL2_ttf (fontes TrueType e renderização de texto UTF-8)
   #:ttf-init #:ttf-quit #:ttf-open-font #:ttf-close-font
   #:ttf-size-utf8 #:ttf-render-utf8-blended

   ;; SDL2_mixer (áudio e reprodução de efeitos sonoros WAV)
   #:mix-open-audio #:mix-close-audio #:mix-allocate-channels
   #:mix-load-wav #:mix-free-chunk #:mix-play-channel #:mix-volume-chunk))

(in-package #:micropolis-cl.sdl2)

;;; ============================================================================
;;; Constantes (verificadas contra cabeçalhos SDL2 do Linux Mint 22.3 / Ubuntu Noble)
;;; ============================================================================

;; Flags de inicialização dos subsistemas em `SDL_Init`
(defconstant +sdl-init-timer+  #x0001)
(defconstant +sdl-init-audio+  #x0010)
(defconstant +sdl-init-video+  #x0020)

;; Flags de criação e posicionamento de janela em `SDL_CreateWindow`
(defconstant +sdl-window-shown+       #x0004)
(defconstant +sdl-window-resizable+   #x0020)
(defconstant +sdl-windowpos-centered+ #x2FFF0000)

;; Flags de criação do renderizador em `SDL_CreateRenderer`
(defconstant +sdl-renderer-software+    #x0001)
(defconstant +sdl-renderer-accelerated+ #x0002)
(defconstant +sdl-renderer-presentvsync+ #x0004)

;; Modos de composição alfa (blending) para desenho, superfícies e texturas
(defconstant +sdl-blendmode-none+  #x0000)
(defconstant +sdl-blendmode-blend+ #x0001)

;; Formato de pixel RGBA32 (equivale a `SDL_PIXELFORMAT_ABGR8888` em arquiteturas little-endian),
;; flag PNG do SDL2_image e formato de áudio padrão S16SYS do SDL2_mixer
(defconstant +sdl-pixelformat-rgba32+ #x16762004) ; SDL_PIXELFORMAT_ABGR8888 em little-endian
(defconstant +img-init-png+ #x0002)
(defconstant +mix-default-format+ #x8010)

;; Códigos de tipo de evento (`SDL_EventType`) retornados por `event-type`
(defconstant +sdl-event-quit+            #x100)
(defconstant +sdl-event-window+          #x200)
(defconstant +sdl-event-keydown+         #x300)
(defconstant +sdl-event-textinput+       #x303)
(defconstant +sdl-event-mousemotion+     #x400)
(defconstant +sdl-event-mousebuttondown+ #x401)
(defconstant +sdl-event-mousebuttonup+   #x402)
(defconstant +sdl-event-mousewheel+      #x403)

;; Subtipos de eventos de janela (`SDL_WindowEventID`)
(defconstant +sdl-windowevent-resized+      5)
(defconstant +sdl-windowevent-size-changed+ 6)
(defconstant +sdl-windowevent-close+        14)

;; Códigos virtuais de teclas (`SDL_Keycode` / `SDLK_*`)
(defconstant +sdlk-escape+    27)
(defconstant +sdlk-return+    13)
(defconstant +sdlk-backspace+ 8)
(defconstant +sdlk-tab+       9)
(defconstant +sdlk-plus+      43)
(defconstant +sdlk-equals+    61)
(defconstant +sdlk-minus+     45)
(defconstant +sdlk-kp-plus+   1073741911)
(defconstant +sdlk-kp-minus+  1073741910)
(defconstant +sdlk-up+        1073741906)
(defconstant +sdlk-down+      1073741905)
(defconstant +sdlk-left+      1073741904)
(defconstant +sdlk-right+     1073741903)

;; Máscaras de modificadores de teclado (`KMOD_CTRL` e `KMOD_SHIFT`)
(defconstant +kmod-ctrl+  #x00C0)
(defconstant +kmod-shift+ #x0003)

;;; ============================================================================
;;; Carregamento dinâmico de bibliotecas compartilhadas (`.so`)
;;; ============================================================================

(defvar *sdl2-libs-loaded* nil
  "Sinalizador booleano indicando se as bibliotecas nativas SDL2 já foram carregadas via `load-shared-object`.")

(defun %try-load-lib (names)
  "Tenta carregar em ordem cada nome de biblioteca compartilhada da lista NAMES via `load-shared-object`.
Retorna o primeiro nome carregado com sucesso ou sinaliza erro se nenhum estiver disponível."
  (dolist (name names)
    (handler-case
        (progn
          (load-shared-object name)
          (return-from %try-load-lib name))
      (error () nil)))
  (error "Could not load any of shared libraries: ~S" names))

(defun ensure-sdl2-libraries-loaded ()
  "Garante o carregamento idempotente das 4 bibliotecas nativas: SDL2, SDL2_image, SDL2_ttf e SDL2_mixer."
  (unless *sdl2-libs-loaded*
    (%try-load-lib '("libSDL2-2.0.so.0" "libSDL2-2.0.so" "libSDL2.so"))
    (%try-load-lib '("libSDL2_image-2.0.so.0" "libSDL2_image-2.0.so"))
    (%try-load-lib '("libSDL2_ttf-2.0.so.0" "libSDL2_ttf-2.0.so"))
    (%try-load-lib '("libSDL2_mixer-2.0.so.0" "libSDL2_mixer-2.0.so"))
    (setf *sdl2-libs-loaded* t))
  t)

;; Carrega as bibliotecas ao executar ou carregar o FASL compilado (não durante a compilação pura).
(eval-when (:load-toplevel :execute)
  (ensure-sdl2-libraries-loaded))

;;; ============================================================================
;;; Structs C (`define-alien-type`)
;;; ============================================================================

;; Espelho exato de `struct SDL_Rect { int x, y, w, h; };` (16 bytes em x86-64).
(define-alien-type sdl-rect
    (struct sdl-rect
      (x int)
      (y int)
      (w int)
      (h int)))

;;; ============================================================================
;;; Declarações de Funções Estrangeiras (`define-alien-routine`)
;;; ============================================================================

;; --- Núcleo SDL2 ---
(define-alien-routine ("SDL_Init" %sdl-init) int (flags unsigned-int))
(define-alien-routine ("SDL_Quit" %sdl-quit) void)
(define-alien-routine ("SDL_GetError" %sdl-get-error) c-string)
(define-alien-routine ("SDL_GetTicks" %sdl-get-ticks) unsigned-int)
(define-alien-routine ("SDL_Delay" %sdl-delay) void (ms unsigned-int))
(define-alien-routine ("SDL_StartTextInput" %sdl-start-text-input) void)
(define-alien-routine ("SDL_StopTextInput" %sdl-stop-text-input) void)

(define-alien-routine ("SDL_CreateWindow" %sdl-create-window) system-area-pointer
  (title c-string) (x int) (y int) (w int) (h int) (flags unsigned-int))
(define-alien-routine ("SDL_DestroyWindow" %sdl-destroy-window) void
  (win system-area-pointer))
(define-alien-routine ("SDL_SetWindowTitle" %sdl-set-window-title) void
  (win system-area-pointer) (title c-string))
(define-alien-routine ("SDL_SetWindowIcon" %sdl-set-window-icon) void
  (win system-area-pointer) (icon system-area-pointer))
(define-alien-routine ("SDL_GetWindowSize" %sdl-get-window-size) void
  (win system-area-pointer) (w (* int)) (h (* int)))

(define-alien-routine ("SDL_CreateRenderer" %sdl-create-renderer) system-area-pointer
  (win system-area-pointer) (index int) (flags unsigned-int))
(define-alien-routine ("SDL_DestroyRenderer" %sdl-destroy-renderer) void
  (ren system-area-pointer))
(define-alien-routine ("SDL_SetRenderDrawBlendMode" %sdl-set-render-draw-blend-mode) int
  (ren system-area-pointer) (mode int))
(define-alien-routine ("SDL_SetRenderDrawColor" %sdl-set-render-draw-color) int
  (ren system-area-pointer) (r unsigned-char) (g unsigned-char) (b unsigned-char) (a unsigned-char))
(define-alien-routine ("SDL_RenderClear" %sdl-render-clear) int (ren system-area-pointer))
(define-alien-routine ("SDL_RenderPresent" %sdl-render-present) void (ren system-area-pointer))
(define-alien-routine ("SDL_RenderFillRect" %sdl-render-fill-rect) int
  (ren system-area-pointer) (rect (* sdl-rect)))
(define-alien-routine ("SDL_RenderDrawRect" %sdl-render-draw-rect) int
  (ren system-area-pointer) (rect (* sdl-rect)))
(define-alien-routine ("SDL_RenderDrawLine" %sdl-render-draw-line) int
  (ren system-area-pointer) (x1 int) (y1 int) (x2 int) (y2 int))
(define-alien-routine ("SDL_RenderSetClipRect" %sdl-render-set-clip-rect) int
  (ren system-area-pointer) (rect system-area-pointer))
(define-alien-routine ("SDL_RenderCopy" %sdl-render-copy) int
  (ren system-area-pointer) (tex system-area-pointer)
  (src system-area-pointer) (dst system-area-pointer))

(define-alien-routine ("SDL_CreateTextureFromSurface" %sdl-create-texture-from-surface)
    system-area-pointer
  (ren system-area-pointer) (surf system-area-pointer))
(define-alien-routine ("SDL_DestroyTexture" %sdl-destroy-texture) void
  (tex system-area-pointer))
(define-alien-routine ("SDL_QueryTexture" %sdl-query-texture) int
  (tex system-area-pointer) (fmt system-area-pointer) (access system-area-pointer)
  (w (* int)) (h (* int)))
(define-alien-routine ("SDL_SetTextureAlphaMod" %sdl-set-texture-alpha-mod) int
  (tex system-area-pointer) (alpha unsigned-char))
(define-alien-routine ("SDL_SetTextureBlendMode" %sdl-set-texture-blend-mode) int
  (tex system-area-pointer) (mode int))

;; --- Superfícies (SDL_Surface) ---
;; Nota: `SDL_BlitScaled` é uma macro C que expande para `SDL_UpperBlitScaled`.
(define-alien-routine ("SDL_CreateRGBSurfaceWithFormat" %sdl-create-rgb-surface-with-format)
    system-area-pointer
  (flags unsigned-int) (w int) (h int) (depth int) (format unsigned-int))
(define-alien-routine ("SDL_FreeSurface" %sdl-free-surface) void (surf system-area-pointer))
(define-alien-routine ("SDL_FillRect" %sdl-fill-rect-surface) int
  (dst system-area-pointer) (rect system-area-pointer) (color unsigned-int))
(define-alien-routine ("SDL_UpperBlitScaled" %sdl-upper-blit-scaled) int
  (src system-area-pointer) (srcrect system-area-pointer)
  (dst system-area-pointer) (dstrect system-area-pointer))
(define-alien-routine ("SDL_SetSurfaceBlendMode" %sdl-set-surface-blend-mode) int
  (surf system-area-pointer) (mode int))

;; --- Eventos ---
(define-alien-routine ("SDL_PollEvent" %sdl-poll-event) int (event system-area-pointer))

;; --- SDL2_image ---
(define-alien-routine ("IMG_Init" %img-init) int (flags int))
(define-alien-routine ("IMG_Quit" %img-quit) void)
(define-alien-routine ("IMG_Load" %img-load) system-area-pointer (file c-string))
(define-alien-routine ("IMG_SavePNG" %img-save-png) int
  (surf system-area-pointer) (file c-string))

;; --- SDL2_ttf ---
;; Em `TTF_RenderUTF8_Blended`, `fg` recebe os 4 bytes de `SDL_Color` empacotados
;; em um inteiro de 32 bits, compatível com a passagem de struct por registrador na ABI x86-64.
(define-alien-routine ("TTF_Init" %ttf-init) int)
(define-alien-routine ("TTF_Quit" %ttf-quit) void)
(define-alien-routine ("TTF_OpenFont" %ttf-open-font) system-area-pointer
  (file c-string) (ptsize int))
(define-alien-routine ("TTF_CloseFont" %ttf-close-font) void (font system-area-pointer))
(define-alien-routine ("TTF_SizeUTF8" %ttf-size-utf8) int
  (font system-area-pointer) (text c-string) (w (* int)) (h (* int)))
(define-alien-routine ("TTF_RenderUTF8_Blended" %ttf-render-utf8-blended) system-area-pointer
  (font system-area-pointer) (text c-string) (fg unsigned-int))

;; --- SDL2_mixer ---
;; Nota: `Mix_LoadWAV` é uma macro C que chama `Mix_LoadWAV_RW(SDL_RWFromFile(f, "rb"), 1)`.
(define-alien-routine ("Mix_OpenAudio" %mix-open-audio) int
  (freq int) (format unsigned-short) (channels int) (chunksize int))
(define-alien-routine ("Mix_CloseAudio" %mix-close-audio) void)
(define-alien-routine ("Mix_AllocateChannels" %mix-allocate-channels) int (numchans int))
(define-alien-routine ("SDL_RWFromFile" %sdl-rw-from-file) system-area-pointer
  (file c-string) (mode c-string))
(define-alien-routine ("Mix_LoadWAV_RW" %mix-load-wav-rw) system-area-pointer
  (src system-area-pointer) (freesrc int))
(define-alien-routine ("Mix_FreeChunk" %mix-free-chunk) void (chunk system-area-pointer))
(define-alien-routine ("Mix_PlayChannelTimed" %mix-play-channel-timed) int
  (channel int) (chunk system-area-pointer) (loops int) (ticks int))
(define-alien-routine ("Mix_VolumeChunk" %mix-volume-chunk) int
  (chunk system-area-pointer) (volume int))

;;; ============================================================================
;;; Wrappers Lisp Idiomáticos
;;; ============================================================================

(defun %null-sap-p (sap)
  "Retorna T se o `system-area-pointer` SAP apontar para o endereço nulo (0 / NULL em C)."
  (sb-sys:sap= sap (sb-sys:int-sap 0)))

(defun sdl-init (flags)
  "Inicializa os subsistemas SDL2 especificados pela máscara de bits FLAGS. Retorna 0 em sucesso."
  (%sdl-init flags))

(defun sdl-quit ()
  "Encerra todos os subsistemas SDL2 previamente inicializados."
  (%sdl-quit))

(defun sdl-get-error ()
  "Retorna a string descritiva do último erro reportado pela biblioteca SDL2."
  (%sdl-get-error))

(defun sdl-get-ticks ()
  "Retorna o número de milissegundos decorridos desde a inicialização da SDL2."
  (%sdl-get-ticks))

(defun sdl-delay (ms)
  "Suspende a thread atual por aproximadamente MS milissegundos."
  (%sdl-delay ms))

(defun sdl-start-text-input ()
  "Ativa a emissão de eventos `+sdl-event-textinput+` para entrada textual UTF-8."
  (%sdl-start-text-input))

(defun sdl-stop-text-input ()
  "Desativa a emissão de eventos de entrada textual UTF-8."
  (%sdl-stop-text-input))

(defun sdl-create-window (title x y w h flags)
  "Cria uma janela SDL2 com título TITLE, posição (X, Y), dimensões WxH e FLAGS.
Retorna o ponteiro SAP da janela ou NIL em caso de falha."
  (let ((win (%sdl-create-window title x y w h flags)))
    (if (%null-sap-p win) nil win)))

(defun sdl-destroy-window (win)
  "Destrói a janela WIN se ela for não-nula."
  (when win (%sdl-destroy-window win)))

(defun sdl-set-window-title (win title)
  "Atualiza o título exibido na barra da janela WIN para a string UTF-8 TITLE."
  (%sdl-set-window-title win title))

(defun sdl-set-window-icon (win surf)
  "Define o ícone da janela WIN a partir da superfície SDL SURF (se ambos forem não-nulos)."
  (when (and win surf) (%sdl-set-window-icon win surf)))

(defun sdl-get-window-size (win)
  "Consulta o tamanho atual da área cliente da janela WIN, retornando `(values largura altura)`."
  (with-alien ((w int 0) (h int 0))
    (%sdl-get-window-size win (addr w) (addr h))
    (values w h)))

(defun sdl-create-renderer (win &optional (flags (logior +sdl-renderer-accelerated+ +sdl-renderer-presentvsync+)))
  "Cria um renderizador 2D para a janela WIN com as FLAGS desejadas.
Caso a criação acelerada falhe (ex.: ausência de GPU ou modo headless `SDL_VIDEODRIVER=dummy`),
realiza fallback automático para o renderizador por software (`+sdl-renderer-software+`).
Retorna o SAP do renderizador ou NIL se ambas as tentativas falharem."
  (let ((ren (%sdl-create-renderer win -1 flags)))
    (if (%null-sap-p ren)
        ;; Fallback para renderizador em software (também suporta SDL_VIDEODRIVER=dummy)
        (let ((sw (%sdl-create-renderer win -1 +sdl-renderer-software+)))
          (if (%null-sap-p sw) nil sw))
        ren)))

(defun sdl-destroy-renderer (ren)
  "Destrói o renderizador REN se ele for não-nulo."
  (when ren (%sdl-destroy-renderer ren)))

(defun sdl-set-render-draw-blend-mode (ren mode)
  "Define o modo de mistura alfa (blending) usado nas operações de desenho de REN."
  (%sdl-set-render-draw-blend-mode ren mode))

(defun sdl-set-render-draw-color (ren r g b &optional (a 255))
  "Define a cor RGBA atual (componentes 0..255) usada por primitivas de desenho em REN."
  (%sdl-set-render-draw-color ren r g b a))

(defun sdl-render-clear (ren)
  "Limpa todo o alvo de renderização de REN com a cor de desenho atual."
  (%sdl-render-clear ren))

(defun sdl-render-present (ren)
  "Apresenta o backbuffer desenhado em REN na janela (swap de buffers)."
  (%sdl-render-present ren))

(defun sdl-render-fill-rect (ren x y w h)
  "Preenche o retângulo (X, Y, W, H) em REN com a cor atual, usando um `sdl-rect` na pilha."
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-fill-rect ren (addr r))))

(defun sdl-render-draw-rect (ren x y w h)
  "Desenha o contorno de 1 pixel do retângulo (X, Y, W, H) em REN."
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-draw-rect ren (addr r))))

(defun sdl-render-draw-line (ren x1 y1 x2 y2)
  "Desenha um segmento de reta entre (X1, Y1) e (X2, Y2) em REN."
  (%sdl-render-draw-line ren x1 y1 x2 y2))

(defun sdl-render-set-clip-rect (ren x y w h)
  "Restringe todas as operações de desenho subsequentes em REN ao retângulo de recorte (X, Y, W, H)."
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-set-clip-rect ren (alien-sap r))))

(defun sdl-render-clear-clip-rect (ren)
  "Remove o retângulo de recorte (clipping) de REN passando NULL para `SDL_RenderSetClipRect`."
  (%sdl-render-set-clip-rect ren (sb-sys:int-sap 0)))

(defun sdl-render-copy (ren tex sx sy sw sh dx dy dw dh)
  "Copia a sub-região (SX, SY, SW, SH) da textura TEX para o destino (DX, DY, DW, DH) em REN."
  (with-alien ((src sdl-rect) (dst sdl-rect))
    (setf (slot src 'x) sx (slot src 'y) sy (slot src 'w) sw (slot src 'h) sh
          (slot dst 'x) dx (slot dst 'y) dy (slot dst 'w) dw (slot dst 'h) dh)
    (%sdl-render-copy ren tex (alien-sap src) (alien-sap dst))))

(defun sdl-render-copy-full (ren tex dx dy dw dh)
  "Copia a textura TEX inteira (srcrect = NULL) para o retângulo destino (DX, DY, DW, DH) em REN."
  (with-alien ((dst sdl-rect))
    (setf (slot dst 'x) dx (slot dst 'y) dy (slot dst 'w) dw (slot dst 'h) dh)
    (%sdl-render-copy ren tex (sb-sys:int-sap 0) (alien-sap dst))))

(defun sdl-create-texture-from-surface (ren surf)
  "Cria uma textura de GPU/renderizador em REN a partir da superfície em RAM SURF.
Retorna o SAP da textura ou NIL em caso de erro."
  (let ((tex (%sdl-create-texture-from-surface ren surf)))
    (if (%null-sap-p tex) nil tex)))

(defun sdl-destroy-texture (tex)
  "Libera a textura TEX se ela for não-nula."
  (when tex (%sdl-destroy-texture tex)))

(defun sdl-query-texture (tex)
  "Consulta as dimensões da textura TEX, retornando `(values largura altura)`."
  (with-alien ((w int 0) (h int 0))
    (%sdl-query-texture tex (sb-sys:int-sap 0) (sb-sys:int-sap 0) (addr w) (addr h))
    (values w h)))

(defun sdl-set-texture-alpha-mod (tex alpha)
  "Define o multiplicador de opacidade global ALPHA (0..255) da textura TEX."
  (%sdl-set-texture-alpha-mod tex alpha))

(defun sdl-set-texture-blend-mode (tex mode)
  "Define o modo de mistura alfa (blending) aplicado ao copiar a textura TEX."
  (%sdl-set-texture-blend-mode tex mode))

;; --- Superfícies (SDL_Surface) e leitura direta de campos na ABI x86-64 ---

(defun sdl-create-rgb-surface-with-format (w h &optional (format +sdl-pixelformat-rgba32+))
  "Aloca uma superfície em RAM de dimensões WxH a 32 bpp no formato de pixel FORMAT.
Retorna o SAP da superfície ou NIL em caso de falha."
  (let ((s (%sdl-create-rgb-surface-with-format 0 w h 32 format)))
    (if (%null-sap-p s) nil s)))

(defun sdl-free-surface (surf)
  "Libera a memória de uma `SDL_Surface` se SURF for não-nula."
  (when surf (%sdl-free-surface surf)))

(defun sdl-fill-rect-surface (surf x y w h color)
  "Preenche um retângulo da superfície SURF com o valor de pixel empacotado COLOR.
Se X for NIL, preenche a superfície inteira (passando NULL como retângulo)."
  (if (null x)
      (%sdl-fill-rect-surface surf (sb-sys:int-sap 0) color)
      (with-alien ((r sdl-rect))
        (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
        (%sdl-fill-rect-surface surf (alien-sap r) color))))

(defun sdl-blit-scaled (src sx sy sw sh dst dx dy dw dh)
  "Copia com redimensionamento a região (SX, SY, SW, SH) da superfície SRC para (DX, DY, DW, DH) em DST."
  (with-alien ((sr sdl-rect) (dr sdl-rect))
    (setf (slot sr 'x) sx (slot sr 'y) sy (slot sr 'w) sw (slot sr 'h) sh
          (slot dr 'x) dx (slot dr 'y) dy (slot dr 'w) dw (slot dr 'h) dh)
    (%sdl-upper-blit-scaled src (alien-sap sr) dst (alien-sap dr))))

(defun sdl-set-surface-blend-mode (surf mode)
  "Define o modo de composição alfa usado em blits a partir da superfície SURF."
  (%sdl-set-surface-blend-mode surf mode))

;; Offsets de `struct SDL_Surface` em Linux x86-64:
;;   +0: flags (uint32), +4: padding (4B), +8: format (ptr 8B),
;;   +16: w (int32), +20: h (int32), +24: pitch (int32), +28: padding (4B), +32: pixels (void*).
(defun sdl-surface-width (surf)
  "Lê o campo `w` (largura em pixels, offset +16) da `SDL_Surface` SURF."
  (sb-sys:signed-sap-ref-32 surf 16))

(defun sdl-surface-height (surf)
  "Lê o campo `h` (altura em pixels, offset +20) da `SDL_Surface` SURF."
  (sb-sys:signed-sap-ref-32 surf 20))

(defun sdl-surface-pitch (surf)
  "Lê o campo `pitch` (bytes por linha de varredura, offset +24) da `SDL_Surface` SURF."
  (sb-sys:signed-sap-ref-32 surf 24))

(defun sdl-surface-pixels (surf)
  "Lê o ponteiro `pixels` (offset +32) para o buffer de pixels da `SDL_Surface` SURF."
  (sb-sys:sap-ref-sap surf 32))

;; --- Eventos (buffer bruto de 64 bytes para a união `SDL_Event` de 56 bytes) ---

(defun make-sdl-event-buffer ()
  "Aloca no heap C um buffer de 64 bytes suficiente para armazenar qualquer `SDL_Event` (56 bytes)."
  (make-alien unsigned-char 64))

(defun free-sdl-event-buffer (buf)
  "Libera o buffer de evento previamente alocado por `make-sdl-event-buffer`."
  (free-alien buf))

(defun sdl-poll-event (buf)
  "Retira o próximo evento pendente da fila SDL para BUF. Retorna T se havia evento ou NIL se a fila estava vazia."
  (/= 0 (%sdl-poll-event (alien-sap buf))))

(defun event-type (buf)
  "Lê o campo `type` (`uint32`, offset +0) do `SDL_Event` em BUF."
  (sb-sys:sap-ref-32 (alien-sap buf) 0))

(defun event-window-event (buf)
  "Lê o subtipo `window.event` (`uint8`, offset +12) de um `SDL_WindowEvent`."
  (sb-sys:sap-ref-8 (alien-sap buf) 12))

(defun event-window-data1 (buf)
  "Lê `window.data1` (`int32`, offset +16, ex.: nova largura ao redimensionar)."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 16))

(defun event-window-data2 (buf)
  "Lê `window.data2` (`int32`, offset +20, ex.: nova altura ao redimensionar)."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-key-sym (buf)
  "Lê `key.keysym.sym` (`int32`, offset +20) de um `SDL_KeyboardEvent`."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-key-mod (buf)
  "Lê `key.keysym.mod` (`uint16`, offset +24, máscara de Shift/Ctrl/Alt) de um `SDL_KeyboardEvent`."
  (sb-sys:sap-ref-16 (alien-sap buf) 24))

(defun event-motion-state (buf)
  "Lê a máscara de botões pressionados `motion.state` (`uint32`, offset +16) de um `SDL_MouseMotionEvent`."
  (sb-sys:sap-ref-32 (alien-sap buf) 16))

(defun event-motion-x (buf)
  "Lê a coordenada horizontal `motion.x` (`int32`, offset +20) do cursor."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-motion-y (buf)
  "Lê a coordenada vertical `motion.y` (`int32`, offset +24) do cursor."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 24))

(defun event-button-button (buf)
  "Lê o índice do botão `button.button` (`uint8`, offset +16: 1=esquerdo, 2=meio, 3=direito)."
  (sb-sys:sap-ref-8 (alien-sap buf) 16))

(defun event-button-clicks (buf)
  "Lê a contagem de cliques `button.clicks` (`uint8`, offset +18: 1=simples, 2=duplo)."
  (sb-sys:sap-ref-8 (alien-sap buf) 18))

(defun event-button-x (buf)
  "Lê a coordenada horizontal `button.x` (`int32`, offset +20) do clique."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-button-y (buf)
  "Lê a coordenada vertical `button.y` (`int32`, offset +24) do clique."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 24))

(defun event-wheel-x (buf)
  "Lê o deslocamento horizontal `wheel.x` (`int32`, offset +16) da roda do mouse."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 16))

(defun event-wheel-y (buf)
  "Lê o deslocamento vertical `wheel.y` (`int32`, offset +20) da roda do mouse."
  (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-text-string (buf)
  "Extrai e decodifica como string UTF-8 o campo `text.text[32]` (offset +12, terminado em NUL) de um `SDL_TextInputEvent`."
  (let* ((sap (sb-sys:sap+ (alien-sap buf) 12))
         (bytes (loop for i from 0 below 32
                      for b = (sb-sys:sap-ref-8 sap i)
                      until (= b 0)
                      collect b)))
    (sb-ext:octets-to-string
     (make-array (length bytes) :element-type '(unsigned-byte 8) :initial-contents bytes)
     :external-format :utf-8)))

;; --- SDL2_image ---

(defun img-init (&optional (flags +img-init-png+))
  "Inicializa os decodificadores da SDL2_image especificados em FLAGS (padrão: suporte a PNG)."
  (%img-init flags))

(defun img-quit ()
  "Encerra a biblioteca SDL2_image e libera seus decodificadores."
  (%img-quit))

(defun img-load (pathname)
  "Carrega a imagem em PATHNAME para uma `SDL_Surface`. Retorna o SAP da superfície ou NIL se falhar."
  (let ((s (%img-load (namestring pathname))))
    (if (%null-sap-p s) nil s)))

(defun img-save-png (surf pathname)
  "Salva a superfície SURF como arquivo PNG em PATHNAME. Retorna 0 em caso de sucesso."
  (%img-save-png surf (namestring pathname)))

;; --- SDL2_ttf ---

(defun ttf-init ()
  "Inicializa o motor de rasterização de fontes TrueType SDL2_ttf."
  (%ttf-init))

(defun ttf-quit ()
  "Encerra a biblioteca SDL2_ttf."
  (%ttf-quit))

(defun ttf-open-font (pathname ptsize)
  "Abre a fonte TrueType em PATHNAME no tamanho PTSIZE (em pontos). Retorna o SAP da fonte ou NIL."
  (let ((f (%ttf-open-font (namestring pathname) ptsize)))
    (if (%null-sap-p f) nil f)))

(defun ttf-close-font (font)
  "Fecha e libera a fonte FONT se ela for não-nula."
  (when font (%ttf-close-font font)))

(defun ttf-size-utf8 (font text)
  "Mede as dimensões em pixels que a string UTF-8 TEXT ocupará com FONT, retornando `(values largura altura)`."
  (with-alien ((w int 0) (h int 0))
    (%ttf-size-utf8 font text (addr w) (addr h))
    (values w h)))

(defun ttf-render-utf8-blended (font text r g b &optional (a 255))
  "Renderiza TEXT com antialiasing (modo blended) usando FONT na cor RGBA (R, G, B, A).
Empacota os 4 bytes de `SDL_Color` em um inteiro de 32 bits little-endian conforme a ABI x86-64.
Retorna o SAP da `SDL_Surface` gerada ou NIL em caso de erro."
  (let* ((color (logior (logand r #xFF)
                        (ash (logand g #xFF) 8)
                        (ash (logand b #xFF) 16)
                        (ash (logand a #xFF) 24)))
         (s (%ttf-render-utf8-blended font text color)))
    (if (%null-sap-p s) nil s)))

;; --- SDL2_mixer ---

(defun mix-open-audio (&key (freq 44100) (format +mix-default-format+) (channels 2) (chunksize 2048))
  "Abre o dispositivo de áudio da SDL2_mixer (padrão: 44,1 kHz, S16SYS, estéreo, buffer de 2048 amostras)."
  (%mix-open-audio freq format channels chunksize))

(defun mix-close-audio ()
  "Fecha o dispositivo de áudio aberto pela SDL2_mixer."
  (%mix-close-audio))

(defun mix-allocate-channels (n)
  "Aloca N canais simultâneos de mixagem para reprodução de efeitos sonoros."
  (%mix-allocate-channels n))

(defun mix-load-wav (pathname)
  "Carrega um arquivo de som WAV a partir de PATHNAME (equivalente à macro C `Mix_LoadWAV`).
Retorna o SAP do `Mix_Chunk` ou NIL em caso de erro."
  (let ((rw (%sdl-rw-from-file (namestring pathname) "rb")))
    (if (%null-sap-p rw)
        nil
        (let ((ch (%mix-load-wav-rw rw 1)))
          (if (%null-sap-p ch) nil ch)))))

(defun mix-free-chunk (chunk)
  "Libera um `Mix_Chunk` de áudio se CHUNK for não-nulo."
  (when chunk (%mix-free-chunk chunk)))

(defun mix-play-channel (chunk &optional (channel -1) (loops 0))
  "Reproduz CHUNK no canal CHANNEL (-1 escolhe o primeiro canal livre) repetindo LOOPS vezes."
  (when chunk (%mix-play-channel-timed channel chunk loops -1)))

(defun mix-volume-chunk (chunk vol)
  "Ajusta o volume (0..128) de CHUNK e retorna o volume anterior."
  (when chunk (%mix-volume-chunk chunk vol)))
