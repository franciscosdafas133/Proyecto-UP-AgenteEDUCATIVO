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
| `PLUMA_INDICE_URL` | URL base del directorio del índice durante el build Docker |
| `PLUMA_SERVIDOR=1` | Proceso Python persistente + streaming |
| `GCP_SA_JSON` / `RAE_API_KEY` | Vertex y consultas a la RAE |

## Índice y disponibilidad en Render

Configura `PLUMA_INDICE_URL` en el servicio de Render antes de construir la imagen. Render
pasa la variable al `ARG PLUMA_INDICE_URL` del `Dockerfile`. En un build local, exporta
la variable y usa `docker build --build-arg PLUMA_INDICE_URL .` desde la raíz del repo.
El descargador agrega el nombre de cada objeto obligatorio del manifiesto y verifica su SHA-256
y tamaño. Por ejemplo, con la base `https://storage.example.org/indice/2026-12-02` solicita
`https://storage.example.org/indice/2026-12-02/embeddings.json`. Si la base incluye la consulta
de una URL firmada, el descargador agrega el nombre del objeto antes de `?`.

`/api/health` confirma que Next.js responde. `/api/ready` responde 503 durante la carga del
índice o tras la salida de Python y 200 cuando el proceso persistente anuncia su puerto.
El arranque de Python tiene un plazo predeterminado de 100 segundos por intento
(`PLUMA_PLAZO_MS`). Render consulta `/api/ready` y da hasta 15 minutos a un despliegue nuevo.

## Roles en la app

- Alumno (`@alum.up.edu.pe`): chat y consentimiento.
- Docente (`@up.edu.pe`): sala de conversaciones. Las métricas del curso están en desarrollo.
