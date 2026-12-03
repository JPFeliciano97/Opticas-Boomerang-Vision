-- =====================================================================
-- FASE 23 — Crear la ficha de los pacientes que solo existían en sus
--           historias clínicas
-- =====================================================================
-- EL PROBLEMA
-- -----------
-- La tabla `pacientes` tenía 168 fichas. Los documentos con historia
-- clínica son 2.854. O sea: 2.739 personas atendidas por la óptica no
-- tenían ficha -- su nombre y su celular vivían solo dentro de las
-- historias migradas, en `nombre_legado` y `celular_legado`.
--
-- Eso no es un detalle de orden. Es por qué:
--   · el Directorio mostraba 168 personas en vez de 2.854;
--   · los cumpleaños solo podían cubrir a esas 168;
--   · el Control Anual funciona a base de un parche, leyendo el nombre
--     de la historia cuando no encuentra ficha.
--
-- LO QUE HACE ESTA MIGRACIÓN
-- --------------------------
-- Crea la ficha de los 2.573 documentos cuyo nombre se puede recuperar
-- SIN AMBIGÜEDAD, con el nombre y el celular que ya están en sus
-- historias. No inventa nada: solo mueve a su sitio un dato que ya
-- estaba en la base.
--
-- Qué se queda FUERA, a propósito (166 documentos):
--
--   · 161 porque bajo esa misma cédula aparecen VARIOS nombres
--     distintos. Pueden ser el mismo nombre escrito de dos maneras, o
--     pueden ser personas distintas con la cédula arrastrada al
--     importar el Excel (eso ya se vio: tres personas bajo un
--     documento). Elegir uno sería peor que no crear la ficha: el
--     nombre de la ficha MANDA sobre el de la historia en el CRM, así
--     que un nombre equivocado empezaría a tapar el correcto. Se
--     resuelven a mano o con la lógica de nombres de la aplicación
--     (`nombres_son_la_misma_persona`), que esto en SQL no puede hacer.
--   · 5 porque el nombre no parece un nombre (lleva dígitos, tiene
--     menos de seis letras o es una sola palabra).
--
-- Del celular solo se toma el que tiene forma de celular colombiano
-- (diez dígitos empezando por 3) y el más reciente de la persona. Un
-- celular equivocado es peor que ninguno: el CRM manda WhatsApp a ese
-- número.
--
-- La ficha se crea con habeas_data = false, que es la verdad: esas
-- personas no han firmado la autorización en el sistema. El consultorio
-- la pedirá la próxima vez que vengan.
--
-- SE PUEDE DESHACER
-- -----------------
-- Todo lo creado queda apuntado en `respaldo_fichas_creadas`, y el SQL
-- para revertirlo está al final de este archivo. El revert NO borra una
-- ficha que alguien haya editado después (lo distingue por el sello de
-- auditoría), porque eso sí sería perder trabajo de verdad.
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Dónde queda constancia de lo que se crea
-- ---------------------------------------------------------------------
create table if not exists respaldo_fichas_creadas (
    documento  text primary key,
    nombre     text,
    celular    text,
    creado_el  timestamptz not null default now()
);

-- Sin esto la tabla queda legible con la clave pública. Es la única
-- regla de RLS que este proyecto necesita (ver fase 22).
alter table respaldo_fichas_creadas enable row level security;

-- ---------------------------------------------------------------------
-- 2. Crear las fichas
-- ---------------------------------------------------------------------
with sf as (
    -- Historias de documentos que NO tienen ficha todavía.
    select h.paciente_documento                                           as doc,
           upper(regexp_replace(trim(h.nombre_legado), '\s+', ' ', 'g'))  as nom,
           nullif(trim(coalesce(h.celular_legado, '')), '')               as cel,
           h.fecha                                                        as fecha
    from historias_clinicas h
    left join pacientes p on p.documento = h.paciente_documento
    where p.documento is null
      and h.paciente_documento is not null
      and trim(h.paciente_documento) <> ''
      and coalesce(trim(h.nombre_legado), '') <> ''
),
por_doc as (
    select doc, count(distinct nom) as nombres_distintos, max(nom) as nom
    from sf
    group by doc
),
limpias as (
    -- Un solo nombre, y que parezca un nombre.
    select doc, nom
    from por_doc
    where nombres_distintos = 1
      and nom !~ '[0-9]'
      and length(nom) >= 6
      and nom like '% %'
      and nom !~ '(ANULAD|NO APLICA|SIN NOMBRE|POLY|PROGRESIV|BIFOCAL|ZEISS|FALCON|LENTE|MONTURA|CONTACTO)'
),
celulares as (
    -- El celular más reciente de cada persona, solo si tiene forma de
    -- celular colombiano.
    select doc, cel
    from (
        select s.doc, s.cel,
               row_number() over (partition by s.doc
                                  order by s.fecha desc nulls last) as n
        from sf s
        where s.cel ~ '^3[0-9]{9}$'
    ) t
    where n = 1
),
nuevas as (
    select l.doc as documento, l.nom as nombre_completo, c.cel as celular
    from limpias l
    left join celulares c on c.doc = l.doc
),
insertadas as (
    insert into pacientes (documento, nombre_completo, celular,
                           habeas_data, modificado_por, modificado_fecha)
    select n.documento, n.nombre_completo, n.celular,
           false, 'Migración fase 23', now()
    from nuevas n
    -- Doble cinturón: `limpias` ya excluye a quien tiene ficha.
    where not exists (select 1 from pacientes p where p.documento = n.documento)
    returning documento, nombre_completo, celular
)
insert into respaldo_fichas_creadas (documento, nombre, celular)
select documento, nombre_completo, celular from insertadas
on conflict (documento) do nothing;

-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
-- Lo que tiene que salir: fichas_creadas = 2573, y
-- documentos_sin_ficha bajando de 2.739 a 166.

select (select count(*) from respaldo_fichas_creadas)            as fichas_creadas,
       (select count(*) from pacientes)                          as fichas_totales,
       (select count(*) from pacientes
         where modificado_por = 'Migración fase 23')             as fichas_de_esta_migracion,
       (select count(distinct h.paciente_documento)
          from historias_clinicas h
          left join pacientes p on p.documento = h.paciente_documento
         where p.documento is null
           and h.paciente_documento is not null
           and trim(h.paciente_documento) <> '')                 as documentos_sin_ficha;

-- Los 161 que quedaron fuera por tener varios nombres, para revisarlos
-- a mano cuando se quiera (esta consulta SÍ devuelve nombres: no
-- copiarlos a ningún sitio fuera de la base).
--
--   with sf as (
--       select h.paciente_documento as doc,
--              upper(regexp_replace(trim(h.nombre_legado), '\s+', ' ', 'g')) as nom
--       from historias_clinicas h
--       left join pacientes p on p.documento = h.paciente_documento
--       where p.documento is null
--         and coalesce(trim(h.nombre_legado), '') <> ''
--   )
--   select doc, string_agg(distinct nom, ' | ') as nombres
--   from sf group by doc having count(distinct nom) > 1
--   order by count(distinct nom) desc;

-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- Borra solo las fichas que creó esta migración y que nadie ha tocado
-- desde entonces. Una ficha editada después conserva otro sello de
-- auditoría y NO se borra.
--
--   delete from pacientes p
--    using respaldo_fichas_creadas r
--    where p.documento = r.documento
--      and p.modificado_por = 'Migración fase 23';
--
--   -- Y, si se quiere dejar todo como estaba:
--   drop table respaldo_fichas_creadas;
