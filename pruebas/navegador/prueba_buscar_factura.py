"""
«🔍 Buscar Factura»: se busca una vez y cada acción lleva a su pestaña
con la factura ya cargada.

  · Por número sale la factura con sus acciones: con saldo, «Cobrar
    saldo»; pagada, sin él.
  · Por nombre salen todas las de esa persona.
  · Una anulada sale marcada y sin acciones.
  · Cobrar → abre «Recaudar Saldo» con esa factura y su saldo.
  · Editar → abre «Editar Reciente» con el formulario de esa factura.
  · Reimprimir → abre «Reimprimir» con esa factura.
  · Anular → abre «Anular» con el número puesto.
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
from comun import (DATOS, app_corriendo, entrar, exige_navegador, ok,  # noqa: E402
                   quieta, terminar)

BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
CON_SALDO, PAGADA, ANULADA = "5430", "5431", "5432"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    molde = next(v for v in db["ventas_facturacion"]
                 if v.get("origen") == "ACTUAL" and not str(v["numero_factura"]).startswith("MEN-"))
    for i, (num, abono, estado) in enumerate([(CON_SALDO, 200000, "ACTIVA"),
                                              (PAGADA, 500000, "ACTIVA"),
                                              (ANULADA, 100000, "ANULADA")]):
        db["ventas_facturacion"].append(dict(
            molde, numero_factura=num, titular_nombre="RAMIRO QUINTERO",
            titular_doc="1099887766", paciente_documento="1099887766",
            total=500000, abono=abono, saldo=500000 - abono, estado=estado,
            fecha_venta=(HOY - datetime.timedelta(days=3 + i)).strftime("%Y-%m-%dT10:00:00-05:00")))
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-buscar-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def pestana_abierta(pg):
    t = pg.locator('[role="tab"][aria-selected="true"]').first
    return (await t.inner_text()).strip() if await t.count() else ""


async def buscar(pg, texto):
    await pg.get_by_role("tab", name=re.compile("Buscar Factura")).click()
    await quieta(pg)
    caja = pg.get_by_label("N° de factura, cédula o nombre", exact=True)
    await caja.fill(texto)
    await caja.press("Enter")
    await quieta(pg)
    await pg.wait_for_timeout(800)


async def accion(pg, acc, num):
    await pg.locator(f".st-key-bf_{acc}_{num} button").click()
    await quieta(pg)
    await pg.wait_for_timeout(1500)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)

        print("== buscar ==")
        await buscar(pg, "QUINTERO")
        ok("por nombre salen las tres",
           all([await pg.locator(f".st-key-bf_card_{n}").count() == 1
                for n in (CON_SALDO, PAGADA, ANULADA)]))
        ok("la de saldo tiene «Cobrar saldo»", await pg.locator(f".st-key-bf_cobrar_{CON_SALDO}").count() == 1)
        ok("la pagada no", await pg.locator(f".st-key-bf_cobrar_{PAGADA}").count() == 0)
        tarjeta = await pg.locator(f".st-key-bf_card_{ANULADA}").inner_text()
        ok("la anulada sale marcada y sin acciones",
           "ANULADA" in tarjeta and await pg.locator(f".st-key-bf_anular_{ANULADA}").count() == 0, tarjeta)

        print("\n== cada acción lleva a su pestaña ==")
        await buscar(pg, CON_SALDO)
        await accion(pg, "cobrar", CON_SALDO)
        ok("Cobrar abre «Recaudar Saldo»", "Recaudar" in await pestana_abierta(pg), await pestana_abierta(pg))
        ok("con la factura y su saldo",
           await pg.get_by_label("Ingrese el N° de Factura o Cédula a buscar:", exact=True).input_value() == CON_SALDO
           and "$300.000" in await pg.inner_text("body"))

        await buscar(pg, CON_SALDO)
        await accion(pg, "editar", CON_SALDO)
        ok("Editar abre «Editar Reciente»", "Editar" in await pestana_abierta(pg), await pestana_abierta(pg))
        ok("con el formulario de esa factura",
           f"Editando Factura N° {CON_SALDO}" in await pg.inner_text("body"))

        await buscar(pg, CON_SALDO)
        await accion(pg, "reimprimir", CON_SALDO)
        ok("Reimprimir abre «Reimprimir»", "Reimprimir" in await pestana_abierta(pg), await pestana_abierta(pg))
        ok("con esa factura", await pg.get_by_label("N° de Factura o Cédula del paciente:", exact=True).input_value() == CON_SALDO)

        await buscar(pg, CON_SALDO)
        await accion(pg, "anular", CON_SALDO)
        ok("Anular abre «Anular»", "Anular" in await pestana_abierta(pg), await pestana_abierta(pg))
        ok("con el número puesto",
           await pg.get_by_label("Ingrese el N° de Factura a Anular:", exact=True).input_value() == CON_SALDO)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
