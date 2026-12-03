# Cómo contribuir

Una rama por tarea, a partir de `main`. El nombre puede ser `fase-N` o uno más corto. No se commitea directo en `main`.

Cada cambio entra por un pull request. La CI tiene que estar en verde: instalación, TypeScript, lint, pruebas y build de `chat-ia`, más las comprobaciones Python que no usan red.

No se suben secretos, `.env`, cachés de Python ni respaldos de la base. El material del curso sí puede versionarse: el repositorio es privado.

Si gitleaks marca una clave, no la borres del historial por tu cuenta. Avisa y se rota.
