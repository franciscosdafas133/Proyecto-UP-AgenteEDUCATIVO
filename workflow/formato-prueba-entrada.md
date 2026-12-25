# Prueba de entrada: formato de los archivos y pasos para activarla

La prueba vive en `/prueba` y la encuesta se responde después, en la misma dirección. Las dos se entregan completas. Las preguntas reales, las claves, la lista de alumnos y el código del aula no van a este repositorio, que es público: se guardan en una carpeta privada, fuera de él. Los ejemplos de abajo son inventados.

- [Activarla, paso a paso](#activarla-paso-a-paso)
- [Cargar las claves](#cargar-las-claves)
- [El día de la clase](#el-día-de-la-clase)
- [Revisar los resultados](#revisar-los-resultados)
- [Si algo sale mal](#si-algo-sale-mal)
- [Formato de los archivos](#formato-de-los-archivos)
- [Lo que queda guardado](#lo-que-queda-guardado)

## Activarla, paso a paso

Las consultas se pegan en Supabase, en **SQL Editor**, de una en una, y se ejecutan con **Run**. Cambia solo lo que está entre comillas simples. Si aparece un mensaje en rojo, no sigas: esa consulta no cambió nada.

### 1. Preparar la base (una vez)

Ejecuta entero el archivo `supabase/migrations/20261224100000_prueba_entrada.sql`. Va **antes** de publicar la página. Si dice `lock timeout`, espera un minuto y repítelo.

Para comprobarlo:

```sql
select count(*) as tablas from information_schema.tables
where table_schema = 'public' and table_name in ('prueba_config', 'prueba_formas', 'prueba_intentos', 'prueba_codigos_fallidos');
```

Debes ver `4`.

### 2. Buscar la sección de la clase

```sql
select s.id as seccion, s.nombre, c.nombre as curso, u.email as docente
from public.secciones s
join public.cursos c on c.id = s.curso_id
join auth.users u on u.id = s.docente_id;
```

Debes ver una fila por sección. Copia el valor de `seccion` de la tuya: es largo, con guiones, y se usa en los pasos 3 y 4.

Si no sale ninguna, créala con el correo de la docente, que tiene que haber entrado antes a EDÜKA, y el nombre exacto del curso (`select nombre from public.cursos;`):

```sql
insert into public.secciones (curso_id, nombre, docente_id)
select c.id, 'Verano 2027', u.id
from public.cursos c, auth.users u
where c.nombre = 'NOMBRE DEL CURSO' and u.email = 'docente@universidad.example'
returning id as seccion, nombre;
```

Debes ver una sola fila. Si no sale ninguna, el curso o el correo no coinciden.

### 3. Cargar la lista de alumnos

**Una sola vez**, ejecuta entero el archivo `supabase/migrations/20261226100000_docente_nombres.sql`. Va después del de la sala docente (`20261225120000_centro_docente.sql`) y **antes** de publicar la página. Enseguida ejecuta `supabase/migrations/20261226110000_nombres_desarrollador.sql`, que va además después del del centro de control (`20261225100000_centro_control.sql`); al revés, falla. Con ese, el equipo ve los mismos nombres y códigos en `/desarrollador`.

Antes de pegar ningún nombre, comprueba que la función existe:

```sql
select to_regprocedure('privado.cargar_lista(text,text)') is not null as lista_para_cargar;
```

Sigue solo si sale `true`. Si no, el editor daría un error y la lista quedaría copiada en los registros de Supabase.

Prepara la lista con **un alumno por línea y tres datos en este orden: correo, código y nombre**. En Excel son tres columnas, sin la fila de títulos: selecciónalas, cópialas y pégalas entre las dos marcas `$lista$`, sin borrarlas ni cambiarlas. También sirve separarlos con comas, punto y coma o espacios.

```sql
select * from privado.cargar_lista('PEGA-AQUÍ-LA-SECCIÓN', $lista$
ana.ejemplo@alum.up.edu.pe	20270001	Ejemplo Núñez, Ana María
luis.ejemplo@alum.up.edu.pe	20270002	Luis Ejemplo
$lista$);
```

Debes ver una fila por alumno, y `guardado` en todas. La docente ve el nombre y el código la próxima vez que abra su sala, y el equipo, en `/desarrollador`.

- **`NO SE GUARDÓ NADA: …`** Salen solo las líneas con un problema, con su número y el motivo. Corrígelas y repite la consulta entera: mientras haya una mal, no se guarda ninguna.
- **`guardado, sin código`** o **`sin nombre`**. Vale igual. Sin nombre, la docente ve el de su cuenta de Google y, si no hay, su correo. Sin código, no sale ninguno.
- **Corregir un nombre o un código.** Pega otra vez esa línea, o la lista entera. No duplica a nadie, y lo que venga vacío no borra lo que ya había. Si el alumno está en dos secciones, corrígelo en las dos.
- **`guardado, pero ese código ya lo tiene otro correo`**. Se guardó, y dos alumnos quedaron con el mismo código, en esta sección o en otra. Revisa cuál está mal y corrígelo.
- **`guardado, pero ese correo ya está en otra sección con otro nombre`**. Se guardó. O el nombre está escrito distinto en las dos secciones, o ese correo es de otro alumno: en ese caso quítalo de esta sección con la consulta de abajo, porque ese alumno podría leer el nombre y el código ajenos.
- El nombre sale tal como lo escribas y empieza con una letra latina: uno en cirílico o en chino se rechaza. Si falta un código, deja vacío su lugar, sin guion, `N/A` ni ningún texto. El código lleva al menos un número y hasta 20 letras, números o guiones.
- Escribe el correo con el que el alumno entra a EDÜKA. Si lo escribiste mal, agrega el correcto y quita el otro:

```sql
delete from public.matriculas
where seccion_id = 'PEGA-AQUÍ-LA-SECCIÓN' and correo = 'mal.escrito@alum.up.edu.pe'
returning correo;
```

El editor guarda las consultas que ejecutas. Al terminar, borra la que lleva la lista.

Para ensayar antes de tener la lista, usa los correos de las cuentas de demostración con nombres y códigos inventados: la docente los ve con la marca «demo». Para devolverles su nombre de ejemplo:

```sql
update public.matriculas m set nombre = null, codigo = null
from public.perfiles p where p.user_id = m.user_id and p.es_demo;
```

### 4. Preparar las preguntas en la computadora

En la terminal, desde la carpeta del proyecto. En `--ensayo` van los correos del equipo que probará la prueba, separados por espacios: entran sin estar en la lista y no cuentan. No pongas ahí a ningún alumno.

```bash
python3 workflow/arquitectura/material/cargar_prueba_entrada.py \
  ~/privado/forma-a.json ~/privado/forma-b.json ~/privado/encuesta.json \
  --seccion PEGA-AQUÍ-LA-SECCIÓN \
  --ensayo equipo.uno@universidad.example equipo.dos@universidad.example \
  --salida ~/privado/prueba-entrada.sql
```

Pide el código del aula y no lo muestra mientras escribes. Con Enter inventa uno y lo enseña una sola vez: anótalo. No acepta códigos fáciles, como «PRUEBA» o una letra repetida.

Debes ver `Listo: …` y dos archivos nuevos:

| Archivo | Qué lleva | Cuándo se usa |
|---|---|---|
| `prueba-entrada.sql` | Las preguntas, sin respuestas | Ahora, en el paso 5 |
| `prueba-entrada-CLAVES.sql` | Las respuestas correctas | En [cargar las claves](#cargar-las-claves) |

Con `--momento salida` prepara la prueba de salida.

### 5. Cargarlas

Abre `prueba-entrada.sql`, copia todo, pégalo en el editor y ejecútalo. El editor puede no mostrar ningún mensaje. Para comprobar que quedó bien:

```sql
select c.momento, case when c.activa then 'abierta' else 'cerrada' end as estado, s.nombre as seccion,
  (select count(*) from public.matriculas m where m.seccion_id = c.seccion_id) as inscritos,
  (select string_agg(f.forma || ': ' || jsonb_array_length(f.contenido -> 'preguntas'), ', ' order by f.forma)
   from public.prueba_formas f where f.momento = c.momento) as preguntas_por_forma,
  jsonb_array_length(c.encuesta -> 'preguntas') as preguntas_encuesta,
  c.ensayo_correos as equipo,
  (select count(*) from public.matriculas m where m.seccion_id = c.seccion_id and m.correo = any (c.ensayo_correos)) as en_las_dos_listas
from public.prueba_config c join public.secciones s on s.id = c.seccion_id;
```

Debes ver una fila: `entrada`, `cerrada`, tu sección, la cantidad de alumnos, `A: 12, B: 12`, 32 preguntas de encuesta, los correos del equipo y `0` en `en_las_dos_listas`. Si ese último número no es 0, hay un alumno entre los correos del equipo y su prueba no contaría: repite el paso 4 sin ese correo.

### 6. Ensayar

1. Abre la prueba (consulta de [abrir](#abrir)).
2. Entra a `/prueba` con una cuenta del equipo, en computadora y en celular. La cuenta de demostración y la de la docente también valen como ensayo.
3. Cierra la prueba y borra los ensayos.

Primero mira qué se va a borrar:

```sql
select correo, empezado, entregado, en_la_lista from privado.prueba_ensayos where momento = 'entrada';
```

Debes ver solo cuentas del equipo. Cuenta las filas que dicen `false` en `en_la_lista`. Las que dicen `true` son de alguien inscrito en la clase y no se borran.

Después escribe esa cantidad en lugar del `0`:

```sql
select privado.prueba_borrar_ensayos('entrada', 0);
```

Debes ver `Borré … ensayos.` Si la cantidad no coincide, no borra nada y te dice cuántos hay. Las pruebas de los alumnos no se borran con esta consulta. Si alguien del equipo tenía `/prueba` abierta, que recargue la página.

No uses `delete from public.prueba_intentos` ni borres filas a mano en esa tabla: lo borrado no se recupera.

Para cambiar las preguntas después de ensayar, borra los ensayos, repite los pasos 4 y 5 y vuelve a [cargar las claves](#cargar-las-claves).

## Cargar las claves

Las claves son las respuestas correctas. Sin ellas la prueba funciona igual, pero la página de resultados no puede dar puntajes. Se pueden cargar antes, durante o después de la clase: no cambian la prueba ni lo que respondió nadie. Ningún alumno puede leerlas, y la docente tampoco.

1. **Una sola vez**, ejecuta entero el archivo `supabase/migrations/20261225110000_diagnostico.sql`. Va después de los de la prueba y de la vista del desarrollador.
2. Busca `prueba-entrada-CLAVES.sql`, el archivo que salió en el paso 4. Si la prueba ya estaba cargada y no lo tienes, repite el comando del paso 4 tal cual y agrega `--solo-claves` al final. No pide el código del aula y no toca las preguntas.
3. Ábrelo. La primera línea empieza con `-- CLAVES`. Copia todo, pégalo en SQL Editor y ejecútalo. Si da un error, las claves pueden quedar escritas en los registros de Supabase (Logs), que ve quien entra a ese panel.
4. Comprueba que quedaron bien:

```sql
select f.momento, f.forma, f.version, k.contenido is not null as tiene_claves,
  jsonb_array_length(k.contenido -> 'preguntas') as preguntas, jsonb_array_length(k.contenido -> 'parrafo' -> 'errores') as errores_del_parrafo
from public.prueba_formas f left join privado.prueba_claves k
  on k.momento = f.momento and k.forma = f.forma and k.version = f.version and k.preguntas = f.contenido
order by f.momento, f.forma;
```

Debes ver dos filas por prueba, la A y la B, con `true`, `12` preguntas y `8` errores. En `/desarrollador/diagnostico` desaparece el aviso «Faltan las claves».

Si sale en rojo `No cargué ninguna clave: las preguntas de la forma … no son las de estos archivos`, los archivos cambiaron después de cargar la prueba, o son los de otra. No se cargó nada. Usa los mismos archivos con que se cargaron las preguntas.

Si una clave estaba mal, corrígela en el archivo JSON (solo `clave`, `porque`, `contenido`, `unidad`, `puntos` o los `errores`), borra el archivo `-CLAVES.sql` anterior y repite desde el punto 2. Los puntajes se calculan de nuevo solos. Lo que ya decidió una persona se conserva, aunque la clave nueva diga otra cosa: mira esas respuestas y, si hace falta, usa «Deshacer».

## El día de la clase

### Abrir

```sql
update public.prueba_config set activa = true where momento = 'entrada'
returning momento, activa;
```

Debes ver una fila con `true`. Hazlo al empezar, no antes. Si sale en rojo `prueba_config_una_activa`, la otra prueba (la de salida) sigue abierta: ciérrala primero.

Cada alumno entra a EDÜKA, acepta el aviso y **después** abre `/prueba`. Si abre `/prueba` sin haber entrado, llega al chat y tiene que escribir la dirección otra vez.

### Ver cómo van

En `/desarrollador/diagnostico`, «Uno por uno» muestra quién entró, por qué pregunta va cada quien y quién entregó. También se puede con esta consulta:

```sql
select correo, situacion, forma, empezado, entregado, encuesta
from privado.prueba_clase where momento = 'entrada'
order by situacion, correo;
```

Debes ver a cada inscrito con su situación. Las horas son de Lima.

| Situación | Qué significa |
|---|---|
| `no entró` | Nunca entró a EDÜKA con ese correo |
| `ingresó` | Entró a EDÜKA, pero no puso el código |
| `empezó` | Está dando la prueba, o la dejó sin entregar |
| `entregó` | Su prueba está completa |
| `ensayo` | Un inscrito que también está entre los correos del equipo. [Corrígelo](#corregir-a-un-alumno-que-sale-como-ensayo) |

La columna `encuesta` dice `sin empezar`, `a medias` o `entregada`. Sale vacía mientras no entregue la prueba.

Los totales, sin ensayos:

```sql
select situacion, count(*) as alumnos, count(*) filter (where forma = 'A') as forma_a, count(*) filter (where forma = 'B') as forma_b,
  count(*) filter (where encuesta = 'entregada') as encuesta_entregada
from privado.prueba_clase where momento = 'entrada' group by situacion;
```

### Agregar a un alumno en el momento

Al alumno le sale «Tu correo no está en la lista de la clase» y el correo con el que entró. Escríbelo aquí tal como aparece:

```sql
insert into public.matriculas (seccion_id, correo)
select seccion_id, lower(btrim('alumno.nuevo@alumnos.example')) from public.prueba_config where momento = 'entrada'
on conflict (seccion_id, correo) do update set correo = excluded.correo
returning correo, exists (
  select 1 from public.prueba_config c, unnest(c.ensayo_correos) e where c.momento = 'entrada' and lower(btrim(e)) = correo
) as es_del_equipo;
```

Debes ver el correo y `false`, también si ya estaba en la lista. El alumno toca «Revisar otra vez» y le pide el código. Si dice `true`, su prueba no contaría: usa la consulta que sigue antes de que ponga el código, o después si ya entró.

### Corregir a un alumno que sale como ensayo

Lo quita de los correos del equipo y hace que su prueba cuente. No cambia nada de lo que respondió. Escribe su correo:

```sql
with alumno as (
  select m.correo from public.matriculas m join public.prueba_config c on c.seccion_id = m.seccion_id
  where c.momento = 'entrada' and m.correo = lower(btrim('alumno@alumnos.example'))
), equipo as (
  update public.prueba_config c
  set ensayo_correos = array(select e from unnest(c.ensayo_correos) e where lower(btrim(e)) <> a.correo)
  from alumno a where c.momento = 'entrada'
), prueba as (
  update public.prueba_intentos i set de_prueba = false
  from alumno a join auth.users u on lower(btrim(u.email)) = a.correo
  where i.user_id = u.id and i.momento = 'entrada' and i.de_prueba
  returning i.id
)
select correo, (select count(*) from prueba) as pruebas_corregidas from alumno;
```

Debes ver su correo y `1`, o `0` si todavía no había entrado. Si no sale ninguna fila, ese correo no está en la lista de la clase y no cambió nada.

### Cambiar el código con alumnos dentro

Si el código se filtró, cámbialo. Quien ya entró sigue sin que se le vuelva a pedir, y no pierde nada. Usa entre 6 y 20 letras y números, que no sean fáciles de adivinar:

```sql
update public.prueba_config c
set codigo_hash = privado.prueba_resumen_codigo(c.codigo_sal, n.codigo)
from (select 'ESCRIBE-AQUÍ-EL-NUEVO' as codigo) n
where c.momento = 'entrada' and n.codigo ~ '^[A-Za-z0-9 -]+$'
  and length(regexp_replace(n.codigo, '[ -]', '', 'g')) between 6 and 20
returning c.momento;
```

Debes ver una fila. Si no sale ninguna, el código no cambió: quedó el texto de ejemplo, lleva tildes o no tiene entre 6 y 20 letras y números. Da igual si lo escriben en minúsculas, con espacios o con guiones, pero no uses tildes ni ñ. No vuelvas a cargar el archivo SQL: con alumnos dentro se niega.

### Cerrar

Antes de cerrar, mira la primera consulta de [ver cómo van](#ver-cómo-van): todos los que vinieron deben figurar como `entregó`. Nadie puede entregar con algo vacío, así que a quien siga en `empezó` le falta responder: su pantalla de entrega dice qué. Después:

```sql
update public.prueba_config set activa = false where momento = 'entrada'
returning momento, activa;
```

Debes ver una fila con `false`. Quien ya entregó puede empezar o seguir la encuesta ese día, aunque la prueba esté cerrada. Quien no entregó y no recarga todavía puede entregar. Si recarga, lee que lo que avanzó quedó guardado, y para seguir hay que volver a abrir.

## Revisar los resultados

En `/desarrollador/diagnostico`, con una cuenta del equipo.

- **Las 6 de marcar** se corrigen solas.
- **Las 6 de escribir** son correctas si coinciden con una de las claves. No cuentan los espacios de más, la mayúscula con que empieza la respuesta ni el punto final. Las tildes, las comas y las demás mayúsculas sí. Si no coincide, dice «Por revisar»: decide si está bien. El programa nunca la da por mala.
- **El párrafo.** Lo claro cuenta solo: «Lo corrigió» si quedó como dice la clave y las palabras de al lado siguen bien; «No lo corrigió» si quedó igual y no hay otro cambio en su oración ni en la anterior, o si borró esa parte o escribió otra cosa. Si no es claro, dice «Por revisar» y decides tú. También queda entero «Por revisar» si lo reescribió con otras palabras o dejó el original y pegó su versión al lado. Lo demás también se puede cambiar a mano. En naranja salen los cambios que no eran uno de los errores: puede haber dañado algo que estaba bien. No restan puntos.
- **Provisional** quiere decir que falta algo por revisar. Mientras tanto, eso no suma ni cuenta como error.
- Cada decisión guarda quién la tomó y cuándo, y se puede deshacer. Lo que escribió el alumno no cambia nunca.

«Por revisar» junta las respuestas de todos a la misma pregunta, para juzgarlas igual. Los puntos del párrafo se reparten por igual entre sus errores.

## Si algo sale mal

- **«Probaste muchos códigos».** Son 10 códigos equivocados cada 10 minutos por alumno. Para que no espere:

  ```sql
  delete from public.prueba_codigos_fallidos
  where user_id = (select id from auth.users where email = 'alumno@alumnos.example');
  ```

- **«Seguiste en otra pestaña o equipo».** Tiene la prueba abierta en dos sitios. El botón azul usa lo último que se guardó, y lo de ese equipo queda aparte para volver a verlo.
- **«EDÜKA no respondió».** Es el servidor, no el internet del aula. Que no cierren la página: lo escrito sigue ahí y se reintenta solo.
- **No aparece el botón «Entregar».** Falta responder algo. La pantalla dice qué y lleva hasta ahí. El párrafo cuenta como vacío si está borrado o sin ningún cambio.
- **«La prueba no está abierta».** Falta la consulta de abrir, o alguien la cerró.

## Formato de los archivos

Son tres archivos JSON en UTF-8: la forma A, la forma B y la encuesta. Todos los campos van siempre, y un campo que no está en esta lista hace fallar la carga.

### Forma

```json
{
  "forma": "A",
  "version": "2027-01-04",
  "instrucciones": "Responde sin ayuda. Responde todas las preguntas.",
  "preguntas": [
    {
      "id": "e01", "unidad": 1, "contenido": "acentuacion", "tipo": "opcion",
      "consigna": "¿Qué palabra lleva tilde?", "texto": null,
      "opciones": [{"id": "a", "texto": "mesa"}, {"id": "b", "texto": "arbol"}],
      "puntos": 1, "clave": ["b"], "porque": "Es grave y termina en l."
    }
  ],
  "parrafo": {
    "id": "p1", "consigna": "Corrige el párrafo.", "texto": "El arbol crecio.", "puntos": 8,
    "errores": [{"id": "x1", "contenido": "acentuacion", "fragmento": "arbol", "correccion": ["árbol"]}]
  }
}
```

- `preguntas`: 12 por forma. `tipo` es `opcion` (se marca una) o `texto` (se escribe); en `texto`, `opciones` va en `null`.
- `texto`: la oración o el fragmento que se lee antes de responder, o `null`.
- `clave`: en `opcion`, los ids correctos; en `texto`, las respuestas aceptadas. Pon todas las que se te ocurran: lo que no esté aquí lo revisa una persona.
- `fragmento`: tal como aparece en el párrafo, que llega hasta 4500 caracteres. Lleva palabras enteras, y las suficientes para que no se repita en otra parte: si se repite, el programa puede no saber cuál corrigió. `correccion` es ese mismo pedazo ya corregido. Si tiene varias, pon primero la más común: con cualquiera de ellas, los errores que el alumno dejó en su oración o en la siguiente quedan por revisar.
- `id`: empieza con minúscula y lleva minúsculas, números, `-` o `_`. No se repite dentro de la forma. **No pongas la letra de la forma**: el id sí llega al navegador.
- La forma A y la B deberían tener la misma cantidad de preguntas por contenido y unidad. Si no, la carga avisa.

### Encuesta

```json
{
  "version": "2027-01-04",
  "preguntas": [
    {"id": "h1", "parte": "Lectura", "tipo": "numero", "consigna": "¿Cuántos libros leíste este año?", "opciones": null, "obligatoria": true},
    {"id": "h2", "parte": "Lectura", "tipo": "varias", "consigna": "¿Dónde estudias?", "obligatoria": true,
     "opciones": [{"id": "a", "texto": "En casa"}, {"id": "b", "texto": "En la biblioteca"}, {"id": "c", "texto": "En ningún lado", "sola": true}]},
    {"id": "h3", "parte": "Música", "tipo": "escala", "consigna": "Me gusta la música.", "obligatoria": true,
     "opciones": [{"id": "a", "texto": "1 · Nunca"}, {"id": "b", "texto": "2"}, {"id": "c", "texto": "3"}, {"id": "d", "texto": "4"},
                  {"id": "e", "texto": "5 · Siempre"}, {"id": "f", "texto": "Prefiero no responder"}]}
  ]
}
```

- `parte`: el título de su bloque. Cada parte es una pantalla, y sus preguntas van seguidas.
- `tipo`:
  - `opcion`: se marca una.
  - `varias`: se marcan varias. La opción que no se combina con otra lleva `"sola": true`; las demás no llevan ese campo.
  - `escala`: seis opciones en este orden, del 1 al 5 (cada texto empieza con su número) y «Prefiero no responder».
  - `numero`: un entero del 0 al 20, con `opciones` en `null`.
- `obligatoria`: siempre `true`. La encuesta se entrega completa, y la carga rechaza otro valor. Para que nadie tenga que contestar lo que no quiere, agrega «Prefiero no responder» a las opciones: cuenta como respuesta y, en `varias`, lleva `"sola": true`.

### Qué llega a dónde

| Dato | Esta computadora | Base | Navegador |
|---|---|---|---|
| Instrucciones, consignas, textos y opciones | sí | sí | sí, después del código |
| Letra y versión de la forma | sí | sí | no |
| `clave`, `porque`, `errores`, `contenido`, `unidad`, `puntos` | sí | sí, aparte y cerradas | solo el del equipo |
| Código del aula | solo quien lo anota | su resumen | no |

Las claves están en `privado.prueba_claves`, separadas de las preguntas. La tabla de las preguntas las rechaza. Guarda los archivos de esta computadora: sin ellos no se pueden cargar ni corregir las claves.

## Lo que queda guardado

`public.prueba_intentos` tiene una fila por alumno y momento:

- `forma`, `forma_version` y `encuesta_version`: qué preguntas vio.
- `respuestas`: `{"preguntas": {"e01": "b"}, "parrafo": "…"}`, tal como las escribió. Si está entregada, está completa. En una sin entregar, lo que no respondió no aparece y `parrafo` es `null` si no lo tocó.
- `empezado` y `entregado`: la hora. `entregado` es `null` si no entregó; lo que alcanzó a guardar está en `respuestas`.
- `encuesta`: `{"h1": "15", "h2": ["a"], "h3": "d"}`. `encuesta_entregada` es la hora de entrega, o `null` si no la terminó.
- `de_prueba`: es un ensayo (demostración, docente o equipo), no un alumno.

Lo lee el equipo, en `/desarrollador/diagnostico` o en el editor SQL. Ni el alumno ni la docente pueden leer la tabla. Lo que decide una persona al revisar va aparte, en `privado.prueba_decisiones`. Al borrar una cuenta se borran su prueba y esas decisiones.

`supabase/rollback/20261224100000_prueba_entrada.sql` deshace la migración y se niega si hay pruebas de alumnos, también la de un inscrito que figure como ensayo. Antes va `supabase/rollback/20261225110000_diagnostico.sql`, que borra las claves de la base y conserva las decisiones.
