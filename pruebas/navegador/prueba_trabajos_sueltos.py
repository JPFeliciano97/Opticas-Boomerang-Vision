
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (PANEL_FLOTANTE, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_sueltos.json"
# Los 1.118 trabajos del cuaderno sin nombre: hasta ahora no se podian
# ver desde ningun sitio. Esta prueba busca por el numero del cuaderno.
import asyncio, re
from playwright.async_api import async_playwright


CHROME = exige_navegador()

async def buscar(pg, texto):
    panel = pg.locator(PANEL_FLOTANTE)
    caja = panel.get_by_role("textbox").first
    await caja.fill(texto); await caja.press("Enter"); await pg.wait_for_timeout(3000)
    b = panel.get_by_role("button", name=re.compile("Buscar"))
    if await b.count(): await b.first.click()
    await pg.wait_for_timeout(6000)
    return await panel.inner_text()

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1100})).new_page()
        err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(4000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await pg.wait_for_timeout(7000)
        await pg.locator(PANEL_FLOTANTE).get_by_role("button").first.click()
        await pg.wait_for_timeout(4000)

        print("\n== buscando el numero del cuaderno de una fila sin nombre ==")
        t = await buscar(pg, "4477")
        print("  " + t[:260].replace("\n", " | "))
        ok("ya NO dice que no encontro nada", "No se encontró" not in t, "")
        ok("avisa de que no lleva a ningun paciente",
           "no lleva a ningún paciente" in t or "sin nombre anotado" in t)
        ok("salen los DOS trabajos con ese numero",
           t.count("N° 4477") == 2, f"veces que aparece: {t.count('N° 4477')}")
        ok("enseña la formula, que es el dato que interesa",
           "-2,00-0,50 X 10" in t, "")
        ok("y el tipo de lente", "POLY AR" in t)
        ok("y el importe", "185.000" in t, "")
        ok("dice que no se sabe de quien es",
           "no se puede saber de quién son" in t)

        print("\n== un numero que no existe sigue diciendo que no hay nada ==")
        t2 = await buscar(pg, "999777")
        ok("no inventa resultados", "No se encontró" in t2,
           t2[:120].replace("\n"," | "))

        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=str(carpeta_salida() / "sueltos.png"))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()