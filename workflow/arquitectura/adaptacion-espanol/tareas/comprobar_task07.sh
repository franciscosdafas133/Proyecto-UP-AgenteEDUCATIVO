#!/usr/bin/env bash
# JSON espanol con marcadores intactos; rerank.py identico al original
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
ORIG="$ROOT/../codigo/hipporag/src/hipporag"
ES="$ROOT/hipporag/src/hipporag"
diff -q "$ES/rerank.py" "$ORIG/rerank.py"
python3 - << PY
import json
from pathlib import Path
p = Path("$ES/prompts/filter_es.json")
d = json.loads(p.read_text())
assert len(d["prog"]["demos"]) == 10
sys_txt = d["prog"]["system"]
assert "fact" in sys_txt or "hechos" in sys_txt.lower() or "Hechos" in sys_txt
# marcadores viven en rerank.py
r = Path("$ES/rerank.py").read_text()
for m in ["[[ ## question ## ]]", "[[ ## fact_before_filter ## ]]", "[[ ## fact_after_filter ## ]]", "[[ ## completed ## ]]"]:
    assert m in r, m
print("OK filter_es.json y marcadores")
PY
python3 "$ROOT/invariantes.py"
echo "OK — JSON espanol con marcadores intactos; rerank.py identico al original"
