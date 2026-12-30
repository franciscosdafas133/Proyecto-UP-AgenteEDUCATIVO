#!/usr/bin/env bash
# T7 de documentacion/ia-decide: la app de siempre en localhost, con el flujo agente (la IA decide).
# Uso: scripts/agente-local.sh [puerto]   (por defecto 3001)
# Las claves salen de chat-ia/.env.local, como en desarrollo. Para comparar con el flujo actual:
#   PLUMA_FLUJO=nuevo scripts/agente-local.sh 3002
set -euo pipefail
cd "$(dirname "$0")/../chat-ia"
export PLUMA_FLUJO="${PLUMA_FLUJO:-agente}"
export PLUMA_SERVIDOR=1
# Versión nueva (tutor/): guarda cada turno en un archivo local para verlo con `python3 -m tutor.traza`.
if [ "$PLUMA_FLUJO" = tutor ]; then export TUTOR_TRAZA="${TUTOR_TRAZA:-1}"; fi
echo "Flujo: $PLUMA_FLUJO · http://localhost:${1:-3001}"
exec npx next dev -p "${1:-3001}"
