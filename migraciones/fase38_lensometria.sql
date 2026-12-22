-- =====================================================================
-- Fase 38: la lensometría del control de calidad
-- =====================================================================
--
-- En el formato de control de calidad, la lensometría es por defecto la
-- misma fórmula solicitada. Si el lente midió distinto, se corrige en
-- Dirección Científica › Control de calidad y se guarda aquí.
--
--   control_calidad.lensometria   vacía = igual a la fórmula solicitada
--                                 (sigue a la fórmula de la factura);
--                                 con texto = lo que midió el lente
--
-- Solo se añade: ninguna fila existente cambia.
-- ---------------------------------------------------------------------

alter table control_calidad
  add column if not exists lensometria text;

comment on column control_calidad.lensometria is
'Lo que midió el lente en el lensómetro, si difiere de la fórmula '
'solicitada; vacía = igual a la fórmula.';


-- ---------------------------------------------------------------------
-- Comprobación
-- ---------------------------------------------------------------------
-- select column_name from information_schema.columns
--  where table_name = 'control_calidad' and column_name = 'lensometria';
