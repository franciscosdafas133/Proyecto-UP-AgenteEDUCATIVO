#!/usr/bin/env bash
# invariantes.py en verde y src identico al original ingles salvo ORIGEN
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
diff -rq "$ROOT/hipporag/src" "$ROOT/../codigo/hipporag/src"
python3 "$ROOT/invariantes.py"
echo "OK — linea base: src identico e invariantes en verde"
