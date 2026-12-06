;;;; Tests for i18n bundles, ColorParser, and MakeTiles asset pipeline.

(in-package #:micropolis-cl.tests)

(deftest test-i18n-and-colors ()
  ;; Test all 5 languages load cleanly
  (dolist (lang '("en" "pt-BR" "de" "fr" "sv"))
    (mp-assets:load-language lang)
    (check (stringp (mp-assets:gui-str "menu.game")) (format nil "menu.game present for ~A" lang))
    (check (stringp (mp-assets:city-str "level.0")) (format nil "level.0 present for ~A" lang))
    (check (stringp (mp-assets:status-str "zone.0")) (format nil "zone.0 present for ~A" lang))
    (check (stringp (mp-assets:city-msg-str "NEED_ROADS")) (format nil "NEED_ROADS present for ~A" lang)))
  ;; Check PT-BR specific translation with Unicode escapes decoded
  (mp-assets:load-language "pt-BR")
  (check (string= (mp-assets:gui-str "menu.game") "Jogo"))
  (check (string= (mp-assets:gui-str "main.population_label") "População:"))
  ;; Date and funds formatting
  (mp-assets:load-language "en")
  (check (string= (mp-assets:format-funds 20000) "$20,000"))
  (check (string= (mp-assets:format-game-date 0) "Jan 1900"))
  (check (string= (mp-assets:format-game-date 48) "Jan 1901"))
  ;; ColorParser
  (multiple-value-bind (r g b a) (mp-assets:parse-color "#ff8000")
    (check (and (= r 255) (= g 128) (= b 0) (= a 255))))
  (multiple-value-bind (r g b a) (mp-assets:parse-color "rgba(10, 20, 30, 0.5)")
    (check (and (= r 10) (= g 20) (= b 30) (= a 128)))))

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
