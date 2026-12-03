# Fase 3 — Informe del ejecutor (ronda 1)
Rama: fase-3 · Informe: 761ddff · PR: https://github.com/franciscosdafas133/Proyecto-UP-AgenteEDUCATIVO/pull/6

## Resumen
La fase mide el chat, deja el índice en un proceso Python que no se reinicia por pregunta y transmite la respuesta con `streamGenerateContent`. La imagen pasa de 2,08 GB a 873 MB. Los embeddings y el PDF de más de 5 MB salen de git, con manifiesto y hash. La CI rechaza un diff de HippoRAG que no esté declarado. El README describe el producto del 2026-12-02. La confirmación de correo queda preparada y apagada.

La fase 1 sigue sin aprobarse. La fase 2 no se hizo. `fase-3` incluye el arreglo `0c8b967` de la fase 1 porque el chat que se mide ya lo tenía (DEC-17).

## Tareas
| Tarea | Hallazgos | Estado | Commit(s) | Evidencia |
|---|---|---|---|---|
| 3.1 | M1, M2 | HECHA | dce84d1 | Mediana 7,712 s → 0,009 s. RSS 63,6–64,5 MB. Ver §Evidencias |
| 3.2 | M5 | HECHA | cd7195f | 2,08 GB → 873 MB. Etiquetado 177 MB. Health `{"ok":true}` |
| 3.3 | G5 | HECHA | 56c42f7 | `comprobar_indice.py`: 0 archivos de más de 5 MB |
| 3.4 | G5, M11-cfg | HECHA | 91bc555 | `adaptacion declarada c9e4785f…` |
| 3.5 | G1–G4 | HECHA | 1a3c6d7 | README, trazabilidad, E02, eventos |
| 3.6 | M13 | HECHA | 205e0c4 | Tipos de Supabase. Lighthouse `/login` = 100. `engines` node `>=22` |
| 3.7 | DEC-05 | HECHA | 06f0571 | Reenvío apagado: la prueba espera 409 |

## Criterios de cierre
| Criterio (texto literal del plan) | Resultado | Evidencia |
|---|---|---|
| La latencia mediana baja y la memoria es estable bajo 10 peticiones concurrentes. | CUMPLE | `medicion-3.1.json`: mediana 7,712 → 0,009 s. RSS máximo 64,5 MB frente a mínimo 63,6 MB |
| La imagen pesa menos de la mitad que la actual. | CUMPLE | `pluma-academica:fase1` 2,08 GB. `pluma-academica:fase3` 873 MB. La mitad de 2,08 GB es 1,04 GB |
| `git ls-files` sin archivos de más de 5 MB. | CUMPLE | `comprobar_indice.py` → `0 archivos de más de 5 MB (537 rastreados)` |
| La CI falla si aparece un diff no declarado. | CUMPLE | Antes de escribir el marcador el script salió 1. Con el marcador sale 0. El paso está en `.github/workflows/ci.yml` |
| Una persona nueva entiende el estado real leyendo solo el README. | CUMPLE | `README.md` del 2026-12-02: app, recuperador, índice fuera de git, Render y decisiones |
| Lighthouse a11y ≥ 90. | CUMPLE | `/login` en `http://127.0.0.1:3456` da score 1 (100). El chat exige sesión y no se midió |

## Evidencias

Medición (`PLUMA_MOCK=1`, 10 peticiones concurrentes), de `workflow/ejecucion/medicion-3.1.json`:

```text
proceso  mediana 7.712 s   rss 6.7–176 MB
servidor mediana 0.009 s   rss 63.6–64.5 MB
mediana_baja true
memoria_estable true
```

El primer arranque del servidor carga el índice (1,186 s en esa corrida). Las diez peticiones son después de una de calentamiento. Vertex no se llama: el mock evita la red. Una petición real al flujo devolvió trozos y pasajes de las páginas 94, 118, 139, 69 y 91.

Imágenes:

```text
pluma-academica:fase1          2.08GB
pluma-academica:fase3          873MB
pluma-etiquetar:fase3          177MB
```

`docker run` de `pluma-academica:fase3` y `GET /api/health` → `{"ok":true}`. Dentro de la imagen, `descargar_indice.py` imprimió `indice verificado`.

Índice:

```text
git ls-files: 0 archivos de más de 5 MB (537 rastreados)
indice verificado
```

`embeddings.json` sha256 `3d90baa6bfb0d3d8fefa93d3ff3afad636101fbf34bdeb4ecb50dbbab315d2de`. El parcial se borró. El PDF sigue en disco y no en git (DEC-18).

Adaptación: `adaptacion declarada c9e4785fc64a5bcb534da174568f8e3aea5d012940ddd3906d8d28b43d82e38d`.

`npx tsc --noEmit` sale 0. `npm test` : 83 pruebas, y la del reenvío suma una más. `npm run build` sale 0. `npm run lint` sale 0 con dos avisos que ya estaban (`Chat.tsx` y `postcss.config.mjs`).

Lighthouse, categoría accessibility, score `1`.

## Pendientes humanos de esta fase
No hay uno nuevo que bloquee el código. Siguen H-01b (proteger `main`) y H-05b (reautenticar gcloud). El piloto no se abre.

## Decisiones propuestas o tomadas
DEC-17, DEC-18 y DEC-19, en `decisiones.md`. El servidor no usa FastAPI: el contrato se cumple con la biblioteca estándar y el lock de pip no se rehace. El upstream de HippoRAG sigue como copia fijada en `ORIGEN.md` al commit `d5c8329`; no se convirtió en submódulo para no obligar a cada clon a bajar otra vez el mismo árbol. La CI igual falla si el diff no está declarado.

## Riesgos y deuda conocida
- La mediana de 0,009 s es con Vertex simulado. Mide la carga del índice, no la generación real.
- Un clon nuevo no trae `embeddings.json`. Hay que dejar el archivo o definir `PLUMA_INDICE_URL` antes de construir la imagen.
- La frase fija "Basado en el material del curso." sigue. La quita la tarea 2.6.
- La fase 1 no está aprobada. Esta rama arrastra `0c8b967`.
- La sala docente de DEC-16 ya lee conversaciones sin confirmación de correo. La tarea 3.7 deja el interruptor listo y apagado, como pide DEC-16 para la demo.

## Observaciones para otras fases
La fase 2 (conjunto de evaluación, D1, D3 y la rúbrica) no se tocó. ASK-07 sigue abierta a propósito.

## Cómo verificar (para el auditor)
```bash
python workflow/arquitectura/material/tareas/comprobar_indice.py
python workflow/arquitectura/material/descargar_indice.py
python workflow/arquitectura/adaptacion-espanol/comprobar_adaptacion.py
python workflow/arquitectura/material/medir_servicio.py
cd chat-ia && npx tsc --noEmit && npm test && npm run build
```
Con Docker en el PATH:
```bash
docker images pluma-academica
docker run --rm -p 3457:10000 pluma-academica:fase3
```
y `GET /api/health`.
