;;;; This file is part of MicropolisCL (Common Lisp port of MicropolisJ).
;;;; Copyright (C) 2013 Jason Long (MicropolisJ)
;;;; Portions Copyright (C) 1989-2007 Electronic Arts Inc.
;;;;
;;;; Licensed under the GNU GPLv3 with Section 7 additional terms (see COPYING/README.md).
;;;;
;;;; ==========================================================================
;;;; Definição de Sistemas ASDF do MicropolisCL
;;;; ==========================================================================
;;;;
;;;; Este arquivo descreve a arquitetura modular do projeto MicropolisCL para o
;;;; ASDF (Another System Definition Facility), o sistema padrão de compilação,
;;;; carregamento e resolução de dependências do ecossistema Common Lisp
;;;; (análogo a pom.xml no Maven ou build.gradle no Gradle).
;;;;
;;;; Conceitos de Common Lisp / ASDF aplicados neste arquivo:
;;;;
;;;; 1. Subsistemas com barra ("micropolis-cl/engine", "micropolis-cl/gui", ...):
;;;;    A partir do ASDF 3, um único arquivo .asd pode declarar um sistema raiz
;;;;    e múltiplos subsistemas secundários com o prefixo do sistema principal.
;;;;    Isso permite carregar apenas o motor headless em testes ou scripts
;;;;    sem precisar inicializar SDL2 ou interface gráfica.
;;;;
;;;; 2. Carregamento sequencial (:serial t):
;;;;    Em Common Lisp, a ordem de compilação e carregamento importa porque
;;;;    definições de pacotes (defpackage), macros, estruturas (defstruct) e
;;;;    constantes (defconstant) precisam existir antes de serem referenciadas
;;;;    por arquivos posteriores. A opção :serial t instrui o ASDF a tratar
;;;;    cada componente em :components como dependente de todos os anteriores,
;;;;    dispensando a declaração manual de :depends-on entre cada arquivo.
;;;;
;;;; 3. :pathname e :components:
;;;;    :pathname define o subdiretório relativo ao .asd onde o ASDF procura
;;;;    cada (:file "nome") (a extensão ".lisp" é acrescentada automaticamente).
;;;;
;;;; 4. Arquitetura em camadas (grafo acíclico de dependências):
;;;;      micropolis-cl/engine   -> ANSI Common Lisp puro (headless, determinístico)
;;;;      micropolis-cl/assets   -> FFI SDL2 (SBCL sb-alien), atlas de tiles e i18n
;;;;      micropolis-cl/gui      -> Janela principal, mapas, painéis, áudio SDL2
;;;;      micropolis-cl/util     -> Ferramenta auxiliar TranslationTool
;;;;      micropolis-cl/tests    -> Testes unitários, smoke de GUI e paridade
;;;;
;;;; 5. Protocolo de testes (:perform + uiop:symbol-call):
;;;;    O método :perform associa (asdf:test-system "micropolis-cl/tests") à
;;;;    função run-all-tests. Usa-se uiop:symbol-call porque, no momento em que
;;;;    o leitor Lisp lê este arquivo .asd, o pacote :micropolis-cl.tests ainda
;;;;    não foi criado; chamar o símbolo dinamicamente evita erro de leitura.

;;; ---------------------------------------------------------------------------
;;; Sistema guarda-chuva (agregador): carrega todos os módulos da aplicação.
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl"
  :description "MicropolisCL — Common Lisp (SBCL + SDL2) port of MicropolisJ"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui"
               "micropolis-cl/util"))

;;; ---------------------------------------------------------------------------
;;; Motor de simulação headless (ANSI Common Lisp puro, sem dependências SDL2).
;;; A ordem em :components respeita estritamente as dependências internas:
;;;   package -> PRNG determinístico -> tipos/DTOs -> tiles.rc -> constantes ->
;;;   estado da cidade -> I/O .cty -> gerador de mapas -> ferramentas ->
;;;   subsistemas de simulação (energia, varreduras, orçamento, avaliação,
;;;   tráfego, sprites, desastres, comportamentos) -> laço principal.
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl/engine"
  :description "Headless Micropolis urban simulation engine (pure ANSI Common Lisp)"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :pathname "src/engine/"
  :serial t
  :components ((:file "package")
               (:file "java-prng")
               (:file "types")
               (:file "tile-spec")
               (:file "tile-constants")
               (:file "city-state")
               (:file "cty-io")
               (:file "map-generator")
               (:file "tools")
               (:file "power")
               (:file "scans")
               (:file "budget")
               (:file "evaluation")
               (:file "traffic")
               (:file "sprites")
               (:file "disasters")
               (:file "behaviors-terrain")
               (:file "behaviors-zones")
               (:file "simulation")))

;;; ---------------------------------------------------------------------------
;;; Camada de recursos, internacionalização (i18n) e bindings FFI para SDL2.
;;; Depende apenas do motor para acessar especificações de tiles e parser
;;; de arquivos .properties.
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl/assets"
  :description "SDL2 FFI bindings, MakeTiles atlas compiler, and 5-language i18n loader"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine")
  :pathname "src/assets/"
  :serial t
  :components ((:file "sdl2-ffi")
               (:file "i18n")
               (:file "make-tiles")))

;;; ---------------------------------------------------------------------------
;;; Interface gráfica interativa (SDL2): widgets, visualizações do mapa com
;;; overlays, painéis laterais, áudio e laço principal de eventos.
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl/gui"
  :description "Interactive SDL2 GUI, overlays, audio mixer, and dialogs"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets")
  :pathname "src/gui/"
  :serial t
  :components ((:file "package")
               (:file "resources")
               (:file "ui-widgets")
               (:file "map-views")
               (:file "panels")
               (:file "main-window")))

;;; ---------------------------------------------------------------------------
;;; Utilitários auxiliares de desenvolvimento (editor de traduções .properties).
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl/util"
  :description "SDL2 TranslationTool for editing localized .properties bundles"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui")
  :pathname "src/util/"
  :serial t
  :components ((:file "translation-tool")))

;;; ---------------------------------------------------------------------------
;;; Suíte de testes automatizados (unitários, GUI smoke e paridade Golden Master).
;;; Executável via (asdf:test-system "micropolis-cl/tests").
;;; ---------------------------------------------------------------------------
(asdf:defsystem "micropolis-cl/tests"
  :description "Unit, GUI smoke, and Golden Master parity test suite for MicropolisCL"
  :version "0.1.0"
  :license "GPL-3.0-or-later"
  :depends-on ("micropolis-cl/engine"
               "micropolis-cl/assets"
               "micropolis-cl/gui"
               "micropolis-cl/util")
  :pathname "tests/"
  :serial t
  :components ((:file "package")
               (:file "test-prng")
               (:file "test-tiles-and-cty")
               (:file "test-mapgen-and-tools")
               (:file "test-simulation")
               (:file "test-assets-i18n")
               (:file "test-gui-and-util"))
  :perform (asdf:test-op (o c)
             (uiop:symbol-call :micropolis-cl.tests :run-all-tests)))
