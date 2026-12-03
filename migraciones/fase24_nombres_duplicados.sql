-- =====================================================================
-- FASE 24 — Las cédulas bajo las que aparecen VARIOS nombres distintos
-- =====================================================================
-- La fase 23 creó 2.573 fichas de pacientes a partir de las historias
-- clínicas, y dejó fuera 161 documentos a propósito: bajo cada uno de
-- esos aparecían dos o más nombres distintos. Elegir uno a ciegas habría
-- sido PEOR que no crear la ficha, porque el nombre de la ficha manda
-- sobre el de la historia en el CRM: un nombre equivocado empieza a
-- tapar el correcto en todas las pantallas.
--
-- Bajo una misma cédula pueden pasar dos cosas muy distintas:
--
--   · el mismo nombre escrito de dos maneras -- un apellido que en una
--     historia está y en otra no, una letra de más; o
--   · personas distintas, con la cédula arrastrada al importar el Excel
--     del cuaderno viejo -- ya se vio un documento con tres personas.
--
-- Esta migración no decide nada por su cuenta: crea la tabla donde vive
-- la decisión, la llena con los casos, y crea las fichas SOLO de los que
-- ya estén marcados como la misma persona.
--
-- POR QUÉ EL REPOSITORIO NO LLEVA LA LISTA
-- ----------------------------------------
-- La primera versión de este fichero traía los 85 documentos y sus
-- nombres escritos a mano. Eso es meter datos de pacientes al
-- repositorio, que es justo lo que no puede pasar. Así que la lista vive
-- en la base de datos y aquí solo está el SQL: los nombres se eligen con
-- SQL, y quién es la misma persona lo marca
-- `tools/clasificar_nombres_duplicados.py`, que usa la MISMA función que
-- usa la aplicación (`nombres_son_la_misma_persona`, en
-- nucleo/nombres.py).
--
-- ORDEN DE EJECUCIÓN
-- ------------------
--   1. Los pasos 1 y 2 de aquí abajo (crear la tabla y llenarla).
--   2. python3 tools/clasificar_nombres_duplicados.py --escribir
--   3. El paso 3 de aquí abajo (crear las fichas).
--
-- Lo que salió al correrlo: 85 la misma persona, 76 por decidir. De los
-- 85 se crearon 85 fichas (83 con celular). Los documentos con historia
-- y sin ficha bajaron de 166 a 81: los 76 por decidir, más 5 cuyo
-- "nombre" no parece un nombre.
--
-- SE PUEDE DESHACER
-- -----------------
-- Lo creado queda apuntado en `respaldo_fichas_creadas` y sellado con
-- 'Migración fase 24'. El revert está al final.
-- =====================================================================


-- =====================================================================
-- PASO 1 — La tabla donde vive la decisión
-- =====================================================================
create table if not exists revision_nombres_duplicados (
    documento     text primary key,
    nombres       text        not null,   -- los nombres vistos, separados por ' | '
    cuantos       int         not null,
    decision      text        not null default 'por_decidir',
                  -- 'misma_persona' | 'personas_distintas' | 'por_decidir'
    resuelto_por  text,
    resuelto_el   timestamptz
);

alter table revision_nombres_duplicados enable row level security;

comment on table revision_nombres_duplicados is
'Cédulas con varios nombres en sus historias clínicas. Mientras decision '
'sea por_decidir no se crea ficha: sin ficha, cada historia se muestra con '
'el nombre que trae, que es lo correcto. Lo llena fase24; lo marca '
'tools/clasificar_nombres_duplicados.py o una persona.';


-- =====================================================================
-- PASO 2 — Llenarla con los casos que hay hoy
-- =====================================================================
-- Un documento entra aquí si tiene historia clínica, no tiene ficha, y
-- bajo él aparece más de un nombre distinto.
insert into revision_nombres_duplicados (documento, nombres, cuantos)
select h.paciente_documento,
       string_agg(distinct upper(trim(h.nombre_legado)), ' | '
                  order by upper(trim(h.nombre_legado))),
       count(distinct upper(trim(h.nombre_legado)))
  from historias_clinicas h
  left join pacientes p on p.documento = h.paciente_documento
 where p.documento is null
   and h.paciente_documento is not null
   and trim(h.paciente_documento) <> ''
   and nullif(trim(coalesce(h.nombre_legado, '')), '') is not null
 group by h.paciente_documento
having count(distinct upper(trim(h.nombre_legado))) > 1
on conflict (documento) do nothing;


-- =====================================================================
-- PASO 3 — Las fichas de los que ya están marcados como la misma persona
-- =====================================================================
-- (correr DESPUÉS de tools/clasificar_nombres_duplicados.py --escribir)
--
-- De los nombres de cada persona se queda el que tiene MÁS APELLIDOS: un
-- apellido de más es información, una abreviatura es información
-- perdida. A igualdad de palabras se queda el de la historia MÁS
-- RECIENTE, que es la última vez que alguien escribió ese nombre
-- mirando al paciente. Y a igualdad de fecha, por orden alfabético, para
-- que el resultado no dependa de cómo vinieran ordenados los datos.
--
-- Hay que decirlo claro: en unos 17 de los 85 las dos formas tienen el
-- mismo número de palabras y UNA SOLA visita cada una, así que no hay
-- manera de saber cuál ortografía es la correcta. La ficha se crea igual
-- -- estar en el Directorio con una letra mal vale más que no estar -- y
-- esos casos quedan para corregir a mano. Son nombres, no cifras: un
-- apellido con una letra cambiada no rompe nada.
with candidatos as (
    select r.documento,
           upper(trim(h.nombre_legado)) as nombre,
           h.fecha,
           row_number() over (
               partition by r.documento
               order by array_length(
                            regexp_split_to_array(
                                trim(upper(h.nombre_legado)), '\s+'), 1) desc,
                        h.fecha desc nulls last,
                        upper(trim(h.nombre_legado))
           ) as n
      from revision_nombres_duplicados r
      join historias_clinicas h on h.paciente_documento = r.documento
     where r.decision = 'misma_persona'
       and nullif(trim(coalesce(h.nombre_legado, '')), '') is not null
),
elegidos as (
    select documento, nombre from candidatos where n = 1
),
celulares as (
    -- El celular más reciente de cada persona, y solo si tiene forma de
    -- celular colombiano: un número equivocado es peor que ninguno,
    -- porque el CRM manda WhatsApp a ese número.
    select doc, cel
      from (
            select h.paciente_documento as doc,
                   nullif(trim(coalesce(h.celular_legado, '')), '') as cel,
                   row_number() over (partition by h.paciente_documento
                                      order by h.fecha desc nulls last) as n
              from historias_clinicas h
              join elegidos e on e.documento = h.paciente_documento
             where nullif(trim(coalesce(h.celular_legado, '')), '')
                   ~ '^3[0-9]{9}$'
           ) t
     where n = 1
),
insertadas as (
    insert into pacientes (documento, nombre_completo, celular,
                           habeas_data, modificado_por, modificado_fecha)
    select e.documento, e.nombre, c.cel,
           false, 'Migración fase 24', now()
      from elegidos e
      left join celulares c on c.doc = e.documento
     where not exists (select 1 from pacientes p
                        where p.documento = e.documento)
    returning documento, nombre_completo, celular
)
insert into respaldo_fichas_creadas (documento, nombre, celular)
select documento, nombre_completo, celular from insertadas
on conflict (documento) do nothing;


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
-- Lo que salió al correrlo: 161 casos (85 misma_persona, 76 por_decidir),
-- 85 fichas nuevas con 83 celulares, y los documentos con historia y sin
-- ficha bajando de 166 a 81.
select (select count(*) from revision_nombres_duplicados)      as casos,
       (select count(*) from revision_nombres_duplicados
         where decision = 'misma_persona')                     as misma_persona,
       (select count(*) from revision_nombres_duplicados
         where decision = 'por_decidir')                       as por_decidir,
       (select count(*) from pacientes
         where modificado_por = 'Migración fase 24')           as creadas_fase24,
       (select count(*) from pacientes
         where modificado_por = 'Migración fase 24'
           and celular is not null)                            as con_celular,
       (select count(*) from pacientes)                        as fichas_totales,
       (select count(distinct h.paciente_documento)
          from historias_clinicas h
          left join pacientes p on p.documento = h.paciente_documento
         where p.documento is null
           and h.paciente_documento is not null
           and trim(h.paciente_documento) <> '')               as siguen_sin_ficha;

-- Ninguna ficha de la fase 24 debe quedar con un nombre que no estaba en
-- las historias de ese mismo documento. Tiene que dar 0.
select count(*) as fichas_con_nombre_inventado
  from pacientes p
 where p.modificado_por = 'Migración fase 24'
   and not exists (
        select 1 from historias_clinicas h
         where h.paciente_documento = p.documento
           and upper(trim(h.nombre_legado)) = upper(trim(p.nombre_completo)));


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Borra solo las fichas que creó ESTA migración; la tabla de revisión y
-- las fichas de la fase 23 se quedan.
--
--   delete from pacientes p
--    using respaldo_fichas_creadas r
--    where p.documento = r.documento
--      and p.modificado_por = 'Migración fase 24';
--
-- Y para volver a dejar los 85 sin decidir:
--
--   update revision_nombres_duplicados
--      set decision = 'por_decidir', resuelto_por = null, resuelto_el = null
--    where decision = 'misma_persona';
