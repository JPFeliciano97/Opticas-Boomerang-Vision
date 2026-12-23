-- =====================================================================
-- Fase 41: el fabricante y los nombres comerciales de cada laboratorio
-- =====================================================================
--
-- Cada laboratorio trabaja con un solo fabricante (uno a uno), y sus
-- lentes salen con unos pocos nombres comerciales. Se anotan una vez, en
-- Configuración › Laboratorios, y la ventana del control de calidad los
-- pone solos: el fabricante ya elegido y los nombres comerciales para
-- escoger, en vez de escribirlos en cada trabajo.
--
--   laboratorios.fabricante            quién fabrica sus lentes (Essilor, Hoya...).
--   laboratorios.nombres_comerciales   los nombres comerciales más usados
--                                      de ese laboratorio (lista JSON).
--
-- El domicilio de cada fabricante sigue en la configuración (clave
-- «fabricantes_lentes»), una sola vez por fabricante.
--
-- Solo columnas nuevas, vacías: nada existente cambia.
-- ---------------------------------------------------------------------

alter table laboratorios add column if not exists fabricante text;
alter table laboratorios add column if not exists nombres_comerciales jsonb not null default '[]'::jsonb;


-- ---------------------------------------------------------------------
-- Comprobación: las dos columnas, vacías.
-- ---------------------------------------------------------------------
-- select count(*) filter (where fabricante is not null),
--        count(*) filter (where jsonb_array_length(nombres_comerciales) > 0) from laboratorios;
