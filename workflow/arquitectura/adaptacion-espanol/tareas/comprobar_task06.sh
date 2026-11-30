#!/usr/bin/env bash
# Comprueba TASK-06: ner.py y triple_extraction.py en español; claves intactas.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NER="$ROOT/hipporag/src/hipporag/prompts/templates/ner.py"
TRIPLE="$ROOT/hipporag/src/hipporag/prompts/templates/triple_extraction.py"
grep -q 'named_entities' "$NER"
grep -q '${passage}' "$NER"
grep -q 'Tu tarea es extraer entidades nombradas' "$NER"
grep -q 'from .ner import one_shot_ner_paragraph' "$TRIPLE"
grep -q '{passage}' "$TRIPLE"
grep -q '{named_entity_json}' "$TRIPLE"
grep -q 'Tu tarea es construir un grafo RDF' "$TRIPLE"
python3 "$ROOT/invariantes.py"
echo "OK — ner.py y triple_extraction.py en español; claves y huecos intactos; invariantes en verde"
