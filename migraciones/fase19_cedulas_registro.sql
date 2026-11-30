-- =====================================================================
-- Fase 19 -- La cédula de otra persona en el registro antiguo
-- =====================================================================
-- YA EJECUTADA. Comprobado al terminar:
--   · filas que quedaron sin cédula ........ 245  (lo esperado)
--   · documentos rescatados ................   5
--   · respaldo .............................. 265 filas, con RLS
--   · filas que quedaron sin NINGUNA forma
--     de encontrarse, de las que toqué .....   0
--   · de las 250 tocadas, conservan nombre .. 250
--     y conservan celular ................... 248
--   · cédulas con más de un nombre: 285 -> 174
--     Las 174 que quedan son la MISMA persona escrita distinto: con
--     y sin el segundo apellido, o con una letra cambiada. Más 4
--     con DOS personas en la misma casilla ("madre / hijo"), que
--     hay que decidir a mano.
--   · cédulas que no son un número: 13 -> 1 (la que se dejó a propósito)
--   · filas con cédula: 2.518 -> 2.273
-- =====================================================================
-- Buscando un paciente real aparecieron seis trabajos, y tres con una
-- graduación que no se parecía en nada a sus historias: eran de otras
-- personas. La causa es el Excel -- la columna de la cédula se arrastró
-- hacia abajo sobre los trabajos de los días siguientes, y quedaron con
-- la cédula de quien se atendió antes. En el caso que apareció son tres
-- filas de días consecutivos (4, 5 y 6 de enero) con la misma cédula y
-- tres nombres distintos.
--
-- Qué se revisó, sobre las 6.667 filas de registro_legado:
--
--   cédulas que llevan más de un nombre ............... 285
--     · solo variantes del mismo nombre (NO son error) . 138
--       (el mismo nombre con y sin el segundo apellido, o con una
--        letra cambiada)
--     · personas distintas de verdad ................... 147
--   filas cuya cédula es de otra persona .............. 234  (en 140 cédulas)
--   filas donde la cédula NI SIQUIERA es un documento ..  26
--     (15 de ellas están en los dos grupos: un valor como "-" o
--      "NO SABE MAMA" aparece bajo varios nombres a la vez, así que
--      cuenta como cédula compartida y como no-documento)
--   FILAS DISTINTAS que quedan sin cédula ............. 245
--   documentos rescatados de dentro de un texto ........   5
--   total de filas tocadas ............................ 250
--
-- El dueño de cada cédula se sacó de pacientes, historias_clinicas o
-- ventas_facturacion, por ese orden. Las filas cuyo nombre coincide con
-- el dueño no se tocan. Para distinguir una abreviatura de un nombre
-- distinto se usó la misma regla que la app (nombres_son_la_misma_
-- persona), así que un nombre con el segundo apellido añadido sigue
-- siendo el mismo paciente y su fila se conserva.
--
-- NO SE BORRA NINGUNA FILA. Solo se deja vacía la cédula que estaba mal.
-- De las 234 filas, las 234 se siguen encontrando por su nombre y 232
-- además por su celular: ninguna queda inencontrable.
-- =====================================================================

-- 1. Respaldo -----------------------------------------------------------
create table if not exists respaldo_cedulas_registro (
    id bigserial primary key,
    momento timestamptz not null default now(),
    motivo text,
    fila jsonb
);
-- Sin esto la tabla nace ABIERTA. Ya pasó una vez en este proyecto.
alter table respaldo_cedulas_registro enable row level security;

insert into respaldo_cedulas_registro (motivo, fila)
select 'cedula de otra persona (fase 19)', to_jsonb(r)
  from registro_legado r
 where r.id in (29,34,183,199,208,220,222,246,276,294,
                      295,316,373,389,394,396,397,430,439,454,
                      490,510,526,598,609,685,693,735,838,853,
                      867,887,889,1005,1025,1033,1075,1078,1083,1087,
                      1088,1092,1152,1167,1202,1211,1217,1236,1258,1289,
                      1301,1312,1355,1382,1398,1428,1432,1437,1442,1462,
                      1557,1585,1588,1616,1626,1629,1644,1645,1651,1653,
                      1664,1667,1668,1679,1686,1759,1788,1793,1836,1877,
                      1899,1938,1971,1994,2030,2033,2041,2054,2067,2086,
                      2091,2174,2239,2244,2265,2280,2288,2300,2322,2331,
                      2353,2443,2463,2490,2512,2541,2573,2622,2651,2677,
                      2705,2707,2709,2746,2764,2901,2905,2922,2925,2931,
                      2932,2939,2948,2955,2961,2989,3032,3045,3054,3056,
                      3091,3095,3096,3101,3126,3134,3141,3165,3168,3182,
                      3183,3186,3203,3354,3365,3366,3376,3377,3385,3391,
                      3401,3402,3407,3413,3440,3507,3513,3545,3562,3572,
                      3583,3584,3585,3586,3606,3622,3639,3663,3666,3703,
                      3718,3719,3720,3739,3765,3769,3781,3787,3805,3870,
                      3890,3893,3897,3905,3906,3941,3959,3962,3968,3976,
                      3985,3991,3995,4003,4022,4035,4072,4084,4114,4125,
                      4130,4142,4161,4189,4202,4220,4294,4308,4320,4359,
                      4376,4434,4438,4440,4460,4511,4539,5368,5413,5436,
                      5440,5441,5542,5587,5624,5642,5677,5724,5731,5800,
                      5813,5814,5904,6627);

insert into respaldo_cedulas_registro (motivo, fila)
select 'cedula que no es un documento (fase 19)', to_jsonb(r)
  from registro_legado r
 where r.id in (1005,1644,1877,1899,1938,1971,     -- el valor era "-"
                2758,3141,3324,4347,               -- "0", "1", "1", "10"
                244,                               -- "1073687759 MADRE": ese
                                                   -- numero es de OTRA persona
                                                   -- segun historias_clinicas
                2162,3099,                         -- fecha de un menor + cedula
                2203,3211,                         -- de 8 digitos: es de la madre
                1788,2573,2709,3365,3897,          -- un NOMBRE en el campo cedula
                3117,                              -- "no recuerda padre"
                1629,1651,3091,                    -- "NO SABE MAMA"
                3137,                              -- "PARTICULAR"
                4178);                             -- "PPT 7776172": en historias
                                                   -- ese numero es de otra persona

insert into respaldo_cedulas_registro (motivo, fila)
select 'documento rescatado de un texto (fase 19)', to_jsonb(r)
  from registro_legado r
 where r.id in (2164,595,2158,4267,3287);

-- 2. Las 234 filas con la cédula de otra persona ------------------------
update registro_legado
   set cedula = null
 where id in (29,34,183,199,208,220,222,246,276,294,
                      295,316,373,389,394,396,397,430,439,454,
                      490,510,526,598,609,685,693,735,838,853,
                      867,887,889,1005,1025,1033,1075,1078,1083,1087,
                      1088,1092,1152,1167,1202,1211,1217,1236,1258,1289,
                      1301,1312,1355,1382,1398,1428,1432,1437,1442,1462,
                      1557,1585,1588,1616,1626,1629,1644,1645,1651,1653,
                      1664,1667,1668,1679,1686,1759,1788,1793,1836,1877,
                      1899,1938,1971,1994,2030,2033,2041,2054,2067,2086,
                      2091,2174,2239,2244,2265,2280,2288,2300,2322,2331,
                      2353,2443,2463,2490,2512,2541,2573,2622,2651,2677,
                      2705,2707,2709,2746,2764,2901,2905,2922,2925,2931,
                      2932,2939,2948,2955,2961,2989,3032,3045,3054,3056,
                      3091,3095,3096,3101,3126,3134,3141,3165,3168,3182,
                      3183,3186,3203,3354,3365,3366,3376,3377,3385,3391,
                      3401,3402,3407,3413,3440,3507,3513,3545,3562,3572,
                      3583,3584,3585,3586,3606,3622,3639,3663,3666,3703,
                      3718,3719,3720,3739,3765,3769,3781,3787,3805,3870,
                      3890,3893,3897,3905,3906,3941,3959,3962,3968,3976,
                      3985,3991,3995,4003,4022,4035,4072,4084,4114,4125,
                      4130,4142,4161,4189,4202,4220,4294,4308,4320,4359,
                      4376,4434,4438,4440,4460,4511,4539,5368,5413,5436,
                      5440,5441,5542,5587,5624,5642,5677,5724,5731,5800,
                      5813,5814,5904,6627);

-- 3. Las 26 donde la cédula no es un documento --------------------------
update registro_legado
   set cedula = null
 where id in (1005,1644,1877,1899,1938,1971,
              2758,3141,3324,4347,
              244,2162,3099,2203,3211,
              1788,2573,2709,3365,3897,
              3117,1629,1651,3091,3137,4178);

-- 4. Los 5 documentos que sí se pueden rescatar -------------------------
-- Cada uno comprobado contra el resto de la base: el número encaja con
-- la fecha de nacimiento anotada al lado y no choca con nadie más.
update registro_legado set cedula = '79187305'   where id = 2164;  -- "3- 06- 1971 79187305"
update registro_legado set cedula = '1010241809' where id in (595,2158,4267);  -- "FN 21-09-1998 : ..."
update registro_legado set cedula = '1010847961' where id = 3287;  -- "RC ...", y en historias
                                                                   -- es esa misma persona

-- Se dejan como están, a propósito, porque no chocan con nadie y
-- podrían ser un documento real aunque estén mal escritos:
--   id 2484  "14DF58088"      (parece un documento extranjero)
--   id  299  "101023370301"   (12 dígitos: sobran dos, pero no se sabe cuáles)

-- 5. Comprobación --------------------------------------------------------
select 'cedulas con mas de un nombre que quedan' as chequeo, count(*)::text as n
  from (select cedula from registro_legado
         where coalesce(cedula,'') <> '' and coalesce(nombre_norm,'') <> ''
         group by cedula having count(distinct nombre_norm) > 1) z
union all
select 'cedulas que no son un numero que quedan', count(*)::text
  from registro_legado
 where coalesce(cedula,'') <> '' and cedula !~ '^[0-9]+$'
union all
select 'filas que se quedaron sin NINGUNA forma de encontrarse', count(*)::text
  from registro_legado
 where coalesce(cedula,'') = '' and coalesce(nombre_norm,'') = ''
   and coalesce(celular_norm,'') = '' and coalesce(numero_factura,'') = ''
union all
select 'filas en el respaldo', (select count(*)::text from respaldo_cedulas_registro), '';

-- Para deshacerlo:
--   update registro_legado r set cedula = rb.fila->>'cedula'
--     from respaldo_cedulas_registro rb
--    where (rb.fila->>'id')::bigint = r.id
--      and rb.motivo like '%(fase 19)';
