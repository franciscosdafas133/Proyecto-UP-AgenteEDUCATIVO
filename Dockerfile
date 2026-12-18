# EDÜKA. El contexto de build es la raíz del repositorio.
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
# El standalone no trae public/. Sin esta copia, /logo-up.png responde 404.
COPY --from=node-build /src/chat-ia/public ./public
# INDICE_VERSION=2026-12-18-openai (text-embedding-3-large). El chat usa DPR (D1). La carpeta completa: el tutor importa
# config.py y pedagogia.py, además del índice. embeddings.json no está en git: si falta,
# se descarga durante este RUN y se verifica contra el manifiesto (SHA-256 y tamaño).
# La URL firmada no es un ARG: Render la monta como secret file y BuildKit no la
# guarda en la imagen. El id es el nombre del archivo (pluma_indice_url). Sin dst,
# el archivo está en /run/secrets/pluma_indice_url solo mientras corre este RUN.
# https://render.com/docs/docker-secrets
COPY workflow/arquitectura/material/ /opt/pluma/
COPY chat-ia/lib/curso.json /opt/pluma/curso.json
# Reglas de intención (quiz, foto, práctica guiada): las mismas que usa el navegador.
COPY chat-ia/lib/intencion.json /opt/pluma/intencion.json
RUN --mount=type=secret,id=pluma_indice_url,required=true \
    PLUMA_INDICE_URL="$(cat /run/secrets/pluma_indice_url)" \
    python3 /opt/pluma/descargar_indice.py --destino /opt/pluma/extraido \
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
