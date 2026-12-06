;;;; Tests for i18n bundles, ColorParser, and MakeTiles asset pipeline.
;;;;
;;;; ==========================================================================
;;;; GUIA DIDÁTICO DO MÓDULO (PT-BR)
;;;; ==========================================================================
;;;; Este arquivo valida a camada de recursos e internacionalização
;;;; (`micropolis-cl.assets`, apelidado `mp-assets`) em conjunto com o
;;;; carregamento de imagens PNG via `mp-sdl2`:
;;;;
;;;; 1. Internacionalização em 5 idiomas, formatação e cores (`test-i18n-and-colors`):
;;;;    - Carrega todos os 5 idiomas suportados (`"en"`, `"pt-BR"`, `"de"`,
;;;;      `"fr"`, `"sv"`) e confirma chaves válidas nos 4 bundles (`gui-str`,
;;;;      `city-str`, `status-str` e `city-msg-str`);
;;;;    - Verifica tradução PT-BR com decodificação de escapes Unicode `\uXXXX`
;;;;      (`"População:"`);
;;;;    - Valida formatação de fundos (`"$20,000"`) e datas do jogo (`"Jan 1900"`,
;;;;      `"Jan 1901"` após 48 ticks mensais);
;;;;    - Valida `parse-color` para formatos `#rrggbb` e `rgba(...)`, usando
;;;;      `multiple-value-bind` para receber os 4 componentes `(r g b a)`
;;;;      retornados como múltiplos valores em Common Lisp.
;;;;
;;;; 2. Pipeline `MakeTiles` e atlas `tiles.png` (`test-make-tiles-pipeline`):
;;;;    Invoca `ensure-tile-atlases-built` e carrega com `mp-sdl2:img-load` os
;;;;    4 atlas verticais de 960 tiles (`sm/tiles.png` 3×2880, `8x8/tiles.png`
;;;;    8×7680, `16x16/tiles.png` 16×15360 e `32x32/tiles.png` 32×30720),
;;;;    checando suas dimensões exatas e liberando cada `SDL_Surface` nativa.

(in-package #:micropolis-cl.tests)

;; Valida carga dos 5 idiomas nos 4 bundles, decodificação UTF-8/Unicode, datas/moeda e ColorParser.
(deftest test-i18n-and-colors ()
  ;; Verifica se todos os 5 idiomas carregam sem falhas nos 4 bundles de strings
  (dolist (lang '("en" "pt-BR" "de" "fr" "sv"))
    (mp-assets:load-language lang)
    (check (stringp (mp-assets:gui-str "menu.game")) (format nil "menu.game present for ~A" lang))
    (check (stringp (mp-assets:city-str "level.0")) (format nil "level.0 present for ~A" lang))
    (check (stringp (mp-assets:status-str "zone.0")) (format nil "zone.0 present for ~A" lang))
    (check (stringp (mp-assets:city-msg-str "NEED_ROADS")) (format nil "NEED_ROADS present for ~A" lang)))
  ;; Valida tradução PT-BR específica com escapes Unicode `\uXXXX` decodificados
  (mp-assets:load-language "pt-BR")
  (check (string= (mp-assets:gui-str "menu.game") "Jogo"))
  (check (string= (mp-assets:gui-str "main.population_label") "População:"))
  ;; Valida formatação monetária e conversão de `city-time` em mês/ano
  (mp-assets:load-language "en")
  (check (string= (mp-assets:format-funds 20000) "$20,000"))
  (check (string= (mp-assets:format-game-date 0) "Jan 1900"))
  (check (string= (mp-assets:format-game-date 48) "Jan 1901"))
  ;; Valida o parser de cores (`#rrggbb` e `rgba(...)`) recebendo 4 valores via `multiple-value-bind`
  (multiple-value-bind (r g b a) (mp-assets:parse-color "#ff8000")
    (check (and (= r 255) (= g 128) (= b 0) (= a 255))))
  (multiple-value-bind (r g b a) (mp-assets:parse-color "rgba(10, 20, 30, 0.5)")
    (check (and (= r 10) (= g 20) (= b 30) (= a 128)))))

;; Valida geração/carregamento e dimensões exatas (960 tiles verticais) dos 4 atlas `tiles.png`.
(deftest test-make-tiles-pipeline ()
  (let ((dir (mp-assets:ensure-tile-atlases-built)))
    (dolist (spec '(("sm/tiles.png" 3 2880)
                    ("8x8/tiles.png" 8 7680)
                    ("16x16/tiles.png" 16 15360)
                    ("32x32/tiles.png" 32 30720)))
      (let* ((path (merge-pathnames (first spec) dir))
             (surf (mp-sdl2:img-load path)))
        (check (not (null surf)) (format nil "Loaded generated atlas ~A" (first spec)))
        (when surf
          (check (= (mp-sdl2:sdl-surface-width surf) (second spec)))
          (check (= (mp-sdl2:sdl-surface-height surf) (third spec)))
          (mp-sdl2:sdl-free-surface surf))))))
