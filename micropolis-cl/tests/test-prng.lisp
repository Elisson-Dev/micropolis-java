;;;; Tests verifying bit-for-bit parity of java-random against JDK java.util.Random.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo valida a fundação determinística e os metadados centrais do
;;;; motor `micropolis-cl.engine`:
;;;;
;;;; 1. Paridade LCG 48-bit (`test-java-prng-parity`):
;;;;    O gerador de mapas e a simulação do MicropolisJ dependem da sequência
;;;;    exata de `java.util.Random` (um Linear Congruential Generator de 48 bits).
;;;;    Este teste compara saídas concretas para a semente 42 contra valores de
;;;;    referência do OpenJDK, cobrindo:
;;;;    - `jrand-next-int` sem limite (inteiros assinados de 32 bits);
;;;;    - `jrand-next-int` com limite geral (100, 1000) e potência de 2 (64,
;;;;      que usa o caminho especial de deslocamento de bits do JDK);
;;;;    - `jrand-next-boolean` e `jrand-next-long` (64 bits assinados);
;;;;    - Reprodutibilidade exata após reinicialização com `jrand-set-seed`.
;;;;
;;;; 2. Tipos e tabelas de domínio (`test-core-types`):
;;;;    Verifica as funções de consulta para velocidades de simulação (atrasos,
;;;;    passos por atualização e conversão ordinal), fundos iniciais por nível
;;;;    de dificuldade, mapeamento de sons para arquivos `.wav`, custos/dimensões
;;;;    de ferramentas e classificação de mensagens que abrem o painel de
;;;;    notificação.

(in-package #:micropolis-cl.tests)

;; Valida paridade bit a bit do LCG de 48 bits (`java-random') contra `java.util.Random' do OpenJDK.
(deftest test-java-prng-parity ()
  ;; Valores de referência verificados contra OpenJDK `java.util.Random(42L)'
  (let ((rng (make-java-random 42)))
    (check (= (jrand-next-int rng) -1170105035) "nextInt() #1 for seed 42")
    (check (= (jrand-next-int rng) 234785527)   "nextInt() #2 for seed 42")
    (check (= (jrand-next-int rng 100) 48)      "nextInt(100) #3 for seed 42")
    (check (= (jrand-next-int rng 64) 3)        "nextInt(64) power-of-two #4 for seed 42")
    (check (= (jrand-next-int rng 1000) 970)    "nextInt(1000) #5 for seed 42")
    (check (eq (jrand-next-boolean rng) t)      "nextBoolean() #6 for seed 42")
    (check (= (jrand-next-long rng) 5111195811822994797) "nextLong() #7 for seed 42"))
  ;; Verifica determinismo ao reinicializar a semente via `jrand-set-seed'
  (let ((rng (make-java-random 123456789)))
    (let ((v1 (jrand-next-int rng 120)))
      (jrand-set-seed rng 123456789)
      (check (= v1 (jrand-next-int rng 120)) "jrand-set-seed determinism"))))

;; Valida metadados de velocidades, níveis de dificuldade, sons, ferramentas e mensagens.
(deftest test-core-types ()
  ;; Velocidades de simulação e conversão bidirecional de ordinal
  (check (= (speed-animation-delay :normal) 125))
  (check (= (speed-sim-steps-per-update :super-fast) 5))
  (check (eq (ordinal-to-speed (speed-ordinal :fast)) :fast))
  ;; Fundos iniciais por nível (0 = Fácil, 2 = Difícil)
  (check (= (game-level-starting-funds 0) 20000))
  (check (= (game-level-starting-funds 2) 5000))
  ;; Nomes de arquivos WAV associados a eventos sonoros (ou NIL quando sintetizado/silencioso)
  (check (string= (sound-wav-name :monster) "zombie-roar-5"))
  (check (null (sound-wav-name :bulldoze)))
  ;; Metadados de custo e footprint de ferramentas de construção
  (check (= (tool-cost :airport) 10000))
  (check (= (tool-width :airport) 6))
  ;; Classificação de mensagens que exigem painel de notificação dedicado
  (check (message-use-notification-pane-p :meltdown-report))
  (check (not (message-use-notification-pane-p :need-roads))))
