# Chat IA — Next.js

Interfaz de chat conversacional con IA: streaming de respuestas, markdown, historial local y modo oscuro.

## Arrancar

```bash
npm install
npm run dev
```

Abre http://localhost:3000. Sin configurar nada funciona en **modo demo** (respuestas simuladas).

## Conectar un modelo real

```bash
cp .env.example .env.local
```

Llena **una** de estas opciones y reinicia `npm run dev`:

- `ANTHROPIC_API_KEY` (+ `ANTHROPIC_MODEL`) → Claude
- `OPENAI_API_KEY` (+ `OPENAI_MODEL`, `OPENAI_BASE_URL`) → OpenAI o cualquier API compatible (Groq, OpenRouter, Ollama con `http://localhost:11434/v1`, etc.)

Si están ambas, se usa Anthropic. Las keys solo viven en el servidor (`app/api/chat/route.ts`), nunca llegan al navegador.

## Estructura

```
app/
  api/chat/route.ts   → endpoint con streaming (Anthropic / OpenAI / demo)
  layout.tsx, page.tsx, globals.css
components/
  Chat.tsx            → estado, envío, streaming, persistencia
  Sidebar.tsx         → lista de conversaciones + tema
  MessageBubble.tsx   → render markdown, copiar, regenerar
  Composer.tsx        → textarea autoajustable, enviar / detener
  icons.tsx
lib/types.ts
```

## Funciones

- Streaming token a token con botón **Detener**
- Markdown + tablas + código (react-markdown + remark-gfm)
- Varias conversaciones guardadas en `localStorage`
- Copiar y **regenerar** la última respuesta, reintentar si hay error
- Modo claro/oscuro, responsive con sidebar deslizable en móvil
- Enter envía, Shift+Enter hace salto de línea

## Ideas para extender

- Guardar conversaciones en Supabase en vez de `localStorage`
- Conectar el endpoint a un webhook de n8n (cambia el `fetch` en `route.ts`)
- Resaltado de sintaxis con `rehype-highlight`
- Autenticación con NextAuth / Supabase Auth
