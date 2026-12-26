#!/usr/bin/env bash
# Aplica las migraciones desde cero sobre un Postgres vacío y corre supabase/tests/*.sql.
# La conexión sale de las variables PG* (PGHOST, PGPORT, PGUSER, PGDATABASE).
# Uso: supabase/ci/probar_base.sh   (desde la raíz del repositorio)
set -euo pipefail
cd "$(dirname "$0")/../.."
P() { psql -X -q -v ON_ERROR_STOP=1 "$@"; }

P -f supabase/ci/stubs_supabase.sql
# El rol con el que la API de Supabase entra a la base: ahí se guarda su configuración.
P -c "create role authenticator noinherit login; grant anon, authenticated, service_role to authenticator;"
for f in supabase/migrations/*.sql; do
  echo "migración: $f"
  P -f "$f"
done
fallos=0
for f in supabase/tests/*.sql; do
  if P -f "$f" >/dev/null; then
    echo "ok: $f"
  else
    echo "FALLA: $f"
    fallos=$((fallos + 1))
  fi
done
[ "$fallos" -eq 0 ] || { echo "$fallos prueba(s) SQL fallaron"; exit 1; }
