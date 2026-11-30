-- =====================================================================
-- Fase 18 -- Los gastos repetidos, y el doble clic que los creaba
-- =====================================================================
-- YA EJECUTADA. Comprobado al terminar:
--   · anuladas por esta limpieza ......... 22
--   · grupos repetidos que quedan ........ 9 (todos de 2026, a petición)
--   · gastos que siguen contando ......... 5.030
--   · respaldo ........................... 22 filas
-- =====================================================================
-- Al revisar la base aparecieron 31 grupos de gastos con el MISMO día,
-- la MISMA descripción y el MISMO monto. No todos son un error: dos
-- nóminas iguales el mismo día, o dos recargas de tarjeta, pasan de
-- verdad. Lo que los separa es la hora, y ahí se ve el patrón: los del
-- sistema nuevo que estaban en el mismo minuto son un doble clic en
-- Guardar.
--
-- Qué se decidió, caso por caso:
--
--   · Todo lo ANTERIOR a 2026 (20 grupos, $1.270.000): se deja uno.
--     Vienen del archivo viejo, quedaron todos a las 00:00 al migrarlos
--     y no hay forma de distinguir un duplicado de dos gastos iguales.
--   · De 2026 se dejan como están, SALVO dos: el del 08/09 (NOMINA
--     NELSON $30.000) y el del 22/09 (BUSES Y TRANSMILENIO $10.000),
--     los dos registrados en el mismo minuto.
--
-- Se conserva a propósito el par de QARZO del 25/09, aunque también sea
-- del mismo minuto: los abonos de esa factura suman exactamente su
-- total ($377.800), así que quitar uno dejaría una deuda de $78.400.
--
-- NO SE BORRA NADA. Se marca estado = 'ANULADO', que es el mecanismo
-- que el propio sistema ya usa: gastos_vigentes() lo filtra en TODAS
-- las sumas, así que deja de contar en todas partes a la vez, pero la
-- fila sigue ahí para saber qué pasó, y se puede revertir.
-- =====================================================================

-- 1. Respaldo -----------------------------------------------------------
create table if not exists respaldo_gastos_repetidos (
    id bigserial primary key,
    momento timestamptz not null default now(),
    motivo text,
    fila jsonb
);
-- Sin esto la tabla nace ABIERTA. Ya pasó una vez en este proyecto.
alter table respaldo_gastos_repetidos enable row level security;

insert into respaldo_gastos_repetidos (motivo, fila)
select 'duplicado anulado (fase 18)', to_jsonb(g)
  from gastos_caja g
 where g.id_gasto in (153,273,610,635,958,2222,2249,2372,2494,2601,2724,
                      2810,3325,3506,3615,3854,3871,4063,4133,4190,4828,4865);

-- 2. Se deja uno por grupo ----------------------------------------------
-- De cada par se conserva el id_gasto MENOR, que es el que se registró
-- primero: el segundo es el que sobra.
update gastos_caja
   set estado = 'ANULADO',
       modificado_por = 'Limpieza de duplicados (fase 18)',
       modificado_fecha = now()
 where id_gasto in (153,273,610,635,958,2222,2249,2372,2494,2601,2724,
                    2810,3325,3506,3615,3854,3871,4063,4133,4190,4828,4865);

-- 3. Comprobación --------------------------------------------------------
with g as (
  select fecha_gasto::date as dia, upper(trim(descripcion)) as texto, monto
    from gastos_caja
   where coalesce(categoria_gasto,'') <> 'NO ES UN GASTO'
     and coalesce(estado,'') <> 'ANULADO'
   group by 1,2,3 having count(*) > 1
)
select 'grupos repetidos que quedan' as chequeo, count(*)::text as n,
       coalesce(string_agg(to_char(dia,'DD/MM/YYYY')||' '||texto, ' | '),'ninguno') as detalle
  from g
union all
select 'anuladas por esta limpieza', count(*)::text, ''
  from gastos_caja where modificado_por = 'Limpieza de duplicados (fase 18)'
union all
select 'alguna anterior a 2026 sigue repetida', count(*)::text, ''
  from (select 1 from gastos_caja
         where coalesce(estado,'') <> 'ANULADO' and fecha_gasto < '2026-01-01'
         group by fecha_gasto::date, upper(trim(descripcion)), monto
        having count(*) > 1) z
union all
select 'filas en el respaldo',
       (select count(*)::text from respaldo_gastos_repetidos), '';

-- Para deshacerlo:
--   update gastos_caja g set estado = r.fila->>'estado',
--          modificado_por = r.fila->>'modificado_por'
--     from respaldo_gastos_repetidos r
--    where (r.fila->>'id_gasto')::bigint = g.id_gasto
--      and r.motivo = 'duplicado anulado (fase 18)';
