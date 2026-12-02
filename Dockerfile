# Pluma Académica. El contexto de build es la raíz del repositorio.
# La etapa final es la app. La imagen de etiquetado está en Dockerfile.etiquetar.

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
COPY workflow/arquitectura/material/responder_pluma.py \
     workflow/arquitectura/material/servidor_pluma.py \
     workflow/arquitectura/material/quiz.py \
     workflow/arquitectura/material/correr_ppr.py \
     workflow/arquitectura/material/credencial_gcp.py \
     workflow/arquitectura/material/triples_candidatos.py \
     workflow/arquitectura/material/vectores_pregunta.py \
     workflow/arquitectura/material/probar_flash.py \
     workflow/arquitectura/material/calcular_embeddings.py \
     workflow/arquitectura/material/descargar_indice.py \
     /opt/pluma/
COPY workflow/arquitectura/material/extraido/manifiesto-indice.json \
     workflow/arquitectura/material/extraido/corpus-grafo.jsonl \
     workflow/arquitectura/material/extraido/embeddings.json \
     workflow/arquitectura/material/extraido/openie-corpus.json \
     workflow/arquitectura/material/extraido/grafo-completo.json \
     /opt/pluma/extraido/
RUN python3 /opt/pluma/descargar_indice.py --destino /opt/pluma/extraido \
 && chown -R node:node /opt/pluma /app

ENV NODE_ENV=production \
    PORT=10000 \
    HOSTNAME=0.0.0.0 \
    PYTHONUNBUFFERED=1 \
    PLUMA_SERVIDOR=1 \
    PLUMA_SCRIPT=/opt/pluma/responder_pluma.py \
    PLUMA_SERVIDOR_SCRIPT=/opt/pluma/servidor_pluma.py
EXPOSE 10000
USER node
CMD ["node", "server.js"]
