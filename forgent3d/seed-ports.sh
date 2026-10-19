#!/usr/bin/env bash
# seed-ports.sh <emscripten cache dir>: put the ports the build links (-sUSE_ZLIB, -sUSE_BZIP2) into the
# cache the way emscripten's fetch_port_artifact leaves them (unpacked + .emscripten_url), fetched with
# pget.sh and checked against the port's sha512 — emscripten's own single-connection urlopen hangs here.
set -eu
C=$1; here=$(dirname "$(readlink -f "$0")")
E=/home/pyodide/emsdk/emsdk/upstream/emscripten/tools/ports
mkdir -p "$C/ports"
for port in zlib bzip2; do
  read -r url hash < <(python3 -I - "$E/$port.py" <<'PY'
import re, sys
src = open(sys.argv[1]).read()
version = re.search(r"^VERSION = '([^']+)'", src, re.M).group(1)
url = re.search(r"fetch_project\('[^']+', f'([^']+)'", src).group(1).replace("{VERSION}", version)
print(url, re.search(r"^HASH = '([0-9a-f]+)'", src, re.M).group(1))
PY
)
  ext=${url##*/}; ext=${ext#*.}
  dir="$C/ports/$port"
  if [ -f "$dir/.emscripten_url" ] && [ "$(cat "$dir/.emscripten_url")" = "$url" ]; then echo "$port: up to date"; continue; fi
  "$here/pget.sh" "$url" "$C/ports/$port.$ext" 4
  [ "$(sha512sum "$C/ports/$port.$ext" | cut -d' ' -f1)" = "$hash" ] || { echo "$port: sha512 mismatch" >&2; exit 1; }
  rm -rf "$dir"; mkdir -p "$dir"
  python3 -I -c "import shutil,sys; shutil.unpack_archive(sys.argv[1], sys.argv[2])" "$C/ports/$port.$ext" "$dir"
  echo "$url" > "$dir/.emscripten_url"
  echo "$port: seeded from $url"
done
