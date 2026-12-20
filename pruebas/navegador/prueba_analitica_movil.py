"""
Analítica en el teléfono: las cuatro cifras del mes, de dos en dos.

Streamlit apila las columnas en pantalla chica, y las cuatro cifras, una
debajo de otra, llenaban la primera pantalla. Ahora van en dos filas de
dos; en el ordenador siguen en una fila de cuatro. Y sin recuadro
alrededor ni scroll horizontal.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

JS = """() => [...document.querySelectorAll('.st-key-analitica_cifras [data-testid="stMetric"]')]
          .map(m => Math.round(m.getBoundingClientRect().y))"""


async def abrir_analitica(pg, movil):
    if movil:
        b = pg.locator('[data-testid="stExpandSidebarButton"]')
        if await b.count():
            await b.first.click()
            await pg.wait_for_timeout(600)
    await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
    await quieta(pg)
    if movil:
        c = pg.locator('[data-testid="stSidebarCollapseButton"] button')
        if await c.count() and await c.first.is_visible():
            await c.first.click()
            await pg.wait_for_timeout(600)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        errores = []

        pg = await (await nav.new_context(**p.devices["iPhone 13"])).new_page()
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await abrir_analitica(pg, movil=True)
        filas = await pg.evaluate(JS)
        ok("en el teléfono, cuatro cifras en dos filas de dos",
           len(filas) == 4 and len(set(filas)) == 2, str(filas))
        ok("sin scroll horizontal",
           await pg.evaluate("document.documentElement.scrollWidth - innerWidth") <= 2)
        borde = await pg.evaluate("""() => { const e = document.querySelector('.st-key-analitica_cifras');
            return e ? getComputedStyle(e).borderTopStyle : 'no está'; }""")
        ok("y sin recuadro alrededor", borde in ("none", "hidden"), borde)

        pc = await (await nav.new_context(viewport={"width": 1440, "height": 900})).new_page()
        pc.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pc, url)
        await abrir_analitica(pc, movil=False)
        filas = await pc.evaluate(JS)
        ok("en el ordenador, las cuatro en una fila", len(filas) == 4 and len(set(filas)) == 1, str(filas))

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
