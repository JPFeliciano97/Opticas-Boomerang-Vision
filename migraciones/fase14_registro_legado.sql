-- =====================================================================
-- FASE 14 -- El contenido del registro antiguo
-- =====================================================================
-- Ejecutar en el editor SQL de Supabase, por bloques y en orden.
--
--
-- QUÉ SE ENCONTRÓ
--
-- Las filas del registro sí se importaron en su día: 3.446 historias
-- clínicas, 4.004 monturas y 13.534 movimientos de caja. Lo que no
-- llegó fue el CONTENIDO de los trabajos. Por eso encuentras la
-- factura a nombre del paciente y está vacía por dentro.
--
-- Además, tres hojas del Excel no se tocaron nunca:
--
--   TRABAJOS PARA REALIZAR .... 579 filas  (laboratorio con gaveta,
--                                           clase de lente, bisel)
--   SR ROSA, SR EUGENIA ....... 103 filas  (91 ventas a pacientes y
--                                           12 de deuda con el tercero)
--   LENTES DE CONTACTO ........  91 filas
--
-- Y se recuperaron fechas que se estaban perdiendo por dos motivos
-- distintos:
--
--   De LENTES OFTALMICOS se había descartado la columna de la fecha
--   entera: 1.274 fechas.
--
--   Y otras 150 estaban escritas a mano como "01-sep", "5-AGOS",
--   "12-SEP", sin año, de modo que ningún lector las reconocía. Como
--   las filas van en orden cronológico, el año se toma de la última
--   fila completa de más arriba: el día y el mes son los del Excel y
--   solo el año se deduce, así que quedan marcadas con revisar_fecha.
--   Son 143 en LENTES OFTALMICOS, 7 en LENTES DE CONTACTO y 6 en
--   TRABAJOS 2022.
--
-- Con eso, LENTES OFTALMICOS pasa de 0 a 1.417 fechas de 1.456, y
-- LENTES DE CONTACTO queda con las 91 de 91.
--
-- En total, 6.660 filas de relación paciente -> factura -> lente que
-- hoy no están en ninguna parte del sistema:
--
--   con nombre .................. 5.349   (80 %)
--   con celular ................. 4.907   (73 %)
--   con fórmula ................. 5.264   (79 %)
--   con tipo de lente ........... 5.236   (78 %)
--   con fecha ................... 6.307   (94 %)
--   lentes de contacto ...........  270
--   personas distintas .......... 4.358
--
--
-- DOS TRAMPAS DEL EXCEL QUE ESTA MIGRACIÓN RESPETA
--
-- 1. Los encabezados están corridos. En TRABAJOS PARA REALIZAR el
--    rótulo dice "DIA" encima de los números de factura y "FACTURA"
--    encima de las fechas. Guiarse por el encabezado corrompe el
--    import, así que el bloque de cada fila se decidió por la FORMA de
--    sus datos, no por el rótulo ni por el número de fila.
--
-- 2. Una misma hoja tiene varios formatos, y le pasa a DOS de las
--    tres. TRABAJOS PARA REALIZAR cambia de estructura a mitad: el
--    bloque viejo (2018-2020) es factura/fecha/paciente/celular, y el
--    nuevo (2021-2022) es fecha/factura/clase de lente/fórmula, con
--    numeración propia ('0-685'). Y SR ROSA, SR EUGENIA pasa de
--    ventas a pacientes a un libro de deuda con el tercero, donde la
--    columna del paciente trae artículos ("2 BRAZOS", "MONTURA
--    TRASPASO ACETATO") o estados ("CANCELADO TOTAL").
--
--    Hay además filas donde alguien escribió una nota en la columna de
--    la fecha, o el nombre dentro de la columna de la factura
--    ("GLORIA MAMA", "KELLY HIJA", "0-915 Mateo", "1095 EUGENIA"):
--    esas notas dicen para quién es cada lente dentro de una factura
--    compartida, así que se guardan, no se descartan.
--
--    Cada extracción se comprobó contando las filas de la hoja que NO
--    quedaron en el resultado, y revisando una por una las que se
--    caían. Ese control encontró 18 filas de datos buenos que se
--    estaban perdiendo en silencio, y una fila ("CANCELADO TOTAL") que
--    se estaba guardando como si fuera un paciente.
--
--
-- LO QUE ESTA MIGRACIÓN NO HACE
--
-- No enlaza por 'LEG-TR'. El contador 'LEG-TR{n}' que la migración
-- anterior inventó para las filas sin número de factura choca por
-- casualidad con números de factura reales: hay 1.589 números para los
-- que existen a la vez 'LEG-{n}' y 'LEG-TR{n}', y son transacciones de
-- pacientes DISTINTOS (ni una comparte fecha ni nombre). Enlazar por
-- ahí habría colgado el historial de un paciente de la factura de
-- otro, en 1.589 casos.
--
-- No corrige importes. El registro antiguo escribía unas veces 80 y
-- otras 80000 para el mismo valor, y las dos escalas conviven en la
-- misma columna. Siguiendo el criterio de la fase 3, no se divide ni
-- se multiplica nada por umbral: se marca con 'revisar_escala' y se
-- revisa con el dato delante. La prioridad de esta fase es la
-- información del paciente, no el dinero.
--
-- No escribe sobre nada que ya funcione. Todo entra en una tabla
-- nueva, 'registro_legado'. Si algo sale mal, se borra esa tabla y no
-- pasó nada (bloque 9).
--
--
-- EL ORDEN IMPORTA
--
--   1º  Ejecuta el bloque 0 (retira las tablas de la prueba).
--   2º  Sube los cinco CSV (abajo dice cómo).
--   3º  Ejecuta los bloques 1 a 7, en orden.
--   4º  Mira el bloque 8 y comprueba los números.
--
-- Si subes los CSV antes del bloque 0, el bloque 0 los borra y hay que
-- volver a subirlos.
--
--
-- CÓMO SUBIR LOS CSV
--
-- Desde el Table Editor de Supabase
-- (New table -> Import data from CSV), con EXACTAMENTE estos nombres:
--
--     stg_trabajos         <- reg_trabajos.csv
--     stg_lentes           <- reg_lentes.csv
--     stg_pendientes       <- reg_pendientes.csv
--     stg_terceros         <- reg_terceros.csv
--     stg_lc               <- reg_lentes_contacto.csv
--
-- Deja que Supabase cree las columnas solo; todas como texto está
-- bien, los bloques de abajo convierten lo que haga falta.


-- ---------------------------------------------------------------------
-- 0. Limpieza de la prueba
-- ---------------------------------------------------------------------
-- Esta migración se probó de principio a fin contra la base real, con
-- tablas de ensayo y diez filas sintéticas ("PRUEBA UNO" ... "PRUEBA
-- SEIS") que ejercitaban los casos difíciles: un número con gemelo
-- 'LEG-TR', un trabajo sin número, un número con ceros de relleno, la
-- numeración propia '0-685', una nota de fila ("GLORIA MAMA") y uno de
-- los cuatro números ambiguos. La prueba encontró dos fallos, ya
-- corregidos aquí.
--
-- Si esas tablas de ensayo siguen en la base, este bloque las retira.
-- Hay que ejecutarlo ANTES de subir los CSV: la tabla registro_legado
-- de la prueba tiene datos, y la guarda de idempotencia de los bloques
-- 2 a 6 vería esos datos y saltaría la carga real.
--
-- Si nunca se corrió la prueba, este bloque no hace nada (el
-- 'if exists' no falla cuando la tabla no está).
drop table if exists registro_legado;
drop table if exists stg_trabajos;
drop table if exists stg_lentes;
drop table if exists stg_pendientes;
drop table if exists stg_terceros;
drop table if exists stg_lc;

-- Comprobación: deben salir 0 filas. Si sale alguna, no sigas.
select table_name
  from information_schema.tables
 where table_schema = 'public'
   and table_name in ('registro_legado', 'stg_trabajos', 'stg_lentes',
                      'stg_pendientes', 'stg_terceros', 'stg_lc');


-- ---------------------------------------------------------------------
-- 1. Arreglar lo que el importador adivinó, y la tabla del registro
-- ---------------------------------------------------------------------
-- El importador de CSV de Supabase ADIVINA el tipo de cada columna. En
-- la carga real convirtió 12 columnas a número o a booleano (abono,
-- total, valor_factura, fecha_inferida...). Los bloques de abajo están
-- escritos contra texto, porque el registro antiguo mezcla celdas
-- como '?', '$70.000' y '#REF!' en columnas de importe, y leerlas como
-- texto es lo que permite descartarlas sin que reviente la carga.
-- Estos ALTER las devuelven a texto. No pierden nada: solo cambian el
-- tipo. Si el importador acertó y ya son texto, el ALTER no hace daño.
alter table stg_trabajos   alter column abono             type text using abono::text;
alter table stg_trabajos   alter column total             type text using total::text;
alter table stg_trabajos   alter column fecha_inferida    type text using fecha_inferida::text;
alter table stg_lentes     alter column valor_factura     type text using valor_factura::text;
alter table stg_lentes     alter column venta_lente       type text using venta_lente::text;
alter table stg_lentes     alter column valor_montura     type text using valor_montura::text;
alter table stg_lentes     alter column fecha_inferida    type text using fecha_inferida::text;
alter table stg_pendientes alter column fila_excel        type text using fila_excel::text;
alter table stg_pendientes alter column abono             type text using abono::text;
alter table stg_pendientes alter column es_lente_contacto type text using es_lente_contacto::text;
alter table stg_pendientes alter column revisar_escala_abono type text using revisar_escala_abono::text;
alter table stg_pendientes alter column revisar_fecha     type text using revisar_fecha::text;

-- Fechas que no existen. El Excel traía "31 de septiembre de 2025" en
-- un trabajo: un día que ese mes no tiene. Postgres rechaza la carga
-- entera por una sola celda así, de modo que hay que limpiarlas antes.
-- No se adivina a qué fecha se refería (¿el 30? ¿el 1 de octubre?):
-- se deja vacía y la fila queda marcada para mirarla con el Excel.
create or replace function pg_temp.fecha_imposible(v text) returns boolean as $$
  select v ~ '^\d{4}-\d{2}-\d{2}$'
     and ( substring(v from 6 for 2)::int not between 1 and 12
        or substring(v from 9 for 2)::int < 1
        or ( substring(v from 6 for 2)::int between 1 and 12
         and substring(v from 9 for 2)::int >
             extract(day from (make_date(substring(v from 1 for 4)::int,
                                         substring(v from 6 for 2)::int, 1)
                               + interval '1 month - 1 day')) ) );
$$ language sql immutable;

update stg_trabajos   set fecha_trabajo = '', fecha_inferida = 'true' where pg_temp.fecha_imposible(fecha_trabajo);
update stg_trabajos   set fecha_llegada = ''   where pg_temp.fecha_imposible(fecha_llegada);
update stg_lentes     set fecha = '', fecha_inferida = 'true'         where pg_temp.fecha_imposible(fecha);
update stg_lentes     set fecha_retiro = ''    where pg_temp.fecha_imposible(fecha_retiro);
update stg_lentes     set fecha_despacho = ''  where pg_temp.fecha_imposible(fecha_despacho);
update stg_pendientes set fecha = '', revisar_fecha = 'true'          where pg_temp.fecha_imposible(fecha);
update stg_pendientes set fecha_llegada = ''   where pg_temp.fecha_imposible(fecha_llegada);
update stg_terceros   set fecha = ''           where pg_temp.fecha_imposible(fecha);
update stg_lc         set fecha = '', revisar_fecha = 'true'          where pg_temp.fecha_imposible(fecha);
update stg_lc         set fecha_entrega = ''   where pg_temp.fecha_imposible(fecha_entrega);


create table if not exists registro_legado (
  id                bigserial primary key,
  hoja              text not null,   -- de qué hoja del Excel salió
  fila_excel        integer,         -- para poder volver al original
  numero_factura    text,            -- 'LEG-1550' cuando se pudo enlazar
  numero_origen     text,            -- el número tal como lo trae el Excel
  fecha             date,
  nombre            text,
  cedula            text,            -- se resuelve en el bloque 7
  celular           text,
  descripcion       text,
  formula           text,            -- el texto original, sin interpretar
  tipo_lente        text,
  es_lente_contacto boolean default false,
  laboratorio       text,
  ref_montura       text,
  proveedor         text,
  estado            text,
  nota              text,
  valor_lente       numeric,
  valor_montura     numeric,
  abono             numeric,
  saldo             numeric,
  total             numeric,
  revisar_escala    boolean default false,
  revisar_fecha     boolean default false,
  cargado_el        timestamptz default now()
);

-- Cerrada al rol público, igual que el resto de tablas del proyecto.
-- Con RLS activado y sin políticas, nadie con la clave pública puede
-- leerla ni escribirla; la aplicación no se ve afectada porque su
-- llave no pasa por RLS, que es como ya funciona con pacientes,
-- historias_clinicas y ventas_facturacion.
--
-- Esto NO estaba en la primera versión de este archivo, y la tabla
-- quedó abierta: una tabla creada por SQL nace con RLS desactivado, y
-- en ese estado los permisos del rol público sí se aplican. Eran 6.667
-- nombres, teléfonos y fórmulas de pacientes legibles con la clave
-- pública del proyecto. Se detectó al correr el bloque 4 de la fase 13
-- y se cerró el mismo día.
alter table registro_legado enable row level security;

create index if not exists idx_reg_legado_factura on registro_legado (numero_factura);
create index if not exists idx_reg_legado_origen  on registro_legado (numero_origen);
create index if not exists idx_reg_legado_nombre  on registro_legado (upper(nombre));
create index if not exists idx_reg_legado_cedula  on registro_legado (cedula);
create index if not exists idx_reg_legado_celular on registro_legado (celular);
create index if not exists idx_reg_legado_fecha   on registro_legado (fecha);


-- ---------------------------------------------------------------------
-- 2. Trabajos (hoja TRABAJOS 2022)
-- ---------------------------------------------------------------------
-- El enlace con la factura se intenta por el número de trabajo, SOLO
-- contra 'LEG-{n}' y contra una factura nueva del mismo número. Nunca
-- contra 'LEG-TR'. Lo que no enlaza entra igual con la factura en
-- nulo: su nombre, su celular y su fecha siguen sirviendo para
-- encontrarlo.
--
-- El 'where not exists' de abajo hace el bloque idempotente: si ya se
-- cargó esta hoja, correrlo otra vez no duplica nada.
insert into registro_legado
      (hoja, numero_factura, numero_origen, fecha, nombre, celular,
       descripcion, formula, tipo_lente, es_lente_contacto, laboratorio,
       ref_montura, estado, abono, saldo, total, revisar_escala,
       revisar_fecha)
select 'TRABAJOS 2022',
       v.numero_factura,
       nullif(trim(t.numero_trabajo), ''),
       nullif(t.fecha_trabajo, '')::date,
       nullif(t.nombre, ''),
       nullif(t.celular, ''),
       nullif(t.descripcion, ''),
       nullif(t.formula, ''),
       nullif(t.tipo_lente, ''),
       coalesce(t.tipo_lente, '') || ' ' || coalesce(t.descripcion, '')
         ~* '(\mLC\M|CONTACTO|TORIC|CAJA X)',
       nullif(t.laboratorio, ''),
       nullif(t.ref_montura, ''),
       nullif(t.estado, ''),
       nullif(t.abono, '')::numeric,
       nullif(t.saldo, '')::numeric,
       nullif(t.total, '')::numeric,
       -- Escala dudosa: un total positivo por debajo de 2000 casi
       -- seguro está escrito en miles. "Casi seguro" no es certeza.
       coalesce(nullif(t.total, '')::numeric, 0) between 1 and 1999,
       -- El Excel escribia algunas fechas como "01-sep", sin año. Como
       -- las filas van en orden cronologico, el año se tomo de la
       -- ultima fila completa de mas arriba: el dia y el mes son del
       -- Excel, solo el año se deduce, y aqui queda marcado.
       t.fecha_inferida = 'true'
  from stg_trabajos t
  left join lateral (
       select vf.numero_factura
         from ventas_facturacion vf
        where nullif(trim(t.numero_trabajo), '') is not null
          and vf.numero_factura in (
                'LEG-' || ltrim(trim(t.numero_trabajo), '0'),
                'LEG-' || trim(t.numero_trabajo),
                ltrim(trim(t.numero_trabajo), '0'))
        -- Cuatro numeros existen a la vez como factura nueva y
        -- como legada (1619, 1844, 1917, 1919). Estas filas vienen
        -- del Excel viejo, asi que se prefiere la legada; el
        -- 'order by' tambien hace el enlace determinista.
        order by (vf.numero_factura like 'LEG-%') desc, vf.fecha_venta
        limit 1) v on true
 where not exists (select 1 from registro_legado where hoja = 'TRABAJOS 2022');


-- ---------------------------------------------------------------------
-- 3. Detalle de los lentes (hoja LENTES OFTALMICOS)
-- ---------------------------------------------------------------------
-- Aquí el enlace es por número de factura y cruza muy bien. Esta hoja
-- es la que trae el registro sanitario y el lote del lente.
insert into registro_legado
      (hoja, numero_factura, numero_origen, fecha, nombre, celular,
       formula, tipo_lente, es_lente_contacto, ref_montura, proveedor,
       nota, valor_lente, valor_montura, total, revisar_escala,
       revisar_fecha)
select 'LENTES OFTALMICOS',
       v.numero_factura,
       nullif(trim(l.factura), ''),
       nullif(l.fecha, '')::date,
       nullif(l.nombre, ''),
       nullif(l.telefono, ''),
       nullif(l.detalle_formula, ''),
       nullif(l.lente, ''),
       coalesce(l.lente, '') ~* '(\mLC\M|CONTACTO|TORIC|CAJA X)',
       nullif(l.ref_montura, ''),
       nullif(l.proveedor, ''),
       -- Registro sanitario y lote: trazabilidad del lente entregado.
       nullif(concat_ws(' · ',
              nullif('Reg. sanitario: ' || nullif(l.registro_sanitario, ''), ''),
              nullif('Lote: ' || nullif(l.lote, ''), '')), ''),
       nullif(l.venta_lente, '')::numeric,
       nullif(l.valor_montura, '')::numeric,
       nullif(l.valor_factura, '')::numeric,
       coalesce(nullif(l.valor_factura, '')::numeric, 0) between 1 and 1999,
       -- 143 de las fechas de esta hoja estaban escritas como "01-sep",
       -- sin año; se recuperaron tomando el año de la fila vecina.
       l.fecha_inferida = 'true'
  from stg_lentes l
  left join lateral (
       select vf.numero_factura
         from ventas_facturacion vf
        where nullif(trim(l.factura), '') is not null
          and vf.numero_factura in (
                'LEG-' || ltrim(trim(l.factura), '0'),
                'LEG-' || trim(l.factura),
                ltrim(trim(l.factura), '0'))
        -- Cuatro numeros existen a la vez como factura nueva y
        -- como legada (1619, 1844, 1917, 1919). Estas filas vienen
        -- del Excel viejo, asi que se prefiere la legada; el
        -- 'order by' tambien hace el enlace determinista.
        order by (vf.numero_factura like 'LEG-%') desc, vf.fecha_venta
        limit 1) v on true
 where not exists (select 1 from registro_legado where hoja = 'LENTES OFTALMICOS');


-- ---------------------------------------------------------------------
-- 4. Pendientes (hoja TRABAJOS PARA REALIZAR, los tres bloques)
-- ---------------------------------------------------------------------
-- Bloque A: trabajos de 2018-2020 que quedaron sin recoger, con la
--   nota de gestión de cada llamada ("NO CONTESTA, SE DEJA MENSAJE").
-- Bloque B: pedidos de 2021-2022 al laboratorio, con la gaveta donde
--   quedó cada uno y el bisel.
-- Bloque C: facturas listadas bajo "ESTAN POR RECOGER" / "PENDIENTES
--   POR HACER", de las que solo quedó el número.
--
-- En el bloque B el número propio ('0-685') NO es un número de
-- factura: es la numeración de pedidos al laboratorio. Entra en
-- numero_origen y no se intenta enlazar con nada.
insert into registro_legado
      (hoja, fila_excel, numero_factura, numero_origen, fecha, nombre,
       celular, formula, tipo_lente, es_lente_contacto, laboratorio,
       estado, nota, valor_lente, abono, revisar_escala, revisar_fecha)
select 'TRABAJOS PARA REALIZAR (' || p.bloque || ')',
       nullif(p.fila_excel, '')::integer,
       v.numero_factura,
       nullif(trim(p.numero_factura), ''),
       nullif(p.fecha, '')::date,
       nullif(p.paciente, ''),
       nullif(p.celular, ''),
       nullif(p.formula, ''),
       nullif(coalesce(nullif(p.clase_lente, ''), p.tipo_trabajo), ''),
       p.es_lente_contacto = 'true',
       nullif(p.laboratorio, ''),
       nullif(coalesce(nullif(p.estado, ''), p.dia_entrega), ''),
       -- Se juntan en una sola nota la gestión de contacto, la nota de
       -- fila (para quién es el lente) y el bisel.
       nullif(concat_ws(' · ',
              nullif(p.nota_contacto, ''),
              nullif(p.nota_fila, ''),
              nullif('Bisel: ' || nullif(p.bisel, ''), '')), ''),
       nullif(p.precio_lentes, '')::numeric,
       nullif(p.abono, '')::numeric,
       p.revisar_escala_precio = 'true' or p.revisar_escala_abono = 'true',
       p.revisar_fecha = 'true'
  from stg_pendientes p
  left join lateral (
       select vf.numero_factura
         from ventas_facturacion vf
        where trim(p.numero_factura) ~ '^[0-9]{1,6}$'
          and vf.numero_factura in (
                'LEG-' || ltrim(trim(p.numero_factura), '0'),
                'LEG-' || trim(p.numero_factura),
                ltrim(trim(p.numero_factura), '0'))
        -- Cuatro numeros existen a la vez como factura nueva y
        -- como legada (1619, 1844, 1917, 1919). Estas filas vienen
        -- del Excel viejo, asi que se prefiere la legada; el
        -- 'order by' tambien hace el enlace determinista.
        order by (vf.numero_factura like 'LEG-%') desc, vf.fecha_venta
        limit 1) v on true
 where not exists (select 1 from registro_legado
                    where hoja like 'TRABAJOS PARA REALIZAR%');


-- ---------------------------------------------------------------------
-- 5. Ventas por terceros (hoja SR ROSA, SR EUGENIA)
-- ---------------------------------------------------------------------
-- Esta hoja TAMBIEN tiene dos bloques, separados por filas vacias:
--
--   Bloque A (91 filas): ventas a pacientes. No trae fechas -- la fecha
--     se toma de la factura cuando existe en el sistema. La columna
--     "montura" dice o la referencia, o "DEJA" (el paciente trajo la
--     suya), o el nombre del tercero que hizo la venta.
--
--   Bloque B (12 filas): libro de deuda con el tercero. Aqui la columna
--     del paciente a veces trae un articulo ("2 BRAZOS", "MONTURA
--     TRASPASO ACETATO") o un estado ("CANCELADO TOTAL") en vez de una
--     persona. Solo se guarda como nombre lo que no nombra un producto;
--     el resto va al concepto, para que no entre basura en la busqueda
--     de pacientes. De cinco de esas filas se recupero ademas el numero
--     de pedido que estaba escrito dentro del estado ("FACT.0-871").
insert into registro_legado
      (hoja, fila_excel, numero_factura, numero_origen, fecha, nombre,
       ref_montura, descripcion, estado, nota, total, abono, saldo,
       revisar_escala)
select case when x.bloque = 'A' then 'SR ROSA / SR EUGENIA'
            else 'SR ROSA / SR EUGENIA (deuda)' end,
       nullif(x.fila_excel, '')::integer,
       v.numero_factura,
       nullif(trim(x.numero_factura), ''),
       nullif(x.fecha, '')::date,
       nullif(x.paciente, ''),
       nullif(x.montura, ''),
       nullif(x.concepto, ''),
       nullif(x.estado_deuda, ''),
       nullif(x.pago, ''),
       nullif(x.venta, '')::numeric,
       nullif(x.abono, '')::numeric,
       nullif(x.saldo, '')::numeric,
       x.revisar_escala_venta = 'true' or x.revisar_escala_abono = 'true'
  from stg_terceros x
  left join lateral (
       select vf.numero_factura
         from ventas_facturacion vf
        where trim(x.numero_factura) ~ '^[0-9]{1,6}$'
          and vf.numero_factura in (
                'LEG-' || ltrim(trim(x.numero_factura), '0'),
                'LEG-' || trim(x.numero_factura),
                ltrim(trim(x.numero_factura), '0'))
        -- Cuatro numeros existen a la vez como factura nueva y
        -- como legada (1619, 1844, 1917, 1919). Estas filas vienen
        -- del Excel viejo, asi que se prefiere la legada; el
        -- 'order by' tambien hace el enlace determinista.
        order by (vf.numero_factura like 'LEG-%') desc, vf.fecha_venta
        limit 1) v on true
 where not exists (select 1 from registro_legado
                    where hoja like 'SR ROSA / SR EUGENIA%');


-- ---------------------------------------------------------------------
-- 6. Lentes de contacto (hoja LENTES DE CONTACTO)
-- ---------------------------------------------------------------------
insert into registro_legado
      (hoja, fila_excel, numero_factura, numero_origen, fecha, nombre,
       celular, formula, tipo_lente, es_lente_contacto, proveedor,
       nota, total, revisar_escala, revisar_fecha)
select 'LENTES DE CONTACTO',
       nullif(c.fila_excel, '')::integer,
       v.numero_factura,
       nullif(trim(c.numero_factura), ''),
       nullif(c.fecha, '')::date,
       nullif(c.paciente, ''),
       nullif(c.telefono, ''),
       nullif(c.formula, ''),
       nullif(c.material, ''),
       true,                                 -- toda esta hoja lo es
       nullif(c.proveedor, ''),
       nullif(concat_ws(' · ',
              nullif('Fra. laboratorio: ' || nullif(c.factura_laboratorio, ''), ''),
              nullif('Entrega: ' || nullif(c.fecha_entrega, ''), '')), ''),
       nullif(c.valor_venta, '')::numeric,
       c.revisar_escala_venta = 'true',
       c.revisar_fecha = 'true'
  from stg_lc c
  left join lateral (
       select vf.numero_factura
         from ventas_facturacion vf
        where trim(c.numero_factura) ~ '^[0-9]{1,6}$'
          and vf.numero_factura in (
                'LEG-' || ltrim(trim(c.numero_factura), '0'),
                'LEG-' || trim(c.numero_factura),
                ltrim(trim(c.numero_factura), '0'))
        -- Cuatro numeros existen a la vez como factura nueva y
        -- como legada (1619, 1844, 1917, 1919). Estas filas vienen
        -- del Excel viejo, asi que se prefiere la legada; el
        -- 'order by' tambien hace el enlace determinista.
        order by (vf.numero_factura like 'LEG-%') desc, vf.fecha_venta
        limit 1) v on true
 where not exists (select 1 from registro_legado where hoja = 'LENTES DE CONTACTO');


-- ---------------------------------------------------------------------
-- 7. La cédula: el puente que falta
-- ---------------------------------------------------------------------
-- Ninguna de las cinco hojas trae cédula. La cédula solo está en
-- 'pacientes' y en las historias clínicas migradas. El puente es el
-- celular (fiable: lo escribió el paciente) y el nombre (menos
-- fiable: hay homónimos y errores de tecleo).
--
-- Regla dura: solo se asigna cuando el dato lleva a UNA sola cédula.
-- Si un celular o un nombre apunta a dos pacientes distintos, se deja
-- en nulo. Es mejor una cédula vacía que la cédula de otra persona --
-- es exactamente el error que acabamos de corregir en la búsqueda de
-- facturas.

-- 7a. Por celular, contra la tabla de pacientes.
update registro_legado r
   set cedula = p.doc
  from (select regexp_replace(celular, '\D', '', 'g') as cel,
               min(documento) as doc
          from pacientes
         where regexp_replace(coalesce(celular, ''), '\D', '', 'g') ~ '^3\d{9}$'
         group by 1
        having count(distinct documento) = 1) p
 where r.cedula is null
   and regexp_replace(coalesce(r.celular, ''), '\D', '', 'g') = p.cel;

-- 7b. Por celular, contra las historias clínicas migradas.
update registro_legado r
   set cedula = h.doc
  from (select regexp_replace(celular_legado, '\D', '', 'g') as cel,
               min(paciente_documento) as doc
          from historias_clinicas
         where regexp_replace(coalesce(celular_legado, ''), '\D', '', 'g') ~ '^3\d{9}$'
         group by 1
        having count(distinct paciente_documento) = 1) h
 where r.cedula is null
   and regexp_replace(coalesce(r.celular, ''), '\D', '', 'g') = h.cel;

-- 7c. Por nombre exacto (sin tildes, sin espacios dobles), contra
--     pacientes. Solo nombres que lleven a una única cédula.
update registro_legado r
   set cedula = p.doc
  from (select regexp_replace(upper(translate(nombre_completo,
                 'ÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÃÕÑÇáéíóúàèìòùäëïöüãõñç',
                 'AEIOUAEIOUAEIOUAONCaeiouaeiouaeiouaonc')), '\s+', ' ', 'g') as nom,
               min(documento) as doc
          from pacientes
         where coalesce(nombre_completo, '') <> ''
         group by 1
        having count(distinct documento) = 1) p
 where r.cedula is null
   and regexp_replace(upper(translate(coalesce(r.nombre, ''),
         'ÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÃÕÑÇáéíóúàèìòùäëïöüãõñç',
         'AEIOUAEIOUAEIOUAONCaeiouaeiouaeiouaonc')), '\s+', ' ', 'g') = p.nom
   and length(p.nom) > 6;

-- 7d. Por nombre exacto, contra las historias clínicas migradas.
update registro_legado r
   set cedula = h.doc
  from (select regexp_replace(upper(translate(nombre_legado,
                 'ÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÃÕÑÇáéíóúàèìòùäëïöüãõñç',
                 'AEIOUAEIOUAEIOUAONCaeiouaeiouaeiouaonc')), '\s+', ' ', 'g') as nom,
               min(paciente_documento) as doc
          from historias_clinicas
         where coalesce(nombre_legado, '') <> ''
         group by 1
        having count(distinct paciente_documento) = 1) h
 where r.cedula is null
   and regexp_replace(upper(translate(coalesce(r.nombre, ''),
         'ÁÉÍÓÚÀÈÌÒÙÄËÏÖÜÃÕÑÇáéíóúàèìòùäëïöüãõñç',
         'AEIOUAEIOUAEIOUAONCaeiouaeiouaeiouaonc')), '\s+', ' ', 'g') = h.nom
   and length(h.nom) > 6;


-- 7e. Fechas en el futuro. Tres trabajos vinieron del Excel fechados
--     en 2026 y 2027, como fechas de verdad (no son un fallo de
--     lectura: alguien las tecleó así). No se corrigen, se marcan.
update registro_legado set revisar_fecha = true where fecha > current_date;


-- ---------------------------------------------------------------------
-- 8. ¿Cómo quedó?  [CONSULTA]
-- ---------------------------------------------------------------------
-- Una sola tabla con todo. 'enlazadas' son las que ya cuelgan de una
-- factura del sistema; las demás se encuentran por nombre, por celular
-- o por cédula.
select hoja,
       count(*)                                   as filas,
       count(numero_factura)                      as enlazadas_a_factura,
       count(numero_origen)                       as con_numero_en_el_excel,
       count(nombre)                              as con_nombre,
       count(cedula)                              as con_cedula_resuelta,
       count(celular)                             as con_celular,
       count(formula)                             as con_formula,
       count(tipo_lente)                          as con_tipo_de_lente,
       count(*) filter (where es_lente_contacto)  as lentes_de_contacto,
       count(distinct upper(nombre))              as personas_distintas,
       count(*) filter (where revisar_escala)     as importes_por_revisar
  from registro_legado
 group by hoja
 union all
select 'TODO', count(*), count(numero_factura), count(numero_origen),
       count(nombre), count(cedula), count(celular), count(formula),
       count(tipo_lente), count(*) filter (where es_lente_contacto),
       count(distinct upper(nombre)),
       count(*) filter (where revisar_escala)
  from registro_legado
 order by 1;


-- ---------------------------------------------------------------------
-- 9. Marcha atrás
-- ---------------------------------------------------------------------
-- No se tocó nada de lo que ya existía, así que deshacerlo es una
-- línea. Las tablas stg_ se pueden borrar en cuanto el bloque 8 dé
-- buenos números: ya no hacen falta.
--
--   drop table registro_legado;
--   drop table stg_trabajos;
--   drop table stg_lentes;
--   drop table stg_pendientes;
--   drop table stg_terceros;
--   drop table stg_lc;
