"""De punta a punta: escribo una observacion y la busco EN EL PDF."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, carpeta_salida, exige_navegador,  # noqa: E402
                   ok, pdf_para_imprimir, terminar, texto_de_pdf)

BASE = None
CROMO = exige_navegador()
S = str(carpeta_salida())
OBS = "LENTE DERECHO CON RAYON, EL CLIENTE LO ACEPTA"


async def escribir(pg, etiqueta, valor):
    c = pg.locator(f'input[aria-label="{etiqueta}"]')
    if await c.count():
        await c.first.fill(valor); await pg.keyboard.press("Tab")
        await pg.wait_for_timeout(1200); return True
    return False

async def m():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=CROMO)
        pg = await b.new_page(viewport={"width":1400,"height":1100})
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(10000)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await pg.wait_for_timeout(5000)
        await escribir(pg, "🔍 Buscar Cédula del Paciente:", "1000000000")
        await pg.wait_for_timeout(4000)
        try:
            await pg.get_by_role("radio", name=re.compile("Montura del Paciente")).first.click()
            await pg.wait_for_timeout(3000)
        except Exception: pass
        await escribir(pg, "Descripción final:", "LENTES DE PRUEBA")
        await escribir(pg, "Valor Subtotal ($)", "100000")
        await escribir(pg, "Abono Inicial ($)", "100000")

        puesta = await escribir(pg, "Observaciones de la factura (opcional)", OBS)
        ok("existe el campo de observaciones de la factura", puesta)

        await pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes")).first.click()
        await pg.wait_for_timeout(14000)
        cuerpo = await pg.inner_text("body")
        ok("la venta se registro", "Venta registrada" in cuerpo)

        # El PDF que el panel manda a imprimir va embebido en el
        # componente: se lee de ahi, que es el documento de verdad.
        papel = await pdf_para_imprimir(pg, guardar_en=f"{S}/obs_e2e.pdf")
        ok("se pudo leer el PDF que se va a imprimir", bool(papel),
           f"{len(papel) / 1024:.0f} KB" if papel else "no se encontro")
        if papel:
            txt = texto_de_pdf(papel)
            U = " ".join(txt.upper().split())
            ok("LA OBSERVACION SALE IMPRESA EN EL PDF", "RAYON" in U,
               "texto OBS encontrado: " + (re.search(r"OBS:[^\n]{0,60}", txt) or [None]) .group(0)
               if re.search(r"OBS:[^\n]{0,60}", txt) else "no aparece 'OBS:'")
            ok("sale en las DOS copias", U.count("RAYON") >= 2,
               f"veces que aparece: {U.count('RAYON')}")
        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(m())
terminar()