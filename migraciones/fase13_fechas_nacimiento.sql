-- =====================================================================
-- FASE 13 -- Las fechas de nacimiento que no son fechas de nacimiento
-- =====================================================================
-- El formulario de Admisión traía 01/01/1995 puesto por defecto en la
-- fecha de nacimiento. Y al cargar un paciente que ya existía, su fecha
-- NO se traía al formulario: se quedaba en ese 1995. Al guardar, le
-- pisaba la real.
--
-- O sea que abrir la historia de un paciente antiguo y guardarla le
-- cambiaba la fecha de nacimiento por el 1 de enero de 1995. Eso ya está
-- corregido en la aplicación, pero las filas que quedaron mal siguen
-- ahí, y son las que hacen que Cumpleaños avise de gente que no cumple.
--
-- EJECUTAR POR BLOQUES Y EN ORDEN. Los bloques 1 y 4 solo miran.


-- ---------------------------------------------------------------------
-- 1. ¿Cuántas hay?  [CONSULTA]
-- ---------------------------------------------------------------------
-- Mira el número antes de borrar nada. Si 'sospechosas' es cero, no hay
-- que hacer nada más y el bloque 2 se puede saltar.
select count(*) filter (where fecha_nacimiento = '1995-01-01') as sospechosas,
       count(*) filter (where fecha_nacimiento is not null)    as con_fecha,
       count(*)                                                as total_pacientes
  from pacientes;

-- Y quiénes son, por si reconoces a alguno. Sin nombres: solo el
-- documento y cuándo se tocó la ficha por última vez.
select documento, modificado_por, modificado_fecha
  from pacientes
 where fecha_nacimiento = '1995-01-01'
 order by modificado_fecha desc nulls last
 limit 50;


-- ---------------------------------------------------------------------
-- 2. Vaciarlas
-- ---------------------------------------------------------------------
-- Una fecha equivocada es peor que ninguna: con ninguna, la aplicación
-- deja la edad en blanco y Cumpleaños no avisa; con la equivocada, las
-- dos cosas mienten con total seguridad.
--
-- Si alguien nació de verdad el 1 de enero de 1995, pierde su fecha y
-- hay que volver a escribirla una vez. Es un caso entre cientos, y el
-- precio de no limpiarlo es que ninguna fecha sea fiable.
-- Antes de vaciar, el respaldo del bloque 5. Cuesta nada y convierte un
-- paso irreversible en uno reversible.
create table if not exists respaldo_fechas_1995 as
select documento, fecha_nacimiento, edad, now() as respaldado_el
  from pacientes
 where fecha_nacimiento = '1995-01-01';
alter table respaldo_fechas_1995 enable row level security;

update pacientes
   set fecha_nacimiento = null
 where fecha_nacimiento = '1995-01-01';

-- LA EDAD NO SE TOCA.
--
-- Este bloque antes vaciaba también la edad, razonando que si la fecha
-- era falsa la edad calculada a partir de ella también lo sería. Al
-- ejecutarlo de verdad se vio que el razonamiento no se sostiene: las
-- cuatro fichas afectadas tenían edad 50, 35, vacía y 28. Si esas
-- edades hubieran salido del 01/01/1995 todas dirían ~31. No salieron
-- de ahí: se escribieron a mano, y son el único dato de edad que queda
-- de esos pacientes.
--
-- Borrarlas habría sido perder información real para arreglar un dato
-- falso. Con la fecha en nulo, la aplicación deja el campo de edad
-- editable y conserva lo que hay, que es el comportamiento correcto.
--
-- (El UPDATE que había aquí tenía además un alcance mayor del que
-- decía su comentario: filtraba por 'fecha_nacimiento is null', así que
-- habría vaciado la edad de CUALQUIER paciente sin fecha, no solo de
-- los que este bloque acababa de limpiar. En esta base daba igual
-- porque no había ninguno, pero en otra sí importaría.)


-- ---------------------------------------------------------------------
-- 3. Comprobación  [CONSULTA]
-- ---------------------------------------------------------------------
-- 'sospechosas' tiene que dar cero.
select count(*) filter (where fecha_nacimiento = '1995-01-01') as sospechosas,
       count(*) filter (where fecha_nacimiento is not null)    as con_fecha_real,
       count(*)                                                as total_pacientes
  from pacientes;


-- ---------------------------------------------------------------------
-- 4. De paso: ¿quién puede escribir en la base?  [CONSULTA]
-- ---------------------------------------------------------------------
-- No cambia nada, solo mira. En su momento había dos políticas que
-- dejaban INSERTAR filas a cualquiera con la clave pública del proyecto
-- (el rol 'anon'), y quedó sin confirmar si se cerraron.
--
-- Si esto devuelve alguna fila, cualquiera con la URL del proyecto y la
-- clave pública puede escribir en esa tabla. Leer no -- eso ya está
-- cerrado -- pero escribir sí. En un sistema con historias clínicas vale
-- la pena cerrarlo, y está explicado en fase7_rls.sql, bloque 6.
select tablename, policyname, roles, cmd, qual, with_check
  from pg_policies
 where schemaname = 'public'
   and 'anon' = any(roles)
 order by tablename, policyname;


-- ---------------------------------------------------------------------
-- 5. Marcha atrás
-- ---------------------------------------------------------------------
-- El bloque 2 hace el respaldo él mismo, así que sí hay vuelta atrás:
--
--   update pacientes p
--      set fecha_nacimiento = r.fecha_nacimiento
--     from respaldo_fechas_1995 r
--    where r.documento = p.documento;
--
-- Dicho eso, la fecha que se recuperaría tampoco era la buena: el
-- respaldo está por si hace falta auditar qué se cambió, no porque
-- convenga restaurarlo.


-- =====================================================================
-- RESULTADO DE LA EJECUCIÓN (30/11/2026)
-- =====================================================================
--   Pacientes ..................................... 157
--   Fichas con 01/01/1995 ............................ 4  -> vaciadas
--   De esas, conservan su edad escrita a mano ........ 3
--   Pacientes con fecha de nacimiento real ........... 85
--
-- El bloque 4 no devolvió ninguna fila: las dos políticas que dejaban
-- escribir al rol público ya estaban cerradas.
--
-- Hay además 4 fichas con fecha 01/01 de otros años (2010, 2012, 2015,
-- 2018) cuya edad SÍ cuadra con ese año. No son el fallo del
-- formulario: parecen niños de los que solo se sabía el año de
-- nacimiento. No se tocaron.
