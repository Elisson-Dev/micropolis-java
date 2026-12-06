;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; LOOP PRINCIPAL DE SIMULAÇÃO (MÁQUINA DE 16 FASES), ANIMAÇÃO E CONSULTA
;;;; ==========================================================================
;;;;
;;;; Este módulo orquestra o relógio da simulação urbana do MicropolisCL
;;;; (correspondente a `Micropolis.java`), distribuindo o custo computacional de
;;;; um passo completo da cidade em 16 fases discretas (`simulate-phase`):
;;;;
;;;;   Relógios hierárquicos (`animate` -> `step-sim` -> `simulate-phase`):
;;;;     - `animate` (tick de interface/front-end): incrementa `city-acycle`
;;;;       (módulo 960). A cada 2 ticks (`acycle` par), chama `step-sim`; em
;;;;       todos os ticks, move sprites (`move-objects`) e anima tiles
;;;;       (`animate-tiles`).
;;;;     - `step-sim`: incrementa `city-fcycle` (módulo 1024) e executa
;;;;       `(simulate-phase city (mod fcycle 16))`.
;;;;     - `budget-time-p`: predicado exato que informa ao controlador de UI o
;;;;       momento de abrir a janela de orçamento anual (quando `city-time > 0`
;;;;       é múltiplo de `+tax-freq+`, imediatamente antes da fase 10 no tick
;;;;       par de `acycle`).
;;;;
;;;;   Máquina de 16 fases (`simulate-phase`, `mod16` de 0 a 15):
;;;;     - Fase 0:   Incrementa `city-scycle` (módulo 1024) e `city-time`
;;;;                 (relógio de semanas/meses da cidade); a cada 2 `scycle`
;;;;                 recalcula as válvulas de demanda R/C/I (`set-valves`);
;;;;                 zera todos os acumuladores do censo (`clear-census`).
;;;;     - Fases 1..8: 8 faixas verticais de varredura do mapa (`map-scan`),
;;;;                 dividindo `city-width` em 8 bandas de largura `band = w/8`
;;;;                 (a 8ª banda absorve eventual resto até `city-width`).
;;;;                 Cada tile com comportamento definido em `tiles.rc` despacha
;;;;                 via CLOS para `process-tile` (terrenos e zonas).
;;;;     - Fase 9:   Censo periódico (`+census-rate+` para histórico de 10 anos e
;;;;                 `+census-rate+ * 12` para 120 anos), arrecadação parcial de
;;;;                 impostos (`collect-tax-partial`) e, a cada `+tax-freq+`,
;;;;                 arrecadação anual (`collect-tax`) + avaliação da prefeitura
;;;;                 (`run-city-evaluation`).
;;;;     - Fase 10:  Decaimento da taxa de crescimento (`dec-rog-mem` a cada 5
;;;;                 `scycle`) e do tráfego (`dec-traffic-mem`), notificação de
;;;;                 camadas de sobreposição (overlays) e mensagens/marcos
;;;;                 populacionais (`do-messages` / `check-growth`).
;;;;     - Fase 11:  Propagação da rede elétrica (`power-scan`) e aviso de overlay.
;;;;     - Fase 12:  Análise de poluição, terreno e valor da terra (`ptl-scan`).
;;;;     - Fase 13:  Análise de criminalidade e cobertura policial (`crime-scan`).
;;;;     - Fase 14:  Análise de densidade populacional, centro de massa e taxa
;;;;                 comercial (`pop-den-scan`).
;;;;     - Fase 15:  Difusão da cobertura de bombeiros (`fire-analysis`) e
;;;;                 sorteio de desastres naturais (`do-disasters`).
;;;;
;;;;   Outros subsistemas deste arquivo:
;;;;     - `animate-tiles`: percorre a grade inteira avançando cada tile animado
;;;;       para o próximo quadro via ponteiro `tile-spec-anim-next`, preservando
;;;;       os bits de flags em `+allbits+`.
;;;;     - `query-zone-status`: monta o DTO `zone-status` para a ferramenta de
;;;;       consulta, convertendo os valores brutos das matrizes 2x2 e 8x8 em
;;;;       índices discretos de descrição na interface.
;;;;     - Alternadores de opções (`toggle-auto-budget`, `toggle-auto-bulldoze`,
;;;;       `toggle-disasters`).

(in-package #:micropolis-cl.engine)

(defun clear-census (city)
  "Zera todos os contadores populacionais, contadores de zonas/prédios cívicos,
a pilha `city-power-plants` e as grades 8x8 de cobertura de bombeiros e polícia
no início de cada ciclo completo (fase 0), preparando a coleta das fases 1..8."
  (setf (city-powered-zone-count city) 0
        (city-unpowered-zone-count city) 0
        (city-fire-pop city) 0
        (city-road-total city) 0
        (city-rail-total city) 0
        (city-res-pop city) 0
        (city-com-pop city) 0
        (city-ind-pop city) 0
        (city-res-zone-count city) 0
        (city-com-zone-count city) 0
        (city-ind-zone-count city) 0
        (city-hospital-count city) 0
        (city-church-count city) 0
        (city-police-count city) 0
        (city-fire-station-count city) 0
        (city-stadium-count city) 0
        (city-coal-count city) 0
        (city-nuclear-count city) 0
        (city-seaport-count city) 0
        (city-airport-count city) 0
        (city-power-plants city) nil)
  (let* ((fm (city-fire-st-map city))
         (pm (city-police-map city))
         (h (array-dimension fm 0))
         (w (array-dimension fm 1)))
    (dotimes (y h)
      (dotimes (x w)
        (setf (aref fm y x) 0
              (aref pm y x) 0)))))

(defun map-scan-tile (city xpos ypos)
  "Consulta o comportamento associado ao tile em (XPOS, YPOS) via `tile-behavior`
e, caso exista, despacha para a função genérica CLOS `process-tile`."
  (let* ((tile (get-tile city xpos ypos))
         (behavior (tile-behavior tile)))
    (when behavior
      (process-tile behavior city xpos ypos tile))))

(defun map-scan (city x0 x1)
  "Varre a faixa vertical de colunas `[X0, X1)` do mapa em ordem coluna-linha,
invocando `map-scan-tile` em cada coordenada."
  (let ((h (city-height city)))
    (loop for x from x0 below x1 do
      (dotimes (y h)
        (map-scan-tile city x y)))))

(defun animate-tiles (city)
  "Avança todos os tiles animados da grade (fogo, tráfego, fumaça de usinas,
radar de aeroporto, estádio em jogo, etc.) seguindo `tile-spec-anim-next` e
preservando intactos os bits de flags (`+allbits+`, como energia)."
  (let ((grid (city-map city))
        (h (city-height city))
        (w (city-width city)))
    (dotimes (y h)
      (dotimes (x w)
        (let* ((raw (aref grid y x))
               (spec (get-tile-spec (logand raw +lomask+))))
          (when (and spec (tile-spec-anim-next spec))
            (let ((flags (logand raw +allbits+)))
              (set-tile-raw city x y
                            (logior (tile-spec-tile-number (tile-spec-anim-next spec))
                                    flags)))))))))

(defun check-growth (city)
  "A cada 4 unidades de `city-time`, recalcula a população exibida
`20 * (res + 8*com + 8*ind)`, dispara mensagens de marco populacional ao cruzar
2k, 10k, 50k, 100k ou 500k habitantes e atualiza `city-last-city-pop`."
  (when (= (mod (city-time city) 4) 0)
    (let ((new-pop (* (+ (city-res-pop city)
                         (* (city-com-pop city) 8)
                         (* (city-ind-pop city) 8))
                      20))
          (old-pop (city-last-city-pop city)))
      (when (/= old-pop 0)
        (let ((msg (cond
                     ((and (< old-pop 500000) (>= new-pop 500000)) :pop-500k-reached)
                     ((and (< old-pop 100000) (>= new-pop 100000)) :pop-100k-reached)
                     ((and (< old-pop 50000)  (>= new-pop 50000))  :pop-50k-reached)
                     ((and (< old-pop 10000)  (>= new-pop 10000))  :pop-10k-reached)
                     ((and (< old-pop 2000)   (>= new-pop 2000))   :pop-2k-reached)
                     (t nil))))
          (when msg
            (fire-city-message city msg nil))))
      (setf (city-last-city-pop city) new-pop))))

(defun do-messages (city)
  "Executa `check-growth` e avalia um calendário cíclico de 64 passos
(`(mod city-time 64)`) para emitir alertas de infraestrutura, serviços, finanças
e teto populacional (`res-cap`, `ind-cap`, `com-cap`, que travam as válvulas R/C/I
até a construção de estádio, porto ou aeroporto)."
  (check-growth city)
  (let ((total-zone-count (+ (city-res-zone-count city)
                             (city-com-zone-count city)
                             (city-ind-zone-count city)))
        (power-count (+ (city-nuclear-count city) (city-coal-count city)))
        (z (mod (city-time city) 64)))
    (case z
      (1  (when (>= (truncate total-zone-count 4) (city-res-zone-count city))
            (fire-city-message city :need-res nil)))
      (5  (when (>= (truncate total-zone-count 8) (city-com-zone-count city))
            (fire-city-message city :need-com nil)))
      (10 (when (>= (truncate total-zone-count 8) (city-ind-zone-count city))
            (fire-city-message city :need-ind nil)))
      (14 (when (and (> total-zone-count 10) (> (* total-zone-count 2) (city-road-total city)))
            (fire-city-message city :need-roads nil)))
      (18 (when (and (> total-zone-count 50) (> total-zone-count (city-rail-total city)))
            (fire-city-message city :need-rails nil)))
      (22 (when (and (> total-zone-count 10) (= power-count 0))
            (fire-city-message city :need-power nil)))
      ;; Atualização dos tetos de demanda (caps) por falta de estádio/porto/aeroporto.
      (26 (setf (city-res-cap city) (and (> (city-res-pop city) 500) (= (city-stadium-count city) 0)))
          (when (city-res-cap city)
            (fire-city-message city :need-stadium nil)))
      (28 (setf (city-ind-cap city) (and (> (city-ind-pop city) 70) (= (city-seaport-count city) 0)))
          (when (city-ind-cap city)
            (fire-city-message city :need-seaport nil)))
      (30 (setf (city-com-cap city) (and (> (city-com-pop city) 100) (= (city-airport-count city) 0)))
          (when (city-com-cap city)
            (fire-city-message city :need-airport nil)))
      (32 (let ((tm (+ (city-unpowered-zone-count city) (city-powered-zone-count city))))
            (when (and (/= tm 0)
                       (< (/ (float (city-powered-zone-count city) 1.0d0) (float tm 1.0d0)) 0.7d0))
              (fire-city-message city :blackouts nil))))
      (35 (when (> (city-pollution-average city) 60)
            (fire-city-message city :high-pollution nil)))
      (42 (when (> (city-crime-average city) 100)
            (fire-city-message city :high-crime nil)))
      (45 (when (and (> (city-total-pop city) 60) (= (city-fire-station-count city) 0))
            (fire-city-message city :need-firestation nil)))
      (48 (when (and (> (city-total-pop city) 60) (= (city-police-count city) 0))
            (fire-city-message city :need-police nil)))
      (51 (when (> (city-tax city) 12)
            (fire-city-message city :high-taxes nil)))
      (54 (when (and (< (city-road-effect city) 20) (> (city-road-total city) 30))
            (fire-city-message city :roads-need-funding nil)))
      (57 (when (and (< (city-fire-effect city) 700) (> (city-total-pop city) 20))
            (fire-city-message city :fire-need-funding nil)))
      (60 (when (and (< (city-police-effect city) 700) (> (city-total-pop city) 20))
            (fire-city-message city :police-need-funding nil)))
      (63 (when (> (city-traffic-average city) 60)
            (fire-city-message city :high-traffic nil))))))

(defun simulate-phase (city mod16)
  "Executa a fase MOD16 (0..15) da máquina de 16 fases do ciclo urbano:
0 = relógios, válvulas e `clear-census`; 1..8 = 8 bandas de `map-scan`;
9 = censo, impostos e avaliação; 10 = decaimento de ROG/tráfego, overlays e
mensagens; 11 = energia (`power-scan`); 12 = poluição/terreno/valor (`ptl-scan`);
13 = crime (`crime-scan`); 14 = densidade populacional (`pop-den-scan`);
15 = bombeiros (`fire-analysis`) e desastres (`do-disasters`)."
  (let ((band (truncate (city-width city) 8)))
    (ecase mod16
      (0
       (setf (city-scycle city) (mod (1+ (city-scycle city)) 1024))
       (incf (city-time city))
       (when (= (mod (city-scycle city) 2) 0)
         (set-valves city))
       (clear-census city))
      ;; 8 faixas verticais de varredura cobrindo [0, city-width).
      (1 (map-scan city (* 0 band) (* 1 band)))
      (2 (map-scan city (* 1 band) (* 2 band)))
      (3 (map-scan city (* 2 band) (* 3 band)))
      (4 (map-scan city (* 3 band) (* 4 band)))
      (5 (map-scan city (* 4 band) (* 5 band)))
      (6 (map-scan city (* 5 band) (* 6 band)))
      (7 (map-scan city (* 6 band) (* 7 band)))
      (8 (map-scan city (* 7 band) (city-width city)))
      (9
       (when (= (mod (city-time city) +census-rate+) 0)
         (take-census city)
         (when (= (mod (city-time city) (* +census-rate+ 12)) 0)
           (take-census-2 city))
         (fire-census-changed city))
       (collect-tax-partial city)
       (when (= (mod (city-time city) +tax-freq+) 0)
         (collect-tax city)
         (run-city-evaluation city)))
      (10
       (when (= (mod (city-scycle city) 5) 0)
         (dec-rog-mem city))
       (dec-traffic-mem city)
       (fire-map-overlay-data-changed city :traffic-overlay)
       (fire-map-overlay-data-changed city :transport)
       (fire-map-overlay-data-changed city :all)
       (fire-map-overlay-data-changed city :residential)
       (fire-map-overlay-data-changed city :commercial)
       (fire-map-overlay-data-changed city :industrial)
       (do-messages city))
      (11
       (power-scan city)
       (fire-map-overlay-data-changed city :power-overlay)
       (setf (city-new-power city) t))
      (12 (ptl-scan city))
      (13 (crime-scan city))
      (14 (pop-den-scan city))
      (15
       (fire-analysis city)
       (do-disasters city)))))

(defun step-sim (city)
  "Avança um passo da máquina de fases: incrementa `city-fcycle` (módulo 1024)
e despacha a fase `(mod fcycle 16)` em `simulate-phase`."
  (setf (city-fcycle city) (mod (1+ (city-fcycle city)) 1024))
  (simulate-phase city (mod (city-fcycle city) 16)))

(defun budget-time-p (city)
  "Retorna verdadeiro no instante exato em que o ciclo anual de orçamento deve
ser apresentado ao jogador: `city-time` positivo e múltiplo de `+tax-freq+`,
logo após a fase 9 (`(mod (1+ fcycle) 16) == 10`) e no tick par seguinte de `acycle`."
  (and (/= (city-time city) 0)
       (= (mod (city-time city) +tax-freq+) 0)
       (= (mod (1+ (city-fcycle city)) 16) 10)
       (= (mod (1+ (city-acycle city)) 2) 0)))

(defun animate (city)
  "Ponto de entrada principal de cada tick do front-end (equivalente a
`Micropolis.animate()`): incrementa `city-acycle` (módulo 960), avança uma fase
da simulação via `step-sim` em ticks pares, movimenta sprites (`move-objects`)
e atualiza animações de tiles (`animate-tiles`)."
  (setf (city-acycle city) (mod (1+ (city-acycle city)) 960))
  (when (= (mod (city-acycle city) 2) 0)
    (step-sim city))
  (move-objects city)
  (animate-tiles city))

(defun city-population (city)
  "Retorna a população total mais recente da cidade (`city-last-city-pop`)."
  (city-last-city-pop city))

(defun query-zone-status (city xpos ypos)
  "Monta e retorna o DTO `zone-status` para a ferramenta de consulta (Query Tool)
na coordenada (XPOS, YPOS), traduzindo os valores brutos das grades 2x2
(`pop-density`, `land-value-mem`, `crime-mem`, `pollution-mem`) e 8x8
(`rate-og-mem`) para os índices discretos de rótulos usados pela interface."
  (let* ((hx (truncate xpos 2))
         (hy (truncate ypos 2))
         (sx (truncate xpos 8))
         (sy (truncate ypos 8))
         (building (tile-description-number (get-tile city xpos ypos)))
         (pd (1+ (mod (truncate (aref (city-pop-density city) hy hx) 64) 4)))
         (lv-raw (aref (city-land-value-mem city) hy hx))
         (lv (1+ (cond ((< lv-raw 30) 4)
                       ((< lv-raw 80) 5)
                       ((< lv-raw 150) 6)
                       (t 7))))
         (cr (1+ (+ (mod (truncate (aref (city-crime-mem city) hy hx) 64) 4) 8)))
         (pol (1+ (max 13 (+ (mod (truncate (aref (city-pollution-mem city) hy hx) 64) 4) 12))))
         (rog-raw (aref (city-rate-og-mem city) sy sx))
         (rog (1+ (cond ((< rog-raw 0) 16)
                        ((= rog-raw 0) 17)
                        ((<= rog-raw 100) 18)
                        (t 19)))))
    (make-zone-status :building building
                      :pop-density pd
                      :land-value lv
                      :crime-level cr
                      :pollution pol
                      :growth-rate rog)))

(defun toggle-auto-budget (city)
  "Alterna a opção de aprovação automática do orçamento anual e notifica ouvintes."
  (setf (city-auto-budget city) (not (city-auto-budget city)))
  (fire-options-changed city))

(defun toggle-auto-bulldoze (city)
  "Alterna a opção de demolição automática ao construir sobre obstáculos e notifica ouvintes."
  (setf (city-auto-bulldoze city) (not (city-auto-bulldoze city)))
  (fire-options-changed city))

(defun toggle-disasters (city)
  "Alterna a flag `city-no-disasters` (habilita/desabilita desastres) e notifica ouvintes."
  (setf (city-no-disasters city) (not (city-no-disasters city)))
  (fire-options-changed city))
