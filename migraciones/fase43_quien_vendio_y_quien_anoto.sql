-- =====================================================================
-- Fase 43: quién hizo cada venta y quién anotó cada gasto
-- =====================================================================
--
-- La app la usan seis personas. Los cobros de saldo ya guardan quién los
-- recibió (pagos_saldos.recibido_por) y los movimientos de inventario
-- quién los hizo (registrado_por), pero las ventas y los gastos no: si la
-- caja no cuadra, no había cómo saber quién anotó qué.
--
--   ventas_facturacion.vendido_por   el usuario que registró la venta.
--   gastos_caja.registrado_por       el usuario que anotó el gasto.
--
-- Se llenan desde ahora, en cada venta y gasto nuevo. Las filas de antes
-- se quedan vacías (no se sabe quién las hizo y no se inventa).
--
-- Solo columnas nuevas, vacías: nada existente cambia.
-- ---------------------------------------------------------------------

alter table ventas_facturacion add column if not exists vendido_por text;
alter table gastos_caja add column if not exists registrado_por text;


-- ---------------------------------------------------------------------
-- Comprobación: las dos columnas, vacías.
-- ---------------------------------------------------------------------
-- select count(vendido_por) from ventas_facturacion;
-- select count(registrado_por) from gastos_caja;
