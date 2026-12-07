-- Cierra el guardado de pruebas desde el cliente.
-- Va aparte de 20261206100000_base_y_guardado.sql para aplicarla después del despliegue:
-- la versión anterior de la app todavía guarda con guardar_prueba desde el navegador,
-- y la nueva ya usa guardar_prueba_servidor desde el servidor.
revoke execute on function public.guardar_prueba(uuid, jsonb, integer) from public, anon, authenticated, service_role;
revoke execute on function privado.guardar_prueba(uuid, jsonb, integer) from public, anon, authenticated, service_role;
revoke insert, update, delete, truncate on public.pruebas from public, anon, authenticated;
