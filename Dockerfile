# EDÜKA. El contexto de build es la raíz del repositorio.
# Etapas: dependencias y build de Next, dependencias de Python en un venv, y una imagen
# final sin herramientas de build (ni npm ci ni pip: pip solo existe en la etapa python-deps).
# Las imágenes base van fijadas por digest; Dependabot (docker) propone el digest nuevo.
# La imagen de etiquetado está en Dockerfile.etiquetar.

FROM node:22-trixie-slim@sha256:45721e27b64d8e502e2f73c1662ecc4ec1e21da6c750402cbff7b508b4e42298 AS node-deps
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

# Dependencias de Python en /opt/venv. Misma imagen base que runtime, así el python3 del
# venv (un enlace a /usr/bin/python3) es el mismo en las dos etapas. Al final se quita pip
# del venv: la imagen final no puede instalar paquetes.
FROM node:22-trixie-slim@sha256:45721e27b64d8e502e2f73c1662ecc4ec1e21da6c750402cbff7b508b4e42298 AS python-deps
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-venv ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY requirements-servidor.txt /tmp/requirements-servidor.txt
RUN python3 -m venv /opt/venv \
 && /opt/venv/bin/python -m pip install --no-cache-dir --require-hashes -r /tmp/requirements-servidor.txt \
 && /opt/venv/bin/python -m pip uninstall -y pip \
 && rm /tmp/requirements-servidor.txt

FROM node:22-trixie-slim@sha256:45721e27b64d8e502e2f73c1662ecc4ec1e21da6c750402cbff7b508b4e42298 AS runtime-base
# La imagen final solo corre «node server.js»: sin npm, npx ni corepack. El npm de la imagen base
# trae cross-spawn 7.0.6 (CVE-2026-137199), que Trivy marca como crítico.
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && rm -rf /usr/local/lib/node_modules/npm /usr/local/lib/node_modules/corepack \
      /usr/local/bin/npm /usr/local/bin/npx /usr/local/bin/corepack
COPY --from=python-deps /opt/venv /opt/venv
# El chat lanza "python3": con el venv primero en PATH (y PLUMA_PYTHON explícito) usa el venv.
ENV PATH=/opt/venv/bin:$PATH \
    PLUMA_PYTHON=/opt/venv/bin/python3

WORKDIR /app
COPY --from=node-build /src/chat-ia/.next/standalone ./
COPY --from=node-build /src/chat-ia/.next/static ./.next/static
# El standalone no trae public/. Sin esta copia, /logo-up.png responde 404.
COPY --from=node-build /src/chat-ia/public ./public

# runtime-base tiene todo lo instalable (paquetes del sistema, venv, Next) y no necesita el
# secreto del índice; el CI construye esta etapa para escanearla con Trivy (T33).
FROM runtime-base AS runtime
# INDICE_VERSION=2027-0-openai (text-embedding-3-large). El chat usa DPR (D1). La carpeta completa: el tutor importa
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
    /opt/venv/bin/python3 /opt/pluma/descargar_indice.py --destino /opt/pluma/extraido \
 && chown -R node:node /opt/pluma /app

# PLUMA_FLUJO: motor del tutor en producción. «tutor» es el motor nuevo (workflow/arquitectura/material/tutor/).
# Botón para volver atrás: una variable PLUMA_FLUJO en el panel de Render manda sobre esta. PLUMA_FLUJO=agente vuelve
# al motor anterior sin tocar código (y PLUMA_FLUJO=nuevo al de antes de ese). Los motores viejos siguen en el código.
ENV NODE_ENV=production \
    PORT=10000 \
    HOSTNAME=0.0.0.0 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PLUMA_SERVIDOR=1 \
    PLUMA_FLUJO=tutor \
    PLUMA_SCRIPT=/opt/pluma/responder_pluma.py \
    PLUMA_SERVIDOR_SCRIPT=/opt/pluma/servidor_pluma.py
EXPOSE 10000
USER node
CMD ["node", "server.js"]
