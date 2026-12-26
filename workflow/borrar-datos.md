# Borrar los datos de un alumno o de todo el piloto

Sirve para dos casos: un alumno pide que borremos sus datos, o llegó el 17 de agosto de 2027 y toca borrar los de todo el piloto, como dicen los [términos](privacidad.md).

No hace falta saber programar. Se copia y se pega en Supabase, y siempre se mira primero cuánto se borraría. **Lo borrado no se puede recuperar.**

> **Falta decidir:** quién hace el borrado del 17 de agosto de 2027.

## Antes de empezar

Necesitas entrar al proyecto de EDÜKA en Supabase con una cuenta del equipo que lo administre.

1. En Supabase, abre el proyecto y entra a **SQL Editor** en el menú de la izquierda.
2. Abre una consulta nueva y vacía.
3. Si el editor deja elegir con qué rol se ejecuta, tiene que decir `postgres`.
4. Pega esto y pulsa **Run**:

```sql
select
  to_regprocedure('privado.borrar_alumno(text,text)') is not null
    and to_regprocedure('privado.borrar_piloto(text,boolean)') is not null as instalado,
  has_table_privilege('auth.users', 'delete') and has_table_privilege('auth.users', 'update')
    and coalesce(has_table_privilege(to_regclass('auth.audit_log_entries'), 'delete'), true)
    and coalesce(has_table_privilege(to_regclass('auth.flow_state'), 'delete'), true) as con_permiso;
```

**Debes ver** una fila con `true` en las dos columnas. Si alguna dice `false`, no sigas y avisa al equipo técnico: falta aplicar `supabase/migrations/20261226210000_borrar_datos.sql` o el rol no es el correcto.

No borres la cuenta desde **Authentication → Users**. Así quedarían su correo, su nombre y los errores de sus fotos, y estos últimos ya no se podrían unir a la persona.

## Borrar los datos de un alumno

1. Comprueba que el pedido llegó desde el correo de la universidad de ese alumno. Si llegó de otro, pídele que lo escriba desde el suyo.
2. Pídele que pulse **Salir** en EDÜKA en cada equipo donde entró y que no vuelva a entrar. Salir borra la copia de sus conversaciones en ese navegador. Si entra de nuevo después del borrado, se le crea otra cuenta.
3. Busca si la lista de la clase tiene otro correo suyo. En una consulta vacía de **SQL Editor**, pega esto, cambia el código y el apellido por los del alumno, con el apellido sin tildes y la ñ como está en la lista, y pulsa **Run**:

```sql
select distinct correo, nombre, codigo from public.matriculas
where codigo = '20270000'
  or translate(nombre, 'ÁÉÍÓÚÜáéíóúü', 'AEIOUUaeiouu') ilike '%apellido%'
  or (nombre is null and codigo is null);
```

También salen los correos que están en la lista sin nombre ni código. Anota todos los que sean de ese alumno, no los de otra persona, y confirma con él que todos los anotados son suyos. Haz los pasos 4 a 7 con el correo del pedido y con cada uno de los anotados.

4. En una consulta vacía de **SQL Editor**, pega esto, cambia el correo de ejemplo por el del alumno, sin quitar las comillas, y pulsa **Run**:

```sql
select * from privado.borrar_alumno('alumno.ejemplo@alum.up.edu.pe');
```

**Debes ver** una tabla con una línea por cada lugar donde se guardan datos. La columna `accion` dice `simulacion` y todavía no se borró nada. La última línea, `TOTAL`, dice cuántas filas se borrarían. Si sale un mensaje en rojo, búscalo en [Si algo no coincide](#si-algo-no-coincide).

5. Vuelve a leer el correo, letra por letra. Es lo único que decide a quién se borra.
6. Borra el texto de la consulta, pega esto, escribe el correo en los dos lugares y pulsa **Run**:

```sql
select * from privado.borrar_alumno(
  'alumno.ejemplo@alum.up.edu.pe',
  'alumno.ejemplo@alum.up.edu.pe'
);
```

**Debes ver** `borrado` en la columna `accion` y `0` en toda la columna `quedan`. Ese `0` vale solo para el correo que escribiste. En `prueba_config` no se borra la fila: solo se quita el correo del alumno de la lista de ensayo.

7. Repite el paso 4. **Debes ver** el mensaje «no hay datos con ese correo». Así confirmas que terminó con ese correo. Si aún salen filas, repite los pasos 4 a 7. Si vuelven a salir, no sigas y avisa al equipo técnico.
8. Borra de SQL Editor las consultas con datos del alumno, si quedaron guardadas.
9. Revisa [Lo que queda fuera de la base](#lo-que-queda-fuera-de-la-base) y borra a ese alumno de los archivos descargados. Si se vuelve a cargar una lista de la clase que lo incluye, sus datos regresan.

Dos cosas no se pueden borrar para una sola persona porque la base no sabe de quién son: las fotos registradas antes de que se guardara la cuenta y el registro de intentos de seguridad (`intentos_seguridad`). Se borran con todo el piloto.

### Si el alumno también es probador

Mientras su correo esté en la lista de probadores, no se borra. Quítalo antes con esta orden:

```sql
delete from privado.probador_correo
where correo = lower('alumno.ejemplo@alum.up.edu.pe')
returning correo;
```

**Debes ver** una fila con su correo. Luego sigue desde el paso 4. Si no sale ninguna fila, no estaba en esa lista: avisa al equipo técnico.

## Borrar los datos de todo el piloto

Borra las cuentas y los datos de todos los alumnos, también los simulados. Conserva los cursos, los temas, los bancos de ejercicios, los límites de uso, las secciones, las pruebas con sus claves, y las cuentas y los datos de la docente, del equipo y de los probadores.

Del registro de accesos de Supabase se conservan los ingresos de la docente, del equipo y de los probadores. Se borra lo que ellos hicieron sobre la cuenta de un alumno, y lo que hizo sobre las cuentas de ellos el panel de Supabase o alguien cuya cuenta ya no existe.

1. Confirma con el equipo que ya nadie necesita los datos. Los totales del grupo, sin nombres ni correos, se pueden guardar aparte antes de borrar.
2. Confirma con el equipo que los alumnos ya no usan EDÜKA. Si uno entra después del borrado, se le crea una cuenta nueva.
3. Busca a los alumnos que también son probadores, porque no se borrarían. En una consulta vacía de **SQL Editor**, pega esto y pulsa **Run**:

```sql
select distinct correo from privado.probador_correo join public.matriculas using (correo);
```

Quita solo a los que sean alumnos del curso, como dice [Si el alumno también es probador](#si-el-alumno-también-es-probador), y vuelve aquí. Si es alguien del equipo que está en la lista para probar, déjalo.

4. Borra el texto, pega esto y pulsa **Run**:

```sql
select * from privado.borrar_piloto();
```

**Debes ver** `simulacion` en la columna `accion`. En la línea `auth.users`, la columna `filas` dice cuántas cuentas de alumnos se borrarían. Si no se parece al número de alumnos del piloto, no sigas y avisa al equipo técnico.

5. Desde el 17 de agosto de 2027, borra el texto, pega esto y pulsa **Run**:

```sql
select * from privado.borrar_piloto('BORRAR DATOS DEL PILOTO');
```

**Debes ver** `borrado` en la columna `accion` y `0` en toda la columna `quedan`.

6. Repite el paso 4. **Debes ver** `0` en `TOTAL`. Si aún salen filas, alguien entró mientras tanto: repite los pasos 2 a 6. Si vuelven a salir, no sigas y avisa al equipo técnico.
7. Sigue con [Lo que queda fuera de la base](#lo-que-queda-fuera-de-la-base).

Antes de esa fecha, el paso 5 se niega. Solo si el equipo decidió por escrito adelantar el borrado, se usa esta orden en su lugar:

```sql
select * from privado.borrar_piloto('BORRAR DATOS DEL PILOTO', true);
```

## Si algo no coincide

Si sale un mensaje en rojo, **no se borró nada**: la orden se hace completa o no se hace.

| Qué ves | Qué hacer |
|---|---|
| `escribe el correo completo del alumno` | Falta el correo, le falta una parte o tiene un espacio en medio. Corrígelo. Las mayúsculas y los espacios a los lados no importan. |
| `no hay datos con ese correo` | Revisa que esté bien escrito. Si ya lo habías borrado, es lo que debe salir. |
| `el segundo correo tiene que ser igual al primero` | Escribe el mismo correo en los dos lugares. |
| `ese correo es de una docente, del equipo o de un probador` | Revisa el correo. Si es de un alumno, sigue [Si el alumno también es probador](#si-el-alumno-también-es-probador). Las demás cuentas no se borran con esta guía. |
| `ese correo está unido a otra cuenta o a otro correo` | Podría borrarse a otra persona. Avisa al equipo técnico. |
| `la frase de confirmación es` | Copia la frase tal como está en esta guía. |
| `los datos se guardan hasta el 17/08/2027` | Todavía no es la fecha. |
| `quedaban … filas en …` | Avisa al equipo técnico y pásale el mensaje. |
| `permission denied` o `does not exist` | Repite [Antes de empezar](#antes-de-empezar). Si sale igual, avisa al equipo técnico. |
| `deadlock` o `timeout` | La base estaba ocupada. Espera un minuto y repite el mismo paso. |
| Se cortó la conexión y no viste el resultado | Repite la simulación: te dirá si los datos siguen ahí. |
| La tabla sale, pero algo no es como dice la guía | No sigas. Guarda una captura sin el correo y avisa al equipo técnico. |

## Lo que queda fuera de la base

Estas copias no se borran con los pasos de arriba. Las fuentes se consultaron el 26/12/2026: vuelve a mirarlas el día del borrado, porque los plazos cambian.

| Dónde | Cuánto dura o quién lo borra | Fuente | Pendiente de confirmar |
|---|---|---|---|
| Copias de respaldo de Supabase | Vencen solas. Se puede volver a los últimos 7 días en el plan Pro, 14 en Team y hasta 30 en Enterprise. Con recuperación a un momento exacto (PITR), 7, 14 o 28 días. El plan gratuito no las incluye. Si alguien restaura una copia anterior al borrado, los datos regresan y hay que borrar otra vez. | [Copias](https://supabase.com/docs/guides/platform/backups), [planes](https://supabase.com/pricing) | Qué plan tiene el proyecto y si usa PITR. |
| Registros de Supabase | Vencen solos: 1 día en el plan gratuito, 7 en Pro, 28 en Team y 90 en Enterprise. Los de inicio de sesión pueden llevar el correo. | [Registros](https://supabase.com/docs/guides/telemetry/logs), [planes](https://supabase.com/pricing) | Qué plan tiene el proyecto. |
| Registros de Render | Vencen solos: 7 días en el plan Hobby, 14 en Pro y 30 en Scale o Enterprise. | [Registros](https://render.com/docs/logging) | Qué plan tiene el espacio de trabajo y si envía sus registros a otro servicio. |
| OpenAI | Guarda hasta 30 días los registros con los que vigila el abuso, que pueden incluir lo que se envió. EDÜKA le pide no guardar las respuestas y, según OpenAI, lo que recibe por esta vía no se usa para entrenar sus modelos. | [Tus datos](https://developers.openai.com/api/docs/guides/your-data) | Si la cuenta tiene otro plazo acordado. |
| rae-api.com, consultas al diccionario | Recibe la palabra consultada, sin el correo ni la cuenta del alumno. | `workflow/arquitectura/material/responder_pluma.py` | Cuánto tiempo guarda las consultas. |
| Google, inicio de sesión | Los registros de acceso de las cuentas de la universidad duran 6 meses y los administra la universidad. El alumno puede quitar la conexión con EDÜKA desde su cuenta de Google. | [Plazos](https://knowledge.workspace.google.com/admin/reports/data-retention-and-lag-times), [conexiones](https://support.google.com/accounts/answer/13533235) | Si la universidad guarda copias por más tiempo. |
| Google, modelos de Vertex AI | EDÜKA está configurado para responder con OpenAI, no con Vertex AI. | `render.yaml` | Si se usó con datos de alumnos en algún momento y cuánto guarda. |
| Archivos descargados por el equipo o la docente | No vencen. Cada persona borra las listas, capturas, hojas de cálculo y copias de la base que tenga en su computadora, su correo o Drive, y vacía la papelera. | No hay fuente externa: depende de cada persona. | Quién descargó archivos. |
| Navegador del alumno | La copia de sus conversaciones y sus borradores se borra al pulsar **Salir**. Si no puede entrar, el alumno borra los datos del sitio desde su navegador. Nosotros no podemos hacerlo a distancia. | `chat-ia/components/FormSalir.tsx` | Nada. |

También falta confirmar cuántos días da la Ley 29733 para responder el pedido de un alumno.
