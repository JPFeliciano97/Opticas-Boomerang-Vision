"""
Editar una factura: el abono inicial va aparte de los cobros, y una
factura antigua se corrige sin tocar el dinero.

Factura 5430 (reciente): total 500.000, dejó 200.000 al comprar y
después se le cobraron 100.000 (cobro de saldo). Abono guardado 300.000.

  · El editor enseña «Abono inicial» 200.000, no el acumulado 300.000.
  · Corregir el inicial a 150.000 deja abono 250.000 y saldo 250.000:
    el cobro de después sigue contando.
  · Un inicial que con los cobros pase del total no se guarda.

Factura 5101 (antigua, fuera de las 10 últimas):
  · No sale en la lista, pero se encuentra buscándola.
  · Total, abono y forma de pago vienen bloqueados.
  · La fecha de entrega y la descripción se corrigen; el dinero queda
    igual en la base.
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
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
RECIENTE, ANTIGUA = "5430", "5101"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    ventas = [v for v in db["ventas_facturacion"]
              if v.get("origen") == "ACTUAL" and not str(v["numero_factura"]).startswith("MEN-")]
    molde = dict(ventas[0])
    # Doce facturas numeradas: la 5101 queda fuera de las 10 últimas.
    for i, num in enumerate(["5101", "5102"] + [str(5420 + k) for k in range(11)]):
        v = dict(molde, numero_factura=num, titular_nombre=f"CLIENTE {num}",
                 titular_doc=str(1000000000 + i), paciente_documento=str(1000000000 + i),
                 total=250000, abono=125000, saldo=125000, estado="ACTIVA",
                 metodo_pago="EFECTIVO", descripcion="GAFAS",
                 fecha_entrega="2026-01-10 10:00",
                 fecha_venta=(HOY - datetime.timedelta(days=60 - i)).strftime("%Y-%m-%dT10:00:00-05:00"))
        if num == RECIENTE:
            v.update(total=500000, abono=300000, saldo=200000)
        db["ventas_facturacion"].append(v)
    db["pagos_saldos"] = [{
        "id_pago": 801, "numero_factura": RECIENTE, "paciente_documento": "1000000012",
        "monto_pagado": 100000, "metodo_pago": "EFECTIVO",
        "fecha_pago": HOY.strftime("%Y-%m-%dT09:00:00-05:00"),
        "recargo_pct": None, "recargo_valor": 0, "recibido_por": "Rosa (Asesora)",
        "estado": "ACTIVO"}]
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-editar-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def venta(num):
    return next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == num)


async def guardar(pg):
    await pg.get_by_role("button", name=re.compile("Guardar Cambios")).click()
    await pg.wait_for_timeout(2500)
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Editar Reciente")).click()
        await quieta(pg)

        print("== factura reciente con un cobro después ==")
        await pg.locator(f'.st-key-sel_editar_{RECIENTE} button').click()
        await quieta(pg)
        inicial = pg.get_by_role("spinbutton", name="Abono inicial ($)", exact=True)
        ok("enseña el abono inicial, sin el cobro", await inicial.input_value() == "200000",
           repr(await inicial.input_value()))
        ok("y dice cuánto se cobró después", "$100.000" in await pg.inner_text("body"))

        await inicial.fill("450000")
        await guardar(pg)
        ok("inicial + cobro por encima del total no se guarda",
           int(venta(RECIENTE)["abono"]) == 300000 and "pasa del total" in await pg.inner_text("body"))

        await inicial.fill("150000")
        await guardar(pg)
        v = venta(RECIENTE)
        ok("guarda el inicial y el cobro sigue sumando",
           (int(v["abono"]), int(v["saldo"])) == (250000, 250000), f"{v['abono']} / {v['saldo']}")

        print("\n== factura antigua ==")
        await pg.locator(f'.st-key-sel_editar_{ANTIGUA} button').count()
        ok("no sale en la lista de las 10 últimas",
           await pg.locator(f'.st-key-sel_editar_{ANTIGUA}').count() == 0)
        await pg.get_by_label("Buscar por N° de factura, cédula o nombre").fill(ANTIGUA)
        await pg.get_by_label("Buscar por N° de factura, cédula o nombre").press("Enter")
        await quieta(pg)
        boton = pg.locator(f'.st-key-sel_editar_ant_{ANTIGUA} button')
        ok("pero se encuentra buscándola", await boton.count() == 1)
        await boton.click()
        await quieta(pg)
        ok("total bloqueado", await pg.get_by_role("spinbutton", name="Total ($)", exact=True).is_disabled())
        ok("abono bloqueado", await pg.get_by_role("spinbutton", name="Abono inicial ($)", exact=True).is_disabled())
        ok("y avisa por qué", "anterior a las 10 últimas" in await pg.inner_text("body"))

        await pg.get_by_role("textbox", name="Descripción", exact=True).locator("visible=true").first.fill("GAFAS CON ANTIRREFLEJO")
        await pg.get_by_text("Pendiente", exact=True).locator("visible=true").first.click()
        await guardar(pg)
        v = venta(ANTIGUA)
        ok("la descripción se corrige", v["descripcion"] == "GAFAS CON ANTIRREFLEJO", v["descripcion"])
        ok("la entrega también", v["fecha_entrega"] == "PENDIENTE", v["fecha_entrega"])
        ok("y el dinero queda igual",
           (int(v["total"]), int(v["abono"]), int(v["saldo"]), v["metodo_pago"])
           == (250000, 125000, 125000, "EFECTIVO"), str(v))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
