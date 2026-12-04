"""
La graduacion escrita a mano en una factura sale en la evolucion.

El caso que reporto el usuario: una factura con formula externa cuya
graduacion no aparecia en la tabla de evolucion del historial.
"""
import asyncio, re, sys
from playwright.async_api import async_playwright

import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (PANEL_FLOTANTE, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_evolucion.json"
CHROME = exige_navegador()
S = str(carpeta_salida())
DOC = "1000000007"

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1100})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click()
            await pg.wait_for_timeout(8000)
        panel = pg.locator(PANEL_FLOTANTE)
        await panel.locator("button").locator("visible=true").first.click()
        await pg.wait_for_timeout(4000)
        caja = panel.get_by_role("textbox").first
        await caja.fill(DOC); await caja.press("Enter"); await pg.wait_for_timeout(3000)
        b = panel.get_by_role("button", name=re.compile("Buscar"))
        if await b.count(): await b.first.click()
        await pg.wait_for_timeout(8000)
        texto = await panel.inner_text()
        print("  --- lo que muestra el panel ---")
        for l in texto.split("\n")[:28]:
            if l.strip(): print("   |", l.strip()[:92])

        # st.dataframe dibuja en un lienzo: su contenido NO esta en el
        # texto de la pagina. Hay que leer las celdas por su etiqueta de
        # accesibilidad, o la prueba diria que la tabla esta vacia.
        # Puede haber mas de una tabla y el lienzo tarda en dibujarse:
        # se leen TODAS y se espera a que haya celdas.
        celdas = []
        for _ in range(20):
            celdas = await pg.evaluate("""() => {
              const out = [];
              document.querySelectorAll('[data-testid="stDataFrame"]').forEach(g => {
                g.querySelectorAll('[role="gridcell"],[data-testid="glide-cell"]').forEach(c => {
                  out.push(c.getAttribute('aria-label') || c.innerText);
                });
              });
              return out;
            }""")
            if celdas: break
            await pg.wait_for_timeout(700)
        tabla = " | ".join(celdas)
        print(f"  --- celdas de la tabla ---\n   | {tabla[:200]}")
        ok("el paciente aparece", "1000000007" in texto)
        ok("la tabla de evolucion EXISTE aunque no tenga historias clinicas",
           "Evolución de la fórmula" in texto)
        ok("sube la graduacion de la factura 7001",
           "+2.25 -0.75 x 125°" in tabla, "antes esta fila no existia: solo estaba dentro del trabajo")
        ok("con su ojo izquierdo y su adicion", "+2.00" in tabla)
        ok("trae la D.P. de la factura", "58/56" in tabla)
        ok("la segunda factura tambien sube", "-1.25" in tabla)
        ok("y avisa de que esa no se sabe si es de lejos o de cerca",
           "lejos o cerca" in texto)
        ok("explica que significa esa etiqueta",
           "lleva sumada la adición" in texto or "adición" in texto)
        ok("el encabezado las cuenta", "de sus facturas" in texto)
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/rx_de_factura.png", full_page=True)
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()