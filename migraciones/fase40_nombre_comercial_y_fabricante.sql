-- =====================================================================
-- Fase 40: el nombre comercial del lente y su fabricante
-- =====================================================================
--
-- La Resolución 4396 de 2008 (anexo técnico 1, numeral 8.2) pide que de
-- cada insumo quede, además del lote, el proveedor y el registro
-- sanitario:
--   a) el nombre con que ha sido designado el producto (el nombre
--      comercial del lente: «Varilux Comfort», «Crizal Sapphire»...);
--   g) el nombre y domicilio del fabricante.
--
--   control_calidad.nombre_comercial   el nombre comercial del lente.
--   control_calidad.fabricante         quién lo fabrica (Essilor, Hoya...).
--
-- El domicilio de cada fabricante se anota una sola vez, en la
-- configuración (clave «fabricantes_lentes»), no en cada trabajo.
--
-- Solo columnas nuevas, vacías: nada existente cambia.
-- ---------------------------------------------------------------------

alter table control_calidad add column if not exists nombre_comercial text;
alter table control_calidad add column if not exists fabricante text;


-- ---------------------------------------------------------------------
-- Comprobación: las dos columnas, vacías.
-- ---------------------------------------------------------------------
-- select count(*) filter (where nombre_comercial is not null),
--        count(*) filter (where fabricante is not null) from control_calidad;
