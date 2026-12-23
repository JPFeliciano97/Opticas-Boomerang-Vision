"""
Nueva Venta: los lentes más vendidos, a un toque en la descripción.

Se fabrican ventas recientes «LENTES BLUE + MONTURA…» (3) y «LENTES POLY
BLUE + …» (2). En Nueva Venta, con «Montura de Vitrina»:

  · salen BLUE y POLY BLUE debajo de la descripción;
  · al tocar BLUE la descripción queda «LENTES BLUE + MONTURA REF.»;
  · al elegir después la montura, el lente se conserva
    («LENTES BLUE + MONTURA KRYSTAL REF. KNM28»);
  · tocar POLY BLUE cambia el lente sin tocar la montura;
  · cambiar a «Montura del Paciente» o «No aplica» cambia la descripción
    (antes se quedaba «LENTES + MONTURA REF.»), con el lente;
  · lo escrito a mano de otra forma no se toca;
  · Analítica dice los lentes más vendidos del mes.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, entrar, exige_navegador, ok,  # noqa: E402
                   quieta, terminar)

DOC = "1000000000"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    desc = {"F2700": "LENTES BLUE + MONTURA REF. 1", "F2701": "LENTES BLUE + MONTURA REF. 2",
            "F2702": "LENTES  blue + MONTURA REF. 3", "F2703": "LENTES POLY BLUE + MONTURA X",
            "F2704": "LENTES POLY BLUE + KIT"}
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] in desc:
            v["descripcion"] = desc[v["numero_factura"]]
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-lentes-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        caja = pg.locator('input[aria-label="🔍 Buscar paciente (cédula o nombre):"]').first
        await caja.fill(DOC)
        await caja.press("Tab")
        await quieta(pg)

        lentes = pg.locator(".st-key-tipo_lente_sel")
        opciones = await lentes.get_by_role("radio").all_inner_texts()
        ok("salen los lentes más vendidos, el más vendido primero",
           [o.strip() for o in opciones] == ["BLUE", "POLY BLUE"], str(opciones))
        desc = pg.get_by_label("Descripción final:", exact=True)
        await lentes.get_by_role("radio", name="BLUE", exact=True).click()
        await quieta(pg)
        ok("al tocar uno queda en la descripción",
           await desc.input_value() == "LENTES BLUE + MONTURA REF.", await desc.input_value())
        ok("y ese deja de ofrecerse",
           [o.strip() for o in await lentes.get_by_role("radio").all_inner_texts()] == ["POLY BLUE"])

        await pg.get_by_role("combobox", name=re.compile("Montura de la vitrina")).click()
        await pg.get_by_role("option", name=re.compile(r"^KNM28 ·")).click()
        await quieta(pg)
        ok("elegir la montura después conserva el lente",
           await desc.input_value() == "LENTES BLUE + MONTURA KRYSTAL REF. KNM28", await desc.input_value())

        await lentes.get_by_role("radio", name="POLY BLUE", exact=True).click()
        await quieta(pg)
        ok("y cambiar el lente no toca la montura",
           await desc.input_value() == "LENTES POLY BLUE + MONTURA KRYSTAL REF. KNM28",
           await desc.input_value())

        print("\n== de dónde sale la montura ==")
        origen = pg.locator(".st-key-origen_montura_sel")
        await origen.get_by_role("radio", name="Montura del Paciente").click()
        await quieta(pg)
        ok("con la del paciente, la descripción lo dice (con el lente)",
           await desc.input_value() == "LENTES POLY BLUE EN MONTURA DEL PACIENTE", await desc.input_value())
        await origen.get_by_role("radio", name="No aplica").click()
        await quieta(pg)
        ok("«No aplica» es un servicio",
           (await desc.input_value()).startswith("SERVICIO / OTRO"), await desc.input_value())
        await origen.get_by_role("radio", name="Montura de Vitrina").click()
        await quieta(pg)
        ok("y de vuelta a la vitrina", await desc.input_value() == "LENTES + MONTURA REF.",
           await desc.input_value())
        await desc.fill("GAFAS DE SOL GRADUADAS")
        await desc.press("Tab")
        await quieta(pg)
        await origen.get_by_role("radio", name="Montura del Paciente").click()
        await quieta(pg)
        ok("lo escrito a mano de otra forma no se toca",
           await desc.input_value() == "GAFAS DE SOL GRADUADAS", await desc.input_value())

        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.first.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Ventas")).first.click()
        await quieta(pg)
        _linea = next((l for l in (await pg.inner_text("body")).replace("**", "").splitlines()
                       if "Lentes más vendidos del mes" in l), "")
        ok("Analítica dice los lentes más vendidos del mes",
           "Lentes más vendidos del mes: BLUE (3) · POLY BLUE (2)" in _linea, _linea)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
