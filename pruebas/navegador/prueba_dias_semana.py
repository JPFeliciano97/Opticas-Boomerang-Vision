"""
Analítica › Ventas: qué días de la semana se vende más.

Se fabrican ventas menores en los últimos 28 días: una cada día, y dos
más cada sábado. La gráfica sale, y el texto dice que el sábado es el
día con más ventas en promedio.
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
    k = 0
    for d in range(1, 29):
        dia = HOY - datetime.timedelta(days=d)
        for _ in range(3 if dia.weekday() == 5 else 1):
            k += 1
            db["ventas_facturacion"].append(dict(
                molde, numero_factura=f"MEN-{dia:%Y%m%d}1000{k:02d}", descripcion="TORNILLO",
                subtotal=2500, total=2500, abono=2500, saldo=0, estado="ACTIVA",
                fecha_venta=dia.strftime("%Y-%m-%dT10:00:00-05:00")))
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-dias-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Ventas")).first.click()
        await quieta(pg)
        txt = (await pg.inner_text("body")).replace("**", "")
        ok("sale «Qué días se vende más»", "Qué días se vende más" in txt)
        _linea = next((l for l in txt.splitlines() if "El día con más ventas" in l), "")
        ok("y dice que el sábado es el día con más ventas", "más ventas es el sábado" in _linea, _linea)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
