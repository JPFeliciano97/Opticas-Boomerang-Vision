"""
La montura de la vitrina que no se eligió al facturar se enlaza después.

En la base real, la mayoría de las ventas de gafas de oct-dic de 2026
decían «MONTURA» sin ninguna montura enlazada: el stock no bajaba. En
Editar Reciente, una factura sin montura ofrece elegirla de la vitrina:

  · al guardar queda enlazada (montura_codigo) y la descripción
    «… MONTURA REF.» se completa con el código;
  · la montura y su estuche bajan del inventario, con su movimiento;
  · ya enlazada, el editor la enseña y no la vuelve a ofrecer.

Y en Nueva Venta, «Montura de Vitrina» sin elegir avisa (ver
prueba_dp_y_altura).
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_accion_factura, DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

FAC = "F2705"
MONTURA = "KNM28"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] == FAC:
            v["descripcion"] = "LENTES BLUE + MONTURA REF."
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-montura-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def stock(codigo):
    return next(int(p.get("cantidad") or 0) for p in datos_actuales()["inventario"]
                if p.get("codigo") == codigo)


def venta():
    return next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == FAC)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await abrir_accion_factura(pg, "editar")
        await quieta(pg)
        await pg.locator(f'.st-key-sel_editar_{FAC} button').click()
        await quieta(pg)

        antes_m, antes_e = stock(MONTURA), stock("ESTUCHE-GENERICO")
        caja = pg.get_by_role("combobox", name=re.compile("Montura de la vitrina"))
        ok("una factura sin montura ofrece elegirla de la vitrina", await caja.count() == 1)
        await caja.click()
        await pg.get_by_role("option", name=re.compile(rf"^{MONTURA} ·")).click()
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Guardar Cambios")).click()
        await quieta(pg)
        await quieta(pg)

        v = venta()
        ok("queda enlazada a la factura", v.get("montura_codigo") == MONTURA, str(v.get("montura_codigo")))
        ok("y la descripción se completa con la referencia",
           v.get("descripcion") == f"LENTES BLUE + MONTURA REF. {MONTURA}", v.get("descripcion"))
        ok("la montura baja del inventario", stock(MONTURA) == antes_m - 1, f"{antes_m} → {stock(MONTURA)}")
        ok("y su estuche también", stock("ESTUCHE-GENERICO") == antes_e - 1,
           f"{antes_e} → {stock('ESTUCHE-GENERICO')}")
        movs = [m for m in datos_actuales().get("movimientos_inventario", [])
                if m.get("numero_factura") == FAC]
        ok("con su movimiento a nombre de la factura",
           sorted(m.get("codigo") for m in movs) == ["ESTUCHE-GENERICO", MONTURA], str(movs))
        ok("el aviso lo dice", "descontada del inventario" in await pg.inner_text("body"))

        await pg.locator(f'.st-key-sel_editar_{FAC} button').click()
        await quieta(pg)
        ok("ya enlazada, la enseña", f"Montura de la vitrina: {MONTURA}" in await pg.inner_text("body"))
        ok("y no la vuelve a ofrecer", await pg.get_by_role("combobox", name=re.compile("Montura de la vitrina")).count() == 0)

        # Analítica lo cuenta, para ver si se está eligiendo la montura (las
        # demás facturas de la base de prueba dicen «MONTURA + LENTES…» sin enlazar).
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.first.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Ventas")).first.click()
        await quieta(pg)
        _txt = (await pg.inner_text("body")).replace("**", "")
        _linea = next((l for l in _txt.splitlines() if "Monturas de la vitrina:" in l), "")
        ok("Analítica dice cuántas ventas del mes llevan la montura enlazada",
           "Monturas de la vitrina: 1 venta del mes la lleva enlazada" in _linea, _linea)
        ok("y cuántas dicen «montura» sin enlazar", "dicen «montura» sin enlazar" in _linea, _linea)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
