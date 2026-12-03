-- =====================================================================
-- FASE 25 — Los últimos documentos sin ficha: nombres con basura pegada
-- =====================================================================
-- Después de las fases 23 y 24 quedaban 81 documentos con historia y sin
-- ficha: 76 esperando a que una persona decida si son una o dos (viven
-- en `revision_nombres_duplicados`, se resuelven en CRM → Nombres por
-- revisar) y 5 cuyo "nombre" no parece un nombre.
--
-- De esos 5, TRES son un nombre correcto con algo pegado al final que
-- arrastró el Excel: la edad, la propia cédula, o un "00" suelto. Esos
-- se limpian con una regla y se les crea la ficha. Uno de los tres lo
-- confirma además su propia factura, que trae el nombre bien escrito.
--
-- Los otros DOS no se tocan, y conviene decir por qué:
--
--   · uno tiene por nombre una FECHA. Ahí no hay nombre que rescatar.
--   · el otro tiene una sola palabra. Un nombre de pila suelto no basta
--     para una ficha: en el Directorio no distingue a nadie, y el nombre
--     de la ficha manda sobre el de la historia en todas las pantallas.
--
-- LA REGLA
-- --------
-- Se quita del final: "NN AÑOS" (la edad) o un número suelto (la cédula,
-- un "00"). Y después se exige que lo que queda sean DOS O MÁS palabras
-- de solo letras. Esa segunda parte es la que impide que la fecha o el
-- nombre de una palabra se cuelen: la regla no decide a quién se le crea
-- ficha, decide a quién NO.
--
-- Importante: NO se toca `historias_clinicas`. El nombre sucio se queda
-- en la historia tal como lo escribieron; lo que se crea es la ficha,
-- que es lo que se ve en el Directorio y en el CRM.
--
-- SE PUEDE DESHACER
-- -----------------
-- Lo creado queda apuntado en `respaldo_fichas_creadas` y sellado con
-- 'Migración fase 25'. El revert está al final.
-- =====================================================================


-- =====================================================================
-- PASO 1 — Las fichas
-- =====================================================================
with sin_ficha as (
    select h.paciente_documento as documento,
           upper(trim(h.nombre_legado)) as nombre_sucio,
           h.fecha,
           nullif(trim(coalesce(h.celular_legado, '')), '') as celular
      from historias_clinicas h
      left join pacientes p on p.documento = h.paciente_documento
     where p.documento is null
       and h.paciente_documento is not null
       and trim(h.paciente_documento) <> ''
       and nullif(trim(coalesce(h.nombre_legado, '')), '') is not null
       -- los 76 que decide una persona no se tocan aquí
       and not exists (select 1 from revision_nombres_duplicados r
                        where r.documento = h.paciente_documento)
),
limpios as (
    select documento, fecha, celular,
           regexp_replace(
               regexp_replace(nombre_sucio,
                              '\s+[0-9]+\s*A[ÑN]OS?\s*$', ''),   -- la edad
               '\s+[0-9]+\s*$', '')                              -- un número suelto
           as nombre
      from sin_ficha
),
validos as (
    -- Dos o más palabras, y solo letras: lo que descarta la fecha y el
    -- nombre de una sola palabra.
    select * from limpios
     where nombre ~ '^[A-ZÁÉÍÓÚÑ]{2,}( [A-ZÁÉÍÓÚÑ]{2,})+$'
),
elegidos as (
    -- Por si un documento tuviera varias historias: la más reciente.
    select distinct on (documento) documento, nombre, celular
      from validos
     order by documento, fecha desc nulls last
),
insertadas as (
    insert into pacientes (documento, nombre_completo, celular,
                           habeas_data, modificado_por, modificado_fecha)
    select e.documento, e.nombre,
           case when e.celular ~ '^3[0-9]{9}$' then e.celular end,
           false, 'Migración fase 25', now()
      from elegidos e
     where not exists (select 1 from pacientes p
                        where p.documento = e.documento)
    returning documento, nombre_completo, celular
)
insert into respaldo_fichas_creadas (documento, nombre, celular)
select documento, nombre_completo, celular from insertadas
on conflict (documento) do nothing;


-- =====================================================================
-- PASO 2 — La historia con tres personas dentro
-- =====================================================================
-- Hay UNA fila (una sola en toda la base) cuyo campo de nombre trae tres
-- personas con sus tres graduaciones pegadas, del tipo
-- "NOMBRE OD:... OI:... NOMBRE OD:... OI:... NOMBRE OD:... OI:...".
-- No tiene documento ni fecha.
--
-- Partirla en tres historias significaría leer tres graduaciones de un
-- texto y escribirlas como datos clínicos: eso no lo decide una regla.
-- Se marca como pendiente de revisar, que es el mecanismo que ya tiene
-- la aplicación para esto (Consultorio enseña las pendientes arriba, y
-- sabe tratar las que no traen documento). Así deja de estar escondida
-- y la arregla una persona.
update historias_clinicas
   set pendiente_revisar = true
 where nombre_legado ~* 'OD\s*:.*OI\s*:.*OD\s*:'
   and (paciente_documento is null or trim(paciente_documento) = '')
   and pendiente_revisar is distinct from true;


-- =====================================================================
-- VERIFICACIÓN (solo lectura)
-- =====================================================================
-- Lo que tiene que salir: 3 fichas nuevas, los documentos con historia y
-- sin ficha bajando de 81 a 78 (los 76 por decidir + los 2 que no tienen
-- nombre rescatable), y 1 pendiente más en Consultorio.

select (select count(*) from pacientes
         where modificado_por = 'Migración fase 25')              as creadas_fase25,
       (select count(*) from pacientes)                            as fichas_totales,
       (select count(distinct h.paciente_documento)
          from historias_clinicas h
          left join pacientes p on p.documento = h.paciente_documento
         where p.documento is null
           and h.paciente_documento is not null
           and trim(h.paciente_documento) <> '')                   as siguen_sin_ficha,
       (select count(*) from historias_clinicas
         where pendiente_revisar)                                  as pendientes_en_consultorio;

-- Ninguna ficha nueva puede llevar un número ni quedarse en una palabra.
select count(*) as fichas_mal_formadas
  from pacientes
 where modificado_por = 'Migración fase 25'
   and nombre_completo !~ '^[A-ZÁÉÍÓÚÑ]{2,}( [A-ZÁÉÍÓÚÑ]{2,})+$';

-- Y el nombre de cada una tiene que ser el de su historia, sin la
-- basura del final. Tiene que dar 0.
select count(*) as fichas_que_no_salen_de_su_historia
  from pacientes p
 where p.modificado_por = 'Migración fase 25'
   and not exists (
        select 1 from historias_clinicas h
         where h.paciente_documento = p.documento
           and upper(trim(h.nombre_legado)) like upper(trim(p.nombre_completo)) || '%');


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
--   delete from pacientes p
--    using respaldo_fichas_creadas r
--    where p.documento = r.documento
--      and p.modificado_por = 'Migración fase 25';
--
--   update historias_clinicas set pendiente_revisar = false
--    where nombre_legado ~* 'OD\s*:.*OI\s*:.*OD\s*:'
--      and (paciente_documento is null or trim(paciente_documento) = '');
