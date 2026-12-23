"""
Inventario › 🧮 Conteo: cuadrar el stock de toda la vitrina de una vez.

Base db_demo: monturas KNM28 (1), KNM28 BLANCA (1) y VIEJA-01 (1).

  · Sin elegir qué contar no se dibuja la lista.
  · Cada casilla trae lo que dice el sistema; se cambia solo lo que no
    cuadra (KNM28 → 0, VIEJA-01 → 3).
  · «Revisar diferencias» las enseña antes de tocar nada: 2 productos,
    falta 1, sobran 2; la de 2 de más no pide confirmación (el umbral
    es 10).
  · «Ajustar» deja el stock como se contó, con un movimiento «Conteo
    físico» por producto, y anota el último conteo.
"""
import asyncio
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)


def stock(codigo):
    return next(int(p.get("cantidad") or 0) for p in datos_actuales()["inventario"]
                if p.get("codigo") == codigo)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Inventario")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Conteo")).click()
        await quieta(pg)
        ok("sin elegir qué contar, no hay lista",
           await pg.get_by_role("spinbutton", name="Contadas KNM28", exact=True).count() == 0)
        await pg.locator(".st-key-conteo_categoria").get_by_role("radio", name="Montura", exact=True).click()
        await quieta(pg)
        knm = pg.get_by_role("spinbutton", name="Contadas KNM28", exact=True)
        ok("cada montura trae lo que dice el sistema", await knm.input_value() == "1",
           await knm.input_value())
        ok("y no trae las de otra categoría",
           await pg.get_by_role("spinbutton", name="Contadas CORD-01", exact=True).count() == 0)
        await knm.fill("0")
        await pg.get_by_role("spinbutton", name="Contadas VIEJA-01", exact=True).fill("3")
        await pg.get_by_role("button", name=re.compile("Revisar diferencias")).click()
        await quieta(pg)
        caja = pg.locator(".st-key-conteo_diferencias")
        txt = (await caja.inner_text()).replace("**", "")
        ok("enseña las diferencias antes de tocar nada",
           "2 productos no cuadran · faltan 1 · sobran 2" in txt and stock("KNM28") == 1, txt[:200])
        ok("y sugiere enlazar la montura que falta a su factura", "Editar Reciente" in txt)
        ok("con 2 de más no pide confirmación",
           await caja.get_by_role("checkbox").count() == 0)
        await pg.locator(".st-key-conteo_ajustar button").click()
        await quieta(pg)
        await quieta(pg)
        ok("el stock queda como se contó", (stock("KNM28"), stock("VIEJA-01"), stock("KNM28 BLANCA"))
           == (0, 3, 1), f"{stock('KNM28')}, {stock('VIEJA-01')}, {stock('KNM28 BLANCA')}")
        movs = [m for m in datos_actuales().get("movimientos_inventario", [])
                if m.get("motivo") == "Conteo físico"]
        ok("con un movimiento «Conteo físico» por producto",
           sorted((m["codigo"], m["delta"]) for m in movs) == [("KNM28", -1), ("VIEJA-01", 2)],
           str(movs))
        ult = next((json.loads(c["valor"]) for c in datos_actuales().get("configuracion", [])
                    if c.get("clave") == "inventario_ultimo_conteo"), {})
        ok("y anota el último conteo", ult.get("revisados") == 3 and ult.get("ajustados") == 2
           and ult.get("categoria") == "Montura", str(ult))
        await pg.get_by_role("tab", name=re.compile("Conteo")).click()
        await quieta(pg)
        ok("que se enseña arriba", "Último conteo:" in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(DATOS / "db_demo.json") as app:
        asyncio.run(main(app.url))
