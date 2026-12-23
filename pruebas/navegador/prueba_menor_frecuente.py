"""
Venta Menor: lo que más se vende suelto, a un toque y con su precio.

Se fabrican ventas menores recientes: TORNILLO (3, una «x2»), SPRAY 60ML
(2) y CONSULTA VIVIANA (2). En Venta Menor salen TORNILLO · $2.500 y
SPRAY 60ML · $13.000 (la consulta no: tiene su desplegable), y al tocar
uno se llenan la descripción y el valor.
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

HOY = datetime.datetime.now(ZoneInfo("America/Bogota"))


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    molde = next(v for v in db["ventas_facturacion"] if v["numero_factura"].startswith("MEN-"))
    for i, (desc, total) in enumerate([("TORNILLO x2", 5000), ("TORNILLO", 2500), ("TORNILLO", 3000),
                                       ("SPRAY 60ML", 13000), ("SPRAY 60 ML", 13000),
                                       ("CONSULTA VIVIANA", 50000), ("CONSULTA VIVIANA", 50000)]):
        fecha = HOY - datetime.timedelta(days=i + 1)
        db["ventas_facturacion"].append(dict(
            molde, numero_factura=f"MEN-{fecha:%Y%m%d}10000{i}", descripcion=desc,
            subtotal=total, total=total, abono=total, saldo=0, estado="ACTIVA",
            fecha_venta=fecha.strftime("%Y-%m-%dT10:00:00-05:00")))
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-menor-")) / "db.json"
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
        await pg.get_by_role("tab", name=re.compile("Venta Menor")).click()
        await quieta(pg)
        frec = pg.locator(".st-key-venta_menor_frecuente")
        opciones = [o.strip() for o in await frec.get_by_role("radio").all_inner_texts()]
        ok("sale lo que más se vende suelto, con su precio por unidad",
           opciones == ["TORNILLO · $2.500", "SPRAY 60ML · $13.000"], str(opciones))
        await frec.get_by_role("radio", name=re.compile("^TORNILLO")).click()
        await quieta(pg)
        desc = pg.get_by_label("Descripción del artículo").locator("visible=true").first
        valor = pg.get_by_label("Valor unitario ($)").locator("visible=true").first
        ok("al tocarlo se llenan la descripción y el valor",
           (await desc.input_value(), await valor.input_value()) == ("TORNILLO", "2500"),
           f"{await desc.input_value()} / {await valor.input_value()}")

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
