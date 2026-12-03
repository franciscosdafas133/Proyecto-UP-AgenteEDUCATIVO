# chat-ia

App de Pluma. El estado del producto está en el [README de la raíz](../README.md).

```bash
npm ci
npm test
npm run dev
```

Copia `.env.example` a `.env.local`. No hay modo demo sin Supabase.

## Variables que importan

| Variable | Para qué |
|---|---|
| `NEXT_PUBLIC_SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Cliente y sesión |
| `SUPABASE_SECRET_KEY` | Guardar turnos y leer la sala docente (solo servidor) |
| `PLUMA_INDICE_URL` | URL firmada del `embeddings.json` (Render / Docker) |
| `PLUMA_SERVIDOR=1` | Proceso Python persistente + streaming |
| `GCP_SA_JSON` / `RAE_API_KEY` | Vertex y consultas a la RAE |

## Roles en la app

- Alumno (`@alum.up.edu.pe`): chat y consentimiento.
- Docente (`@up.edu.pe`): sala de conversaciones. Las métricas del curso están en desarrollo.
