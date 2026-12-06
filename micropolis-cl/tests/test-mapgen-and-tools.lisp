;;;; Tests for MapGenerator and the transactional Tools subsystem.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo testa o gerador procedural de terrenos (`MapGenerator`) e o
;;;; subsistema transacional de ferramentas (`ToolStroke` / `ToolPreview`):
;;;;
;;;; 1. Determinismo do gerador de mapas (`test-map-generator-basic`):
;;;;    Gera duas cidades independentes com a mesma semente `12345` e compara
;;;;    cada tile bruto (`get-tile-raw`) nas 120×100 células, assegurando
;;;;    igualdade absoluta. Também verifica que o terreno gerado contém rios
;;;;    (`+river+`), florestas (`tile-tree-p`) e área edificável (`+dirt+`).
;;;;
;;;; 2. Transações, arraste e rollback atômico (`test-tools-transactions`):
;;;;    Exercita todo o ciclo de vida das ferramentas sobre o mapa:
;;;;    - Isolamento de pré-visualização: `begin-tool-stroke` + `get-tool-preview`
;;;;      calculam custo (`$100`) sem mutar tiles nem descontar fundos até o
;;;;      commit explícito com `apply-tool-stroke`;
;;;;    - Posicionamento 3×3 de zona residencial (`+resclr+` no centro, `+resbase+`
;;;;      no canto superior esquerdo);
;;;;    - Arraste e auto-conexão de estradas formando interseção (`+intersection+`),
;;;;      cruzamento fio×estrada (`+hroadpower+`) e ponte convergente sobre 4
;;;;      tiles de rio (`+hbridge+`);
;;;;    - Demolição com escavadeira convertendo a zona em `+tinyexp+` e emitindo
;;;;      o evento sonoro `:explosion-high` via listener Observer;
;;;;    - Rollback atômico em caso de `:insufficient-funds`: ao tentar construir
;;;;      um aeroporto com apenas `$50`, o mapa e o saldo permanecem intactos.

(in-package #:micropolis-cl.tests)

;; Valida determinismo absoluto do MapGenerator para semente fixa e distribuição básica de terreno.
(deftest test-map-generator-basic ()
  (let ((c1 (make-city))
        (c2 (make-city)))
    (generate-some-city c1 12345)
    (generate-some-city c2 12345)
    ;; Igualdade determinística célula por célula entre duas gerações com a mesma semente
    (let ((same t))
      (dotimes (y (city-height c1))
        (dotimes (x (city-width c1))
          (unless (= (get-tile-raw c1 x y) (get-tile-raw c2 x y))
            (setf same nil))))
      (check same "MapGenerator must be deterministic for seed 12345"))
    ;; Verifica presença mínima de rios, florestas e terra edificável no mapa gerado
    (let ((rivers 0) (trees 0) (dirt 0))
      (dotimes (y (city-height c1))
        (dotimes (x (city-width c1))
          (let ((tid (get-tile c1 x y)))
            (cond ((= tid +dirt+) (incf dirt))
                  ((= tid +river+) (incf rivers))
                  ((tile-tree-p tid) (incf trees))))))
      (check (> rivers 50) "Generated map has river tiles")
      (check (> trees 50)  "Generated map has forest tiles")
      (check (> dirt 1000) "Generated map has buildable dirt"))))

;; Valida pré-visualização isolada, commits, interseções, pontes, demolição e rollback atômico.
(deftest test-tools-transactions ()
  (let ((city (make-city :prng (make-java-random 99))))
    (set-funds city 20000)
    ;; Pré-visualização (ToolPreview) não pode mutar o mapa nem descontar fundos
    (let* ((stroke (begin-tool-stroke city :residential 10 10))
           (pv (get-tool-preview stroke)))
      (check (= (tool-preview-cost pv) 100) "Residential preview costs $100")
      (check (= (get-tile city 10 10) +dirt+) "Preview must not mutate city")
      (check (= (city-budget-total-funds (city-budget city)) 20000) "Preview must not spend funds")
      ;; Commit efetivo grava a zona 3×3 e deduz o custo de $100
      (check (eq (apply-tool-stroke stroke) :success) "Residential apply succeeds")
      (check (= (get-tile city 10 10) +resclr+) "Center tile is RESCLR")
      (check (= (get-tile city 9 9) +resbase+) "Top-left corner is RESBASE")
      (check (= (city-budget-total-funds (city-budget city)) 19900) "Funds deducted by $100"))

    ;; Arraste de estradas ortogonais com auto-conexão e formação de interseção
    (let ((st1 (begin-tool-stroke city :roads 20 20)))
      (drag-tool-to st1 24 20)
      (check (eq (apply-tool-stroke st1) :success)))
    (let ((st2 (begin-tool-stroke city :roads 22 18)))
      (drag-tool-to st2 22 22)
      (check (eq (apply-tool-stroke st2) :success))
      (check (= (get-tile city 22 20) +intersection+) "Crossing roads form INTERSECTION"))

    ;; Linha de energia vertical cruzando estrada horizontal produz HROADPOWER
    (let ((st3 (begin-tool-stroke city :wire 21 19)))
      (drag-tool-to st3 21 21)
      (check (eq (apply-tool-stroke st3) :success))
      (check (= (get-tile city 21 20) +hroadpower+) "Vertical wire crossing horizontal road = HROADPOWER"))

    ;; Construção de ponte rodoviária sobre rio (convergência bidirecional)
    (loop for x from 40 to 43 do (set-tile city x 40 +river+))
    (let ((st4 (begin-tool-stroke city :roads 39 40)))
      (drag-tool-to st4 44 40)
      (check (eq (apply-tool-stroke st4) :success) "Road bridge across 4 river tiles succeeds")
      (check (= (get-tile city 40 40) +hbridge+) "River tile becomes HBRIDGE")
      (check (= (get-tile city 43 40) +hbridge+) "Last river tile becomes HBRIDGE"))

    ;; Escavadeira demolindo zona residencial 3×3 gera TINYEXP e emite som EXPLOSION_HIGH
    (let ((sounds nil))
      (add-city-listener city (lambda (ev &rest args)
                                (when (eq ev :city-sound) (push (first args) sounds))))
      (check (eq (apply-tool city :bulldozer 10 10) :success) "Bulldozing RESCLR center succeeds")
      (check (<= +tinyexp+ (get-tile city 10 10) (+ +tinyexp+ 2)) "Bulldozed zone becomes TINYEXP")
      (check (member :explosion-high sounds) "3x3 demolition emits EXPLOSION_HIGH"))

    ;; Falha por fundos insuficientes garante rollback atômico (mapa e saldo inalterados)
    (set-funds city 50)
    (check (eq (apply-tool city :airport 60 60) :insufficient-funds) "Airport fails with $50")
    (check (= (get-tile city 60 60) +dirt+) "Map untouched on insufficient funds")
    (check (= (city-budget-total-funds (city-budget city)) 50) "Funds untouched on rollback")))
