# Pluma Académica: Next.js (chat-ia) + recuperador en Python (workflow/arquitectura/material).
# Build context = raíz del repositorio (el índice y los scripts están fuera de chat-ia).
FROM node:20-bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY requirements-servidor.txt /app/requirements-servidor.txt
RUN pip3 install --no-cache-dir --break-system-packages --require-hashes -r /app/requirements-servidor.txt

WORKDIR /app/chat-ia
COPY chat-ia/package.json chat-ia/package-lock.json ./
RUN npm ci
COPY chat-ia/ ./
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
ENV NEXT_PUBLIC_SUPABASE_URL=$NEXT_PUBLIC_SUPABASE_URL \
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=$NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
RUN npm run build

COPY workflow/arquitectura/material/responder_pluma.py \
     workflow/arquitectura/material/quiz.py \
     workflow/arquitectura/material/correr_ppr.py \
     workflow/arquitectura/material/credencial_gcp.py \
     workflow/arquitectura/material/triples_candidatos.py \
     workflow/arquitectura/material/vectores_pregunta.py \
     workflow/arquitectura/material/probar_flash.py \
     workflow/arquitectura/material/calcular_embeddings.py \
     workflow/arquitectura/material/etiquetar.py \
     /app/workflow/arquitectura/material/
COPY workflow/arquitectura/material/extraido/corpus-grafo.jsonl \
     workflow/arquitectura/material/extraido/embeddings.json \
     workflow/arquitectura/material/extraido/openie-corpus.json \
     workflow/arquitectura/material/extraido/grafo-completo.json \
     /app/workflow/arquitectura/material/extraido/

ENV NODE_ENV=production \
    PORT=10000 \
    PYTHONUNBUFFERED=1 \
    PLUMA_SCRIPT=/app/workflow/arquitectura/material/responder_pluma.py
EXPOSE 10000
USER node
CMD ["sh", "-c", "exec npx next start -H 0.0.0.0 -p ${PORT:-10000}"]
