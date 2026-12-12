#!/usr/bin/env bash
set -euo pipefail

CODEMIRROR_VERSION=6.0.2
VIEW_VERSION=6.44.2
PYTHON_VERSION=6.2.1
ESBUILD_VERSION=0.28.2

root="$(cd "$(dirname "$0")/../.." && pwd)"
vendor="$root/plugins/builtin/code-exercise/frame/vendor"
work="${CODEMIRROR_BUILD_DIR:-$root/.cache/codemirror-build}"
rm -rf "$work"
mkdir -p "$work" "$vendor"
trap 'rm -rf "$work"' EXIT

cat > "$work/package.json" <<'JSON'
{"name": "codemirror-bundle", "private": true, "type": "module"}
JSON
cat > "$work/entry.js" <<'JS'
export { basicSetup, EditorView } from "codemirror";
export { python } from "@codemirror/lang-python";
JS

(cd "$work" && npm install --save-exact --ignore-scripts --no-audit --no-fund \
  "codemirror@$CODEMIRROR_VERSION" "@codemirror/view@$VIEW_VERSION" \
  "@codemirror/lang-python@$PYTHON_VERSION" "esbuild@$ESBUILD_VERSION")

(cd "$work" && ./node_modules/.bin/esbuild entry.js --bundle --minify --format=esm --target=es2022 \
  --legal-comments=none --outfile="$vendor/codemirror.bundle.js")

{
  for license in $(cd "$work" && find node_modules -maxdepth 3 -name LICENSE -path '*node_modules/*' \
    ! -path '*/esbuild/*' ! -path '*/@esbuild/*' | sort); do
    package=$(dirname "${license#node_modules/}")
    echo "=== $package ==="
    cat "$work/$license"
    echo
  done
} > "$vendor/LICENSE-codemirror.txt"

{
  echo "codemirror $CODEMIRROR_VERSION"
  echo "@codemirror/view $VIEW_VERSION"
  echo "@codemirror/lang-python $PYTHON_VERSION"
  echo "esbuild $ESBUILD_VERSION"
  echo "sha256 $(sha256sum "$vendor/codemirror.bundle.js" | cut -d' ' -f1)"
} > "$vendor/BUNDLE.txt"
