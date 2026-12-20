"""
Usuarios en la base (fase 30), de principio a fin.

  · La primera vez, la tabla vacía se llena con los usuarios del código,
    con sus mismas contraseñas (el hash) y quién entra a Consultorio.
  · Configuración → Usuarios los enseña.
  · Crear uno guarda un hash bcrypt, nunca la contraseña.
  · Cambiarle el rol a otro se guarda y queda en el historial.
  · Quitarse el acceso a uno mismo no se deja.
  · Cambiar una contraseña cambia el hash, y el historial dice que
    cambió sin guardar ni el hash ni la contraseña.
  · Si a la sesión abierta le quitan el acceso, sale a la pantalla de
    entrada; y el usuario nuevo entra con su contraseña.
"""
import asyncio
import json
import pathlib
import re
import sys

import bcrypt
from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, base_actual, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

NUEVO, CLAVE, CLAVE2 = "55667788", "clave-segura-1", "otra-clave-22"


def usuarios():
    return {u["usuario"]: u for u in datos_actuales().get("usuarios_app", [])}


def historial(registro):
    return [h for h in datos_actuales().get("historial_cambios", [])
            if h.get("tabla") == "usuarios_app" and str(h.get("registro")) == registro]


async def abrir_usuarios(pg):
    await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
    await quieta(pg)
    await pg.get_by_role("tab", name=re.compile("Usuarios")).click()
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== la primera vez ==")
        u = usuarios()
        ok("la tabla se llena con los usuarios del código", len(u) == 6, str(sorted(u)))
        yo = next((k for k, v in u.items() if v.get("consultorio")), None)
        ok("con su hash, no la contraseña",
           all(str(v.get("hash", "")).startswith("$2b$") for v in u.values()))
        ok("y quién entra a Consultorio", sum(1 for v in u.values() if v.get("consultorio")) == 3)

        await abrir_usuarios(pg)
        ok("Configuración → Usuarios los enseña",
           await pg.locator('[class*="st-key-usr_editar_"]').count() == 6)

        print("\n== crear ==")
        await pg.get_by_text("➕ Nuevo usuario").click()
        await quieta(pg)
        await pg.get_by_label("Usuario (normalmente, la cédula)").fill(NUEVO)
        await pg.get_by_label("Nombre", exact=True).fill("Ana (Asesora)")
        await pg.get_by_label("Contraseña", exact=True).fill(CLAVE)
        await pg.get_by_label("Repite la contraseña").fill(CLAVE)
        await pg.get_by_role("button", name=re.compile("Crear usuario")).click()
        await pg.wait_for_timeout(2500)
        await quieta(pg)
        n = usuarios().get(NUEVO, {})
        ok("se crea", n.get("nombre") == "Ana (Asesora)" and n.get("activo") is True, str({k: v for k, v in n.items() if k != "hash"}))
        ok("con un hash bcrypt de su contraseña",
           bool(n) and n["hash"] != CLAVE and bcrypt.checkpw(CLAVE.encode(), n["hash"].encode()))

        print("\n== cambiar el rol de otro ==")
        otro = next(k for k, v in usuarios().items() if v["rol"] == "admin" and k != yo and not v.get("consultorio"))
        await pg.locator(f".st-key-usr_editar_{otro} button").click()
        await quieta(pg)
        await pg.locator(f".st-key-usr_rol_{otro}").get_by_role("combobox").click()
        await pg.get_by_role("option", name="Asesor (limitado)").click()
        await quieta(pg)
        await pg.locator(f".st-key-usr_guardar_{otro} button").click()
        await pg.wait_for_timeout(2000)
        await quieta(pg)
        ok("se guarda", usuarios()[otro]["rol"] == "asesor_limitado")
        ok("y queda en el historial",
           any(h["campo"] == "rol" and h["despues"] == "asesor_limitado" for h in historial(otro)))

        print("\n== quitarme el acceso a mí mismo ==")
        await pg.locator(f".st-key-usr_editar_{yo} button").click()
        await quieta(pg)
        await pg.locator(f".st-key-usr_act_{yo} label").click()
        await quieta(pg)
        await pg.locator(f".st-key-usr_guardar_{yo} button").click()
        await quieta(pg)
        ok("no se deja", "a ti mismo" in await pg.inner_text("body")
           and usuarios()[yo]["activo"] is True)
        await pg.locator(f".st-key-usr_cerrar_{yo} button").click()
        await quieta(pg)

        print("\n== cambiar una contraseña ==")
        await pg.locator(f".st-key-usr_editar_{NUEVO} button").click()
        await quieta(pg)
        await pg.locator(f".st-key-usr_c1_{NUEVO} input").fill(CLAVE2)
        await pg.locator(f".st-key-usr_c2_{NUEVO} input").fill(CLAVE2)
        await pg.locator(f".st-key-usr_clave_{NUEVO} button").click()
        await pg.wait_for_timeout(2500)
        await quieta(pg)
        h = usuarios()[NUEVO]["hash"]
        ok("el hash cambia y vale la nueva", bcrypt.checkpw(CLAVE2.encode(), h.encode())
           and not bcrypt.checkpw(CLAVE.encode(), h.encode()))
        filas = historial(NUEVO)
        ok("el historial dice que cambió, sin hash ni contraseña",
           any(x["campo"] == "contraseña" for x in filas)
           and not any("$2b$" in str(x.get("antes")) + str(x.get("despues")) or CLAVE2 in str(x)
                       for x in filas), str(filas))

        print("\n== quitarle el acceso a la sesión abierta, y entrar con la nueva ==")
        ruta = base_actual()
        db = json.loads(ruta.read_text(encoding="utf-8"))
        for x in db["usuarios_app"]:
            if x["usuario"] == yo:
                x["activo"] = False
        ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
        # La lista de usuarios se lee con un minuto de caché.
        await pg.wait_for_timeout(62000)
        # Un clic que vuelve a ejecutar la app (cambiar de pestaña aquí no lo hace).
        await pg.get_by_role("button", name=re.compile("Caja")).first.click()
        await quieta(pg)
        ok("la sesión sin acceso sale a la pantalla de entrada",
           await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).count() == 1)
        await pg.get_by_label("Usuario (Documento)").fill(NUEVO)
        await pg.get_by_label("Contraseña").fill(CLAVE2)
        await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).click()
        await pg.wait_for_timeout(3000)
        await quieta(pg)
        ok("y el usuario nuevo entra con su contraseña",
           "Ana (Asesora)" in await pg.inner_text("body")
           and await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).count() == 0)
        ok("sin Consultorio (no se le dio)",
           await pg.get_by_role("button", name=re.compile("Consultorio")).count() == 0)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
