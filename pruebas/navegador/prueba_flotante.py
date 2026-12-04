"""El panel flotante NO se lleva por delante lo que haya escrito."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador,
                   fuente_app, ok, quieta, terminar)

BASE = None
# El panel lleva el estado en la CLAVE del contenedor, no en una clase
# que ponga JavaScript despues: por eso hay dos claves posibles. Antes
# era una sola, la clase llegaba tarde, y el panel se veia un instante
# como una barra horizontal antes de saltar a su sitio.
PANEL = ".st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado"
ABIERTO = ".st-key-bv_flotante_abierto"
CERRADO = ".st-key-bv_flotante_cerrado"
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
        panel = pg.locator(PANEL)
        ok("el panel existe", await panel.count() == 1)
        caja = await panel.bounding_box()
        ok("esta FIJO en una esquina (abajo a la derecha)",
           caja and caja["x"] > 900 and caja["y"] > 800, f"{caja}")
        ok("cerrado ocupa poco", caja and caja["height"] < 140, f"alto={caja['height']:.0f}")
        # El recuadro blanco de 430 px es del panel ABIERTO. Cerrado tiene
        # que ser la pastilla y nada mas. Esto ya se rompio una vez y la
        # suite no lo noto: la regla base lleva dos atributos y le gana
        # por peso a la clase sola de "cerrado", asi que el boton salia
        # con el rectangulo blanco detras aunque todo lo demas funcionara.
        pinta = await panel.first.evaluate("""el => {
            const e = getComputedStyle(el);
            return {fondo: e.backgroundColor, sombra: e.boxShadow,
                    borde: e.borderTopWidth, relleno: e.paddingTop};
        }""")
        ok("cerrado es solo la pastilla, no el recuadro del panel abierto",
           caja and caja["width"] < 300, f"ancho={caja and caja['width']:.0f} px")
        ok("y no arrastra fondo, sombra, borde ni relleno propios",
           pinta["fondo"] in ("rgba(0, 0, 0, 0)", "transparent")
           and pinta["sombra"] == "none" and pinta["borde"] == "0px"
           and pinta["relleno"] == "0px", str(pinta))
        # Lo que fallaba: el boton quedaba debajo de los iconos de Streamlit
        choca = await pg.evaluate("""() => {
            const p = document.querySelector('.st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado').getBoundingClientRect();
            const i = document.getElementById('bv-falsos-iconos').getBoundingClientRect();
            return !(p.bottom <= i.top || p.top >= i.bottom
                     || p.right <= i.left || p.left >= i.right);
        }""")
        ok("NO se solapa con los iconos de Streamlit Cloud", not choca,
           "el panel se monta encima de ellos" if choca else "")
        boton = await pg.locator(PANEL).get_by_role("button").first.bounding_box()
        tapado = await pg.evaluate("""(b) => {
            const el = document.elementFromPoint(b.x + b.width/2, b.y + b.height/2);
            return !el || !el.closest('.st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado');
        }""", boton)
        ok("el boton de abrir se puede pulsar, nada lo tapa", not tapado)
        pos = await pg.evaluate("""() => getComputedStyle(
            document.querySelector('.st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado')).position""")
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
        await pg.locator(PANEL).get_by_role("button").first.click()
        await pg.wait_for_timeout(4000)
        ok("el panel se abrio",
           await pg.locator(PANEL).get_by_role("textbox").count() > 0)
        caja2 = await pg.locator(PANEL).bounding_box()
        ok("abierto sigue fijo y cabe en pantalla",
           caja2 and caja2["height"] > 140 and caja2["y"] + caja2["height"] <= 1105,
           f"{caja2}")

        # EL PARPADEO. Al abrirlo se veia un instante como una barra de
        # lado a lado y luego saltaba a su sitio: la clase que lo
        # encuadra la ponia un <script> DESPUES de que Streamlit hubiera
        # dibujado el panel, y en ese hueco el contenido abierto se
        # maquetaba con las reglas de "cerrado" (width:auto, sin
        # recuadro). Ahora el estado viaja en la clave del contenedor,
        # asi que el navegador lo recibe ya bien puesto.
        ok("abierto, el contenedor ya trae su clase puesta",
           await pg.locator(ABIERTO).count() == 1,
           "sin esto la clase llega tarde y el panel parpadea")
        ok("y no se estira de lado a lado",
           caja2 and caja2["width"] <= 470, f"{caja2 and caja2['width']} px de ancho")
        # La ✕ no se puede esconder al bajar por el panel: con una
        # historia larga habia que volver a subir del todo para cerrar.
        # Lo que se desplaza es el CUERPO, no el panel entero.
        # En una pantalla alta el panel no llega a desplazarse y la
        # comprobacion pasaria siempre sin mirar nada. Se encoge la
        # ventana para que haya scroll de verdad.
        await pg.set_viewport_size({"width": 1500, "height": 420})
        await pg.wait_for_timeout(1500)
        bajado = await pg.locator(PANEL).first.evaluate("""el => {
            // Se baja del todo lo que se pueda bajar: el panel y el
            // cuerpo. Asi, si el que se desplaza vuelve a ser el panel
            // entero, la ✕ se va de la vista y esta prueba lo dice.
            const cuerpo = el.querySelector('.st-key-bv_flotante_cuerpo');
            el.scrollTop = el.scrollHeight;
            if (cuerpo) { cuerpo.scrollTop = cuerpo.scrollHeight; }
            const b = el.querySelector('.st-key-bv_flotante_toggle button');
            const p = el.getBoundingClientRect(), r = b.getBoundingClientRect();
            return {hay_cuerpo: !!cuerpo,
                    bajo: Math.max(el.scrollTop, cuerpo ? cuerpo.scrollTop : 0),
                    alto: cuerpo ? cuerpo.scrollHeight : el.scrollHeight,
                    x_dentro: r.top >= p.top - 1 && r.bottom <= p.bottom + 1};
        }""")
        ok("el cuerpo del panel es lo que se desplaza, no el panel entero",
           bajado.get("hay_cuerpo"),
           "sin cuerpo propio, la cabecera se va con el scroll")
        ok("y se desplaza de verdad (si no, no se estaria probando nada)",
           (bajado.get("bajo") or 0) > 0, str(bajado))
        ok("y la ✕ sigue a la vista despues de bajar del todo",
           bajado.get("x_dentro"), str(bajado))
        await pg.set_viewport_size({"width": 1500, "height": 1100})
        await pg.wait_for_timeout(1200)

        ok("no queda ningun JavaScript poniendo la clase a mano",
           "bv-abierto" not in fuente_app().replace("'bv-abierto'", "")
           or "classList" not in fuente_app(),
           "si vuelve el script, vuelve el parpadeo")
        busc = pg.locator(PANEL).get_by_role("textbox").first
        await busc.fill("1000000001")
        await pg.keyboard.press("Enter")
        await pg.wait_for_timeout(7000)
        try:
            bb = pg.locator(PANEL).get_by_role("button", name=re.compile("Buscar"))
            if await bb.count(): await bb.first.click()
        except Exception: pass
        await pg.wait_for_timeout(7000)
        texto_panel = await pg.locator(PANEL).inner_text()
        # Con un solo resultado la app abre su ficha directamente, sin
        # pasar por la lista de coincidencias.
        ok("el panel ENCUENTRA al otro paciente y abre su ficha",
           "1000000001" in texto_panel,
           texto_panel[-220:].replace("\n", " | "))
        ok("y trae su historial, no solo el nombre",
           "historia" in texto_panel.lower() or "trabajo" in texto_panel.lower(),
           "")

        # EL BORDE DE ARRIBA. La barra propia de Streamlit es fija, mide
        # 60 px y lleva z-index 999990; el panel va con 9990, asi que le
        # pasa por debajo. Con el techo antiguo (100vh - 120px) el panel
        # llegaba hasta los 34 px y su borde superior quedaba tapado: se
        # veia cortado. Hay que mirarlo CON LA HISTORIA YA CARGADA y la
        # ventana encogida -- con el panel vacio el contenido no da de si
        # y el techo no manda, asi que la comprobacion pasaria sola.
        await pg.set_viewport_size({"width": 1500, "height": 420})
        await pg.wait_for_timeout(1500)
        arriba = await pg.locator(PANEL).first.evaluate("""el => {
            const r = el.getBoundingClientRect();
            const c = el.querySelector('.st-key-bv_flotante_cuerpo');
            const h = document.querySelector('[data-testid="stHeader"]');
            const hr = h && h.getBoundingClientRect();
            return {panel_top: Math.round(r.top),
                    barra_hasta: hr ? Math.round(hr.bottom) : 0,
                    alto_panel: Math.round(r.height),
                    cuerpo_desborda: !!c && c.scrollHeight > c.clientHeight + 1};
        }""")
        # Primero, que haya algo que limitar: con el panel holgado el
        # borde nunca llegaria arriba y lo de abajo pasaria solo. El que
        # muerde es el techo del CUERPO -- el del panel queda unos px por
        # encima --, asi que lo que se comprueba es que el cuerpo
        # desborde, que es tener mas historia de la que cabe.
        ok("hay mas historia de la que cabe (si no, no se prueba nada)",
           arriba["cuerpo_desborda"], str(arriba))
        ok("el borde de arriba no se mete debajo de la barra de Streamlit",
           arriba["panel_top"] >= arriba["barra_hasta"], str(arriba))
        await pg.set_viewport_size({"width": 1500, "height": 1100})
        await pg.wait_for_timeout(1200)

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
           await pg.locator(PANEL).count() == 1)
        ok("y conserva la busqueda al cambiar de modulo",
           "1000000001" in (await pg.locator(PANEL).inner_text()),
           (await pg.locator(PANEL).inner_text())[:80].replace("\n"," | "))

        await pg.screenshot(path=f"{S}/panel_flotante.png")
        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(m())
terminar()