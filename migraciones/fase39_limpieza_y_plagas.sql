-- =====================================================================
-- Fase 39: el registro de limpieza y desinfección, y el de control de plagas
-- =====================================================================
--
-- La Resolución 4396 de 2008 (anexo técnico 1, numeral 3) pide:
--   e) un programa de limpieza y desinfección «el cual se registrará con
--      las observaciones a que haya lugar para facilitar su verificación»;
--   g) un programa de control de plagas «llevando registro de su
--      cumplimiento».
--
--   saneamiento   cada limpieza y desinfección (fecha, áreas, productos,
--                 quién la hizo) y cada control de plagas (fecha, empresa,
--                 N° de certificado).
--
-- Solo una tabla nueva: nada existente cambia. Igual que las demás, con
-- RLS y sin políticas: la app entra con su clave de servidor; desde
-- fuera, nada.
-- ---------------------------------------------------------------------

create table if not exists saneamiento (
    id                       bigint generated always as identity primary key,
    fecha                    date not null,
    tipo                     text not null,
    areas                    text,
    productos                text,
    realizado_por            text,
    certificado              text,
    observaciones            text,
    registrado_por           text,
    creado                   timestamptz not null default now()
);
create index if not exists saneamiento_tipo_fecha on saneamiento (tipo, fecha desc);

alter table saneamiento enable row level security;


-- ---------------------------------------------------------------------
-- Comprobación: la tabla, vacía.
-- ---------------------------------------------------------------------
-- select count(*) from saneamiento;
