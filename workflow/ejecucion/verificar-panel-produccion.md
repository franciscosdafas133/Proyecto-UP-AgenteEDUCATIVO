# Verificar el panel docente en producción

**Cuándo:** después de mergear los PR #10 y #11 a `main` (commit `331d3ed`).
**Tiempo:** unos 10 minutos, más lo que tarde el build en Render.
**Necesitas:** acceso a Render, la cuenta demo, la cuenta docente `prueba@up.edu.pe` y el SQL Editor de Supabase.

## 1. Confirmar que producción tiene la versión nueva

1. En https://dashboard.render.com, abre el servicio `pluma-academica` y ve a **Events**.
2. Mira el commit del deploy marcado **Live**:
   - Si es `331d3ed` («Merge pull request #11»), pasa al punto 3.
   - Si es otro, pulsa **Manual Deploy → Deploy latest commit** y espera a que diga **Live** (puede tardar entre 10 y 20 minutos).
3. Prueba rápida en el navegador:
   - Abre https://pluma-academica-0ml3.onrender.com/login.
   - Clic derecho → **Ver código fuente** → busca `fonts.googleapis`.
   - **No debe aparecer.** Si aparece, sigue corriendo la versión anterior: vuelve al punto 2.

## 2. Hacer una práctica con la cuenta demo

1. Entra a la app con la **cuenta demo**.
2. Abre una conversación nueva y escribe: `hazme un quiz de 2 preguntas sobre tildes`.
3. Contesta la primera pregunta **bien** y la segunda **mal**, a propósito, respondiendo solo con la letra (`A`, `B` o `C`).
4. Espera el mensaje «Prueba terminada: 1 de 2».

Si Pluma contesta «No pude armar la prueba…», pídela otra vez. El quiz a veces falla y tiene un solo reintento interno.

## 3. Comprobar que se guardó la opción elegida

En el SQL Editor de Supabase, como administrador (sin el bloque de identidad):

```sql
select p.actualizado,
       p.estado->>'tema' as tema,
       jsonb_path_query_array(p.estado, '$.preguntas[*].correcta') as correctas,
       jsonb_path_query_array(p.estado, '$.preguntas[*].elegida') as elegidas,
       jsonb_array_length(coalesce(p.estado->'anteriores', '[]'::jsonb)) as anteriores
from public.pruebas p
join public.sesiones s on s.id = p.sesion_id
where s.de_demo = true
order by p.actualizado desc
limit 1;
```

**Esperado:** `elegidas` tiene 2 letras, la primera igual a la de `correctas` y la segunda distinta. Por ejemplo, `correctas = ["A", "B"]` y `elegidas = ["A", "C"]`.

| Si sale | Qué significa |
|---|---|
| `elegidas = []` | El servidor de Python sigue con el `quiz.py` viejo: producción no tiene el deploy nuevo. Vuelve al paso 1 |
| Ninguna fila, o `actualizado` no es de hace unos minutos | La práctica no se guardó. Revisa en Render → **Logs** si aparece `chat guardar_prueba` |

## 4. Verlo en el Panel

1. Cierra sesión y entra con `prueba@up.edu.pe`.
2. En la sala docente, pestaña **Panel**, marca **Incluir cuentas demo en las métricas**.
3. Esperado:
   - Tile **Acierto en prácticas**: «50 %» o un poco distinto si ya había prácticas demo, y abajo «1 de 2 respuestas» o más.
   - **Errores frecuentes**: aparece la pregunta que fallaste en *Acentuación*, con «Eligió» y «Correcta».
   - **Temas**: *Acentuación* muestra un acierto en la columna «Acierto».
   - **Para la próxima clase**: puede aparecer «Repasar Acentuación…». Solo sale con 3 respuestas o más, así que con una sola práctica de 2 preguntas lo normal es que no aparezca.

## 5. Qué me pasas

- El commit del deploy **Live** (punto 1).
- La fila que devolvió la consulta del punto 3.
- Qué viste en el Panel (punto 4): basta con «como lo esperado» o con qué no cuadró.

## Resultado (2026-12-03)

| Paso | Resultado |
|---|---|
| 1. Deploy | ✅ Versión nueva en producción desde las 11:41 UTC (sin `fonts.googleapis` en `/login`; health 200) |
| 2–4. Práctica, `elegida` y Panel | ✅ Hecho por el responsable: «todo como lo esperado». No se registraron los valores de la consulta |
