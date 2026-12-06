;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Electrical power grid propagation (iterative DFS powerScan) and zone power
;;;; transitions (powerZone, shutdownZone, killZone).
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO — REDE ELÉTRICA E TRANSIÇÕES DE ENERGIA DE ZONAS
;;;; ==========================================================================
;;;;
;;;; 1. Domínio e algoritmo:
;;;;    - Propagação por Busca em Profundidade (DFS) iterativa (`power-scan`):
;;;;      A partir da pilha `city-power-plants` (populada por `check-power-map`
;;;;      com as coordenadas de todas as usinas a carvão e nucleares do mapa),
;;;;      a eletricidade se espalha por tiles condutores adjacentes. Usar uma
;;;;      pilha explícita evita estouro da pilha de chamadas (stack overflow)
;;;;      em redes extensas. Em vez de empilhar todos os vizinhos, o algoritmo
;;;;      conta quantas saídas condutoras não visitadas existem (`con-num`, até
;;;;      no máximo 2): quando há apenas uma saída, avança in-place; quando há
;;;;      ramificação (`con-num > 1`), empilha uma cópia da coordenada atual
;;;;      para explorar os demais ramos posteriormente.
;;;;    - Limites de capacidade energética:
;;;;      Cada usina a carvão suporta 700 tiles e cada usina nuclear suporta
;;;;      2000 tiles (`max-power`). Se o total energizado (`num-power`) exceder
;;;;      essa capacidade, o simulador dispara o aviso `:brownouts-report`
;;;;      (blecaute/apagão parcial) e interrompe imediatamente a varredura.
;;;;    - Transições de zonas (`power-zone`, `shutdown-zone`, `kill-zone`):
;;;;      Quando uma zona ganha ou perde energia (ou tem seu centro destruído),
;;;;      todos os seus tiles (grade no mínimo 3×3 ao redor do centro) são
;;;;      convertidos para suas variantes energizadas (`on-power`) ou desligadas
;;;;      (`on-shutdown`), preservando integralmente as flags de bits superiores
;;;;      por meio das máscaras `+lomask+` (ID base) e `+allbits+` (flags).
;;;;
;;;; 2. Conceitos de Common Lisp utilizados neste arquivo:
;;;;    - `ecase`: despacho exaustivo que sinaliza erro caso a direção não seja
;;;;      um dos inteiros esperados (0 a 4).
;;;;    - `push` / `pop`: operam sobre a lista armazenada em `(city-power-plants
;;;;      city)` tratando o acessor como lugar generalizado (`setf` place) para
;;;;      implementar uma pilha LIFO idiomática.
;;;;    - `return-from`: saída antecipada de um bloco nomeado de função (como
;;;;      encerrar `power-scan` assim que ocorre sobrecarga).
;;;;    - `defmethod`: método CLOS especializado na classe `city`
;;;;      (`check-power-map`), permitindo despacho polimórfico.
;;;;    - Operações bit a bit (`logand`, `logior`): separam o número do tile das
;;;;      flags armazenadas no mesmo inteiro de 16 bits.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Navegação e Verificação de Condutividade na Grade Elétrica
;;; ============================================================================

(defun %move-power-location (city loc dir)
  "Move a coordenada mutável LOC em CITY um passo na direção DIR, retornando T
se o movimento permanecer dentro dos limites do mapa ou NIL caso contrário.
Convenção de direções: 0 = Norte (y-1), 1 = Leste (x+1), 2 = Sul (y+1),
3 = Oeste (x-1), 4 = permanecer na posição atual."
  (ecase dir
    ;; 0: Norte — só avança se y > 0
    (0 (if (> (city-location-y loc) 0)
           (progn (decf (city-location-y loc)) t)
           nil))
    ;; 1: Leste — só avança se x + 1 < largura
    (1 (if (< (1+ (city-location-x loc)) (city-width city))
           (progn (incf (city-location-x loc)) t)
           nil))
    ;; 2: Sul — só avança se y + 1 < altura
    (2 (if (< (1+ (city-location-y loc)) (city-height city))
           (progn (incf (city-location-y loc)) t)
           nil))
    ;; 3: Oeste — só avança se x > 0
    (3 (if (> (city-location-x loc) 0)
           (progn (decf (city-location-x loc)) t)
           nil))
    ;; 4: Sem deslocamento (usado ao iniciar o ramo a partir do ponto desempilhado)
    (4 t)))

(defun %test-for-cond (city loc dir)
  "Testa se o tile vizinho de LOC na direção DIR em CITY é um condutor elegível
para propagação elétrica: precisa estar nos limites, ser condutivo, não ser o
centro de outra usina (`+nuclear+` ou `+powerplant+`) e ainda não estar
energizado em `city-power-map`. Restaura LOC à posição original ao final."
  (let ((xsave (city-location-x loc))
        (ysave (city-location-y loc))
        (rv nil))
    (when (%move-power-location city loc dir)
      (let ((tile (get-tile city (city-location-x loc) (city-location-y loc))))
        ;; Usinas não são atravessadas como condutores comuns porque já entram
        ;; diretamente como raízes na pilha `city-power-plants`.
        (setf rv (and (tile-conductive-p tile)
                      (/= tile +nuclear+)
                      (/= tile +powerplant+)
                      (not (has-power-p city (city-location-x loc) (city-location-y loc)))))))
    ;; Restaura as coordenadas mutadas temporariamente por `%move-power-location`
    (setf (city-location-x loc) xsave
          (city-location-y loc) ysave)
    rv))

;;; ============================================================================
;;; Varredura DFS Iterativa da Rede Elétrica (power-scan / check-power-map)
;;; ============================================================================

(defun power-scan (city)
  "Reconstrói `city-power-map` por busca em profundidade (DFS) iterativa a
partir da pilha `city-power-plants`. Limita o alcance total à capacidade
combinada das usinas (700 por usina a carvão + 2000 por usina nuclear) e
emite `:brownouts-report` em caso de sobrecarga."
  (let ((pmap (city-power-map city))
        (h (city-height city))
        (w (city-width city)))
    ;; Zera todo o mapa de energia antes de recalcular a conectividade
    (dotimes (y h)
      (dotimes (x w)
        (setf (aref pmap y x) 0)))
    ;; Capacidade total da rede = 700 * carvão + 2000 * nuclear
    (let ((max-power (+ (* (city-coal-count city) 700)
                        (* (city-nuclear-count city) 2000)))
          (num-power 0))
      ;; Processa cada usina ou ponto de bifurcação pendente na pilha
      (loop while (city-power-plants city) do
        (let ((loc (pop (city-power-plants city)))
              ;; Inicia com direção 4 (ficar no local) para marcar o próprio nó
              (a-dir 4)
              (con-num 0))
          ;; Caminha iterativamente seguindo o ramo atual até chegar a um beco
          (loop
            (incf num-power)
            ;; Sobrecarga: a demanda da rede ultrapassou a capacidade instalada
            (when (> num-power max-power)
              (fire-city-message city :brownouts-report nil)
              (return-from power-scan))
            (%move-power-location city loc a-dir)
            (setf (aref pmap (city-location-y loc) (city-location-x loc)) 1)
            ;; Conta até 2 direções vizinhas condutoras ainda não energizadas
            (setf con-num 0)
            (let ((dir 0))
              (loop while (and (< dir 4) (< con-num 2)) do
                (when (%test-for-cond city loc dir)
                  (incf con-num)
                  (setf a-dir dir))
                (incf dir)))
            ;; Se houver mais de 1 saída, empilha uma cópia deste nó para
            ;; revisitar os outros ramos quando o ramo atual terminar
            (when (> con-num 1)
              (push (make-city-location (city-location-x loc) (city-location-y loc))
                    (city-power-plants city)))
            ;; Sem vizinhos condutores disponíveis: encerra o ramo atual
            (when (= con-num 0)
              (return))))))))

(defmethod check-power-map ((city city))
  "Varre o mapa de CITY em busca de usinas a carvão e nucleares, zera e
preenche a pilha `city-power-plants`, executa `power-scan` e sinaliza
`city-new-power` como verdadeiro."
  (setf (city-coal-count city) 0
        (city-nuclear-count city) 0
        (city-power-plants city) nil)
  (dotimes (y (city-height city))
    (dotimes (x (city-width city))
      (let ((tile (get-tile city x y)))
        (cond
          ((= tile +nuclear+)
           (incf (city-nuclear-count city))
           (push (make-city-location x y) (city-power-plants city)))
          ((= tile +powerplant+)
           (incf (city-coal-count city))
           (push (make-city-location x y) (city-power-plants city)))))))
  (power-scan city)
  (setf (city-new-power city) t))

;;; ============================================================================
;;; Transições de Energia e Destruição de Zonas (power-zone / shutdown-zone / kill-zone)
;;; ============================================================================

(defun power-zone (city xpos ypos zone-size)
  "Converte todos os tiles da zona de dimensões ZONE-SIZE centrada em
(XPOS, YPOS) para suas variantes energizadas (`on-power`), preservando as
flags de bits superiores de cada tile bruto."
  (let ((w (city-dimension-width zone-size))
        (h (city-dimension-height zone-size)))
    (assert (and (>= w 3) (>= h 3)))
    (dotimes (dx w)
      (dotimes (dy h)
        ;; O centro da zona fica deslocado em (+1, +1) do canto superior esquerdo
        (let* ((x (+ (1- xpos) dx))
               (y (+ (1- ypos) dy))
               (raw (get-tile-raw city x y))
               ;; Extrai apenas o ID base do tile (bits baixos) via `+lomask+`
               (ts (get-tile-spec (logand raw +lomask+))))
          (when (and ts (tile-spec-on-power ts))
            ;; Combina o novo número do tile com as flags preservadas (`+allbits+`)
            (set-tile-raw city x y
                          (logior (tile-spec-tile-number (tile-spec-on-power ts))
                                  (logand raw +allbits+)))))))))

(defun shutdown-zone (city xpos ypos zone-size)
  "Converte todos os tiles da zona de dimensões ZONE-SIZE centrada em
(XPOS, YPOS) para suas variantes sem energia (`on-shutdown`), preservando as
flags de bits superiores de cada tile bruto."
  (let ((w (city-dimension-width zone-size))
        (h (city-dimension-height zone-size)))
    (assert (and (>= w 3) (>= h 3)))
    (dotimes (dx w)
      (dotimes (dy h)
        (let* ((x (+ (1- xpos) dx))
               (y (+ (1- ypos) dy))
               (raw (get-tile-raw city x y))
               (ts (get-tile-spec (logand raw +lomask+))))
          (when (and ts (tile-spec-on-shutdown ts))
            ;; Preserva integralmente os bits de flags superiores (`+allbits+`)
            (set-tile-raw city x y
                          (logior (tile-spec-tile-number (tile-spec-on-shutdown ts))
                                  (logand raw +allbits+)))))))))

(defun kill-zone (city xpos ypos zone-tile)
  "Trata a destruição do tile central de uma zona em (XPOS, YPOS): penaliza
a taxa de crescimento local (`city-rate-og-mem`, em escala 8×8) em -20 e
desliga todos os tiles pertencentes à zona via `shutdown-zone`."
  ;; Penalidade de crescimento na célula 8×8 correspondente à zona destruída
  (decf (aref (city-rate-og-mem city) (truncate ypos 8) (truncate xpos 8)) 20)
  (assert (tile-zone-center-p (logand zone-tile +lomask+)))
  (let ((dim (zone-size-for (logand zone-tile +lomask+))))
    (assert (and dim (>= (city-dimension-width dim) 3) (>= (city-dimension-height dim) 3)))
    (shutdown-zone city xpos ypos dim)))
