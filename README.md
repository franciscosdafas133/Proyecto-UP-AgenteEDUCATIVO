# Pluma Académica

Tutor de Nivelación en Lenguaje de la Universidad del Pacífico. El alumno pregunta en un chat; Pluma recupera pasajes del material y responde con el criterio pedagógico del curso. El docente ve agregados (k mínimo 5) y, en la demo, una sala para leer conversaciones guardadas.

**Actualizado:** 2026-12-02.

| Qué | Dónde está |
|---|---|
| App (Next.js 15, Supabase) | `chat-ia/` |
| Recuperador en Python | `workflow/arquitectura/material/responder_pluma.py` |
| Índice del curso | fuera de git; manifiesto en `workflow/arquitectura/material/extraido/manifiesto-indice.json` |
| Despliegue | Render, servicio `pluma-academica`, imagen Docker, rama `main` |
| Decisiones vigentes | `workflow/ejecucion/decisiones.md` |
| Estado de las fases de corrección | `workflow/ejecucion/estado-fases.md` |
| Privacidad | `workflow/privacidad.md` |

## Qué hace hoy

1. El alumno entra con correo `@alum.up.edu.pe`. El docente, con `@up.edu.pe`. El rol lo pone la base de datos, no el cliente.
2. El chat guarda turnos anonimizados y llama al recuperador.
3. El recuperador carga el índice una vez en un proceso Python persistente y devuelve el texto en streaming (`streamGenerateContent`).
4. La vista docente no muestra textos sueltos en los agregados. La sala de la demo lee conversaciones solo si el rol es docente.

La confirmación de correo está preparada y **apagada** (DEC-05, tarea 3.7). Hay una cuenta demo `demo@alum.up.edu.pe`.

## Cómo está organizado

```text
chat-ia/                         app
workflow/arquitectura/material/  índice, recuperador y medición
workflow/arquitectura/codigo/hipporag/            upstream fijado a d5c8329
workflow/arquitectura/adaptacion-espanol/hipporag/  adaptación; el diff lo vigila la CI
workflow/ejecucion/              fases, decisiones, informes
supabase/migrations/             esquema, con reversión en supabase/rollback/
```

## Arrancar en local

```bash
cd chat-ia
npm ci
npm test
npm run dev
```

Las variables están en `chat-ia/.env.example`. No se versionan los `.env`.

El índice grande no está en git. Si falta `embeddings.json`:

```bash
python workflow/arquitectura/material/descargar_indice.py
```

Hace falta el archivo en disco o `PLUMA_INDICE_URL`.

## Referencias

- HippoRAG 2 (Gutiérrez et al., ICML 2025): https://arxiv.org/abs/2502.14802. No se redistribuye el PDF.
- Código oficial (MIT), commit `d5c8329422e0a0b834a15874545cb6a74b4f9b26`: https://github.com/OSU-NLP-Group/HippoRAG
