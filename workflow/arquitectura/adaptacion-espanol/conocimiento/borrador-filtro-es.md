# Borrador — Filtro DSPy en español

Fuente de la forma: `best_dspy_prompt` en `hipporag/src/hipporag/prompts/filter_default_prompt.py`.  
Archivo generado: `hipporag/src/hipporag/prompts/filter_es.json`.

## Qué contiene el JSON

```text
{ "prog": { "system": "...", "demos": [ { question, fact_before_filter, fact_after_filter }, ... ] } }
```

- **system.** Orden en español: como máximo 4 hechos de la lista, no inventar, `{"fact": []}` si ninguno sirve. Conserva los marcadores `[[ ## question ## ]]`, `[[ ## fact_before_filter ## ]]`, `[[ ## fact_after_filter ## ]]` y `[[ ## completed ## ]]`, y la clave `fact`.
- **demos.** Los 10 ejemplos enteros (pregunta + hechos de entrada + hechos de salida) traducidos al español. Cada `fact_*` es un string JSON con `"fact": [[sujeto, predicado, objeto], ...]`.

## Qué no se toca

`rerank.py` no se edita. Los templates de entrada/salida y el parser siguen usando esos marcadores en inglés. Solo cambia el texto del `system` y de los demos vía archivo externo.

## Cómo apuntar `rerank_dspy_file_path`

`DSPyFilter` en `rerank.py` hace:

1. Lee `hipporag.global_config.rerank_dspy_file_path`.
2. Si no es `None`, carga ese JSON con `json.load` y toma `prog.system` y `prog.demos`.
3. Si es `None`, usa el default inglés (`best_dspy_prompt`).

Para activar el filtro en español, pasar la ruta absoluta (o resoluble) a `filter_es.json` en la config, por ejemplo:

```python
from pathlib import Path

rerank_dspy_file_path = str(
    Path("src/hipporag/prompts/filter_es.json").resolve()
)
```

o, desde `BaseConfig` / `main.py`, el mismo patrón que ya usa el repo con `filter_llama3.3-70B-Instruct.json`:

```python
rerank_dspy_file_path=str(
    PROJECT_ROOT / "src" / "hipporag" / "prompts" / "filter_es.json"
)
```

No hace falta reescribir `rerank.py`: basta con que `rerank_dspy_file_path` apunte a este archivo.
