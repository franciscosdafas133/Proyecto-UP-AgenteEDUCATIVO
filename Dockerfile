# Pluma Académica. El contexto de build es la raíz del repositorio.
# Etapas: dependencias y build de Next, y una imagen final sin herramientas de build.
# La imagen de etiquetado está en Dockerfile.etiquetar.

FROM node:22-trixie-slim AS node-deps
WORKDIR /src/chat-ia
COPY chat-ia/package.json chat-ia/package-lock.json ./
RUN npm ci

FROM node-deps AS node-build
COPY chat-ia/ ./
ARG NEXT_PUBLIC_SUPABASE_URL=https://ejemplo.supabase.co
ARG NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=clave-publica
ENV NEXT_PUBLIC_SUPABASE_URL=$NEXT_PUBLIC_SUPABASE_URL \
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=$NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY \
    NEXT_TELEMETRY_DISABLED=1
RUN npm run build

FROM node:22-trixie-slim AS runtime
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY requirements-servidor.txt /tmp/requirements-servidor.txt
RUN pip3 install --no-cache-dir --break-system-packages --require-hashes -r /tmp/requirements-servidor.txt \
 && rm /tmp/requirements-servidor.txt

WORKDIR /app
COPY --from=node-build /src/chat-ia/.next/standalone ./
COPY --from=node-build /src/chat-ia/.next/static ./.next/static
# INDICE_VERSION=2026-12-02. El chat usa DPR (D1). La carpeta completa: el tutor importa
# config.py y pedagogia.py, además del índice. embeddings.json no está en git: si falta,
# se descarga de PLUMA_INDICE_URL y se verifica contra el manifiesto.
COPY workflow/arquitectura/material/ /opt/pluma/
COPY chat-ia/lib/curso.json /opt/pluma/curso.json
# Reglas de intención (quiz, foto, práctica guiada): las mismas que usa el navegador.
COPY chat-ia/lib/intencion.json /opt/pluma/intencion.json
ARG PLUMA_INDICE_URL=""
RUN PLUMA_INDICE_URL="$PLUMA_INDICE_URL" python3 /opt/pluma/descargar_indice.py --destino /opt/pluma/extraido \
 && chown -R node:node /opt/pluma /app

ENV NODE_ENV=production \
    PORT=10000 \
    HOSTNAME=0.0.0.0 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PLUMA_SERVIDOR=1 \
    PLUMA_SCRIPT=/opt/pluma/responder_pluma.py \
    PLUMA_SERVIDOR_SCRIPT=/opt/pluma/servidor_pluma.py
EXPOSE 10000
USER node
CMD ["node", "server.js"]
