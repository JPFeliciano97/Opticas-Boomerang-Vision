-- =====================================================================
-- FASE 26 — La ocupación y la dirección que estaban en el Excel viejo
-- =====================================================================
-- La hoja HISTORIAS CLINICAS de NUEVO_REGISTRO.xlsx trae, en cada
-- visita, la ocupación y la dirección del paciente. En la base esos dos
-- campos estaban casi siempre vacíos: de 2.830 fichas, 2.736 sin
-- ocupación y 2.714 sin dirección.
--
-- El Excel NO está en el repositorio ni puede estarlo: lleva datos
-- personales y clínicos. Quien lo tiene lo pasa al script
-- `tools/importar_excel_historias.py`, que lo lee, lo limpia y lo deja
-- en la tabla de paso. Este fichero es solo el SQL.
--
-- ORDEN DE EJECUCIÓN
-- ------------------
--   1. El PASO 1 de aquí abajo (crear las dos tablas).
--   2. python3 tools/importar_excel_historias.py <ruta al xlsx> --escribir
--   3. El PASO 2 de aquí abajo (rellenar las fichas).
--
-- QUÉ SE LIMPIA Y QUÉ NO
-- ----------------------
-- La tabla de paso guarda DOS versiones: `ocupacion` tal como está
-- escrita en el Excel, que no se toca nunca, y `ocupacion_limpia`, que
-- es la que entra en la ficha. La limpieza quita la edad pegada
-- ("25 AÑOS, OPERARIO"), expande las abreviaturas de la casa
-- (EST->ESTUDIANTE, AUX->AUXILIAR, IND->INDEPENDIENTE) y corrige
-- erratas.
--
-- Lo importante es lo que NO corrige: una palabra solo se arregla si el
-- cambio es INTERIOR. Si la diferencia está en la terminación casi
-- nunca es una errata sino otra palabra, y corregirla es inventar:
-- SOLDADO/SOLDADOR (un grado militar no es un soldador),
-- PSICOLOGIA/PSICOLOGA (estudiar psicología no es serlo),
-- GUARDIA/GUARDA, SISTEMA/SISTEMAS, y sobre todo CONTADOR/CONTADORA y
-- ENFERMERO/ENFERMERA, porque eso es cambiarle el género a la persona.
--
-- Resultado al correrlo: 2.484 documentos con algo aprovechable, 249
-- ocupaciones limpiadas (de ellas 30 erratas de verdad), 2.397 fichas
-- rellenadas. Las fichas con ocupación pasan de 94 a 2.301 y las que
-- tienen dirección de 116 a 1.666.
--
-- NO SE PISA NADA
-- ---------------
-- Solo se rellenan los campos VACÍOS. Lo que alguien escribió en el
-- sistema es más nuevo que el Excel y manda. Comprobado al aplicarlo:
-- 0 ocupaciones y 0 direcciones pisadas.
-- =====================================================================


-- =====================================================================
-- PASO 1 — La tabla de paso y la de respaldo
-- =====================================================================
create table if not exists importado_excel_historias (
    documento        text primary key,
    ocupacion        text,          -- tal como está en el Excel
    direccion        text,
    ocupacion_limpia text,          -- la que entra en la ficha
    cargado_el       timestamptz not null default now()
);

alter table importado_excel_historias enable row level security;

comment on table importado_excel_historias is
'Ocupación y dirección sacadas de la hoja HISTORIAS CLINICAS del Excel '
'NUEVO_REGISTRO.xlsx. Se conserva para poder comprobar y deshacer.';

comment on column importado_excel_historias.ocupacion is
'La ocupación TAL COMO está escrita en el Excel. No se toca.';

comment on column importado_excel_historias.ocupacion_limpia is
'La misma, con la edad quitada, las abreviaturas expandidas y las '
'erratas corregidas. Solo se corrige una palabra cuando el cambio es '
'INTERIOR, y nunca se cambia el género.';

create table if not exists respaldo_fase26_rellenados (
    documento       text primary key,
    ocupacion_antes text,
    direccion_antes text,
    rellenado_el    timestamptz not null default now()
);

alter table respaldo_fase26_rellenados enable row level security;

comment on table respaldo_fase26_rellenados is
'Qué tenía cada ficha ANTES de que la fase 26 le rellenara la ocupación '
'o la dirección.';


-- =====================================================================
-- PASO 2 — Rellenar las fichas (después de correr el script)
-- =====================================================================

-- Lo que quedó siendo solo una edad no es una ocupación.
update importado_excel_historias
   set ocupacion_limpia = null
 where ocupacion_limpia ~ '^[0-9,. ]*A+[ÑN]OS?[0-9,. ]*$';

-- Qué había antes, para poder deshacerlo.
insert into respaldo_fase26_rellenados (documento, ocupacion_antes, direccion_antes)
select p.documento, p.ocupacion, p.direccion
  from pacientes p
  join importado_excel_historias i on i.documento = p.documento
 where (nullif(trim(coalesce(p.ocupacion,'')),'') is null and i.ocupacion_limpia is not null)
    or (nullif(trim(coalesce(p.direccion,'')),'') is null and i.direccion is not null)
on conflict (documento) do nothing;

-- El coalesce es lo que impide pisar: si la ficha ya tenía algo, se
-- queda con lo suyo.
update pacientes p
   set ocupacion = coalesce(nullif(trim(coalesce(p.ocupacion,'')),''), i.ocupacion_limpia),
       direccion = coalesce(nullif(trim(coalesce(p.direccion,'')),''), i.direccion),
       modificado_por = 'Migración fase 26',
       modificado_fecha = now()
  from importado_excel_historias i
 where i.documento = p.documento
   and ((nullif(trim(coalesce(p.ocupacion,'')),'') is null and i.ocupacion_limpia is not null)
     or (nullif(trim(coalesce(p.direccion,'')),'') is null and i.direccion is not null));


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
select (select count(*) from pacientes)                                            as fichas,
       (select count(*) from pacientes
         where nullif(trim(coalesce(ocupacion,'')),'') is not null)                 as con_ocupacion,
       (select count(*) from pacientes
         where nullif(trim(coalesce(direccion,'')),'') is not null)                 as con_direccion,
       (select count(*) from pacientes where modificado_por = 'Migración fase 26')  as rellenadas,
       (select count(*) from importado_excel_historias)                             as en_la_tabla_de_paso,
       (select count(*) from importado_excel_historias i
         where not exists (select 1 from pacientes p where p.documento = i.documento))
                                                                                    as del_excel_sin_ficha;

-- Nada de lo que ya existía puede haber cambiado. Las dos tienen que dar 0.
select count(*) filter (where nullif(trim(coalesce(r.ocupacion_antes,'')),'') is not null
                          and p.ocupacion is distinct from r.ocupacion_antes) as ocupaciones_pisadas,
       count(*) filter (where nullif(trim(coalesce(r.direccion_antes,'')),'') is not null
                          and p.direccion is distinct from r.direccion_antes) as direcciones_pisadas
  from respaldo_fase26_rellenados r
  join pacientes p on p.documento = r.documento;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Devuelve cada ficha a lo que tenía (que era vacío en todas las que se
-- rellenaron); la tabla de paso se queda, por si hay que mirarla.
--
--   update pacientes p
--      set ocupacion = r.ocupacion_antes,
--          direccion = r.direccion_antes
--     from respaldo_fase26_rellenados r
--    where p.documento = r.documento
--      and p.modificado_por = 'Migración fase 26';
