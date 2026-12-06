;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Annual city evaluation matching CityEval.java.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO — AVALIAÇÃO ANUAL DA CIDADE
;;;; ==========================================================================
;;;;
;;;; 1. Domínio e algoritmo:
;;;;    Uma vez por ano simulado, `run-city-evaluation` avalia o desempenho da
;;;;    administração municipal (ou reinicia os indicadores via `eval-init` se
;;;;    a população total for zero) em cinco estágios:
;;;;    - Valor patrimonial (`%eval-calculate-ass-value`):
;;;;      Soma ponderada de toda a infraestrutura pública e viária (estradas,
;;;;      trilhos, delegacias, bombeiros, hospitais, estádios, portos,
;;;;      aeroportos e usinas), escalada por 1000 para unidades monetárias.
;;;;    - População e classificação de porte (`%eval-do-pop-num`):
;;;;      Registra a população atual, a variação anual (`delta-city-pop`) e
;;;;      enquadra a cidade em 6 classes de porte (0 a 5, de Aldeia até
;;;;      Megalópole acima de 500.000 habitantes).
;;;;    - Votação estocástica de problemas (`%eval-do-problems` /
;;;;      `%eval-vote-problems`):
;;;;      Calcula a severidade dos 7 problemas urbanos (`:crime`, `:pollution`,
;;;;      `:housing`, `:taxes`, `:traffic`, `:unemployment`, `:fire`) e simula
;;;;      uma enquete cíclica de até 600 tentativas, encerrando assim que 100
;;;;      votos forem registrados (cada tentativa vota se `rand(0..300)` for
;;;;      menor que a severidade do problema). Os até 4 problemas mais votados
;;;;      (com votos > 0) compõem `eval-problem-order`.
;;;;    - Pontuação global suavizada (`%eval-calculate-score`, faixa 0..1000):
;;;;      Converte a soma dos problemas em uma nota base de 0 a 1000 e aplica
;;;;      penalidades multiplicativas e aditivas (tetos RCI, financiamento de
;;;;      estradas/polícia/bombeiros, válvulas negativas abaixo de -1000,
;;;;      variação populacional, incêndios, impostos e proporção de zonas
;;;;      energizadas). Por fim, suaviza a nota com média aritmética 50/50
;;;;      entre a pontuação anterior e a nova (`jround((old + z) / 2)`).
;;;;    - Pesquisa de aprovação (`%eval-do-votes`):
;;;;      Simula 100 cidadãos; cada um aprova ("sim") se `rand(0..1000) < score`
;;;;      e desaprova ("não") caso contrário.
;;;;
;;;; 2. Conceitos de Common Lisp utilizados neste arquivo:
;;;;    - Tabelas hash com `:test #'eq`: ideais para chaves *keyword* (como
;;;;      `:crime` e `:traffic`), comparando identidade de ponteiro em O(1).
;;;;    - `maphash` com `(declare (ignore k))`: percorre todos os pares chave/valor
;;;;      suprimindo avisos do compilador para variáveis intencionalmente não usadas.
;;;;    - `coerce` de lista para vetor: garante acesso indexado O(1) durante as
;;;;      até 600 iterações da votação estocástica.
;;;;    - `stable-sort` sobre `(copy-list +city-problems+)`: em Common Lisp,
;;;;      `sort` e `stable-sort` são destrutivos; copiar a lista antes preserva
;;;;      a constante `+city-problems+` intacta e mantém a ordem de desempate.
;;;;    - `loop` com cláusulas combinadas (`for`, `below`, `while`, `collect` e
;;;;      `repeat`) e aritmética `double-float` (`1.0d0`, `0.85d0`).

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Inicialização, Valor Patrimonial e Porte Populacional
;;; ============================================================================

(defun eval-init (city)
  "Reinicializa todos os campos de `city-evaluation` para o estado padrão de
uma cidade sem população (pontuação inicial neutra de 500 pontos e tabela de
votos vazia)."
  (let ((ev (city-evaluation city)))
    (setf (eval-city-yes ev) 0
          (eval-city-no ev) 0
          (eval-city-ass-value ev) 0
          (eval-city-class ev) 0
          (eval-city-score ev) 500
          (eval-delta-city-score ev) 0
          (eval-problem-order ev) nil)
    (clrhash (eval-problem-votes ev))))

(defun %eval-calculate-ass-value (city)
  "Calcula o valor patrimonial estimado (`eval-city-ass-value`) de CITY como
a soma ponderada da infraestrutura municipal multiplicada por 1000."
  (let ((z 0))
    ;; Pesos unitários de cada categoria de infraestrutura (em milhares)
    (incf z (* (city-road-total city) 5))
    (incf z (* (city-rail-total city) 10))
    (incf z (* (city-police-count city) 1000))
    (incf z (* (city-fire-station-count city) 1000))
    (incf z (* (city-hospital-count city) 400))
    (incf z (* (city-stadium-count city) 3000))
    (incf z (* (city-seaport-count city) 5000))
    (incf z (* (city-airport-count city) 10000))
    (incf z (* (city-coal-count city) 3000))
    (incf z (* (city-nuclear-count city) 6000))
    (setf (eval-city-ass-value (city-evaluation city)) (* z 1000))))

(defun %eval-do-pop-num (city)
  "Atualiza a população registrada na avaliação, sua variação anual
(`eval-delta-city-pop`) e a classe de porte (`eval-city-class`, de 0 a 5:
0 = Aldeia até 2.000; 1 = Vila >2.000; 2 = Cidade >10.000; 3 = Capital >50.000;
4 = Metrópole >100.000; 5 = Megalópole >500.000)."
  (let* ((ev (city-evaluation city))
         (old-pop (eval-city-pop ev))
         (pop (city-last-city-pop city)))
    (setf (eval-city-pop ev) pop
          (eval-delta-city-pop ev) (- pop old-pop)
          (eval-city-class ev)
          (cond ((> pop 500000) 5)
                ((> pop 100000) 4)
                ((> pop 50000)  3)
                ((> pop 10000)  2)
                ((> pop 2000)   1)
                (t 0)))))

;;; ============================================================================
;;; Métricas Individuais e Votação Estocástica de Problemas
;;; ============================================================================

(defun %eval-average-trf (city)
  "Calcula a média de tráfego sobre todos os tiles com valor de terreno não
nulo, multiplicada por 2.4 (arredondada via `jround`). Atualiza e retorna
`city-traffic-average`. O contador inicia em 1 para evitar divisão por zero."
  (let ((count 1)
        (total 0)
        (h (city-height city))
        (w (city-width city)))
    (dotimes (y h)
      (dotimes (x w)
        (when (/= (get-land-value city x y) 0)
          (incf total (get-traffic-density city x y))
          (incf count))))
    (let ((avg (jround (* (/ (float total 1.0d0) (float count 1.0d0)) 2.4d0))))
      (setf (city-traffic-average city) avg)
      avg)))

(defun %eval-get-unemployment (city)
  "Estima o índice de desemprego a partir da razão entre população residencial
e oferta de empregos `8 * (com-pop + ind-pop)`: `floor((r - 1.0) * 255.0)`,
limitado superiormente a 255 (pode ser negativo se houver sobra de empregos)."
  (let ((b (* (+ (city-com-pop city) (city-ind-pop city)) 8)))
    (if (= b 0)
        0
        (let* ((r (/ (float (city-res-pop city) 1.0d0) (float b 1.0d0)))
               (v (floor (* (- r 1.0d0) 255.0d0))))
          (min 255 v)))))

(defun %eval-get-fire (city)
  "Retorna a severidade de incêndios ativos: `min(255, fire-pop * 5)`."
  (min 255 (* (city-fire-pop city) 5)))

(defun %eval-vote-problems (city prob-table)
  "Executa a votação estocástica dos problemas em PROB-TABLE. Percorre
ciclicamente `+city-problems+` por até 600 tentativas, parando assim que
100 votos forem computados. Em cada tentativa, registra 1 voto se um número
aleatório em `[0, 300]` for menor que o valor do problema na tabela. Retorna
uma hash-table (`:test #'eq`) mapeando cada problema à sua contagem de votos."
  (let* ((pp (coerce +city-problems+ 'vector))
         (n (length pp))
         (votes (make-array n :element-type 'fixnum :initial-element 0))
         (count-votes 0)
         (rng (city-prng city)))
    ;; Até 600 rodadas cíclicas, encerrando antecipadamente ao completar 100 votos
    (dotimes (i 600)
      (let ((idx (mod i n)))
        (when (< (jrand-next-int rng 301) (gethash (aref pp idx) prob-table 0))
          (incf (aref votes idx))
          (incf count-votes)
          (when (>= count-votes 100)
            (return)))))
    (let ((rv (make-hash-table :test #'eq)))
      (dotimes (i n)
        (setf (gethash (aref pp i) rv) (aref votes i)))
      rv)))

(defun %eval-do-problems (city)
  "Monta a tabela de severidade dos 7 problemas urbanos, dispara a votação
estocástica, armazena os votos e os até 4 problemas mais votados (com votos > 0)
em `city-evaluation`, e retorna a tabela de severidades para uso na pontuação."
  (let ((ev (city-evaluation city))
        (pt (make-hash-table :test #'eq)))
    (setf (gethash :crime pt)        (city-crime-average city)
          (gethash :pollution pt)    (city-pollution-average city)
          (gethash :housing pt)      (jround (* (city-land-value-average city) 0.7d0))
          (gethash :taxes pt)        (* (city-tax city) 10)
          (gethash :traffic pt)      (%eval-average-trf city)
          (gethash :unemployment pt) (%eval-get-unemployment city)
          (gethash :fire pt)         (%eval-get-fire city))
    ;; `stable-sort` é destrutivo: copiamos `+city-problems+` para preservá-la
    (let* ((votes (%eval-vote-problems city pt))
           (ordered (stable-sort (copy-list +city-problems+)
                                 (lambda (a b)
                                   (> (gethash a votes 0) (gethash b votes 0))))))
      (setf (eval-problem-votes ev) votes
            (eval-problem-order ev)
            ;; Coleta no máximo os 4 primeiros problemas com pelo menos 1 voto
            (loop for p in ordered
                  for c from 0 below 4
                  while (/= (gethash p votes 0) 0)
                  collect p)))
    pt))

;;; ============================================================================
;;; Cálculo de Pontuação Suavizada (0..1000) e Pesquisa de Aprovação
;;; ============================================================================

(defun %eval-calculate-score (city prob-table)
  "Calcula a pontuação anual de CITY na faixa `[0, 1000]` a partir de
PROB-TABLE e de penalidades de capacidade, orçamento, válvulas RCI, variação
populacional, incêndios, impostos e cobertura elétrica. Atualiza
`eval-city-score` com a média suavizada `jround((old-score + z) / 2)` e
registra `eval-delta-city-score`."
  (let* ((ev (city-evaluation city))
         (old-score (eval-city-score ev))
         (x 0))
    ;; Soma as severidades dos 7 problemas; nota base = clamp((256 - min(256, x/3)) * 4, 0, 1000)
    (maphash (lambda (k v) (declare (ignore k)) (incf x v)) prob-table)
    (setf x (min 256 (truncate x 3)))
    (let ((z (max 0.0d0 (min 1000.0d0 (float (* (- 256 x) 4) 1.0d0)))))
      ;; Penalidade de -15% para cada teto populacional R/C/I atingido
      (when (city-res-cap city) (setf z (* 0.85d0 z)))
      (when (city-com-cap city) (setf z (* 0.85d0 z)))
      (when (city-ind-cap city) (setf z (* 0.85d0 z)))
      ;; Penalidade direta por subfinanciamento de estradas (efeito máximo = 32)
      (when (< (city-road-effect city) 32)
        (decf z (- 32 (city-road-effect city))))
      ;; Penalidade proporcional por corte em polícia e bombeiros (fator em [0.9, 1.0))
      (when (< (city-police-effect city) 1000)
        (setf z (* z (+ 0.9d0 (/ (city-police-effect city) 10000.1d0)))))
      (when (< (city-fire-effect city) 1000)
        (setf z (* z (+ 0.9d0 (/ (city-fire-effect city) 10000.1d0)))))
      ;; Penalidade de -15% para cada válvula de demanda R/C/I em depressão (<-1000)
      (when (< (city-res-valve city) -1000) (setf z (* z 0.85d0)))
      (when (< (city-com-valve city) -1000) (setf z (* z 0.85d0)))
      (when (< (city-ind-valve city) -1000) (setf z (* z 0.85d0)))
      ;; Fator de dinâmica populacional (`sm`): premia crescimento e penaliza retração
      (let* ((cpop (eval-city-pop ev))
             (dpop (eval-delta-city-pop ev))
             (sm (cond
                   ((and (= cpop 0) (= dpop 0)) 1.0d0)
                   ((= dpop cpop) 1.0d0)
                   ((> dpop 0) (+ (/ (float dpop 1.0d0) (float cpop 1.0d0)) 1.0d0))
                   ((< dpop 0) (+ 0.95d0 (/ (float dpop 1.0d0) (float (- cpop dpop) 1.0d0))))
                   (t 1.0d0))))
        (setf z (* z sm))
        ;; Desconta diretamente incêndios ativos e a alíquota atual de imposto
        (decf z (%eval-get-fire city))
        (decf z (city-tax city))
        ;; Escala pela fração de zonas energizadas (`pwr-sm`), limitando em [0, 1000]
        (let* ((tm (+ (city-unpowered-zone-count city) (city-powered-zone-count city)))
               (pwr-sm (if (/= tm 0)
                           (/ (float (city-powered-zone-count city) 1.0d0) (float tm 1.0d0))
                           1.0d0)))
          (setf z (max 0.0d0 (min 1000.0d0 (* z pwr-sm))))
          ;; Média suavizada 50/50 com a pontuação do ano anterior evita saltos bruscos
          (let ((new-score (jround (/ (+ (float old-score 1.0d0) z) 2.0d0))))
            (setf (eval-city-score ev) new-score
                  (eval-delta-city-score ev) (- new-score old-score))))))))

(defun %eval-do-votes (city)
  "Simula a pesquisa de aprovação do prefeito com 100 eleitores. Cada eleitor
vota \"sim\" quando `jrand-next-int(1001) < score`, atualizando `eval-city-yes`
e `eval-city-no`."
  (let ((ev (city-evaluation city))
        (rng (city-prng city))
        (yes 0)
        (no 0))
    (let ((score (eval-city-score ev)))
      (loop repeat 100 do
        (if (< (jrand-next-int rng 1001) score)
            (incf yes)
            (incf no))))
    (setf (eval-city-yes ev) yes
          (eval-city-no ev) no)))

(defun run-city-evaluation (city)
  "Executa o ciclo completo da avaliação anual de CITY (ou `eval-init` caso a
população total seja zero) e dispara a notificação `:evaluation-changed`."
  (if (/= (city-total-pop city) 0)
      (progn
        (%eval-calculate-ass-value city)
        (%eval-do-pop-num city)
        (let ((pt (%eval-do-problems city)))
          (%eval-calculate-score city pt))
        (%eval-do-votes city))
      (eval-init city))
  (fire-evaluation-changed city))
