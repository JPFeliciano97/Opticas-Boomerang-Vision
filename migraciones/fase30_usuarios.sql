-- =====================================================================
-- FASE 30 — Los usuarios, en la base y no en el código
-- =====================================================================
-- Dar de alta a alguien, quitarle el acceso o cambiarle la contraseña
-- obligaba a cambiar app.py y volver a desplegar. Con esta tabla se hace
-- desde ⚙️ Configuración → Usuarios.
--
-- La tabla nace VACÍA. La primera vez que la app arranca con ella, copia
-- dentro los usuarios que hoy están en el código (USUARIOS_PERMITIDOS),
-- con sus mismas contraseñas: nadie tiene que cambiar nada para entrar.
-- Así ningún hash de contraseña se escribe en un archivo nuevo.
--
-- Solo se guarda el hash bcrypt, nunca la contraseña.
--
-- Solo CREA una tabla nueva: no toca ningún dato existente. Si la tabla
-- no existe o no se puede leer, la app entra con la lista del código.
--
-- RLS activado y sin políticas, como el resto de tablas: con la clave
-- pública no se puede leer ni escribir.
-- =====================================================================

create table if not exists usuarios_app (
    usuario           text primary key,        -- con lo que se entra (la cédula)
    nombre            text not null,
    rol               text not null
                      check (rol in ('admin', 'asesor_limitado', 'doctor_limitado')),
    hash              text not null,           -- bcrypt; nunca la contraseña
    consultorio       boolean not null default false,  -- entra a Consultorio
    activo            boolean not null default true,
    creado_por        text,
    creado_fecha      timestamptz not null default now(),
    modificado_por    text,
    modificado_fecha  timestamptz
);

alter table usuarios_app enable row level security;

comment on table usuarios_app is
'Quién entra a la app: rol, si entra a Consultorio y si está activo. '
'Solo el hash bcrypt de la contraseña. Se edita desde Configuración.';


-- =====================================================================
-- VERIFICACIÓN (solo lectura; no enseña los hashes)
-- =====================================================================
select usuario, nombre, rol, consultorio, activo from usuarios_app order by nombre;


-- =====================================================================
-- PARA DESHACERLO
-- =====================================================================
-- La app vuelve a entrar con la lista del código. Se pierden los
-- usuarios y contraseñas creados o cambiados desde la app.
--
--   drop table if exists usuarios_app;
