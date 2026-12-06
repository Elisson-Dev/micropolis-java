;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Gerador Pseudoaleatório Compatível com java.util.Random (LCG de 48 bits)
;;;; ==========================================================================
;;;;
;;;; Papel na arquitetura:
;;;;   A simulação do MicropolisJ usa `java.util.Random` em quase todos os
;;;;   subsistemas (geração procedural de terreno, crescimento/degradação de
;;;;   zonas, simulação de tráfego, movimento de sprites e ocorrência de
;;;;   desastres). Qualquer diferença de 1 único bit na sequência pseudoaleatória
;;;;   causaria divergência em cascata em poucos ticks. Este módulo reproduz
;;;;   exatamente o algoritmo do JDK para garantir paridade determinística
;;;;   bit a bit (Golden Master) entre MicropolisJ e MicropolisCL.
;;;;
;;;; Algoritmo do java.util.Random (Gerador Linear Congruencial — LCG):
;;;;   - Estado interno: inteiro sem sinal de 48 bits (`seed`).
;;;;   - Embaralhamento inicial: `seed0 = (seed XOR 0x5DEECE66D) AND (2^48 - 1)`.
;;;;   - Passo de transição:
;;;;       `seed_{n+1} = (seed_n * 0x5DEECE66D + 0xB) AND (2^48 - 1)`.
;;;;   - Extração de bits (`next(bits)`): retorna os `bits` mais significativos
;;;;     de `seed_{n+1}`, isto é, `seed_{n+1} >>> (48 - bits)`, descartando os
;;;;     bits menos significativos que possuem período curto em LCGs.
;;;;
;;;; Conceitos de Common Lisp / SBCL aplicados:
;;;;   - `(unsigned-byte 48)` e `(declare (type ...))`: no SBCL de 64 bits, um
;;;;     inteiro de 48 bits cabe integralmente em um `fixnum` (sem alocação de
;;;;     *bignums* na heap), garantindo alto desempenho na geração de números.
;;;;   - `defstruct` com construtor privado `%make-java-random`: garante que
;;;;     toda instância criada pela API pública (`make-java-random`) passe pelo
;;;;     embaralhamento de semente (`%scramble-seed`).
;;;;   - `(declaim (inline jrand-next))`: orienta o compilador SBCL a expandir
;;;;     `jrand-next` diretamente no código dos chamadores, eliminando overhead
;;;;     de chamada no caminho quente da simulação.
;;;;   - Operações bit a bit: `logand` (AND), `logxor` (XOR), `logbitp` (testa
;;;;     um bit específico) e `ash` (*arithmetic shift*: deslocamento positivo
;;;;     vai para a esquerda `<<`; negativo vai para a direita `>>`).
;;;;   - Emulação de overflow de 32/64 bits: como Common Lisp tem inteiros de
;;;;     precisão arbitrária e nunca sofre *wrap-around* silencioso como `int`
;;;;     e `long` em Java, aplicamos máscaras (`#xFFFFFFFF` / `#xFFFFFFFFFFFFFFFF`)
;;;;     e conversão explícita de complemento de dois (`%u32->s32`) para replicar
;;;;     fielmente a aritmética da JVM.

(in-package #:micropolis-cl.engine)

;;; ---------------------------------------------------------------------------
;;; Constantes do LCG de 48 bits especificadas na documentação do JDK
;;; ---------------------------------------------------------------------------

;; Multiplicador LCG padrão do java.util.Random (25214903917 em decimal).
(defconstant +jrand-multiplier+ #x5DEECE66D)
;; Incremento (addend) LCG do java.util.Random (11 em decimal).
(defconstant +jrand-addend+ #xB)
;; Máscara de 48 bits: (2^48 - 1) = #xFFFFFFFFFFFF.
(defconstant +jrand-mask+ (1- (ash 1 48)))

;;; ---------------------------------------------------------------------------
;;; Estrutura de estado e inicialização de semente
;;; ---------------------------------------------------------------------------

(defstruct (java-random (:constructor %make-java-random (seed)))
  "Gerador pseudoaleatório determinístico compatível com java.util.Random (LCG de 48 bits).
Armazena apenas o estado interno `seed` já embaralhado no intervalo [0, 2^48 - 1]."
  (seed 0 :type (unsigned-byte 48)))

(defun %scramble-seed (seed)
  "Aplica o embaralhamento inicial de semente do java.util.Random:
`(seed XOR +jrand-multiplier+) AND +jrand-mask+`."
  (logand (logxor seed +jrand-multiplier+) +jrand-mask+))

(defun make-java-random (&optional (seed (get-internal-real-time)))
  "Cria um PRNG compatível com `java.util.Random` inicializado com SEED.
Quando SEED é omitida, usa o relógio interno de alta resolução do Lisp."
  (%make-java-random (%scramble-seed seed)))

(defun jrand-set-seed (rng seed)
  "Reinicia o estado interno de 48 bits de RNG para a semente SEED (equivalente
a `Random.setSeed(long)`) e retorna o próprio RNG."
  (setf (java-random-seed rng) (%scramble-seed seed))
  rng)

;;; ---------------------------------------------------------------------------
;;; Núcleo do LCG e conversão de complemento de dois
;;; ---------------------------------------------------------------------------

(declaim (inline jrand-next))
(defun jrand-next (rng bits)
  "Avança RNG em um passo do LCG e retorna um inteiro sem sinal de BITS bits
(1 <= BITS <= 32), equivalente ao método protegido `Random.next(int bits)`.
Extrai os BITS mais significativos dos 48 bits de estado via deslocamento à
direita `(ash next-seed (- bits 48))`."
  (declare (type java-random rng)
           (type (integer 1 32) bits))
  (let ((next-seed (logand (+ (* (java-random-seed rng) +jrand-multiplier+)
                              +jrand-addend+)
                           +jrand-mask+)))
    (setf (java-random-seed rng) next-seed)
    ;; Como (- bits 48) <= -16, `ash` desloca à direita (48 - bits) posições.
    (ash next-seed (- bits 48))))

(defun %u32->s32 (u)
  "Converte um inteiro sem sinal de 32 bits U em inteiro com sinal de 32 bits
no formato de complemento de dois (`int` do Java, intervalo [-2^31, 2^31 - 1])."
  (if (logbitp 31 u)
      (- u #x100000000)
      u))

;;; ---------------------------------------------------------------------------
;;; API pública espelhando os métodos de java.util.Random
;;; ---------------------------------------------------------------------------

(defun jrand-next-int (rng &optional bound)
  "Reproduz exatamente `java.util.Random.nextInt()` e `nextInt(int bound)`.
- Sem BOUND: retorna um `int` de 32 bits com sinal uniformemente distribuído.
- Com BOUND (> 0): retorna um inteiro no intervalo [0, BOUND), aplicando:
  1) Caminho rápido (fast path) para potências de 2, preservando os bits mais
     altos exatamente como o JDK: `(bound * next(31)) >> 31`;
  2) Amostragem por rejeição para os demais valores de BOUND, eliminando o
     viés de módulo ao replicar exatamente o teste de overflow de 32 bits com
     sinal do Java: `(bits - val + (bound - 1) < 0)`."
  (declare (type java-random rng))
  (if (null bound)
      (%u32->s32 (jrand-next rng 32))
      (progn
        (when (<= bound 0)
          (error "bound must be positive, got ~A" bound))
        ;; Fast path para potências de 2 (algoritmo exato do JDK).
        ;; Truque binário: `bound & -bound == bound` vale sse `bound` possui
        ;; exatamente um bit 1 (isto é, é potência exata de 2).
        (if (= bound (logand bound (- bound)))
            (ash (* bound (jrand-next rng 31)) -31)
            (loop
              (let* ((bits (jrand-next rng 31))
                     (val (mod bits bound)))
                (when (>= (+ (- bits val) (1- bound)) 0)
                  ;; Verifica overflow de 32 bits com sinal exatamente como em Java:
                  ;; em aritmética de precisão arbitrária do CL, `sum` nunca fica
                  ;; negativo; portanto mascaramos para 32 bits e checamos o bit 31
                  ;; (bit de sinal em complemento de dois). Se estiver ligado,
                  ;; houve overflow (equivalente a `< 0` em Java) e rejeitamos.
                  (let ((sum (+ (- bits val) (1- bound))))
                    (unless (logbitp 31 (logand sum #xFFFFFFFF))
                      (return val))))))))))

(defun jrand-next-long (rng)
  "Reproduz `java.util.Random.nextLong()`, retornando um inteiro com sinal de
64 bits. Replica fielmente a expressão Java `((long)(next(32)) << 32) + next(32)`,
onde a metade inferior `lo` é um `int` COM sinal estendido para 64 bits antes
da soma — motivo pelo qual se usa soma aritmética `+` em vez de `logior`."
  (let* ((hi (%u32->s32 (jrand-next rng 32)))
         (lo (%u32->s32 (jrand-next rng 32)))
         (raw (logand (+ (ash hi 32) lo) #xFFFFFFFFFFFFFFFF)))
    ;; Converte o resultado mascarado de 64 bits para complemento de dois com sinal.
    (if (logbitp 63 raw)
        (- raw #x10000000000000000)
        raw)))

(defun jrand-next-double (rng)
  "Reproduz `java.util.Random.nextDouble()`, retornando um `double-float`
IEEE-754 uniformemente distribuído no intervalo semiaberto [0.0d0, 1.0d0).
Combina 26 bits altos e 27 bits baixos (total de 53 bits de mantissa) e divide
por 2^53."
  (let ((hi (jrand-next rng 26))
        (lo (jrand-next rng 27)))
    (/ (float (+ (ash hi 27) lo) 1.0d0)
       (float (ash 1 53) 1.0d0))))

(defun jrand-next-boolean (rng)
  "Reproduz `java.util.Random.nextBoolean()`, consumindo 1 bit mais
significativo do LCG e retornando `t` ou `nil`."
  (/= 0 (jrand-next rng 1)))
