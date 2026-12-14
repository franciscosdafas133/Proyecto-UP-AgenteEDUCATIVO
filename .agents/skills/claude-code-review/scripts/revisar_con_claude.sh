#!/usr/bin/env bash
set -euo pipefail

MODEL="${CLAUDE_REVIEW_MODEL:-claude-opus-5-5}"
EFFORT="${CLAUDE_REVIEW_EFFORT:-high}"
BASE_REF="HEAD"
OBJETIVO=""
ARCHIVOS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --modelo|--model)
      MODEL="$2"; shift 2 ;;
    --esfuerzo|--effort)
      EFFORT="$2"; shift 2 ;;
    --base)
      BASE_REF="$2"; shift 2 ;;
    --objetivo|--goal)
      OBJETIVO="$2"; shift 2 ;;
    --archivos|--files)
      ARCHIVOS="$2"; shift 2 ;;
    -h|--help)
      cat <<'EOF'
Uso: revisar_con_claude.sh [opciones]
  --objetivo "<texto>"     Descripción del cambio a revisar
  --base <ref>             Referencia git contra la cual sacar diff (default: HEAD)
  --archivos "<rutas>"     Lista de archivos separados por espacio para limitar el diff
  --modelo <id>            Modelo de Claude CLI (default: claude-opus-5-5 o $CLAUDE_REVIEW_MODEL)
  --esfuerzo <nivel>       Nivel de esfuerzo (default: high o $CLAUDE_REVIEW_EFFORT)
EOF
      exit 0 ;;
    *)
      echo "Opción no reconocida: $1" >&2
      exit 2 ;;
  esac
done

export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
CLAUDE_BIN="$(command -v claude || true)"
if [[ -z "$CLAUDE_BIN" ]]; then
  echo "ERROR: No se encontró el binario 'claude' en PATH ni en ~/.local/bin." >&2
  exit 127
fi

TMP_PAYLOAD="$(mktemp)"
trap 'rm -f "$TMP_PAYLOAD"' EXIT

{
  echo "Eres un revisor senior de código. Revisa estrictamente los cambios propuestos en este repositorio."
  echo "Responde en español con este formato exacto:"
  echo "1. Primera línea: VEREDICTO: APROBADO  o  VEREDICTO: CAMBIOS_REQUERIDOS"
  echo "2. Resumen breve (2-3 líneas)."
  echo "3. Hallazgos ordenados por severidad (P0 crítico, P1 importante, P2 mejora), cada uno con archivo:línea, problema concreto y corrección sugerida."
  echo "4. Si no hay hallazgos P0 ni P1, el veredicto debe ser APROBADO."
  echo
  if [[ -n "$OBJETIVO" ]]; then
    echo "=== OBJETIVO DEL CAMBIO ==="
    echo "$OBJETIVO"
    echo
  fi
  echo "=== ESTADO GIT ==="
  git status -sb
  echo
  echo "=== DIFF ($BASE_REF) ==="
  if [[ -n "$ARCHIVOS" ]]; then
    # shellcheck disable=SC2086
    git diff "$BASE_REF" -- $ARCHIVOS
    echo
    for f in $ARCHIVOS; do
      if [[ -f "$f" ]] && ! git ls-files --error-unmatch "$f" >/dev/null 2>&1; then
        echo "=== ARCHIVO NUEVO: $f ==="
        cat "$f"
        echo
      fi
    done
  else
    git diff "$BASE_REF"
  fi
  echo
  UNTRACKED="$(git ls-files --others --exclude-standard)"
  if [[ -n "$UNTRACKED" ]]; then
    echo "=== ARCHIVOS NUEVOS SIN RASTREAR (resumen) ==="
    echo "$UNTRACKED"
  fi
} > "$TMP_PAYLOAD"

CMD=("$CLAUDE_BIN" -p --model "$MODEL")
HELP_OUT="$("$CLAUDE_BIN" --help 2>&1 || true)"
if grep -q -- "--effort" <<<"$HELP_OUT"; then
  CMD+=(--effort "$EFFORT")
fi
if grep -q -- "--permission-mode" <<<"$HELP_OUT"; then
  CMD+=(--permission-mode plan)
fi

echo "Ejecutando revisión con Claude ($MODEL, effort=$EFFORT)..." >&2
if ! "${CMD[@]}" < "$TMP_PAYLOAD"; then
  echo >&2
  echo "ERROR: Falló la ejecución de Claude CLI con modelo '$MODEL'." >&2
  echo "Sugerencia: verifica los modelos disponibles en tu CLI o prueba con --modelo opus." >&2
  exit 1
fi
