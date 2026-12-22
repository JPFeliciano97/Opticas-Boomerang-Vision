-- =====================================================================
-- Fase 36: lo que el RIPS pide y la app no guardaba
-- =====================================================================
--
-- Resolución 948 de 2026, Documento Técnico 1 (versión 001):
--
--   pacientes.cod_municipio_residencia   código DANE de 5 dígitos del
--                                        municipio donde vive (campo U07;
--                                        obligatorio si vive en Colombia).
--   pacientes.zona_residencia            urbana o rural, con el código de
--                                        la tabla ZonaVersion2 (campo U08).
--   historias_clinicas.valor_consulta    lo que pagó el paciente por la
--                                        consulta (campo C17: en el RIPS
--                                        sin factura va el valor pagado).
--                                        Sin anotar cuenta como 0: la
--                                        consulta es gratis con las gafas.
--   rips_reportados                      cada RIPS que se generó: el mes,
--                                        cuántas consultas, quién y cuándo,
--                                        y el código CUV si el Ministerio
--                                        lo validó.
--
-- Solo se añade: ninguna fila existente cambia.
-- ---------------------------------------------------------------------

alter table pacientes
  add column if not exists cod_municipio_residencia text,
  add column if not exists zona_residencia text;

alter table historias_clinicas
  add column if not exists valor_consulta numeric;

create table if not exists rips_reportados (
    id              bigint generated always as identity primary key,
    periodo         text not null,          -- AAAA-MM
    consultas       integer not null,
    usuarios        integer not null,
    generado_por    text,
    generado        timestamptz not null default now(),
    cuv             text,
    observaciones   text
);
alter table rips_reportados enable row level security;


-- ---------------------------------------------------------------------
-- Para deshacerlo
-- ---------------------------------------------------------------------
-- drop table if exists rips_reportados;
-- alter table historias_clinicas drop column if exists valor_consulta;
-- alter table pacientes drop column if exists cod_municipio_residencia,
--   drop column if exists zona_residencia;
