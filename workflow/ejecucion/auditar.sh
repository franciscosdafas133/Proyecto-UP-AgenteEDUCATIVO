#!/usr/bin/env bash
# Lanza la auditoría independiente con Claude Opus 5.5 desde la terminal, mediante la CLI de Claude Code.
# Uso:   bash workflow/ejecucion/auditar.sh <0|1|2|3|final>
# Salida: 0 = APROBADA o CONCLUIDO · 10 = APROBADA CON PENDIENTES HUMANOS
#         1 = RECHAZADA o NO CONCLUIDO · 2 = error de uso o del auditor · 3 = el auditor tocó archivos fuera de workflow/ejecucion/
set -euo pipefail

FASE="${1:-}"
case "$FASE" in
  0|1|2|3) PLANTILLA="auditor-fase.md" ;;
  final)   PLANTILLA="auditor-final.md" ;;
  *) echo "Uso: bash workflow/ejecucion/auditar.sh <0|1|2|3|final>" >&2; exit 2 ;;
esac

RAIZ="$(git rev-parse --show-toplevel)"
cd "$RAIZ"
DIR="workflow/ejecucion"
MODELO="${AUDITOR_MODELO:-claude-opus-5-5}"

command -v claude >/dev/null || { echo "No se encontró la CLI 'claude' en el PATH." >&2; exit 2; }

# Todo debe estar commiteado antes de auditar: así la auditoría corresponde a un commit exacto y es revertible.
if [ -n "$(git status --porcelain)" ]; then
  echo "Hay cambios sin commitear. Commitea todo antes de auditar:" >&2
  git status --short >&2
  exit 2
fi

COMMIT="$(git rev-parse --short HEAD)"
RAMA="$(git rev-parse --abbrev-ref HEAD)"
SELLO="$(date +%Y%m%d-%H%M%S)"
mkdir -p "$DIR/logs"
LOG="$DIR/logs/auditoria-F${FASE}-${SELLO}.log"

PROMPT="$(sed "s/{{FASE}}/${FASE}/g" "$DIR/prompts/$PLANTILLA")
---
Contexto de esta ejecución: rama ${RAMA}, commit ${COMMIT}, fecha $(date +%F).
Trabajas en modo no interactivo: nadie responderá preguntas. Si algo no se puede verificar, anótalo como NO VERIFICABLE AQUÍ y sigue."

PERMITIDAS=(
  "Read" "Grep" "Glob"
  "Edit(${DIR}/**)" "Write(${DIR}/**)"
  "Edit(/${DIR}/**)" "Write(/${DIR}/**)"
  "Edit(**/${DIR}/**)" "Write(**/${DIR}/**)"
  "Bash(git log *)" "Bash(git diff *)" "Bash(git show *)" "Bash(git status *)"
  "Bash(git ls-files *)" "Bash(git rev-parse *)" "Bash(git branch *)" "Bash(git tag *)"
  "Bash(npm ci *)" "Bash(npm run *)" "Bash(npm test *)" "Bash(npx tsc *)" "Bash(npx vitest *)"
  "Bash(npx eslint *)" "Bash(npx playwright *)"
  "Bash(python *)" "Bash(python3 *)" "Bash(py *)" "Bash(pytest *)"
  "Bash(docker build *)" "Bash(docker run *)" "Bash(docker images *)" "Bash(docker stop *)"
  "Bash(curl *)" "Bash(gh run *)" "Bash(gh pr view *)" "Bash(gh pr diff *)"
  "Bash(grep *)" "Bash(ls *)" "Bash(cat *)" "Bash(head *)" "Bash(tail *)" "Bash(wc *)"
  "Bash(sha256sum *)" "Bash(cd *)"
)
PROHIBIDAS=(
  "Bash(git commit *)" "Bash(git push *)" "Bash(git reset *)" "Bash(git checkout *)"
  "Bash(git merge *)" "Bash(git rebase *)" "Bash(git restore *)" "Bash(git clean *)"
  "Bash(gh pr merge *)" "Bash(npx supabase *)" "Bash(supabase *)" "Bash(psql *)"
)

echo "Auditando la fase ${FASE} con ${MODELO} (commit ${COMMIT}, rama ${RAMA})…"
echo "Registro: ${LOG}"

set +e
printf '%s' "$PROMPT" | claude -p \
  --model "$MODELO" \
  --effort high \
  --permission-mode dontAsk \
  --allowedTools "${PERMITIDAS[@]}" \
  --disallowedTools "${PROHIBIDAS[@]}" \
  --no-session-persistence \
  --output-format text > "$LOG" 2>&1
CODIGO=$?
set -e

if [ $CODIGO -ne 0 ]; then
  echo "La CLI de Claude terminó con el código ${CODIGO}. Revisa ${LOG}." >&2
  tail -20 "$LOG" >&2
  exit 2
fi

# El auditor solo puede escribir en workflow/ejecucion/.
FUERA="$(git status --porcelain | awk '{print $2}' | grep -v "^${DIR}/" || true)"
if [ -n "$FUERA" ]; then
  echo "El auditor modificó archivos fuera de ${DIR}/. No se aceptan:" >&2
  echo "$FUERA" >&2
  exit 3
fi

DICTAMEN="$(grep -E '^DICTAMEN:' "$LOG" | tail -1 | sed 's/^DICTAMEN:[[:space:]]*//')"
ARCHIVO="$(grep -E '^ARCHIVO:' "$LOG" | tail -1 | sed 's/^ARCHIVO:[[:space:]]*//')"

if [ -z "$DICTAMEN" ] || [ -z "$ARCHIVO" ] || [ ! -f "$ARCHIVO" ]; then
  echo "El auditor no dejó un dictamen válido (faltan las líneas DICTAMEN/ARCHIVO o el archivo no existe). Revisa ${LOG}." >&2
  exit 2
fi

echo "DICTAMEN: ${DICTAMEN}"
echo "ARCHIVO: ${ARCHIVO}"
echo "COMMIT AUDITADO: ${COMMIT}"

case "$DICTAMEN" in
  "APROBADA"|"CONCLUIDO") exit 0 ;;
  "APROBADA CON PENDIENTES HUMANOS") exit 10 ;;
  "RECHAZADA"|"NO CONCLUIDO") exit 1 ;;
  *) echo "Dictamen no reconocido: ${DICTAMEN}" >&2; exit 2 ;;
esac
