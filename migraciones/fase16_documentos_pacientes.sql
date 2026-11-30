-- =====================================================================
-- Fase 16 -- Dos cédulas mal escritas que dejaban datos sueltos
-- =====================================================================
-- YA EJECUTADA. Comprobado al terminar:
--   · fichas con espacios en la cédula ......... 0
--   · MOISES (975) ... 1 ficha / 1 historia / 1 factura / 1 pago
--   · LUIS JOSE (1031191263) ... 1 ficha / 1 factura
--   · respaldo ................................. 7 filas
-- Queda sin tocar, a la espera de decidir qué hacer con ella, la ficha
-- cuyo documento es "JUAN DIEGO VILLAMIL".
-- =====================================================================
-- Encontrado al revisar los datos reales: 4 fichas de paciente con un
-- documento que no es numérico. Se corrigen DOS, las que estaban
-- rompiendo algo (autorizadas expresamente):
--
--   1. "[ 1031191263]" -- LUIS JOSE CASTILLO TORRES, con un espacio
--      delante. Buscar "1031191263" no lo encontraba nunca, porque la
--      búsqueda compara el texto exacto. Tiene 1 factura.
--
--   2. "[975 ]" y "[975 RC VENEZUELA]" -- la MISMA persona (MOISES
--      ARRAIZ HEREDIA, mismo celular y misma dirección) partida en dos
--      fichas: una se quedó con la factura y la otra con la historia
--      clínica, así que desde la ficha del paciente no se veía su
--      propio trabajo.
--
--      Se conserva "975" (sin espacio): el módulo de Facturación exige
--      documento numérico, y "975 RC VENEZUELA" no lo es.
--      OJO: la anotación "RC VENEZUELA" (el tipo de documento) no tiene
--      dónde guardarse -- la tabla 'pacientes' no tiene campo de tipo
--      de documento. Queda guardada en el respaldo de abajo. Si hace
--      falta conservarla en la ficha, hay que añadir esa columna.
--
--      La ficha "975 RC VENEZUELA" era la más completa (ocupación, edad
--      y fecha de nacimiento); la "975 " no tenía nada de eso. Al unir
--      se conserva lo de ambas, no se pisa lo bueno con lo vacío.
--
-- NO se toca la cuarta ("JUAN DIEGO VILLAMIL" como documento de la
-- ficha de YULIETH GABRIELA MARTINEZ PEÑA): no tiene historias ni
-- facturas y hay que preguntar cuál es la cédula real.
--
-- Todo lo que se modifica queda copiado antes en
-- respaldo_documentos_pacientes.
-- =====================================================================

-- 1. Respaldo -----------------------------------------------------------
create table if not exists respaldo_documentos_pacientes (
    id              bigserial primary key,
    momento         timestamptz not null default now(),
    tabla           text not null,
    documento_antes text,
    fila            jsonb
);

-- Sin esto la tabla nace ABIERTA y cualquiera con la llave pública lee
-- datos de pacientes. Ya pasó una vez en este proyecto.
alter table respaldo_documentos_pacientes enable row level security;

insert into respaldo_documentos_pacientes (tabla, documento_antes, fila)
select 'pacientes', p.documento, to_jsonb(p)
  from pacientes p
 where p.documento in (' 1031191263', '975 ', '975 RC VENEZUELA');

insert into respaldo_documentos_pacientes (tabla, documento_antes, fila)
select 'ventas_facturacion', v.paciente_documento, to_jsonb(v)
  from ventas_facturacion v
 where v.paciente_documento in (' 1031191263', '975 ', '975 RC VENEZUELA')
    or v.titular_doc in (' 1031191263', '975 ', '975 RC VENEZUELA');

insert into respaldo_documentos_pacientes (tabla, documento_antes, fila)
select 'historias_clinicas', h.paciente_documento, to_jsonb(h)
  from historias_clinicas h
 where h.paciente_documento in (' 1031191263', '975 ', '975 RC VENEZUELA');

insert into respaldo_documentos_pacientes (tabla, documento_antes, fila)
select 'pagos_saldos', s.paciente_documento, to_jsonb(s)
  from pagos_saldos s
 where s.paciente_documento in (' 1031191263', '975 ', '975 RC VENEZUELA');

-- 2. LUIS JOSE CASTILLO TORRES: quitarle el espacio de delante ----------
update pacientes           set documento = '1031191263'          where documento = ' 1031191263';
update ventas_facturacion  set paciente_documento = '1031191263' where paciente_documento = ' 1031191263';
update ventas_facturacion  set titular_doc = '1031191263'        where titular_doc = ' 1031191263';
update historias_clinicas  set paciente_documento = '1031191263' where paciente_documento = ' 1031191263';
update pagos_saldos        set paciente_documento = '1031191263' where paciente_documento = ' 1031191263';

-- 3. MOISES ARRAIZ HEREDIA: una sola ficha, con lo mejor de las dos -----
-- Primero se completa la ficha que se queda ("975 ") con lo que solo
-- tenía la otra. coalesce: no se pisa un dato bueno con un nulo.
update pacientes dest
   set ocupacion        = coalesce(dest.ocupacion,        orig.ocupacion),
       direccion        = coalesce(nullif(dest.direccion,''), orig.direccion),
       edad             = coalesce(dest.edad,             orig.edad),
       fecha_nacimiento = coalesce(dest.fecha_nacimiento, orig.fecha_nacimiento),
       celular          = coalesce(nullif(dest.celular,''),   orig.celular),
       habeas_data      = dest.habeas_data or orig.habeas_data
  from pacientes orig
 where dest.documento = '975 ' and orig.documento = '975 RC VENEZUELA';

-- La historia clínica se pasa a la ficha que se queda.
update historias_clinicas set paciente_documento = '975 ' where paciente_documento = '975 RC VENEZUELA';

-- Ya sin nada colgando, se borra la ficha duplicada.
delete from pacientes where documento = '975 RC VENEZUELA';

-- Y por último se deja el documento limpio, sin el espacio del final.
update pacientes           set documento = '975'          where documento = '975 ';
update ventas_facturacion  set paciente_documento = '975' where paciente_documento = '975 ';
update ventas_facturacion  set titular_doc = '975'        where titular_doc = '975 ';
update historias_clinicas  set paciente_documento = '975' where paciente_documento = '975 ';
update pagos_saldos        set paciente_documento = '975' where paciente_documento = '975 ';

-- 4. Comprobación -------------------------------------------------------
select 'quedan documentos con espacios' as chequeo, count(*)::text as n
  from pacientes where documento <> btrim(documento)
union all
select 'MOISES: fichas', count(*)::text from pacientes where documento = '975'
union all
select 'MOISES: historias', count(*)::text from historias_clinicas where paciente_documento = '975'
union all
select 'MOISES: facturas', count(*)::text from ventas_facturacion where paciente_documento = '975'
union all
select 'LUIS JOSE: fichas', count(*)::text from pacientes where documento = '1031191263'
union all
select 'LUIS JOSE: facturas', count(*)::text from ventas_facturacion where paciente_documento = '1031191263'
union all
select 'filas guardadas en el respaldo', count(*)::text from respaldo_documentos_pacientes;
