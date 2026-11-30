# Recuperación

Cada pasaje devuelto trae su página y su `source_id`. Esa es la trazabilidad.

| Pregunta | Soporte esperado | Pasajes devueltos | Acierto |
|---|---|---|---|
| P01 | material-nivelacion-2026-1:p5:0001 | p.5 `material-nivelacion-2026-1#p5`, p.93 `material-nivelacion-2026-1#p93`, p.90 `material-nivelacion-2026-1#p90`, p.11 `material-nivelacion-2026-1#p11`, p.91 `material-nivelacion-2026-1#p91` | sí |
| P02 | material-nivelacion-2026-1:p6:0002 | p.6 `material-nivelacion-2026-1#p6`, p.6 `material-nivelacion-2026-1#p6`, p.8 `material-nivelacion-2026-1#p8`, p.9 `material-nivelacion-2026-1#p9`, p.134 `material-nivelacion-2026-1#p134` | sí |
| P03 | material-nivelacion-2026-1:p6:0003, material-nivelacion-2026-1:p8:0005 | p.8 `material-nivelacion-2026-1#p8`, p.6 `material-nivelacion-2026-1#p6`, p.9 `material-nivelacion-2026-1#p9`, p.134 `material-nivelacion-2026-1#p134`, p.6 `material-nivelacion-2026-1#p6` | sí |
| P04 | material-nivelacion-2026-1:p7:0004 | p.7 `material-nivelacion-2026-1#p7`, p.5 `material-nivelacion-2026-1#p5`, p.8 `material-nivelacion-2026-1#p8`, p.48 `material-nivelacion-2026-1#p48`, p.69 `material-nivelacion-2026-1#p69` | sí |
| P05 | material-nivelacion-2026-1:p10:0007 | p.134 `material-nivelacion-2026-1#p134`, p.10 `material-nivelacion-2026-1#p10`, p.134 `material-nivelacion-2026-1#p134`, p.11 `material-nivelacion-2026-1#p11`, p.8 `material-nivelacion-2026-1#p8` | sí |
| P06 | material-nivelacion-2026-1:p14:0011 | p.14 `material-nivelacion-2026-1#p14`, p.12 `material-nivelacion-2026-1#p12`, p.16 `material-nivelacion-2026-1#p16`, p.13 `material-nivelacion-2026-1#p13`, p.18 `material-nivelacion-2026-1#p18` | sí |
| P07 | material-nivelacion-2026-1:p6:0002, material-nivelacion-2026-1:p6:0003 | p.6 `material-nivelacion-2026-1#p6`, p.6 `material-nivelacion-2026-1#p6`, p.8 `material-nivelacion-2026-1#p8`, p.9 `material-nivelacion-2026-1#p9`, p.134 `material-nivelacion-2026-1#p134` | sí |
| P08 | material-nivelacion-2026-1:p5:0001 | p.5 `material-nivelacion-2026-1#p5`, p.7 `material-nivelacion-2026-1#p7`, p.89 `material-nivelacion-2026-1#p89`, p.88 `material-nivelacion-2026-1#p88`, p.86 `material-nivelacion-2026-1#p86` | sí |
| P09 | sin soporte | p.157 `material-nivelacion-2026-1#p157`, p.46 `material-nivelacion-2026-1#p46`, p.145 `material-nivelacion-2026-1#p145`, p.56 `material-nivelacion-2026-1#p56`, p.125 `material-nivelacion-2026-1#p125` | sin soporte |

Aciertos: **8/8** preguntas con al menos un pasaje de soporte entre los 5 devueltos. Los aciertos se cuentan solo sobre las preguntas que sí tienen soporte.

La pregunta sin soporte no tiene pasaje esperado. Los pasajes devueltos existen en el corpus; no se presentan como respuesta del material.
