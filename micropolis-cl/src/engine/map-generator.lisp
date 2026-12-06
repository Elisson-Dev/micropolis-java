;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ============================================================================
;;;; GERADOR PROCEDURAL DE TERRENO (map-generator.lisp)
;;;; ============================================================================
;;;;
;;;; Papel do módulo:
;;;;   Implementa o gerador procedural determinístico de mapas de MicropolisCL,
;;;;   reproduzindo bit a bit a saída de `MapGenerator.java` (e do clássico
;;;;   `generate.c` do Micropolis) sempre que alimentado com a mesma semente
;;;;   (`seed`) no PRNG compatível com `java.util.Random`.
;;;;
;;;; Pipeline determinístico de geração (`generate-map`):
;;;;
;;;; 1. Política de ilhas (`create-island`):
;;;;    - `:seldom` (padrão): sorteia `< 10` em `[0..99]` (~10% de chance). Caso
;;;;      sorteado, chama `%mg-make-island` (ilha cercada de água + margens +
;;;;      florestas) e encerra imediatamente a geração (sem rios/lagos extras).
;;;;    - `:always`: inicia com `%mg-make-naked-island` (ilha crua esculpida nas
;;;;      bordas) e prossegue pelo restante do pipeline (rios, lagos e florestas).
;;;;    - `:never`: inicia com mapa completamente limpo de terra (`+dirt+`).
;;;;
;;;; 2. Carimbos de rio (`+br-matrix+` e `+sr-matrix+`):
;;;;    Matrizes literais `#2A(...)` que desenham seções circulares de água no
;;;;    mapa via `%mg-put-on-map`, preservando canais navegáveis (`+channel+` = 4)
;;;;    e corpos de rio (`+river+` = 2) contra sobrescrita por bordas (`+redge+` = 3):
;;;;    - `+br-matrix+` (9×9): rio largo com canal central `+channel+` (usado por
;;;;      navios) cercado por `+river+` e orla `+redge+`.
;;;;    - `+sr-matrix+` (6×6): rio estreito/afluente sem canal central.
;;;;
;;;; 3. Escavação de rios e lagos (`%mg-do-rivers` e `%mg-make-lakes`):
;;;;    A partir de uma origem aleatória na região central (`%mg-get-rand-start`),
;;;;    o gerador caminha na rosa dos ventos de 8 direções (`+dir-tab-x+` e
;;;;    `+dir-tab-y+`): traça um rio largo numa direção, inverte 180° com
;;;;    `(logxor d 4)` para traçar o braço oposto e lança um afluente estreito.
;;;;    A sinuosidade das curvas é controlada por `curve-level`. Em seguida,
;;;;    `%mg-make-lakes` espalha aglomerados de carimbos pequenos e grandes para
;;;;    formar lagos naturais.
;;;;
;;;; 4. Autotiling por máscara de 4 bits (`%mg-smooth-river` e `%mg-smooth-trees`):
;;;;    Técnica clássica de gráficos em grade para suavizar contornos:
;;;;    - Para cada célula candidata (`+redge+` ou árvore), inspeciona os 4
;;;;      vizinhos cardinais em ordem fixa (Oeste, Sul, Leste, Norte via
;;;;      `+mg-dx+`/`+mg-dy+`).
;;;;    - Acumula um índice de 4 bits (`bitindex` ∈ [0..15]) deslocando à
;;;;      esquerda com `(ash bitindex 1)` e ligando o bit 0 com `(logior bitindex 1)`
;;;;      quando o vizinho satisfaz o critério.
;;;;    - Usa `bitindex` como índice direto nas tabelas `+red-tab+` (margens de
;;;;      rio, com variação aleatória `+1` para textura) e `+ted-tab+` (bordas
;;;;      de floresta, com alternância em padrão xadrez via `(logand (+ mx my) 1)`
;;;;      aplicada em duas passadas consecutivas).
;;;;
;;;; Conceitos de Common Lisp usados:
;;;;   - Literais de arrays 2D (`#2A(...)`) e vetores 1D (`#(...)`).
;;;;   - `defstruct` com construtor interno personalizado `(:constructor ...)`
;;;;     encapsulado pela função fábrica pública `make-map-generator`.
;;;;   - Saída antecipada explícita com `return-from` e laços declarativos com
;;;;     `loop` e `dotimes`.

(in-package #:micropolis-cl.engine)

(defparameter +br-matrix+
  #2A((0 0 0 3 3 3 0 0 0)
      (0 0 3 2 2 2 3 0 0)
      (0 3 2 2 2 2 2 3 0)
      (3 2 2 2 2 2 2 2 3)
      (3 2 2 2 4 2 2 2 3)
      (3 2 2 2 2 2 2 2 3)
      (0 3 2 2 2 2 2 3 0)
      (0 0 3 2 2 2 3 0 0)
      (0 0 0 3 3 3 0 0 0))
  "Carimbo 9×9 de rio largo (Big River).
Legenda dos códigos: 0=ignorar, 2=`+river+` (água), 3=`+redge+` (margem bruta),
4=`+channel+` (canal central navegável para navios).")

(defparameter +sr-matrix+
  #2A((0 0 3 3 0 0)
      (0 3 2 2 3 0)
      (3 2 2 2 2 3)
      (3 2 2 2 2 3)
      (0 3 2 2 3 0)
      (0 0 3 3 0 0))
  "Carimbo 6×6 de rio estreito/afluente (Small River), sem canal central navegável.")

(defparameter +red-tab+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list (+ +rivedge+ 8)  (+ +rivedge+ 8)  (+ +rivedge+ 12) (+ +rivedge+ 10)
                    (+ +rivedge+ 0)  +river+          (+ +rivedge+ 14) (+ +rivedge+ 12)
                    (+ +rivedge+ 4)  (+ +rivedge+ 6)  +river+          (+ +rivedge+ 8)
                    (+ +rivedge+ 2)  (+ +rivedge+ 4)  (+ +rivedge+ 0)  +river+))
  "Tabela de autotiling de 16 entradas para margens de rio (`%mg-smooth-river`).
Indexada pela máscara de 4 bits dos vizinhos aquáticos (Oeste, Sul, Leste, Norte).")

(defparameter +ted-tab+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              '(0 0 0 34
                0 0 36 35
                0 32 0 33
                30 31 29 37))
  "Tabela de autotiling de 16 entradas para bordas de floresta (`%mg-smooth-trees`).
Entradas 0 removem árvores isoladas/finas; 37 (`+woods+`) representa mata densa interior.")

(defparameter +dir-tab-x+ #( 0  1  1  1  0 -1 -1 -1)
  "Deslocamentos em X para os 8 rumos da rosa dos ventos (0=Norte em sentido horário).")

(defparameter +dir-tab-y+ #(-1 -1  0  1  1  1  0 -1)
  "Deslocamentos em Y para os 8 rumos da rosa dos ventos (0=Norte em sentido horário).")

(defparameter +mg-dx+ #(-1 0 1 0)
  "Deslocamentos cardinais em X (Oeste, Sul, Leste, Norte) usados nas máscaras de 4 bits.")

(defparameter +mg-dy+ #( 0 1 0 -1)
  "Deslocamentos cardinais em Y (Oeste, Sul, Leste, Norte) usados nas máscaras de 4 bits.")

(defstruct (map-generator (:constructor %make-map-generator (city)))
  "Estado interno mutável de uma execução do gerador procedural de terreno.
Agrupa a referência para `city`, o `prng` semeado, parâmetros de configuração
(`create-island`, `tree-level`, `curve-level`, `lake-level`) e o cursor de desenho
(`x-start`, `y-start`, `map-x`, `map-y`, `dir`, `last-dir`)."
  (city nil)
  (prng nil)
  (create-island :seldom :type keyword) ; :never, :always, :seldom
  (tree-level -1 :type fixnum)
  (curve-level -1 :type fixnum)
  (lake-level -1 :type fixnum)
  (x-start 0 :type fixnum)
  (y-start 0 :type fixnum)
  (map-x 0 :type fixnum)
  (map-y 0 :type fixnum)
  (dir 0 :type fixnum)
  (last-dir 0 :type fixnum))

(defun make-map-generator (city &key (create-island :seldom)
                                     (tree-level -1)
                                     (curve-level -1)
                                     (lake-level -1))
  "Cria um `map-generator` associado a `CITY` com opções de ilha, florestas, curvas e lagos.
Valores negativos (`-1`, padrão) em `TREE-LEVEL`, `CURVE-LEVEL` ou `LAKE-LEVEL` indicam
escolha aleatória pelo algoritmo; `0` desativa a respectiva etapa."
  (let ((mg (%make-map-generator city)))
    (setf (map-generator-create-island mg) create-island
          (map-generator-tree-level mg) tree-level
          (map-generator-curve-level mg) curve-level
          (map-generator-lake-level mg) lake-level)
    mg))

(defun %mg-erand (mg limit)
  "Sorteia o mínimo de dois inteiros uniformes em `[0, LIMIT)`.
Essa distribuição triangular enviesada para zero produz litorais orgânicos em ilhas."
  (let ((rng (map-generator-prng mg)))
    (min (jrand-next-int rng limit)
         (jrand-next-int rng limit))))

(defun %mg-put-on-map (mg map-char xoff yoff)
  "Grava o tile `MAP-CHAR` na posição relativa `(XOFF, YOFF)` a partir do cursor de `MG`.
Respeita hierarquia de sobreposição da água: nunca sobrescreve `+channel+` e só permite
sobrescrever `+river+` quando o novo tile for `+channel+`."
  (when (/= map-char 0)
    (let* ((city (map-generator-city mg))
           (xloc (+ (map-generator-map-x mg) xoff))
           (yloc (+ (map-generator-map-y mg) yoff)))
      (when (test-bounds city xloc yloc)
        (let* ((grid (city-map city))
               (tmp (aref grid yloc xloc)))
          (when (/= tmp +dirt+)
            (let ((tid (logand tmp +lomask+)))
              (when (and (= tid +river+) (/= map-char +channel+))
                (return-from %mg-put-on-map))
              (when (= tid +channel+)
                (return-from %mg-put-on-map))))
          (setf (aref grid yloc xloc) map-char))))))

(defun %mg-briv-plop (mg)
  "Aplica o carimbo 9×9 de rio largo (`+br-matrix+`) na posição atual do cursor de `MG`."
  (dotimes (x 9)
    (dotimes (y 9)
      (%mg-put-on-map mg (aref +br-matrix+ y x) x y))))

(defun %mg-sriv-plop (mg)
  "Aplica o carimbo 6×6 de rio estreito (`+sr-matrix+`) na posição atual do cursor de `MG`."
  (dotimes (x 6)
    (dotimes (y 6)
      (%mg-put-on-map mg (aref +sr-matrix+ y x) x y))))

(defun %mg-clear-map (mg)
  "Preenche todo o mapa da cidade de `MG` com terra limpa (`+dirt+`)."
  (let* ((city (map-generator-city mg))
         (grid (city-map city))
         (h (city-height city))
         (w (city-width city)))
    (dotimes (y h)
      (dotimes (x w)
        (setf (aref grid y x) +dirt+)))))

(defun %mg-make-naked-island (mg)
  "Esculpe uma ilha bruta cercada por água nas quatro bordas do mapa.
Primeiro inunda todo o mapa com `+river+`, abre um miolo retangular de `+dirt+` com
margem de 5 tiles e então recorta irregularmente as costas Norte/Sul e Oeste/Leste
usando carimbos largos (`%mg-briv-plop`) em profundidade `%mg-erand` e estreitos nas bordas."
  (let* ((island-radius 18)
         (city (map-generator-city mg))
         (grid (city-map city))
         (world-x (city-width city))
         (world-y (city-height city)))
    (dotimes (y world-y)
      (dotimes (x world-x)
        (setf (aref grid y x) +river+)))
    (loop for y from 5 below (- world-y 5) do
      (loop for x from 5 below (- world-x 5) do
        (setf (aref grid y x) +dirt+)))
    ;; Recorta litorais Norte e Sul ao longo do eixo X
    (loop for x from 0 below (- world-x 5) by 2 do
      (setf (map-generator-map-x mg) x
            (map-generator-map-y mg) (%mg-erand mg (1+ island-radius)))
      (%mg-briv-plop mg)
      (setf (map-generator-map-y mg) (- (- world-y 10) (%mg-erand mg (1+ island-radius))))
      (%mg-briv-plop mg)
      (setf (map-generator-map-y mg) 0)
      (%mg-sriv-plop mg)
      (setf (map-generator-map-y mg) (- world-y 6))
      (%mg-sriv-plop mg))
    ;; Recorta litorais Oeste e Leste ao longo do eixo Y
    (loop for y from 0 below (- world-y 5) by 2 do
      (setf (map-generator-map-y mg) y
            (map-generator-map-x mg) (%mg-erand mg (1+ island-radius)))
      (%mg-briv-plop mg)
      (setf (map-generator-map-x mg) (- (- world-x 10) (%mg-erand mg (1+ island-radius))))
      (%mg-briv-plop mg)
      (setf (map-generator-map-x mg) 0)
      (%mg-sriv-plop mg)
      (setf (map-generator-map-x mg) (- world-x 6))
      (%mg-sriv-plop mg))))

(defun %mg-get-rand-start (mg)
  "Escolhe um ponto inicial aleatório na região central do mapa para nascente/confluência dos rios."
  (let* ((city (map-generator-city mg))
         (rng (map-generator-prng mg))
         (xs (+ 40 (jrand-next-int rng (- (city-width city) 79))))
         (ys (+ 33 (jrand-next-int rng (- (city-height city) 66)))))
    (setf (map-generator-x-start mg) xs
          (map-generator-y-start mg) ys
          (map-generator-map-x mg) xs
          (map-generator-map-y mg) ys)))

(defun %mg-move-map (mg dir)
  "Avança o cursor `(map-x, map-y)` um passo na direção `DIR` módulo 8 (rosa dos ventos)."
  (let ((d (logand dir 7)))
    (incf (map-generator-map-x mg) (aref +dir-tab-x+ d))
    (incf (map-generator-map-y mg) (aref +dir-tab-y+ d))))

(defun %mg-do-briv (mg)
  "Traça um braço de rio largo (`%mg-briv-plop`) até atingir os limites do mapa.
A cada passo, decide estocasticamente se retorna à direção principal (`last-dir`) ou
se curva `±1` na rosa dos ventos, segundo o parâmetro `curve-level`."
  (let* ((city (map-generator-city mg))
         (rng (map-generator-prng mg))
         (cl (map-generator-curve-level mg))
         (r1 (if (< cl 0) 100 (+ cl 10)))
         (r2 (if (< cl 0) 200 (+ cl 100))))
    (loop while (test-bounds city (+ (map-generator-map-x mg) 4)
                                  (+ (map-generator-map-y mg) 4))
          do (%mg-briv-plop mg)
             (if (< (jrand-next-int rng (1+ r1)) 10)
                 (setf (map-generator-dir mg) (map-generator-last-dir mg))
                 (progn
                   (when (> (jrand-next-int rng (1+ r2)) 90)
                     (incf (map-generator-dir mg)))
                   (when (> (jrand-next-int rng (1+ r2)) 90)
                     (decf (map-generator-dir mg)))))
             (%mg-move-map mg (map-generator-dir mg)))))

(defun %mg-do-sriv (mg)
  "Traça um afluente estreito (`%mg-sriv-plop`) até atingir os limites do mapa,
usando a mesma lógica de curvatura suave controlada por `curve-level`."
  (let* ((city (map-generator-city mg))
         (rng (map-generator-prng mg))
         (cl (map-generator-curve-level mg))
         (r1 (if (< cl 0) 100 (+ cl 10)))
         (r2 (if (< cl 0) 200 (+ cl 100))))
    (loop while (test-bounds city (+ (map-generator-map-x mg) 3)
                                  (+ (map-generator-map-y mg) 3))
          do (%mg-sriv-plop mg)
             (if (< (jrand-next-int rng (1+ r1)) 10)
                 (setf (map-generator-dir mg) (map-generator-last-dir mg))
                 (progn
                   (when (> (jrand-next-int rng (1+ r2)) 90)
                     (incf (map-generator-dir mg)))
                   (when (> (jrand-next-int rng (1+ r2)) 90)
                     (decf (map-generator-dir mg)))))
             (%mg-move-map mg (map-generator-dir mg)))))

(defun %mg-do-rivers (mg)
  "Gera a rede hidrográfica principal a partir de `(x-start, y-start)`:
1) um rio largo numa direção aleatória `d ∈ [0..3]`;
2) o braço oposto na direção `(logxor d 4)` (rotação exata de 180° nos 8 rumos);
3) um afluente estreito partindo do mesmo ponto central."
  (let ((rng (map-generator-prng mg)))
    ;; Primeiro braço do rio largo
    (let ((d (jrand-next-int rng 4)))
      (setf (map-generator-dir mg) d
            (map-generator-last-dir mg) d))
    (%mg-do-briv mg)
    ;; Volta ao ponto central e inverte 180° (bit 2 alternado via logxor 4)
    (setf (map-generator-map-x mg) (map-generator-x-start mg)
          (map-generator-map-y mg) (map-generator-y-start mg))
    (let ((d (logxor (map-generator-last-dir mg) 4)))
      (setf (map-generator-dir mg) d
            (map-generator-last-dir mg) d))
    (%mg-do-briv mg)
    ;; Afluente estreito saindo da confluência central
    (setf (map-generator-map-x mg) (map-generator-x-start mg)
          (map-generator-map-y mg) (map-generator-y-start mg)
          (map-generator-last-dir mg) (jrand-next-int rng 4))
    (%mg-do-sriv mg)))

(defun %mg-make-lakes (mg)
  "Espalha lagos aleatórios pelo mapa conforme `lake-level`.
Cada lago é formado por `lim2` (2 a 14) carimbos agrupados num raio de `±6` tiles,
combinando 80% de carimbos estreitos (`%mg-sriv-plop`) e 20% largos (`%mg-briv-plop`)."
  (let* ((city (map-generator-city mg))
         (rng (map-generator-prng mg))
         (ll (map-generator-lake-level mg))
         (lim1 (if (< ll 0)
                   (jrand-next-int rng 11)
                   (truncate ll 2))))
    (loop repeat lim1 do
      (let ((x (+ (jrand-next-int rng (- (city-width city) 20)) 10))
            (y (+ (jrand-next-int rng (- (city-height city) 19)) 10))
            (lim2 (+ (jrand-next-int rng 13) 2)))
        (loop repeat lim2 do
          (setf (map-generator-map-x mg) (+ (- x 6) (jrand-next-int rng 13))
                (map-generator-map-y mg) (+ (- y 6) (jrand-next-int rng 13)))
          (if (/= (jrand-next-int rng 5) 0)
              (%mg-sriv-plop mg)
              (%mg-briv-plop mg)))))))

(defun %mg-smooth-river (mg)
  "Executa o autotiling de todas as células de margem bruta (`+redge+`) usando `+red-tab+`.
Monta uma máscara de 4 bits (`bitindex`) marcando os vizinhos cardinais que NÃO são terra
nem árvores (ou seja, água ou outra margem). Quando o resultado não é `+river+`, adiciona
`+1` aleatoriamente com 50% de chance para alternar entre variantes gráficas da margem."
  (let* ((city (map-generator-city mg))
         (grid (city-map city))
         (rng (map-generator-prng mg))
         (h (city-height city))
         (w (city-width city)))
    (dotimes (my h)
      (dotimes (mx w)
        (when (= (aref grid my mx) +redge+)
          (let ((bitindex 0))
            ;; Testa vizinhos na ordem Oeste(0), Sul(1), Leste(2), Norte(3)
            (dotimes (z 4)
              (setf bitindex (ash bitindex 1))
              (let ((xtem (+ mx (aref +mg-dx+ z)))
                    (ytem (+ my (aref +mg-dy+ z))))
                (when (test-bounds city xtem ytem)
                  (let ((nb (logand (aref grid ytem xtem) +lomask+)))
                    (when (and (/= nb +dirt+)
                               (or (< nb +woods-low+) (> nb +woods-high+)))
                      (setf bitindex (logior bitindex 1)))))))
            (let ((temp (aref +red-tab+ (logand bitindex 15))))
              ;; Variante visual (+1) para dar aspecto irregular às margens
              (when (and (/= temp +river+) (/= (jrand-next-int rng 2) 0))
                (incf temp))
              (setf (aref grid my mx) temp))))))))

(defun %mg-tree-splash (mg xloc yloc)
  "Planta um bosque por passeio aleatório (*random walk*) a partir de `(XLOC, YLOC)`.
Dá `dis` passos em direções aleatórias de 0 a 7, convertendo células `+dirt+` em `+woods+`,
e interrompe imediatamente se o passeio sair dos limites do mapa."
  (let* ((city (map-generator-city mg))
         (grid (city-map city))
         (rng (map-generator-prng mg))
         (tl (map-generator-tree-level mg))
         (dis (if (< tl 0)
                  (+ (jrand-next-int rng 151) 50)
                  (+ (jrand-next-int rng (+ 101 (* tl 2))) 50))))
    (setf (map-generator-map-x mg) xloc
          (map-generator-map-y mg) yloc)
    (loop repeat dis do
      (let ((d (jrand-next-int rng 8)))
        (%mg-move-map mg d)
        (let ((mx (map-generator-map-x mg))
              (my (map-generator-map-y mg)))
          (unless (test-bounds city mx my)
            (return-from %mg-tree-splash))
          (when (= (logand (aref grid my mx) +lomask+) +dirt+)
            (setf (aref grid my mx) +woods+)))))))

(defun %mg-smooth-trees (mg)
  "Executa uma passada de autotiling das florestas usando a máscara de 4 bits e `+ted-tab+`.
Árvores isoladas ou pontudas viram `0` (`+dirt+`); bordas recebem um ajuste `-8` em
coordenadas de paridade ímpar `(logand (+ mx my) 1)` para alternar sprites de folhagem."
  (let* ((city (map-generator-city mg))
         (grid (city-map city))
         (h (city-height city))
         (w (city-width city)))
    (dotimes (my h)
      (dotimes (mx w)
        (when (tile-tree-p (aref grid my mx))
          (let ((bitindex 0))
            (dotimes (z 4)
              (setf bitindex (ash bitindex 1))
              (let ((xtem (+ mx (aref +mg-dx+ z)))
                    (ytem (+ my (aref +mg-dy+ z))))
                (when (and (test-bounds city xtem ytem)
                           (tile-tree-p (aref grid ytem xtem)))
                  (setf bitindex (logior bitindex 1)))))
            (let ((temp (aref +ted-tab+ (logand bitindex 15))))
              ;; Alternância em padrão xadrez entre os dois conjuntos de bordas de mata
              (when (and (/= temp 0) (/= temp +woods+))
                (when (/= (logand (+ mx my) 1) 0)
                  (decf temp 8)))
              (setf (aref grid my mx) temp))))))))

(defun %mg-do-trees (mg)
  "Planta múltiplos bosques com `%mg-tree-splash` e executa duas passadas de `%mg-smooth-trees`.
As duas passadas consecutivas garantem que bordas recém-expostas pela poda da primeira
passada também sejam suavizadas."
  (let* ((city (map-generator-city mg))
         (rng (map-generator-prng mg))
         (tl (map-generator-tree-level mg))
         (amount (if (< tl 0)
                     (+ (jrand-next-int rng 101) 50)
                     (+ tl 3)))
         (w (city-width city))
         (h (city-height city)))
    (loop repeat amount do
      (let ((xloc (jrand-next-int rng w))
            (yloc (jrand-next-int rng h)))
        (%mg-tree-splash mg xloc yloc)))
    (%mg-smooth-trees mg)
    (%mg-smooth-trees mg)))

(defun %mg-make-island (mg)
  "Gera uma ilha completa (usada no caminho rápido de ~10% quando `create-island` é `:seldom`)."
  (%mg-make-naked-island mg)
  (%mg-smooth-river mg)
  (%mg-do-trees mg))

(defun generate-map (mg seed)
  "Executa o pipeline determinístico de `MapGenerator` para a semente inteira `SEED`.
Retorna a instância `city` preenchida com terreno, água suavizada e florestas."
  (setf (map-generator-prng mg) (make-java-random seed))
  ;; No modo :seldom, há 10% de chance de gerar diretamente uma ilha pura sem rios/lagos.
  (when (and (eq (map-generator-create-island mg) :seldom)
             (< (jrand-next-int (map-generator-prng mg) 100) 10))
    (%mg-make-island mg)
    (return-from generate-map (map-generator-city mg)))
  (if (eq (map-generator-create-island mg) :always)
      (%mg-make-naked-island mg)
      (%mg-clear-map mg))
  (%mg-get-rand-start mg)
  (when (/= (map-generator-curve-level mg) 0)
    (%mg-do-rivers mg))
  (when (/= (map-generator-lake-level mg) 0)
    (%mg-make-lakes mg))
  (%mg-smooth-river mg)
  (when (/= (map-generator-tree-level mg) 0)
    (%mg-do-trees mg))
  (map-generator-city mg))

(defun generate-some-city (city seed &key (create-island :seldom))
  "Gera um mapa determinístico em `CITY` a partir de `SEED` e dispara `:whole-map-changed`."
  (let ((mg (make-map-generator city :create-island create-island)))
    (generate-map mg seed)
    (fire-whole-map-changed city)
    city))

(defun generate-new-city (city)
  "Gera um novo mapa aleatório em `CITY` sorteando uma semente de 64 bits do PRNG da cidade."
  (generate-some-city city (jrand-next-long (city-prng city))))
