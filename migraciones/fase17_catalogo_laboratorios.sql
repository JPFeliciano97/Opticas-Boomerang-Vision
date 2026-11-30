-- =====================================================================
-- Fase 17 -- Un solo catálogo de laboratorios, y sin la errata
-- =====================================================================
-- YA EJECUTADA. Comprobado al terminar:
--   · catálogo .............. 11 laboratorios, CERLENTS bien escrito
--   · queda algún CERLENS ... 0 (ni catálogo, ni trabajos, ni facturas)
--   · trabajos en CERLENTS .. 72 (los 59 de siempre + los 13 corregidos)
--   · con factura y fuera
--     del catálogo .......... 0
--   · respaldo .............. 14 filas
-- =====================================================================
-- Tres listas de laboratorios que no se hablaban entre sí:
--
--   · el catálogo (tabla 'laboratorios'), que es lo que ofrece el
--     desplegable al asignarle laboratorio a un trabajo;
--   · los que tienen factura registrada;
--   · los que aparecen escritos en los trabajos.
--
-- De ahí salían dos problemas:
--
--   1. El catálogo tenía "CERLENS", mal escrito. No fue un error de
--      quien digita: el desplegable OFRECÍA el nombre equivocado. Se ve
--      en las fechas -- hasta el 25/07/2026 los trabajos dicen
--      "CERLENTS" (59), y desde el 05/08/2026 dicen "CERLENS" (13),
--      que es cuando se añadió así al catálogo.
--
--   2. DAMILU, MF COMPANY y ZAFIRO MONTURAS tienen factura pero no
--      estaban en el catálogo, así que no se podían elegir al asignar
--      un trabajo.
--
-- Esta migración deja el catálogo como única fuente: corrige la
-- errata, mete los que faltaban, y le añade las columnas que hacen
-- falta para poder renombrar y ocultar desde la aplicación.
--
-- NO se tocan las otras variantes de la historia ("CERLENTES", 23
-- trabajos de 2025-2026, y las combinadas tipo "CERLENTS / QARZO").
-- Se leen bien tal como están: normalizar_lab() ya las reconoce como
-- el mismo laboratorio, y reescribir el histórico de la migración es
-- otra conversación.
-- =====================================================================

-- 1. Columnas que faltaban -------------------------------------------
-- 'activo' permite sacar de los desplegables un laboratorio con el que
-- ya no se trabaja, SIN borrarlo: su historia tiene que seguir ahí.
alter table laboratorios add column if not exists activo boolean not null default true;
alter table laboratorios add column if not exists modificado_por text;
alter table laboratorios add column if not exists modificado_fecha timestamptz;

-- 2. Respaldo de lo que se va a cambiar -------------------------------
create table if not exists respaldo_laboratorios (
    id        bigserial primary key,
    momento   timestamptz not null default now(),
    tabla     text not null,
    valor_antes text,
    fila      jsonb
);
alter table respaldo_laboratorios enable row level security;

insert into respaldo_laboratorios (tabla, valor_antes, fila)
select 'laboratorios', l.nombre, to_jsonb(l)
  from laboratorios l where upper(trim(l.nombre)) = 'CERLENS';

insert into respaldo_laboratorios (tabla, valor_antes, fila)
select 'ventas_facturacion', v.laboratorio, to_jsonb(v)
  from ventas_facturacion v where upper(trim(coalesce(v.laboratorio,''))) = 'CERLENS';

-- 3. La errata, corregida ---------------------------------------------
update laboratorios set nombre = 'CERLENTS',
       modificado_por = 'Migración fase 17', modificado_fecha = now()
 where upper(trim(nombre)) = 'CERLENS';

update ventas_facturacion set laboratorio = 'CERLENTS'
 where upper(trim(coalesce(laboratorio,''))) = 'CERLENS';

update facturas_laboratorio set laboratorio = 'CERLENTS'
 where upper(trim(coalesce(laboratorio,''))) = 'CERLENS';

-- 4. Los que tenían factura pero no se podían elegir -------------------
insert into laboratorios (nombre)
select distinct upper(trim(f.laboratorio))
  from facturas_laboratorio f
 where coalesce(f.laboratorio,'') <> ''
   and not exists (select 1 from laboratorios l
                    where upper(trim(l.nombre)) = upper(trim(f.laboratorio)));

-- 5. Comprobación ------------------------------------------------------
select 'catalogo despues' as chequeo,
       count(*)::text as n,
       string_agg(nombre || case when activo then '' else ' (oculto)' end, ' | ' order by nombre) as detalle
  from laboratorios
union all
select 'queda algun CERLENS', count(*)::text, ''
  from (select nombre from laboratorios where upper(trim(nombre)) = 'CERLENS'
        union all
        select laboratorio from ventas_facturacion where upper(trim(coalesce(laboratorio,''))) = 'CERLENS'
        union all
        select laboratorio from facturas_laboratorio where upper(trim(coalesce(laboratorio,''))) = 'CERLENS') z
union all
select 'trabajos que ahora dicen CERLENTS', count(*)::text, ''
  from ventas_facturacion where upper(trim(coalesce(laboratorio,''))) = 'CERLENTS'
union all
select 'con factura pero fuera del catalogo', count(*)::text,
       coalesce(string_agg(distinct upper(trim(f.laboratorio)), ', '),'ninguno')
  from facturas_laboratorio f
 where coalesce(f.laboratorio,'') <> ''
   and not exists (select 1 from laboratorios l
                    where upper(trim(l.nombre)) = upper(trim(f.laboratorio)))
union all
select 'filas en el respaldo', (select count(*)::text from respaldo_laboratorios), '';
