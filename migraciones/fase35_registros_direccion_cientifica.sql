-- =====================================================================
-- Fase 35: los registros que la dirección científica lleva a mano
-- =====================================================================
--
--   tecnovigilancia        eventos e incidentes adversos con un dispositivo
--                          médico (lente, montura, lente de contacto...).
--                          Los serios se reportan al INVIMA en 72 horas; los
--                          no serios, en el reporte trimestral (Resolución
--                          4816 de 2008).
--   quejas                 quejas, reclamos, garantías, peticiones,
--                          sugerencias y felicitaciones, con su respuesta.
--   equipos                lensómetro, autorrefractómetro, foróptero...
--   mantenimientos_equipo  cada calibración o mantenimiento de un equipo:
--                          su hoja de vida.
--   capacitaciones         lo que se le enseñó al personal, a quién y cuándo.
--
-- Solo tablas nuevas: nada existente cambia. Igual que las demás, con RLS
-- y sin políticas: la app entra con su clave de servidor; desde fuera, nada.
-- ---------------------------------------------------------------------

create table if not exists tecnovigilancia (
    id                       bigint generated always as identity primary key,
    fecha_evento             date not null,
    fecha_deteccion          date,
    numero_factura           text,
    paciente_documento       text,
    paciente_nombre          text,
    dispositivo              text,
    laboratorio              text,
    registro_sanitario       text,
    lote                     text,
    clasificacion            text not null,
    descripcion              text not null,
    acciones                 text,
    reportado_invima         boolean not null default false,
    fecha_reporte            date,
    estado                   text not null default 'ABIERTO',
    registrado_por           text,
    creado                   timestamptz not null default now(),
    modificado_por           text,
    modificado_fecha         timestamptz
);
create index if not exists tecnovigilancia_fecha on tecnovigilancia (fecha_evento desc);

create table if not exists quejas (
    id                       bigint generated always as identity primary key,
    fecha                    date not null,
    tipo                     text not null,
    numero_factura           text,
    paciente_documento       text,
    paciente_nombre          text,
    celular                  text,
    descripcion              text not null,
    respuesta                text,
    estado                   text not null default 'ABIERTA',
    fecha_cierre             date,
    registrado_por           text,
    creado                   timestamptz not null default now(),
    modificado_por           text,
    modificado_fecha         timestamptz
);
create index if not exists quejas_fecha on quejas (fecha desc);

create table if not exists equipos (
    id                       bigint generated always as identity primary key,
    nombre                   text not null,
    marca                    text,
    modelo                   text,
    serie                    text,
    registro_sanitario       text,
    periodicidad_meses       integer not null default 12,
    activo                   boolean not null default true,
    creado                   timestamptz not null default now(),
    modificado_por           text,
    modificado_fecha         timestamptz
);

create table if not exists mantenimientos_equipo (
    id                       bigint generated always as identity primary key,
    equipo_id                bigint not null references equipos (id),
    fecha                    date not null,
    tipo                     text not null,
    realizado_por            text,
    certificado              text,
    observaciones            text,
    registrado_por           text,
    creado                   timestamptz not null default now()
);
create index if not exists mantenimientos_equipo_equipo on mantenimientos_equipo (equipo_id, fecha desc);

create table if not exists capacitaciones (
    id                       bigint generated always as identity primary key,
    fecha                    date not null,
    tema                     text not null,
    capacitador              text,
    asistentes               text,
    horas                    numeric,
    observaciones            text,
    registrado_por           text,
    creado                   timestamptz not null default now()
);
create index if not exists capacitaciones_fecha on capacitaciones (fecha desc);

alter table tecnovigilancia       enable row level security;
alter table quejas                enable row level security;
alter table equipos               enable row level security;
alter table mantenimientos_equipo enable row level security;
alter table capacitaciones        enable row level security;


-- ---------------------------------------------------------------------
-- Comprobación: las cinco tablas, vacías.
-- ---------------------------------------------------------------------
-- select 'tecnovigilancia' t, count(*) from tecnovigilancia union all
-- select 'quejas', count(*) from quejas union all
-- select 'equipos', count(*) from equipos union all
-- select 'mantenimientos_equipo', count(*) from mantenimientos_equipo union all
-- select 'capacitaciones', count(*) from capacitaciones;


-- ---------------------------------------------------------------------
-- Para deshacerlo (se pierde lo anotado en ellas)
-- ---------------------------------------------------------------------
-- drop table if exists mantenimientos_equipo;
-- drop table if exists equipos;
-- drop table if exists capacitaciones;
-- drop table if exists quejas;
-- drop table if exists tecnovigilancia;
