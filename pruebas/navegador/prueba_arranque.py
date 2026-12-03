"""
La app arranca, se ve y no tira errores de javascript.

Es la prueba mas tonta y la mas util: si esta falla, cualquier otra
cosa que digan las demas pruebas da igual.
"""
import asyncio
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, carpeta_salida, entrar,  # noqa: E402
                   ok, quieta, terminar)

from playwright.async_api import async_playwright  # noqa: E402

MODULOS = ["Consultorio", "Óptica y Facturación", "Control de Trabajos",
           "Inventario", "Caja", "Analítica"]


async def main(url):
    async with async_playwright() as p:
        nav, pg, errores = await abrir_navegador(p)
        await entrar(pg, url)
        tardo = await quieta(pg)
        print(f"  la pantalla se queda quieta en {tardo} ms")

        cuerpo = await pg.inner_text("body")
        ok("la app carga", "Boomerang" in cuerpo or len(cuerpo) > 500,
           cuerpo[:120].replace("\n", " "))
        ok("no quedo en la pantalla de login",
           not await pg.get_by_label("Contraseña").count())

        for m in MODULOS:
            tiene = await pg.get_by_role("button", name=m).count()
            ok(f"se ve el modulo {m}", tiene > 0)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(carpeta_salida() / "arranque.png"),
                            full_page=True)
        await nav.close()


with app_corriendo() as app:
    asyncio.run(main(app.url))
terminar()
