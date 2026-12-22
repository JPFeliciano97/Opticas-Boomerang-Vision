"""
Si la base no responde, cada pantalla lo dice en claro.

Antes, cuando una lectura principal fallaba (las ventas del día en Caja,
los trabajos en Control de Trabajos, las historias en Dirección
Científica...), salía el error genérico de Streamlit en rojo («This app
has encountered an error»), sin decir qué pasó ni qué hacer. Ahora sale
«la base de datos no respondió» con un botón para volver a intentar, y
la pantalla no sigue con listas vacías que dirían que no hay ventas.

Aquí la tabla de ventas falla a propósito (FAKE_FALLA) y se recorren los
módulos que la leen.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

MODULOS = ["Óptica y Facturación", "Caja", "Control de Trabajos", "Pagos a Laboratorios",
           "Analítica", "Dirección Científica"]


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1440, "height": 1000})
        await entrar(pg, url)
        lateral = pg.locator('[data-testid="stSidebar"]')
        for m in MODULOS:
            await lateral.get_by_role("button", name=re.compile(re.escape(m))).first.click()
            await quieta(pg)
            trazas = await pg.locator('[data-testid="stException"]').count()
            aviso = await pg.get_by_text("la base de datos no respondió").count()
            # En Óptica y Facturación y en Pagos a Laboratorios el aviso queda
            # en una pestaña de más adelante (la primera no lee ventas): se
            # cuenta aunque esa pestaña no sea la que está a la vista.
            reintentar = await pg.get_by_role("button", name=re.compile("Volver a intentar"),
                                              include_hidden=True).count()
            ok(f"{m}: lo dice en claro, con un botón para reintentar, y sin el error de Streamlit",
               trazas == 0 and aviso >= 1 and reintentar >= 1,
               f"trazas={trazas} aviso={aviso} botón={reintentar}")
        # El botón vuelve a leer: con la base aún caída, el mismo aviso (y
        # no un error nuevo).
        await pg.get_by_role("button", name=re.compile("Volver a intentar")).first.click()
        await quieta(pg)
        ok("reintentar con la base aún caída: el mismo aviso",
           await pg.get_by_text("la base de datos no respondió").count() >= 1
           and await pg.locator('[data-testid="stException"]').count() == 0)
        await nav.close()


if __name__ == "__main__":
    with app_corriendo(None, entorno_extra={"FAKE_FALLA": "ventas_facturacion:select"}) as app:
        asyncio.run(main(app.url))
    terminar()
