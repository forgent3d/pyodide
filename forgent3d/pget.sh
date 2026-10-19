#!/usr/bin/env bash
# pget URL OUT [N]: N-way parallel ranged download. This machine's single connections run at
# ~100–400 KB/s; ranges in parallel add up. Falls back to one plain download when the server
# reports no length.
set -u
U=$1; OUT=$2; N=${3:-16}
T=$(curl -sIL "$U" | tr -d '\r' | awk 'tolower($1)=="content-length:"{v=$2} END{print v}')
if [ -z "$T" ] || [ "$T" -lt 2000000 ]; then
  exec curl -sfL --retry 8 -o "$OUT" "$U"
fi
W=$(mktemp -d); C=$(( (T + N - 1) / N ))
for i in $(seq 0 $((N-1))); do
  s=$((i*C)); e=$((s+C-1)); [ $e -ge $T ] && e=$((T-1)); f=$W/$(printf %03d $i)
  ( for try in 1 2 3 4 5 6 7 8; do curl -sfL --retry 5 --speed-limit 20000 --speed-time 15 -r $s-$e -o $f "$U" && [ "$(stat -c %s $f)" -eq $((e-s+1)) ] && exit 0; done; exit 1 ) &
done
wait
cat "$W"/* > "$OUT"; rm -r "$W"
[ "$(stat -c %s "$OUT")" -eq "$T" ]
