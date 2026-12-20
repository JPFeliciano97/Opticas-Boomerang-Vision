
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (PANEL_FLOTANTE, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
# Comprueba de verdad que NINGUN modulo conserva la pestaña Historial,
# esperando a que el modulo cambie antes de leer las pestañas.
import asyncio, re
from playwright.async_api import async_playwright



CHROME = exige_navegador()

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME,
                                      args=["--no-sandbox", "--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1000})).new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(4000)
        # entrar
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin")
            await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click()
            await pg.wait_for_timeout(6000)

        # 3 en Facturación: Cobrar, Anular, Editar y Reimprimir viven
        # dentro de «Buscar Factura».
        for modulo, esperadas in [("Consultorio", 4), ("Óptica y Facturación", 3)]:
            print(f"\n== {modulo} ==")
            await pg.get_by_role("button", name=re.compile(modulo)).first.click()
            # esperar a que el encabezado del modulo cambie de verdad
            for _ in range(30):
                await pg.wait_for_timeout(1000)
                cuerpo = await pg.inner_text("body")
                if modulo.split()[0].upper() in cuerpo.upper():
                    break
            pest = [t.strip() for t in await pg.get_by_role("tab").all_inner_texts()]
            print(f"  {len(pest)} pestañas: {pest}")
            ok(f"{modulo}: sin pestaña Historial",
               not any("istorial" in t for t in pest) or
               all("Editar Historia" in t for t in pest if "istorial" in t.lower() or "Historia" in t),
               "")
            ok(f"{modulo}: quedan {esperadas} pestañas", len(pest) == esperadas, f"son {len(pest)}")
            ok(f"{modulo}: el panel flotante esta presente",
               await pg.locator(PANEL_FLOTANTE).count() == 1)

        ok("sin errores de javascript", not errores, str(errores[:3]))
        await nav.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()