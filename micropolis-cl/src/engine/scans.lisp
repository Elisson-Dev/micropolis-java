;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Spatial analysis scans and diffusion filters: popDenScan, ptlScan,
;;;; crimeScan, fireAnalysis, traffic/ROG decay, and grid accessors.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO — VARREDURAS ESPACIAIS, MAPAS MULTIESCALA E DIFUSÃO 2D
;;;; ==========================================================================
;;;;
;;;; 1. Mapas espaciais multiescala:
;;;;    Para economizar memória e acelerar a difusão de grandezas contínuas,
;;;;    o motor do Micropolis armazena sobreposições em três resoluções
;;;;    reduzidas relativas ao mapa principal (`width × height`):
;;;;    - Escala 1:2 (células 2×2, índice via `(truncate coord 2)`):
;;;;      `land-value-mem`, `trf-density`, `pop-density`, `pollution-mem` e
;;;;      `crime-mem`.
;;;;    - Escala 1:4 (células 4×4, índice via `(truncate coord 4)`):
;;;;      `terrain-mem` (bônus cênico de água/floresta) e `com-rate` (acesso
;;;;      ao mercado interno).
;;;;    - Escala 1:8 (células 8×8, índice via `(truncate coord 8)`):
;;;;      `fire-st-map`, `fire-rate`, `police-map`, `police-map-effect` e
;;;;      `rate-og-mem` (taxa de crescimento — *Rate of Growth*, ROG).
;;;;
;;;; 2. Filtros de suavização 2D (convolução / difusão discreta):
;;;;    - `do-smooth`: soma de 5 pontos (próprio + 4 vizinhos ortogonais)
;;;;      dividida por 4 (`truncate`), saturada em 255. Como divide 5 parcelas
;;;;      por 4, difunde a intensidade preservando o alcance espacial.
;;;;    - `smooth-terrain`: filtro 4×4 `(vizinhos / 4) + (próprio / 2)`.
;;;;    - `smooth-fire-police-map`: filtro 8×8 `((vizinhos / 4) + próprio) / 2`,
;;;;      aplicado 3 vezes consecutivas para modelar o raio de cobertura de
;;;;      delegacias e quartéis de bombeiros.
;;;;
;;;; 3. Fases de varredura e decaimento temporal:
;;;;    - `pop-den-scan` (Fase 14) + centro de massa: varre todos os centros
;;;;      de zona, calcula a densidade populacional (`do-free-pop` +
;;;;      `compute-pop-den`), suaviza 3× com `do-smooth`, grava valores
;;;;      dobrados em `pop-density`, atualiza `com-rate` (`dist-int-market`) e
;;;;      recalcula o centro de massa `(center-mass-x, center-mass-y)` como a
;;;;      média aritmética das coordenadas das zonas.
;;;;    - `ptl-scan` (Fase 12 — Poluição, Terreno e Valor do Terreno): agrega
;;;;      blocos 2×2; tiles naturais (`< +rubble+`, água/floresta) somam +15 ao
;;;;      terreno (`qtem`, 4×4) enquanto os demais contribuem com poluição e
;;;;      sinalizam área construída (`lvflag`). O valor do terreno combina
;;;;      proximidade ao centro de massa + terreno - poluição - penalidade por
;;;;      crime > 190 (`[1, 250]`). Depois suaviza poluição 2×, registra média
;;;;      e pico (`pollution-max-x/y`) e suaviza o terreno.
;;;;    - `crime-scan` (Fase 13): suaviza `police-map` 3×, copia para
;;;;      `police-map-effect` e calcula criminalidade onde há valor de terreno:
;;;;      `clamp(min(300, (128 - lv) + pop-den) - cobertura-policial, 0, 250)`.
;;;;    - `fire-analysis` (Fase 15): suaviza `fire-st-map` 3× e copia para
;;;;      `fire-rate`.
;;;;    - Decaimento e tráfego: `dec-rog-mem` faz o ROG convergir lentamente
;;;;      para 0 (saturação `[-200, 200]`); `dec-traffic-mem` dissipa o
;;;;      congestionamento (`-34` acima de 200, `-24` acima de 24, ou zera);
;;;;      `add-traffic` acumula tráfego e aciona o gancho genérico CLOS
;;;;      `redirect-helicopter-to-traffic` (implementado em `sprites.lisp`)
;;;;      quando o tráfego passa de 240 (probabilidade 1/6).
;;;;
;;;; 4. Conceitos de Common Lisp utilizados neste arquivo:
;;;;    - `declare` com `(simple-array (signed-byte 32) (* *))`: permite ao
;;;;      compilador gerar acesso direto sem boxing nos laços 2D de convolução.
;;;;    - `array-dimension` e `aref`: introspecção de dimensões (linha = eixo 0,
;;;;      coluna = eixo 1) e indexação `(aref matriz y x)`.
;;;;    - `truncate`: divisão inteira truncada em direção a zero (equivalente
;;;;      ao operador `/` inteiro do Java).
;;;;    - `defgeneric` com `(:documentation "...")`: define um ponto de extensão
;;;;      polimórfico (CLOS) mantendo `scans.lisp` desacoplado de `sprites.lisp`.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Auxiliares de Consulta às Grades Multiescala
;;; ============================================================================

(defun get-fire-station-coverage (city xpos ypos)
  "Retorna o nível de cobertura de bombeiros na coordenada de mapa (XPOS, YPOS),
consultando a grade 8×8 `city-fire-rate`."
  (aref (city-fire-rate city) (truncate ypos 8) (truncate xpos 8)))

(defun get-land-value (city xpos ypos)
  "Retorna o valor do terreno em (XPOS, YPOS) a partir da grade 2×2
`city-land-value-mem`, ou 0 se a coordenada estiver fora dos limites do mapa."
  (if (test-bounds city xpos ypos)
      (aref (city-land-value-mem city) (truncate ypos 2) (truncate xpos 2))
      0))

(defun get-traffic-density (city xpos ypos)
  "Retorna a densidade de tráfego em (XPOS, YPOS) a partir da grade 2×2
`city-trf-density`, ou 0 se a coordenada estiver fora dos limites do mapa."
  (if (test-bounds city xpos ypos)
      (aref (city-trf-density city) (truncate ypos 2) (truncate xpos 2))
      0))

(defun get-population-density (city xpos ypos)
  "Retorna a densidade populacional em (XPOS, YPOS) na grade 2×2
`city-pop-density`."
  (aref (city-pop-density city) (truncate ypos 2) (truncate xpos 2)))

(defun location-of-max-pollution (city)
  "Retorna uma `city-location` com as coordenadas de mapa do ponto de maior
poluição registrado no último `ptl-scan`."
  (make-city-location (city-pollution-max-x city) (city-pollution-max-y city)))

(defun get-dis-cc (city x y)
  "Calcula a distância de Manhattan (em escala 2×2) entre a célula (X, Y) e o
centro de massa urbano de CITY, limitada ao máximo de 32."
  (let* ((xdis (abs (- x (truncate (city-center-mass-x city) 2))))
         (ydis (abs (- y (truncate (city-center-mass-y city) 2))))
         (z (+ xdis ydis)))
    (min 32 z)))

;;; ============================================================================
;;; Filtros de Suavização 2D (Difusão Espacial)
;;; ============================================================================

(defun do-smooth (tem)
  "Aplica o filtro clássico de suavização 2D de 5 pontos do Micropolis sobre a
matriz TEM: soma o valor central com os até 4 vizinhos ortogonais, divide por
4 (`truncate`) e limita o resultado a 255. Retorna uma nova matriz."
  (declare (type (simple-array (signed-byte 32) (* *)) tem))
  (let* ((h (array-dimension tem 0))
         (w (array-dimension tem 1))
         (tem2 (make-array (list h w) :element-type '(signed-byte 32) :initial-element 0)))
    (dotimes (y h)
      (dotimes (x w)
        ;; Acumula a célula central e seus vizinhos ortogonais dentro dos limites
        (let ((z (aref tem y x)))
          (when (> x 0)        (incf z (aref tem y (1- x))))
          (when (< (1+ x) w)   (incf z (aref tem y (1+ x))))
          (when (> y 0)        (incf z (aref tem (1- y) x)))
          (when (< (1+ y) h)   (incf z (aref tem (1+ y) x)))
          ;; Divisão por 4 (e não 5) preserva a amplitude ao difundir o campo
          (setf z (truncate z 4))
          (when (> z 255) (setf z 255))
          (setf (aref tem2 y x) z))))
    tem2))

(defun smooth-terrain (qtem)
  "Aplica o filtro de difusão de terreno em escala 4×4 sobre QTEM:
`(soma_dos_4_vizinhos / 4) + (valor_próprio / 2)`. Retorna uma nova matriz."
  (declare (type (simple-array (signed-byte 32) (* *)) qtem))
  (let* ((qwy (array-dimension qtem 0))
         (qwx (array-dimension qtem 1))
         (mem (make-array (list qwy qwx) :element-type '(signed-byte 32) :initial-element 0)))
    (dotimes (y qwy)
      (dotimes (x qwx)
        (let ((z 0))
          (when (> x 0)        (incf z (aref qtem y (1- x))))
          (when (< (1+ x) qwx) (incf z (aref qtem y (1+ x))))
          (when (> y 0)        (incf z (aref qtem (1- y) x)))
          (when (< (1+ y) qwy) (incf z (aref qtem (1+ y) x)))
          (setf (aref mem y x) (+ (truncate z 4) (truncate (aref qtem y x) 2))))))
    mem))

(defun smooth-fire-police-map (omap)
  "Aplica o filtro de cobertura em escala 8×8 usado por polícia e bombeiros:
`((soma_dos_4_vizinhos / 4) + valor_próprio) / 2`. Retorna uma nova matriz."
  (declare (type (simple-array (signed-byte 32) (* *)) omap))
  (let* ((smy (array-dimension omap 0))
         (smx (array-dimension omap 1))
         (nmap (make-array (list smy smx) :element-type '(signed-byte 32) :initial-element 0)))
    (dotimes (sy smy)
      (dotimes (sx smx)
        (let ((edge 0))
          (when (> sx 0)        (incf edge (aref omap sy (1- sx))))
          (when (< (1+ sx) smx) (incf edge (aref omap sy (1+ sx))))
          (when (> sy 0)        (incf edge (aref omap (1- sy) sx)))
          (when (< (1+ sy) smy) (incf edge (aref omap (1+ sy) sx)))
          (setf edge (+ (truncate edge 4) (aref omap sy sx)))
          (setf (aref nmap sy sx) (truncate edge 2)))))
    nmap))

;;; ============================================================================
;;; Densidade Populacional, Centro de Massa e Taxa Comercial (Fase 14)
;;; ============================================================================

(defun do-free-pop (city xpos ypos)
  "Conta quantas casas individuais (tiles entre `+lhthr+` e `+hhthr+`) existem
no bloco 3×3 centrado em (XPOS, YPOS)."
  (let ((count 0))
    (loop for x from (1- xpos) to (1+ xpos) do
      (loop for y from (1- ypos) to (1+ ypos) do
        (when (test-bounds city x y)
          (let ((loc (get-tile city x y)))
            (when (<= +lhthr+ loc +hhthr+)
              (incf count))))))
    count))

(defun compute-pop-den (city x y tile)
  "Retorna a contribuição bruta de densidade populacional do centro de zona
TILE em (X, Y): casas soltas para `+resclr+`, população residencial direta
abaixo de `+combase+`, ou populações comercial/industrial multiplicadas por 8."
  (cond
    ((= tile +resclr+)  (do-free-pop city x y))
    ((< tile +combase+) (residential-zone-pop tile))
    ((< tile +indbase+) (* (commercial-zone-pop tile) 8))
    ((< tile +portbase+) (* (industrial-zone-pop tile) 8))
    (t 0)))

(defun dist-int-market (city)
  "Preenche a grade 4×4 `city-com-rate` medindo a atratividade do mercado
interno pela proximidade ao centro de massa: `64 - (dis-cc(4x, 4y) / 4)`."
  (let* ((cr (city-com-rate city))
         (h (array-dimension cr 0))
         (w (array-dimension cr 1)))
    (dotimes (y h)
      (dotimes (x w)
        (let ((z (- 64 (truncate (get-dis-cc city (* x 4) (* y 4)) 4))))
          (setf (aref cr y x) z))))))

(defun pop-den-scan (city)
  "Executa a varredura de densidade populacional e centro de massa (Fase 14):
acumula a densidade de todos os centros de zona em escala 2×2 (`min(254,
pop * 8)`), suaviza 3× com `do-smooth`, grava valores dobrados em
`city-pop-density`, atualiza `city-com-rate`, recalcula o centro de massa
urbano e notifica as sobreposições `:popden-overlay` e `:growthrate-overlay`."
  (let* ((xtot 0)
         (ytot 0)
         (zone-count 0)
         (width (city-width city))
         (height (city-height city))
         (hw (truncate (1+ width) 2))
         (hh (truncate (1+ height) 2))
         (tem (make-array (list hh hw) :element-type '(signed-byte 32) :initial-element 0)))
    ;; Coleta densidade e soma coordenadas de todos os centros de zona do mapa
    (dotimes (x width)
      (dotimes (y height)
        (let ((tile (get-tile city x y)))
          (when (tile-zone-center-p tile)
            (let ((den (* (compute-pop-den city x y tile) 8)))
              (when (> den 254) (setf den 254))
              (setf (aref tem (truncate y 2) (truncate x 2)) den)
              (incf xtot x)
              (incf ytot y)
              (incf zone-count))))))
    ;; 3 passagens de suavização para difundir a densidade populacional
    (setf tem (do-smooth tem)
          tem (do-smooth tem)
          tem (do-smooth tem))
    ;; Grava em `pop-density` dobrando os valores suavizados
    (let ((pd (city-pop-density city)))
      (dotimes (x hw)
        (dotimes (y hh)
          (setf (aref pd y x) (* 2 (aref tem y x))))))
    (dist-int-market city)
    ;; Centro de massa = média das coordenadas das zonas (ou centro do mapa se vazio)
    (if (/= zone-count 0)
        (setf (city-center-mass-x city) (truncate xtot zone-count)
              (city-center-mass-y city) (truncate ytot zone-count))
        (setf (city-center-mass-x city) hw
              (city-center-mass-y city) hh))
    (fire-map-overlay-data-changed city :popden-overlay)
    (fire-map-overlay-data-changed city :growthrate-overlay)))

(defun calculate-center-mass (city)
  "Alias conveniente que recalcula o centro de massa urbano invocando
`pop-den-scan`."
  (pop-den-scan city))

;;; ============================================================================
;;; Varredura de Poluição, Terreno e Valor do Terreno (Fase 12 — ptlScan)
;;; ============================================================================

(defun ptl-scan (city)
  "Executa a varredura conjunta de Poluição, Terreno e Valor do Terreno
(Fase 12). Percorre blocos 2×2 para acumular bônus cênico de água/floresta
(`qtem`, 4×4) e emissões de poluição (`tem`, 2×2), calcula `city-land-value-mem`
e `city-land-value-average`, suaviza a poluição 2× com `do-smooth` atualizando
`city-pollution-mem`, média e pico de poluição, suaviza `city-terrain-mem` e
notifica as sobreposições `:pollute-overlay` e `:landvalue-overlay`."
  (let* ((w (city-width city))
         (h (city-height city))
         (qx (truncate (+ w 3) 4))
         (qy (truncate (+ h 3) 4))
         (qtem (make-array (list qy qx) :element-type '(signed-byte 32) :initial-element 0))
         (hwldx (truncate (+ w 1) 2))
         (hwldy (truncate (+ h 1) 2))
         (tem (make-array (list hwldy hwldx) :element-type '(signed-byte 32) :initial-element 0))
         (lv-mem (city-land-value-mem city))
         (pol-mem (city-pollution-mem city))
         (cr-mem (city-crime-mem city))
         (ter-mem (city-terrain-mem city))
         (lv-total 0)
         (lv-count 0))
    ;; Passo 1: agrega cada bloco 2×2 de tiles em poluição, terreno e valor do terreno
    (dotimes (x hwldx)
      (dotimes (y hwldy)
        (let ((plevel 0)
              (lvflag 0)
              (zx (* 2 x))
              (zy (* 2 y)))
          (loop for mx from zx to (1+ zx) do
            (loop for my from zy to (1+ zy) do
              (let ((tile (get-tile city mx my)))
                (when (/= tile +dirt+)
                  ;; Tiles abaixo de `+rubble+` são água/floresta: somam +15 ao terreno 4×4
                  (if (< tile +rubble+)
                      (incf (aref qtem (truncate y 2) (truncate x 2)) 15)
                      (progn
                        (incf plevel (tile-pollution-value tile))
                        (when (tile-constructed-p tile)
                          (incf lvflag))))))))
          ;; Trata saturação/underflow de poluição na célula 2×2
          (when (< plevel 0) (setf plevel 250))
          (when (> plevel 255) (setf plevel 255))
          (setf (aref tem y x) plevel)
          ;; Valor do terreno só é atribuído a blocos com algum tile construído (`lvflag /= 0`):
          ;; base = 4 * (34 - dist_ao_centro) + bônus_terreno - poluição - (20 se crime > 190)
          (if (/= lvflag 0)
              (let ((dis (* (- 34 (get-dis-cc city x y)) 4)))
                (incf dis (aref ter-mem (truncate y 2) (truncate x 2)))
                (decf dis (aref pol-mem y x))
                (when (> (aref cr-mem y x) 190) (decf dis 20))
                (when (> dis 250) (setf dis 250))
                (when (< dis 1)   (setf dis 1))
                (setf (aref lv-mem y x) dis)
                (incf lv-total dis)
                (incf lv-count))
              (setf (aref lv-mem y x) 0)))))
    (setf (city-land-value-average city)
          (if (/= lv-count 0) (truncate lv-total lv-count) 0))
    ;; Passo 2: difunde a poluição com 2 passagens de `do-smooth`
    (setf tem (do-smooth tem)
          tem (do-smooth tem))
    ;; Passo 3: grava `pol-mem`, calcula média de poluição e localiza o pico
    ;; (desempate aleatório com chance 1/4 evita viés fixo pelo canto superior esquerdo)
    (let ((pcount 0)
          (ptotal 0)
          (pmax 0)
          (rng (city-prng city)))
      (dotimes (x hwldx)
        (dotimes (y hwldy)
          (let ((z (aref tem y x)))
            (setf (aref pol-mem y x) z)
            (when (/= z 0)
              (incf pcount)
              (incf ptotal z)
              (when (or (> z pmax)
                        (and (= z pmax) (= (jrand-next-int rng 4) 0)))
                (setf pmax z
                      (city-pollution-max-x city) (* 2 x)
                      (city-pollution-max-y city) (* 2 y)))))))
      (setf (city-pollution-average city)
            (if (/= pcount 0) (truncate ptotal pcount) 0)))
    ;; Passo 4: suaviza o mapa de bônus de terreno 4×4
    (setf (city-terrain-mem city) (smooth-terrain qtem))
    (fire-map-overlay-data-changed city :pollute-overlay)
    (fire-map-overlay-data-changed city :landvalue-overlay)))

;;; ============================================================================
;;; Varredura de Criminalidade (Fase 13) e Análise de Incêndio (Fase 15)
;;; ============================================================================

(defun crime-scan (city)
  "Executa a varredura de criminalidade e cobertura policial (Fase 13):
suaviza `city-police-map` 3×, copia o resultado para `city-police-map-effect`,
calcula o crime em cada célula 2×2 com valor de terreno não nulo via
`clamp(min(300, (128 - land-value) + pop-density) - police-coverage, 0, 250)`,
atualiza média e pico de crime e notifica `:police-overlay`."
  (let ((pm (city-police-map city)))
    ;; 3 passagens de difusão espalham a cobertura das delegacias na grade 8×8
    (setf pm (smooth-fire-police-map pm)
          pm (smooth-fire-police-map pm)
          pm (smooth-fire-police-map pm)
          (city-police-map city) pm)
    ;; Espelha a cobertura difundida no mapa de efeito efetivo
    (let* ((pme (city-police-map-effect city))
           (smy (array-dimension pm 0))
           (smx (array-dimension pm 1)))
      (dotimes (sy smy)
        (dotimes (sx smx)
          (setf (aref pme sy sx) (aref pm sy sx)))))
    (let* ((lv-mem (city-land-value-mem city))
           (pd (city-pop-density city))
           (cr-mem (city-crime-mem city))
           (hh (array-dimension lv-mem 0))
           (hw (array-dimension lv-mem 1))
           (rng (city-prng city))
           (count 0)
           (sum 0)
           (cmax 0))
      (dotimes (hy hh)
        (dotimes (hx hw)
          (let ((val (aref lv-mem hy hx)))
            (if (/= val 0)
                (progn
                  (incf count)
                  ;; Terrenos mais baratos (128 - val) e mais densos elevam o crime;
                  ;; cobertura policial na célula 8×8 correspondente (hy/4, hx/4) o reduz.
                  (let ((z (+ (- 128 val) (aref pd hy hx))))
                    (setf z (min 300 z))
                    (decf z (aref pm (truncate hy 4) (truncate hx 4)))
                    (setf z (max 0 (min 250 z))
                          (aref cr-mem hy hx) z)
                    (incf sum z)
                    (when (or (> z cmax)
                              (and (= z cmax) (= (jrand-next-int rng 4) 0)))
                      (setf cmax z
                            (city-crime-max-x city) (* hx 2)
                            (city-crime-max-y city) (* hy 2)))))
                (setf (aref cr-mem hy hx) 0)))))
      (setf (city-crime-average city)
            (if (/= count 0) (truncate sum count) 0)))
    (fire-map-overlay-data-changed city :police-overlay)))

(defun fire-analysis (city)
  "Executa a análise de cobertura de bombeiros (Fase 15): aplica 3 passagens
de `smooth-fire-police-map` sobre `city-fire-st-map`, copia o resultado para
`city-fire-rate` e notifica a sobreposição `:fire-overlay`."
  (let ((fm (city-fire-st-map city)))
    (setf fm (smooth-fire-police-map fm)
          fm (smooth-fire-police-map fm)
          fm (smooth-fire-police-map fm)
          (city-fire-st-map city) fm)
    (let* ((fr (city-fire-rate city))
           (smy (array-dimension fm 0))
           (smx (array-dimension fm 1)))
      (dotimes (sy smy)
        (dotimes (sx smx)
          (setf (aref fr sy sx) (aref fm sy sx)))))
    (fire-map-overlay-data-changed city :fire-overlay)))

;;; ============================================================================
;;; Decaimento de ROG/Tráfego e Acúmulo de Tráfego com Gancho de Helicóptero
;;; ============================================================================

(defun dec-rog-mem (city)
  "Aplica o decaimento gradual da taxa de crescimento (`city-rate-og-mem`,
escala 8×8): aproxima cada célula de zero em 1 unidade por ciclo e satura
os extremos no intervalo `[-200, 200]`."
  (let* ((rog (city-rate-og-mem city))
         (h (array-dimension rog 0))
         (w (array-dimension rog 1)))
    (dotimes (y h)
      (dotimes (x w)
        (let ((z (aref rog y x)))
          (cond
            ((> z 0)
             (decf (aref rog y x))
             (when (> z 200) (setf (aref rog y x) 200)))
            ((< z 0)
             (incf (aref rog y x))
             (when (< z -200) (setf (aref rog y x) -200)))))))))

(defun dec-traffic-mem (city)
  "Aplica o decaimento periódico da densidade viária (`city-trf-density`,
escala 2×2): reduz em 34 quando acima de 200, reduz em 24 quando acima de 24,
ou zera valores iguais ou inferiores a 24."
  (let* ((trf (city-trf-density city))
         (h (array-dimension trf 0))
         (w (array-dimension trf 1)))
    (dotimes (y h)
      (dotimes (x w)
        (let ((z (aref trf y x)))
          (when (/= z 0)
            (setf (aref trf y x)
                  (cond ((> z 200) (- z 34))
                        ((> z 24)  (- z 24))
                        (t 0)))))))))

(defgeneric redirect-helicopter-to-traffic (city map-x map-y)
  (:documentation "Gancho genérico CLOS implementado em `sprites.lisp` para
redirecionar o sprite de helicóptero (`:cop`) ativo em CITY para o ponto de
congestionamento pesado (MAP-X, MAP-Y)."))

(defun add-traffic (city map-x map-y traffic)
  "Incrementa a densidade de tráfego em `city-trf-density` na célula 2×2
correspondente a (MAP-X, MAP-Y) pela quantidade TRAFFIC. Quando o total excede
240 (e em 1 a cada 6 ocorrências sorteadas), limita o valor a 240, registra o
pico em `city-traffic-max-x/y` e invoca `redirect-helicopter-to-traffic`."
  (let* ((trf (city-trf-density city))
         (hy (truncate map-y 2))
         (hx (truncate map-x 2))
         (z (+ (aref trf hy hx) traffic)))
    (when (and (> z 240) (= (jrand-next-int (city-prng city) 6) 0))
      (setf z 240
            (city-traffic-max-x city) map-x
            (city-traffic-max-y city) map-y)
      (redirect-helicopter-to-traffic city map-x map-y))
    (setf (aref trf hy hx) z)))
