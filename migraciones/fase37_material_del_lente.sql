-- =====================================================================
-- Fase 37: el material del lente en el control de calidad
-- =====================================================================
--
-- El formato de control de calidad de Dirección Científica lleva, por
-- trabajo: fecha de ingreso y de salida, factura, fórmula pedida,
-- laboratorio, registro sanitario, lote, lensometría, MATERIAL y si se
-- aprobó.
--
--   control_calidad.material     Policarbonato, CR-39, 1.60, 1.67, 1.74
--                                (o el que se escriba)
--
--   control_calidad.resultado    puede quedar vacío: el lote y el
--                                material se pueden anotar antes de
--                                revisar el lente (desde Control de
--                                Trabajos o desde el formato). Al
--                                revisarlo, esa misma fila pasa a
--                                CUMPLE o NO CUMPLE.
--
-- La regla de los dos valores sigue igual: un resultado, si lo hay, es
-- CUMPLE o NO CUMPLE (una regla «check» deja pasar el vacío).
--
-- Ninguna fila existente cambia.
-- ---------------------------------------------------------------------

alter table control_calidad
  add column if not exists material text;

alter table control_calidad
  alter column resultado drop not null;

comment on column control_calidad.material is
'Material del lente: Policarbonato, CR-39, 1.60, 1.67, 1.74 u otro.';
comment on column control_calidad.resultado is
'CUMPLE o NO CUMPLE; vacío mientras el lente no se ha revisado (lote o '
'material anotados antes).';


-- ---------------------------------------------------------------------
-- Comprobación
-- ---------------------------------------------------------------------
-- select column_name, is_nullable from information_schema.columns
--  where table_name = 'control_calidad' and column_name in ('material', 'resultado');
