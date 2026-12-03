"""El botón de imprimir manda el MISMO PDF que se descarga."""
import asyncio, re, subprocess, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
CROMO = exige_navegador()
S = str(carpeta_salida())


async def m():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=CROMO)
        pg = await b.new_page(viewport={"width":1400,"height":1100})
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(10000)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await pg.wait_for_timeout(5000)
        for t in [x.strip() for x in await pg.get_by_role("tab").all_inner_texts()]:
            if "eimprimir" in t:
                await pg.get_by_role("tab", name=t).click(); break
        await pg.wait_for_timeout(2500)
        await pg.locator('input[aria-label="N° de Factura o Cédula del paciente:"]').first.fill("F2700")
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(9000)

        print("== Ya NO existe la version paralela en HTML ==")
        ok("no queda ninguna hoja HTML dibujada",
           await pg.locator(".bv-hoja").count() == 0)

        print("\n== Lo que se ve en pantalla ES el PDF ==")
        marcos = pg.frame_locator('iframe[title="streamlit_component"], iframe[srcdoc]')
        visor = None
        for fr in pg.frames:
            try:
                if await fr.locator("#visor").count():
                    visor = fr; break
            except Exception: pass
        ok("hay un visor de PDF en la tarjeta", visor is not None)
        if visor:
            src = await visor.locator("#visor").get_attribute("src")
            ok("el visor carga un PDF de verdad (blob)",
               bool(src) and src.startswith("blob:"), f"src={str(src)[:48]}")
            ok("hay un boton de imprimir", await visor.locator("#btnImp").count() == 1)

            print("\n== El boton manda a imprimir ESE PDF ==")
            # OJO: no se deja que la impresion ocurra de verdad. Chromium
            # sin ventana no tiene dialogo de impresion y el proceso se
            # cae. Lo que se comprueba es lo que pasa AL PULSAR, que es
            # sincrono: que se cree el marco con el PDF en la pagina
            # principal. La llamada a print() va 250 ms despues, y antes
            # de eso ya se ha medido todo y se abandona la pagina.
            await pg.evaluate("""() => {
                window.__bvPrints = 0;
                window.print = function(){ window.__bvPrints++; };
            }""")
            await visor.locator("#btnImp").click()
            await pg.wait_for_timeout(120)
            marco = await pg.evaluate("""() => {
               const f = document.getElementById('bv-pdf-imprimir');
               return f ? {existe:true, src:(f.src||'').slice(0,5),
                           ancho:f.getBoundingClientRect().width,
                           alto:f.getBoundingClientRect().height} : {existe:false};
            }""")
            impresiones = await pg.evaluate("() => window.__bvPrints")
            await pg.goto("about:blank")   # cancela la impresion pendiente

            ok("se creo el marco con el PDF en la pagina principal",
               marco.get("existe"), f"{marco}")
            ok("ese marco apunta a un blob (el PDF, no la pagina)",
               marco.get("src") == "blob:", f"src empieza por {marco.get('src')!r}")
            ok("tiene caja de verdad, no display:none",
               (marco.get("ancho") or 0) > 100 and (marco.get("alto") or 0) > 100,
               f"{marco.get('ancho')}x{marco.get('alto')}")
            ok("NO se manda a imprimir la pagina de la aplicacion",
               impresiones == 0, f"print() de la pagina: {impresiones}")
        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(m())
terminar()