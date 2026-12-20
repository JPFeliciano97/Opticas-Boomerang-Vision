"""
Corregir y anular un cobro de saldo; la factura se mueve con él.

Factura 5423: total 500.000, abonó 200.000 al comprar (hace cinco días)
y hoy se le cobraron 100.000 más. Abono 300.000, saldo 200.000.

  1. El cobro se anotó con un cero de más: eran 10.000. Se corrige.
     -> cobro 10.000; factura abono 210.000, saldo 290.000;
        en la gaveta de hoy entran 10.000, no 100.000.
  2. El cobro no debió existir. Se anula.
     -> el cobro queda ANULADO (no se borra); factura abono 200.000,
        saldo 300.000; hoy no entra nada; y el día de la venta sigue
        con sus 200.000, porque el abono inicial no cambia.

Y no se deja cobrar más que el total de la factura.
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
                   entrar, exige_navegador, ok, poner_fecha, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
DIA_VENTA = HOY - datetime.timedelta(days=5)
LEJOS = (HOY - datetime.timedelta(days=60)).strftime("%Y-%m-%dT10:30:00-05:00")
BASE, FAC, COBRO = 200000, "5423", 700


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        v["fecha_venta"] = LEJOS
        if v["numero_factura"] == FAC:
            v.update(fecha_venta=DIA_VENTA.strftime("%Y-%m-%dT11:00:00-05:00"),
                     total=500000, abono=300000, saldo=200000, estado="ACTIVA",
                     metodo_pago="EFECTIVO")
    for g in db.get("gastos_caja", []):
        g["fecha_gasto"] = LEJOS
    # Como queda la tabla después de la fase 27: con estado y auditoría.
    db["pagos_saldos"] = [{
        "id_pago": COBRO, "numero_factura": FAC, "paciente_documento": "1000000009",
        "monto_pagado": 100000, "metodo_pago": "EFECTIVO",
        "fecha_pago": HOY.strftime("%Y-%m-%dT00:30:00-05:00"),
        "recargo_pct": None, "recargo_valor": 0, "recibido_por": "Rosa (Asesora)",
        "estado": "ACTIVO", "modificado_por": None, "modificado_fecha": None}]
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-cobro-"))
    ruta = carpeta / "db_cobro.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def cobro():
    return next(c for c in datos_actuales()["pagos_saldos"] if c["id_pago"] == COBRO)


def venta():
    return next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == FAC)


def pesos(texto):
    m = re.search(r"\$\s*(-?[\d.]+)", texto or "")
    return int(m.group(1).replace(".", "")) if m else None


async def gaveta(pg, fecha=None):
    await pg.get_by_role("button", name=re.compile("Cuadre de Caja")).first.click()
    await pg.wait_for_timeout(4000)
    base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
    if await base.count():
        await base.first.fill(str(BASE))
        await pg.get_by_role("button", name=re.compile("Confirmar y Continuar")).first.click()
        await pg.wait_for_timeout(4000)
    await quieta(pg)
    if fecha:
        await poner_fecha(pg, fecha.strftime("%d/%m/%Y"), n=0)
        await quieta(pg)
    m = pg.locator('[data-testid="stMetric"]').filter(has_text="Efectivo Físico")
    return pesos(await m.first.inner_text()) if await m.count() else None


async def ir_a_recaudar(pg):
    await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
    await quieta(pg)
    await pg.get_by_role("tab", name=re.compile("Recaudar")).click()
    await quieta(pg)
    await pg.wait_for_timeout(1500)


async def abrir(pg):
    await pg.locator(f".st-key-cobro_editar_{COBRO} button").click()
    await quieta(pg)
    await pg.wait_for_timeout(1500)


async def valor(pg, texto):
    caja = pg.locator(f".st-key-ec_monto_{COBRO} input")
    await caja.fill(texto)
    await caja.press("Tab")
    await pg.wait_for_timeout(1500)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== antes de tocar nada ==")
        ok("en la gaveta de hoy está el cobro de 100.000",
           await gaveta(pg) == BASE + 100000)

        await ir_a_recaudar(pg)
        ok("el cobro sale en «Corregir cobros recientes»",
           await pg.locator(f".st-key-cobro_editar_{COBRO} button").count() == 1)

        print("\n== no se puede cobrar más que el total ==")
        await abrir(pg)
        await valor(pg, "400000")
        await pg.locator(f".st-key-ec_guardar_{COBRO} button").click()
        await pg.wait_for_timeout(2500)
        ok("avisa", "más que el total de la factura" in await pg.inner_text("body"))
        ok("y no toca ni el cobro ni la factura",
           int(cobro()["monto_pagado"]) == 100000 and int(venta()["abono"]) == 300000)

        print("\n== corregir un cero de más ==")
        await valor(pg, "10000")
        ok("dice que la factura se ajusta",
           "La factura se ajusta en lo mismo" in await pg.inner_text("body"))
        await pg.locator(f".st-key-ec_guardar_{COBRO} button").click()
        await pg.wait_for_timeout(3500)
        await quieta(pg)
        ok("el cobro queda en 10.000", int(cobro()["monto_pagado"]) == 10000,
           repr(cobro()["monto_pagado"]))
        ok("la factura sube su saldo en lo mismo (abono 210.000, saldo 290.000)",
           (int(venta()["abono"]), int(venta()["saldo"])) == (210000, 290000),
           f"{venta()['abono']} / {venta()['saldo']}")
        ok("queda constancia de quién lo cambió", bool(cobro().get("modificado_por")))
        ok("en la gaveta de hoy entran 10.000, no 100.000",
           await gaveta(pg) == BASE + 10000)

        print("\n== anular ==")
        await ir_a_recaudar(pg)
        await abrir(pg)
        ok("anular pide confirmación",
           await pg.locator(f".st-key-ec_anular_btn_{COBRO} button").is_disabled())
        await pg.locator(f".st-key-ec_anular_{COBRO}").get_by_role("checkbox").check(force=True)
        await pg.wait_for_timeout(1200)
        await pg.locator(f".st-key-ec_anular_btn_{COBRO} button").click()
        await pg.wait_for_timeout(3500)
        await quieta(pg)
        ok("el cobro queda ANULADO, no borrado", cobro().get("estado") == "ANULADO",
           repr(cobro().get("estado")))
        ok("la factura vuelve a deber lo de antes (abono 200.000, saldo 300.000)",
           (int(venta()["abono"]), int(venta()["saldo"])) == (200000, 300000),
           f"{venta()['abono']} / {venta()['saldo']}")
        ok("el cobro anulado ya no sale para corregir",
           await pg.locator(f".st-key-cobro_editar_{COBRO} button").count() == 0)
        ok("en la gaveta de hoy ya no entra nada", await gaveta(pg) == BASE)
        ok("y el día de la venta sigue con sus 200.000 (el abono inicial no cambia)",
           await gaveta(pg, DIA_VENTA) == BASE + 200000)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
