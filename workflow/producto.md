# Producto

> Depende de: —  
> Dependen de este: descubrimiento, arquitectura/, aprendizaje/, entregas/  
> Estado: vigente al 2026-12-02. Las decisiones están en `ejecucion/decisiones.md`.

## Qué es

Pluma Académica es el tutor de Nivelación en Lenguaje de la Universidad del Pacífico. Recupera pasajes del material (capa de arquitectura, estilo HippoRAG 2) y responde con el criterio del curso (capa de aprendizaje).

- **Trazabilidad:** la respuesta se apoya en pasajes con página.
- **No inventar la regla:** si el material no cubre el tema, Pluma lo dice (D4).

## Capas

| Capa | Carpeta | Qué es | Estado al 2026-12-02 |
|---|---|---|---|
| Arquitectura | [arquitectura/](arquitectura/) | Índice, grafo y recuperación | En uso en el chat. La evaluación formal es la fase 2. |
| Aprendizaje | [aprendizaje/](aprendizaje/) | Cuándo explicar, cuándo dar una pista, tono y fuentes | Activa en `responder_pluma.py`. La política es D4. |
| App | `../chat-ia/` | Ingreso, chat, consentimiento y vista docente | Desplegada en Render |

```text
 Alumno ─pregunta─▶ chat ─▶ recuperador ─▶ material del curso
        ◀─respuesta─ chat ◀─pasajes─
 Docente ─agregados (k ≥ 5) y, en la demo, sala de conversaciones─▶
```

## Usuarios

- **Alumnos** (`@alum.up.edu.pe`): chat y consentimiento. No borran sus datos (DEC-14).
- **Docentes** (`@up.edu.pe`): agregados con k mínimo 5. En la demo, sala de conversaciones (DEC-16). El rol lo asigna la base, no el cliente (DEC-05).
- **Equipo:** cura el material y opera el despliegue. No es un usuario del chat.

## Fuera de alcance

- Que el docente suba material desde la app.
- Borrar textos al cerrar el semestre (DEC-13).
- Abrir el piloto a alumnos reales: lo decide el responsable cuando la fase 1 quede aprobada.

## Afirmaciones

| Id | Texto | Estado | Procedencia |
|---|---|---|---|
| OBJ-01 | Tutor con recuperador trazable y una capa que explica o guía según D4 | vigente | usuario, 2026-11-07; actualizado 2026-12-02 |
