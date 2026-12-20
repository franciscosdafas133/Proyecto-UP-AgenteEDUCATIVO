# chat-ia

App de EDÜKA. El estado del producto está en el [README de la raíz](../README.md).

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
| `PLUMA_INDICE_URL` | URL base del índice; solo el build local, como secreto de Docker |
| `PLUMA_SERVIDOR=1` | Proceso Python persistente + streaming |
| `GCP_SA_JSON` / `RAE_API_KEY` | Vertex y consultas a la RAE |

## Índice y disponibilidad en Render

La URL firmada del índice no es una variable del servicio ni un `ARG`: quedaría en el
historial de la imagen. En Render se provisiona como *Secret File*, con nombre de archivo
`pluma_indice_url` (el contenido es la URL, una línea). Render construye con BuildKit y
monta cada secret file como secreto de build. El `id` es el nombre del archivo, cambiando
por `_` cada carácter que no sea letra, dígito, `_` o `-`; con ese nombre el id es
`pluma_indice_url`. Si el `Dockerfile` no indica `dst`, el archivo está en
`/run/secrets/pluma_indice_url` solo mientras corre el `RUN` que lo monta, y no queda en
la imagen. Ver [secretos de Docker en Render](https://render.com/docs/docker-secrets).

En un build local, exporta la variable y, desde la raíz del repo:

```bash
docker build --secret id=pluma_indice_url,env=PLUMA_INDICE_URL .
```

El descargador agrega el nombre de cada objeto obligatorio del manifiesto y verifica su SHA-256
y tamaño. Por ejemplo, con la base `https://storage.example.org/indice/2026-12-02` solicita
`https://storage.example.org/indice/2026-12-02/embeddings.json`. Si la base incluye la consulta
de una URL firmada, el descargador agrega el nombre del objeto antes de `?`.

`/api/health` confirma que Next.js responde. `/api/ready` responde 200 si `PLUMA_SERVIDOR`
no es `1` (Next listo; el motor se lanza por petición). Con `PLUMA_SERVIDOR=1` responde 503
durante la carga del índice o tras la salida de Python y 200 cuando el proceso persistente
anuncia su puerto.
El arranque de Python tiene un plazo predeterminado de 100 segundos por intento
(`PLUMA_PLAZO_MS`). Render consulta `/api/ready` y da hasta 15 minutos a un despliegue nuevo.

## Pausar una función

`PLUMA_APAGADO` pone en pausa funciones sin desplegar código. Acepta una lista separada por
comas con `chat`, `foto`, `practica` y `quiz`, o `todo` para las cuatro (no distingue mayúsculas
y admite espacios). La ruta en pausa responde 503 con «Esta función está en pausa por
mantenimiento. Intenta más tarde.» antes de leer el pedido, gastar cupo o llamar al motor.
Vacía o sin definir, todo funciona.

En Render: servicio `pluma-academica` → *Environment* → agregar o editar `PLUMA_APAGADO`
(por ejemplo `chat, quiz`) → *Save, rebuild, and deploy* o *Save and deploy*; si solo se guarda,
reiniciar el servicio (*Manual Deploy* → *Restart service*). Para volver a encender, borrar la
variable o dejarla vacía y reiniciar. Se lee en cada pedido, no en el build (`lib/apagado.ts`).

## Roles en la app

- Alumno (`@alum.up.edu.pe`): chat y consentimiento.
- Docente (`@up.edu.pe`): sala de conversaciones. Las métricas del curso están en desarrollo.
