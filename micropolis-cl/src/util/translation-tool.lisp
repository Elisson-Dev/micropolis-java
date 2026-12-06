;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; SDL2 port of micropolisj.util (TranslationTool / StringsModel):
;;;; Interactive table editor for CityMessages, CityStrings, GuiStrings, and
;;;; StatusMessages saving to ~/micropolis-translations/micropolisj/.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo implementa o utilitário de tradução do MicropolisCL, portando
;;;; `TranslationTool` e `StringsModel` do MicropolisJ para Common Lisp + SDL2.
;;;; Ele permite visualizar e editar as traduções dos 4 bundles `.properties`
;;;; do jogo (`CityMessages`, `CityStrings`, `GuiStrings` e `StatusMessages`)
;;;; e gravar sobreposições do usuário em `~/micropolis-translations/micropolisj/`.
;;;;
;;;; Principais conceitos de Common Lisp, CLOS e SDL2 presentes neste módulo:
;;;;
;;;; 1. Modelo de dados híbrido (`defstruct` + `defclass`):
;;;;    - `string-row` (`defstruct`): registro leve e compacto que identifica
;;;;      uma linha da tabela pelo par `(bundle, key)`.
;;;;    - `locale-data` (`defstruct`): armazena o código do idioma (`NIL` para
;;;;      o idioma base inglês `"C"`), uma tabela hash de tabelas hash
;;;;      (`bundle -> (key -> valor)`) e a flag booleana `dirty` indicando se
;;;;      houve alterações ainda não salvas.
;;;;    - `strings-model` (`defclass`): classe CLOS que encapsula o diretório
;;;;      de trabalho (`working-dir`), o vetor ordenado de linhas (`rows`, para
;;;;      acesso O(1) via `aref`) e a lista de locales carregados (`locales`).
;;;;
;;;; 2. Serialização Java `.properties` com escape `\uXXXX` (`%escape-prop-value`
;;;;    e `strings-model-save`):
;;;;    Arquivos `.properties` clássicos do Java codificam caracteres fora do
;;;;    ASCII (`(> code 127)`) usando escapes hexadecimais de 4 dígitos
;;;;    `\uXXXX` (gerados por `(format out "\\u~4,'0X" code)`), além de escapar
;;;;    `\\`, `\n`, `\r` e `\t`. A gravação cria diretórios intermediários com
;;;;    `ensure-directories-exist` e reescreve cada bundle modificado de forma
;;;;    ordenada por chave.
;;;;
;;;; 3. Interface tabular SDL2 com edição inline via `SDL_TEXTINPUT`
;;;;    (`run-translation-tool-on-window` e `run-translation-tool`):
;;;;    Desenha uma tabela virtualizada de 3 colunas ("Bundle : Key",
;;;;    "English (C)" e "Locale (<código>)"), renderizando apenas o intervalo
;;;;    visível `[scroll-row, scroll-row + vis-rows)`. Ao pressionar Enter ou
;;;;    clicar na coluna da direita, ativa `sdl-start-text-input` para receber
;;;;    eventos `+sdl-event-textinput+` com suporte completo a caracteres UTF-8
;;;;    acentuados, confirmando com Enter ou cancelando com Esc, sempre com
;;;;    `unwind-protect` garantindo `sdl-stop-text-input` e liberação de memória.
;;;;
;;;; 4. Inversão de dependência via `mp-gui:*translation-tool-hook*`:
;;;;    Ao final do arquivo, uma forma top-level instala uma função lambda na
;;;;    variável especial `*translation-tool-hook*` (exportada por
;;;;    `micropolis-cl.gui`, pacote usado por `micropolis-cl.util`). Assim, o
;;;;    menu Ajuda -> Ferramenta de Tradução de `main-window.lisp` consegue
;;;;    abrir este editor reutilizando a própria janela SDL2 já aberta, sem
;;;;    introduzir dependência circular entre os módulos.

(defpackage #:micropolis-cl.util
  (:use #:cl #:micropolis-cl.engine #:micropolis-cl.sdl2 #:micropolis-cl.assets #:micropolis-cl.gui)
  (:nicknames #:mp-util)
  (:documentation "Utilitários auxiliares do MicropolisCL, incluindo o modelo `strings-model' e a
interface SDL2 interativa do editor de traduções (`TranslationTool').")
  (:export
   #:strings-model
   #:make-strings-model
   #:strings-model-rows
   #:strings-model-add-locale
   #:strings-model-get-value
   #:strings-model-set-value
   #:strings-model-save
   #:strings-model-working-dir
   #:run-translation-tool
   #:run-translation-tool-on-window))

(in-package #:micropolis-cl.util)

(defparameter +bundle-files+
  '("CityMessages" "CityStrings" "GuiStrings" "StatusMessages")
  "Lista canônica dos quatro bundles `.properties' gerenciados pelo TranslationTool.")

(defstruct string-row
  "Linha da tabela de traduções representando uma chave única dentro de um bundle."
  (bundle "" :type string)
  (key "" :type string))

(defstruct locale-data
  "Conjunto de tabelas de tradução de um idioma (ou `NIL' para o idioma base \"C\").
O slot `tables' mapeia `bundle -> hash-table(key -> valor)' e `dirty' marca
modificações pendentes de gravação em disco."
  (code nil) ; NIL representa o idioma base "C" (inglês original)
  (tables (make-hash-table :test #'equal)) ; bundle -> hash-table(chave -> valor)
  (dirty nil :type boolean))

(defclass strings-model ()
  ((working-dir :initarg :working-dir :reader strings-model-working-dir)
   (rows :initform #() :accessor strings-model-rows)
   (locales :initform nil :accessor strings-model-locales))
  (:documentation "Modelo tabular de traduções (equivalente a `StringsModel.java').
Mantém o diretório de gravação do usuário (`working-dir'), o vetor ordenado de
chaves base (`rows') e a lista de `locale-data' carregados (`locales')."))

(defun %default-translation-work-dir ()
  "Retorna o diretório padrão do usuário (`~/micropolis-translations/') onde as
traduções personalizadas são lidas como sobreposição e gravadas."
  (merge-pathnames "micropolis-translations/" (user-homedir-pathname)))

(defun %load-locale-tables (work-dir code)
  "Carrega as tabelas dos 4 bundles para o idioma CODE (ou `NIL' para base \"C\").
Primeiro lê os recursos distribuídos com o projeto (`.properties' ou `.utf8') e,
para locales não-base, sobrepõe eventuais edições salvas pelo usuário em WORK-DIR."
  (let ((ld (make-locale-data :code code))
        (sdir (strings-dir)))
    (dolist (bundle +bundle-files+)
      (let* ((base-p (if (null code)
                         (merge-pathnames (format nil "~A.properties" bundle) sdir)
                         (let ((p1 (merge-pathnames (format nil "~A_~A.properties" bundle code) sdir))
                               (p2 (merge-pathnames (format nil "~A_~A.utf8" bundle code) sdir)))
                           (or (and (probe-file p1) p1)
                               (and (probe-file p2) p2)))))
             (tbl (if (and base-p (probe-file base-p))
                      (read-properties-file base-p)
                      (make-hash-table :test #'equal))))
        ;; Sobrepõe edições salvas pelo usuário em working-dir/micropolisj/, se existirem
        (when code
          (let ((user-p (merge-pathnames (format nil "micropolisj/~A_~A.properties" bundle code) work-dir)))
            (when (probe-file user-p)
              (let ((u (read-properties-file user-p)))
                (maphash (lambda (k v) (setf (gethash k tbl) v)) u)))))
        (setf (gethash bundle (locale-data-tables ld)) tbl)))
    ld))

(defun make-strings-model (&key (working-dir (%default-translation-work-dir)))
  "Cria e inicializa um `strings-model' carregando o locale base \"C\" e montando
o vetor ordenado de `string-row' com todas as chaves dos 4 bundles."
  (let* ((m (make-instance 'strings-model :working-dir working-dir))
         (base (%load-locale-tables working-dir nil))
         (row-list nil))
    (dolist (bundle +bundle-files+)
      (let ((tbl (gethash bundle (locale-data-tables base)))
            (keys nil))
        (maphash (lambda (k v) (declare (ignore v)) (push k keys)) tbl)
        (dolist (k (sort keys #'string<))
          (push (make-string-row :bundle bundle :key k) row-list))))
    (setf (strings-model-rows m) (coerce (nreverse row-list) 'vector)
          (strings-model-locales m) (list base))
    m))

(defun strings-model-add-locale (model code)
  "Carrega e adiciona o idioma CODE a MODEL (caso ainda não esteja presente) e
retorna o próprio MODEL."
  (unless (find code (strings-model-locales model) :key #'locale-data-code :test #'equal)
    (let ((ld (%load-locale-tables (strings-model-working-dir model) code)))
      (setf (strings-model-locales model)
            (nconc (strings-model-locales model) (list ld)))))
  model)

(defun %find-locale (model code)
  "Busca em MODEL o `locale-data' correspondente ao código de idioma CODE."
  (find code (strings-model-locales model) :key #'locale-data-code :test #'equal))

(defun strings-model-get-value (model row-idx locale-code)
  "Retorna a string traduzida da linha ROW-IDX no idioma LOCALE-CODE (ou `NIL'
para o inglês base), devolvendo string vazia `\"\"' se a chave não existir."
  (let* ((row (aref (strings-model-rows model) row-idx))
         (ld (%find-locale model locale-code))
         (tbl (and ld (gethash (string-row-bundle row) (locale-data-tables ld)))))
    (if tbl (or (gethash (string-row-key row) tbl) "") "")))

(defun strings-model-set-value (model row-idx locale-code new-value)
  "Atualiza o valor da célula `(ROW-IDX, LOCALE-CODE)' em MODEL para NEW-VALUE
e marca o respectivo `locale-data' como `dirty' para persistência posterior."
  (let* ((row (aref (strings-model-rows model) row-idx))
         (ld (%find-locale model locale-code))
         (tbl (and ld (gethash (string-row-bundle row) (locale-data-tables ld)))))
    (when tbl
      (setf (gethash (string-row-key row) tbl) new-value
            (locale-data-dirty ld) t))))

(defun %escape-prop-value (str)
  "Converte STR para o formato de valor `.properties' compatível com Java.
Escapa barra invertida, quebra de linha, retorno de carro e tabulação, além de
codificar qualquer caractere não-ASCII (`code > 127') como `\\uXXXX' em hexadecimal."
  (with-output-to-string (out)
    (loop for ch across str do
      (let ((code (char-code ch)))
        (cond
          ((char= ch #\\) (write-string "\\\\" out))
          ((char= ch #\Newline) (write-string "\\n" out))
          ((char= ch #\Return) (write-string "\\r" out))
          ((char= ch #\Tab) (write-string "\\t" out))
          ((> code 127) (format out "\\u~4,'0X" code))
          (t (write-char ch out)))))))

(defun strings-model-save (model)
  "Grava todos os idiomas modificados (`dirty') em `<working-dir>/micropolisj/<bundle>_<code>.properties'.
Retorna o número total de arquivos `.properties' escritos e limpa a flag `dirty'
de cada idioma salvo."
  (let ((saved 0)
        (wdir (strings-model-working-dir model)))
    (dolist (ld (strings-model-locales model))
      (when (and (locale-data-code ld) (locale-data-dirty ld))
        (dolist (bundle +bundle-files+)
          (let* ((path (merge-pathnames
                        (format nil "micropolisj/~A_~A.properties" bundle (locale-data-code ld))
                        wdir))
                 (tbl (gethash bundle (locale-data-tables ld)))
                 (keys nil))
            (ensure-directories-exist path)
            (maphash (lambda (k v) (declare (ignore v)) (push k keys)) tbl)
            (with-open-file (out path :direction :output :if-exists :supersede
                                      :if-does-not-exist :create :external-format :utf-8)
              (format out "# Generated by MicropolisCL TranslationTool (~A)~%" (locale-data-code ld))
              (dolist (k (sort keys #'string<))
                (format out "~A = ~A~%" k (%escape-prop-value (gethash k tbl "")))))
            (incf saved)))
        (setf (locale-data-dirty ld) nil)))
    saved))

;;; ============================================================================
;;; Interface tabular SDL2 interativa do TranslationTool
;;; ============================================================================

(defun run-translation-tool-on-window (win ren res &key (initial-locale "pt") (max-frames nil))
  "Executa a interface tabular interativa do TranslationTool em uma janela/renderer SDL2 já aberta.
Suporta troca de idioma (`pt', `de', `fr', `sv'), rolagem por roda do mouse e
setas, edição inline via `SDL_TEXTINPUT' (Enter confirma, Esc cancela) e gravação
em disco pelo botão Save. Opcionalmente limita a execução a MAX-FRAMES (útil em testes)."
  (let* ((model (make-strings-model))
         (locales '("pt" "de" "fr" "sv"))
         (active-loc initial-locale)
         (scroll-row 0)
         (selected-row 0)
         (editing nil)
         (edit-buf "")
         (status-msg (format nil "Dir: ~A" (namestring (strings-model-working-dir model))))
         (running t)
         (mx 0) (my 0)
         (ev (make-sdl-event-buffer)))
    (dolist (lc locales) (strings-model-add-locale model lc))
    (unwind-protect
         (let ((frame 0))
           (loop while (and running (or (null max-frames) (< frame max-frames))) do
             (multiple-value-bind (ww wh) (sdl-get-window-size win)
               (let* ((rows (strings-model-rows model))
                      (nrows (length rows))
                      (table-y 44)
                      (row-h 22)
                      (table-h (max 100 (- wh 104)))
                      (vis-rows (max 1 (truncate table-h row-h))))
                 ;; Processa fila de eventos SDL2 (teclado, texto UTF-8, roda e cliques)
                 (loop while (sdl-poll-event ev) do
                   (let ((et (event-type ev)))
                     (cond
                       ((= et +sdl-event-quit+) (setf running nil))
                       ((= et +sdl-event-mousemotion+)
                        (setf mx (event-motion-x ev) my (event-motion-y ev)))
                       ((= et +sdl-event-mousewheel+)
                        (setf scroll-row (max 0 (min (max 0 (- nrows vis-rows))
                                                     (- scroll-row (* (event-wheel-y ev) 4))))))
                       ((= et +sdl-event-textinput+)
                        (when editing
                          (setf edit-buf (concatenate 'string edit-buf (event-text-string ev)))))
                       ((= et +sdl-event-keydown+)
                        (let ((sym (event-key-sym ev)))
                          (cond
                            (editing
                             (cond
                               ((= sym +sdlk-escape+)
                                (setf editing nil) (sdl-stop-text-input))
                               ((= sym +sdlk-return+)
                                (strings-model-set-value model selected-row active-loc edit-buf)
                                (setf editing nil
                                      status-msg "Updated cell (remember to Save)")
                                (sdl-stop-text-input))
                               ((= sym +sdlk-backspace+)
                                (when (> (length edit-buf) 0)
                                  (setf edit-buf (subseq edit-buf 0 (1- (length edit-buf))))))))
                            (t
                             (cond
                               ((= sym +sdlk-escape+) (setf running nil))
                               ((= sym +sdlk-up+)
                                (setf selected-row (max 0 (1- selected-row)))
                                (when (< selected-row scroll-row) (setf scroll-row selected-row)))
                               ((= sym +sdlk-down+)
                                (setf selected-row (min (1- nrows) (1+ selected-row)))
                                (when (>= selected-row (+ scroll-row vis-rows))
                                  (setf scroll-row (1+ (- selected-row vis-rows)))))
                               ((= sym +sdlk-return+)
                                (setf editing t
                                      edit-buf (strings-model-get-value model selected-row active-loc))
                                (sdl-start-text-input)))))))
                       ((and (= et +sdl-event-mousebuttondown+) (= (event-button-button ev) 1))
                        (let ((cx (event-button-x ev))
                              (cy (event-button-y ev)))
                          ;; Botões superiores de seleção de idioma
                          (loop for lc in locales
                                for idx from 0 do
                                  (when (point-in-rect-p cx cy (+ 12 (* idx 64)) 10 58 24)
                                    (when editing (setf editing nil) (sdl-stop-text-input))
                                    (setf active-loc lc)))
                          ;; Botão Salvar (grava todos os idiomas modificados)
                          (when (point-in-rect-p cx cy (- ww 200) 10 90 24)
                            (let ((n (strings-model-save model)))
                              (setf status-msg (format nil "Saved ~D .properties files." n))))
                          ;; Botão Fechar
                          (when (point-in-rect-p cx cy (- ww 102) 10 90 24)
                            (setf running nil))
                          ;; Clique em uma linha da tabela (coluna direita entra em edição inline)
                          (when (and (>= cy (+ table-y 22)) (< cy (+ table-y table-h)))
                            (let ((idx (+ scroll-row (truncate (- cy (+ table-y 22)) row-h))))
                              (when (and (<= 0 idx) (< idx nrows))
                                (setf selected-row idx)
                                (when (>= cx (truncate (* ww 2) 3))
                                  (setf editing t
                                        edit-buf (strings-model-get-value model idx active-loc))
                                  (sdl-start-text-input))))))))))

                 ;; Renderiza a interface do TranslationTool
                 (sdl-set-render-draw-color ren 34 38 44 255)
                 (sdl-render-clear ren)
                 ;; Barra superior com botões de idioma, instrução, Save e Close
                 (draw-bevel-box ren 0 0 ww 42 :bg-r 46 :bg-g 50 :bg-b 58)
                 (loop for lc in locales
                       for idx from 0 do
                         (draw-button res (+ 12 (* idx 64)) 10 58 24 (string-upcase lc)
                                      :active (string= lc active-loc)
                                      :hovered (point-in-rect-p mx my (+ 12 (* idx 64)) 10 58 24)))
                 (draw-text res "MicropolisCL Translation Tool (Click right column or press Enter to edit)"
                            280 14 :size 12 :r 215 :g 225 :b 240)
                 (draw-button res (- ww 200) 10 90 24 "Save" :accent t
                              :hovered (point-in-rect-p mx my (- ww 200) 10 90 24))
                 (draw-button res (- ww 102) 10 90 24 "Close"
                              :hovered (point-in-rect-p mx my (- ww 102) 10 90 24))

                 ;; Cabeçalho das 3 colunas da tabela
                 (let ((c1 (truncate ww 3))
                       (c2 (truncate (* ww 2) 3)))
                   (draw-bevel-box ren 8 table-y (- ww 16) 22 :bg-r 58 :bg-g 64 :bg-b 74)
                   (draw-text res "Bundle : Key" 14 (+ table-y 4) :size 12 :r 255 :g 240 :b 160)
                   (draw-text res "English (C)" (+ c1 8) (+ table-y 4) :size 12 :r 255 :g 240 :b 160)
                   (draw-text res (format nil "Locale (~A)" active-loc) (+ c2 8) (+ table-y 4)
                              :size 12 :r 130 :g 240 :b 150)

                   ;; Linhas visíveis (janela virtualizada a partir de scroll-row)
                   (dotimes (v (min vis-rows (- nrows scroll-row)))
                     (let* ((idx (+ scroll-row v))
                            (row (aref rows idx))
                            (ry (+ table-y 22 (* v row-h)))
                            (sel (= idx selected-row)))
                       (sdl-set-render-draw-color ren
                                                  (if sel 58 (if (evenp idx) 38 44))
                                                  (if sel 98 (if (evenp idx) 42 48))
                                                  (if sel 152 (if (evenp idx) 48 56)) 255)
                       (sdl-render-fill-rect ren 8 ry (- ww 16) (1- row-h))
                       (draw-text res (format nil "~A:~A" (string-row-bundle row) (string-row-key row))
                                  14 (+ ry 4) :size 11 :r 210 :g 220 :b 235 :max-w (- c1 20))
                       (draw-text res (strings-model-get-value model idx nil)
                                  (+ c1 8) (+ ry 4) :size 11 :r 225 :g 225 :b 230 :max-w (- c2 c1 16))
                       (let ((val (if (and editing sel)
                                      (concatenate 'string edit-buf "_")
                                      (strings-model-get-value model idx active-loc))))
                         (draw-text res val (+ c2 8) (+ ry 4) :size 11
                                    :r (if (and editing sel) 255 240)
                                    :g (if (and editing sel) 255 245)
                                    :b (if (and editing sel) 120 250)
                                    :max-w (- ww c2 20))))))

                 ;; Barra de status inferior (mensagem e posição da linha atual)
                 (draw-bevel-box ren 0 (- wh 32) ww 32 :bg-r 42 :bg-g 46 :bg-b 54)
                 (draw-text res status-msg 12 (- wh 22) :size 12 :r 195 :g 210 :b 225)
                 (draw-text res (format nil "Row ~D / ~D" (1+ selected-row) nrows)
                            (- ww 14) (- wh 22) :size 12 :r 200 :g 205 :b 215 :align :right)
                 (sdl-render-present ren)
                 (incf frame)
                 (sdl-delay 16)))))
      ;; Garante desativação do modo texto e liberação do buffer C de eventos
      (when editing (sdl-stop-text-input))
      (free-sdl-event-buffer ev)))
  t)

(defun run-translation-tool (&key (initial-locale "pt") (max-frames nil))
  "Ponto de entrada independente (standalone) para o TranslationTool em SDL2.
Inicializa SDL2, SDL2_image e SDL2_ttf, cria janela/renderer próprios, executa
`run-translation-tool-on-window' e libera todos os recursos com `unwind-protect'."
  (ensure-sdl2-libraries-loaded)
  (when (< (sdl-init (logior +sdl-init-video+ +sdl-init-timer+)) 0)
    (error "SDL_Init failed: ~A" (sdl-get-error)))
  (img-init +img-init-png+)
  (ttf-init)
  (let* ((win (sdl-create-window "MicropolisCL Translation Tool"
                                 +sdl-windowpos-centered+ +sdl-windowpos-centered+
                                 1100 720 (logior +sdl-window-shown+ +sdl-window-resizable+)))
         (ren (and win (sdl-create-renderer win)))
         (res (and ren (make-gui-resources ren :enable-audio nil))))
    (unwind-protect
         (run-translation-tool-on-window win ren res
                                         :initial-locale initial-locale
                                         :max-frames max-frames)
      (destroy-gui-resources res)
      (sdl-destroy-renderer ren)
      (sdl-destroy-window win)
      (ttf-quit)
      (img-quit)
      (sdl-quit))))

;; Instala o hook de inversão de dependência em `mp-gui:*translation-tool-hook*'
;; para habilitar o item Ajuda -> Ferramenta de Tradução na janela principal.
(setf *translation-tool-hook*
      (lambda (win ren res)
        (run-translation-tool-on-window win ren res)))
