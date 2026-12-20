-- =====================================================================
-- FASE 29 — A quién se le escribió desde el CRM
-- =====================================================================
-- El CRM arma el mensaje de WhatsApp del control anual y del cumpleaños,
-- pero no queda nada de que se mandó: dos personas pueden escribirle al
-- mismo paciente el mismo día, y no hay forma de saber si la campaña
-- trae a alguien de vuelta.
--
-- Esta tabla guarda una fila cada vez que alguien marca «Ya le escribí»:
-- a qué paciente, por qué (control anual o cumpleaños), quién y cuándo.
-- Con eso la app enseña en cada tarjeta si ya se le escribió y cuenta
-- cuántos de los contactados volvieron a consulta.
--
-- Solo CREA una tabla nueva: no toca ningún dato existente. La app
-- funciona con y sin ella: si no existe, el botón no aparece.
--
-- RLS activado y sin políticas, como el resto de tablas.
-- =====================================================================

create table if not exists contactos_crm (
    id                  bigint generated always as identity primary key,
    paciente_documento  text not null,
    motivo              text not null,   -- CONTROL_ANUAL o CUMPLEANOS
    quien               text,
    cuando              timestamptz not null default now()
);

create index if not exists contactos_crm_documento
    on contactos_crm (paciente_documento, cuando desc);
create index if not exists contactos_crm_cuando
    on contactos_crm (cuando desc);

alter table contactos_crm enable row level security;

comment on table contactos_crm is
'Una fila cada vez que alguien marca «Ya le escribí» en el CRM: a qué '
'paciente, por qué motivo, quién y cuándo.';


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
select count(*) as filas from contactos_crm;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Se pierde todo lo anotado hasta ese momento.
--
--   drop table if exists contactos_crm;
