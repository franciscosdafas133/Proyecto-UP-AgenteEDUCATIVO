#!/usr/bin/env bash
# Plantilla, etiquetas de HippoRAG.py y split usan la misma palabra; qa_top_k sigue en 5
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ES="$ROOT/hipporag/src/hipporag"
test -f "$ES/prompts/templates/rag_qa_curso.py"
grep -q "Respuesta:" "$ES/prompts/templates/rag_qa_curso.py"
grep -q "split('Respuesta:')" "$ES/HippoRAG.py"
grep -q "Título:" "$ES/HippoRAG.py"
grep -q "Pregunta:" "$ES/HippoRAG.py"
grep -q "Pensamiento:" "$ES/HippoRAG.py"
# no debe quedar Answer: en el split de qa
! grep -n "split('Answer:')" "$ES/HippoRAG.py" | grep -q .
grep -q "default=5" "$ES/utils/config_utils.py"
grep -A2 "qa_top_k" "$ES/utils/config_utils.py" | grep -q "default=5"
python3 "$ROOT/invariantes.py"
echo "OK — plantilla y split usan Respuesta:; qa_top_k=5"
