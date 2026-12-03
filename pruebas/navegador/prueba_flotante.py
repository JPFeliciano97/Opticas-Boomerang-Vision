"""El panel flotante NO se lleva por delante lo que haya escrito."""
import asyncio, re, sys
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
        pg = await b.new_page(viewport={"width":1500,"height":1100}, device_scale_factor=2)
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(11000)

        # Los iconos de Streamlit Cloud ("Manage app" y el distintivo)
        # viven pegados a la esquina de abajo a la derecha y en local no
        # existen. Se simulan con su tamano real para comprobar que el
        # panel NO los pisa ni ellos a el.
        await pg.evaluate("""() => {
            const d = document.createElement('div');
            d.id = 'bv-falsos-iconos';
            d.style.cssText = 'position:fixed;right:10px;bottom:10px;'
                            + 'width:150px;height:50px;z-index:9999;';
            document.body.appendChild(d);
        }""")

        print("== El panel esta ahi, cerrado y sin estorbar ==")
        panel = pg.locator(".st-key-bv_flotante")
        ok("el panel existe", await panel.count() == 1)
        caja = await panel.bounding_box()
        ok("esta FIJO en una esquina (abajo a la derecha)",
           caja and caja["x"] > 900 and caja["y"] > 800, f"{caja}")
        ok("cerrado ocupa poco", caja and caja["height"] < 140, f"alto={caja['height']:.0f}")
        # Lo que fallaba: el boton quedaba debajo de los iconos de Streamlit
        choca = await pg.evaluate("""() => {
            const p = document.querySelector('.st-key-bv_flotante').getBoundingClientRect();
            const i = document.getElementById('bv-falsos-iconos').getBoundingClientRect();
            return !(p.bottom <= i.top || p.top >= i.bottom
                     || p.right <= i.left || p.left >= i.right);
        }""")
        ok("NO se solapa con los iconos de Streamlit Cloud", not choca,
           "el panel se monta encima de ellos" if choca else "")
        boton = await pg.locator(".st-key-bv_flotante").get_by_role("button").first.bounding_box()
        tapado = await pg.evaluate("""(b) => {
            const el = document.elementFromPoint(b.x + b.width/2, b.y + b.height/2);
            return !el || !el.closest('.st-key-bv_flotante');
        }""", boton)
        ok("el boton de abrir se puede pulsar, nada lo tapa", not tapado)
        pos = await pg.evaluate("""() => getComputedStyle(
            document.querySelector('.st-key-bv_flotante')).position""")
        ok("el CSS de .st-key- SI se aplica (position fixed)", pos == "fixed", f"position={pos}")

        print("\n== Escribo en la historia clinica ==")
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await pg.wait_for_timeout(6000)
        caja_doc = pg.locator('input[aria-label="Documento de Identidad:"]')
        if not await caja_doc.count():
            cajas = pg.get_by_role("textbox")
            caja_doc = cajas.first
        await caja_doc.first.fill("1000000000")
        await pg.keyboard.press("Tab"); await pg.wait_for_timeout(5000)
        # Un campo cualquiera de la consulta
        escrito = None
        for etq in ("Motivo de Consulta:", "Motivo de Consulta", "Último Control:"):
            c = pg.locator(f'input[aria-label="{etq}"], textarea[aria-label="{etq}"]')
            if await c.count():
                await c.first.fill("CONTROL ANUAL DE PRUEBA")
                await pg.keyboard.press("Tab"); await pg.wait_for_timeout(2500)
                escrito = etq; break
        ok("pude escribir en un campo de la consulta", escrito is not None, f"campo={escrito}")

        print("\n== Abro el panel y busco a OTRO paciente ==")
        await pg.locator(".st-key-bv_flotante").get_by_role("button").first.click()
        await pg.wait_for_timeout(4000)
        ok("el panel se abrio",
           await pg.locator(".st-key-bv_flotante").get_by_role("textbox").count() > 0)
        caja2 = await pg.locator(".st-key-bv_flotante").bounding_box()
        ok("abierto sigue fijo y cabe en pantalla",
           caja2 and caja2["height"] > 140 and caja2["y"] + caja2["height"] <= 1105,
           f"{caja2}")
        busc = pg.locator(".st-key-bv_flotante").get_by_role("textbox").first
        await busc.fill("1000000001")
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(7000)
        try:
            bb = pg.locator(".st-key-bv_flotante").get_by_role("button", name=re.compile("Buscar"))
            if await bb.count(): await bb.first.click()
        except Exception: pass
        await pg.wait_for_timeout(7000)
        texto_panel = await pg.locator(".st-key-bv_flotante").inner_text()
        # Con un solo resultado la app abre su ficha directamente, sin
        # pasar por la lista de coincidencias.
        ok("el panel ENCUENTRA al otro paciente y abre su ficha",
           "1000000001" in texto_panel,
           texto_panel[-220:].replace("\n", " | "))
        ok("y trae su historial, no solo el nombre",
           "historia" in texto_panel.lower() or "trabajo" in texto_panel.lower(),
           "")

        print("\n== LO ESCRITO SIGUE AHI ==")
        if escrito:
            c = pg.locator(f'input[aria-label="{escrito}"], textarea[aria-label="{escrito}"]')
            valor = await c.first.input_value() if await c.count() else "(el campo desaparecio)"
            ok("el campo de la consulta conserva lo que escribi",
               valor == "CONTROL ANUAL DE PRUEBA", f"vale {valor!r}")
        doc_val = await caja_doc.first.input_value() if await caja_doc.count() else "?"
        ok("el documento buscado sigue puesto", doc_val == "1000000000", f"vale {doc_val!r}")


        print("\n== Las pestañas de Historial ya no estan ==")
        pestanas = [t.strip() for t in await pg.get_by_role("tab").all_inner_texts()]
        print(f"  pestañas del Consultorio: {pestanas}")
        ok("Consultorio ya no tiene pestaña Historial",
           not any("Historial" in t for t in pestanas), f"{pestanas}")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await pg.wait_for_timeout(6000)
        pest2 = [t.strip() for t in await pg.get_by_role("tab").all_inner_texts()]
        print(f"  pestañas de Facturación: {pest2}")
        ok("Facturación ya no tiene pestaña Historial",
           not any("Historial" in t for t in pest2), f"{pest2}")
        ok("el panel sigue estando en Facturación",
           await pg.locator(".st-key-bv_flotante").count() == 1)
        ok("y conserva la busqueda al cambiar de modulo",
           "1000000001" in (await pg.locator(".st-key-bv_flotante").inner_text()),
           (await pg.locator(".st-key-bv_flotante").inner_text())[:80].replace("\n"," | "))

        await pg.screenshot(path=f"{S}/panel_flotante.png")
        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(m())
terminar()