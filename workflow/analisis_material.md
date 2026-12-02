# Inspección inicial del material de Nivelación en Lenguaje

## Archivo y alcance

Se inspeccionó el PDF `0. MATERIAL COMPLETO NIVELACIÓN 2026-1 PARA IMPRIMIR.pdf`, ubicado en la raíz del repositorio. Tiene 168 páginas y contiene texto extraíble. El título interior es *Nivelación en Lenguaje — Material de trabajo*. El documento identifica por separado la elaboración del material teórico y la elaboración de ejercicios.

Este es un inventario preliminar basado en el índice y una revisión de páginas representativas; todavía no es una transcripción revisada ni un corpus listo para indexar.

## Estructura que muestra el índice

| Bloque | Temas |
|---|---|
| Unidad 1: Acentuación, categorías gramaticales y puntuación | Introducción a la estructura textual; acentuación; sustantivo; adjetivo; artículo; adverbio; pronombres; verbo; verboides; nexos; puntuación I y II |
| Unidad 2: La oración simple | Oración, proposición y locución; sujeto; predicado I (objeto directo e indirecto); predicado II (circunstancia); predicado III (predicativo subjetivo y objetivo); voz pasiva |
| Anexos | Ortografía I y II; correos electrónicos formales; textos; repaso |

El índice impreso asigna páginas 1–81 a la Unidad 1, 86–120 a la Unidad 2 y 123–164 a los anexos; el archivo PDF incluye además portada, créditos e índice. Hay que conservar tanto la página impresa como el número de página del PDF en los metadatos.

## Contenido observado

- Hay explicaciones teóricas y actividades en el mismo documento.
- Aparecen ejercicios de aplicación, tablas para completar, preguntas de análisis y alternativas múltiples.
- La normativa está intercalada con las explicaciones; por ejemplo, se observó una sección de normativa de número (pluralización de sustantivos).
- El anexo de repaso y los bloques de ortografía ofrecen candidatos iniciales para ejercicios de práctica y detección de dificultades recurrentes.

## Hallazgos técnicos para preparar el corpus

- El PDF tiene 168 páginas y su texto se puede extraer con una herramienta PDF.
- En la extracción observada, algunas tildes aparecen dañadas o como caracteres de reemplazo. Se debe revisar/corregir contra la página renderizada antes de indexar.
- Las páginas con tablas, diagramas, cuadros o ejercicios de formato visual requieren inspección visual; el texto extraído puede perder su estructura.
- No se debe convertir automáticamente cada página en un pasaje. Primero se segmentará por tema y se mantendrán los metadatos de unidad, tema, página impresa, página PDF y tipo de contenido.

## Propuesta de preparación y uso

1. Extraer el texto página por página y comparar con el PDF renderizado donde haya errores de codificación o estructura.
2. Construir un inventario detallado con unidad, tema, rango de páginas, tipo (`teoría`, `normativa`, `ejercicio`, `repaso`) y si existe clave o respuesta esperada.
3. Separar teoría/normativa de las consignas de ejercicios, pero conservar enlaces entre cada ejercicio y su tema fuente.
4. Crear preguntas de evaluación con pasajes de soporte identificados; incluir preguntas directas, aplicación, análisis y casos sin soporte en el material.
5. Revisar especialmente normativa y ortografía para hacerlas visibles en las actividades de repaso.
6. Indexar solo después de validar extracción, segmentación, tildes y procedencia.

## Información que falta solicitar

- Sílabo u objetivos de aprendizaje por unidad y calendario del curso.
- Claves de respuestas, rúbricas y criterios de calificación de los ejercicios.
- Evaluaciones pasadas o ejemplos autorizados de su formato y nivel, con respuestas/rúbricas cuando sea posible.
- GEM de Gemini: acceso de prueba o instrucciones, ejemplos y límites conocidos.
- Comentarios de estudiantes anonimizados y autorización/condiciones para usar el material y los datos en el piloto.

## Relación con el MVP

El material permite diseñar el conocimiento base del tutor y una primera biblioteca de ejercicios. La tutoría basada en el curso sigue siendo la función principal; la práctica evaluativa y el seguimiento agregado de dificultades son funciones complementarias importantes. Las dificultades deben inferirse a partir de consultas y respuestas a ejercicios, agregarse por tema y revisarse antes de incorporarlas al material de repaso. Este documento no define aún decisiones de tecnología, privacidad institucional ni evaluación con participantes.
