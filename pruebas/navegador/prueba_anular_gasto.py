"""
Anular un gasto anotado por error, y recuperarlo.

Antes, para quitar un gasto había que ponerle la categoría «NO ES UN
GASTO». Ahora el editor tiene «Anular», con una casilla de confirmación.

  · Sin marcar la casilla, «Anular» no hace nada.
  · Anulado: la fila se queda en la base con estado ANULADO y quién lo
    hizo, sale de la lista y aparece en «Gastos anulados en estos días».
  · «Recuperar» lo devuelve a la lista.
  · Un gasto de un pago a laboratorio no se anula ni se recupera aquí:
    va con su abono.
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
PARQUEADERO, DE_LAB, DE_LAB_ANULADO = 803, 800, 801


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for i, g in enumerate(db["gastos_caja"]):
        g["fecha_gasto"] = (HOY - datetime.timedelta(days=1 + i % 3)).strftime(
            "%Y-%m-%dT10:30:00-05:00")
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-anular-gasto-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def gasto(gid):
    return next(g for g in datos_actuales()["gastos_caja"] if g["id_gasto"] == gid)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
        if await base.count():
            await base.first.fill("200000")
            await base.first.press("Tab")  # el número se confirma al salir del campo
            await quieta(pg)  # y entonces el botón se enciende
            await pg.get_by_role("button", name=re.compile("Confirmar base de hoy")).first.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)

        print("== un gasto de un pago a laboratorio ==")
        await pg.locator(f".st-key-editar_gasto_{DE_LAB} button").click()
        await quieta(pg)
        ok("no tiene botón de anular", await pg.locator(f".st-key-eg_anular_{DE_LAB}").count() == 0)
        ok("y dice dónde se quita", "anula el abono en" in await pg.inner_text("body"))
        await pg.locator(f".st-key-eg_cancelar_{DE_LAB} button").click()
        await quieta(pg)

        print("\n== anular ==")
        await pg.locator(f".st-key-editar_gasto_{PARQUEADERO} button").click()
        await quieta(pg)
        boton = pg.locator(f".st-key-eg_anular_{PARQUEADERO} button")
        ok("sin la casilla, el botón está apagado", await boton.is_disabled())
        await pg.locator(f".st-key-eg_anular_ok_{PARQUEADERO} label").click()
        await quieta(pg)
        await boton.click()
        await quieta(pg)
        await quieta(pg)
        g = gasto(PARQUEADERO)
        ok("queda ANULADO en la base, no se borra", g.get("estado") == "ANULADO", str(g.get("estado")))
        ok("con quién lo hizo", bool(g.get("modificado_por")), str(g.get("modificado_por")))
        ok("sale de la lista", await pg.locator(f".st-key-editar_gasto_{PARQUEADERO}").count() == 0)
        hist = [h for h in datos_actuales().get("historial_cambios", [])
                if h.get("tabla") == "gastos_caja" and str(h.get("registro")) == str(PARQUEADERO)
                and h.get("campo") == "estado"]
        ok("y queda en el historial de cambios", len(hist) == 1, str(hist))

        print("\n== recuperar ==")
        await pg.get_by_text(re.compile("Gastos anulados en estos días")).click()
        await quieta(pg)
        ok("el de laboratorio anulado no se recupera aquí",
           await pg.locator(f".st-key-recuperar_gasto_{DE_LAB_ANULADO}").count() == 0)
        await pg.locator(f".st-key-recuperar_gasto_{PARQUEADERO} button").click()
        await quieta(pg)
        await quieta(pg)
        ok("vuelve a ACTIVO", gasto(PARQUEADERO).get("estado") == "ACTIVO")
        ok("y a la lista", await pg.locator(f".st-key-editar_gasto_{PARQUEADERO}").count() == 1)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
