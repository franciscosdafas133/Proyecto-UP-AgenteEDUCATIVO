-- Un anónimo no ejecuta las métricas del docente.
revoke all on function public.metricas_docente(integer) from anon;
