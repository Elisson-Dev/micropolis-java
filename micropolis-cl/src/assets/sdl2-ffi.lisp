;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Zero-dependency SBCL sb-alien FFI bindings for SDL2, SDL2_image,
;;;; SDL2_ttf, and SDL2_mixer (ABI-verified for Linux x86-64).

(defpackage #:micropolis-cl.sdl2
  (:use #:cl #:sb-alien)
  (:nicknames #:mp-sdl2)
  (:export
   ;; Library loader
   #:ensure-sdl2-libraries-loaded

   ;; Constants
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

   ;; Core SDL2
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

   ;; Surfaces
   #:sdl-create-rgb-surface-with-format #:sdl-free-surface #:sdl-fill-rect-surface
   #:sdl-blit-scaled #:sdl-set-surface-blend-mode
   #:sdl-surface-width #:sdl-surface-height #:sdl-surface-pitch #:sdl-surface-pixels

   ;; Events
   #:sdl-event-buffer #:make-sdl-event-buffer #:free-sdl-event-buffer #:sdl-poll-event
   #:event-type #:event-window-event #:event-window-data1 #:event-window-data2
   #:event-key-sym #:event-key-mod #:event-text-string
   #:event-motion-x #:event-motion-y #:event-motion-state
   #:event-button-button #:event-button-x #:event-button-y #:event-button-clicks
   #:event-wheel-x #:event-wheel-y

   ;; SDL2_image
   #:img-init #:img-quit #:img-load #:img-save-png

   ;; SDL2_ttf
   #:ttf-init #:ttf-quit #:ttf-open-font #:ttf-close-font
   #:ttf-size-utf8 #:ttf-render-utf8-blended

   ;; SDL2_mixer
   #:mix-open-audio #:mix-close-audio #:mix-allocate-channels
   #:mix-load-wav #:mix-free-chunk #:mix-play-channel #:mix-volume-chunk))

(in-package #:micropolis-cl.sdl2)

;;; ============================================================================
;;; Constants (ABI-verified against Linux Mint 22.3 / Ubuntu Noble SDL2 headers)
;;; ============================================================================

(defconstant +sdl-init-timer+  #x0001)
(defconstant +sdl-init-audio+  #x0010)
(defconstant +sdl-init-video+  #x0020)

(defconstant +sdl-window-shown+       #x0004)
(defconstant +sdl-window-resizable+   #x0020)
(defconstant +sdl-windowpos-centered+ #x2FFF0000)

(defconstant +sdl-renderer-software+    #x0001)
(defconstant +sdl-renderer-accelerated+ #x0002)
(defconstant +sdl-renderer-presentvsync+ #x0004)

(defconstant +sdl-blendmode-none+  #x0000)
(defconstant +sdl-blendmode-blend+ #x0001)

(defconstant +sdl-pixelformat-rgba32+ #x16762004) ; SDL_PIXELFORMAT_ABGR8888 on LE
(defconstant +img-init-png+ #x0002)
(defconstant +mix-default-format+ #x8010)

(defconstant +sdl-event-quit+            #x100)
(defconstant +sdl-event-window+          #x200)
(defconstant +sdl-event-keydown+         #x300)
(defconstant +sdl-event-textinput+       #x303)
(defconstant +sdl-event-mousemotion+     #x400)
(defconstant +sdl-event-mousebuttondown+ #x401)
(defconstant +sdl-event-mousebuttonup+   #x402)
(defconstant +sdl-event-mousewheel+      #x403)

(defconstant +sdl-windowevent-resized+      5)
(defconstant +sdl-windowevent-size-changed+ 6)
(defconstant +sdl-windowevent-close+        14)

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

(defconstant +kmod-ctrl+  #x00C0)
(defconstant +kmod-shift+ #x0003)

;;; ============================================================================
;;; Shared library loading
;;; ============================================================================

(defvar *sdl2-libs-loaded* nil)

(defun %try-load-lib (names)
  (dolist (name names)
    (handler-case
        (progn
          (load-shared-object name)
          (return-from %try-load-lib name))
      (error () nil)))
  (error "Could not load any of shared libraries: ~S" names))

(defun ensure-sdl2-libraries-loaded ()
  (unless *sdl2-libs-loaded*
    (%try-load-lib '("libSDL2-2.0.so.0" "libSDL2-2.0.so" "libSDL2.so"))
    (%try-load-lib '("libSDL2_image-2.0.so.0" "libSDL2_image-2.0.so"))
    (%try-load-lib '("libSDL2_ttf-2.0.so.0" "libSDL2_ttf-2.0.so"))
    (%try-load-lib '("libSDL2_mixer-2.0.so.0" "libSDL2_mixer-2.0.so"))
    (setf *sdl2-libs-loaded* t))
  t)

(eval-when (:load-toplevel :execute)
  (ensure-sdl2-libraries-loaded))

;;; ============================================================================
;;; C Structs
;;; ============================================================================

(define-alien-type sdl-rect
    (struct sdl-rect
      (x int)
      (y int)
      (w int)
      (h int)))

;;; ============================================================================
;;; Foreign Function Declarations
;;; ============================================================================

;; Core SDL2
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

;; Surfaces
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

;; Events
(define-alien-routine ("SDL_PollEvent" %sdl-poll-event) int (event system-area-pointer))

;; SDL2_image
(define-alien-routine ("IMG_Init" %img-init) int (flags int))
(define-alien-routine ("IMG_Quit" %img-quit) void)
(define-alien-routine ("IMG_Load" %img-load) system-area-pointer (file c-string))
(define-alien-routine ("IMG_SavePNG" %img-save-png) int
  (surf system-area-pointer) (file c-string))

;; SDL2_ttf
(define-alien-routine ("TTF_Init" %ttf-init) int)
(define-alien-routine ("TTF_Quit" %ttf-quit) void)
(define-alien-routine ("TTF_OpenFont" %ttf-open-font) system-area-pointer
  (file c-string) (ptsize int))
(define-alien-routine ("TTF_CloseFont" %ttf-close-font) void (font system-area-pointer))
(define-alien-routine ("TTF_SizeUTF8" %ttf-size-utf8) int
  (font system-area-pointer) (text c-string) (w (* int)) (h (* int)))
(define-alien-routine ("TTF_RenderUTF8_Blended" %ttf-render-utf8-blended) system-area-pointer
  (font system-area-pointer) (text c-string) (fg unsigned-int))

;; SDL2_mixer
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
;;; Clean Lisp Wrappers
;;; ============================================================================

(defun %null-sap-p (sap) (sb-sys:sap= sap (sb-sys:int-sap 0)))

(defun sdl-init (flags) (%sdl-init flags))
(defun sdl-quit () (%sdl-quit))
(defun sdl-get-error () (%sdl-get-error))
(defun sdl-get-ticks () (%sdl-get-ticks))
(defun sdl-delay (ms) (%sdl-delay ms))
(defun sdl-start-text-input () (%sdl-start-text-input))
(defun sdl-stop-text-input () (%sdl-stop-text-input))

(defun sdl-create-window (title x y w h flags)
  (let ((win (%sdl-create-window title x y w h flags)))
    (if (%null-sap-p win) nil win)))

(defun sdl-destroy-window (win) (when win (%sdl-destroy-window win)))
(defun sdl-set-window-title (win title) (%sdl-set-window-title win title))
(defun sdl-set-window-icon (win surf) (when (and win surf) (%sdl-set-window-icon win surf)))

(defun sdl-get-window-size (win)
  (with-alien ((w int 0) (h int 0))
    (%sdl-get-window-size win (addr w) (addr h))
    (values w h)))

(defun sdl-create-renderer (win &optional (flags (logior +sdl-renderer-accelerated+ +sdl-renderer-presentvsync+)))
  (let ((ren (%sdl-create-renderer win -1 flags)))
    (if (%null-sap-p ren)
        ;; Fallback to software renderer (also supports SDL_VIDEODRIVER=dummy)
        (let ((sw (%sdl-create-renderer win -1 +sdl-renderer-software+)))
          (if (%null-sap-p sw) nil sw))
        ren)))

(defun sdl-destroy-renderer (ren) (when ren (%sdl-destroy-renderer ren)))
(defun sdl-set-render-draw-blend-mode (ren mode) (%sdl-set-render-draw-blend-mode ren mode))
(defun sdl-set-render-draw-color (ren r g b &optional (a 255))
  (%sdl-set-render-draw-color ren r g b a))
(defun sdl-render-clear (ren) (%sdl-render-clear ren))
(defun sdl-render-present (ren) (%sdl-render-present ren))

(defun sdl-render-fill-rect (ren x y w h)
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-fill-rect ren (addr r))))

(defun sdl-render-draw-rect (ren x y w h)
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-draw-rect ren (addr r))))

(defun sdl-render-draw-line (ren x1 y1 x2 y2)
  (%sdl-render-draw-line ren x1 y1 x2 y2))

(defun sdl-render-set-clip-rect (ren x y w h)
  (with-alien ((r sdl-rect))
    (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
    (%sdl-render-set-clip-rect ren (alien-sap r))))

(defun sdl-render-clear-clip-rect (ren)
  (%sdl-render-set-clip-rect ren (sb-sys:int-sap 0)))

(defun sdl-render-copy (ren tex sx sy sw sh dx dy dw dh)
  (with-alien ((src sdl-rect) (dst sdl-rect))
    (setf (slot src 'x) sx (slot src 'y) sy (slot src 'w) sw (slot src 'h) sh
          (slot dst 'x) dx (slot dst 'y) dy (slot dst 'w) dw (slot dst 'h) dh)
    (%sdl-render-copy ren tex (alien-sap src) (alien-sap dst))))

(defun sdl-render-copy-full (ren tex dx dy dw dh)
  (with-alien ((dst sdl-rect))
    (setf (slot dst 'x) dx (slot dst 'y) dy (slot dst 'w) dw (slot dst 'h) dh)
    (%sdl-render-copy ren tex (sb-sys:int-sap 0) (alien-sap dst))))

(defun sdl-create-texture-from-surface (ren surf)
  (let ((tex (%sdl-create-texture-from-surface ren surf)))
    (if (%null-sap-p tex) nil tex)))

(defun sdl-destroy-texture (tex) (when tex (%sdl-destroy-texture tex)))

(defun sdl-query-texture (tex)
  (with-alien ((w int 0) (h int 0))
    (%sdl-query-texture tex (sb-sys:int-sap 0) (sb-sys:int-sap 0) (addr w) (addr h))
    (values w h)))

(defun sdl-set-texture-alpha-mod (tex alpha) (%sdl-set-texture-alpha-mod tex alpha))
(defun sdl-set-texture-blend-mode (tex mode) (%sdl-set-texture-blend-mode tex mode))

;; Surfaces
(defun sdl-create-rgb-surface-with-format (w h &optional (format +sdl-pixelformat-rgba32+))
  (let ((s (%sdl-create-rgb-surface-with-format 0 w h 32 format)))
    (if (%null-sap-p s) nil s)))

(defun sdl-free-surface (surf) (when surf (%sdl-free-surface surf)))

(defun sdl-fill-rect-surface (surf x y w h color)
  (if (null x)
      (%sdl-fill-rect-surface surf (sb-sys:int-sap 0) color)
      (with-alien ((r sdl-rect))
        (setf (slot r 'x) x (slot r 'y) y (slot r 'w) w (slot r 'h) h)
        (%sdl-fill-rect-surface surf (alien-sap r) color))))

(defun sdl-blit-scaled (src sx sy sw sh dst dx dy dw dh)
  (with-alien ((sr sdl-rect) (dr sdl-rect))
    (setf (slot sr 'x) sx (slot sr 'y) sy (slot sr 'w) sw (slot sr 'h) sh
          (slot dr 'x) dx (slot dr 'y) dy (slot dr 'w) dw (slot dr 'h) dh)
    (%sdl-upper-blit-scaled src (alien-sap sr) dst (alien-sap dr))))

(defun sdl-set-surface-blend-mode (surf mode) (%sdl-set-surface-blend-mode surf mode))
(defun sdl-surface-width (surf) (sb-sys:signed-sap-ref-32 surf 16))
(defun sdl-surface-height (surf) (sb-sys:signed-sap-ref-32 surf 20))
(defun sdl-surface-pitch (surf) (sb-sys:signed-sap-ref-32 surf 24))
(defun sdl-surface-pixels (surf) (sb-sys:sap-ref-sap surf 32))

;; Events (56-byte raw buffer)
(defun make-sdl-event-buffer () (make-alien unsigned-char 64))
(defun free-sdl-event-buffer (buf) (free-alien buf))
(defun sdl-poll-event (buf) (/= 0 (%sdl-poll-event (alien-sap buf))))
(defun event-type (buf) (sb-sys:sap-ref-32 (alien-sap buf) 0))
(defun event-window-event (buf) (sb-sys:sap-ref-8 (alien-sap buf) 12))
(defun event-window-data1 (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 16))
(defun event-window-data2 (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))
(defun event-key-sym (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))
(defun event-key-mod (buf) (sb-sys:sap-ref-16 (alien-sap buf) 24))
(defun event-motion-state (buf) (sb-sys:sap-ref-32 (alien-sap buf) 16))
(defun event-motion-x (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))
(defun event-motion-y (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 24))
(defun event-button-button (buf) (sb-sys:sap-ref-8 (alien-sap buf) 16))
(defun event-button-clicks (buf) (sb-sys:sap-ref-8 (alien-sap buf) 18))
(defun event-button-x (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))
(defun event-button-y (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 24))
(defun event-wheel-x (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 16))
(defun event-wheel-y (buf) (sb-sys:signed-sap-ref-32 (alien-sap buf) 20))

(defun event-text-string (buf)
  (let* ((sap (sb-sys:sap+ (alien-sap buf) 12))
         (bytes (loop for i from 0 below 32
                      for b = (sb-sys:sap-ref-8 sap i)
                      until (= b 0)
                      collect b)))
    (sb-ext:octets-to-string
     (make-array (length bytes) :element-type '(unsigned-byte 8) :initial-contents bytes)
     :external-format :utf-8)))

;; SDL2_image
(defun img-init (&optional (flags +img-init-png+)) (%img-init flags))
(defun img-quit () (%img-quit))
(defun img-load (pathname)
  (let ((s (%img-load (namestring pathname))))
    (if (%null-sap-p s) nil s)))
(defun img-save-png (surf pathname)
  (%img-save-png surf (namestring pathname)))

;; SDL2_ttf
(defun ttf-init () (%ttf-init))
(defun ttf-quit () (%ttf-quit))
(defun ttf-open-font (pathname ptsize)
  (let ((f (%ttf-open-font (namestring pathname) ptsize)))
    (if (%null-sap-p f) nil f)))
(defun ttf-close-font (font) (when font (%ttf-close-font font)))
(defun ttf-size-utf8 (font text)
  (with-alien ((w int 0) (h int 0))
    (%ttf-size-utf8 font text (addr w) (addr h))
    (values w h)))
(defun ttf-render-utf8-blended (font text r g b &optional (a 255))
  (let* ((color (logior (logand r #xFF)
                        (ash (logand g #xFF) 8)
                        (ash (logand b #xFF) 16)
                        (ash (logand a #xFF) 24)))
         (s (%ttf-render-utf8-blended font text color)))
    (if (%null-sap-p s) nil s)))

;; SDL2_mixer
(defun mix-open-audio (&key (freq 44100) (format +mix-default-format+) (channels 2) (chunksize 2048))
  (%mix-open-audio freq format channels chunksize))
(defun mix-close-audio () (%mix-close-audio))
(defun mix-allocate-channels (n) (%mix-allocate-channels n))
(defun mix-load-wav (pathname)
  (let ((rw (%sdl-rw-from-file (namestring pathname) "rb")))
    (if (%null-sap-p rw)
        nil
        (let ((ch (%mix-load-wav-rw rw 1)))
          (if (%null-sap-p ch) nil ch)))))
(defun mix-free-chunk (chunk) (when chunk (%mix-free-chunk chunk)))
(defun mix-play-channel (chunk &optional (channel -1) (loops 0))
  (when chunk (%mix-play-channel-timed channel chunk loops -1)))
(defun mix-volume-chunk (chunk vol)
  (when chunk (%mix-volume-chunk chunk vol)))
