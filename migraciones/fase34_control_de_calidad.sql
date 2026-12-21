-- =====================================================================
-- Fase 34: control de calidad de los lentes
-- =====================================================================
--
-- Antes de entregar unas gafas se comprueba que el lente que llegó del
-- laboratorio es el que se pidió, y se deja constancia con el registro
-- sanitario del lente y su lote: así un lente defectuoso se puede
-- rastrear hasta el laboratorio (Decreto 1030 de 2007, Resolución 4396
-- de 2008, tecnovigilancia de la Resolución 4816 de 2008).
--
--   laboratorios.registro_sanitario   uno por laboratorio: se anota una
--                                      vez en Configuración › Laboratorios
--
--   control_calidad                   una fila por cada revisión de un
--                                      trabajo. Si no cumple, el trabajo
--                                      vuelve al laboratorio y la fila
--                                      queda (los rechazos se cuentan);
--                                      al volver, se revisa otra vez.
--
-- El registro sanitario se COPIA en cada fila: si el laboratorio cambia
-- de registro, los formatos ya hechos siguen diciendo el que tenía el
-- lente que se entregó.
--
-- Solo se añade: ninguna fila existente cambia.
-- ---------------------------------------------------------------------

alter table laboratorios
  add column if not exists registro_sanitario text;

create table if not exists control_calidad (
    id                  bigint generated always as identity primary key,
    numero_factura      text not null,
    laboratorio         text,
    registro_sanitario  text,
    lote                text,
    resultado           text not null check (resultado in ('CUMPLE', 'NO CUMPLE')),
    motivo              text,
    verificado_por      text,
    fecha               timestamptz not null default now()
);
create index if not exists control_calidad_factura
    on control_calidad (numero_factura, fecha desc);
create index if not exists control_calidad_fecha
    on control_calidad (fecha desc);
-- Igual que las demás tablas: la app entra con su clave de servidor;
-- desde fuera, nada.
alter table control_calidad enable row level security;
comment on table control_calidad is
'Una fila por cada revisión de un trabajo antes de entregarlo: lote y '
'registro sanitario del lente, si cumple o no y por qué, quién y cuándo.';


-- ---------------------------------------------------------------------
-- Comprobación
-- ---------------------------------------------------------------------
-- select count(*) from control_calidad;
-- select column_name from information_schema.columns
--  where table_name = 'laboratorios' and column_name = 'registro_sanitario';


-- ---------------------------------------------------------------------
-- Para deshacerlo (se pierden los controles anotados)
-- ---------------------------------------------------------------------
-- drop table if exists control_calidad;
-- alter table laboratorios drop column if exists registro_sanitario;
