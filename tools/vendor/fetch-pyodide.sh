#!/usr/bin/env bash
set -euo pipefail

VERSION=314.0.8
REGISTRY=https://registry.npmjs.org
LICENSE_URL=https://raw.githubusercontent.com/pyodide/pyodide/$VERSION/LICENSE
LICENSE_SHA256=1f256ecad192880510e84ad60474eab7589218784b9a50bc7ceee34c2b91f1d5
FILES=(pyodide.mjs pyodide.asm.mjs pyodide.asm.wasm python_stdlib.zip pyodide-lock.json)

root="$(cd "$(dirname "$0")/../.." && pwd)"
hashes="$root/tools/vendor/pyodide-$VERSION.sha256"
plugin="$root/plugins/builtin/python-wasm"
target="$plugin/frame/pyodide"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

metadata=$(curl -fsSL "$REGISTRY/pyodide/$VERSION")
url=$(jq -er .dist.tarball <<<"$metadata")
integrity=$(jq -er .dist.integrity <<<"$metadata")
curl -fsSL "$url" -o "$work/pyodide.tgz"
actual="sha512-$(openssl dgst -sha512 -binary "$work/pyodide.tgz" | openssl base64 -A)"
if [ "$actual" != "$integrity" ]; then
  echo "integrity mismatch for pyodide@$VERSION" >&2
  exit 1
fi
tar -xzf "$work/pyodide.tgz" -C "$work"
(cd "$work/package" && sha256sum --strict -c "$hashes")

curl -fsSL "$LICENSE_URL" -o "$work/LICENSE"
echo "$LICENSE_SHA256  $work/LICENSE" | sha256sum --strict -c -

mkdir -p "$target"
for file in "${FILES[@]}"; do
  cp "$work/package/$file" "$target/$file"
done
cp "$work/LICENSE" "$plugin/LICENSE-pyodide.txt"
