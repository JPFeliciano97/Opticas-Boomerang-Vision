"""
Gastos Mensuales: los pagos fijos del mes pasado que este mes no aparecen.

El arriendo, los servicios y las cuotas se pagan cada mes con el mismo
concepto. Si el del mes pasado no aparece en este, o falta pagarlo o se
anotó con otro nombre: la pestaña lo recuerda (solo en el mes en curso).
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO)
MES_PASADO = (HOY.replace(day=1) - timedelta(days=1)).replace(day=10, hour=10)
MES_ANTEPASADO = (MES_PASADO.replace(day=1) - timedelta(days=1)).replace(day=10, hour=10)
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from nucleo.formato import nombre_mes  # noqa: E402


def _mes(d):
    return nombre_mes(d.strftime("%Y-%m")).split()[0].lower()


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for i, (desc, monto, cat, cuando) in enumerate((
            ("ARRIENDO LOCAL PRUEBA", 2000000, "ARRIENDO Y ADMINISTRACION", MES_PASADO),
            ("SERVICIO LUZ PRUEBA", 200000, "SERVICIOS PUBLICOS", MES_PASADO),
            ("servicio luz prueba", 210000, "SERVICIOS PUBLICOS", HOY.replace(hour=9)),
            # Un recibo que llega cada dos meses: pagado hace dos meses.
            ("GAS NATURAL PRUEBA", 90000, "SERVICIOS PUBLICOS", MES_ANTEPASADO))):
        db["gastos_caja"].append({
            "id_gasto": 98000 + i, "descripcion": desc, "monto": monto, "metodo_pago": "EFECTIVO",
            "tipo_gasto": "MENSUAL", "categoria_gasto": cat, "estado": "ACTIVO",
            "fecha_gasto": cuando.isoformat()})
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-fijos-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Gastos Mensuales")).click()
        await quieta(pg)
        caja = pg.locator(".st-key-fijos_sin_pagar")
        txt = await caja.inner_text() if await caja.count() else ""
        ok("recuerda el arriendo del mes pasado que este mes no aparece",
           f"Arriendo local prueba · $2.000.000 en {_mes(MES_PASADO)}" in txt, txt[:300])
        ok("y el recibo de cada dos meses, con el mes en que se pagó",
           f"Gas natural prueba · $90.000 en {_mes(MES_ANTEPASADO)}" in txt, txt[:300])
        ok("y no el servicio, que ya se pagó (aunque se escribió en minúsculas)",
           "luz" not in txt.lower(), txt[:300])
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
