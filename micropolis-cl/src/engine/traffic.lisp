;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms.
;;;;
;;;; Traffic route finder and density generator matching TrafficGen.java.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO — GERADOR DE TRÁFEGO E PASSEIO ALEATÓRIO VIÁRIO
;;;; ==========================================================================
;;;;
;;;; 1. Domínio e algoritmo:
;;;;    - Estrutura `traffic-gen`:
;;;;      Mantém o estado de uma viagem simulada a partir de uma zona de origem
;;;;      (`:residential`, `:commercial` ou `:industrial`): posição atual
;;;;      `(map-x, map-y)`, direção proibida de retorno imediato (`last-dir`) e
;;;;      a pilha `positions` contendo os pontos salvos do trajeto.
;;;;    - Busca de via no perímetro 3×3 (`traffic-find-perimeter-road`):
;;;;      Zonas padrão ocupam 3×3 tiles ao redor do seu centro `(mx, my)`. O
;;;;      anel imediatamente externo a esse quadrado 3×3 possui exatamente 12
;;;;      posições, tabeladas nos vetores `+perim-x+` e `+perim-y+` (distância
;;;;      2 em cada uma das 4 bordas). O algoritmo procura o primeiro tile
;;;;      trafegável nesse perímetro (estradas e trilhos, excluindo linhas de
;;;;      transmissão elétrica).
;;;;    - Passeio aleatório com pilha de retrocesso (`%traffic-try-drive`):
;;;;      A partir da via encontrada, o agente tenta caminhar até
;;;;      `+max-traffic-distance+` (= 30) passos. Em cada passo (`%traffic-try-go`),
;;;;      sorteia uma direção inicial e testa as 4 direções cardeais evitando
;;;;      dar meia-volta imediata (`last-dir`). A cada passo ímpar (`z mod 2 = 1`),
;;;;      empilha a posição em `positions` (amostragem 1:2 compatível com a
;;;;      grade 2×2 de `trf-density`). Se ficar sem saída, desempilha uma
;;;;      posição para retroceder e penaliza o contador `z` em +3; se a pilha
;;;;      estiver vazia, a viagem falha.
;;;;    - Verificação de destino e registro de densidade:
;;;;      A cada avanço, `%traffic-drive-done` checa se algum dos 4 vizinhos
;;;;      ortogonais pertence à faixa de tiles de destino aceita para a zona de
;;;;      origem. Em caso de sucesso, `%traffic-set-mem` desempilha `positions`
;;;;      e adiciona +50 de densidade em `trf-density` (via `add-traffic`)
;;;;      somente nos tiles de estrada — trilhos transportam passageiros sem
;;;;      gerar congestionamento rodoviário.
;;;;
;;;; 2. Conceitos de Common Lisp utilizados neste arquivo:
;;;;    - `defconstant` e `defparameter`: constantes numéricas e tabelas
;;;;      vetoriais (`#(...)`) com acesso O(1) via `aref`.
;;;;    - `defstruct` com opção `(:constructor make-traffic-gen (city))`: cria
;;;;      um construtor posicional personalizado e slots com anotações `:type`.
;;;;    - `ecase` sobre keywords (`:residential`, `:commercial`, `:industrial`):
;;;;      garante despacho exaustivo dos tipos de zona.
;;;;    - Comparações encadeadas `(<= low val high)`: recurso nativo de Common
;;;;      Lisp para testar pertinência a intervalos sem variáveis duplicadas.
;;;;    - `push` / `pop` e `return-from`: pilha LIFO idiomática e saída
;;;;      antecipada de funções.

(in-package #:micropolis-cl.engine)

;;; ============================================================================
;;; Constantes de Alcance, Perímetro 3×3 e Direções Cardeais
;;; ============================================================================

(defconstant +max-traffic-distance+ 30
  "Número máximo de passos permitidos no passeio aleatório de busca de destino.")

(defparameter +perim-x+ #(-1 0 1  2 2 2  1 0 -1 -2 -2 -2)
  "Deslocamentos horizontais (dx) das 12 posições do perímetro externo de uma
zona 3×3 ao redor do seu centro (ordem horária a partir da borda norte).")

(defparameter +perim-y+ #(-2 -2 -2 -1 0 1 2 2 2  1  0 -1)
  "Deslocamentos verticais (dy) das 12 posições do perímetro externo de uma
zona 3×3 ao redor do seu centro (pareado com `+perim-x+`).")

(defparameter +trf-dx+  #(0 1 0 -1)
  "Deslocamento em X para as 4 direções cardeais: 0=N, 1=L, 2=S, 3=O.")

(defparameter +trf-dy+  #(-1 0 1 0)
  "Deslocamento em Y para as 4 direções cardeais: 0=N, 1=L, 2=S, 3=O.")

;;; ============================================================================
;;; Estrutura de Estado do Gerador de Tráfego
;;; ============================================================================

(defstruct (traffic-gen (:constructor make-traffic-gen (city)))
  "Estado mutável de uma simulação individual de rota de tráfego a partir de
uma zona em `city`. O construtor posicional `make-traffic-gen` recebe apenas
CITY; os demais slots são preenchidos pelo chamador e atualizados durante o
passeio aleatório."
  (city nil)
  (map-x 0 :type fixnum)
  (map-y 0 :type fixnum)
  (source-zone :residential :type keyword)
  (last-dir 5 :type fixnum)
  (positions nil :type list))

;;; ============================================================================
;;; Detecção de Vias e Busca no Perímetro da Zona
;;; ============================================================================

(defun traffic-road-test (tg tx ty)
  "Retorna verdadeiro se (TX, TY) estiver dentro do mapa e contiver uma via
trafegável (estrada ou ferrovia, no intervalo `[+roadbase+, +lastrail+]`),
excluindo linhas de transmissão elétrica (`[+powerbase+, +lastpower+)`)."
  (let ((city (traffic-gen-city tg)))
    (when (test-bounds city tx ty)
      (let ((c (get-tile city tx ty)))
        (and (>= c +roadbase+)
             (<= c +lastrail+)
             (not (and (>= c +powerbase+) (< c +lastpower+))))))))

(defun traffic-find-perimeter-road (tg)
  "Procura uma via trafegável nas 12 posições do perímetro externo da zona 3×3
centrada em `(map-x, map-y)` de TG. Se encontrar, move TG para essa via e
retorna T; caso contrário, retorna NIL."
  (let ((mx (traffic-gen-map-x tg))
        (my (traffic-gen-map-y tg)))
    (dotimes (z 12)
      (let ((tx (+ mx (aref +perim-x+ z)))
            (ty (+ my (aref +perim-y+ z))))
        (when (traffic-road-test tg tx ty)
          (setf (traffic-gen-map-x tg) tx
                (traffic-gen-map-y tg) ty)
          (return-from traffic-find-perimeter-road t))))
    nil))

;;; ============================================================================
;;; Passeio Aleatório com Retrocesso e Registro de Densidade
;;; ============================================================================

(defun %traffic-drive-done (tg)
  "Verifica se algum dos 4 tiles ortogonalmente adjacentes à posição atual de
TG corresponde a um destino compatível com `source-zone`:
- `:residential` busca comércio, indústria ou serviços (`+combase+`..`+nuclear+`);
- `:commercial` busca residências até portos (`+lhthr+`..`+port+`);
- `:industrial` busca residências até base comercial (`+lhthr+`..`+combase+`)."
  (let ((city (traffic-gen-city tg))
        (mx (traffic-gen-map-x tg))
        (my (traffic-gen-map-y tg))
        (low 0)
        (high 0))
    (ecase (traffic-gen-source-zone tg)
      (:residential (setf low +combase+ high +nuclear+))
      (:commercial  (setf low +lhthr+   high +port+))
      (:industrial  (setf low +lhthr+   high +combase+)))
    ;; Checa vizinhos Norte, Leste, Sul e Oeste respeitando os limites do mapa
    (or (and (> my 0)
             (<= low (get-tile city mx (1- my)) high))
        (and (< (1+ mx) (city-width city))
             (<= low (get-tile city (1+ mx) my) high))
        (and (< (1+ my) (city-height city))
             (<= low (get-tile city mx (1+ my)) high))
        (and (> mx 0)
             (<= low (get-tile city (1- mx) my) high)))))

(defun %traffic-try-go (tg z)
  "Tenta avançar um passo a partir da posição atual de TG no passo Z. Sorteia
uma direção cardeal inicial e testa as 4 direções em ciclo, pulando `last-dir`
(sentido de onde veio). Ao encontrar via válida, atualiza posição e `last-dir`
(direção oposta), empilha a posição em passos ímpares e retorna T; sem saída,
retorna NIL."
  (let* ((city (traffic-gen-city tg))
         (rdir (jrand-next-int (city-prng city) 4))
         (lastdir (traffic-gen-last-dir tg))
         (mx (traffic-gen-map-x tg))
         (my (traffic-gen-map-y tg)))
    (loop for d from rdir below (+ rdir 4) do
      (let ((realdir (mod d 4)))
        ;; Impede retorno imediato pelo mesmo segmento recém-percorrido
        (unless (= realdir lastdir)
          (let ((nx (+ mx (aref +trf-dx+ realdir)))
                (ny (+ my (aref +trf-dy+ realdir))))
            (when (traffic-road-test tg nx ny)
              ;; A direção oposta (realdir + 2 mod 4) fica bloqueada no próximo passo
              (setf (traffic-gen-map-x tg) nx
                    (traffic-gen-map-y tg) ny
                    (traffic-gen-last-dir tg) (mod (+ realdir 2) 4))
              ;; Salva a cada 2 passos para casar com a resolução 2×2 de `trf-density`
              (when (= (mod z 2) 1)
                (push (make-city-location nx ny) (traffic-gen-positions tg)))
              (return-from %traffic-try-go t))))))
    nil))

(defun %traffic-try-drive (tg)
  "Executa o passeio aleatório de até `+max-traffic-distance+` passos com pilha
de retrocesso. Quando `%traffic-try-go` encontra um beco sem saída, desempilha
uma posição anterior e adiciona penalidade +3 ao contador Z; retorna T se
alcançar um destino compatível ou NIL se esgotar o limite ou a pilha."
  ;; Valor 5 não coincide com nenhuma direção 0..3, liberando todas no 1º passo
  (setf (traffic-gen-last-dir tg) 5
        (traffic-gen-positions tg) nil)
  (let ((z 0))
    (loop while (< z +max-traffic-distance+) do
      (if (%traffic-try-go tg z)
          (when (%traffic-drive-done tg)
            (return-from %traffic-try-drive t))
          ;; Beco sem saída: retrocede se houver pontos salvos, com custo +3
          (if (traffic-gen-positions tg)
              (progn
                (pop (traffic-gen-positions tg))
                (incf z 3))
              (return-from %traffic-try-drive nil)))
      (incf z)))
  nil)

(defun %traffic-set-mem (tg)
  "Consome a pilha `positions` de uma rota bem-sucedida e adiciona +50 de
densidade em `city-trf-density` (via `add-traffic`) para cada posição que seja
uma estrada (`[+roadbase+, +powerbase+)`). Trilhos são ignorados porque não
produzem congestionamento viário."
  (let ((city (traffic-gen-city tg)))
    (loop while (traffic-gen-positions tg) do
      (let* ((pos (pop (traffic-gen-positions tg)))
             (mx (city-location-x pos))
             (my (city-location-y pos)))
        (setf (traffic-gen-map-x tg) mx
              (traffic-gen-map-y tg) my)
        (let ((tile (get-tile city mx my)))
          ;; Apenas estradas (anteriores a `+powerbase+`) acumulam tráfego;
          ;; ferrovias (após `+lastpower+`) ficam livres de congestionamento.
          (when (and (>= tile +roadbase+) (< tile +powerbase+))
            (add-traffic city mx my 50)))))))

(defun make-traffic (tg)
  "Executa uma simulação completa de tráfego a partir da zona configurada em TG.
Retorna:
  1  — rota até destino encontrada e densidade registrada em `trf-density`;
  0  — via encontrada no perímetro, mas nenhum destino alcançado no limite;
 -1  — nenhuma via trafegável encontrada no perímetro da zona."
  (if (traffic-find-perimeter-road tg)
      (if (%traffic-try-drive tg)
          (progn
            (%traffic-set-mem tg)
            1)
          0)
      -1))
