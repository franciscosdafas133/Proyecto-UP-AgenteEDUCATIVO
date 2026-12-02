# Pluma Académica: Next.js (chat-ia) + recuperador en Python (workflow/arquitectura/material).
# Build context = raíz del repositorio (el índice y los scripts están fuera de chat-ia).
FROM node:20-bookworm-slim

RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates \
 && rm -rf /var/lib/apt/lists/*
COPY requirements-servidor.txt /app/requirements-servidor.txt
RUN pip3 install --no-cache-dir --break-system-packages -r /app/requirements-servidor.txt

WORKDIR /app/chat-ia
COPY chat-ia/package.json chat-ia/package-lock.json ./
RUN npm ci
COPY chat-ia/ ./
ARG NEXT_PUBLIC_SUPABASE_URL
ARG NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
ENV NEXT_PUBLIC_SUPABASE_URL=$NEXT_PUBLIC_SUPABASE_URL \
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY=$NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY
RUN npm run build

# INDICE_VERSION=2026-12-02. El chat usa DPR (D1). El grafo de experimento está en 0,95 (D3).
COPY workflow/arquitectura/material/ /app/workflow/arquitectura/material/

ENV NODE_ENV=production \
    PORT=10000 \
    PYTHONUNBUFFERED=1 \
    PLUMA_SCRIPT=/app/workflow/arquitectura/material/responder_pluma.py
EXPOSE 10000
CMD ["sh", "-c", "exec npx next start -H 0.0.0.0 -p ${PORT:-10000}"]
