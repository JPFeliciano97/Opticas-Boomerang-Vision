-- =====================================================================
-- FASE 22 — Revisión de RLS: por qué NO se escriben políticas
-- =====================================================================
-- Esta fase no cambia nada. Es una revisión, y queda escrita aquí para
-- que nadie (incluido yo en otra sesión) vuelva a abrir el tema
-- creyendo que hay un agujero que tapar.
--
-- EL PLANTEAMIENTO QUE ESTABA MAL
-- --------------------------------
-- En la revisión del sistema apunté: "26 tablas con RLS activo y cero
-- políticas; la clave de servicio es lo único que separa internet de
-- las historias clínicas", y propuse escribir políticas que negaran
-- todo al rol público.
--
-- Eso es incorrecto. En Postgres, una tabla con RLS activo y SIN
-- políticas NIEGA TODO por defecto: no es que "falte" la política, es
-- que la ausencia de políticas ya es el "no" más cerrado posible. Las
-- políticas en RLS solo CONCEDEN; nunca quitan.
--
-- Con lo cual:
--   · la clave pública (anon) no puede leer ni escribir NADA;
--   · un usuario autenticado de Supabase, tampoco;
--   · solo la clave de servicio pasa, porque salta el RLS entero.
--
-- Escribir políticas "deny all" no habría añadido ni un gramo de
-- seguridad. Habría sido trabajo decorativo sobre una puerta ya
-- cerrada, y encima hubiera dejado la idea de que algo se arregló.
--
-- Y hay un detalle propio de esta aplicación que lo refuerza: Streamlit
-- se ejecuta en el SERVIDOR. El navegador del usuario nunca habla con
-- Supabase ni recibe ninguna clave; recibe la pantalla ya dibujada. No
-- existe aquí el caso típico de "la clave viaja al navegador".
--
-- QUÉ DICE SUPABASE
-- -----------------
-- Su propio analizador clasifica rls_enabled_no_policy como INFO (un
-- aviso de "si querías exponer esta tabla por la API, te faltan
-- políticas"), no como vulnerabilidad, y no reporta ningún otro hallazgo
-- de seguridad. Comprobado el 2026-12-03.
--
-- LO QUE SÍ IMPORTA, ENTONCES
-- ---------------------------
-- 1. Que la clave de servicio siga siendo secreta: vive en los secretos
--    de Streamlit Cloud y no está en el repositorio. Si alguna vez se
--    expone, hay que rotarla en Supabase ese mismo día.
-- 2. La puerta de entrada de la aplicación, que es su login propio.
--    Revisado: bcrypt con coste 12, token firmado con HMAC-SHA256,
--    caducidad diaria, comparación con compare_digest, y si falta la
--    clave de firma no se acepta ningún token. Está bien hecho.
-- 3. Lo que queda por mejorar ahí, cuando se quiera: los hashes de las
--    contraseñas están en app.py. No son reversibles, pero cualquiera
--    con acceso al repositorio podría atacarlos sin prisa; lo suyo sería
--    moverlos a los secretos o a una tabla.
--
-- CUÁNDO TOCARÍA ESCRIBIR POLÍTICAS DE VERDAD
-- -------------------------------------------
-- El día que la aplicación deje de usar la clave de servicio y pase a
-- la autenticación de Supabase, con un usuario por persona. Ese día las
-- políticas no son decoración: son el control de acceso. Hasta
-- entonces, el control de acceso es el rol que guarda la sesión de la
-- propia aplicación (admin / asesor_limitado / doctor_limitado).
--
-- =====================================================================
-- VERIFICACIÓN (solo lectura: se puede correr cuando se quiera)
-- =====================================================================
-- Lo que tiene que salir: rls_activo = true y politicas = 0 en TODAS
-- las tablas. Una tabla con rls_activo = false SÍ sería un agujero de
-- verdad -- quedaría legible con la clave pública -- y es lo único que
-- hay que vigilar aquí.

select c.relname                                       as tabla,
       c.relrowsecurity                                as rls_activo,
       (select count(*) from pg_policies p
         where p.schemaname = 'public'
           and p.tablename = c.relname)                as politicas,
       case
         when not c.relrowsecurity then '⚠️ SIN RLS: revisar'
         else 'ok (cerrada)'
       end                                             as estado
from pg_class c
join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public'
  and c.relkind = 'r'
order by c.relrowsecurity, c.relname;

-- Al crear una tabla nueva (incluidas las de respaldo de una
-- migración), hay que acordarse de:
--     alter table <nueva> enable row level security;
-- Sin eso queda abierta a la clave pública. Es la única regla de RLS
-- que este proyecto necesita hoy.
