"""
Corregir un gasto de caja ya guardado, en el navegador.

Se abre el editor de un gasto, se le cambia todo y se abre la BASE para
ver qué quedó escrito de verdad. Y se comprueban las cuatro cosas que
no pueden pasar:

  · que un cero de más (900.000 en vez de 90.000) entre sin que nadie
    lo confirme cuando el valor es alto;
  · que guardar un gasto que nació de un pago a laboratorio cambie su
    valor: el pago diría una cosa y la caja otra;
  · que abrir y guardar sin tocar nada cambie la forma de pago de los
    gastos antiguos, que traen valores fuera de la lista;
  · que «Cancelar» escriba algo.

Las bases de demo traen fechas fijas y «Corregir Gastos Recientes»
enseña solo los últimos días, así que la base se fabrica al vuelo con
los gastos de esta semana.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
HACE = lambda n: HOY - datetime.timedelta(days=n)  # noqa: E731

ENEL, ARRIENDO, OTRO = 802, 800, None   # OTRO se elige al fabricar


def fabricar_base():
    global OTRO
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for i, g in enumerate(db["gastos_caja"]):
        g["fecha_gasto"] = HACE(1 + i % 3).strftime("%Y-%m-%dT10:30:00-05:00")
    # Un gasto con una forma de pago que no está en la lista del
    # desplegable, como los 4.702 migrados con «DESCONOCIDO».
    otro = next(g for g in db["gastos_caja"]
                if g["id_gasto"] not in (ENEL, ARRIENDO)
                and str(g.get("estado") or "ACTIVO") != "ANULADO")
    otro["metodo_pago"] = "DESCONOCIDO"
    OTRO = otro["id_gasto"]
    enel = next(g for g in db["gastos_caja"] if g["id_gasto"] == ENEL)
    enel["fecha_gasto"] = HACE(3).strftime("%Y-%m-%dT10:30:00-05:00")
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-corregir-gasto-"))
    ruta = carpeta / "db_corregir_gasto.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def gasto(gid):
    return next(g for g in datos_actuales()["gastos_caja"] if g["id_gasto"] == gid)


def dia_co(iso):
    return datetime.datetime.fromisoformat(
        str(iso).replace("Z", "+00:00")).astimezone(BOGOTA)


async def elegir(pg, clave, opcion):
    # Por su rol, como las demás pruebas: en esta versión de Streamlit
    # el desplegable no lleva data-baseweb='select' hasta que se abre.
    await pg.locator(f".st-key-{clave}").get_by_role("combobox").first.click()
    await pg.wait_for_timeout(500)
    await pg.get_by_role("option", name=opcion, exact=True).first.click()
    await pg.wait_for_timeout(1500)


async def escribir(pg, clave, texto):
    caja = pg.locator(f".st-key-{clave} input").first
    await caja.fill(texto)
    await caja.press("Tab")
    await pg.wait_for_timeout(1800)


async def poner_dia(pg, clave, fecha):
    trozos = pg.locator(f".st-key-{clave} [role='spinbutton']")
    await trozos.nth(0).click()
    for t in (f"{fecha.day:02d}", f"{fecha.month:02d}", str(fecha.year)):
        await pg.keyboard.type(t, delay=90)
    await pg.keyboard.press("Escape")
    await pg.wait_for_timeout(2500)


async def abrir(pg, gid):
    await pg.locator(f".st-key-editar_gasto_{gid} button").click()
    await quieta(pg)
    await pg.wait_for_timeout(1500)


async def guardar(pg, gid):
    await pg.locator(f".st-key-eg_guardar_{gid} button").click()
    await pg.wait_for_timeout(4000)
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Cuadre de Caja")).first.click()
        await pg.wait_for_timeout(5000)
        base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
        if await base.count():
            await base.first.fill("200000")
            await pg.get_by_role("button", name=re.compile("Confirmar y Continuar")).first.click()
            await pg.wait_for_timeout(5000)
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)
        await pg.wait_for_timeout(2000)

        print("== la sección y el botón ==")
        cuerpo = await pg.inner_text("body")
        ok("la sección se llama «Corregir Gastos Recientes»",
           "Corregir Gastos Recientes" in cuerpo)
        ok("cada gasto tiene su botón ✏️ Corregir",
           await pg.locator(f".st-key-editar_gasto_{ENEL} button").count() == 1)
        ok("el gasto del pago a laboratorio se distingue en la lista",
           "pago a laboratorio" in cuerpo)

        print("\n== cancelar no escribe nada ==")
        antes = gasto(ENEL)
        await abrir(pg, ENEL)
        ok("al pulsar Corregir se abre el editor con lo que tiene el gasto",
           await pg.locator(f".st-key-eg_desc_{ENEL} input").input_value() == "ENEL",
           repr(await pg.locator(f".st-key-eg_desc_{ENEL} input").input_value()))
        ok("el valor sale con puntos de miles, como al registrar",
           await pg.locator(f".st-key-eg_monto_{ENEL} input").input_value() == "900.000",
           repr(await pg.locator(f".st-key-eg_monto_{ENEL} input").input_value()))
        ok("sin tocar nada, «Guardar» está apagado",
           await pg.locator(f".st-key-eg_guardar_{ENEL} button").is_disabled())
        await escribir(pg, f"eg_desc_{ENEL}", "ESTO NO SE GUARDA")
        await pg.locator(f".st-key-eg_cancelar_{ENEL} button").click()
        await quieta(pg)
        await pg.wait_for_timeout(1500)
        ok("«Cancelar» cierra el editor",
           await pg.locator(f".st-key-eg_desc_{ENEL}").count() == 0)
        ok("y no escribe nada en la base", gasto(ENEL) == antes,
           str({k: (antes.get(k), gasto(ENEL).get(k)) for k in antes
                if antes.get(k) != gasto(ENEL).get(k)}))

        print("\n== corregir de verdad ==")
        await abrir(pg, ENEL)
        ok("al volver a abrirlo trae lo de la base, no lo que se canceló",
           await pg.locator(f".st-key-eg_desc_{ENEL} input").input_value() == "ENEL")
        await escribir(pg, f"eg_desc_{ENEL}", "enel energia")
        await escribir(pg, f"eg_monto_{ENEL}", "90000")
        await elegir(pg, f"eg_metodo_{ENEL}", "NEQUI")
        await poner_dia(pg, f"eg_fecha_{ENEL}", HACE(1))
        resumen = await pg.locator(".stCaption, [data-testid='stCaptionContainer']") \
            .filter(has_text="Se guardará").first.inner_text()
        ok("antes de guardar dice exactamente qué va a cambiar",
           "$900.000" in resumen and "$90.000" in resumen and "NEQUI" in resumen,
           resumen[:200])
        ok("y avisa de que cambia el cuadre de otro día",
           "cambia el cuadre de caja" in await pg.inner_text("body"))
        await guardar(pg, ENEL)
        g = gasto(ENEL)
        ok("el concepto queda en mayúsculas", g["descripcion"] == "ENEL ENERGIA",
           repr(g["descripcion"]))
        ok("el valor queda en 90.000", int(float(g["monto"])) == 90000, repr(g["monto"]))
        ok("la forma de salida queda en NEQUI", g["metodo_pago"] == "NEQUI",
           repr(g["metodo_pago"]))
        dt = dia_co(g["fecha_gasto"])
        ok("el gasto pasa al día elegido", dt.date() == HACE(1), g["fecha_gasto"])
        ok("y conserva su hora (10:30), que es la que ordena el cuadre",
           (dt.hour, dt.minute) == (10, 30), g["fecha_gasto"])
        ok("queda constancia de quién lo cambió", bool(g.get("modificado_por")),
           repr(g.get("modificado_por")))
        ok("al guardar, el editor se cierra",
           await pg.locator(f".st-key-eg_desc_{ENEL}").count() == 0)

        print("\n== un cero de más ==")
        await abrir(pg, ENEL)
        await escribir(pg, f"eg_monto_{ENEL}", "9000000")
        ok("un valor alto pide confirmación",
           await pg.locator(f".st-key-eg_alto_{ENEL}").count() == 1)
        await guardar(pg, ENEL)
        ok("sin marcar la casilla, NO se guarda",
           int(float(gasto(ENEL)["monto"])) == 90000, repr(gasto(ENEL)["monto"]))
        await pg.locator(f".st-key-eg_cancelar_{ENEL} button").click()
        await quieta(pg)

        print("\n== el gasto de un pago a laboratorio ==")
        antes = gasto(ARRIENDO)
        await abrir(pg, ARRIENDO)
        ok("explica por qué el dinero no se toca aquí",
           "Pagos a" in await pg.inner_text("body")
           and "dejarían de cuadrar" in await pg.inner_text("body"))
        ok("el valor está bloqueado",
           await pg.locator(f".st-key-eg_monto_{ARRIENDO} input").is_disabled())
        ok("el día está bloqueado",
           await pg.locator(f".st-key-eg_fecha_{ARRIENDO} [role='spinbutton']").first
           .get_attribute("aria-disabled") == "true")
        await escribir(pg, f"eg_desc_{ARRIENDO}", "ARRIENDO DEL LOCAL")
        await guardar(pg, ARRIENDO)
        g = gasto(ARRIENDO)
        ok("el concepto sí se cambia", g["descripcion"] == "ARRIENDO DEL LOCAL",
           repr(g["descripcion"]))
        ok("y el valor sigue siendo el del pago",
           g["monto"] == antes["monto"] and g["metodo_pago"] == antes["metodo_pago"]
           and g["fecha_gasto"] == antes["fecha_gasto"],
           str({k: (antes[k], g[k]) for k in ("monto", "metodo_pago", "fecha_gasto")}))

        print("\n== una forma de pago antigua no se pierde ==")
        await abrir(pg, OTRO)
        # Lo elegido se lee del valor del combobox: el texto del bloque
        # cerrado solo trae la etiqueta del campo.
        _met = await pg.locator(f".st-key-eg_metodo_{OTRO}").get_by_role(
            "combobox").first.input_value()
        ok("el desplegable enseña la forma de pago que tiene",
           _met == "DESCONOCIDO", repr(_met))
        await elegir(pg, f"eg_tipo_{OTRO}",
                     "📅 Mensual" if gasto(OTRO).get("tipo_gasto") != "MENSUAL" else "🗓️ Diario")
        await guardar(pg, OTRO)
        ok("cambiando solo el tipo, la forma de pago sigue siendo DESCONOCIDO",
           gasto(OTRO)["metodo_pago"] == "DESCONOCIDO", repr(gasto(OTRO)["metodo_pago"]))

        print("\n== no se deja un gasto vacío ==")
        await abrir(pg, OTRO)
        await escribir(pg, f"eg_desc_{OTRO}", "   ")
        antes = gasto(OTRO)
        await guardar(pg, OTRO)
        ok("con el concepto vacío avisa", "no puede quedar vacío" in await pg.inner_text("body"))
        ok("y no guarda", gasto(OTRO) == antes)

        await pg.screenshot(path=str(S / "corregir_gasto.png"), full_page=True)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
