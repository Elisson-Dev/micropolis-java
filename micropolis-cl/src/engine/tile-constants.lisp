;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; Constantes de Tiles, Máscaras de 16 Bits, Auto-Conexão e Predicados
;;;; ==========================================================================
;;;;
;;;; Papel na arquitetura:
;;;;   Espelho direto de `TileConstants.java`. Define o vocabulário simbólico
;;;;   de todos os IDs de tiles do Micropolis (0..956), a codificação binária
;;;;   de 16 bits das células do mapa, as tabelas de auto-conexão ortogonal
;;;;   (estradas, trilhos e linhas de energia) e os predicados de consulta
;;;;   usados por todo o motor (ferramentas, simulação, rede elétrica, tráfego,
;;;;   desastres e serialização `.cty`).
;;;;
;;;; Codificação binária de uma célula de 16 bits do mapa:
;;;;   Cada célula `(aref (city-map city) y x)` é um `(unsigned-byte 16)`:
;;;;     - Bits  0..9  (`+lomask+`  = #x03FF = 1023): ID numérico do tile base;
;;;;     - Bit   15    (`+pwrbit+`  = #x8000 = 32768): flag viva de energização;
;;;;     - Bits 10..14 (`+zonebit+`, `+animbit+`, `+bullbit+`, `+burnbit+`,
;;;;                    `+condbit+`): bits de status legados do SimCity/Micropolis
;;;;                    original em C. Em memória, essas propriedades vivem em
;;;;                    `tile-spec`, mas esses 5 bits são sintetizados ao salvar
;;;;                    arquivos `.cty` para manter compatibilidade binária total.
;;;;
;;;; Tabelas de auto-conexão de 4 bits (N=1, E=2, S=4, W=8):
;;;;   `+road-table+`, `+rail-table+` e `+wire-table+` são vetores de 16
;;;;   elementos `(unsigned-byte 16)` indexados por uma máscara de 4 bits
;;;;   construída com `logior`:
;;;;     bit 0 (1) = conecta ao Norte (N)
;;;;     bit 1 (2) = conecta ao Leste (E)
;;;;     bit 2 (4) = conecta ao Sul   (S)
;;;;     bit 3 (8) = conecta ao Oeste (W)
;;;;   Exemplo: índice `15` (`1+2+4+8` = N+E+S+W) seleciona `+intersection+`.
;;;;
;;;; Neutralização de tráfego em estradas (`neutralize-road`):
;;;;   Tiles de estrada existem em 3 faixas de densidade de tráfego alinhadas
;;;;   em blocos de 16 IDs: sem tráfego (64..79), tráfego leve (80..143) e
;;;;   tráfego pesado (144..206). A expressão `(+ (logand (- tile +roadbase+) #xF) +roadbase+)`
;;;;   aplica módulo 16 via máscara bit a bit `#xF` (0b1111), mapeando qualquer
;;;;   variante de tráfego de volta à forma base 64..79 para testar conexões.
;;;;
;;;; Conceitos de Common Lisp / SBCL aplicados:
;;;;   - `(declaim (inline ...))`: instrui o SBCL a expandir inline os
;;;;     predicados críticos chamados milhões de vezes nos laços de varredura
;;;;     do mapa, eliminando overhead de chamada de função.
;;;;   - Comparações encadeadas `(<= a tile b)`: em Common Lisp, operadores
;;;;     relacionais aceitam aridade N, avaliando `a <= tile` e `tile <= b`
;;;;     de forma concisa e sem reavaliar `tile`.
;;;;   - Pré-condição importante: os predicados deste módulo esperam que o
;;;;     argumento `tile` já tenha sido mascarado com `(logand raw +lomask+)`.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Constantes de IDs de tiles (0..956; -1 = sentinela +clear+)
;;; ============================================================================

;;; --- Terreno natural, água, florestas, escombros, enchente, radiação e fogo ---
(defconstant +clear+ -1)
(defconstant +dirt+ 0)
(defconstant +river+ 2)
(defconstant +redge+ 3)
(defconstant +channel+ 4)
(defconstant +rivedge+ 5)
(defconstant +firstrivedge+ 5)
(defconstant +lastrivedge+ 20)
(defconstant +treebase+ 21)
(defconstant +woods-low+ 21)
(defconstant +woods+ 37)
(defconstant +woods-high+ 39)
(defconstant +woods2+ 40)
(defconstant +woods5+ 43)
(defconstant +rubble+ 44)
(defconstant +lastrubble+ 47)
(defconstant +flood+ 48)
(defconstant +lastflood+ 51)
(defconstant +radtile+ 52)
(defconstant +fire+ 56)

;;; --- Estradas, pontes, cruzamentos com fios e variantes de tráfego leve/pesado ---
(defconstant +roadbase+ 64)
(defconstant +hbridge+ 64)
(defconstant +vbridge+ 65)
(defconstant +roads+ 66)
(defconstant +roads2+ 67)
(defconstant +roads3+ 68)
(defconstant +roads4+ 69)
(defconstant +roads5+ 70)
(defconstant +roads6+ 71)
(defconstant +roads7+ 72)
(defconstant +roads8+ 73)
(defconstant +roads9+ 74)
(defconstant +roads10+ 75)
(defconstant +intersection+ 76)
(defconstant +hroadpower+ 77)
(defconstant +vroadpower+ 78)
(defconstant +brwh+ 79)
(defconstant +ltrfbase+ 80)
(defconstant +brwv+ 95)
(defconstant +htrfbase+ 144)
(defconstant +lastroad+ 206)

;;; --- Linhas de transmissão elétrica (sobre água, terra e cruzamentos com trilho) ---
(defconstant +powerbase+ 208)
(defconstant +hpower+ 208)
(defconstant +vpower+ 209)
(defconstant +lhpower+ 210)
(defconstant +lvpower+ 211)
(defconstant +lvpower2+ 212)
(defconstant +lvpower3+ 213)
(defconstant +lvpower4+ 214)
(defconstant +lvpower5+ 215)
(defconstant +lvpower6+ 216)
(defconstant +lvpower7+ 217)
(defconstant +lvpower8+ 218)
(defconstant +lvpower9+ 219)
(defconstant +lvpower10+ 220)
(defconstant +railhpowerv+ 221)
(defconstant +railvpowerh+ 222)
(defconstant +lastpower+ 222)

;;; --- Ferrovias (sobre água, terra e cruzamentos com estradas) ---
(defconstant +railbase+ 224)
(defconstant +hrail+ 224)
(defconstant +vrail+ 225)
(defconstant +lhrail+ 226)
(defconstant +lvrail+ 227)
(defconstant +lvrail2+ 228)
(defconstant +lvrail3+ 229)
(defconstant +lvrail4+ 230)
(defconstant +lvrail5+ 231)
(defconstant +lvrail6+ 232)
(defconstant +lvrail7+ 233)
(defconstant +lvrail8+ 234)
(defconstant +lvrail9+ 235)
(defconstant +lvrail10+ 236)
(defconstant +hrailroad+ 237)
(defconstant +vrailroad+ 238)
(defconstant +lastrail+ 238)

;;; --- Zonas residenciais, hospitais e igrejas ---
(defconstant +resbase+ 240)
(defconstant +resclr+ 244)
(defconstant +house+ 249)
(defconstant +lhthr+ 249)
(defconstant +hhthr+ 260)
(defconstant +rzb+ 265)
(defconstant +hospital+ 409)
(defconstant +church+ 418)

;;; --- Zonas comerciais ---
(defconstant +combase+ 423)
(defconstant +comclr+ 427)
(defconstant +czb+ 436)

;;; --- Zonas industriais ---
(defconstant +indbase+ 612)
(defconstant +indclr+ 616)
(defconstant +izb+ 625)

;;; --- Infraestrutura cívica, transporte pesado e usinas de energia ---
(defconstant +portbase+ 693)
(defconstant +port+ 698)
(defconstant +airport+ 716)
(defconstant +powerplant+ 750)
(defconstant +firestation+ 765)
(defconstant +policestation+ 774)
(defconstant +stadium+ 784)
(defconstant +fullstadium+ 800)
(defconstant +nuclear+ 816)
(defconstant +lastzone+ 826)

;;; --- Tiles especiais e animações (raio de falta de energia, pontes levadiças, jogos) ---
(defconstant +lightningbolt+ 827)
(defconstant +hbrdg0+ 828)
(defconstant +hbrdg1+ 829)
(defconstant +hbrdg2+ 830)
(defconstant +hbrdg3+ 831)
(defconstant +fountain+ 840)
(defconstant +tinyexp+ 860)
(defconstant +lasttinyexp+ 867)
(defconstant +footballgame1+ 932)
(defconstant +footballgame2+ 940)
(defconstant +vbrdg0+ 948)
(defconstant +vbrdg1+ 949)
(defconstant +vbrdg2+ 950)
(defconstant +vbrdg3+ 951)
(defconstant +last-tile+ 956)

;;; ============================================================================
;;; Máscaras de bits de status (codificação de célula de 16 bits)
;;; ============================================================================

(defconstant +pwrbit+  32768) ; #x8000 (bit 15 — energizado em tempo de execução)
(defconstant +condbit+ 16384) ; #x4000 (bit 14 — condutor; sintetizado ao salvar .cty)
(defconstant +burnbit+ 8192)  ; #x2000 (bit 13 — inflamável; sintetizado ao salvar .cty)
(defconstant +bullbit+ 4096)  ; #x1000 (bit 12 — demolível; sintetizado ao salvar .cty)
(defconstant +animbit+ 2048)  ; #x0800 (bit 11 — animado; sintetizado ao salvar .cty)
(defconstant +zonebit+ 1024)  ; #x0400 (bit 10 — centro de zona; sintetizado ao salvar .cty)
(defconstant +allbits+ 64512) ; #xFC00 (6 bits superiores de status)
(defconstant +lomask+  1023)  ; #x03FF (10 bits inferiores = ID do tile 0..1023)

;;; ============================================================================
;;; Tabelas de auto-conexão de 4 bits por vizinhos ortogonais (N=1, E=2, S=4, W=8)
;;; ============================================================================

(defparameter +road-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +roads+  +roads2+  +roads+  +roads3+
                    +roads2+ +roads2+  +roads4+ +roads8+
                    +roads+  +roads6+  +roads+  +roads7+
                    +roads5+ +roads10+ +roads9+ +intersection+))
  "Tabela de consulta de 16 entradas que mapeia a máscara de vizinhos
conectados (N=1, E=2, S=4, W=8) para o ID de tile de estrada correspondente
(curvas, junções em T, reta horizontal/vertical ou cruzamento de 4 vias).")

(defparameter +rail-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +lhrail+ +lvrail+  +lhrail+ +lvrail2+
                    +lvrail+ +lvrail+  +lvrail3+ +lvrail7+
                    +lhrail+ +lvrail5+ +lhrail+ +lvrail6+
                    +lvrail4+ +lvrail9+ +lvrail8+ +lvrail10+))
  "Tabela de consulta de 16 entradas que mapeia a máscara de vizinhos
conectados (N=1, E=2, S=4, W=8) para o ID de tile ferroviário correspondente.")

(defparameter +wire-table+
  (make-array 16 :element-type '(unsigned-byte 16)
              :initial-contents
              (list +lhpower+ +lvpower+  +lhpower+ +lvpower2+
                    +lvpower+ +lvpower+  +lvpower3+ +lvpower7+
                    +lhpower+ +lvpower5+ +lhpower+ +lvpower6+
                    +lvpower4+ +lvpower9+ +lvpower8+ +lvpower10+))
  "Tabela de consulta de 16 entradas que mapeia a máscara de vizinhos
conectados (N=1, E=2, S=4, W=8) para o ID de tile de linha de energia correspondente.")

;;; ============================================================================
;;; Predicados de consulta de tiles (esperam TILE já mascarado com +lomask+)
;;; ============================================================================

;; Declaração de inlining para o compilador SBCL nos predicados mais quentes.
(declaim (inline can-auto-bulldoze-rrw-p can-auto-bulldoze-z-p
                 tile-behavior tile-description-number tile-pollution-value
                 tile-animated-p tile-combustible-p tile-conductive-p
                 tile-over-water-p tile-dozeable-p tile-zone-center-p
                 tile-rubble-p tile-tree-p tile-road-p tile-rail-p
                 neutralize-road))

(defun can-auto-bulldoze-rrw-p (tile)
  "Retorna T se TILE puder ser demolido automaticamente ao construir estradas,
trilhos ou fios (RRW = Road/Rail/Wire): margens de rio, árvores, escombros ou
pequenas explosões."
  (or (<= +firstrivedge+ tile +lastrubble+)
      (<= +tinyexp+ tile +lasttinyexp+)))

(defun can-auto-bulldoze-z-p (tile)
  "Retorna T se TILE puder ser demolido automaticamente ao posicionar zonas ou
edifícios (inclui tudo de `can-auto-bulldoze-rrw-p` mais fios elétricos em terra)."
  (or (<= +firstrivedge+ tile +lastrubble+)
      (<= (+ +powerbase+ 2) tile (+ +powerbase+ 12))
      (<= +tinyexp+ tile +lasttinyexp+)))

(defun tile-behavior (tile)
  "Retorna a keyword de comportamento de simulação de TILE (ou `nil`)."
  (let ((spec (get-tile-spec tile)))
    (when spec (tile-spec-behavior spec))))

(defun tile-description-number (tile)
  "Retorna o número de descrição de TILE para a ferramenta Query (ou `-1`)."
  (let ((spec (get-tile-spec tile)))
    (if spec (tile-spec-description-number spec) -1)))

(defun tile-pollution-value (tile)
  "Retorna o índice de poluição emitido por TILE (ou `0`)."
  (let ((spec (get-tile-spec tile)))
    (if spec (tile-spec-pollution-value spec) 0)))

(defun tile-animated-p (tile)
  "Retorna T se TILE possuir próximo quadro de animação (`becomes` em `tiles.rc`)."
  (let ((spec (get-tile-spec tile)))
    (and spec (not (null (tile-spec-anim-next spec))))))

(defun tile-zone-center-p (tile)
  "Retorna T se TILE for o tile-centro de uma zona/edifício (`(zone)` em `tiles.rc`)."
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-zone spec))))

(defun tile-arsonable-p (tile)
  "Retorna T se TILE puder pegar fogo por incêndio criminoso (tiles construídos
de zonas entre `+lhthr+` e `+lastzone+`, exceto centros de zona)."
  (and (not (tile-zone-center-p tile))
       (<= +lhthr+ tile +lastzone+)))

(defun tile-combustible-p (tile)
  "Retorna T se TILE for combustível (ou seja, não marcado com `(noburn)`)."
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-burn spec))))

(defun tile-road-p (tile)
  "Retorna T se TILE pertencer à faixa principal de estradas/pontes (`+roadbase+`..`+powerbase+ - 1`)."
  (and (>= tile +roadbase+) (< tile +powerbase+)))

(defun tile-bridge-p (tile)
  "Retorna T se TILE for uma ponte rodoviária (estrada não combustível sobre água)."
  (and (tile-road-p tile) (not (tile-combustible-p tile))))

(defun tile-conductive-p (tile)
  "Retorna T se TILE conduzir eletricidade na varredura de rede (`(conducts)`)."
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-conduct spec))))

(defun tile-indestructible-p (tile)
  "Retorna T se TILE não puder ser sobrescrito por desastres simples como fogo/escombros
(faixa de `+rubble+` até antes de `+roadbase+`: escombros, enchente, radiação, fogo)."
  (and (>= tile +rubble+) (< tile +roadbase+)))

(defun tile-indestructible2-p (tile)
  "Variante usada por sprites destrutivos (como monstro/tornado): protege
enchente, radiação e fogo (`+flood+`..`+roadbase+ - 1`), mas permite destruir escombros."
  (and (>= tile +flood+) (< tile +roadbase+)))

(defun tile-over-water-p (tile)
  "Retorna T se TILE for uma estrutura construída sobre água (`(overwater)`),
como pontes, fios ou trilhos aquáticos."
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-over-water spec))))

(defun tile-rubble-p (tile)
  "Retorna T se TILE for um dos 4 tiles de escombros (`+rubble+`..`+lastrubble+`)."
  (<= +rubble+ tile +lastrubble+))

(defun tile-tree-p (tile)
  "Retorna T se TILE for floresta/árvores (`+woods-low+`..`+woods-high+`)."
  (<= +woods-low+ tile +woods-high+))

(defun tile-vulnerable-p (tile)
  "Retorna T se TILE for vulnerável a propagação de incêndio/destruição
(tiles de zonas de `+resbase+` a `+lastzone+`, excluindo centros de zona)."
  (and (<= +resbase+ tile +lastzone+)
       (not (tile-zone-center-p tile))))

(defun tile-wet-p (tile)
  "Retorna T se TILE for infraestrutura sobre água que deve reverter para `+river+`
quando demolida ou destruída (fios sobre água, trilhos sobre água e pontes)."
  (or (= tile +powerbase+)
      (= tile (1+ +powerbase+))
      (= tile +railbase+)
      (= tile (1+ +railbase+))
      (= tile +brwh+)
      (= tile +brwv+)))

(defun zone-size-for (tile)
  "Retorna o `city-dimension` da zona cujo tile-centro é TILE (exige que
`tile-zone-center-p` seja verdadeiro)."
  (assert (tile-zone-center-p tile))
  (let ((spec (get-tile-spec tile)))
    (when spec (tile-spec-building-size spec))))

(defun tile-constructed-p (tile)
  "Retorna T se TILE representar qualquer estrutura construída (`>= +roadbase+`)."
  (>= tile +roadbase+))

(defun tile-river-edge-p (tile)
  "Retorna T se TILE for um tile de margem de rio (`+firstrivedge+`..`+lastrivedge+`)."
  (<= +firstrivedge+ tile +lastrivedge+))

(defun tile-dozeable-p (tile)
  "Retorna T se TILE puder ser demolido pelo trator (`(bulldozable)` em `tiles.rc`)."
  (let ((spec (get-tile-spec tile)))
    (and spec (tile-spec-can-bulldoze spec))))

(defun tile-floodable-p (tile)
  "Retorna T se TILE puder ser inundado por enchentes: terra livre (`+dirt+`)
ou qualquer tile simultaneamente demolível e combustível."
  (or (= tile +dirt+)
      (and (tile-dozeable-p tile)
           (tile-combustible-p tile))))

(defun tile-road-any-p (tile)
  "Retorna T se TILE permitir tráfego rodoviário: qualquer estrada/ponte ou
cruzamento rodoferroviário (`+hrailroad+` e `+vrailroad+`)."
  (or (and (>= tile +roadbase+) (< tile +powerbase+))
      (= tile +hrailroad+)
      (= tile +vrailroad+)))

(defun neutralize-road (tile)
  "Normaliza qualquer tile de estrada (incluindo variantes de tráfego leve e
pesado em `+roadbase+`..`+lastroad+`) para sua forma base sem tráfego (64..79),
aplicando `(logand (- tile +roadbase+) #xF)`. Tiles fora dessa faixa retornam inalterados."
  (if (<= +roadbase+ tile +lastroad+)
      (+ (logand (- tile +roadbase+) #xF) +roadbase+)
      tile))

(defun tile-road-dynamic-p (tile)
  "Retorna T se TILE for uma estrada comum sujeita à auto-conexão dinâmica via
`+road-table+` (entre `+roads+` e `+intersection+` após neutralização de tráfego)."
  (let ((tmp (neutralize-road tile)))
    (<= +roads+ tmp +intersection+)))

;;; --- Predicados de conectividade direcional de estradas (usados em fix-single) ---

(defun road-connects-east-p (tile)
  "Retorna T se TILE aceita conexão rodoviária pelo lado Leste."
  (let ((t0 (neutralize-road tile)))
    (and (or (= t0 +vrailroad+) (<= +roadbase+ t0 +vroadpower+))
         (/= t0 +vroadpower+)
         (/= t0 +hrailroad+)
         (/= t0 +vbridge+))))

(defun road-connects-west-p (tile)
  "Retorna T se TILE aceita conexão rodoviária pelo lado Oeste (simétrico ao Leste)."
  (road-connects-east-p tile))

(defun road-connects-north-p (tile)
  "Retorna T se TILE aceita conexão rodoviária pelo lado Norte."
  (let ((t0 (neutralize-road tile)))
    (and (or (= t0 +hrailroad+) (<= +roadbase+ t0 +vroadpower+))
         (/= t0 +hroadpower+)
         (/= t0 +vrailroad+)
         (/= t0 +roadbase+))))

(defun road-connects-south-p (tile)
  "Retorna T se TILE aceita conexão rodoviária pelo lado Sul (simétrico ao Norte)."
  (road-connects-north-p tile))

;;; --- Predicados ferroviários e conectividade direcional de trilhos ---

(defun tile-rail-p (tile)
  "Retorna T se TILE pertencer à faixa principal de trilhos (`+railbase+`..`+resbase+ - 1`)."
  (and (>= tile +railbase+) (< tile +resbase+)))

(defun tile-rail-any-p (tile)
  "Retorna T se TILE for qualquer trilho ferroviário, incluindo cruzamentos
com fios elétricos (`+railhpowerv+` e `+railvpowerh+`)."
  (or (and (>= tile +railbase+) (< tile +resbase+))
      (= tile +railhpowerv+)
      (= tile +railvpowerh+)))

(defun tile-rail-dynamic-p (tile)
  "Retorna T se TILE for um trilho em terra sujeito à auto-conexão via `+rail-table+`."
  (<= +lhrail+ tile +lvrail10+))

(defun rail-connects-east-p (tile)
  "Retorna T se TILE aceita conexão ferroviária pelo lado Leste."
  (let ((t0 (neutralize-road tile)))
    (and (<= +railhpowerv+ t0 +vrailroad+)
         (/= t0 +railvpowerh+)
         (/= t0 +vrailroad+)
         (/= t0 +vrail+))))

(defun rail-connects-west-p (tile)
  "Retorna T se TILE aceita conexão ferroviária pelo lado Oeste (simétrico ao Leste)."
  (rail-connects-east-p tile))

(defun rail-connects-north-p (tile)
  "Retorna T se TILE aceita conexão ferroviária pelo lado Norte."
  (let ((t0 (neutralize-road tile)))
    (and (<= +railhpowerv+ t0 +vrailroad+)
         (/= t0 +railhpowerv+)
         (/= t0 +hrailroad+)
         (/= t0 +hrail+))))

(defun rail-connects-south-p (tile)
  "Retorna T se TILE aceita conexão ferroviária pelo lado Sul (simétrico ao Norte)."
  (rail-connects-north-p tile))

;;; --- Predicados de linhas de energia e conectividade direcional de fios ---

(defun tile-wire-dynamic-p (tile)
  "Retorna T se TILE for um fio elétrico em terra sujeito à auto-conexão via `+wire-table+`."
  (<= +lhpower+ tile +lvpower10+))

(defun wire-connects-east-p (tile)
  "Retorna T se TILE for condutor e aceitar conexão elétrica pelo lado Leste."
  (let ((nt (neutralize-road tile)))
    (and (tile-conductive-p tile)
         (/= nt +hpower+)
         (/= nt +hroadpower+)
         (/= nt +railhpowerv+))))

(defun wire-connects-west-p (tile)
  "Retorna T se TILE aceitar conexão elétrica pelo lado Oeste (simétrico ao Leste)."
  (wire-connects-east-p tile))

(defun wire-connects-north-p (tile)
  "Retorna T se TILE for condutor e aceitar conexão elétrica pelo lado Norte."
  (let ((nt (neutralize-road tile)))
    (and (tile-conductive-p tile)
         (/= nt +vpower+)
         (/= nt +vroadpower+)
         (/= nt +railvpowerh+))))

(defun wire-connects-south-p (tile)
  "Retorna T se TILE aceitar conexão elétrica pelo lado Sul (simétrico ao Norte)."
  (wire-connects-north-p tile))

;;; --- Predicados de classificação e população de zonas R/C/I ---

(defun tile-commercial-zone-p (tile)
  "Retorna T se TILE pertencer a uma zona comercial (resolvendo para o `owner`
no caso de tiles periféricos de um edifício 3x3)."
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "commercial-zone"))))

(defun tile-hospital-or-church-p (tile)
  "Retorna T se TILE pertencer a um hospital ou igreja (`+hospital+`..`+combase+ - 1`)."
  (and (>= tile +hospital+) (< tile +combase+)))

(defun tile-industrial-zone-p (tile)
  "Retorna T se TILE pertencer a uma zona industrial (resolvendo via `owner`)."
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "industrial-zone"))))

(defun tile-residential-clear-p (tile)
  "Retorna T se TILE pertencer a uma zona residencial vazia recém-demarcada (3x3)."
  (<= +resbase+ tile (+ +resbase+ 8)))

(defun tile-residential-zone-p (tile)
  "Retorna T se TILE estiver na faixa residencial propriamente dita (`+resbase+`..`+hospital+ - 1`),
excluindo hospitais e igrejas."
  (and (>= tile +resbase+) (< tile +hospital+)))

(defun tile-residential-zone-any-p (tile)
  "Retorna T se TILE possuir o atributo `\"residential-zone\"` (diretamente ou
via seu `owner`), conforme definido em `tiles.rc`."
  (let ((spec (get-tile-spec tile)))
    (when spec
      (when (tile-spec-owner spec)
        (setf spec (tile-spec-owner spec)))
      (tile-spec-boolean-attribute spec "residential-zone"))))

(defun tile-zone-any-p (tile)
  "Retorna T se TILE for qualquer tile de zona/edifício (`>= +resbase+`)."
  (>= tile +resbase+))

(defun residential-zone-pop (tile)
  "Retorna a população residencial do tile-centro TILE (diretamente de `tiles.rc`)."
  (tile-spec-population (get-tile-spec tile)))

(defun commercial-zone-pop (tile)
  "Retorna a população comercial em unidades internas de densidade (divisão inteira
por 8 sobre `tile-spec-population`, igual a `TileConstants.commercialZonePop`)."
  (truncate (tile-spec-population (get-tile-spec tile)) 8))

(defun industrial-zone-pop (tile)
  "Retorna a população industrial em unidades internas de densidade (divisão inteira
por 8 sobre `tile-spec-population`, igual a `TileConstants.industrialZonePop`)."
  (truncate (tile-spec-population (get-tile-spec tile)) 8))
