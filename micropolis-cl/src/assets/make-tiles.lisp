;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Pipeline de Compilação de Atlas de Tiles (`MakeTiles`)
;;;; ==========================================================================
;;;;
;;;; Porta em Common Lisp do utilitário `MakeTiles.java` do MicropolisJ:
;;;; lê a receita `graphics/tiles.rc` e compõe as folhas de sprites PNG de
;;;; entrada em atlas verticais (`tiles.png`) acompanhados de seus arquivos de
;;;; índice (`tiles.idx`) nas resoluções 3x3 (`sm`), 8x8, 16x16 e 32x32.
;;;;
;;;; Conceitos-chave de Common Lisp / SDL2 presentes neste arquivo:
;;;;
;;;; 1. Composição em camadas sobre uma spritesheet vertical:
;;;;    - Cada tile definido em `tiles.rc` pode combinar múltiplas camadas no
;;;;      formato `"arquivo@ox,oy"` (ex.: terreno base + edifício + detalhe).
;;;;    - O atlas final é uma única `SDL_Surface` RGBA vertical de largura
;;;;      `tile-size` e altura `(* tile-size ntiles)`, onde o tile `i` ocupa o
;;;;      retângulo `(0, i * tile-size, tile-size, tile-size)`.
;;;;    - Cada camada é copiada e redimensionada proporcionalmente para o destino
;;;;      via `sdl-blit-scaled` (`SDL_UpperBlitScaled`), preservando a
;;;;      transparência alfa (`+sdl-blendmode-blend+`) sobre fundo preto opaco.
;;;;
;;;; 2. Seleção de folha dedicada vs. folha padrão (`basis-size`):
;;;;    - `%load-source-image` procura primeiro uma versão já desenhada na
;;;;      resolução alvo (`<nome>_<L>x<L>.png`); se não existir, utiliza a folha
;;;;      base (`<nome>.png`) com tamanho-base `+std-tile-size+` (16 px) e escala
;;;;      automaticamente as coordenadas `ox, oy` e a região de recorte.
;;;;
;;;; 3. Liberação determinística de recursos nativos com `unwind-protect`:
;;;;    - Como superfícies SDL vivem no heap C (fora do garbage collector do SBCL),
;;;;      `generate-tile-atlas` envolve todo o processamento em `unwind-protect`,
;;;;      garantindo que tanto o cache de superfícies de origem quanto `out-surf`
;;;;      sejam liberados via `sdl-free-surface` mesmo em caso de erro de I/O.

(in-package #:micropolis-cl.assets)

(defconstant +std-tile-size+ 16
  "Tamanho-padrão de referência de um tile em pixels (16x16) usado nas coordenadas de `tiles.rc`.")

(defstruct (%source-img (:constructor make-%source-img (surface basis-size)))
  "Entrada interna do cache de imagens-fonte: associa uma `SDL_Surface` carregada
ao seu `basis-size` (tamanho de tile da folha, igual a `tile-size` se dedicada ou 16 se padrão)."
  surface
  (basis-size 16 :type fixnum))

(defun %load-source-image (cache gdir file-name tile-size)
  "Carrega (com cache) a folha PNG FILE-NAME a partir de GDIR seguindo a ordem do
`MakeTiles.loadImageReal`: tenta primeiro `<file-name>_<L>x<L>.png` (resolução dedicada)
e depois `<file-name>.png` (resolução padrão 16x16), ativando blending alfa na superfície."
  (or (gethash file-name cache)
      (let* ((sized-path (merge-pathnames
                          (format nil "~A_~Dx~D.png" file-name tile-size tile-size) gdir))
             (base-path (merge-pathnames (format nil "~A.png" file-name) gdir))
             (entry
               (cond
                 ((probe-file sized-path)
                  (let ((surf (img-load sized-path)))
                    (unless surf (error "Failed to load ~A: ~A" sized-path (sdl-get-error)))
                    (sdl-set-surface-blend-mode surf +sdl-blendmode-blend+)
                    (make-%source-img surf tile-size)))
                 ((probe-file base-path)
                  (let ((surf (img-load base-path)))
                    (unless surf (error "Failed to load ~A: ~A" base-path (sdl-get-error)))
                    (sdl-set-surface-blend-mode surf +sdl-blendmode-blend+)
                    (make-%source-img surf +std-tile-size+)))
                 (t (error "Missing source image ~A in ~A" file-name gdir)))))
        (setf (gethash file-name cache) entry)
        entry)))

(defun %parse-layer-spec (layer-str)
  "Interpreta uma especificação de camada de `tiles.rc` no formato `\"arquivo@ox,oy\"` ou `\"arquivo\"`,
retornando múltiplos valores `(values nome-arquivo ox oy)` em coordenadas de referência 16x16."
  (let ((at-pos (position #\@ layer-str)))
    (if (null at-pos)
        (values layer-str 0 0)
        (let* ((file (subseq layer-str 0 at-pos))
               (coords (subseq layer-str (1+ at-pos)))
               (comma (position #\, coords)))
          (if comma
              (values file
                      (parse-integer coords :end comma)
                      (parse-integer coords :start (1+ comma)))
              (values file 0 0))))))

(defun generate-tile-atlas (tile-size output-dir &key (recipe-path (default-tiles-rc-path))
                                                      (gdir (graphics-dir)))
  "Compila a receita `tiles.rc` (RECIPE-PATH) e as folhas PNG em GDIR em um atlas vertical
`tiles.png` e seu índice `tiles.idx` dentro de OUTPUT-DIR, na resolução TILE-SIZE x TILE-SIZE.
Usa `unwind-protect` para garantir a liberação determinística de todas as superfícies SDL."
  (ensure-sdl2-libraries-loaded)
  (img-init +img-init-png+)
  (let* ((tiles (load-tiles-rc recipe-path))
         (ntiles (length tiles))
         (cache (make-hash-table :test #'equal))
         (out-surf (sdl-create-rgb-surface-with-format tile-size (* tile-size ntiles))))
    (unless out-surf
      (error "Failed to allocate tile atlas surface (~Dx~D): ~A"
             tile-size (* tile-size ntiles) (sdl-get-error)))
    (unwind-protect
         (progn
           ;; Preenche toda a spritesheet de destino com fundo preto opaco (ARGB/ABGR 0xFF000000)
           (sdl-fill-rect-surface out-surf nil nil nil nil #xFF000000)
           (dotimes (i ntiles)
             (let ((spec (aref tiles i)))
               (when (and spec (tile-spec-images spec))
                 ;; Compõe cada camada em ordem sobre o slot vertical `i` do atlas
                 (dolist (layer-str (tile-spec-images spec))
                   (multiple-value-bind (fname ox oy) (%parse-layer-spec layer-str)
                     (let* ((src (%load-source-image cache gdir fname tile-size))
                            (basis (%source-img-basis-size src))
                            (sx (truncate (* ox basis) +std-tile-size+))
                            (sy (truncate (* oy basis) +std-tile-size+))
                            (sw basis)
                            (sh basis))
                       (sdl-blit-scaled (%source-img-surface src) sx sy sw sh
                                        out-surf 0 (* i tile-size) tile-size tile-size)))))))
           (ensure-directories-exist (merge-pathnames "tiles.png" output-dir))
           (let ((png-path (merge-pathnames "tiles.png" output-dir))
                 (idx-path (merge-pathnames "tiles.idx" output-dir)))
             (unless (= 0 (img-save-png out-surf png-path))
               (error "IMG_SavePNG failed for ~A: ~A" png-path (sdl-get-error)))
             (with-open-file (out idx-path :direction :output :if-exists :supersede
                                           :if-does-not-exist :create :external-format :utf-8)
               (dotimes (i ntiles)
                 (format out "~A ~D~%" (tile-spec-name (aref tiles i)) i)))
             (values png-path idx-path)))
      ;; Cláusula de limpeza determinística: libera superfícies C mesmo em caso de exceção
      (maphash (lambda (k v)
                 (declare (ignore k))
                 (sdl-free-surface (%source-img-surface v)))
               cache)
      (sdl-free-surface out-surf))))

(defun build-all-tile-atlases (&optional (base-dir (built-tiles-dir)))
  "Gera os quatro atlas de tiles exigidos pela GUI: `16x16/`, `8x8/`, `32x32/` e `sm/` (3x3)."
  (dolist (spec '((16 . "16x16/")
                  (8  . "8x8/")
                  (32 . "32x32/")
                  (3  . "sm/")))
    (let ((sz (car spec))
          (sub (merge-pathnames (cdr spec) base-dir)))
      (format t "~&==> Generating ~Dx~D tile atlas in ~A...~%" sz sz sub)
      (generate-tile-atlas sz sub)))
  base-dir)

(defun ensure-tile-atlases-built (&optional (base-dir (built-tiles-dir)))
  "Verifica se todos os atlas (`sm`, `8x8`, `16x16`, `32x32`) já existem em BASE-DIR e
dispara `build-all-tile-atlases` somente se algum `tiles.png` estiver ausente."
  (let ((required '("sm/tiles.png" "8x8/tiles.png" "16x16/tiles.png" "32x32/tiles.png")))
    (unless (every (lambda (rel) (probe-file (merge-pathnames rel base-dir))) required)
      (build-all-tile-atlases base-dir)))
  base-dir)
