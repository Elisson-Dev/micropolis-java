;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Internacionalização (i18n), Formatação, ColorParser e Preferências
;;;; ==========================================================================
;;;;
;;;; Este módulo implementa a infraestrutura de recursos textuais, caminhos de
;;;; ativos, formatação localizada e persistência de preferências do MicropolisCL.
;;;;
;;;; Conceitos-chave de Common Lisp / ASDF / domínio presentes neste arquivo:
;;;;
;;;; 1. Resolução portátil de diretórios via `asdf:system-source-directory`:
;;;;    - Em vez de depender do diretório de trabalho atual (`*default-pathname-defaults*`),
;;;;      `project-root-dir` consulta a localização do sistema ASDF
;;;;      `"micropolis-cl/assets"` e navega ao diretório-pai para localizar
;;;;      `strings/`, `graphics/` e `resources/` compartilhados com o MicropolisJ.
;;;;
;;;; 2. Sistema de i18n com 5 idiomas, fallback em inglês e overlay do usuário:
;;;;    - Suporta `en`, `pt-BR`, `de`, `fr` e `sv` nos 4 bundles originais
;;;;      (`GuiStrings`, `CityStrings`, `CityMessages`, `StatusMessages`).
;;;;    - Carrega sempre o arquivo base em inglês (`.properties`) e sobrescreve
;;;;      apenas as chaves presentes no idioma alvo, garantindo que chaves novas
;;;;      ou ausentes nunca deixem a interface sem texto.
;;;;    - Prioriza um overlay editável pelo usuário em
;;;;      `~/micropolis-translations/micropolisj/` (usado pela ferramenta de
;;;;      tradução) antes dos arquivos `.properties` e `.utf8` do repositório.
;;;;
;;;; 3. Parsing seguro de cores (`parse-color`) com `*read-eval* nil`:
;;;;    - Implementa o equivalente de `ColorParser.java` (`#RRGGBB` e
;;;;      `rgba(r,g,b,a)`). Ao ler o componente alfa em ponto flutuante com
;;;;      `read-from-string` (e também ao ler `prefs.sexp`), vincula
;;;;      `(let ((*read-eval* nil)) ...)` para desabilitar a macro de leitor `#.`
;;;;      e impedir execução arbitrária de código Lisp durante a leitura de dados.
;;;;
;;;; 4. Persistência de preferências em S-expressions (`prefs.sexp`):
;;;;    - Armazena uma property list (plist) simples em
;;;;      `~/.config/micropolis-cl/prefs.sexp` usando `prin1` e `read`, tirando
;;;;      proveito da homoiconicidade de Common Lisp sem bibliotecas externas de
;;;;      JSON/YAML.

(defpackage #:micropolis-cl.assets
  (:use #:cl #:micropolis-cl.engine #:micropolis-cl.sdl2)
  (:nicknames #:mp-assets)
  (:documentation "Gerenciamento de caminhos de ativos, internacionalização (i18n) em 5 idiomas, formatação de datas/valores/cores, preferências do usuário e geração de atlas de tiles (`make-tiles`).")
  (:export
   ;; Resolução de caminhos de diretórios e fontes
   #:project-root-dir
   #:strings-dir
   #:graphics-dir
   #:resources-dir
   #:built-tiles-dir
   #:default-font-path

   ;; Internacionalização (i18n) e formatação
   #:+supported-languages+
   #:*current-language*
   #:load-language
   #:gui-str
   #:city-str
   #:city-msg-str
   #:status-str
   #:format-funds
   #:format-game-date
   #:format-integer-with-commas
   #:parse-color
   #:keyword->java-enum-name

   ;; Persistência de preferências do usuário
   #:prefs-path
   #:load-preferences
   #:save-preferences
   #:get-pref
   #:set-pref

   ;; Pipeline de construção de atlas de tiles (MakeTiles)
   #:generate-tile-atlas
   #:build-all-tile-atlases
   #:ensure-tile-atlases-built))

(in-package #:micropolis-cl.assets)

;;; ============================================================================
;;; Resolução de diretórios de ativos e fonte TrueType padrão
;;; ============================================================================

(defun project-root-dir ()
  "Retorna o diretório-raiz do repositório pai contendo `graphics/`, `resources/` e `strings/`,
resolvido de forma independente do diretório corrente via `asdf:system-source-directory`."
  (let* ((cl-dir (asdf:system-source-directory "micropolis-cl/assets"))
         (parent (truename (merge-pathnames "../" cl-dir))))
    parent))

(defun strings-dir ()
  "Retorna o pathname do diretório `strings/` com os arquivos `.properties` e `.utf8` de i18n."
  (merge-pathnames "strings/" (project-root-dir)))

(defun graphics-dir ()
  "Retorna o pathname do diretório `graphics/` contendo `tiles.rc` e as spritesheets PNG originais."
  (merge-pathnames "graphics/" (project-root-dir)))

(defun resources-dir ()
  "Retorna o pathname do diretório `resources/` contendo sprites de objetos, ícones de UI e sons WAV."
  (merge-pathnames "resources/" (project-root-dir)))

(defun built-tiles-dir ()
  "Retorna o pathname do diretório `build-assets/` onde os atlas compilados (`sm`, `8x8`, `16x16`, `32x32`) são salvos."
  (merge-pathnames "build-assets/" (asdf:system-source-directory "micropolis-cl/assets")))

(defun default-font-path ()
  "Localiza a primeira fonte TrueType sans-serif disponível nos caminhos padrão do Linux.
Sinaliza erro se nenhuma das fontes candidatas existir no sistema."
  (or (find-if #'probe-file
               '("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
                 "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"
                 "/usr/share/fonts/truetype/freefont/FreeSans.ttf"
                 "/usr/share/fonts/TTF/DejaVuSans.ttf"))
      (error "No TrueType font found on system")))

;;; ============================================================================
;;; Idiomas suportados e armazenamento dos bundles de tradução
;;; ============================================================================

(defparameter +supported-languages+
  '(("en"    . "English")
    ("pt-BR" . "Português (Brasil)")
    ("de"    . "Deutsch")
    ("fr"    . "Français")
    ("sv"    . "Svenska"))
  "Lista associativa (alist) dos 5 idiomas suportados no formato `(código . nome-exibição)`.")

(defvar *current-language* "en"
  "Código do idioma atualmente ativo (ex.: `\"en\"`, `\"pt-BR\"`, `\"de\"`, `\"fr\"`, `\"sv\"`).")

(defvar *gui-strings* nil
  "Tabela hash contendo as strings carregadas do bundle `GuiStrings` (menus, diálogos, botões e ferramentas).")

(defvar *city-strings* nil
  "Tabela hash contendo as strings carregadas do bundle `CityStrings` (problemas, classes de cidade e dificuldades).")

(defvar *city-msg-strings* nil
  "Tabela hash contendo as strings carregadas do bundle `CityMessages` (notícias, avisos e desastres).")

(defvar *status-strings* nil
  "Tabela hash contendo as strings carregadas do bundle `StatusMessages` (inspeção de zonas e níveis de status).")

(defun %normalize-lang-suffix (lang-code)
  "Normaliza um código de idioma (como `\"pt-BR\"`, `\"pt_BR\"` ou `\"en-US\"`) para o sufixo
de arquivo usado em `strings/` (`\"pt\"`, `\"de\"`, `\"fr\"`, `\"sv\"`) ou NIL para o inglês base."
  (let ((c (string-downcase (string-trim '(#\Space #\Tab) (or lang-code "")))))
    (cond
      ((or (string= c "") (string= c "en") (uiop:string-prefix-p "en-" c) (uiop:string-prefix-p "en_" c))
       nil)
      ((or (string= c "pt") (uiop:string-prefix-p "pt-" c) (uiop:string-prefix-p "pt_" c))
       "pt")
      ((or (string= c "de") (uiop:string-prefix-p "de-" c)) "de")
      ((or (string= c "fr") (uiop:string-prefix-p "fr-" c)) "fr")
      ((or (string= c "sv") (uiop:string-prefix-p "sv-" c)) "sv")
      (t c))))

(defun %load-bundle-with-fallback (bundle-name lang-code)
  "Carrega o bundle BUNDLE-NAME em inglês como base e aplica sobreposição (overlay) do idioma LANG-CODE.
Ordem de precedência do overlay:
1. `~/micropolis-translations/micropolisj/<bundle>_<sufixo>.properties` (traduções customizadas do usuário)
2. `strings/<bundle>_<sufixo>.properties`
3. `strings/<bundle>_<sufixo>.utf8`"
  (let* ((dir (strings-dir))
         (base-file (merge-pathnames (format nil "~A.properties" bundle-name) dir))
         (result (read-properties-file base-file))
         (suffix (%normalize-lang-suffix lang-code)))
    (when suffix
      (let* ((cand1 (merge-pathnames (format nil "~A_~A.properties" bundle-name suffix) dir))
             (cand2 (merge-pathnames (format nil "~A_~A.utf8" bundle-name suffix) dir))
             (user-dir (merge-pathnames "micropolis-translations/micropolisj/" (user-homedir-pathname)))
             (cand-user (merge-pathnames (format nil "~A_~A.properties" bundle-name suffix) user-dir))
             (file (or (and (probe-file cand-user) cand-user)
                       (and (probe-file cand1) cand1)
                       (and (probe-file cand2) cand2))))
        (when file
          (let ((overlay (read-properties-file file)))
            (maphash (lambda (k v) (setf (gethash k result) v)) overlay)))))
    result))

(defun load-language (&optional (lang-code "en"))
  "Carrega os 4 bundles de i18n (`GuiStrings`, `CityStrings`, `CityMessages` e `StatusMessages`)
para LANG-CODE, com fallback automático para inglês em chaves ausentes."
  (let ((code (if (or (null lang-code) (string= lang-code "")) "en" lang-code)))
    (setf *current-language* code
          *gui-strings*      (%load-bundle-with-fallback "GuiStrings" code)
          *city-strings*     (%load-bundle-with-fallback "CityStrings" code)
          *city-msg-strings* (%load-bundle-with-fallback "CityMessages" code)
          *status-strings*   (%load-bundle-with-fallback "StatusMessages" code))
    code))

(defun %ensure-i18n ()
  "Garante carregamento preguiçoso (lazy) dos bundles de tradução antes da primeira consulta."
  (unless *gui-strings*
    (load-language *current-language*)))

(defun gui-str (key &optional (default key))
  "Consulta a chave KEY no bundle `GuiStrings`, retornando DEFAULT (ou a própria KEY) se ausente."
  (%ensure-i18n)
  (or (gethash key *gui-strings*) default))

(defun city-str (key &optional (default key))
  "Consulta a chave KEY no bundle `CityStrings`, retornando DEFAULT se ausente."
  (%ensure-i18n)
  (or (gethash key *city-strings*) default))

(defun city-msg-str (key &optional (default key))
  "Consulta a chave KEY no bundle `CityMessages`, retornando DEFAULT se ausente."
  (%ensure-i18n)
  (or (gethash key *city-msg-strings*) default))

(defun status-str (key &optional (default key))
  "Consulta a chave KEY no bundle `StatusMessages`, retornando DEFAULT se ausente."
  (%ensure-i18n)
  (or (gethash key *status-strings*) default))

(defun keyword->java-enum-name (kw)
  "Converte uma keyword Lisp em estilo kebab-case para o nome de enum Java correspondente
(por exemplo, `:POPDEN-OVERLAY` -> `\"POPDEN_OVERLAY\"`), usado na composição de chaves de i18n."
  (substitute #\_ #\- (string-upcase (symbol-name kw))))

;;; ============================================================================
;;; Utilitários de formatação (fundos, data do jogo, separador de milhar e ColorParser)
;;; ============================================================================

(defun format-integer-with-commas (n)
  "Formata o inteiro N (positivo ou negativo) inserindo vírgulas a cada 3 dígitos (ex.: `12345` -> `\"12,345\"`)."
  (let* ((neg (< n 0))
         (s (write-to-string (abs n)))
         (len (length s)))
    (with-output-to-string (out)
      (when neg (write-char #\- out))
      (loop for i from 0 below len do
        (when (and (> i 0) (= (mod (- len i) 3) 0))
          (write-char #\, out))
        (write-char (char s i) out)))))

(defun format-funds (amount)
  "Formata um valor monetário AMOUNT com prefixo `$` e separadores de milhar."
  (format nil "$~A" (format-integer-with-commas amount)))

;; Vetores de abreviações de meses por idioma para exibição da data simulada.
(defparameter +month-names-en+
  #("Jan" "Feb" "Mar" "Apr" "May" "Jun" "Jul" "Aug" "Sep" "Oct" "Nov" "Dec")
  "Abreviações dos 12 meses em inglês.")
(defparameter +month-names-pt+
  #("Jan" "Fev" "Mar" "Abr" "Mai" "Jun" "Jul" "Ago" "Set" "Out" "Nov" "Dez")
  "Abreviações dos 12 meses em português.")
(defparameter +month-names-de+
  #("Jan" "Feb" "Mär" "Apr" "Mai" "Jun" "Jul" "Aug" "Sep" "Okt" "Nov" "Dez")
  "Abreviações dos 12 meses em alemão.")
(defparameter +month-names-fr+
  #("Jan" "Fév" "Mar" "Avr" "Mai" "Juin" "Juil" "Aoû" "Sep" "Oct" "Nov" "Déc")
  "Abreviações dos 12 meses em francês.")
(defparameter +month-names-sv+
  #("Jan" "Feb" "Mar" "Apr" "Maj" "Jun" "Jul" "Aug" "Sep" "Okt" "Nov" "Dec")
  "Abreviações dos 12 meses em sueco.")

(defun format-game-date (city-time)
  "Formata `city-time` (48 ticks por ano, 4 ticks por mês, iniciando em Jan 1900)
como `\"MMM AAAA\"` usando o idioma atualmente carregado em `*current-language*`."
  (let* ((year (+ 1900 (truncate city-time 48)))
         (month-idx (mod (truncate (mod city-time 48) 4) 12))
         (suffix (%normalize-lang-suffix *current-language*))
         (months (cond ((equal suffix "pt") +month-names-pt+)
                       ((equal suffix "de") +month-names-de+)
                       ((equal suffix "fr") +month-names-fr+)
                       ((equal suffix "sv") +month-names-sv+)
                       (t +month-names-en+))))
    (format nil "~A ~D" (aref months month-idx) year)))

(defun parse-color (str)
  "Equivalente a `ColorParser.java`: interpreta strings `#RRGGBB` ou `rgba(r,g,b,a)` e retorna
`(values r g b a)` com componentes em 0..255. Usa `*read-eval* nil` ao ler o canal alfa
em ponto flutuante para impedir execução de código via macro de leitor `#.`."
  (let ((s (string-trim '(#\Space #\Tab) (or str ""))))
    (cond
      ((and (= (length s) 7) (char= (char s 0) #\#))
       (values (parse-integer s :start 1 :end 3 :radix 16)
               (parse-integer s :start 3 :end 5 :radix 16)
               (parse-integer s :start 5 :end 7 :radix 16)
               255))
      ((and (uiop:string-prefix-p "rgba(" s)
            (char= (char s (1- (length s))) #\)))
       (let* ((inner (subseq s 5 (1- (length s))))
              (parts (loop for start = 0 then (1+ pos)
                           for pos = (position #\, inner :start start)
                           collect (string-trim '(#\Space #\Tab) (subseq inner start pos))
                           while pos))
              (r (parse-integer (first parts)))
              (g (parse-integer (second parts)))
              (b (parse-integer (third parts)))
              (af (let ((*read-eval* nil)) (read-from-string (fourth parts))))
              (a (min 255 (max 0 (floor (* (float af 1.0d0) 256.0d0))))))
         (values r g b a)))
      (t (values 255 255 255 255)))))

;;; ============================================================================
;;; Preferências do Usuário (`~/.config/micropolis-cl/prefs.sexp`)
;;; ============================================================================

(defvar *prefs* nil
  "Cache em memória da plist de preferências persistida em `~/.config/micropolis-cl/prefs.sexp`.")

(defun prefs-path ()
  "Retorna o pathname do arquivo de preferências do usuário (`~/.config/micropolis-cl/prefs.sexp`)."
  (merge-pathnames ".config/micropolis-cl/prefs.sexp" (user-homedir-pathname)))

(defun load-preferences ()
  "Carrega a plist de preferências de `prefs.sexp` com `*read-eval* nil` por segurança.
Em caso de arquivo inexistente ou corrompido, inicializa com os padrões (`pt-BR` e áudio ativado)."
  (let ((p (prefs-path)))
    (setf *prefs*
          (if (probe-file p)
              (handler-case
                  (with-open-file (in p :direction :input :external-format :utf-8)
                    (let ((*read-eval* nil))
                      (read in nil '(:language "pt-BR" :enable-sounds t))))
                (error () '(:language "pt-BR" :enable-sounds t)))
              (list :language "pt-BR" :enable-sounds t)))
    *prefs*))

(defun save-preferences ()
  "Grava a plist `*prefs*` como S-expression UTF-8 em `prefs.sexp`, criando diretórios pais se necessário."
  (let ((p (prefs-path)))
    (ensure-directories-exist p)
    (with-open-file (out p :direction :output :if-exists :supersede
                           :if-does-not-exist :create :external-format :utf-8)
      (prin1 *prefs* out)
      (terpri out))))

(defun get-pref (key &optional default)
  "Obtém o valor associado à chave KEY na plist de preferências (carregando do disco se necessário)."
  (unless *prefs* (load-preferences))
  (getf *prefs* key default))

(defun set-pref (key value)
  "Atualiza a chave KEY com VALUE na plist de preferências e persiste imediatamente em disco."
  (unless *prefs* (load-preferences))
  (setf (getf *prefs* key) value)
  (save-preferences)
  value)
