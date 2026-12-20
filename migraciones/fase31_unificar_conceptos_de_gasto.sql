-- =====================================================================
-- FASE 31 — Un mismo concepto de gasto, un solo nombre
-- =====================================================================
-- El mismo gasto se escribió de muchas maneras: «doc» y «DOC», «NOMINA
-- ROSA», «PAGO NOMINA ROSA » y «ROSA NOMINA». En las gráficas y en las
-- búsquedas cada variante contaba aparte. Desde el PR #66 los pagos
-- frecuentes ya no crean variantes nuevas; esto unifica las de antes.
--
-- LA REGLA (la misma de nucleo/frecuentes.py, clave_concepto):
--   dos descripciones son el mismo concepto si, en mayúsculas, sin
--   tildes y sin las palabras de relleno (PAGO, DE, DEL, LA, EL, LOS,
--   LAS, A, AL, Y), tienen las mismas palabras, en cualquier orden.
--   El nombre que se queda es la variante más usada, en MAYÚSCULAS y
--   sin espacios de sobra; si empatan, la usada más recientemente.
--
-- Solo cambia la columna descripcion de gastos_caja. Cada cambio queda
-- en historial_cambios (antes / después), así que se puede deshacer.
-- No se escribe aquí la lista de conceptos a propósito: llevan nombres
-- de personas y el repositorio es público. Se calcula en la base.
--
-- Aplicada el 20/12/2026: 625 gastos de 209 conceptos (374 solo
-- cambiaban de mayúsculas o espacios; 251 de orden o de un «PAGO»).
-- =====================================================================

-- Una sola instrucción: el historial y el cambio se escriben juntos, o
-- ninguno.
with base as (
    select id_gasto, descripcion, fecha_gasto,
           upper(regexp_replace(btrim(descripcion), '\s+', ' ', 'g')) as limpia
    from gastos_caja
    where descripcion is not null and btrim(descripcion) <> ''
), claves as (
    select b.*,
           (select string_agg(w, ' ' order by w) from (
                select distinct w from unnest(string_to_array(
                    translate(b.limpia, 'ÁÉÍÓÚÜÑ', 'AEIOUUN'), ' ')) w
                where w <> '' and w not in ('PAGO','PAGOS','DE','DEL','LA','EL',
                                            'LOS','LAS','A','AL','Y')) s) as clave
    from base b
), conteo as (
    select clave, limpia, count(*) n, max(fecha_gasto) ultima
    from claves group by clave, limpia
), ganador as (
    select distinct on (clave) clave, limpia as nombre
    from conteo
    where clave is not null
    order by clave, n desc, ultima desc, limpia
), cambios as (
    -- Solo se toca un gasto si su concepto se escribió de más de una
    -- manera: lo que siempre se escribió igual se deja como está.
    select c.id_gasto, c.descripcion as antes, g.nombre as despues
    from claves c join ganador g using (clave)
    where c.descripcion <> g.nombre
      and exists (select 1 from claves c2 where c2.clave = c.clave
                  and c2.descripcion <> c.descripcion)
), anotado as (
    insert into historial_cambios (tabla, registro, campo, antes, despues, quien, cuando)
    select 'gastos_caja', id_gasto::text, 'descripcion', antes, despues,
           'Unificación de conceptos (fase 31)', now()
    from cambios
    returning 1
)
update gastos_caja g set descripcion = c.despues
from cambios c
where g.id_gasto = c.id_gasto;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
--   update gastos_caja g set descripcion = h.antes
--   from historial_cambios h
--   where h.tabla = 'gastos_caja' and h.campo = 'descripcion'
--     and h.quien = 'Unificación de conceptos (fase 31)'
--     and g.id_gasto::text = h.registro;
