;;;; Offscreen GUI smoke test + TranslationTool model & UI verification.

(in-package #:micropolis-cl.tests)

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
           ;; Reload in a fresh model and verify persisted Unicode value
           (let ((m2 (mp-util:make-strings-model :working-dir tmp-dir)))
             (mp-util:strings-model-add-locale m2 "pt")
             (check (string= (mp-util:strings-model-get-value m2 0 "pt") "Teste Lisp Ação")
                    "Persisted translation reloads cleanly")))
      (uiop:delete-directory-tree tmp-dir :validate t :if-does-not-exist :ignore))))

(deftest test-gui-and-translation-smoke ()
  ;; Exercises all 14 overlays, 3 zoom levels, panels, all 4 modals, and TranslationTool UI
  (check (mp-gui:run-gui-smoke-test) "Main SDL2 GUI renders all overlays, zooms, panels, and modals")
  (check (mp-util:run-translation-tool :initial-locale "pt" :max-frames 3)
         "SDL2 TranslationTool renders cleanly"))
