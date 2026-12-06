;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Leitor de `.properties` e Repositório Orientado a Dados (`graphics/tiles.rc`)
;;;; ==========================================================================
;;;;
;;;; Papel na arquitetura:
;;;;   Este módulo espelha `Tiles.java` e `TileSpec.java` do MicropolisJ. Em
;;;;   vez de codificar manualmente todas as propriedades dos ~960 tiles do
;;;;   jogo no código-fonte, o Micropolis descreve cada tile declarativamente
;;;;   em `graphics/tiles.rc` (formato Java `.properties`): imagens, flags
;;;;   físicas (`bulldozable`, `noburn`, `conducts`, `overwater`, `zone`),
;;;;   comportamento (`behavior`), poluição, população, animação (`becomes`),
;;;;   transições de energia (`onpower`/`onshutdown`) e geometria de edifícios
;;;;   multi-tile (`building=WxH`, `building-part`).
;;;;
;;;;   Além do motor, `read-properties-file` é reutilizado pelo subsistema de
;;;;   internacionalização (`src/assets/i18n.lisp`) e pela ferramenta
;;;;   `MakeTiles` (`src/assets/make-tiles.lisp`).
;;;;
;;;; Conceitos de Common Lisp / SBCL aplicados:
;;;;
;;;; 1. Parser de arquivos `.properties` em ANSI CL puro:
;;;;    - Lê em UTF-8 via `with-open-file :external-format :utf-8`;
;;;;    - Ignora comentários iniciados por `#` ou `!`;
;;;;    - Suporta continuação de linha com barra invertida `\` no final
;;;;      (tratando corretamente números pares vs ímpares de barras invertidas);
;;;;    - Decodifica escapes (`\n`, `\r`, `\t`, `\f`, `\uXXXX` via
;;;;      `parse-integer :radix 16` + `code-char`) usando `with-output-to-string`.
;;;;
;;;; 2. Tabelas hash com `:test #'equal`:
;;;;    O teste padrão de `make-hash-table` em Common Lisp é `eql`, que compara
;;;;    identidade de ponteiro para strings. Para indexar chaves textuais (como
;;;;    nomes de propriedades e nomes de tiles), `:test #'equal` é obrigatório.
;;;;
;;;; 3. Scanner léxico (`%rc-scanner`) e herança recursiva de especificações:
;;;;    Cada entrada em `tiles.rc` mistura atributos entre parênteses —
;;;;    `(bulldozable)`, `(behavior=ROAD)` — e nomes de imagens separados por
;;;;    `|` ou `,`. Quando um atributo `(k)` também existe como chave pai no
;;;;    próprio `tiles.rc` (template compartilhado), `%load-tile-spec-str`
;;;;    herda recursivamente suas propriedades, evitando ciclos ao checar se
;;;;    `k` já estava presente na tabela de atributos.
;;;;
;;;; 4. Carregamento em duas passadas (*two-pass loading*) em `load-tiles-rc`:
;;;;    - Passada 1: instancia todos os `tile-spec` (ordenando primeiro as
;;;;      chaves numéricas contíguas 0, 1, 2, ... e depois templates nomeados,
;;;;      como em `Tiles.generateTileNames`), avalia herança recursiva e
;;;;      popula `*tiles*` e `*tiles-by-name*`.
;;;;    - Passada 2: resolve referências cruzadas (`becomes`, `onpower`,
;;;;      `onshutdown`, `building-part`) que podem apontar para tiles declarados
;;;;      mais adiante (*forward references*), constrói `building-info` e
;;;;      propaga o ponteiro `owner` e os deslocamentos `(offx, offy)` para
;;;;      todos os tiles periféricos de edifícios multi-tile.
;;;;
;;;; 5. Carregamento preguiçoso (*lazy loading*) e acesso O(1) inline:
;;;;    `*tiles*` começa `nil` e é carregado automaticamente na primeira chamada
;;;;    a `ensure-tiles-loaded`, `get-tile-spec` (declarada `inline`) ou
;;;;    `find-tile-spec`.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Leitor mínimo de Java `.properties` (UTF-8, comentários, continuações, escapes)
;;; ============================================================================

(defun %whitespace-char-p (ch)
  "Retorna T se o caractere CH for espaço em branco reconhecido pela
especificação de arquivos `.properties` do Java (espaço, tab, CR, LF ou FF)."
  (or (char= ch #\Space)
      (char= ch #\Tab)
      (char= ch #\Return)
      (char= ch #\Newline)
      (char= ch #\Page)))

(defun %unescape-properties-string (str)
  "Processa sequências de escape de arquivos Java `.properties` em STR
(`\\n`, `\\t`, `\\r`, `\\f`, `\\uXXXX` e `\\x` genérico), retornando a string
decodificada."
  (with-output-to-string (out)
    (let ((len (length str))
          (i 0))
      (loop while (< i len) do
        (let ((c (char str i)))
          (if (and (char= c #\\) (< (1+ i) len))
              (let ((next (char str (1+ i))))
                (incf i 2)
                (case next
                  (#\n (write-char #\Newline out))
                  (#\r (write-char #\Return out))
                  (#\t (write-char #\Tab out))
                  (#\f (write-char #\Page out))
                  (#\u
                   ;; Escape Unicode de 4 dígitos hexadecimais (\uXXXX).
                   (if (<= (+ i 4) len)
                       (let ((code (parse-integer str :start i :end (+ i 4) :radix 16)))
                         (write-char (code-char code) out)
                         (incf i 4))
                       (write-char #\u out)))
                  (otherwise (write-char next out))))
              (progn
                (write-char c out)
                (incf i))))))))

(defun %trailing-backslashes-odd-p (line)
  "Retorna T se LINE termina com um número ÍMPAR de barras invertidas `\\`,
indicando continuação lógica na linha seguinte do arquivo `.properties`
(um número par significa barras literais escapadas, sem continuação)."
  (let ((count 0))
    (loop for i from (1- (length line)) downto 0
          while (char= (char line i) #\\)
          do (incf count))
    (oddp count)))

(defun read-properties-file (pathname)
  "Lê um arquivo Java `.properties` em UTF-8 no caminho PATHNAME e retorna uma
tabela hash (`:test #'equal`) mapeando cada chave (string) ao seu valor (string)."
  (let ((table (make-hash-table :test #'equal)))
    (with-open-file (in pathname :direction :input :external-format :utf-8)
      (loop for raw-line = (read-line in nil nil)
            while raw-line do
              (let* ((line (string-right-trim '(#\Return) raw-line))
                     (trimmed (string-left-trim '(#\Space #\Tab #\Page) line)))
                (unless (or (zerop (length trimmed))
                            (char= (char trimmed 0) #\#)
                            (char= (char trimmed 0) #\!))
                  ;; Junta linhas continuadas por barra invertida no final,
                  ;; removendo espaços iniciais da linha seguinte (regra JDK).
                  (loop while (%trailing-backslashes-odd-p trimmed) do
                    (let ((next-raw (read-line in nil nil)))
                      (setf trimmed
                            (concatenate 'string
                                         (subseq trimmed 0 (1- (length trimmed)))
                                         (if next-raw
                                             (string-left-trim '(#\Space #\Tab #\Page)
                                                               (string-right-trim '(#\Return) next-raw))
                                             "")))))
                  ;; Separa chave e valor no primeiro '=', ':' ou espaço não escapado.
                  (let* ((len (length trimmed))
                         (pos 0)
                         (escaped nil))
                    (loop while (< pos len) do
                      (let ((c (char trimmed pos)))
                        (cond
                          (escaped (setf escaped nil) (incf pos))
                          ((char= c #\\) (setf escaped t) (incf pos))
                          ((or (char= c #\=) (char= c #\:) (%whitespace-char-p c))
                           (return))
                          (t (incf pos)))))
                    (let ((key (%unescape-properties-string (subseq trimmed 0 pos)))
                          (val-start pos))
                      ;; Avança espaços em branco logo após a chave.
                      (loop while (and (< val-start len)
                                       (%whitespace-char-p (char trimmed val-start)))
                            do (incf val-start))
                      ;; Consome separador opcional '=' ou ':' e espaços subsequentes.
                      (when (and (< val-start len)
                                 (or (char= (char trimmed val-start) #\=)
                                     (char= (char trimmed val-start) #\:)))
                        (incf val-start)
                        (loop while (and (< val-start len)
                                         (%whitespace-char-p (char trimmed val-start)))
                              do (incf val-start)))
                      (let ((val (%unescape-properties-string (subseq trimmed val-start))))
                        (setf (gethash key table) val))))))))
    table))

;;; ============================================================================
;;; Estruturas TileSpec e BuildingInfo
;;; ============================================================================

(defstruct building-info
  "Descreve a pegada retangular (`width` x `height`) de um edifício multi-tile
e o vetor linear `members` (em ordem linha-maior, `row * width + col`) contendo
os IDs de tile de cada célula que compõe a construção (`TileSpec.BuildingInfo`)."
  (width 0 :type fixnum)
  (height 0 :type fixnum)
  (members #() :type (simple-array (signed-byte 16) (*))))

(defstruct tile-spec
  "Especificação completa de um tile carregada de `graphics/tiles.rc` (`TileSpec.java`).
Armazena:
- `tile-number` e `name`: índice numérico no vetor `*tiles*` e chave original;
- `anim-next`, `on-power`, `on-shutdown`: ponteiros diretos para outros `tile-spec`
  resolvidos na Passada 2;
- flags físicas pré-computadas (`can-bulldoze`, `can-burn`, `can-conduct`,
  `over-water`, `zone`) para acesso O(1) sem consultar a hash de atributos;
- `owner`, `owner-offset-x`, `owner-offset-y`: vínculo de tiles periféricos ao
  tile-centro dono do edifício;
- `building-info`: geometria do edifício quando este tile é o centro da zona;
- `behavior`: keyword do comportamento de simulação (ex.: `:residential`, `:road`);
- `attributes`: tabela hash bruta chave->valor de todos os atributos herdados;
- `images`: lista ordenada de nomes de arquivos de imagem usados pelo `MakeTiles`."
  (tile-number 0 :type fixnum)
  (name "" :type string)
  (anim-next nil)
  (on-power nil)
  (on-shutdown nil)
  (can-bulldoze nil :type boolean)
  (can-burn t :type boolean)
  (can-conduct nil :type boolean)
  (over-water nil :type boolean)
  (zone nil :type boolean)
  (owner nil)
  (owner-offset-x 0 :type fixnum)
  (owner-offset-y 0 :type fixnum)
  (building-info nil)
  (behavior nil :type (or null keyword))
  (attributes (make-hash-table :test #'equal) :type hash-table)
  (images nil :type list))

(defun tile-spec-attribute (spec key)
  "Consulta o valor textual bruto do atributo KEY em SPEC (ou `nil` se ausente)."
  (gethash key (tile-spec-attributes spec)))

(defun tile-spec-boolean-attribute (spec key)
  "Retorna T se o atributo KEY em SPEC existir e for exatamente `\"true\"`."
  (let ((v (tile-spec-attribute spec key)))
    (and v (string= v "true"))))

(defun tile-spec-building-size (spec)
  "Retorna um `city-dimension` com a largura e altura do edifício de SPEC,
ou `nil` se SPEC não possuir `building-info`."
  (let ((bi (tile-spec-building-info spec)))
    (when bi
      (make-city-dimension (building-info-width bi)
                           (building-info-height bi)))))

(defun tile-spec-description-number (spec)
  "Retorna o índice numérico de descrição (ex.: `\"#12\"` -> `12`) usado pela
ferramenta Query. Se SPEC não definir `description`, delega recursivamente ao
seu `owner` (centro do edifício); caso contrário retorna `-1`."
  (let ((v (tile-spec-attribute spec "description")))
    (cond
      ((and v (> (length v) 1) (char= (char v 0) #\#))
       (parse-integer v :start 1))
      ((tile-spec-owner spec)
       (tile-spec-description-number (tile-spec-owner spec)))
      (t -1))))

(defun tile-spec-pollution-value (spec)
  "Retorna o valor inteiro de poluição emitido por SPEC. Se não estiver
definido diretamente em SPEC, herda do `owner`; o padrão é `0`."
  (let ((v (tile-spec-attribute spec "pollution")))
    (cond
      (v (parse-integer v))
      ((tile-spec-owner spec)
       (tile-spec-pollution-value (tile-spec-owner spec)))
      (t 0))))

(defun tile-spec-population (spec)
  "Retorna a população declarada no atributo `\"population\"` de SPEC (ou `0`)."
  (let ((v (tile-spec-attribute spec "population")))
    (if v (parse-integer v) 0)))

;;; ============================================================================
;;; Scanner léxico espelhando TileSpec.Scanner
;;; ============================================================================

(defstruct (%rc-scanner (:constructor %make-rc-scanner (str)))
  "Cursor léxico simples sobre uma string de especificação de `tiles.rc`,
mantendo a string `str` e o deslocamento atual `off`."
  (str "" :type string)
  (off 0 :type fixnum))

(defun %scan-skip-ws (sc)
  "Avança o cursor do scanner SC sobre quaisquer caracteres de espaço em branco."
  (let ((s (%rc-scanner-str sc))
        (len (length (%rc-scanner-str sc))))
    (loop while (and (< (%rc-scanner-off sc) len)
                     (%whitespace-char-p (char s (%rc-scanner-off sc))))
          do (incf (%rc-scanner-off sc)))))

(defun %scan-peek (sc)
  "Ignora espaços e retorna o próximo caractere sem consumi-lo (ou `nil` no fim)."
  (%scan-skip-ws sc)
  (if (< (%rc-scanner-off sc) (length (%rc-scanner-str sc)))
      (char (%rc-scanner-str sc) (%rc-scanner-off sc))
      nil))

(defun %scan-eat (sc ch)
  "Consome obrigatoriamente o caractere esperado CH após espaços, sinalizando
erro caso o caractere encontrado seja diferente."
  (%scan-skip-ws sc)
  (let ((actual (char (%rc-scanner-str sc) (%rc-scanner-off sc))))
    (unless (char= actual ch)
      (error "Expected ~S at offset ~D in ~S, got ~S"
             ch (%rc-scanner-off sc) (%rc-scanner-str sc) actual))
    (incf (%rc-scanner-off sc))))

(defun %scan-read-attr-key (sc)
  "Lê um identificador de chave de atributo composto por letras, dígitos e hífen (`-`)."
  (%scan-skip-ws sc)
  (let* ((s (%rc-scanner-str sc))
         (len (length s))
         (start (%rc-scanner-off sc)))
    (loop while (and (< (%rc-scanner-off sc) len)
                     (let ((c (char s (%rc-scanner-off sc))))
                       (or (char= c #\-) (alphanumericp c))))
          do (incf (%rc-scanner-off sc)))
    (when (/= (%rc-scanner-off sc) start)
      (subseq s start (%rc-scanner-off sc)))))

(defun %scan-read-string (sc)
  "Lê uma string de valor de atributo ou nome de imagem em `tiles.rc`.
Aceita tanto literais entre aspas duplas `\"...\"` quanto tokens sem aspas
delimitados por espaço, `)` ou `|`."
  (%scan-skip-ws sc)
  (let* ((s (%rc-scanner-str sc))
         (len (length s))
         (end-quote nil))
    (when (eql (%scan-peek sc) #\")
      (incf (%rc-scanner-off sc))
      (setf end-quote #\"))
    (let ((start (%rc-scanner-off sc)))
      (loop while (< (%rc-scanner-off sc) len) do
        (let ((c (char s (%rc-scanner-off sc))))
          (cond
            ((and end-quote (char= c end-quote))
             (let ((end (%rc-scanner-off sc)))
               (incf (%rc-scanner-off sc))
               (return-from %scan-read-string (subseq s start end))))
            ((and (null end-quote)
                  (or (%whitespace-char-p c) (char= c #\)) (char= c #\|)))
             (return-from %scan-read-string (subseq s start (%rc-scanner-off sc))))
            (t (incf (%rc-scanner-off sc))))))
      (subseq s start))))

(defun %behavior-string->keyword (str)
  "Converte um nome de comportamento de `tiles.rc` (ex.: `\"HOSPITAL_CHURCH\"`)
na keyword Lisp correspondente (`:HOSPITAL-CHURCH`), trocando `_` por `-`."
  (when str
    (intern (substitute #\- #\_ (string-upcase str)) :keyword)))

(defun %load-tile-spec-str (spec in-str recipe)
  "Analisa a string de definição IN-STR de `tiles.rc` e preenche SPEC.
Processa atributos `(chave)` / `(chave=valor)` e imagens separadas por `|` ou `,`.
Quando um atributo `k` ainda não foi visto em SPEC e existe como entrada em
RECIPE (template pai), aplica herança recursiva chamando `%load-tile-spec-str`
sobre o template. Ao final, materializa as flags booleanas e `behavior`."
  (let ((sc (%make-rc-scanner in-str)))
    (loop for ch = (%scan-peek sc)
          while ch do
            (cond
              ((char= ch #\()
               (%scan-eat sc #\()
               (let ((k (%scan-read-attr-key sc))
                     (v "true"))
                 (when (eql (%scan-peek sc) #\=)
                   (%scan-eat sc #\=)
                   (setf v (%scan-read-string sc)))
                 (%scan-eat sc #\))
                 ;; Verifica se o atributo já existe antes de sobrescrever:
                 ;; se for novo e houver um template com nome `k` em RECIPE,
                 ;; herda seus atributos recursivamente (evitando ciclos).
                 (multiple-value-bind (existing present-p)
                     (gethash k (tile-spec-attributes spec))
                   (declare (ignore existing))
                   (setf (gethash k (tile-spec-attributes spec)) v)
                   (unless present-p
                     (let ((sup (gethash k recipe)))
                       (when sup
                         (%load-tile-spec-str spec sup recipe)))))))
              ((or (char= ch #\|) (char= ch #\,))
               (%scan-eat sc ch))
              (t
               ;; Anexa a imagem no final preservando a ordem de composição de camadas.
               (let ((img (%scan-read-string sc)))
                 (setf (tile-spec-images spec)
                       (nconc (tile-spec-images spec) (list img))))))))
  ;; Sincroniza os slots tipados de acesso rápido a partir da hash de atributos.
  (setf (tile-spec-can-bulldoze spec) (tile-spec-boolean-attribute spec "bulldozable")
        (tile-spec-can-burn spec)     (not (tile-spec-boolean-attribute spec "noburn"))
        (tile-spec-can-conduct spec)  (tile-spec-boolean-attribute spec "conducts")
        (tile-spec-over-water spec)   (tile-spec-boolean-attribute spec "overwater")
        (tile-spec-zone spec)         (tile-spec-boolean-attribute spec "zone")
        (tile-spec-behavior spec)     (%behavior-string->keyword
                                       (tile-spec-attribute spec "behavior")))
  spec)

;;; ============================================================================
;;; Passada 2: resolução de referências cruzadas e geometria de edifícios
;;; ============================================================================

(defun %split-by-char (str delim)
  "Divide a string STR em uma lista de substrings separadas pelo caractere DELIM."
  (loop for start = 0 then (1+ pos)
        for pos = (position delim str :start start)
        collect (subseq str start pos)
        while pos))

(defun %resolve-building-info (spec)
  "Interpreta o atributo `\"building\"` (formato `\"WxH\"`, ex.: `\"3x3\"`) e
gera a estrutura `building-info` com todos os IDs de tiles membros.
Em Micropolis, edifícios com largura ou altura >= 3 (3x3, 4x4, 6x6) têm o
tile-centro posicionado em (1, 1) — não em (0, 0) — razão pela qual `start-tile`
é recuado em 1 coluna (quando `w >= 3`) e 1 linha (`w` tiles, quando `h >= 3`)."
  (let ((tmp (tile-spec-attribute spec "building")))
    (when tmp
      (let* ((parts (%split-by-char tmp #\x))
             (w (parse-integer (first parts)))
             (h (parse-integer (second parts)))
             (members (make-array (* w h) :element-type '(signed-byte 16)))
             (start-tile (tile-spec-tile-number spec)))
        (when (>= w 3) (decf start-tile))
        (when (>= h 3) (decf start-tile w))
        (dotimes (row h)
          (dotimes (col w)
            (setf (aref members (+ (* row w) col)) start-tile)
            (incf start-tile)))
        (setf (tile-spec-building-info spec)
              (make-building-info :width w :height h :members members))))))

(defun %resolve-tile-references (spec tile-map)
  "Resolve as referências simbólicas de SPEC usando TILE-MAP (`*tiles-by-name*`):
- `becomes` -> `tile-spec-anim-next` (próximo quadro de animação);
- `onpower` -> `tile-spec-on-power` (tile ao receber energia);
- `onshutdown` -> `tile-spec-on-shutdown` (tile ao perder energia);
- `building-part` (formato `\"owner,ox,oy\"`) -> ponteiro explícito de dono;
e, em seguida, calcula `building-info` caso SPEC seja centro de edifício."
  (let ((tmp (tile-spec-attribute spec "becomes")))
    (when tmp (setf (tile-spec-anim-next spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "onpower")))
    (when tmp (setf (tile-spec-on-power spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "onshutdown")))
    (when tmp (setf (tile-spec-on-shutdown spec) (gethash tmp tile-map))))
  (let ((tmp (tile-spec-attribute spec "building-part")))
    (when tmp
      (let ((parts (%split-by-char tmp #\,)))
        (unless (= (length parts) 3)
          (error "Invalid building-part specification: ~S" tmp))
        (let ((owner (gethash (first parts) tile-map))
              (ox (parse-integer (second parts)))
              (oy (parse-integer (third parts))))
          (assert owner)
          (assert (or (/= ox 0) (/= oy 0)))
          (setf (tile-spec-owner spec) owner
                (tile-spec-owner-offset-x spec) ox
                (tile-spec-owner-offset-y spec) oy)))))
  (%resolve-building-info spec))

(defun %digits-only-p (str)
  "Retorna T se STR não for vazia e contiver exclusivamente dígitos decimais (0-9)."
  (and (> (length str) 0)
       (every #'digit-char-p str)))

(defun generate-tile-names (recipe)
  "Retorna um vetor com os nomes das entradas de `tiles.rc` na mesma ordem de
`Tiles.generateTileNames`: primeiro as chaves inteiras contíguas `\"0\"`, `\"1\"`,
`\"2\"`, ..., garantindo que o índice no vetor coincida com o ID numérico do tile;
em seguida, as demais chaves (templates nomeados e extras)."
  (let* ((total (hash-table-count recipe))
         (names (make-array total :initial-element nil))
         (ntiles 0))
    ;; Fase 1: coleta a sequência contígua 0, 1, 2, ... enquanto existir em RECIPE.
    (loop for i from 0
          for key = (write-to-string i)
          while (nth-value 1 (gethash key recipe))
          do (setf (aref names ntiles) key)
             (incf ntiles))
    ;; Fase 2: anexa todas as chaves que não pertençam à faixa natural [0, natural-count).
    (let ((natural-count ntiles))
      (maphash (lambda (k v)
                 (declare (ignore v))
                 (unless (and (%digits-only-p k)
                              (let ((x (parse-integer k)))
                                (and (<= 0 x) (< x natural-count))))
                   (setf (aref names ntiles) k)
                   (incf ntiles)))
               recipe))
    names))

;;; ============================================================================
;;; Repositório global de tiles (*tiles* e *tiles-by-name*)
;;; ============================================================================

(defvar *tiles* nil
  "Vetor global de structs `tile-spec` indexado pelo número do tile (0..N-1).
Inicializado sob demanda por `load-tiles-rc` / `ensure-tiles-loaded`.")

(defvar *tiles-by-name* (make-hash-table :test #'equal)
  "Tabela hash (`:test #'equal`) mapeando nomes de entradas de `tiles.rc`
(strings) às respectivas structs `tile-spec`.")

(defun default-tiles-rc-path ()
  "Localiza `graphics/tiles.rc` relativamente ao diretório-fonte do sistema ASDF
`\"micropolis-cl/engine\"`, verificando os caminhos esperados no repositório."
  (let* ((sys-dir (asdf:system-source-directory "micropolis-cl/engine"))
         (candidates (list (merge-pathnames "../graphics/tiles.rc" sys-dir)
                           (merge-pathnames "assets/graphics/tiles.rc" sys-dir)
                           (merge-pathnames "graphics/tiles.rc" sys-dir))))
    (or (find-if #'probe-file candidates)
        (error "Could not locate graphics/tiles.rc in ~S" candidates))))

(defun load-tiles-rc (&optional (pathname (default-tiles-rc-path)))
  "Carregador em duas passadas de `graphics/tiles.rc` que popula `*tiles*` e
`*tiles-by-name*` e retorna o vetor `*tiles*`.
- Passada 1: cria cada `tile-spec` e avalia seus atributos + herança recursiva;
- Passada 2: resolve referências cruzadas (`becomes`, `onpower`, `onshutdown`,
  `building-part`) e propaga automaticamente `owner` e `(owner-offset-x, owner-offset-y)`
  para os tiles membros de cada edifício multi-tile."
  (let* ((recipe (read-properties-file pathname))
         (tile-names (generate-tile-names recipe))
         (count (length tile-names))
         (tiles-vec (make-array count :initial-element nil))
         (by-name (make-hash-table :test #'equal)))
    ;; Passada 1: analisa cada entrada com herança recursiva de templates.
    (dotimes (i count)
      (let* ((name (aref tile-names i))
             (raw-spec (gethash name recipe)))
        (when raw-spec
          (let ((spec (make-tile-spec :tile-number i :name name)))
            (%load-tile-spec-str spec raw-spec recipe)
            (setf (gethash name by-name) spec
                  (aref tiles-vec i) spec)))))
    ;; Passada 2: resolve referências entre tiles e propaga donos de edifícios.
    (dotimes (i count)
      (let ((spec (aref tiles-vec i)))
        (when spec
          (%resolve-tile-references spec by-name)
          (let ((bi (tile-spec-building-info spec)))
            (when bi
              (let ((w (building-info-width bi))
                    (h (building-info-height bi))
                    (members (building-info-members bi)))
                (dotimes (j (length members))
                  (let* ((tid (aref members j))
                         ;; Deslocamento relativo ao tile-centro do edifício:
                         ;; para dimensões >= 3, o centro está na coluna/linha 1.
                         (offx (+ (if (>= w 3) -1 0) (mod j w)))
                         (offy (+ (if (>= h 3) -1 0) (truncate j w)))
                         (member-spec (aref tiles-vec tid)))
                    (when (and member-spec
                               (null (tile-spec-owner member-spec))
                               (or (/= offx 0) (/= offy 0)))
                      (setf (tile-spec-owner member-spec) spec
                            (tile-spec-owner-offset-x member-spec) offx
                            (tile-spec-owner-offset-y member-spec) offy))))))))))
    (setf *tiles* tiles-vec
          *tiles-by-name* by-name)
    tiles-vec))

(defun ensure-tiles-loaded ()
  "Garante que `*tiles*` esteja carregado em memória (carregando `tiles.rc`
caso ainda seja `nil`) e retorna `*tiles*`."
  (unless *tiles*
    (load-tiles-rc))
  *tiles*)

(declaim (inline get-tile-spec))
(defun get-tile-spec (tile-number)
  "Retorna a `tile-spec` correspondente a TILE-NUMBER (já mascarado com
`+lomask+`) em tempo O(1), ou `nil` se estiver fora dos limites do vetor."
  (let ((tiles (or *tiles* (load-tiles-rc))))
    (when (and (<= 0 tile-number) (< tile-number (length tiles)))
      (aref tiles tile-number))))

(defun find-tile-spec (tile-name)
  "Busca uma `tile-spec` pelo seu nome textual TILE-NAME em `tiles.rc`."
  (ensure-tiles-loaded)
  (gethash tile-name *tiles-by-name*))
