#!/usr/bin/env bash
# linking.py solo cambia esas dos frases; NVEmbedV2.py identico
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ES="$ROOT/hipporag/src/hipporag"
ORIG="$ROOT/../codigo/hipporag/src/hipporag"
diff -q "$ES/embedding_model/NVEmbedV2.py" "$ORIG/embedding_model/NVEmbedV2.py"
grep -q "query_to_fact" "$ES/prompts/linking.py"
grep -q "query_to_passage" "$ES/prompts/linking.py"
grep -q "Dada una pregunta, recupera hechos en tripletes" "$ES/prompts/linking.py"
grep -q "Dada una pregunta, recupera documentos relevantes" "$ES/prompts/linking.py"
python3 "$ROOT/invariantes.py"
echo "OK — linking.py solo cambia frases; NVEmbedV2.py identico"
