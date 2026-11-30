#!/usr/bin/env bash
# no-rotura.md y diff solo en archivos permitidos; grafo, PPR y parser intactos
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ES="$ROOT/hipporag/src/hipporag"
ORIG="$ROOT/../codigo/hipporag/src/hipporag"
test -f "$ROOT/no-rotura.md"
diff -q "$ES/information_extraction/openie_openai.py" "$ORIG/information_extraction/openie_openai.py"
diff -q "$ES/rerank.py" "$ORIG/rerank.py"
diff -q "$ES/embedding_model/NVEmbedV2.py" "$ORIG/embedding_model/NVEmbedV2.py"
diff -q "$ES/utils/misc_utils.py" "$ORIG/utils/misc_utils.py"
grep -q "directed=False" "$ES/HippoRAG.py"
grep -q "AD-1 y AD-3 no se aplicaron\|No se aplicaron" "$ROOT/no-rotura.md"
python3 "$ROOT/invariantes.py"
echo "OK — no-rotura: grafo, PPR y parser intactos"
