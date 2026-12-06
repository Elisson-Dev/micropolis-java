;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; COMPORTAMENTOS DE ZONAS E PRÉDIOS CÍVICOS (12 EQL-SPECIALIZERS EM CLOS)
;;;; ==========================================================================
;;;;
;;;; Este módulo estende a função genérica `process-tile` (definida em
;;;; `behaviors-terrain.lisp`) com os 12 *eql-specializers* correspondentes ao
;;;; `MapScanner.java` do MicropolisJ, acionados sobre o tile central de cada
;;;; zona durante as fases 1..8 da simulação:
;;;;
;;;;   Prédios cívicos e infraestrutura (9 especializações):
;;;;     1. `:coal`            — Usina a carvão (4x4); alimenta a pilha de usinas.
;;;;     2. `:nuclear`         — Usina nuclear (4x4); risco de fusão (`+mltdwn-tab+`).
;;;;     3. `:firestation`     — Corpo de bombeiros (3x3); soma cobertura em `fire-st-map`.
;;;;     4. `:policestation`   — Delegacia (3x3); soma cobertura em `police-map`.
;;;;     5. `:stadium-empty`   — Estádio vazio (4x4); inicia partidas periodicamente.
;;;;     6. `:stadium-full`    — Estádio lotado (4x4); retorna ao estado vazio após o jogo.
;;;;     7. `:airport`         — Aeroporto (6x6); gera aviões (`:air`) e helicópteros (`:cop`).
;;;;     8. `:seaport`         — Porto (4x4); gera navios (`:shi`) se energizado.
;;;;     9. `:hospital-church` — Hospital ou igreja (3x3); regride a `+resclr+` se excedente.
;;;;
;;;;   Zonas de desenvolvimento urbano R/C/I (3 especializações):
;;;;    10. `:residential`     — Lotes vazios (`+resclr+`), casas avulsas e prédios R.
;;;;    11. `:commercial`      — Lotes e torres comerciais C (população 0..5).
;;;;    12. `:industrial`      — Lotes e fábricas industriais I (população 0..4).
;;;;
;;;; Mecanismos compartilhados de zona:
;;;;   - Sincronização de energia (`%set-zone-power` e `%check-zone-power`):
;;;;     Compara o bit de energia anterior no mapa com o estado atual da grade
;;;;     elétrica (`has-power-p`, considerando usinas sempre energizadas). Em caso
;;;;     de transição, alterna os tiles da zona via `power-zone` ou `shutdown-zone`
;;;;     e acumula `powered-zone-count` / `unpowered-zone-count`.
;;;;   - Construção atômica de blocos (`%zone-plop`):
;;;;     Consulta `building-info` no `tile-spec` do centro de zona, valida que
;;;;     todos os tiles da pegada `(w x h)` estão dentro do mapa e não violam
;;;;     `tile-indestructible2-p`, grava a matriz de `members` e sincroniza energia.
;;;;   - Reparo periódico (`%repair-zone`):
;;;;     A cada 8 ou 16 ciclos de `city-time`, restaura tiles danificados ao redor
;;;;     do centro de prédios cívicos (exceto centros de zona, tiles animados e
;;;;     tiles indestrutíveis).
;;;;   - Dinâmica de crescimento/decaimento R/C/I:
;;;;     Cada zona contabiliza sua população, testa geração de tráfego com
;;;;     `%run-zone-traffic` (se retornar `-1`, decai imediatamente por falta de
;;;;     estrada/destino), combina a válvula global da cidade (`res/com/ind-valve`)
;;;;     com o atrativo local (`loc-valve`), aplica penalidade `-500` se sem energia
;;;;     e confronta `zscore ± 26380` com um sorteio uniforme em `[-32768, 32767]`,
;;;;     registrando a variação na matriz 8x8 `rate-og-mem` via `%adjust-rog`.
;;;;
;;;; Peculiaridade histórica preservada em `%make-hospital`:
;;;;   - Em vez de `if / else if`, a função testa `(> (city-need-hospital city) 0)`
;;;;     e, imediatamente em seguida, testa `(> (city-need-church city) 0)` sobre
;;;;     as mesmas coordenadas `(xpos, ypos)`. Quando a cidade demanda ambos no
;;;;     mesmo instante, o hospital é construído e imediatamente sobrescrito pela
;;;;     igreja (ambas as demandas são zeradas), preservando exatamente o
;;;;     comportamento histórico de `MapScanner.java` e do SimCity original.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Auxiliares Compartilhados de Zonas
;;; ============================================================================

(defun %set-zone-power (city xpos ypos tile)
  "Sincroniza o estado elétrico da zona cujo centro TILE está em (XPOS, YPOS).
Usinas (`+nuclear+` e `+powerplant+`) são sempre consideradas energizadas.
Ao detectar mudança de estado (desligada -> ligada ou vice-versa), atualiza o
bit de energia no centro e chama `power-zone` ou `shutdown-zone` em toda a
pegada da zona. Retorna o novo estado booleano de energia."
  (let ((old-power (tile-powered-p city xpos ypos))
        (new-power (or (= tile +nuclear+)
                       (= tile +powerplant+)
                       (has-power-p city xpos ypos))))
    (cond
      ((and new-power (not old-power))
       (set-tile-power city xpos ypos t)
       (power-zone city xpos ypos (zone-size-for tile)))
      ((and (not new-power) old-power)
       (set-tile-power city xpos ypos nil)
       (shutdown-zone city xpos ypos (zone-size-for tile))))
    new-power))

(defun %check-zone-power (city xpos ypos tile)
  "Sincroniza a energia da zona via `%set-zone-power`, incrementa
`city-powered-zone-count` ou `city-unpowered-zone-count` e retorna o estado."
  (let ((pwr (%set-zone-power city xpos ypos tile)))
    (if pwr
        (incf (city-powered-zone-count city))
        (incf (city-unpowered-zone-count city)))
    pwr))

(defun %zone-plop (city xpos ypos base)
  "Constrói (ou substitui) o edifício multi-tile identificado pelo centro de
zona BASE em (XPOS, YPOS). Valida limites e indestrutibilidade (`tile-indestructible2-p`)
sobre toda a pegada `(w x h)` descrita em `building-info` antes de gravar os tiles
membros e sincronizar a energia. Retorna T em caso de sucesso ou NIL se bloqueado."
  (assert (tile-zone-center-p base))
  (let ((bi (tile-spec-building-info (get-tile-spec base))))
    (unless bi (return-from %zone-plop nil))
    (let ((w (building-info-width bi))
          (h (building-info-height bi))
          (members (building-info-members bi)))
      ;; Fase 1: validação completa da área antes de qualquer escrita.
      (loop for y from (1- ypos) below (+ (1- ypos) h) do
        (loop for x from (1- xpos) below (+ (1- xpos) w) do
          (unless (test-bounds city x y)
            (return-from %zone-plop nil))
          (when (tile-indestructible2-p (get-tile city x y))
            (return-from %zone-plop nil))))
      ;; Fase 2: gravação sequencial dos tiles membros (varredura por linhas).
      (let ((idx 0))
        (loop for y from (1- ypos) below (+ (1- ypos) h) do
          (loop for x from (1- xpos) below (+ (1- xpos) w) do
            (set-tile city x y (aref members idx))
            (incf idx))))
      (%set-zone-power city xpos ypos (get-tile city xpos ypos))
      t)))

(defun %repair-zone (city xpos ypos zone-center zone-size)
  "Repara periodicamente tiles danificados dentro da pegada quadrada
`ZONE-SIZE x ZONE-SIZE` da zona cujo centro lógico é ZONE-CENTER em (XPOS, YPOS).
Preserva centros de zona, tiles animados (ex.: chaminé/radar) e tiles indestrutíveis."
  (let ((zone-base (- zone-center 1 zone-size)))
    (dotimes (y zone-size)
      (dotimes (x zone-size)
        (let ((xx (+ (1- xpos) x))
              (yy (+ (1- ypos) y)))
          (when (test-bounds city xx yy)
            (let ((th-ch (get-tile city xx yy)))
              (unless (or (tile-zone-center-p th-ch)
                          (tile-animated-p th-ch)
                          (tile-indestructible-p th-ch))
                (set-tile city xx yy zone-base)))))
        (incf zone-base)))))

(defun %adjust-rog (city xpos ypos amount)
  "Registra uma variação de população/crescimento (`4 * AMOUNT`) na célula 8x8
correspondente da matriz de taxa de crescimento `city-rate-og-mem`."
  (incf (aref (city-rate-og-mem city) (truncate ypos 8) (truncate xpos 8))
        (* 4 amount)))

(defun %get-cr-value (city xpos ypos)
  "Calcula a faixa de qualidade residencial/comercial (0..3) em (XPOS, YPOS)
subtraindo a poluição local do valor da terra (ambos na grade 2x2):
`<30 -> 0`, `<80 -> 1`, `<150 -> 2`, `>=150 -> 3`."
  (let ((lval (- (get-land-value city xpos ypos)
                 (aref (city-pollution-mem city) (truncate ypos 2) (truncate xpos 2)))))
    (cond ((< lval 30)  0)
          ((< lval 80)  1)
          ((< lval 150) 2)
          (t 3))))

(defun %run-zone-traffic (city xpos ypos zone-type)
  "Instancia um `traffic-gen` partindo da zona ZONE-TYPE em (XPOS, YPOS) e
executa `make-traffic`. Retorna 1 (rota encontrada), 0 (tráfego sem destino
encontrado) ou -1 (sem estrada no perímetro)."
  (let ((tg (make-traffic-gen city)))
    (setf (traffic-gen-map-x tg) xpos
          (traffic-gen-map-y tg) ypos
          (traffic-gen-source-zone tg) zone-type)
    (make-traffic tg)))

(defun %has-perimeter-road-p (city xpos ypos)
  "Retorna verdadeiro se a zona centrada em (XPOS, YPOS) possuir acesso rodoviário
no seu perímetro (usado por bombeiros e delegacias para eficiência total)."
  (let ((tg (make-traffic-gen city)))
    (setf (traffic-gen-map-x tg) xpos
          (traffic-gen-map-y tg) ypos)
    (traffic-find-perimeter-road tg)))

(defun %draw-stadium (city xpos ypos zone-center)
  "Redesenha a pegada 4x4 do estádio centrado em (XPOS, YPOS) a partir de
ZONE-CENTER (`+stadium+` ou `+fullstadium+`) e marca o centro como energizado."
  (let ((zone-base (- zone-center 1 4)))
    (dotimes (y 4)
      (dotimes (x 4)
        (set-tile city (+ (1- xpos) x) (+ (1- ypos) y) zone-base)
        (incf zone-base)))
    (set-tile-power city xpos ypos t)))

;;; ============================================================================
;;; Zonas Cívicas e de Infraestrutura (9 eql-specializers)
;;; ============================================================================

(defmethod process-tile ((b (eql :coal)) city xpos ypos tile)
  "Processa uma usina termoelétrica a carvão (4x4): sincroniza energia, contabiliza
`coal-count`, repara danos a cada 8 ciclos e empilha sua posição em `city-power-plants`
para a busca DFS da fase 11 (`power-scan`)."
  (%check-zone-power city xpos ypos tile)
  (incf (city-coal-count city))
  (when (= (mod (city-time city) 8) 0)
    (%repair-zone city xpos ypos +powerplant+ 4))
  (push (make-city-location xpos ypos) (city-power-plants city)))

(defmethod process-tile ((b (eql :nuclear)) city xpos ypos tile)
  "Processa uma usina nuclear (4x4): sincroniza energia, testa risco de fusão
espontânea conforme `+mltdwn-tab+` e `city-game-level` (quando desastres estão
ativos), contabiliza `nuclear-count`, repara a cada 8 ciclos e empilha em `city-power-plants`."
  (%check-zone-power city xpos ypos tile)
  (when (and (not (city-no-disasters city))
             (= (jrand-next-int (city-prng city)
                                (1+ (aref +mltdwn-tab+ (city-game-level city))))
                0))
    (do-meltdown city xpos ypos)
    (return-from process-tile))
  (incf (city-nuclear-count city))
  (when (= (mod (city-time city) 8) 0)
    (%repair-zone city xpos ypos +nuclear+ 4))
  (push (make-city-location xpos ypos) (city-power-plants city)))

(defmethod process-tile ((b (eql :firestation)) city xpos ypos tile)
  "Processa um corpo de bombeiros (3x3): contabiliza `fire-station-count`, repara
a cada 8 ciclos e acumula `city-fire-effect` na célula 8x8 de `city-fire-st-map`
(reduzido pela metade se sem energia e novamente pela metade se sem estrada no perímetro)."
  (let ((power-on (%check-zone-power city xpos ypos tile)))
    (incf (city-fire-station-count city))
    (when (= (mod (city-time city) 8) 0)
      (%repair-zone city xpos ypos +firestation+ 3))
    (let ((z (if power-on
                 (city-fire-effect city)
                 (truncate (city-fire-effect city) 2))))
      (unless (%has-perimeter-road-p city xpos ypos)
        (setf z (truncate z 2)))
      (incf (aref (city-fire-st-map city) (truncate ypos 8) (truncate xpos 8)) z))))

(defmethod process-tile ((b (eql :policestation)) city xpos ypos tile)
  "Processa uma delegacia de polícia (3x3): contabiliza `police-count`, repara a
cada 8 ciclos e acumula `city-police-effect` na célula 8x8 de `city-police-map`
(reduzido pela metade se sem energia e novamente pela metade se sem estrada no perímetro)."
  (let ((power-on (%check-zone-power city xpos ypos tile)))
    (incf (city-police-count city))
    (when (= (mod (city-time city) 8) 0)
      (%repair-zone city xpos ypos +policestation+ 3))
    (let ((z (if power-on
                 (city-police-effect city)
                 (truncate (city-police-effect city) 2))))
      (unless (%has-perimeter-road-p city xpos ypos)
        (setf z (truncate z 2)))
      (incf (aref (city-police-map city) (truncate ypos 8) (truncate xpos 8)) z))))

(defmethod process-tile ((b (eql :stadium-empty)) city xpos ypos tile)
  "Processa um estádio vazio (4x4): contabiliza `stadium-count`, repara a cada 16
ciclos e, se energizado quando `(mod (+ city-time xpos ypos) 32) == 0`, transita
para estádio cheio (`+fullstadium+`) com os tiles animados de partida de futebol."
  (let ((power-on (%check-zone-power city xpos ypos tile)))
    (incf (city-stadium-count city))
    (when (= (mod (city-time city) 16) 0)
      (%repair-zone city xpos ypos +stadium+ 4))
    (when (and power-on (= (mod (+ (city-time city) xpos ypos) 32) 0))
      (%draw-stadium city xpos ypos +fullstadium+)
      (set-tile city (1+ xpos) ypos +footballgame1+)
      (set-tile city (1+ xpos) (1+ ypos) +footballgame2+))))

(defmethod process-tile ((b (eql :stadium-full)) city xpos ypos tile)
  "Processa um estádio em dia de jogo (4x4): contabiliza `stadium-count` e encerra
a partida retornando a `+stadium+` quando `(mod (+ city-time xpos ypos) 8) == 0`."
  (%check-zone-power city xpos ypos tile)
  (incf (city-stadium-count city))
  (when (= (mod (+ (city-time city) xpos ypos) 8) 0)
    (%draw-stadium city xpos ypos +stadium+)))

(defmethod process-tile ((b (eql :airport)) city xpos ypos tile)
  "Processa um aeroporto (6x6): contabiliza `airport-count`, repara a cada 8 ciclos
e, quando energizado, tenta gerar avião (1/6) e helicóptero (1/13)."
  (let ((power-on (%check-zone-power city xpos ypos tile))
        (rng (city-prng city)))
    (incf (city-airport-count city))
    (when (= (mod (city-time city) 8) 0)
      (%repair-zone city xpos ypos +airport+ 6))
    (when power-on
      (when (= (jrand-next-int rng 6) 0)
        (generate-plane city xpos ypos))
      (when (= (jrand-next-int rng 13) 0)
        (generate-copter city xpos ypos)))))

(defmethod process-tile ((b (eql :seaport)) city xpos ypos tile)
  "Processa um porto marítimo (4x4): contabiliza `seaport-count`, repara a cada 16
ciclos e, se energizado e não houver navio ativo, chama `generate-ship`."
  (let ((power-on (%check-zone-power city xpos ypos tile)))
    (incf (city-seaport-count city))
    (when (= (mod (city-time city) 16) 0)
      (%repair-zone city xpos ypos +port+ 4))
    (when (and power-on (not (has-sprite-p city :shi)))
      (generate-ship city))))

(defmethod process-tile ((b (eql :hospital-church)) city xpos ypos tile)
  "Processa hospitais (`+hospital+`) e igrejas (`+church+`), ambos 3x3: contabiliza
sua respectiva quantidade, repara a cada 16 ciclos e, se houver excesso na cidade
(`need-hospital` ou `need-church` igual a -1), reverte o lote para `+resclr+` com
chance 1/21."
  (%check-zone-power city xpos ypos tile)
  (let ((rng (city-prng city)))
    (cond
      ((= tile +hospital+)
       (incf (city-hospital-count city))
       (when (= (mod (city-time city) 16) 0)
         (%repair-zone city xpos ypos +hospital+ 3))
       (when (and (= (city-need-hospital city) -1)
                  (= (jrand-next-int rng 21) 0))
         (%zone-plop city xpos ypos +resclr+)))
      ((= tile +church+)
       (incf (city-church-count city))
       (when (= (mod (city-time city) 16) 0)
         (%repair-zone city xpos ypos +church+ 3))
       (when (and (= (city-need-church city) -1)
                  (= (jrand-next-int rng 21) 0))
         (%zone-plop city xpos ypos +resclr+))))))

;;; ============================================================================
;;; Crescimento e Decaimento de Zonas Residenciais, Comerciais e Industriais
;;; ============================================================================

(defun %make-hospital (city xpos ypos)
  "Converte um lote residencial vazio em hospital e/ou igreja conforme as demandas
`city-need-hospital` e `city-need-church`.
Nota histórica preservada: os dois blocos `when` são independentes (não há `else`).
Se ambos `need-hospital > 0` e `need-church > 0` ao mesmo tempo, a igreja é
erguida sobre o hospital recém-colocado, exatamente como no MicropolisJ original."
  (when (> (city-need-hospital city) 0)
    (%zone-plop city xpos ypos +hospital+)
    (setf (city-need-hospital city) 0))
  (when (> (city-need-church city) 0)
    (%zone-plop city xpos ypos +church+)
    (setf (city-need-church city) 0)))

(defun %eval-lot (city x y)
  "Avalia a atratividade de um sublote (X, Y) dentro de uma zona `+resclr+` para
construção de uma casa avulsa: retorna -1 se ocupado por algo diferente de terra
ou borda residencial livre; caso contrário soma 1 ponto base mais 1 por cada
vizinho ortogonal com estrada ou trilho."
  (let ((a-tile (get-tile city x y)))
    (when (and (/= a-tile +dirt+) (not (tile-residential-clear-p a-tile)))
      (return-from %eval-lot -1)))
  (let ((score 1))
    (dotimes (z 4)
      (let ((xx (+ x (aref +tb-dx+ z)))
            (yy (+ y (aref +tb-dy+ z))))
        (when (test-bounds city xx yy)
          (let ((tmp (get-tile city xx yy)))
            (when (or (tile-road-any-p tmp) (tile-rail-p tmp))
              (incf score))))))
    score))

(defparameter +ze-x+ #(0 -1 0 1 -1 1 -1 0 1)
  "Deslocamentos horizontais dos 8 sublotes periféricos (índices 1..8) de uma zona 3x3.")
(defparameter +ze-y+ #(0 -1 -1 -1 0 0 1 1 1)
  "Deslocamentos verticais dos 8 sublotes periféricos (índices 1..8) de uma zona 3x3.")
(defparameter +res-brdr+ #(0 3 6 1 4 7 2 5 8)
  "Mapeamento de índice de varredura col-major (0..8) para o deslocamento do tile de
borda de `+resclr+` usado ao demolir uma casa avulsa em `%do-residential-out`.")

(defun %build-house (city xpos ypos value)
  "Constrói uma casa avulsa (`+house+` ajustada pela faixa de valor VALUE 0..3)
no melhor dos 8 sublotes periféricos ao redor do centro `+resclr+` em (XPOS, YPOS)."
  (let ((best-loc 0)
        (hscore 0)
        (rng (city-prng city)))
    (loop for z from 1 below 9 do
      (let ((xx (+ xpos (aref +ze-x+ z)))
            (yy (+ ypos (aref +ze-y+ z))))
        (when (test-bounds city xx yy)
          (let ((score (%eval-lot city xx yy)))
            (when (/= score 0)
              (when (> score hscore)
                (setf hscore score best-loc z))
              (when (and (= score hscore) (= (jrand-next-int rng 8) 0))
                (setf best-loc z)))))))
    (when (/= best-loc 0)
      (let ((xx (+ xpos (aref +ze-x+ best-loc)))
            (yy (+ ypos (aref +ze-y+ best-loc)))
            (house-num (+ (* value 3) (jrand-next-int rng 3))))
        (set-tile city xx yy (+ +house+ house-num))))))

(defun %residential-plop (city xpos ypos density value)
  "Constrói o bloco residencial 3x3 correspondente à DENSITY (0..3) e VALUE (0..3)."
  (%zone-plop city xpos ypos (+ (* (+ (* value 4) density) 9) +rzb+)))

(defun %com-plop (city xpos ypos density value)
  "Constrói o bloco comercial 3x3 correspondente à DENSITY (0..4) e VALUE (0..3)."
  (%zone-plop city xpos ypos (+ (* (+ (* value 5) density) 9) +czb+)))

(defun %ind-plop (city xpos ypos density value)
  "Constrói o bloco industrial 3x3 correspondente à DENSITY (0..3) e variante VALUE (0..1)."
  (%zone-plop city xpos ypos (+ (* (+ (* value 4) density) 9) +izb+)))

(defun %do-residential-in (city xpos ypos tile pop value)
  "Promove o crescimento de uma zona residencial em (XPOS, YPOS) caso a poluição
local não exceda 128: preenche lotes vazios com até 8 casas avulsas, evolui para
prédio de densidade 0 quando `pop >= 8` e `pop-density > 64`, e sobe de nível de
edifício em degraus de 8 habitantes até o teto de 40."
  (when (> (aref (city-pollution-mem city) (truncate ypos 2) (truncate xpos 2)) 128)
    (return-from %do-residential-in))
  (when (= tile +resclr+)
    (when (< pop 8)
      (%build-house city xpos ypos value)
      (%adjust-rog city xpos ypos 1)
      (return-from %do-residential-in))
    (when (> (get-population-density city xpos ypos) 64)
      (%residential-plop city xpos ypos 0 value)
      (%adjust-rog city xpos ypos 8))
    (return-from %do-residential-in))
  (when (< pop 40)
    (%residential-plop city xpos ypos (1- (truncate pop 8)) value)
    (%adjust-rog city xpos ypos 8)))

(defun %do-residential-out (city xpos ypos pop value)
  "Promove o decaimento de uma zona residencial em (XPOS, YPOS):
- `pop > 16`: rebaixa o edifício residencial em 1 degrau de densidade.
- `pop = 16`: desfaz o prédio de volta a `+resclr+` cercado por 8 casas avulsas.
- `0 < pop < 16`: remove a primeira casa avulsa encontrada restaurando o tile de borda."
  (when (= pop 0) (return-from %do-residential-out))
  (when (> pop 16)
    (%residential-plop city xpos ypos (truncate (- pop 24) 8) value)
    (%adjust-rog city xpos ypos -8)
    (return-from %do-residential-out))
  (when (= pop 16)
    (let ((pwr (tile-powered-p city xpos ypos))
          (rng (city-prng city)))
      (set-tile city xpos ypos +resclr+)
      (set-tile-power city xpos ypos pwr)
      (loop for x from (1- xpos) to (1+ xpos) do
        (loop for y from (1- ypos) to (1+ ypos) do
          (when (and (test-bounds city x y)
                     (not (and (= x xpos) (= y ypos))))
            (let ((house-num (+ (* value 3) (jrand-next-int rng 3))))
              (set-tile city x y (+ +house+ house-num))))))
      (%adjust-rog city xpos ypos -8)
      (return-from %do-residential-out)))
  ;; Caso 0 < pop < 16: remove uma única casa avulsa e restaura a borda da zona.
  (%adjust-rog city xpos ypos -1)
  (let ((z 0))
    (loop for x from (1- xpos) to (1+ xpos) do
      (loop for y from (1- ypos) to (1+ ypos) do
        (when (test-bounds city x y)
          (let ((loc (get-tile city x y)))
            (when (<= +lhthr+ loc +hhthr+)
              (set-tile city x y (- (+ (aref +res-brdr+ z) +resclr+) 4))
              (return-from %do-residential-out))))
        (incf z)))))

(defun %eval-residential (city xpos ypos traf)
  "Calcula o modificador local de demanda residencial (`loc-valve`, faixa
`[-3000, +3000]`): retorna `-3000` se o tráfego falhou (`traf < 0`); caso contrário
escala `(land-value - pollution) * 32` limitado a `[0, 6000]` e desloca em `-3000`."
  (when (< traf 0) (return-from %eval-residential -3000))
  (let ((val (- (get-land-value city xpos ypos)
                (aref (city-pollution-mem city) (truncate ypos 2) (truncate xpos 2)))))
    (setf val (if (< val 0) 0 (* val 32)))
    (when (> val 6000) (setf val 6000))
    (- val 3000)))

(defmethod process-tile ((b (eql :residential)) city xpos ypos tile)
  "Processa uma zona residencial (3x3): sincroniza energia, computa população
(`do-free-pop` em `+resclr+` ou `residential-zone-pop`), roda teste de tráfego
proporcional à população e, com decisão estocástica baseada em `res-valve + loc-valve`
(ou `-500` sem energia), constrói hospital/igreja (se `tpop = 0`, chance 1/4),
cresce (`%do-residential-in`) ou decai (`%do-residential-out`)."
  (let* ((power-on (%check-zone-power city xpos ypos tile))
         (rng (city-prng city))
         (tpop (if (= tile +resclr+)
                   (do-free-pop city xpos ypos)
                   (residential-zone-pop tile))))
    (incf (city-res-zone-count city))
    (incf (city-res-pop city) tpop)
    (let ((traffic-good (if (> tpop (jrand-next-int rng 36))
                            (%run-zone-traffic city xpos ypos :residential)
                            1)))
      (when (= traffic-good -1)
        (%do-residential-out city xpos ypos tpop (%get-cr-value city xpos ypos))
        (return-from process-tile))
      (when (or (= tile +resclr+) (= (jrand-next-int rng 8) 0))
        (let* ((loc-valve (%eval-residential city xpos ypos traffic-good))
               (zscore (if power-on (+ (city-res-valve city) loc-valve) -500)))
          (when (and (> zscore -350)
                     (> (- zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (when (and (= tpop 0) (= (jrand-next-int rng 4) 0))
              (%make-hospital city xpos ypos)
              (return-from process-tile))
            (%do-residential-in city xpos ypos tile tpop (%get-cr-value city xpos ypos))
            (return-from process-tile))
          (when (and (< zscore 350)
                     (< (+ zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (%do-residential-out city xpos ypos tpop (%get-cr-value city xpos ypos))))))))

(defun %do-commercial-in (city xpos ypos pop value)
  "Evolui uma zona comercial até o nível máximo 5, limitado pelo teto de valor da
terra local `(truncate land-value 32)`."
  (let ((z (truncate (get-land-value city xpos ypos) 32)))
    (when (> pop z) (return-from %do-commercial-in))
    (when (< pop 5)
      (%com-plop city xpos ypos pop value)
      (%adjust-rog city xpos ypos 8))))

(defun %do-commercial-out (city xpos ypos pop value)
  "Rebaixa uma zona comercial em 1 nível de densidade ou a esvazia para `+comclr+`
quando `pop = 1`."
  (cond
    ((> pop 1)
     (%com-plop city xpos ypos (- pop 2) value)
     (%adjust-rog city xpos ypos -8))
    ((= pop 1)
     (%zone-plop city xpos ypos +comclr+)
     (%adjust-rog city xpos ypos -8))))

(defmethod process-tile ((b (eql :commercial)) city xpos ypos tile)
  "Processa uma zona comercial (3x3): sincroniza energia, acumula `com-zone-count`
e `com-pop`, executa simulação de tráfego quando `tpop > rand(6)` e, com chance
1/8, avalia `com-valve + com-rate` (exigindo `traffic-good /= 0` para crescer)
para chamar `%do-commercial-in` ou `%do-commercial-out`."
  (let* ((power-on (%check-zone-power city xpos ypos tile))
         (rng (city-prng city))
         (tpop (commercial-zone-pop tile)))
    (incf (city-com-zone-count city))
    (incf (city-com-pop city) tpop)
    (let ((traffic-good (if (> tpop (jrand-next-int rng 6))
                            (%run-zone-traffic city xpos ypos :commercial)
                            1)))
      (when (= traffic-good -1)
        (%do-commercial-out city xpos ypos tpop (%get-cr-value city xpos ypos))
        (return-from process-tile))
      (when (= (jrand-next-int rng 8) 0)
        (let* ((loc-valve (if (< traffic-good 0)
                              -3000
                              (aref (city-com-rate city) (truncate ypos 8) (truncate xpos 8))))
               (zscore (if power-on (+ (city-com-valve city) loc-valve) -500)))
          (when (and (/= traffic-good 0)
                     (> zscore -350)
                     (> (- zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (%do-commercial-in city xpos ypos tpop (%get-cr-value city xpos ypos))
            (return-from process-tile))
          (when (and (< zscore 350)
                     (< (+ zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (%do-commercial-out city xpos ypos tpop (%get-cr-value city xpos ypos))))))))

(defun %do-industrial-in (city xpos ypos pop value)
  "Evolui uma zona industrial em 1 degrau de densidade até o nível máximo 4."
  (when (< pop 4)
    (%ind-plop city xpos ypos pop value)
    (%adjust-rog city xpos ypos 8)))

(defun %do-industrial-out (city xpos ypos pop value)
  "Rebaixa uma zona industrial em 1 nível de densidade ou a esvazia para `+indclr+`
quando `pop = 1`."
  (cond
    ((> pop 1)
     (%ind-plop city xpos ypos (- pop 2) value)
     (%adjust-rog city xpos ypos -8))
    ((= pop 1)
     (%zone-plop city xpos ypos +indclr+)
     (%adjust-rog city xpos ypos -8))))

(defmethod process-tile ((b (eql :industrial)) city xpos ypos tile)
  "Processa uma zona industrial (3x3): sincroniza energia, acumula `ind-zone-count`
e `ind-pop`, testa tráfego quando `tpop > rand(6)` e, com chance 1/8, avalia
`ind-valve` (sem dependência de valor da terra, sorteando estilo visual 0 ou 1)
para crescer (`%do-industrial-in`) ou decair (`%do-industrial-out`)."
  (let* ((power-on (%check-zone-power city xpos ypos tile))
         (rng (city-prng city))
         (tpop (industrial-zone-pop tile)))
    (incf (city-ind-zone-count city))
    (incf (city-ind-pop city) tpop)
    (let ((traffic-good (if (> tpop (jrand-next-int rng 6))
                            (%run-zone-traffic city xpos ypos :industrial)
                            1)))
      (when (= traffic-good -1)
        (%do-industrial-out city xpos ypos tpop (jrand-next-int rng 2))
        (return-from process-tile))
      (when (= (jrand-next-int rng 8) 0)
        (let* ((loc-valve (if (< traffic-good 0) -1000 0))
               (zscore (if power-on (+ (city-ind-valve city) loc-valve) -500)))
          (when (and (> zscore -350)
                     (> (- zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (%do-industrial-in city xpos ypos tpop (jrand-next-int rng 2))
            (return-from process-tile))
          (when (and (< zscore 350)
                     (< (+ zscore 26380) (- (jrand-next-int rng #x10000) #x8000)))
            (%do-industrial-out city xpos ypos tpop (jrand-next-int rng 2))))))))
