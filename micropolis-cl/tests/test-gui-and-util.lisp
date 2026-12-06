;;;; Offscreen GUI smoke test + TranslationTool model & UI verification.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo fecha a suíte de testes validando as camadas superiores da
;;;; aplicação (`micropolis-cl.util` e `micropolis-cl.gui`), inclusive em
;;;; ambientes headless/CI via `SDL_VIDEODRIVER=dummy`:
;;;;
;;;; 1. Modelo de traduções e persistência Unicode (`test-translation-tool-model`):
;;;;    Cria um `strings-model` apontando para um diretório temporário isolado
;;;;    (removido ao final em `unwind-protect`) e verifica:
;;;;    - Carregamento das >200 chaves dos 4 bundles base;
;;;;    - Adição do idioma `"pt"`, leitura da coluna base `"C"` e edição de uma
;;;;      célula com acentuação UTF-8 (`"Teste Lisp Ação"`);
;;;;    - Gravação dos 4 arquivos `.properties` com escapes `\uXXXX` e recarga
;;;;      íntegra do texto acentuado em uma nova instância do modelo.
;;;;
;;;; 2. Smoke test offscreen SDL2 (`test-gui-and-translation-smoke`):
;;;;    - Chama `mp-gui:run-gui-smoke-test`, que renderiza offscreen todas as 14
;;;;      camadas do minimapa, 3 níveis de zoom (8/16/32 px), painéis de
;;;;      Gráficos/Avaliação, consulta de zona e todos os 4 diálogos modais;
;;;;    - Chama `mp-util:run-translation-tool` por 3 quadros (`:max-frames 3`),
;;;;      confirmando que a tabela SDL2 do editor de traduções inicializa,
;;;;      desenha e encerra sem vazamentos ou erros de FFI.

(in-package #:micropolis-cl.tests)

;; Valida carga, edição UTF-8, gravação dos 4 `.properties' e recarga do `strings-model'.
(deftest test-translation-tool-model ()
  (let* ((tmp-dir (merge-pathnames "micropolis-cl-trans-test/" (uiop:temporary-directory)))
         (model (mp-util:make-strings-model :working-dir tmp-dir)))
    (unwind-protect
         (progn
           (check (> (length (mp-util:strings-model-rows model)) 200)
                  "StringsModel loads all keys from the 4 base bundles")
           (mp-util:strings-model-add-locale model "pt")
           (let ((orig (mp-util:strings-model-get-value model 0 nil)))
             (check (stringp orig) "Base C column readable"))
           (mp-util:strings-model-set-value model 0 "pt" "Teste Lisp Ação")
           (check (string= (mp-util:strings-model-get-value model 0 "pt") "Teste Lisp Ação"))
           (let ((saved (mp-util:strings-model-save model)))
             (check (= saved 4) "Saves all 4 .properties bundle files for dirty locale"))
           ;; Recarrega em uma nova instância limpa e valida o valor Unicode persistido
           (let ((m2 (mp-util:make-strings-model :working-dir tmp-dir)))
             (mp-util:strings-model-add-locale m2 "pt")
             (check (string= (mp-util:strings-model-get-value m2 0 "pt") "Teste Lisp Ação")
                    "Persisted translation reloads cleanly")))
      ;; Remove o diretório temporário de teste ao final (mesmo em caso de erro)
      (uiop:delete-directory-tree tmp-dir :validate t :if-does-not-exist :ignore))))

;; Exercita o smoke test offscreen da GUI SDL2 e 3 quadros da interface SDL2 do TranslationTool.
(deftest test-gui-and-translation-smoke ()
  ;; Exercita todas as 14 camadas, 3 níveis de zoom, painéis, 4 modais e a UI do TranslationTool
  (check (mp-gui:run-gui-smoke-test) "Main SDL2 GUI renders all overlays, zooms, panels, and modals")
  (check (mp-util:run-translation-tool :initial-locale "pt" :max-frames 3)
         "SDL2 TranslationTool renders cleanly"))
