;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; RCI demand valves, monthly/annual census history, budget generation, and
;;;; partial/annual tax collection matching Micropolis.java.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO — MACROECONOMIA RCI, CENSOS, ORÇAMENTO E IMPOSTOS
;;;; ==========================================================================
;;;;
;;;; 1. Domínio e algoritmos:
;;;;    - Arredondamento compatível com Java (`jround`):
;;;;      Em Common Lisp, `cl:round` usa arredondamento bancário (*round-half-
;;;;      to-even*: 2.5 -> 2). Para reproduzir exatamente `Math.round(double)`
;;;;      do Java (que arredonda meios para +infinito), `jround` calcula
;;;;      `(floor (+ (float x 1.0d0) 0.5d0))`.
;;;;    - Modelo macroeconômico das válvulas RCI (`set-valves`):
;;;;      Normaliza a população residencial dividindo-a por 8 (`norm-res-pop`),
;;;;      estima taxa de emprego a partir do histórico comercial+industrial,
;;;;      calcula migração e taxa de natalidade (+2%), força de trabalho
;;;;      (`labor-base` em `[0.0, 1.3]`) e mercado interno (`pop / 3.7`).
;;;;      As projeções R, C e I são comparadas às populações atuais (razão
;;;;      limitada a 2.0), convertidas em variações de válvula `(* (- ratio 1)
;;;;      600) + tax-adj` (usando `+tax-table+` indexada por imposto + nível),
;;;;      acumuladas e saturadas em `[-2000, 2000]` (R) e `[-1500, 1500]` (C/I),
;;;;      respeitando os tetos de crescimento (`res-cap`, `com-cap`, `ind-cap`).
;;;;    - Censos de 10 anos e 120 anos (`take-census` e `take-census-2`):
;;;;      Os vetores históricos têm 240 entradas: `0..119` armazenam a janela
;;;;      de 10 anos (deslocada por `take-census`) e `120..239` armazenam a
;;;;      janela de 120 anos (deslocada por `take-census-2`).
;;;;      ATENÇÃO — PECULIARIDADE HISTÓRICA PRESERVADA: em `take-census`, a
;;;;      atualização de `com-max` compara `(aref h-com i)` mas atribui
;;;;      `(aref h-res i)`. Esse bug clássico vem do código C original de
;;;;      Micropolis / MicropolisJ e é mantido propositalmente para fidelidade
;;;;      exata ao simulador de referência.
;;;;    - Orçamento anual com prioridade estrita (`generate-budget`):
;;;;      A partir do saldo atual + arrecadação estimada (`yum-duckets`), o
;;;;      orçamento financia os serviços na ordem estrita:
;;;;        1º Estradas (com trilhos custando o dobro de estradas) ->
;;;;        2º Bombeiros ->
;;;;        3º Polícia.
;;;;      Se o caixa não cobrir uma rubrica, ela recebe todo o saldo restante
;;;;      (com percentual efetivo recalculado) e as rubricas seguintes recebem 0.
;;;;    - Reservas *escrow* e fechamento anual (`collect-tax-partial` /
;;;;      `collect-tax`):
;;;;      Periodicamente durante o ano, `collect-tax-partial` congela os
;;;;      contadores `last-*`, acumula receita em `tax-fund`, debita despesas
;;;;      nas reservas *escrow* (`road/fire/police-fund-escrow`) e atualiza os
;;;;      efeitos imediatos (`road-effect` em `0..32`; `police-effect` e
;;;;      `fire-effect` em `0..1000`). No fim do ano, `collect-tax` divide os
;;;;      acumulados por `+tax-freq+`, aplica o fluxo de caixa via `spend-funds`,
;;;;      grava o histórico financeiro e zera as contas *escrow*.
;;;;
;;;; 2. Conceitos de Common Lisp utilizados neste arquivo:
;;;;    - `(declaim (inline jround))`: instrui o compilador a expandir `jround`
;;;;      no local da chamada, eliminando overhead de função em laços quentes.
;;;;    - `defparameter` vs `defconstant`: vetores mutáveis (`+tax-table+`,
;;;;      `+r-levels+`, `+f-levels+`) usam `defparameter` (pois `defconstant`
;;;;      exige igualdade `eql` em recompilações), enquanto inteiros simples
;;;;      usam `defconstant`.
;;;;    - Literais `double-float` (`1.0d0`, `0.5d0`, `3.7d0`): garantem precisão
;;;;      IEEE-754 de 64 bits equivalente ao `double` do Java.
;;;;    - `truncate` vs `floor`: `truncate` arredonda em direção a zero (igual
;;;;      à divisão inteira `/` do Java), enquanto `floor` arredonda para -∞.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Tabelas Econômicas, Multiplicadores de Dificuldade e Arredondamento
;;; ============================================================================

(defparameter +tax-table+
  #(200 150 120 100 80 50 30 0 -10 -40 -100
    -150 -200 -250 -300 -350 -400 -450 -500 -550 -600)
  "Tabela de ajuste nas válvulas RCI indexada por `min(20, tax-effect +
game-level)`. Impostos baixos (0..6) estimulam demanda positiva (+200..+30);
índice 7 é neutro (0); índices maiores aplicam penalidades crescentes até -600.")

(defparameter +r-levels+ #(0.7d0 0.9d0 1.2d0)
  "Multiplicador de custo de manutenção viária por nível de dificuldade
(0 = Fácil: 0.7, 1 = Médio: 0.9, 2 = Difícil: 1.2).")

(defparameter +f-levels+ #(1.4d0 1.2d0 0.8d0)
  "Multiplicador de arrecadação tributária por nível de dificuldade
(0 = Fácil: 1.4, 1 = Médio: 1.2, 2 = Difícil: 0.8).")

(defconstant +police-station-maintenance+ 100
  "Custo anual base de manutenção por delegacia de polícia.")

(defconstant +fire-station-maintenance+ 100
  "Custo anual base de manutenção por quartel de bombeiros.")

(declaim (inline jround))
(defun jround (x)
  "Arredonda X de forma idêntica a `java.lang.Math.round(double)`: calcula
`floor(x + 0.5d0)` em precisão `double-float`, evitando o arredondamento
bancário (*half-to-even*) padrão de `cl:round`."
  (floor (+ (float x 1.0d0) 0.5d0)))

;;; ============================================================================
;;; Válvulas de Demanda RCI (setValves)
;;; ============================================================================

(defun set-valves (city)
  "Recalcula o modelo macroeconômico de demanda Residencial, Comercial e
Industrial de CITY, atualizando `city-total-pop`, as três válvulas RCI
(`city-res-valve`, `city-com-valve`, `city-ind-valve`) e disparando
`fire-demand-changed`."
  (let* ((res-pop (city-res-pop city))
         (com-pop (city-com-pop city))
         (ind-pop (city-ind-pop city))
         (hist (city-history city))
         ;; População residencial normalizada (1 unidade para cada 8 habitantes internos)
         (norm-res-pop (/ (float res-pop 1.0d0) 8.0d0))
         (total-pop (truncate (+ norm-res-pop com-pop ind-pop))))
    (setf (city-total-pop city) total-pop)
    (let* ((h-com1 (aref (city-history-com hist) 1))
           (h-ind1 (aref (city-history-ind hist) 1))
           (h-res1 (aref (city-history-res hist) 1))
           ;; Taxa de emprego = vagas históricas (C+I) / população residencial normalizada
           (employment (if (/= norm-res-pop 0.0d0)
                           (/ (float (+ h-com1 h-ind1) 1.0d0) norm-res-pop)
                           1.0d0))
           ;; Projeção residencial = base + saldo migratório + 2% de natalidade
           (migration (* norm-res-pop (- employment 1.0d0)))
           (births (* norm-res-pop 0.02d0))
           (projected-res-pop (+ norm-res-pop migration births))
           ;; Força de trabalho disponível (`labor-base`), restrita a [0.0, 1.3]
           (temp (float (+ h-com1 h-ind1) 1.0d0))
           (labor-base (max 0.0d0 (min 1.3d0
                                       (if (/= temp 0.0d0)
                                           (/ (float h-res1 1.0d0) temp)
                                           1.0d0))))
           ;; Mercado consumidor interno e projeção comercial
           (internal-market (/ (+ norm-res-pop com-pop ind-pop) 3.7d0))
           (projected-com-pop (* internal-market labor-base))
           ;; Multiplicador industrial dependente do nível de dificuldade
           (ind-mult (case (city-game-level city)
                       (0 1.2d0)
                       (1 1.1d0)
                       (2 0.98d0)
                       (otherwise 1.0d0)))
           ;; Projeção industrial com piso mínimo de 5.0 para impulsionar cidades novas
           (projected-ind-pop (max 5.0d0 (* ind-pop labor-base ind-mult)))
           ;; Razões de crescimento desejado, limitadas ao teto de 2.0
           (res-ratio (min 2.0d0 (if (/= norm-res-pop 0.0d0)
                                     (/ projected-res-pop norm-res-pop)
                                     1.3d0)))
           (com-ratio (min 2.0d0 (if (/= com-pop 0)
                                     (/ projected-com-pop (float com-pop 1.0d0))
                                     projected-com-pop)))
           (ind-ratio (min 2.0d0 (if (/= ind-pop 0)
                                     (/ projected-ind-pop (float ind-pop 1.0d0))
                                     projected-ind-pop)))
           ;; Ajuste tributário combinado com o nível de dificuldade
           (z2 (min 20 (+ (city-tax-effect city) (city-game-level city))))
           (tax-adj (aref +tax-table+ z2)))
      ;; Converte desvios em torno de 1.0 na escala das válvulas e soma o efeito fiscal
      (setf res-ratio (+ (* (- res-ratio 1.0d0) 600.0d0) tax-adj)
            com-ratio (+ (* (- com-ratio 1.0d0) 600.0d0) tax-adj)
            ind-ratio (+ (* (- ind-ratio 1.0d0) 600.0d0) tax-adj))
      ;; Acumula e satura cada válvula em sua faixa permitida (R: ±2000; C/I: ±1500)
      (let ((rv (max -2000 (min 2000 (+ (city-res-valve city) (truncate res-ratio)))))
            (cv (max -1500 (min 1500 (+ (city-com-valve city) (truncate com-ratio)))))
            (iv (max -1500 (min 1500 (+ (city-ind-valve city) (truncate ind-ratio))))))
        ;; Tetos populacionais (ex.: falta de estádio/porto/aeroporto) bloqueiam demanda > 0
        (when (and (city-res-cap city) (> rv 0)) (setf rv 0))
        (when (and (city-com-cap city) (> cv 0)) (setf cv 0))
        (when (and (city-ind-cap city) (> iv 0)) (setf iv 0))
        (setf (city-res-valve city) rv
              (city-com-valve city) cv
              (city-ind-valve city) iv)
        (fire-demand-changed city)))))

;;; ============================================================================
;;; Registro de Censo Histórico — 10 Anos (takeCensus) e 120 Anos (takeCensus2)
;;; ============================================================================

(defun take-census (city)
  "Registra uma amostra no histórico de 10 anos (índices `0..119` de
`city-history`), deslocando as amostras anteriores para a direita, atualizando
máximos históricos, rampas suavizadas de crime/poluição, fluxo de caixa escalado
e indicadores de necessidade de hospitais e igrejas."
  (let* ((hist (city-history city))
         (h-res (city-history-res hist))
         (h-com (city-history-com hist))
         (h-ind (city-history-ind hist))
         (h-crm (city-history-crime hist))
         (h-pol (city-history-pollution hist))
         (h-mon (city-history-money hist))
         (res-max 0) (com-max 0) (ind-max 0))
    ;; Desloca a janela de 10 anos (0..118 -> 1..119) e computa os picos
    (loop for i from 118 downto 0 do
      (when (> (aref h-res i) res-max) (setf res-max (aref h-res i)))
      ;; PECULIARIDADE HISTÓRICA PRESERVADA (Micropolis C / MicropolisJ):
      ;; compara `h-com[i]` com `com-max`, mas atribui `h-res[i]` a `com-max`.
      ;; Mantido intencionalmente para fidelidade bit-a-bit ao comportamento original.
      (when (> (aref h-com i) com-max) (setf com-max (aref h-res i)))
      (when (> (aref h-ind i) ind-max) (setf ind-max (aref h-ind i)))
      (setf (aref h-res (1+ i)) (aref h-res i)
            (aref h-com (1+ i)) (aref h-com i)
            (aref h-ind (1+ i)) (aref h-ind i)
            (aref h-crm (1+ i)) (aref h-crm i)
            (aref h-pol (1+ i)) (aref h-pol i)
            (aref h-mon (1+ i)) (aref h-mon i)))
    ;; Grava a leitura mais recente no índice 0 (R dividido por 8)
    (setf (city-history-res-max hist) res-max
          (city-history-com-max hist) com-max
          (city-history-ind-max hist) ind-max
          (aref h-res 0) (truncate (city-res-pop city) 8)
          (aref h-com 0) (city-com-pop city)
          (aref h-ind 0) (city-ind-pop city))
    ;; Filtro exponencial discreto (rampa de passo 1/4) para suavizar crime e poluição
    (incf (city-crime-ramp city)
          (truncate (- (city-crime-average city) (city-crime-ramp city)) 4))
    (setf (aref h-crm 0) (min 255 (city-crime-ramp city)))
    (incf (city-pollute-ramp city)
          (truncate (- (city-pollution-average city) (city-pollute-ramp city)) 4))
    (setf (aref h-pol 0) (min 255 (city-pollute-ramp city)))
    ;; Fluxo de caixa mapeado para [0, 255] com ponto neutro (zero) centrado em 128
    (let ((money-scaled (max 0 (min 255 (+ (truncate (city-cash-flow city) 20) 128)))))
      (setf (aref h-mon 0) money-scaled))
    (setf (city-history-city-time hist) (city-time city))
    ;; Meta de 1 hospital e 1 igreja para cada 256 unidades de população residencial:
    ;; +1 = falta, -1 = excesso, 0 = equilíbrio
    (let ((need-target (truncate (city-res-pop city) 256)))
      (setf (city-need-hospital city)
            (cond ((< (city-hospital-count city) need-target) 1)
                  ((> (city-hospital-count city) need-target) -1)
                  (t 0))
            (city-need-church city)
            (cond ((< (city-church-count city) need-target) 1)
                  ((> (city-church-count city) need-target) -1)
                  (t 0))))))

(defun take-census-2 (city)
  "Registra uma amostra no histórico de longo prazo de 120 anos (índices
`120..239` de `city-history`), deslocando a fatia superior para a direita e
copiando os valores correntes de população e os índices suavizados de posição 0."
  (let* ((hist (city-history city))
         (h-res (city-history-res hist))
         (h-com (city-history-com hist))
         (h-ind (city-history-ind hist))
         (h-crm (city-history-crime hist))
         (h-pol (city-history-pollution hist))
         (h-mon (city-history-money hist)))
    ;; Desloca a janela de 120 anos (120..238 -> 121..239)
    (loop for i from 238 downto 120 do
      (setf (aref h-res (1+ i)) (aref h-res i)
            (aref h-com (1+ i)) (aref h-com i)
            (aref h-ind (1+ i)) (aref h-ind i)
            (aref h-crm (1+ i)) (aref h-crm i)
            (aref h-pol (1+ i)) (aref h-pol i)
            (aref h-mon (1+ i)) (aref h-mon i)))
    (setf (aref h-res 120) (truncate (city-res-pop city) 8)
          (aref h-com 120) (city-com-pop city)
          (aref h-ind 120) (city-ind-pop city)
          (aref h-crm 120) (aref h-crm 0)
          (aref h-pol 120) (aref h-pol 0)
          (aref h-mon 120) (aref h-mon 0))))

;;; ============================================================================
;;; Geração de Orçamento e Arrecadação / Contas Escrow
;;; ============================================================================

(defun generate-budget (city)
  "Calcula a previsão do orçamento anual de CITY retornando uma estrutura
`budget-numbers`, aplicando a prioridade estrita de alocação de caixa:
Estradas -> Bombeiros -> Polícia. Caso o total disponível (`total-funds +
tax-income`) seja insuficiente, a rubrica atingida recebe apenas o saldo
remanescente (com percentual efetivo ajustado) e as posteriores recebem zero."
  (let* ((b (make-budget-numbers))
         (bg (city-budget city))
         (lvl (city-game-level city))
         (tax-rate (max 0 (city-tax city)))
         (road-pct (max 0.0d0 (city-road-percent city)))
         (fire-pct (max 0.0d0 (city-fire-percent city)))
         (pol-pct  (max 0.0d0 (city-police-percent city)))
         ;; Atenção: divisão inteira `(lastTotalPop * landValueAverage / 120)`
         ;; executada ANTES da multiplicação em double, preservando o truncamento do Java!
         (tax-base (truncate (* (city-last-total-pop city) (city-land-value-average city)) 120))
         (tax-income (jround (* tax-base tax-rate (aref +f-levels+ lvl))))
         ;; Trilhos custam o dobro de estradas na requisição viária
         (road-req (jround (* (+ (city-last-road-total city) (* (city-last-rail-total city) 2))
                              (aref +r-levels+ lvl))))
         (fire-req (* +fire-station-maintenance+ (city-last-fire-station-count city)))
         (pol-req  (* +police-station-maintenance+ (city-last-police-count city)))
         (road-funded (jround (* road-req road-pct)))
         (fire-funded (jround (* fire-req fire-pct)))
         (pol-funded  (jround (* pol-req pol-pct)))
         ;; Caixa total disponível para cobrir as despesas do exercício
         (yum-duckets (+ (city-budget-total-funds bg) tax-income)))
    ;; Cascata de prioridade estrita: 1º Estradas -> 2º Bombeiros -> 3º Polícia
    (cond
      ((>= yum-duckets road-funded)
       (decf yum-duckets road-funded)
       (cond
         ((>= yum-duckets fire-funded)
          (decf yum-duckets fire-funded)
          (if (>= yum-duckets pol-funded)
              (decf yum-duckets pol-funded)
              ;; Sem caixa total para Polícia: absorve o restante e recalcula percentual
              (progn
                (setf pol-funded yum-duckets
                      pol-pct (if (/= pol-req 0)
                                  (/ (float pol-funded 1.0d0) (float pol-req 1.0d0))
                                  0.0d0)
                      yum-duckets 0))))
         ;; Sem caixa total para Bombeiros: absorve o restante e zera Polícia
         (t
          (setf fire-funded yum-duckets
                fire-pct (if (/= fire-req 0)
                             (/ (float fire-funded 1.0d0) (float fire-req 1.0d0))
                             0.0d0)
                pol-funded 0
                pol-pct 0.0d0
                yum-duckets 0))))
      ;; Sem caixa total para Estradas: absorve o restante e zera Bombeiros e Polícia
      (t
       (setf road-funded yum-duckets
             road-pct (if (/= road-req 0)
                          (/ (float road-funded 1.0d0) (float road-req 1.0d0))
                          0.0d0)
             fire-funded 0
             fire-pct 0.0d0
             pol-funded 0
             pol-pct 0.0d0)))
    (let ((opex (+ road-funded fire-funded pol-funded)))
      (setf (budget-numbers-tax-rate b) tax-rate
            (budget-numbers-tax-income b) tax-income
            (budget-numbers-operating-expenses b) opex
            (budget-numbers-previous-balance b) (city-budget-total-funds bg)
            (budget-numbers-new-balance b) (- (+ (city-budget-total-funds bg) tax-income) opex)
            (budget-numbers-road-request b) road-req
            (budget-numbers-road-funded b) road-funded
            (budget-numbers-road-percent b) road-pct
            (budget-numbers-fire-request b) fire-req
            (budget-numbers-fire-funded b) fire-funded
            (budget-numbers-fire-percent b) fire-pct
            (budget-numbers-police-request b) pol-req
            (budget-numbers-police-funded b) pol-funded
            (budget-numbers-police-percent b) pol-pct)
      b)))

(defun collect-tax-partial (city)
  "Executa a apuração parcial periódica de impostos e reservas *escrow* ao
longo do ano: tira snapshot dos contadores `last-*`, gera o orçamento corrente,
acumula a receita em `tax-fund` e debita despesas nas contas *escrow* (como
valores negativos), atualizando os efeitos operacionais imediatos de impostos,
estradas (`0..32`), polícia (`0..1000`) e bombeiros (`0..1000`)."
  (setf (city-last-road-total city) (city-road-total city)
        (city-last-rail-total city) (city-rail-total city)
        (city-last-total-pop city) (city-total-pop city)
        (city-last-fire-station-count city) (city-fire-station-count city)
        (city-last-police-count city) (city-police-count city))
  (let ((b (generate-budget city))
        (bg (city-budget city)))
    ;; Receita acumula positivamente; reservas escrow acumulam despesas negativamente
    (incf (city-budget-tax-fund bg) (budget-numbers-tax-income b))
    (decf (city-budget-road-fund-escrow bg) (budget-numbers-road-funded b))
    (decf (city-budget-fire-fund-escrow bg) (budget-numbers-fire-funded b))
    (decf (city-budget-police-fund-escrow bg) (budget-numbers-police-funded b))
    ;; Atualiza os fatores de efetividade usados na simulação até a próxima apuração
    (setf (city-tax-effect city) (budget-numbers-tax-rate b)
          (city-road-effect city)
          (if (/= (budget-numbers-road-request b) 0)
              (floor (/ (* 32.0d0 (budget-numbers-road-funded b))
                        (float (budget-numbers-road-request b) 1.0d0)))
              32)
          (city-police-effect city)
          (if (/= (budget-numbers-police-request b) 0)
              (floor (/ (* 1000.0d0 (budget-numbers-police-funded b))
                        (float (budget-numbers-police-request b) 1.0d0)))
              1000)
          (city-fire-effect city)
          (if (/= (budget-numbers-fire-request b) 0)
              (floor (/ (* 1000.0d0 (budget-numbers-fire-funded b))
                        (float (budget-numbers-fire-request b) 1.0d0)))
              1000))))

(defun collect-tax (city)
  "Consolida o fechamento fiscal anual de CITY: calcula a média das receitas e
despesas acumuladas nas reservas *escrow* dividindo por `+tax-freq+`, aplica o
fluxo de caixa líquido ao tesouro via `spend-funds`, empilha um registro em
`city-financial-history` e zera as contas temporárias."
  (let* ((bg (city-budget city))
         (revenue (truncate (city-budget-tax-fund bg) +tax-freq+))
         ;; As contas escrow armazenam despesas negativas; o sinal menos converte para positivo
         (expenses (truncate (- (+ (city-budget-road-fund-escrow bg)
                                   (city-budget-fire-fund-escrow bg)
                                   (city-budget-police-fund-escrow bg)))
                             +tax-freq+))
         (cf (- revenue expenses)))
    (setf (city-cash-flow city) cf)
    ;; `spend-funds` debita o argumento do caixa; passar (- cf) credita superávits
    (spend-funds city (- cf))
    (push (make-financial-history-entry
           :city-time (city-time city)
           :total-funds (city-budget-total-funds bg)
           :tax-income revenue
           :operating-expenses expenses)
          (city-financial-history city))
    ;; Zera as contas acumuladoras para o próximo exercício fiscal
    (setf (city-budget-tax-fund bg) 0
          (city-budget-road-fund-escrow bg) 0
          (city-budget-fire-fund-escrow bg) 0
          (city-budget-police-fund-escrow bg) 0)))
