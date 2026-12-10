# Pendientes del MVP

**Actualizado:** 2026-12-03, 10:40 UTC
**Producción:** https://pluma-academica-0ml3.onrender.com, rama `main`, deploy `dep-dc8kad7b6p0c73eruq50` (commit `be18d0e` + env `SUPABASE_SECRET_KEY`)

## Estado actual

| Qué | Estado |
|---|---|
| Código del MVP: fases 0–3 unificadas, interfaz, streaming, tildes | ✅ En `main` (PR #9 mergeado) |
| CI | ✅ En verde en `mvp` y `main` |
| Índice `embeddings.json` en Supabase Storage (bucket privado `indice`) | ✅ URL firmada en `.env.produccion`, en el secreto de GitHub y en Render |
| Render: rama `main` y health check `/api/health` | ✅ Configurado |
| Deploy | ✅ *Live* |
| Health, login, chat, quiz y sala docente en producción | ✅ Probados. Primer texto del chat en 3,9–6,1 s, sin «�» |
| **Guardar las conversaciones** | ✅ Corregido 2026-12-03: clave en Render + redeploy. Demo guardó 2 turnos a las 10:35 UTC (total 28) |

## Antes de la clase (bloquea el piloto)

### 1. Agregar `SUPABASE_SECRET_KEY` en Render
**Hecho y verificado (2026-12-03):** variable cargada desde `.env.produccion`, redeploy live, mensaje demo → turnos nuevos en Supabase.

**Problema original:** los logs mostraban `chat turno alumno 42501` / `chat turno pluma 42501`. Sin secret key el servidor no podía escribir en `turnos`.

**Verificación:**
- [x] Enviar un mensaje con la cuenta demo.
- [x] Confirmar turnos nuevos en la base (26 → 28; `ultimo` 10:35 UTC).
- [x] La conversación de prueba aparece en la sala docente (`prueba@up.edu.pe`) con sus 2 turnos. Sin `42501` en los logs.

### 2. Evitar que la app se apague
Render, en el plan gratuito, apaga la app tras 15 minutos sin uso. El primer acceso después tarda entre 15 s y 1 minuto. Medido el 2026-12-03: con la app dormida, el primer texto del chat tardó **38,8 s**; despierta, 3,7–5,9 s. Con 30 alumnos entrando a la vez, se nota.

| Opción | Costo | Comentario |
|---|---|---|
| **Plan Starter** | ~7 USD al mes | Sin apagado. **Recomendado para el piloto** |
| Ping a `/api/health` cada 10 minutos en horario de clase | Gratis | Parche: si el ping falla, vuelve a apagarse |

## Conviene antes de la clase (no bloquea)

| Pendiente | Detalle |
|---|---|
| **El quiz falla a veces** | Mitigado en la rama `correcciones` (`quiz.py`): un reintento, opciones en lista o minúsculas aceptadas, y aviso claro si no hay pasajes. En local, 6 de 6 quizzes bien (9–23 s; el modelo razona ~1.800 tokens antes de escribir). **Falta merge y deploy.** |
| **Fuentes de Google bloqueadas** por la CSP | Corregido en la rama `correcciones`: `next/font` sirve Barlow Condensed y Figtree desde el propio dominio. Probado con el build de producción: 0 peticiones a Google y sin errores en consola. **Falta merge y deploy.** |
| **Sala docente: markdown crudo y errata** | Corregido en la rama `correcciones`: las respuestas se ven con formato (negritas, listas) y dice «conversaciones», no «conversaciónes». **Falta merge y deploy.** |

## Documentación y gobierno (sin apuro)

| Pendiente | Detalle |
|---|---|
| `privacidad.md` | ✅ Actualizado en la rama `correcciones`: el docente ve las conversaciones (DEC-16) y las métricas; uso académico aprobado por privacidad y ética |
| README | ✅ Actualizado en la rama `correcciones`: `PLUMA_INDICE_URL`, `PLUMA_SERVIDOR`, `SUPABASE_SECRET_KEY` y la sala docente |
| Proteger `main` en GitHub | Evita commits directos sin PR ni CI (sigue en H-01b) |
| **H-16**: aprobar el umbral de soporte 0,67 | Decide cuándo EDÜKA responde «no tengo soporte». Puede hacerlo el docente durante el piloto |
| **H-17**: revisión humana de las 12 respuestas de `conducta-respuestas.json` | La medición del commit `34b615c` dio 12/12, pero la revisión es humana |

## Siguiente bloque de trabajo: métricas para el docente
El punto 1 ya no bloquea: hay conversaciones nuevas. Ver la propuesta en `workflow/propuesta-analitica.md`.

**Hecho y en producción (2026-12-03, PR #11, deploy 11:41 UTC):** pestaña *Panel* en la sala docente con acciones para la próxima clase, temas, errores en prácticas, preguntas frecuentes, vacíos del material, uso por horario y alumnos. El tema sale de las páginas usadas (`chat-ia/lib/temas.ts`). El quiz guarda la opción elegida y las prácticas anteriores. Migración aplicada en Supabase (`supabase-panel-docente.md`). Fundamento: `workflow/sala-docente-fundamentos.md`. Verificado en producción con una práctica demo (`verificar-panel-produccion.md`).

Falta:
1. Guardar en cada turno la política del tutor y el 👍/👎.
2. Etiquetado con IA de errores en las conversaciones, validado contra el etiquetado de un docente antes de mostrarlo.
3. Preguntas frecuentes agrupadas por significado (embeddings).

## Fechas a recordar
- **2028-12-03**: vence la URL firmada del índice. Hay que generar una nueva en Supabase y actualizarla en el secreto de GitHub y en Render.
- **Si cambia el índice**: subir el nuevo `embeddings.json` en otra carpeta del bucket (p. ej. `indice/<nueva-versión>/`), y actualizar `manifiesto-indice.json` y la URL.

## Notas para trabajar en local
- **OneDrive**: el proyecto está en OneDrive, que se pelea con la carpeta `.next`. Hoy `chat-ia\.next` es un acceso directo a `%LOCALAPPDATA%\pluma-next-cache`. Para arrancar:
  ```powershell
  cd chat-ia
  $env:NODE_PATH = "$PWD\node_modules"; npm run dev
  ```
  La solución definitiva es mover el proyecto fuera de OneDrive.
- **`.env.local`** tiene `PLUMA_SERVIDOR=1` y no tiene `GCP_SA_JSON`: en local, la credencial de Google sale de `gcloud`. Además empieza con una marca invisible (BOM); los scripts que lo lean deben usar `utf-8-sig`.
- **Docker local**: desde la raíz, `docker build --secret id=pluma_indice_url,env=PLUMA_INDICE_URL .`. La URL no va en el comando. Detalle en `chat-ia/README.md`.

## Observado, sin corregir
- **El anonimizador también borra nombres de los ejemplos del manual.** En la sala docente, «José llegó más temprano que lo usual» (p. 90) aparece como «[nombre] llegó…». Pasa porque se anonimiza todo el texto guardado, incluida la respuesta de EDÜKA. El alumno sí ve el ejemplo completo en su chat. Si molesta, se puede anonimizar solo el texto del alumno.
