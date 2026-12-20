-- =====================================================================
-- FASE 27 — Poder anular un cobro de saldo
-- =====================================================================
-- Un cobro de saldo (pagos_saldos) solo se podía crear. Si se anotaba
-- con el valor o la forma de pago equivocados, o en la factura que no
-- era, no había forma de deshacerlo desde la app.
--
-- Para anularlo sin borrarlo -- que quede que existió y quién lo
-- deshizo -- hace falta un estado, como ya tienen los gastos y los
-- pagos a laboratorio. Y para saber quién lo tocó, las dos columnas de
-- auditoría que usa el resto de la app.
--
-- Solo AÑADE columnas. No borra ni cambia ningún dato: los 99 cobros
-- que ya existen quedan en ACTIVO, que es lo que eran.
--
-- La app funciona con y sin esta migración: mientras la columna no
-- exista, no ofrece anular y toma todos los cobros por vigentes.
-- =====================================================================

alter table pagos_saldos
    add column if not exists estado text not null default 'ACTIVO';

alter table pagos_saldos
    add column if not exists modificado_por text;

alter table pagos_saldos
    add column if not exists modificado_fecha timestamptz;

comment on column pagos_saldos.estado is
'ACTIVO o ANULADO. Un cobro anulado se queda en la tabla para dejar '
'rastro, pero no cuenta en el cuadre, en el balance del mes ni en el '
'abono inicial de su venta.';


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
-- Todos los cobros que ya existían tienen que quedar en ACTIVO.
select count(*)                                    as cobros,
       count(*) filter (where estado = 'ACTIVO')   as activos,
       count(*) filter (where estado <> 'ACTIVO')  as otros
  from pagos_saldos;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Solo si todavía no se ha anulado ningún cobro: si ya hay alguno
-- ANULADO, quitar la columna lo devolvería a contar como si nada.
--
--   alter table pagos_saldos drop column if exists modificado_fecha;
--   alter table pagos_saldos drop column if exists modificado_por;
--   alter table pagos_saldos drop column if exists estado;
