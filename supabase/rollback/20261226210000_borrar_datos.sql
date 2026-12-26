-- Deshace 20261226210000_borrar_datos.sql: quita las funciones. No toca ningún dato ni recupera lo que ya se borró.
begin;
set local lock_timeout = '5s';

drop function privado.borrar_piloto(text, boolean);
drop function privado.borrar_alumno(text, text);
drop function privado.borrado_aplicar(uuid[], text[], boolean, boolean);
drop function privado.borrado_protegidos();
drop function privado.borrado_correos();
drop function privado.borrado_reglas();

commit;
