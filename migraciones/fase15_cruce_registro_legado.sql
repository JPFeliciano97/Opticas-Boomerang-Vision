-- =====================================================================
-- FASE 15 -- Que el registro antiguo se encuentre al buscar un paciente
-- =====================================================================
-- Ejecutar en el editor SQL de Supabase. Requiere la fase 14 ya hecha.
--
--
-- POR QUÉ HACE FALTA
--
-- La fase 14 dejó 6.667 filas en 'registro_legado', pero solo 2.518
-- tienen cédula resuelta. Las otras 4.149 únicamente se pueden
-- encontrar por NOMBRE o por CELULAR -- si el buscador exigiera
-- cédula, dos tercios de lo que se cargó seguiría invisible.
--
-- Y cruzar por nombre tal cual no funciona. El registro antiguo
-- escribe "SAUL PEÑA" y "YOSSARY IBAÑEZ", mientras que el buscador de
-- la app normaliza quitando tildes y la Ñ ("SAUL PENA"). Comparar los
-- dos textos directamente no encuentra nada. Lo mismo con el celular:
-- unas filas lo traen limpio y otras con espacios o guiones.
--
-- La solución es guardar la forma normalizada AL LADO del dato
-- original, calculada por la propia base. Son columnas generadas: no
-- se pueden escribir a mano, se recalculan solas si el dato cambia, y
-- no tocan el valor original, que se conserva tal como vino del Excel.


-- ---------------------------------------------------------------------
-- 1. Nombre y celular en forma normalizada
-- ---------------------------------------------------------------------
-- nombre_norm: mayúsculas, sin tildes ni Ñ, espacios colapsados.
--   Es exactamente lo que hace normalizar_texto_busqueda() en la app,
--   para que los dos lados coincidan carácter a carácter.
-- celular_norm: solo los dígitos.
alter table registro_legado
  add column if not exists nombre_norm text
  generated always as (
    nullif(regexp_replace(
      upper(translate(coalesce(nombre, ''),
            'ÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÃÕÑÇáéíóúàèìòùäëïöüãõñç',
            'AEIOUAEIOUAEIOUAONCaeiouaeiouaeiouaonc')),
      '\s+', ' ', 'g'), '')
  ) stored;

alter table registro_legado
  add column if not exists celular_norm text
  generated always as (
    nullif(regexp_replace(coalesce(celular, ''), '\D', '', 'g'), '')
  ) stored;

create index if not exists idx_reg_legado_nombre_norm  on registro_legado (nombre_norm);
create index if not exists idx_reg_legado_celular_norm on registro_legado (celular_norm);


-- ---------------------------------------------------------------------
-- 2. Comprobación  [CONSULTA]
-- ---------------------------------------------------------------------
-- 'con_tilde_normalizada' deben ser las filas cuyo nombre lleva tilde o
-- Ñ: son justo las que antes no se encontraban. Si sale 0, algo falló.
select count(*)                                            as filas,
       count(nombre_norm)                                  as con_nombre_norm,
       count(celular_norm)                                 as con_celular_norm,
       count(cedula)                                       as con_cedula,
       count(*) filter (where nombre is distinct from nombre_norm
                          and nombre_norm is not null)      as con_tilde_normalizada,
       count(distinct nombre_norm)                         as nombres_distintos,
       count(distinct celular_norm)                        as celulares_distintos
  from registro_legado;


-- ---------------------------------------------------------------------
-- 3. Por cuántos caminos se puede encontrar cada fila  [CONSULTA]
-- ---------------------------------------------------------------------
-- Lo que importa: que 'por ningun camino' sea lo más bajo posible.
-- Esas serían filas cargadas pero imposibles de encontrar buscando.
select case
         when cedula is not null then 'por cedula (el mejor)'
         when celular_norm is not null then 'solo por celular o nombre'
         when nombre_norm is not null then 'solo por nombre'
         when numero_factura is not null then 'solo por N de factura'
         when numero_origen is not null then 'solo por el N del Excel'
         else 'POR NINGUN CAMINO'
       end as como_se_encuentra,
       count(*) as filas
  from registro_legado
 group by 1
 order by 2 desc;


-- ---------------------------------------------------------------------
-- 4. Marcha atrás
-- ---------------------------------------------------------------------
--   alter table registro_legado drop column nombre_norm;
--   alter table registro_legado drop column celular_norm;
--
-- Son columnas calculadas: borrarlas no pierde ningún dato, porque el
-- nombre y el celular originales están en sus propias columnas.
