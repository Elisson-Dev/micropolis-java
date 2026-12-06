;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; ==========================================================================
;;;; SISTEMA DE DESASTRES NATURAIS E TECNOLÓGICOS
;;;; ==========================================================================
;;;;
;;;; Este módulo implementa os gatilhos probabilísticos e os executores dos
;;;; 6 desastres clássicos do Micropolis/SimCity (fiel ao `Micropolis.java`):
;;;;   1. Fusão Nuclear (`do-meltdown` / `make-meltdown`) — explode uma usina
;;;;      nuclear 4x4, incendeia o núcleo e espalha até 200 focos radioativos
;;;;      (`+radtile+`) em uma elipse/retângulo de 41x31 tiles ao redor.
;;;;   2. Terremoto (`make-earthquake`) — dispara som/efeito sísmico centrado no
;;;;      centro de massa da cidade e sorteia entre 300 e 1000 pontos do mapa,
;;;;      convertendo tiles vulneráveis em escombros (75%) ou fogo (25%).
;;;;   3. Incêndio (`set-fire` / `make-fire`) — `set-fire` faz uma tentativa única
;;;;      em tile incendiável (`tile-arsonable-p`, usado por `do-disasters`);
;;;;      `make-fire` faz até 40 tentativas (invocado manualmente pelo jogador).
;;;;   4. Monstro (`make-monster` / `make-monster-at`) — invoca o sprite `:god`
;;;;      em um tile de rio (até 300 tentativas, ou no centro do mapa) rumo ao
;;;;      ponto de maior poluição; se já existir um monstro, recarrega sua fúria.
;;;;   5. Tornado (`make-tornado`) — cria o sprite `:tor` no interior do mapa ou
;;;;      renova o contador (`200`) de um tornado já ativo.
;;;;   6. Enchente (`make-flood`) — procura até 300 vezes uma margem de rio
;;;;      (`tile-river-edge-p`) adjacente a um tile inundável (`tile-floodable-p`),
;;;;      inicia o alagamento (`+flood+`) e ajusta `city-flood-cnt = 30`.
;;;;
;;;; Probabilidades por nível de dificuldade (0=Fácil, 1=Médio, 2=Difícil):
;;;;   - `+dis-chance+` = `#(480 240 60)`: consultada na fase 15 da simulação em
;;;;     `do-disasters`. Um desastre aleatório dispara com chance `1 / (N + 1)`
;;;;     (1/481, 1/241 ou 1/61 por ciclo completo de 16 fases).
;;;;   - `+mltdwn-tab+` = `#(30000 20000 10000)`: consultada em `behaviors-zones.lisp`
;;;;     a cada varredura de cada usina nuclear (`:nuclear`), determinando chance
;;;;     `1 / (N + 1)` de fusão espontânea (quando `city-no-disasters` é NIL).
;;;;   - No sorteio de `do-disasters` (`0..8`): 0-1 incêndio, 2-3 enchente,
;;;;     4 nenhum desastre (alarme falso), 5 tornado, 6 terremoto, 7-8 monstro
;;;;     (somente se `city-pollution-average > 60`).

(in-package #:micropolis-cl.engine)

(defparameter +mltdwn-tab+ #(30000 20000 10000)
  "Denominador base `(N + 1)` de probabilidade de fusão nuclear por ciclo de
varredura de cada usina nuclear, indexado por `city-game-level` (0=Fácil,
1=Médio, 2=Difícil).")

(defparameter +dis-chance+ #(480 240 60)
  "Denominador base `(N + 1)` de probabilidade de disparo de um desastre aleatório
na fase 15 (`do-disasters`), indexado por `city-game-level` (0=Fácil, 1=Médio,
2=Difícil).")

(defun do-meltdown (city xpos ypos)
  "Executa a fusão nuclear da usina cujo centro está em (XPOS, YPOS): registra a
localização, gera 4 explosões nos cantos do bloco 4x4, incendeia toda a área 4x4,
dispara 200 sorteios de contaminação radioativa (`+radtile+`) num raio de
±20 x ±15 tiles (preservando centros de zona e tiles não combustíveis/não terra)
e emite a notificação `:meltdown-report`."
  (let ((rng (city-prng city)))
    (setf (city-meltdown-location city) (make-city-location xpos ypos))
    ;; Quatro explosões simétricas nos cantos da usina nuclear 4x4.
    (make-explosion city (1- xpos) (1- ypos))
    (make-explosion city (1- xpos) (+ ypos 2))
    (make-explosion city (+ xpos 2) (1- ypos))
    (make-explosion city (+ xpos 2) (+ ypos 2))
    ;; Toda a pegada 4x4 da usina entra em chamas.
    (loop for x from (1- xpos) below (+ xpos 3) do
      (loop for y from (1- ypos) below (+ ypos 3) do
        (when (test-bounds city x y)
          (set-tile city x y (+ +fire+ (jrand-next-int rng 4))))))
    ;; Chuva radioativa em 200 pontos aleatórios no entorno 41x31.
    (loop repeat 200 do
      (let ((x (+ (- xpos 20) (jrand-next-int rng 41)))
            (y (+ (- ypos 15) (jrand-next-int rng 31))))
        (when (test-bounds city x y)
          (let ((tile (get-tile city x y)))
            (unless (tile-zone-center-p tile)
              (when (or (tile-combustible-p tile) (= tile +dirt+))
                (set-tile city x y +radtile+)))))))
    (fire-city-message city :meltdown-report (make-city-location xpos ypos))))

(defun make-meltdown (city)
  "Varre o mapa coletando todas as usinas nucleares (`+nuclear+`), escolhe uma
aleatoriamente e invoca `do-meltdown`. Retorna T se uma usina foi detonada ou
NIL caso não existam usinas nucleares em CITY."
  (let ((candidates nil))
    (dotimes (y (city-height city))
      (dotimes (x (city-width city))
        (when (= (get-tile city x y) +nuclear+)
          (push (make-city-location x y) candidates))))
    (setf candidates (nreverse candidates))
    (when (null candidates)
      (return-from make-meltdown nil))
    (let ((p (nth (jrand-next-int (city-prng city) (length candidates)) candidates)))
      (do-meltdown city (city-location-x p) (city-location-y p))
      t)))

(defun make-earthquake (city)
  "Desencadeia um terremoto centrado no centro de massa da cidade: emite som
`:explosion-low`, notifica o início do tremor (`fire-earthquake-started`) e
aplica entre 300 e 1000 impactos aleatórios no mapa, transformando tiles
vulneráveis em escombros (chance 3/4) ou incêndio (chance 1/4)."
  (let ((rng (city-prng city))
        (cx (city-center-mass-x city))
        (cy (city-center-mass-y city)))
    (fire-city-sound city :explosion-low (make-city-location cx cy))
    (fire-earthquake-started city)
    (fire-city-message city :earthquake-report (make-city-location cx cy))
    (let ((time (+ (jrand-next-int rng 701) 300)))
      (loop repeat time do
        (let ((x (jrand-next-int rng (city-width city)))
              (y (jrand-next-int rng (city-height city))))
          (when (tile-vulnerable-p (get-tile city x y))
            (if (/= (jrand-next-int rng 4) 0)
                (set-tile city x y (+ +rubble+ (jrand-next-int rng 4)))
                (set-tile city x y (+ +fire+ (jrand-next-int rng 8))))))))))

(defun set-fire (city)
  "Tenta iniciar um incêndio aleatório (usado por `do-disasters`) em uma única
coordenada sorteada: se o tile satisfizer `tile-arsonable-p`, substitui por fogo,
registra `city-crash-location` e emite `:fire-report`."
  (let* ((rng (city-prng city))
         (x (jrand-next-int rng (city-width city)))
         (y (jrand-next-int rng (city-height city)))
         (tile (get-tile city x y)))
    (when (tile-arsonable-p tile)
      (set-tile city x y (+ +fire+ (jrand-next-int rng 8)))
      (setf (city-crash-location city) (make-city-location x y))
      (fire-city-message city :fire-report (make-city-location x y)))))

(defun make-fire (city)
  "Inicia um incêndio (gatilho manual de desastre) realizando até 40 tentativas
aleatórias até encontrar um tile combustível que não seja centro de zona e esteja
na faixa `(21 < tile < +lastzone+)`."
  (let ((rng (city-prng city)))
    (loop repeat 40 do
      (let* ((x (jrand-next-int rng (city-width city)))
             (y (jrand-next-int rng (city-height city)))
             (tile (get-tile city x y)))
        (when (and (not (tile-zone-center-p tile))
                   (tile-combustible-p tile)
                   (> tile 21)
                   (< tile +lastzone+))
          (set-tile city x y (+ +fire+ (jrand-next-int rng 8)))
          (fire-city-message city :fire-report (make-city-location x y))
          (return))))))

(defun make-monster-at (city xpos ypos)
  "Cria o sprite único de monstro (`:god`) em (XPOS, YPOS) e dispara `:monster-report`."
  (assert (not (has-sprite-p city :god)))
  (%add-sprite city (make-monster-sprite city xpos ypos))
  (fire-city-message city :monster-report (make-city-location xpos ypos)))

(defun make-monster (city)
  "Invoca o monstro da cidade. Se já houver um monstro ativo, reinicia sua duração
(`count = 1000`), zera `flag` e o redireciona para o foco máximo de poluição;
caso contrário, tenta até 300 vezes encontrá-lo emergindo de um tile `+river+`,
recorrendo ao centro geométrico do mapa como fallback."
  (let ((monster (get-sprite city :god)))
    (when monster
      (setf (sprite-sound-count monster) 1
            (sprite-count monster) 1000
            (sprite-flag monster) nil
            (sprite-dest-x monster) (city-pollution-max-x city)
            (sprite-dest-y monster) (city-pollution-max-y city))
      (return-from make-monster)))
  (let ((rng (city-prng city)))
    (loop repeat 300 do
      (let ((x (+ (jrand-next-int rng (- (city-width city) 19)) 10))
            (y (+ (jrand-next-int rng (- (city-height city) 9)) 5)))
        (when (= (get-tile city x y) +river+)
          (make-monster-at city x y)
          (return-from make-monster))))
    (make-monster-at city (truncate (city-width city) 2) (truncate (city-height city) 2))))

(defun make-tornado (city)
  "Invoca um tornado (`:tor`) em uma posição interior afastada em pelo menos 10
tiles das bordas e emite `:tornado-report`. Se já existir um tornado ativo,
apenas renova seu contador de vida mínima para 200 ticks."
  (let ((tornado (get-sprite city :tor)))
    (when tornado
      (setf (sprite-count tornado) 200)
      (return-from make-tornado)))
  (let* ((rng (city-prng city))
         (xpos (+ (jrand-next-int rng (- (city-width city) 19)) 10))
         (ypos (+ (jrand-next-int rng (- (city-height city) 19)) 10)))
    (%add-sprite city (make-tornado-sprite city xpos ypos))
    (fire-city-message city :tornado-report (make-city-location xpos ypos))))

(defun make-flood (city)
  "Procura em até 300 tentativas uma margem de rio (`tile-river-edge-p`) que faça
fronteira ortogonal com um tile inundável (`tile-floodable-p`). Ao encontrar,
converte o vizinho em `+flood+`, ativa `city-flood-cnt = 30`, salva a origem da
enchente e emite `:flood-report`."
  (let ((rng (city-prng city))
        (dx #(0 1 0 -1))
        (dy #(-1 0 1 0)))
    (loop repeat 300 do
      (let* ((x (jrand-next-int rng (city-width city)))
             (y (jrand-next-int rng (city-height city)))
             (tile (get-tile city x y)))
        (when (tile-river-edge-p tile)
          (dotimes (i 4)
            (let ((xx (+ x (aref dx i)))
                  (yy (+ y (aref dy i))))
              (when (test-bounds city xx yy)
                (let ((c (get-tile city xx yy)))
                  (when (tile-floodable-p c)
                    (set-tile city xx yy +flood+)
                    (setf (city-flood-cnt city) 30
                          (city-flood-x city) xx
                          (city-flood-y city) yy)
                    (fire-city-message city :flood-report (make-city-location xx yy))
                    (return-from make-flood)))))))))))

(defun do-disasters (city)
  "Executado na fase 15 de cada ciclo de simulação: decrementa o contador de
enchente ativa (`city-flood-cnt`) e, se desastres estiverem habilitados, testa a
probabilidade por nível em `+dis-chance+`. Quando disparado, sorteia um inteiro
em `0..8`: 0-1 incêndio, 2-3 enchente, 4 nada, 5 tornado, 6 terremoto e 7-8
monstro (condicionado a `city-pollution-average > 60`)."
  (when (> (city-flood-cnt city) 0)
    (decf (city-flood-cnt city)))
  (when (city-no-disasters city)
    (return-from do-disasters))
  (let ((rng (city-prng city)))
    (when (/= (jrand-next-int rng (1+ (aref +dis-chance+ (city-game-level city)))) 0)
      (return-from do-disasters))
    (case (jrand-next-int rng 9)
      ((0 1) (set-fire city))
      ((2 3) (make-flood city))
      (4     nil)
      (5     (make-tornado city))
      (6     (make-earthquake city))
      ((7 8) (when (> (city-pollution-average city) 60)
               (make-monster city))))))
