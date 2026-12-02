-- =====================================================================
-- Fase 20 -- Trabajos de lente de contacto que no estaban marcados
-- =====================================================================
-- YA EJECUTADA. Comprobado al terminar:
--   · marcados como lente de contacto: 272 -> 315  (+43)
--   · de los 43 tocados, quedaron marcados ........ 43
--   · quedan sin marcar que lo parecen ............  2  (a propósito)
--   · filas de registro_legado ................ 6.667  (sin cambios)
--   · respaldo ................................... 43 filas, con RLS
-- =====================================================================
-- La columna es_lente_contacto decide dos cosas en la aplicación: el
-- recuento de "lentes de contacto" de la ficha del paciente y el icono
-- de cada trabajo (👁️ en vez de 🛠️). Un trabajo de lentes de contacto
-- sin marcar sale como si fuera una montura.
--
-- Buscando otra cosa aparecieron 45 trabajos que son claramente lentes
-- de contacto y no estaban marcados. Se reconocen por la marca, que
-- está escrita en el tipo de lente o en la descripción: BIOFINITY,
-- AVAIRA, XTENSA, AIROPTIX, ACUVUE, FRESHLOOK, o "LENTES DE CONTACTO"
-- y "LC" en claro.
--
-- No se toca ningún otro campo. Solo se enciende la marca.
--
-- DOS SE DEJAN FUERA, a propósito
-- --------------------------------
--   id 3222: el tipo de lente dice "CAJAS ACUVUE OASYS" pero la
--            descripción es una soldadura. El id 3220, casi pegado,
--            lleva ese mismo tipo de lente con una descripción que sí
--            cuadra -- tiene toda la pinta de ser la columna arrastrada
--            hacia abajo en el Excel, igual que pasó con las cédulas en
--            la fase 19. Marcar una soldadura como lente de contacto
--            sería inventar.
--   id 2235: "2 CAJAS DE BIOFINITY LCX6 LENTE AR AZUL PROMO" con
--            descripción "GAFAS +LENTES C". Es una venta mixta: gafas
--            Y lentes de contacto. La marca es de sí o no, y ponerla
--            en sí haría leer la fórmula de las gafas como si fuera la
--            de los lentes de contacto.
--
-- Antes que adivinar, nada: son dos filas y se pueden mirar a mano.
-- =====================================================================

-- 1. Respaldo -----------------------------------------------------------
create table if not exists respaldo_marcas_lente_contacto (
    id bigserial primary key,
    momento timestamptz not null default now(),
    motivo text,
    fila jsonb
);
-- Sin esto la tabla nace ABIERTA. Ya pasó una vez en este proyecto.
alter table respaldo_marcas_lente_contacto enable row level security;

insert into respaldo_marcas_lente_contacto (motivo, fila)
select 'marcar como lente de contacto (fase 20)', to_jsonb(r)
  from registro_legado r
 where r.id in (52,303,364,509,855,879,1013,1142,1380,1391,
                1393,1411,1481,1676,1708,1818,1887,1896,2140,2173,
                2201,2579,2592,2705,2708,2734,2739,2915,2917,3220,
                3259,3332,3391,3468,3620,3720,3849,3853,4204,4239,
                5999,6045,6368);

-- 2. Encender la marca --------------------------------------------------
-- Va por lista de ids, no por la expresión regular que los encontró: así
-- lo que se ejecuta es exactamente lo que se revisó fila por fila, y
-- volver a correrlo mañana no arrastra filas nuevas sin mirar.
update registro_legado
   set es_lente_contacto = true
 where id in (52,303,364,509,855,879,1013,1142,1380,1391,
              1393,1411,1481,1676,1708,1818,1887,1896,2140,2173,
              2201,2579,2592,2705,2708,2734,2739,2915,2917,3220,
              3259,3332,3391,3468,3620,3720,3849,3853,4204,4239,
              5999,6045,6368);

-- 3. Comprobación --------------------------------------------------------
select 'marcados como lente de contacto' as chequeo, count(*)::text as n
  from registro_legado where es_lente_contacto
union all
select 'de los 43 tocados, cuantos quedaron marcados', count(*)::text
  from registro_legado
 where es_lente_contacto
   and id in (52,303,364,509,855,879,1013,1142,1380,1391,
              1393,1411,1481,1676,1708,1818,1887,1896,2140,2173,
              2201,2579,2592,2705,2708,2734,2739,2915,2917,3220,
              3259,3332,3391,3468,3620,3720,3849,3853,4204,4239,
              5999,6045,6368)
union all
select 'quedan sin marcar que lo parecen (deben ser 2)', count(*)::text
  from registro_legado
 where not coalesce(es_lente_contacto,false)
   and (coalesce(tipo_lente,'') || ' ' || coalesce(descripcion,'')) ~*
       '(\mLC\M|LENTE[S]? DE CONTACTO|BIOFINITY|AVAIRA|XTENSA|AIROPTIX|AIROPITX|ACUVUE|SOFLENS|PUREVISION|DAILIES|FRESHLOOK)'
union all
select 'filas del registro (no debe cambiar)', count(*)::text from registro_legado;

-- Para deshacerlo:
--   update registro_legado r
--      set es_lente_contacto = (rb.fila->>'es_lente_contacto')::boolean
--     from respaldo_marcas_lente_contacto rb
--    where (rb.fila->>'id')::bigint = r.id
--      and rb.motivo like '%(fase 20)';
