-- =====================================================================
-- Fase 32: quitar la restricción duplicada del número de factura
-- =====================================================================
--
-- En la fase 4 se añadió ventas_facturacion_numero_unico (unique sobre
-- numero_factura) para que Postgres rechazara una factura repetida. Pero
-- numero_factura ya es la CLAVE PRIMARIA (ventas_facturacion_pkey), que
-- también es única: las dos vigilaban exactamente lo mismo.
--
-- El revisor de rendimiento de Supabase lo marcaba como «índice
-- duplicado»: dos índices idénticos que se actualizan en cada factura que
-- se guarda, y 400 kB de más. Se quita el de la fase 4; la clave primaria
-- sigue rechazando un número repetido igual que antes.
--
-- La app no depende del nombre de la restricción: comprueba el duplicado
-- antes de guardar y, si Postgres lo rechaza, muestra el error tal cual.
-- ---------------------------------------------------------------------

alter table ventas_facturacion
  drop constraint if exists ventas_facturacion_numero_unico;


-- ---------------------------------------------------------------------
-- Comprobación: debe quedar solo la clave primaria sobre numero_factura.
-- ---------------------------------------------------------------------
-- select conname, contype, pg_get_constraintdef(oid)
--   from pg_constraint
--  where conrelid = 'ventas_facturacion'::regclass
--    and contype in ('p', 'u');


-- ---------------------------------------------------------------------
-- Para deshacerlo
-- ---------------------------------------------------------------------
-- alter table ventas_facturacion
--   add constraint ventas_facturacion_numero_unico unique (numero_factura);
