;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; COMPORTAMENTOS DE TERRENO — PADRÃO STRATEGY VIA EQL-SPECIALIZERS EM CLOS
;;;; ==========================================================================
;;;;
;;;; Este módulo define a função genérica `process-tile` e as 6 estratégias de
;;;; comportamento de terreno (equivalentes a `TerrainBehavior.java`) invocadas
;;;; durante a varredura do mapa (`map-scan` nas fases 1..8 da simulação).
;;;;
;;;; Padrão Strategy idiomático em CLOS (*eql-specializers*):
;;;;   - No Java (MicropolisJ), cada tipo de comportamento exige uma subclasse
;;;;     ou `switch` sobre um enum `TerrainBehavior.B` instanciado em um mapa.
;;;;   - Em Common Lisp/CLOS, o recurso de *eql-specializers* permite especializar
;;;;     métodos diretamente sobre valores simbólicos individuais (`(b (eql :fire))`,
;;;;     `(b (eql :flood))`, etc.). A função genérica `process-tile` recebe a
;;;;     keyword lida de `tiles.rc` via `(tile-behavior tile)` e o despachante
;;;;     do CLOS seleciona automaticamente a estratégia exata, mantendo o conjunto
;;;;     de comportamentos aberto à extensão (como os 12 comportamentos de zonas
;;;;     definidos em `behaviors-zones.lisp`).
;;;;
;;;; As 6 estratégias de terreno implementadas neste arquivo:
;;;;   1. `:fire`        — Incrementa `fire-pop`, propaga fogo a vizinhos
;;;;                       combustíveis (destruindo zonas com `kill-zone` e
;;;;                       explodindo construções `> +izb+`) e pode se extinguir
;;;;                       em escombros a uma taxa acelerada pela cobertura de
;;;;                       bombeiros (`get-fire-station-coverage`).
;;;;   2. `:flood`       — Enquanto `city-flood-cnt /= 0`, alastra-se a vizinhos
;;;;                       alagáveis (destruindo centros de zona); quando o
;;;;                       contador zera, seca gradualmente de volta para `+dirt+`.
;;;;   3. `:radioactive` — Decaimento radioativo lento: chance 1/4096 por ciclo
;;;;                       de retornar a terreno limpo (`+dirt+`).
;;;;   4. `:road`        — Contabiliza estradas (`road-total`), aplica deterioração
;;;;                       por subfinanciamento (`city-road-effect < 30`), opera
;;;;                       a máquina de estados de pontes levadiças horizontais
;;;;                       e verticais (`%do-bridge`) para passagem de navios e
;;;;                       atualiza o visual do tile conforme o tráfego local.
;;;;   5. `:rail`        — Contabiliza trilhos (`rail-total`), tenta gerar trens
;;;;                       (`generate-train`) e aplica deterioração quando o
;;;;                       orçamento viário (`city-road-effect`) está baixo.
;;;;   6. `:explosion`   — Converte imediatamente o tile de explosão residual
;;;;                       (`+tinyexp+`) em escombros (`+rubble+`).
;;;;
;;;; Máquina de estados de pontes levadiças (`%do-bridge`):
;;;;   - Quando um navio (`:shi`) se aproxima a menos de `300/16` (= 18) tiles de
;;;;     uma ponte rodoviária fechada adjacente a um canal (`+channel+`), a ponte
;;;;     abre substituindo um padrão de 7 tiles (`+h-br-tab2+ -> +h-br-tab+` ou
;;;;     `+v-br-tab2+ -> +v-br-tab+`), revelando `+brwh+`/`+brwv+` navegáveis.
;;;;   - Quando todos os navios estão a mais de `340/16` (= 21) tiles de distância,
;;;;     o tile central aberto (`+brwh+` ou `+brwv+`) fecha os 7 tiles de volta ao
;;;;     estado fechado (`+h-br-tab+ -> +h-br-tab2+` ou `+v-br-tab+ -> +v-br-tab2+`).

(in-package #:micropolis-cl.engine)

(defgeneric process-tile (behavior city xpos ypos tile)
  (:documentation "Despacha o comportamento de simulação por tile durante `map-scan`,
especializando BEHAVIOR via *eql-specializers* nas keywords carregadas de `tiles.rc`.
As estratégias de terreno vivem neste arquivo e as de zonas/prédios cívicos em
`behaviors-zones.lisp`."))

(defparameter +tb-dx+ #(0 1 0 -1)
  "Deslocamentos horizontais ortogonais (Norte, Leste, Sul, Oeste) para vizinhança 4-conectada.")
(defparameter +tb-dy+ #(-1 0 1 0)
  "Deslocamentos verticais ortogonais (Norte, Leste, Sul, Oeste) para vizinhança 4-conectada.")
(defparameter +traffic-density-tab+ (vector +roadbase+ +ltrfbase+ +htrfbase+)
  "Tiles base das três faixas visuais de densidade de tráfego rodoviário:
índice 0 = livre (`+roadbase+`), 1 = moderado (`+ltrfbase+`), 2 = intenso (`+htrfbase+`).")

;;; ============================================================================
;;; :fire — Propagação e Extinção de Incêndios
;;; ============================================================================

(defmethod process-tile ((b (eql :fire)) city xpos ypos tile)
  "Processa um tile em chamas: contabiliza `fire-pop` e, com chance 1/4, tenta
espalhar o fogo aos 4 vizinhos ortogonais combustíveis (destruindo zonas e
detonando prédios maiores que `+izb+`). Em seguida testa a extinção para escombros
com probabilidade guiada por `get-fire-station-coverage` (taxa 1/2 a 1/11)."
  (declare (ignore tile))
  (incf (city-fire-pop city))
  (let ((rng (city-prng city)))
    (when (/= (jrand-next-int rng 4) 0)
      (return-from process-tile))
    ;; Propagação probabilística (1/8 por direção) para os 4 vizinhos ortogonais.
    (dotimes (dir 4)
      (when (= (jrand-next-int rng 8) 0)
        (let ((xtem (+ xpos (aref +tb-dx+ dir)))
              (ytem (+ ypos (aref +tb-dy+ dir))))
          (when (test-bounds city xtem ytem)
            (let ((c (get-tile city xtem ytem)))
              (when (tile-combustible-p c)
                (when (tile-zone-center-p c)
                  (kill-zone city xtem ytem c)
                  (when (> c +izb+)
                    (make-explosion city xtem ytem)))
                (set-tile city xtem ytem (+ +fire+ (jrand-next-int rng 4)))))))))
    ;; Quanto maior a cobertura dos bombeiros, menor `rate` e maior a chance `1/(rate+1)` de apagar.
    (let* ((cov (get-fire-station-coverage city xpos ypos))
           (rate (cond ((> cov 100) 1)
                       ((> cov 20)  2)
                       ((/= cov 0)  3)
                       (t 10))))
      (when (= (jrand-next-int rng (1+ rate)) 0)
        (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4)))))))

;;; ============================================================================
;;; :flood — Alastramento e Drenagem de Enchentes
;;; ============================================================================

(defmethod process-tile ((b (eql :flood)) city xpos ypos tile)
  "Processa um tile alagado: enquanto `city-flood-cnt` for diferente de zero,
alaga vizinhos ortogonais combustíveis, de terra ou mata (destruindo centros de
zona) com chance 1/8 cada; quando a enchente cessa, drena para `+dirt+` com
chance 1/16 por ciclo."
  (declare (ignore tile))
  (let ((rng (city-prng city)))
    (if (/= (city-flood-cnt city) 0)
        (dotimes (z 4)
          (when (= (jrand-next-int rng 8) 0)
            (let ((xx (+ xpos (aref +tb-dx+ z)))
                  (yy (+ ypos (aref +tb-dy+ z))))
              (when (test-bounds city xx yy)
                (let ((tt (get-tile city xx yy)))
                  (when (or (tile-combustible-p tt)
                            (= tt +dirt+)
                            (and (>= tt +woods5+) (< tt +flood+)))
                    (when (tile-zone-center-p tt)
                      (kill-zone city xx yy tt))
                    (set-tile city xx yy (+ +flood+ (jrand-next-int rng 3)))))))))
        (when (= (jrand-next-int rng 16) 0)
          (set-tile city xpos ypos +dirt+)))))

;;; ============================================================================
;;; :radioactive — Decaimento de Contaminação Radioativa
;;; ============================================================================

(defmethod process-tile ((b (eql :radioactive)) city xpos ypos tile)
  "Processa um tile radioativo (`+radtile+`): decai espontaneamente para terreno
limpo (`+dirt+`) com probabilidade 1/4096 a cada varredura."
  (declare (ignore tile))
  (when (= (jrand-next-int (city-prng city) 4096) 0)
    (set-tile city xpos ypos +dirt+)))

;;; ============================================================================
;;; :road — Estradas, Tráfego Visual e Máquina de Estados de Pontes Levadiças
;;; ============================================================================

(defparameter +h-bridge-dx+ #(-2 2 -2 -1 0 1 2)
  "Deslocamentos horizontais relativos dos 7 tiles que compõem uma ponte levadiça horizontal.")
(defparameter +h-bridge-dy+ #(-1 -1 0 0 0 0 0)
  "Deslocamentos verticais relativos dos 7 tiles que compõem uma ponte levadiça horizontal.")
(defparameter +h-br-tab+
  (vector +hbrdg1+ +hbrdg3+ +hbrdg0+ +river+ +brwh+ +river+ +hbrdg2+)
  "Padrão de 7 tiles da ponte levadiça horizontal no estado ABERTO (com `+brwh+` no centro).")
(defparameter +h-br-tab2+
  (vector +river+ +river+ +hbridge+ +hbridge+ +hbridge+ +hbridge+ +hbridge+)
  "Padrão de 7 tiles da ponte levadiça horizontal no estado FECHADO (tráfego rodoviário livre).")

(defparameter +v-bridge-dx+ #(0 1 0 0 0 0 1)
  "Deslocamentos horizontais relativos dos 7 tiles que compõem uma ponte levadiça vertical.")
(defparameter +v-bridge-dy+ #(-2 -2 -1 0 1 2 2)
  "Deslocamentos verticais relativos dos 7 tiles que compõem uma ponte levadiça vertical.")
(defparameter +v-br-tab+
  (vector +vbrdg0+ +vbrdg1+ +river+ +brwv+ +river+ +vbrdg2+ +vbrdg3+)
  "Padrão de 7 tiles da ponte levadiça vertical no estado ABERTO (com `+brwv+` no centro).")
(defparameter +v-br-tab2+
  (vector +vbridge+ +river+ +vbridge+ +vbridge+ +vbridge+ +vbridge+ +river+)
  "Padrão de 7 tiles da ponte levadiça vertical no estado FECHADO (tráfego rodoviário livre).")

(defun %get-boat-dis (city xpos ypos)
  "Calcula a menor distância de Manhattan (em tiles) entre (XPOS, YPOS) e qualquer
navio (`:shi`) visível em CITY, ou retorna 99999 se não houver navios."
  (let ((dist 99999))
    (dolist (s (city-sprites city))
      (when (and (sprite-visible-p s) (eq (sprite-kind s) :shi))
        (let* ((sx (truncate (sprite-x s) 16))
               (sy (truncate (sprite-y s) 16))
               (d (+ (abs (- xpos sx)) (abs (- ypos sy)))))
          (when (< d dist) (setf dist d)))))
    dist))

(defun %apply-bridge-change (city xpos ypos dx dy from-tab to-tab)
  "Aplica uma transição de 7 tiles na ponte levadiça centrada em (XPOS, YPOS),
substituindo cada posição `(xpos+dx[z], ypos+dy[z])` por `to-tab[z]` apenas se o
tile atual coincidir com `from-tab[z]` ou `+channel+`."
  (dotimes (z 7)
    (let ((x (+ xpos (aref dx z)))
          (y (+ ypos (aref dy z))))
      (when (test-bounds city x y)
        (let ((cur (get-tile city x y)))
          (when (or (= cur (aref from-tab z)) (= cur +channel+))
            (set-tile city x y (aref to-tab z))))))))

(defun %do-bridge (city xpos ypos tile)
  "Executa a máquina de estados das pontes levadiças sobre canais navegáveis.
Retorna T se o tile participou do estado de ponte levadiça (interrompendo a
atualização normal de tráfego) ou NIL caso seja uma ponte comum sem mudança:
- Se aberta (`+brwv+` ou `+brwh+`), fecha com chance 1/4 quando o navio mais
  próximo está a mais de `340/16` (= 21) tiles de distância.
- Se fechada e há um navio a menos de `300/16` (= 18) tiles, abre com chance 1/8
  (bit 0 de TILE distingue orientação vertical vs. horizontal) desde que o tile
  adjacente correspondente seja `+channel+`."
  (let ((rng (city-prng city)))
    (cond
      ((= tile +brwv+)
       (when (and (= (jrand-next-int rng 4) 0)
                  (> (%get-boat-dis city xpos ypos) (truncate 340 16)))
         (%apply-bridge-change city xpos ypos +v-bridge-dx+ +v-bridge-dy+ +v-br-tab+ +v-br-tab2+))
       t)
      ((= tile +brwh+)
       (when (and (= (jrand-next-int rng 4) 0)
                  (> (%get-boat-dis city xpos ypos) (truncate 340 16)))
         (%apply-bridge-change city xpos ypos +h-bridge-dx+ +h-bridge-dy+ +h-br-tab+ +h-br-tab2+))
       t)
      ((and (< (%get-boat-dis city xpos ypos) (truncate 300 16))
            (= (jrand-next-int rng 8) 0))
       ;; Paridade do código do tile indica ponte vertical (ímpar) ou horizontal (par).
       (if (/= (logand tile 1) 0)
           (when (and (< xpos (1- (city-width city)))
                      (= (get-tile city (1+ xpos) ypos) +channel+))
             (%apply-bridge-change city xpos ypos +v-bridge-dx+ +v-bridge-dy+ +v-br-tab2+ +v-br-tab+)
             t)
           (when (and (> ypos 0)
                      (= (get-tile city xpos (1- ypos)) +channel+))
             (%apply-bridge-change city xpos ypos +h-bridge-dx+ +h-bridge-dy+ +h-br-tab2+ +h-br-tab+)
             t)))
      (t nil))))

(defmethod process-tile ((b (eql :road)) city xpos ypos tile)
  "Processa um tile rodoviário ou ponte: incrementa `road-total` (pontes valem
+4 extras para custo de manutenção; tráfego intenso vale +1 extra), testa
deterioração quando `city-road-effect < 30` (exceto cruzamentos condutivos com
energia), aciona `%do-bridge` para tiles não combustíveis (pontes) e sincroniza
a variante visual do tile (livre/moderado/intenso) com `get-traffic-density`."
  (incf (city-road-total city))
  (let ((rng (city-prng city)))
    ;; Deterioração por falta de verba viária (ponte colapsa em rio; estrada em escombros).
    (when (and (< (city-road-effect city) 30)
               (= (jrand-next-int rng 512) 0)
               (not (tile-conductive-p tile))
               (< (city-road-effect city) (jrand-next-int rng 32)))
      (if (tile-over-water-p tile)
          (set-tile city xpos ypos +river+)
          (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4))))
      (return-from process-tile))
    ;; Pontes rodoviárias não são combustíveis: custam 5x no total e rodam `%do-bridge`.
    (unless (tile-combustible-p tile)
      (incf (city-road-total city) 4)
      (when (%do-bridge city xpos ypos tile)
        (return-from process-tile)))
    ;; Mapeia densidade de tráfego (0..63, 64..191, >=192) para o bloco visual de 16 tiles.
    (let* ((tden (cond ((< tile +ltrfbase+) 0)
                       ((< tile +htrfbase+) 1)
                       (t (incf (city-road-total city)) 2)))
           (trf (get-traffic-density city xpos ypos))
           (new-level (cond ((< trf 64) 0)
                            ((< trf 192) 1)
                            (t 2))))
      (when (/= tden new-level)
        (let ((z (+ (logand (- tile +roadbase+) 15)
                    (aref +traffic-density-tab+ new-level))))
          (set-tile city xpos ypos z))))))

;;; ============================================================================
;;; :rail — Trilhos Ferroviários
;;; ============================================================================

(defmethod process-tile ((b (eql :rail)) city xpos ypos tile)
  "Processa um tile ferroviário: incrementa `rail-total`, tenta gerar um trem
(`generate-train`) e aplica deterioração por subfinanciamento viário quando
`city-road-effect < 30` (exceto travessias condutivas de linha de energia)."
  (incf (city-rail-total city))
  (generate-train city xpos ypos)
  (let ((rng (city-prng city)))
    (when (and (< (city-road-effect city) 30)
               (= (jrand-next-int rng 512) 0)
               (not (tile-conductive-p tile))
               (< (city-road-effect city) (jrand-next-int rng 32)))
      (if (tile-over-water-p tile)
          (set-tile city xpos ypos +river+)
          (set-tile city xpos ypos (+ +rubble+ (jrand-next-int rng 4)))))))

;;; ============================================================================
;;; :explosion — Resíduo de Explosão em Mapa
;;; ============================================================================

(defmethod process-tile ((b (eql :explosion)) city xpos ypos tile)
  "Converte um tile de explosão residual (`+tinyexp+`) em um dos 4 tiles de
escombros (`+rubble+ .. +rubble+3`) na primeira varredura que o alcançar."
  (declare (ignore tile))
  (set-tile city xpos ypos (+ +rubble+ (jrand-next-int (city-prng city) 4))))
