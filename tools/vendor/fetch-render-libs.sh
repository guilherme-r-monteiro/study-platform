#!/usr/bin/env bash
set -euo pipefail

REGISTRY=https://registry.npmjs.org
vendor="$(cd "$(dirname "$0")/../.." && pwd)/organon/web/static/vendor"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

fetch() {
  local name=$1 version=$2 target=$3 metadata url integrity actual
  metadata=$(curl -fsSL "$REGISTRY/$name/$version")
  url=$(jq -er .dist.tarball <<<"$metadata")
  integrity=$(jq -er .dist.integrity <<<"$metadata")
  mkdir -p "$work/$target"
  curl -fsSL "$url" -o "$work/$target.tgz"
  actual="sha512-$(openssl dgst -sha512 -binary "$work/$target.tgz" | openssl base64 -A)"
  if [ "$actual" != "$integrity" ]; then
    echo "integrity mismatch for $name@$version" >&2
    exit 1
  fi
  tar -xzf "$work/$target.tgz" -C "$work/$target"
}

copy() {
  local from=$1 to=$2
  mkdir -p "$(dirname "$vendor/$to")"
  cp "$work/$from" "$vendor/$to"
}

fetch markdown-it 15.0.3 markdown-it
fetch katex 0.19.1 katex
fetch @highlightjs/cdn-assets 11.12.0 highlight

copy markdown-it/package/dist/browser/markdown-it.umd.min.js markdown-it/markdown-it.min.js
copy markdown-it/package/LICENSE markdown-it/LICENSE

copy katex/package/dist/katex.min.js katex/katex.min.js
copy katex/package/dist/katex.min.css katex/katex.min.css
copy katex/package/dist/contrib/auto-render.min.js katex/contrib/auto-render.min.js
copy katex/package/LICENSE katex/LICENSE
for font in "$work"/katex/package/dist/fonts/*.woff2; do
  copy "katex/package/dist/fonts/$(basename "$font")" "katex/fonts/$(basename "$font")"
done

copy highlight/package/highlight.min.js highlight/highlight.min.js
copy highlight/package/styles/github.min.css highlight/styles/github.min.css
copy highlight/package/styles/github-dark.min.css highlight/styles/github-dark.min.css
copy highlight/package/LICENSE highlight/LICENSE
