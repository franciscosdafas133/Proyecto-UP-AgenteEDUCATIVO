# Prueba Flash — NER y triples

Modelo: `gemini-3.5-flash`. Muestra: 20 pasajes.

| Pasaje | Página | Entidades | Triples | Triples anclados |
|---|---:|---:|---:|---:|
| `material-nivelacion-2026-1:p7:0004` | 7 | 1 | 6 | 6 |
| `material-nivelacion-2026-1:p14:0011` | 14 | 1 | 2 | 1 |
| `material-nivelacion-2026-1:p23:0022` | 23 | 1 | 3 | 3 |
| `material-nivelacion-2026-1:p36:0034` | 36 | 3 | 3 | 3 |
| `material-nivelacion-2026-1:p42:0042` | 42 | 4 | 3 | 3 |
| `material-nivelacion-2026-1:p55:0056` | 55 | 1 | 1 | 1 |
| `material-nivelacion-2026-1:p62:0065` | 62 | 1 | 1 | 1 |
| `material-nivelacion-2026-1:p69:0071` | 69 | 1 | 2 | 2 |
| `material-nivelacion-2026-1:p75:0079` | 75 | 2 | 3 | 3 |
| `material-nivelacion-2026-1:p86:0091` | 86 | 15 | 12 | 8 |
| `material-nivelacion-2026-1:p91:0097` | 91 | 1 | 5 | 5 |
| `material-nivelacion-2026-1:p100:0106` | 100 | 3 | 4 | 3 |
| `material-nivelacion-2026-1:p108:0113` | 108 | 2 | 2 | 2 |
| `material-nivelacion-2026-1:p115:0119` | 115 | 1 | 4 | 4 |
| `material-nivelacion-2026-1:p121:0125` | 121 | 1 | 2 | 2 |
| `material-nivelacion-2026-1:p130:0137` | 130 | 0 | 2 | 1 |
| `material-nivelacion-2026-1:p137:0147` | 137 | 3 | 1 | 1 |
| `material-nivelacion-2026-1:p142:0157` | 142 | 13 | 12 | 12 |
| `material-nivelacion-2026-1:p151:0173` | 151 | 2 | 5 | 5 |
| `material-nivelacion-2026-1:p158:0185` | 158 | 4 | 2 | 2 |

Triples con sujeto y objeto presentes en el pasaje: **68/75** (91%).

**Decisión de esta muestra:** seguir con Flash.

Pasajes con JSON inválido: 0. Pasajes con menos de 2 entidades: 10.

Umbral usado: 70 % de triples anclados y ningún JSON inválido. Por debajo, Flash no conviene como default de extracción.

## Ejemplos anclados

- p.7: Nivelación en lenguaje — contiene — página 7
- p.23: la desconocida — viajaba hacia — Cerro de Pasco
- p.36: Fundación del Español Urgente — es autor de — procrastinar
- p.42: José — es — muy generoso
- p.55: Nivelación en lenguaje — página — página 55

## Ejemplos no anclados

- p.14: Juan — vio — te
- p.86: Roma — es una — ciudad italiana
- p.86: Milán — es una — ciudad italiana
- p.86: Venecia — es una — ciudad italiana
- p.86: Florencia — es una — ciudad italiana
- p.100: Amazonas — es — el río más caudaloso del mundo
- p.130: El cocinero argentino — desolló — el pollo
