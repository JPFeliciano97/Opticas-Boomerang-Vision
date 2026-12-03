"""La pestaña Corregir de Pagos a Laboratorios: que se entienda y que
el orden por lo que falta por pagar ordene de verdad."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_lab.json"
CHROME = exige_navegador()
S = str(carpeta_salida())

def plata(texto):
    """Saca el 'debe $1.234.000' de una etiqueta y lo pasa a numero."""
    m = re.search(r"debe \$([\d.]+)", texto)
    return int(m.group(1).replace(".", "")) if m else None

async def opciones_de(pg, etiqueta):
    """Abre un desplegable y devuelve sus opciones, sin elegir nada."""
    sel = pg.get_by_label(etiqueta, exact=True).locator("visible=true").first
    await sel.click(); await pg.wait_for_timeout(1200)
    ops = [t.strip() for t in await pg.get_by_role("option").all_inner_texts()]
    # Cerrar de verdad: si la capa del desplegable se queda abierta,
    # el siguiente clic choca contra ella y Playwright se queda
    # esperando sin decir por que.
    await pg.keyboard.press("Escape"); await pg.wait_for_timeout(600)
    for _ in range(10):
        if not await pg.get_by_role("option").count():
            break
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400)
    await pg.wait_for_timeout(600)
    return ops

async def elegir(pg, etiqueta, texto):
    sel = pg.get_by_label(etiqueta, exact=True).locator("visible=true").first
    await sel.click(); await pg.wait_for_timeout(1200)
    await pg.get_by_role("option", name=re.compile(re.escape(texto))).first.click()
    await pg.wait_for_timeout(4500)
    for _ in range(8):
        if not await pg.get_by_role("option").count():
            break
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400)

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1400,"height":1150})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await pg.wait_for_timeout(8000)
        await pg.get_by_role("button", name=re.compile("Pagos a Laboratorios")).first.click()
        await pg.wait_for_timeout(7000)
        await pg.get_by_role("tab", name=re.compile("Corregir")).first.click()
        await pg.wait_for_timeout(4000)
        cuerpo = await pg.inner_text("body")

        print("\n== lo que se ve nada más entrar ==")
        ok("se ve que hay DOS cosas que se pueden corregir",
           "Una factura del laboratorio" in cuerpo and "Un abono que le hiciste" in cuerpo,
           "antes el de abonos estaba escondido en una barra plegada")
        ok("nada queda detrás de un desplegable plegado",
           "Corregir o anular un abono ya registrado" not in cuerpo)
        ok("hay filtro de laboratorio y de estado",
           "Laboratorio" in cuerpo and "Estado" in cuerpo)
        ok("y un control para ordenar", "Ordenar por" in cuerpo)
        _v_estado = await pg.get_by_label("Estado", exact=True).locator(
            "visible=true").first.input_value()
        ok("arranca mostrando las que faltan por pagar", _v_estado == "Por pagar",
           f"el filtro Estado vale {_v_estado!r}")
        ok("dice cuántas hay y cuánto falta",
           bool(re.search(r"\d+ factura\(s\) con ese filtro", cuerpo))
           and "falta por pagar" in cuerpo)

        print("\n== el orden por lo que falta por pagar ORDENA ==")
        ops = await opciones_de(pg, "¿Cuál factura?")
        montos = [plata(o) for o in ops if plata(o) is not None]
        print(f"  primeras deudas en la lista: {montos[:6]}")
        ok("hay facturas en la lista", len(montos) >= 5, f"{len(montos)}")
        ok("van de mayor a menor deuda",
           montos == sorted(montos, reverse=True),
           f"{montos[:8]} — si no, el orden es decorativo")

        print("\n== cambiar el orden cambia la lista ==")
        await elegir(pg, "Ordenar por", "Más recientes primero")
        ops2 = await opciones_de(pg, "¿Cuál factura?")
        montos2 = [plata(o) for o in ops2 if plata(o) is not None]
        ok("con otro orden la lista NO sale igual",
           montos2 != montos, f"{montos2[:6]}")
        await elegir(pg, "Ordenar por", "Lo que falta por pagar")

        print("\n== filtrar por laboratorio ==")
        lab = next((o for o in await opciones_de(pg, "Laboratorio") if o != "Todos"), None)
        await elegir(pg, "Laboratorio", lab)
        ops3 = await opciones_de(pg, "¿Cuál factura?")
        ok(f"solo quedan facturas de {lab}",
           bool(ops3) and all(lab in o for o in ops3), f"{ops3[:3]}")
        await elegir(pg, "Laboratorio", "Todos")

        print("\n== al elegir una factura se ven sus tres cifras ==")
        sel = pg.get_by_label("¿Cuál factura?", exact=True).locator("visible=true").first
        await sel.click(); await pg.wait_for_timeout(1200)
        await pg.get_by_role("option").first.click(); await pg.wait_for_timeout(5000)
        cuerpo2 = await pg.inner_text("body")
        for etq in ("Total de la factura", "Ya abonado", "Falta por pagar"):
            ok(f"se ve «{etq}»", etq in cuerpo2)
        ok("y el formulario para corregirla", "N° de factura del laboratorio" in cuerpo2)
        await pg.screenshot(path=f"{S}/lab_despues_2.png", full_page=True)

        print("\n== el lado de los abonos ==")
        # Cerrar cualquier capa de desplegable que haya quedado abierta:
        # intercepta el clic y Playwright espera sin decir por que.
        for _ in range(8):
            if not await pg.get_by_role("option").count():
                break
            await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400)
        await pg.get_by_role("radio", name=re.compile("Un abono")).first.click(force=True)
        await pg.wait_for_timeout(5000)
        cuerpo3 = await pg.inner_text("body")
        ok("tiene su propio filtro y orden",
           "Ordenar por" in cuerpo3 and "Ver anulados" in cuerpo3)
        ok("dice cuántos abonos hay",
           bool(re.search(r"\d+ abono\(s\) con ese filtro", cuerpo3)))
        # Quitar los anulados: con ellos en la lista el primero era uno
        # anulado, que a proposito no muestra el "quedaria" -- la prueba
        # medía el caso equivocado.
        _n_con = len([o for o in await opciones_de(pg, "¿Qué abono?")])
        await pg.get_by_role("checkbox", name=re.compile("Ver anulados")).first.click(force=True)
        await pg.wait_for_timeout(4500)
        _ops_sin = await opciones_de(pg, "¿Qué abono?")
        ok("quitar «Ver anulados» deja fuera los anulados",
           len(_ops_sin) < _n_con and not any("ANULADO" in o for o in _ops_sin),
           f"con anulados {_n_con}, sin ellos {len(_ops_sin)}")
        sel2 = pg.get_by_label("¿Qué abono?", exact=True).locator("visible=true").first
        await sel2.click(); await pg.wait_for_timeout(1200)
        await pg.get_by_role("option").first.click(); await pg.wait_for_timeout(5000)
        cuerpo4 = await pg.inner_text("body")
        ok("al elegirlo se ve a qué factura pertenece",
           "Total de la factura" in cuerpo4 and "Abonado en total" in cuerpo4,
           "antes solo se veía el monto, sin saber contra qué factura iba")
        _elegido = await sel2.input_value()
        print(f"  abono elegido: {_elegido!r}")
        print("  texto alrededor:",
              " | ".join(l.strip() for l in cuerpo4.split("\n")
                         if l.strip() and ("abono" in l.lower() or "qued" in l.lower()
                                           or "ANULADO" in l))[:260])
        ok("y dice cómo quedaría la factura con ese monto",
           "quedaría" in cuerpo4, "con un abono ACTIVO este aviso debe salir")
        await pg.screenshot(path=f"{S}/lab_despues_3.png", full_page=True)

        ok("sin errores de javascript", not err, str(err[:2]))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()