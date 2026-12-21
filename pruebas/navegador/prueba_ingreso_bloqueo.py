"""
Ingreso: tras 5 contraseñas fallidas, ese usuario queda bloqueado un rato.

La app está publicada en internet y el ingreso no limitaba los intentos:
se podían probar contraseñas sin parar. Ahora:

  · 5 fallos seguidos con un usuario lo bloquean (aunque luego se
    escriba la contraseña buena);
  · los demás usuarios entran como siempre.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

import bcrypt
from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

CLAVE = "clave-de-prueba-123"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    h = bcrypt.hashpw(CLAVE.encode(), bcrypt.gensalt(rounds=4)).decode()
    for usuario, nombre in (("victima", "Usuario Atacado"), ("otra", "Otra Persona")):
        db["usuarios_app"].append({"usuario": usuario, "nombre": nombre, "rol": "admin",
                                   "hash": h, "consultorio": False, "activo": True})
    ruta = pathlib.Path(carpeta) / "ingreso.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def intentar(pg, usuario, clave):
    await pg.get_by_label("Usuario (Documento)").fill(usuario)
    await pg.get_by_label("Contraseña").fill(clave)
    await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).click()
    await quieta(pg)
    return await pg.inner_text("body")


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1100})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Cerrar Sesión")).click()
        await quieta(pg)
        ok("sale la pantalla de ingreso",
           await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).count() == 1)

        for i in range(5):
            cuerpo = await intentar(pg, "victima", f"mala-{i}")
        ok("cada fallo dice que no es correcta", "incorrectos" in cuerpo)
        cuerpo = await intentar(pg, "victima", CLAVE)
        ok("al sexto, ni con la buena entra: está bloqueado",
           "Demasiados intentos" in cuerpo
           and await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).count() == 1)

        cuerpo = await intentar(pg, "otra", CLAVE)
        ok("otro usuario entra como siempre",
           "Otra Persona" in cuerpo
           and await pg.get_by_role("button", name=re.compile("Iniciar Sesión")).count() == 0)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url))
    terminar()
