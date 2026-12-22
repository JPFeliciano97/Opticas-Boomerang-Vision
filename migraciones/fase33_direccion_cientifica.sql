-- =====================================================================
-- Fase 33: lo que la historia clínica debe guardar y aún no guardaba
-- =====================================================================
--
-- La Resolución 1995 de 1999 pide en la identificación del paciente el
-- sexo y el estado civil, y en la historia quién atendió, el examen
-- (la agudeza visual) y el diagnóstico. Los RIPS (Resolución 948 de
-- 2026) piden además el tipo de documento, el sexo, el diagnóstico
-- principal en CIE-10 y el profesional que atendió.
--
-- Todo son columnas NUEVAS y opcionales: ninguna fila cambia, nada se
-- borra, y la app sigue funcionando igual mientras no existan (mira si
-- la columna está antes de usarla).
--
--   pacientes            tipo_documento   CC, TI, RC, CE, PA, PT, PE, DE
--                        sexo             F (femenino), M (masculino),
--                                         I (indeterminado), como en RIPS
--                        estado_civil     SOLTERO(A), CASADO(A), ...
--
--   historias_clinicas   profesional          nombre de quien atendió
--                        profesional_usuario  su usuario en usuarios_app
--                        av_sc_od, av_sc_oi   agudeza visual de lejos sin
--                                             corrección
--                        av_od, av_oi         de lejos con la fórmula
--                                             (los mismos nombres que en
--                                             ventas_facturacion)
--                        av_cerca_od, av_cerca_oi  de cerca con la fórmula
--                        diagnostico          códigos CIE-10 separados por
--                                             coma, el principal primero
--
--   usuarios_app         nombre_profesional   nombre completo para la
--                                             receta
--                        tarjeta_profesional  T.P. para la receta y los RIPS
-- ---------------------------------------------------------------------

alter table pacientes
  add column if not exists tipo_documento text,
  add column if not exists sexo text,
  add column if not exists estado_civil text;

alter table historias_clinicas
  add column if not exists profesional text,
  add column if not exists profesional_usuario text,
  add column if not exists av_sc_od text,
  add column if not exists av_sc_oi text,
  add column if not exists av_od text,
  add column if not exists av_oi text,
  add column if not exists av_cerca_od text,
  add column if not exists av_cerca_oi text,
  add column if not exists diagnostico text;

alter table usuarios_app
  add column if not exists nombre_profesional text,
  add column if not exists tarjeta_profesional text;


-- ---------------------------------------------------------------------
-- Comprobación: deben salir las 14 columnas.
-- ---------------------------------------------------------------------
-- select table_name, column_name
--   from information_schema.columns
--  where table_schema = 'public'
--    and (table_name, column_name) in (
--      ('pacientes','tipo_documento'), ('pacientes','sexo'), ('pacientes','estado_civil'),
--      ('historias_clinicas','profesional'), ('historias_clinicas','profesional_usuario'),
--      ('historias_clinicas','av_sc_od'), ('historias_clinicas','av_sc_oi'),
--      ('historias_clinicas','av_od'), ('historias_clinicas','av_oi'),
--      ('historias_clinicas','av_cerca_od'), ('historias_clinicas','av_cerca_oi'),
--      ('historias_clinicas','diagnostico'),
--      ('usuarios_app','nombre_profesional'), ('usuarios_app','tarjeta_profesional'));


-- ---------------------------------------------------------------------
-- Para deshacerlo (se pierde lo que se haya anotado en esas columnas)
-- ---------------------------------------------------------------------
-- alter table pacientes drop column if exists tipo_documento,
--   drop column if exists sexo, drop column if exists estado_civil;
-- alter table historias_clinicas drop column if exists profesional,
--   drop column if exists profesional_usuario, drop column if exists av_sc_od,
--   drop column if exists av_sc_oi, drop column if exists av_od,
--   drop column if exists av_oi, drop column if exists av_cerca_od,
--   drop column if exists av_cerca_oi, drop column if exists diagnostico;
-- alter table usuarios_app drop column if exists nombre_profesional,
--   drop column if exists tarjeta_profesional;
