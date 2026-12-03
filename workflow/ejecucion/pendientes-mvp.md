# Pendientes para llevar el MVP a producción

**Fecha:** 2026-12-03
**Rama:** `mvp`
**PR:** [#9](https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/9), de `mvp` a `main`

## Estado actual

| Qué | Estado |
|---|---|
| Código del MVP: fases 0–3 unificadas, interfaz, streaming, tildes | ✅ En la rama `mvp` |
| Índice `embeddings.json` en Supabase Storage (bucket privado `indice`) | ✅ Subido. URL firmada en `.env.produccion` |
| Imagen Docker | ✅ Se construye (883 MB). Health 200, login correcto, índice cargado |
| Secreto `PLUMA_INDICE_URL` en GitHub Actions | ✅ Creado (2026-12-03) |
| Variable `PLUMA_INDICE_URL` en Render | ✅ Agregada (no dispara deploy) |
| CI del PR #9 | ⏳ Índice OK; hash de adaptación normalizado a LF |
| Producción (Render) | ⚠️ Sigue en la rama `fase-1` (commit `2432ada`) |

## Lo que falta, en orden

### 1. Crear el secreto en GitHub
Hecho. Si vuelve a faltar, el dueño del repo (`franciscosdafas133`) o quien tenga permisos de admin puede recrearlo así:

```bash
grep -m1 "^PLUMA_INDICE_URL=" .env.produccion | cut -d= -f2- | tr -d '\r\n' \
  | gh secret set PLUMA_INDICE_URL --repo franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO
```

Después, vuelve a correr la CI del PR #9 y debe quedar en verde.

### 2. Agregar la variable en Render
En *pluma-academica → Environment*, agrega `PLUMA_INDICE_URL` con el mismo valor que tiene en `.env.produccion`.

Agregar la variable no despliega nada.

### 3. Mergear el PR #9 a `main`
- Solo con la CI en verde.
- Avísale antes a tu compañero: `main` es compartida.

### 4. Configurar Render para producción
En *pluma-academica → Settings*:

| Campo | Hoy | Debe quedar |
|---|---|---|
| Branch | `fase-1` | `main` (al cambiarla se dispara el deploy) |
| Health Check Path | `/` | `/api/health` (además deja el servidor Python listo antes de la primera pregunta) |

### 5. Probar en producción
En https://pluma-academica-0ml3.onrender.com:
- [ ] El commit/SHA en vivo corresponde al merge de #9 (ya no `2432ada` / `fase-1`)
- [ ] `/api/health` responde `{"ok":true}`
- [ ] Login con la cuenta demo (si falla, crearla con `scripts/crear_cuentas.ts`)
- [ ] Una pregunta: el texto empieza a aparecer en pocos segundos y sin «�»
- [ ] Un quiz y su calificación
- [ ] Sala docente con `prueba@up.edu.pe`. Puede que esa cuenta no exista en producción; si es así, crearla con `scripts/crear_cuentas.ts`

## Pendientes que no bloquean el deploy

| Pendiente | Por qué importa |
|---|---|
| **Fuentes de Google bloqueadas** por la política de seguridad (CSP) | La interfaz usa fuentes de respaldo. Se arregla cargándolas con `next/font` |
| **`privacidad.md` desactualizado** | Dice que el docente solo ve agregados; lo aprobado es que vea conversaciones y métricas |
| **H-17**: revisión humana de las 12 respuestas de `conducta-respuestas.json` | La medición nueva (commit `34b615c`) dio 12/12, pero la revisión es humana. Puede hacerla el docente durante el piloto |
| **H-16**: aprobar el umbral de soporte 0,67 | Decide cuándo Pluma responde «no tengo soporte» |
| **Proteger `main`** en GitHub | Evita commits directos sin PR ni CI |
| **README** | Todavía menciona la vista de agregados; falta documentar `PLUMA_INDICE_URL` y `PLUMA_SERVIDOR` |

## Fechas a recordar
- **2028-12-03**: vence la URL firmada del índice. Hay que generar una nueva en Supabase y actualizarla en GitHub y en Render.
- **Si cambia el índice**: subir el nuevo `embeddings.json` en otra carpeta del bucket (p. ej. `indice/<nueva-versión>/`), actualizar `manifiesto-indice.json` y la URL.

## Después del deploy: métricas para el docente
Es el siguiente bloque de trabajo (ver la propuesta en `workflow/propuesta-analitica.md`):
1. Guardar en cada turno la política del tutor, el tema deducido de las páginas usadas, el resultado del quiz y el 👍/👎.
2. Cargar la lista de temas del curso.
3. Una pestaña *Métricas* en la sala docente: temas, preguntas frecuentes, errores, bloqueos y vacíos del material.
4. Etiquetado con IA, validado contra el etiquetado de un docente antes de mostrarlo.

## Notas para trabajar en local
- **OneDrive**: el proyecto está en OneDrive, que se pelea con la carpeta `.next`. Hoy `chat-ia\.next` es un acceso directo a `%LOCALAPPDATA%\pluma-next-cache`. Para arrancar:
  ```powershell
  cd chat-ia
  $env:NODE_PATH = "$PWD\node_modules"; npm run dev
  ```
  La solución definitiva es mover el proyecto fuera de OneDrive.
- **`.env.local`** tiene `PLUMA_SERVIDOR=1` y no tiene `GCP_SA_JSON`: en local, la credencial de Google sale de `gcloud`.
