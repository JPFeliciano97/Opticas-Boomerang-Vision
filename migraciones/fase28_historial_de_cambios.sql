-- =====================================================================
-- FASE 28 — Qué había antes de cada corrección
-- =====================================================================
-- Cada corrección dejaba quién y cuándo (modificado_por,
-- modificado_fecha), pero no el valor anterior. Si alguien cambiaba un
-- gasto de 50.000 a 5.000, quedaba su nombre y los 50.000 desaparecían
-- sin rastro.
--
-- Esta tabla guarda, por cada corrección, una fila por campo cambiado:
-- qué tabla, qué registro, qué campo, antes, después, quién y cuándo.
-- La escribe la app (función anotar_cambios) desde todos los editores.
--
-- Solo CREA una tabla nueva: no toca ningún dato existente. La app
-- funciona con y sin ella: si no existe, simplemente no anota.
--
-- RLS activado y sin políticas, como el resto de tablas: con la clave
-- pública no se puede leer ni escribir.
-- =====================================================================

create table if not exists historial_cambios (
    id        bigint generated always as identity primary key,
    tabla     text not null,          -- gastos_caja, pagos_saldos, ventas_facturacion...
    registro  text not null,          -- la clave del registro (id, número de factura, documento)
    campo     text not null,
    antes     text,
    despues   text,
    quien     text,
    cuando    timestamptz not null default now()
);

create index if not exists historial_cambios_registro
    on historial_cambios (tabla, registro);
create index if not exists historial_cambios_cuando
    on historial_cambios (cuando desc);

alter table historial_cambios enable row level security;

comment on table historial_cambios is
'Una fila por campo cambiado en cada corrección hecha desde la app: '
'qué había antes, qué quedó, quién y cuándo. No se edita ni se borra.';


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
select count(*) as filas from historial_cambios;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Se pierde todo lo anotado hasta ese momento.
--
--   drop table if exists historial_cambios;
