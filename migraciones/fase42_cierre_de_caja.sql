-- =====================================================================
-- Fase 42: el cierre de caja (contar la gaveta al final del día)
-- =====================================================================
--
-- La Caja calcula cuánto efectivo debería haber en la gaveta, pero no
-- había dónde anotar cuánto había de verdad al cerrar. Ahora, en
-- 💵 Caja › Resumen, quien cierra cuenta los billetes, lo escribe, y la
-- app guarda la comparación del día:
--
--   cierres_caja   una fila por día: lo que debía haber, lo contado, la
--                  diferencia (positiva si sobra, negativa si falta), una
--                  nota opcional, y quién y a qué hora contó.
--
-- Volver a contar el mismo día reemplaza la fila (la clave es la fecha),
-- y el cambio queda en «Qué se cambió», con el valor de antes.
--
-- Solo una tabla nueva: nada existente cambia. Igual que las demás, con
-- RLS y sin políticas: la app entra con su clave de servidor; desde
-- fuera, nada.
-- ---------------------------------------------------------------------

create table if not exists cierres_caja (
    fecha          date primary key,
    base           bigint,
    esperado       bigint not null,
    contado        bigint not null,
    diferencia     bigint not null,
    nota           text,
    cerrado_por    text,
    cerrado_en     timestamptz not null default now()
);

alter table cierres_caja enable row level security;


-- ---------------------------------------------------------------------
-- Comprobación: la tabla, vacía.
-- ---------------------------------------------------------------------
-- select count(*) from cierres_caja;
