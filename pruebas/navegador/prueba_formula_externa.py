"""
La formula externa queda tambien en el historial del paciente.

La que el paciente trae de fuera se teclea en la factura, y tiene que
quedar TAMBIEN en su historial, no solo en la factura.

Se factura a proposito con formato de impresion "Cerca", que es el caso
delicado: la factura imprime la formula convertida y sin adicion, pero
la historia tiene que guardar la que venia en el papel.
"""
import asyncio, json, re, sys, pathlib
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
DOC = "1000000000"


def historias(doc):
    db = datos_actuales()
    return [h for h in db.get("historias_clinicas", [])
            if h.get("paciente_documento") == doc]

async def escribir(pg, etiqueta, valor):
    c = pg.locator(f'input[aria-label="{etiqueta}"]')
    if await c.count():
        await c.first.fill(str(valor)); await pg.keyboard.press("Tab")
        await pg.wait_for_timeout(1000); return True
    return False

async def facturar(pg, origen, con_rx=True, formato=None):
    await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
    await pg.wait_for_timeout(5000)
    await escribir(pg, "🔍 Buscar Cédula del Paciente:", DOC)
    await pg.wait_for_timeout(4000)
    # st.pills se dibuja como BOTONES, no como radios. Buscandolos por
    # el rol "radio" no se encontraba nada, el origen seguia en
    # "Formula del Sistema" y la prueba medía otra cosa.
    # Sin exact: el texto del boton trae espacios alrededor.
    # "No aplica" sale dos veces (Rx y montura) y el de Rx va
    # primero en la pagina, asi que .first es el correcto.
    r = pg.get_by_role("radio", name=re.compile(re.escape(origen)))
    if not await r.count():
        raise RuntimeError(f"no encontre la opcion {origen!r}")
    # st.pills se APAGA al volver a pulsar la que ya esta marcada, y
    # entonces no hay ninguna seleccionada y el boton de generar se
    # deshabilita. La propia app avisa de esto. Solo se pulsa si no
    # esta ya puesta.
    if (await r.first.get_attribute("aria-checked")) != "true":
        await r.first.click(); await pg.wait_for_timeout(4000)
    if con_rx:
        for etiqueta, valor in (("Esfera OD", "-2.50"), ("Cilindro OD", "-1.00"),
                                ("Eje OD", "10"), ("Esfera OI", "-2.25"),
                                ("Cilindro OI", "-0.75"), ("Eje OI", "170"),
                                ("Adición (ADD)", "2.00")):
            await escribir(pg, etiqueta, valor)
    if formato:
        sel = pg.get_by_label("Formato de Impresión:")
        if await sel.count():
            await sel.first.click(); await pg.wait_for_timeout(900)
            op = pg.get_by_role("option", name=re.compile(formato))
            if await op.count():
                await op.first.click(); await pg.wait_for_timeout(2500)
    # Sin esto queda "Montura de Vitrina" y, sin elegir montura del
    # stock, el boton de generar se queda deshabilitado.
    mp = pg.get_by_role("radio", name=re.compile("Montura del Paciente"))
    if not await mp.count():
        raise RuntimeError("no encontre la opcion de montura del paciente")
    if (await mp.first.get_attribute("aria-checked")) != "true":
        await mp.first.click(); await pg.wait_for_timeout(3000)
    await escribir(pg, "Descripción final:", "LENTES DE PRUEBA")
    await escribir(pg, "Valor Subtotal ($)", "100000")
    await escribir(pg, "Abono Inicial ($)", "100000")
    gen = pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes")).first
    if await gen.is_disabled():
        cuerpo = await pg.inner_text("body")
        avisos = [l for l in cuerpo.split("\n")
                  if any(x in l for x in ("⚠️", "Debes", "obligat", "falta", "Falta"))]
        print("  [diagnostico] el boton esta DESHABILITADO. Avisos en pantalla:")
        for a in avisos[:8]: print("     ·", a.strip()[:110])
        vals = await pg.evaluate("""() => Array.from(document.querySelectorAll('input'))
            .filter(e=>e.getBoundingClientRect().height>0)
            .map(e=>[e.getAttribute('aria-label'), e.value])""")
        print("  [diagnostico] campos y su valor:")
        for k, v in vals: print(f"     · {k}: {v!r}")
        await pg.screenshot(path=f"{S}/ext_deshabilitado.png", full_page=True)
        raise RuntimeError("boton deshabilitado")
    await gen.click()
    # El aviso de exito es un toast y dura unos segundos: se va mirando
    # mientras tanto en vez de leer la pagina una sola vez al final,
    # cuando ya se ha ido.
    visto = ""
    for _ in range(28):
        await pg.wait_for_timeout(500)
        try:
            t = await pg.inner_text("body")
        except Exception:
            continue
        if "Venta registrada" in t and "Venta registrada" not in visto:
            visto += t
        if "historial del paciente" in t:
            visto += t
    await pg.wait_for_timeout(3000)
    return visto + await pg.inner_text("body")

async def m():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=CROMO, args=["--no-sandbox","--headless=new"])
        pg = await b.new_page(viewport={"width":1400,"height":1100})
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(10000)

        antes = len(historias(DOC))
        print(f"\n== 1. FORMULA EXTERNA, imprimiendo en formato Cerca ==")
        print(f"  historias del paciente antes: {antes}")
        cuerpo = await facturar(pg, "Fórmula Externa", con_rx=True, formato="Cerca")
        ok("la venta se registro", "Venta registrada" in cuerpo)
        despues = historias(DOC)
        ok("se creo UNA historia nueva", len(despues) == antes + 1,
           f"antes {antes}, ahora {len(despues)}")
        if len(despues) == antes + 1:
            nueva = sorted(despues, key=lambda h: h.get("fecha") or "")[-1]
            print(f"  historia guardada: OD={nueva.get('rx_final_od')!r} "
                  f"OI={nueva.get('rx_final_oi')!r} ADD={nueva.get('adicion')!r}")
            ok("avisa en pantalla de que quedo en el historial",
               "historial del paciente" in cuerpo,
               "el aviso viaja en el mensaje de exito, que sobrevive al rerun")
            ok("guarda la formula de LEJOS, la del papel",
               "-2.50" in (nueva.get("rx_final_od") or ""),
               f"OD={nueva.get('rx_final_od')!r} -- si dijera -0.50 estaria "
               f"guardando la de cerca")
            ok("conserva la adicion (en Cerca la factura la borra)",
               "2.00" in (nueva.get("adicion") or ""), f"ADD={nueva.get('adicion')!r}")
            ok("queda marcada como externa",
               "EXTERNA" in (nueva.get("observaciones") or "").upper(),
               (nueva.get("observaciones") or "")[:70])
            ok("dice con que factura se registro",
               "factura" in (nueva.get("observaciones") or "").lower())
            ok("dice que NO es una refraccion de la optica",
               "no es una refracción" in (nueva.get("observaciones") or "").lower())
            ok("el motivo la identifica", "EXTERNA" in (nueva.get("motivo_consulta") or ""))
            ok("no queda marcada como pendiente de revisar",
               not nueva.get("pendiente_revisar"))
            ok("cuenta como registro actual, no legado",
               nueva.get("origen") == "ACTUAL", str(nueva.get("origen")))
            # La VENTA si guarda la convertida: cada cosa en su sitio
            db = datos_actuales()
            ventas = sorted(db.get("ventas_facturacion", []),
                            key=lambda v: v.get("fecha_venta") or "")
            if ventas:
                ok("la FACTURA si guarda la formula convertida a cerca",
                   "-0.50" in (ventas[-1].get("rx_final_od") or ""),
                   f"factura OD={ventas[-1].get('rx_final_od')!r}")

        print(f"\n== 2. Sin formula (No aplica): no debe crear historia ==")
        antes2 = len(historias(DOC))
        cuerpo2 = await facturar(pg, "No aplica", con_rx=False)
        ok("la venta se registro", "Venta registrada" in cuerpo2)
        ok("NO se creo ninguna historia", len(historias(DOC)) == antes2,
           f"antes {antes2}, ahora {len(historias(DOC))}")

        print(f"\n== 3. Formula del Sistema: tampoco duplica ==")
        antes3 = len(historias(DOC))
        cuerpo3 = await facturar(pg, "Fórmula del Sistema", con_rx=False)
        ok("la venta se registro", "Venta registrada" in cuerpo3)
        ok("NO se duplica la historia que ya existia",
           len(historias(DOC)) == antes3, f"antes {antes3}, ahora {len(historias(DOC))}")

        print("\n== 4. Y sirve: al abrir al paciente en Consultorio sale esa formula ==")
        # Esto es lo que da sentido a todo: guardar la formula no vale de
        # nada si despues no aparece donde se atiende al paciente.
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await pg.wait_for_timeout(6000)
        caja = pg.locator('input[aria-label="🔍 Cargar paciente existente (Cédula):"]')
        await caja.first.fill(DOC); await caja.first.press("Enter")
        await pg.wait_for_timeout(4000)
        await pg.get_by_role("button", name="Buscar", exact=True).first.click()
        await pg.wait_for_timeout(7000)
        # El aviso vive DENTRO de la pestaña de Refracción, y el texto de
        # una pestaña que no está abierta no cuenta como visible: hay que
        # abrirla antes de leer la página.
        await pg.get_by_role("tab", name=re.compile("Refracción")).first.click()
        await pg.wait_for_timeout(2500)
        cuerpo4 = await pg.inner_text("body")
        ok("avisa de que los campos traen la graduacion anterior",
           "graduación anterior" in cuerpo4)
        esf = await pg.get_by_label("Esfera OD", exact=True).first.input_value()
        cil = await pg.get_by_label("Cilindro OD", exact=True).first.input_value()
        eje = await pg.get_by_label("Eje OD", exact=True).first.input_value()
        add = await pg.get_by_label("Adición", exact=True).first.input_value()
        print(f"  campos de Refraccion: esfera={esf} cilindro={cil} eje={eje} add={add}")
        ok("la esfera es la de la formula externa", esf == "-2.50", esf)
        ok("el cilindro tambien", cil == "-1.00", cil)
        ok("y el eje", eje == "10", eje)
        ok("y la adicion", add == "2.00", add)

        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(m())
terminar()