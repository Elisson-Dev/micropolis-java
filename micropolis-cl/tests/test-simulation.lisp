;;;; Unit tests for the full headless simulation engine: power grid, zone growth,
;;;; budget, evaluation, sprites, disasters, and query tool.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo executa testes de integração headless do motor completo de
;;;; simulação (`micropolis-cl.engine`), sem depender de SDL2 ou GUI:
;;;;
;;;; 1. Rede elétrica, crescimento de zonas e consulta (`test-power-and-zone-growth`):
;;;;    Monta uma cidade mínima viável (usina a carvão + zonas residencial,
;;;;    comercial e industrial conectadas por linhas de energia e estradas) e
;;;;    avança a simulação por exatos `1.554` ticks de `animate` (número que
;;;;    termina na fase 9 do ciclo de 16 passos, logo após a recontagem de censo).
;;;;    Valida:
;;;;    - Propagação de energia elétrica (`tile-powered-p`) para as 3 zonas;
;;;;    - Avanço do relógio da cidade (`city-time > 0`);
;;;;    - Desenvolvimento populacional orgânico (`res + com + ind > 0`);
;;;;    - Retorno coerente da ferramenta de consulta `query-zone-status`
;;;;      (`ZoneStatus`: índices válidos de edifício, densidade, valor do solo,
;;;;      criminalidade, poluição e taxa de crescimento).
;;;;
;;;; 2. Desastres, listeners Observer e sprites (`test-disasters-and-sprites`):
;;;;    Valida o disparo de tornado (`:tor`), monstro (`:god`), terremoto
;;;;    (confirmando callback via `add-earthquake-listener`), derretimento
;;;;    nuclear (retornando `NIL` sem usina nuclear e `T` com `:meltdown-report`
;;;;    após construir uma), além de 40 quadros de `animate` com sprites ativos
;;;;    concluindo sem erros.

(in-package #:micropolis-cl.tests)

;; Valida propagação de energia, 1.554 ticks de simulação, crescimento populacional e ZoneStatus.
(deftest test-power-and-zone-growth ()
  (let ((city (make-city :prng (make-java-random 42))))
    (set-funds city 20000)
    (setf (city-no-disasters city) t)
    ;; Constrói usina a carvão e zonas residencial, comercial e industrial
    (check (eq (apply-tool city :powerplant 10 10) :success))
    (check (eq (apply-tool city :residential 16 10) :success))
    (check (eq (apply-tool city :commercial 16 14) :success))
    (check (eq (apply-tool city :industrial 20 10) :success))
    ;; Conecta linhas de transmissão da usina (10,10) até as zonas residencial (16,10) e industrial (20,10)
    (let ((w1 (begin-tool-stroke city :wire 13 10)))
      (drag-tool-to w1 19 10)
      (check (eq (apply-tool-stroke w1) :success)))
    (let ((w2 (begin-tool-stroke city :wire 16 12)))
      (drag-tool-to w2 16 13)
      (check (eq (apply-tool-stroke w2) :success)))
    ;; Conecta o perímetro viário entre as zonas residencial, comercial e industrial
    (let ((r1 (begin-tool-stroke city :roads 14 12)))
      (drag-tool-to r1 22 12)
      (check (eq (apply-tool-stroke r1) :success)))
    ;; Executa a simulação por 1.554 ticks de `animate` (encerra na fase 9 após recontagem de censo)
    (loop repeat 1554 do (animate city))
    (check (tile-powered-p city 16 10) "Residential zone receives power")
    (check (tile-powered-p city 16 14) "Commercial zone receives power")
    (check (tile-powered-p city 20 10) "Industrial zone receives power")
    (check (> (city-time city) 0) "city-time advances")
    (check (> (+ (city-res-pop city) (city-com-pop city) (city-ind-pop city)) 0)
           "City develops population when powered and connected by roads")
    ;; Ferramenta de consulta (Query) deve retornar índices válidos de `ZoneStatus`
    (let ((zs (query-zone-status city 16 10)))
      (check (>= (zone-status-building zs) 0))
      (check (<= 1 (zone-status-pop-density zs) 4))
      (check (<= 5 (zone-status-land-value zs) 8))
      (check (<= 9 (zone-status-crime-level zs) 12))
      (check (<= 13 (zone-status-pollution zs) 16))
      (check (<= 17 (zone-status-growth-rate zs) 20)))))

;; Valida disparo de desastres (tornado, monstro, terremoto, meltdown), listeners e animação de sprites.
(deftest test-disasters-and-sprites ()
  (let ((city (make-city :prng (make-java-random 77)))
        (quake-fired nil)
        (messages nil))
    (set-funds city 20000)
    (add-earthquake-listener city (lambda () (setf quake-fired t)))
    (add-city-listener city (lambda (ev &rest args)
                              (when (eq ev :city-message) (push (first args) messages))))
    ;; Tornado: gera sprite `:tor` e notifica `:tornado-report`
    (make-tornado city)
    (check (has-sprite-p city :tor) "Tornado sprite spawned")
    (check (member :tornado-report messages))
    ;; Monstro: gera sprite `:god`
    (make-monster city)
    (check (has-sprite-p city :god) "Monster sprite spawned")
    ;; Terremoto: aciona callback registrado em `add-earthquake-listener`
    (make-earthquake city)
    (check quake-fired "Earthquake listener fired")
    ;; Derretimento nuclear: falha sem usina nuclear e sucede após construir uma
    (check (not (make-meltdown city)) "Meltdown returns NIL without nuclear plant")
    (check (eq (apply-tool city :nuclear 30 30) :success))
    (check (make-meltdown city) "Meltdown succeeds when nuclear plant exists")
    (check (member :meltdown-report messages))
    ;; Avança 40 quadros de simulação com sprites de desastre ativos sem erros
    (loop repeat 40 do (animate city))
    (check t "40 animation frames with active disaster sprites completed cleanly")))
