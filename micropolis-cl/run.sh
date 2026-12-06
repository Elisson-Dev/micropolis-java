#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [[ "${1:-}" == "--translate" ]]; then
    exec sbcl --noinform --non-interactive \
        --eval '(require :asdf)' \
        --eval "(push (truename \"$SCRIPT_DIR/\") asdf:*central-registry*)" \
        --eval '(let ((*standard-output* (make-broadcast-stream))) (asdf:load-system :micropolis-cl))' \
        --eval '(mp-util:run-translation-tool)'
elif [[ "${1:-}" == "--test" ]]; then
    exec env SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy sbcl --noinform --non-interactive \
        --eval '(require :asdf)' \
        --eval "(push (truename \"$SCRIPT_DIR/\") asdf:*central-registry*)" \
        --eval '(unless (asdf:test-system :micropolis-cl/tests) (uiop:quit 1))'
elif [[ "${1:-}" == "--build-tiles" ]]; then
    exec env SDL_VIDEODRIVER=dummy sbcl --noinform --non-interactive \
        --eval '(require :asdf)' \
        --eval "(push (truename \"$SCRIPT_DIR/\") asdf:*central-registry*)" \
        --eval '(asdf:load-system :micropolis-cl/assets)' \
        --eval '(mp-assets:build-all-tile-atlases)'
else
    exec sbcl --noinform --non-interactive \
        --eval '(require :asdf)' \
        --eval "(push (truename \"$SCRIPT_DIR/\") asdf:*central-registry*)" \
        --eval '(let ((*standard-output* (make-broadcast-stream))) (asdf:load-system :micropolis-cl))' \
        --eval '(mp-gui:run-micropolis)'
fi
