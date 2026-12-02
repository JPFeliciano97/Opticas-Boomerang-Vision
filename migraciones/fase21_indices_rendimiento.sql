-- =====================================================================
-- Fase 21 -- Índices que faltaban para las búsquedas por paciente
-- =====================================================================
-- YA EJECUTADA. Medido antes y después, con EXPLAIN ANALYZE:
--
--   historias_clinicas por documento de paciente
--     antes: Seq Scan, 3.546 filas recorridas .... 30,12 ms
--     ahora: Index Scan ........................... 0,13 ms
--
--   ventas_facturacion por documento de paciente
--     antes: Seq Scan, 6.432 filas recorridas ..... 1,56 ms (en caliente)
--     ahora: Index Scan ........................... 0,19 ms
--
-- No se cambia ni un dato. Un índice solo es una forma de encontrar las
-- filas más rápido; se quita con DROP INDEX y la tabla queda igual.
-- =====================================================================
-- Al revisar el rendimiento aparecieron consultas que recorrían la
-- tabla entera para encontrar las filas de UN paciente. La más usada es
-- la de historias_clinicas por paciente_documento: se dispara al teclear
-- el documento en Consultorio, al abrir la ficha de alguien en el
-- historial y al armar la tabla de evolución -- varias veces por
-- paciente atendido.
--
-- Las tablas son pequeñas y Postgres las tiene en memoria, así que en
-- tiempo absoluto no era un desastre. Pero son índices gratis sobre
-- columnas que se consultan todo el día, y 30 ms repetidos tres o
-- cuatro veces por paciente sí se notan sumados a la ida y vuelta por
-- la red.
--
-- Lo que NO se hizo, a propósito
-- ------------------------------
-- La búsqueda por nombre usa expresiones regulares (~*) para aguantar
-- las tildes, y un índice btree no sirve para eso. Se midió: recorre
-- las 6.667 filas del registro en 11 ms. Con ese número no compensa
-- montar pg_trgm, que además tampoco ayuda bien a un patrón con clases
-- de caracteres.
-- =====================================================================

-- Historias clínicas de un paciente. El segundo índice lleva la fecha
-- porque esa consulta casi siempre pide "la más reciente primero", y
-- así el orden sale del propio índice en vez de ordenarse aparte.
create index if not exists idx_hc_paciente_documento
    on historias_clinicas (paciente_documento);
create index if not exists idx_hc_doc_fecha
    on historias_clinicas (paciente_documento, fecha desc);

-- Ventas de un paciente. Hay dos columnas de documento: la del paciente
-- vinculado y la del titular que pagó, y se busca por las dos.
create index if not exists idx_vf_paciente_documento
    on ventas_facturacion (paciente_documento);
create index if not exists idx_vf_titular_doc
    on ventas_facturacion (titular_doc);

-- Rangos de fecha: las ventas del día, los informes por mes.
create index if not exists idx_vf_fecha_venta
    on ventas_facturacion (fecha_venta desc);
create index if not exists idx_gc_fecha
    on gastos_caja (fecha desc);

-- El filtro de estado del Control de Trabajos.
create index if not exists idx_vf_estado_lab
    on ventas_facturacion (estado_lab);

-- Que el planificador se entere de que ahora existen.
analyze historias_clinicas;
analyze ventas_facturacion;
analyze gastos_caja;

-- Comprobación ----------------------------------------------------------
-- Debe decir "Index Scan", no "Seq Scan":
--   explain analyze select * from historias_clinicas
--    where paciente_documento = '<un documento real>' order by fecha desc;

-- Para deshacerlo:
--   drop index if exists idx_hc_paciente_documento;
--   drop index if exists idx_hc_doc_fecha;
--   drop index if exists idx_vf_paciente_documento;
--   drop index if exists idx_vf_titular_doc;
--   drop index if exists idx_vf_fecha_venta;
--   drop index if exists idx_gc_fecha;
--   drop index if exists idx_vf_estado_lab;
