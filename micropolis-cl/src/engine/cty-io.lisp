;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ============================================================================
;;;; SERIALIZAÇÃO BINÁRIA DE ARQUIVOS .CTY (cty-io.lisp)
;;;; ============================================================================
;;;;
;;;; Papel do módulo:
;;;;   Implementa a leitura e gravação do formato binário clássico `.cty` de
;;;;   27.120 bytes originado no SimCity/Micropolis de 1989 e preservado no
;;;;   `Micropolis.java`, permitindo abrir cidades clássicas e salvar arquivos
;;;;   intercambiáveis byte a byte.
;;;;
;;;; Estrutura binária do formato `.cty` (sempre big-endian / ordem de rede):
;;;;
;;;;   [Opcional] Cabeçalho legado de 128 bytes (arquivos Macintosh antigos com
;;;;              27.248 bytes no total). Detectado automaticamente quando
;;;;              `(> (file-length in) +cty-standard-size+)`.
;;;;
;;;;   1. Históricos (6 × 240 × int16 = 2.880 bytes):
;;;;      Seis vetores consecutivos de 240 inteiros com sinal de 16 bits,
;;;;      na ordem fixa: residencial, comercial, industrial, criminalidade,
;;;;      poluição e finanças (`res`, `com`, `ind`, `crime`, `pollution`, `money`).
;;;;
;;;;   2. Seção `misc` (120 × int16 = 240 bytes):
;;;;      Metadados globais da cidade (populações, válvulas R/C/I, relógio
;;;;      `city-time` em `int32`, médias, fundos em `int32`, opções booleanas,
;;;;      imposto, velocidade e preenchimentos reservados).
;;;;      Destaque: os percentuais de financiamento de polícia, bombeiros e
;;;;      estradas (palavras 58..63) são gravados em **ponto fixo 16.16**
;;;;      (um `int32` onde `65536` representa `1.0`, ou seja, 100%).
;;;;
;;;;   3. Grade do mapa (120 × 100 × uint16 = 24.000 bytes):
;;;;      Armazenada em ordem **coluna-major (`X` externo, `Y` interno)** — o
;;;;      inverso da indexação linha-major `(aref grid y x)` usada em memória.
;;;;      Total padrão: 2.880 + 240 + 24.000 = **27.120 bytes**.
;;;;
;;;; Síntese e limpeza de bits de status legados:
;;;;   No Micropolis original em C, cada célula de 16 bits embutia 5 flags
;;;;   redundantes nos bits altos (`+zonebit+`, `+animbit+`, `+bullbit+`,
;;;;   `+burnbit+`, `+condbit+`), além do bit de energia `+pwrbit+`.
;;;;   - Na carga (`%load-map`), esses 5 bits derivados são limpos com
;;;;     `+cty-clear-bits-mask+`, pois o motor moderno deriva tais propriedades
;;;;     da tabela `tile-spec`.
;;;;   - Na gravação (`%write-map`), os 5 bits são sintetizados dinamicamente
;;;;     a partir de `tile-spec` e `tile-dozeable-at-p`, garantindo total
;;;;     retrocompatibilidade com leitores clássicos.
;;;;
;;;; Conceitos de Common Lisp destacados:
;;;;   - Operações de bit nativas: `ash` (deslocamento aritmético), `logior`,
;;;;     `logand`, `lognot`, `logbitp` (extensão de sinal em complemento de dois)
;;;;     e `ldb` com especificadores `(byte tamanho posição)` para fatiar
;;;;     inteiros em octetos big-endian sem aritmética propensa a erros.
;;;;   - Gerenciamento determinístico de recursos com `with-open-file` e
;;;;     `:element-type '(unsigned-byte 8)` para streams binários puros (o
;;;;     fechamento do arquivo é garantido mesmo em caso de exceção).

(in-package #:micropolis-cl.engine)

;;; Tamanho padrão em bytes de um arquivo `.cty` sem cabeçalho legado:
;;; 6*240*2 (históricos) + 120*2 (misc) + 120*100*2 (mapa) = 27.120 bytes.
(defconstant +cty-standard-size+ 27120)
;;; Tamanho do cabeçalho opcional presente em arquivos `.cty` legados do Mac.
(defconstant +cty-legacy-header-size+ 128)
;;; Máscara que remove os 5 bits de status redundantes ao carregar o mapa,
;;; preservando o ID do tile (10 bits inferiores) e o bit de energia (`+pwrbit+`).
(defconstant +cty-clear-bits-mask+
  (lognot (logior +zonebit+ +animbit+ +bullbit+ +burnbit+ +condbit+)))

;;; ============================================================================
;;; Auxiliares Binários Big-Endian (ash / ldb / complemento de dois)
;;; ============================================================================

(defun %read-be-u16 (stream)
  "Lê um inteiro sem sinal de 16 bits em ordem big-endian a partir de `STREAM`."
  (let ((b0 (read-byte stream))
        (b1 (read-byte stream)))
    (logior (ash b0 8) b1)))

(defun %read-be-s16 (stream)
  "Lê um inteiro com sinal de 16 bits (complemento de dois) em big-endian de `STREAM`."
  (let ((u (%read-be-u16 stream)))
    ;; Se o bit de sinal (bit 15) estiver ligado, converte de [32768..65535] para [-32768..-1].
    (if (logbitp 15 u) (- u 65536) u)))

(defun %read-be-s32 (stream)
  "Lê um inteiro com sinal de 32 bits (complemento de dois) em big-endian de `STREAM`."
  (let* ((b0 (read-byte stream))
         (b1 (read-byte stream))
         (b2 (read-byte stream))
         (b3 (read-byte stream))
         (u (logior (ash b0 24) (ash b1 16) (ash b2 8) b3)))
    ;; Se o bit de sinal (bit 31) estiver ligado, ajusta pelo módulo 2^32.
    (if (logbitp 31 u) (- u #x100000000) u)))

(defun %write-be-s16 (stream val)
  "Grava os 16 bits inferiores de `VAL` em ordem big-endian no fluxo binário `STREAM`.
Usa `(ldb (byte 8 pos) u)` para extrair o byte mais significativo e depois o menos significativo."
  (let ((u (logand val #xFFFF)))
    (write-byte (ldb (byte 8 8) u) stream)
    (write-byte (ldb (byte 8 0) u) stream)))

(defun %write-be-s32 (stream val)
  "Grava os 32 bits inferiores de `VAL` em ordem big-endian no fluxo binário `STREAM`."
  (let ((u (logand val #xFFFFFFFF)))
    (write-byte (ldb (byte 8 24) u) stream)
    (write-byte (ldb (byte 8 16) u) stream)
    (write-byte (ldb (byte 8 8) u) stream)
    (write-byte (ldb (byte 8 0) u) stream)))

;;; ============================================================================
;;; Leitores e Escritores de Seções (Históricos, Misc e Mapa)
;;; ============================================================================

(defun %load-history-array (vec stream)
  "Carrega 240 inteiros `int16` big-endian de `STREAM` para o vetor de histórico `VEC`."
  (dotimes (i 240)
    (setf (aref vec i) (%read-be-s16 stream))))

(defun %write-history-array (vec stream)
  "Serializa os 240 elementos de `VEC` como `int16` big-endian em `STREAM`."
  (dotimes (i 240)
    (%write-be-s16 stream (aref vec i))))

(defun %load-misc (city stream)
  "Lê a seção `misc` (120 palavras de 16 bits = 240 bytes) para os slots de `CITY`.
Inclui decodificação de percentuais em ponto fixo 16.16 (palavras 58..63) e a
sanitização defensiva de valores fora da faixa válida, igual a `Micropolis.loadMisc`."
  (let ((ev (city-evaluation city))
        (bg (city-budget city)))
    (%read-be-s16 stream) ; [0] reservado
    (%read-be-s16 stream) ; [1] externalMarket (ignorado)
    (setf (city-res-pop city) (%read-be-s16 stream)            ; [2]
          (city-com-pop city) (%read-be-s16 stream)            ; [3]
          (city-ind-pop city) (%read-be-s16 stream)            ; [4]
          (city-res-valve city) (%read-be-s16 stream)          ; [5]
          (city-com-valve city) (%read-be-s16 stream)          ; [6]
          (city-ind-valve city) (%read-be-s16 stream)          ; [7]
          (city-time city) (%read-be-s32 stream)               ; [8..9] int32
          (city-crime-ramp city) (%read-be-s16 stream)         ; [10]
          (city-pollute-ramp city) (%read-be-s16 stream)       ; [11]
          (city-land-value-average city) (%read-be-s16 stream) ; [12]
          (city-crime-average city) (%read-be-s16 stream)      ; [13]
          (city-pollution-average city) (%read-be-s16 stream)  ; [14]
          (city-game-level city) (%read-be-s16 stream)         ; [15]
          (eval-city-class ev) (%read-be-s16 stream)           ; [16]
          (eval-city-score ev) (%read-be-s16 stream))          ; [17]
    ;; [18..49] preenchimento legado não utilizado (32 palavras)
    (loop repeat (- 50 18) do (%read-be-s16 stream))
    (setf (city-budget-total-funds bg) (%read-be-s32 stream)   ; [50..51] int32
          (city-auto-bulldoze city) (/= 0 (%read-be-s16 stream)) ; [52]
          (city-auto-budget city) (/= 0 (%read-be-s16 stream))   ; [53]
          (city-auto-go city) (/= 0 (%read-be-s16 stream)))      ; [54]
    (%read-be-s16 stream) ; [55] userSoundOn (ignorado ao carregar)
    (let ((tax (%read-be-s16 stream))       ; [56] alíquota de imposto
          (speed-ord (%read-be-s16 stream))) ; [57] ordinal da velocidade
      (setf (city-tax city) tax
            (city-tax-effect city) tax
            (city-sim-speed city) (ordinal-to-speed speed-ord)))
    ;; [58..63] percentuais de financiamento em ponto fixo 16.16 (divisão por 2^16)
    (setf (city-police-percent city) (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0)
          (city-fire-percent city)   (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0)
          (city-road-percent city)   (/ (float (%read-be-s32 stream) 1.0d0) 65536.0d0))
    ;; [64..119] preenchimento final (56 palavras)
    (loop repeat (- 120 64) do (%read-be-s16 stream))
    ;; Sanitização defensiva idêntica à de Micropolis.loadMisc para arquivos corrompidos/antigos
    (when (< (city-time city) 0) (setf (city-time city) 0))
    (when (or (< (city-tax city) 0) (> (city-tax city) 20))
      (setf (city-tax city) 7
            (city-tax-effect city) 7))
    (when (or (< (city-game-level city) 0) (> (city-game-level city) 2))
      (setf (city-game-level city) 0))
    (when (or (< (eval-city-class ev) 0) (> (eval-city-class ev) 5))
      (setf (eval-city-class ev) 0))
    (when (or (< (eval-city-score ev) 1) (> (eval-city-score ev) 999))
      (setf (eval-city-score ev) 500))
    (setf (city-res-cap city) nil
          (city-com-cap city) nil
          (city-ind-cap city) nil)))

(defun %write-misc (city stream)
  "Serializa a seção `misc` (240 bytes) de `CITY` em `STREAM`, convertendo percentuais
de financiamento (`double-float`) de volta para ponto fixo 16.16 (`int32`)."
  (let ((ev (city-evaluation city))
        (bg (city-budget city)))
    (%write-be-s16 stream 0)
    (%write-be-s16 stream 0)
    (%write-be-s16 stream (city-res-pop city))
    (%write-be-s16 stream (city-com-pop city))
    (%write-be-s16 stream (city-ind-pop city))
    (%write-be-s16 stream (city-res-valve city))
    (%write-be-s16 stream (city-com-valve city))
    (%write-be-s16 stream (city-ind-valve city))
    (%write-be-s32 stream (city-time city))
    (%write-be-s16 stream (city-crime-ramp city))
    (%write-be-s16 stream (city-pollute-ramp city))
    (%write-be-s16 stream (city-land-value-average city))
    (%write-be-s16 stream (city-crime-average city))
    (%write-be-s16 stream (city-pollution-average city))
    (%write-be-s16 stream (city-game-level city))
    (%write-be-s16 stream (eval-city-class ev))
    (%write-be-s16 stream (eval-city-score ev))
    ;; [18..49] preenchimento zerado
    (loop repeat (- 50 18) do (%write-be-s16 stream 0))
    (%write-be-s32 stream (city-budget-total-funds bg))
    (%write-be-s16 stream (if (city-auto-bulldoze city) 1 0))
    (%write-be-s16 stream (if (city-auto-budget city) 1 0))
    (%write-be-s16 stream (if (city-auto-go city) 1 0))
    (%write-be-s16 stream 1) ; userSoundOn sempre gravado como 1 por compatibilidade
    (%write-be-s16 stream (city-tax city))
    (%write-be-s16 stream (speed-ordinal (city-sim-speed city)))
    ;; [58..63] codificação ponto fixo 16.16 (multiplicação por 2^16 truncada)
    (%write-be-s32 stream (truncate (* (city-police-percent city) 65536.0d0)))
    (%write-be-s32 stream (truncate (* (city-fire-percent city) 65536.0d0)))
    (%write-be-s32 stream (truncate (* (city-road-percent city) 65536.0d0)))
    ;; [64..119] preenchimento final zerado
    (loop repeat (- 120 64) do (%write-be-s16 stream 0))))

(defun %load-map (city stream)
  "Lê a grade do mapa (120×100 células) em ordem coluna-major (`X` externo, `Y` interno).
Limpa os 5 bits de status legados via `+cty-clear-bits-mask+` antes de gravar em `(aref grid y x)`."
  (let ((grid (city-map city)))
    (dotimes (x +default-width+)
      (dotimes (y +default-height+)
        (let* ((z (%read-be-u16 stream))
               (cleaned (logand z +cty-clear-bits-mask+)))
          (setf (aref grid y x) cleaned))))))

(defun %write-map (city stream)
  "Grava a grade do mapa (120×100 células) em ordem coluna-major (`X` externo, `Y` interno).
Sintetiza os 5 bits de status clássicos (`+condbit+`, `+burnbit+`, `+bullbit+`, `+animbit+`,
`+zonebit+`) em cada palavra de 16 bits para compatibilidade com implementações legadas."
  (let ((grid (city-map city)))
    (dotimes (x +default-width+)
      (dotimes (y +default-height+)
        (let* ((z (aref grid y x))
               (tid (logand z +lomask+)))
          (when (tile-conductive-p tid)     (setf z (logior z +condbit+)))
          (when (tile-combustible-p tid)    (setf z (logior z +burnbit+)))
          (when (tile-dozeable-at-p city x y) (setf z (logior z +bullbit+)))
          (when (tile-animated-p tid)       (setf z (logior z +animbit+)))
          (when (tile-zone-center-p tid)    (setf z (logior z +zonebit+)))
          (%write-be-s16 stream z))))))

;;; ============================================================================
;;; API Pública: load-city-stream / load-city-file / save-city-stream / save-city-file
;;; ============================================================================

(defun load-city-stream (city stream)
  "Carrega um fluxo binário `.cty` de 27.120 bytes em `CITY`.
Após ler históricos, seção `misc` e mapa, reconstrói o mapa de energia elétrica
(`check-power-map`) e notifica os ouvintes de mapa, demanda e finanças."
  (let ((hist (city-history city)))
    (%load-history-array (city-history-res hist) stream)
    (%load-history-array (city-history-com hist) stream)
    (%load-history-array (city-history-ind hist) stream)
    (%load-history-array (city-history-crime hist) stream)
    (%load-history-array (city-history-pollution hist) stream)
    (%load-history-array (city-history-money hist) stream)
    (%load-misc city stream)
    (%load-map city stream))
  (check-power-map city)
  (fire-whole-map-changed city)
  (fire-demand-changed city)
  (fire-funds-changed city)
  city)

(defun load-city-file (city pathname)
  "Carrega um arquivo `.cty` do disco em `CITY` usando `with-open-file` em modo binário.
Se o arquivo exceder 27.120 bytes, descarta automaticamente o cabeçalho legado de 128 bytes."
  (with-open-file (in pathname :direction :input :element-type '(unsigned-byte 8))
    (when (> (file-length in) +cty-standard-size+)
      (loop repeat +cty-legacy-header-size+ do (read-byte in)))
    (load-city-stream city in)))

(defun save-city-stream (city stream)
  "Serializa `CITY` em `STREAM` no formato binário `.cty` big-endian clássico de 27.120 bytes."
  (let ((hist (city-history city)))
    (%write-history-array (city-history-res hist) stream)
    (%write-history-array (city-history-com hist) stream)
    (%write-history-array (city-history-ind hist) stream)
    (%write-history-array (city-history-crime hist) stream)
    (%write-history-array (city-history-pollution hist) stream)
    (%write-history-array (city-history-money hist) stream)
    (%write-misc city stream)
    (%write-map city stream))
  city)

(defun save-city-file (city pathname)
  "Grava `CITY` em `PATHNAME` no formato `.cty` big-endian clássico de 27.120 bytes.
Cria o arquivo se não existir ou sobrescreve integralmente (`:if-exists :supersede`)."
  (with-open-file (out pathname
                       :direction :output
                       :if-exists :supersede
                       :if-does-not-exist :create
                       :element-type '(unsigned-byte 8))
    (save-city-stream city out)))
