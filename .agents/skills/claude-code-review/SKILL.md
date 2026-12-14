---
name: claude-code-review
description: >-
  Use this skill automatically after implementing code or completing a code flow
  in this workspace to send the changes to Claude CLI (Opus 5.5, high effort) for
  independent code review, apply fixes based on its feedback, and re-verify until
  approved.
---

# Revisión de código con Claude CLI (Opus 5.5 · High)

Ejecuta una revisión independiente con Claude Code CLI (`claude`) usando **Opus 5.5 con esfuerzo alto (`high`)** después de escribir o modificar código y antes de dar una tarea por terminada.

## Cuándo activar esta skill

- Al finalizar una implementación, corrección de bug o flujo de código (frontend, API, Python o migraciones SQL).
- Antes de declarar un cambio listo para commit, PR o despliegue.
- No hace falta activarla para cambios triviales de solo texto/documentación salvo que el usuario lo pida.

## Flujo paso a paso

### 1. Preparar contexto y verificación local
1. Asegúrate de que los cambios estén guardados en el árbol de trabajo (`git status` / `git diff`).
2. Ejecuta primero las pruebas locales relevantes (por ejemplo, `npm test` en `chat-ia/` o `pytest`/scripts de verificación en `workflow/arquitectura/material/`) para no mandar errores obvios de compilación o tests rotos.

### 2. Enviar cambios a Claude desde la terminal
Ejecuta el script auxiliar [revisar_con_claude.sh](./scripts/revisar_con_claude.sh).

> **Nota de ejecución:** `claude` vive en `~/.local/bin/claude` y necesita red para contactar a Anthropic, así que corre el comando con `BypassSandbox: true` cuando el sandbox bloquee el binario o la red.

```bash
bash .agents/skills/claude-code-review/scripts/revisar_con_claude.sh \
  --objetivo "Resumen breve de lo que implementaste y qué criterios debe revisar"
```

Opciones útiles del script:
- `--base <ref>`: compara contra una rama o commit específico (por defecto revisa el diff actual de `git diff HEAD`, más archivos nuevos sin rastrear).
- `--archivos "ruta1 ruta2"`: limita el diff a archivos concretos.
- `--modelo <id>`: sobrescribe el modelo por defecto (`claude-opus-5-5`, o variable `CLAUDE_REVIEW_MODEL`). Si la versión instalada de Claude CLI usa otro alias (por ejemplo `opus`), pásalo explícitamente sin degradar silenciosamente.
- `--esfuerzo <nivel>`: por defecto `high` (`CLAUDE_REVIEW_EFFORT`).

### 3. Procesar el dictamen de Claude
El script solicita a Claude un veredicto estructurado con exactamente dos estados:

- **`VEREDICTO: APROBADO`** → Sin hallazgos bloqueantes (`P0`/`P1`). Puedes cerrar la tarea y reportar al usuario el resumen de la revisión.
- **`VEREDICTO: CAMBIOS_REQUERIDOS`** → Revisa cada hallazgo con criterio técnico:
  1. Corrige todos los hallazgos válidos de severidad `P0` y `P1` (y los `P2` que mejoren robustez o claridad sin romper alcance).
  2. Si algún hallazgo es un falso positivo o contradice un requisito explícito del proyecto, documéntalo brevemente para la siguiente ronda.
  3. Vuelve a correr las pruebas locales afectadas.
  4. Repite el Paso 2 enviando el nuevo diff a Claude para verificar las correcciones.

### 4. Límite de rondas y cierre
- Ejecuta hasta **3 rondas** de revisión-corrección.
- Si tras 3 rondas persisten desacuerdos o bloqueos externos (credenciales, esquema remoto, decisión de producto), detente y presenta al usuario los hallazgos abiertos junto con tu recomendación.
- En el mensaje final al usuario, incluye siempre:
  - El veredicto final de Claude y cuántas rondas tomó.
  - Qué hallazgos detectó Claude y cómo se resolvieron.
  - El estado de las pruebas locales tras la última corrección.
