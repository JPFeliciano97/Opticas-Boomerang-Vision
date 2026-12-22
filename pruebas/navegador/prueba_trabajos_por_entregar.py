"""
Control de Trabajos arranca en «Por entregar».

Antes arrancaba en «Todos los Activos», que no filtraba nada: en
producción, 6.322 trabajos en 422 páginas, de los que solo 22 estaban
por entregar.

  · Arranca mostrando solo lo que no se ha entregado.
  · «Todos» enseña también los entregados.
  · Buscando el número de un trabajo ya entregado, aparece aunque el
    filtro esté en «Por entregar».
"""
import asyncio
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, entrar, exige_navegador, ok,  # noqa: E402
                   quieta, terminar)

DB = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
TRABAJOS = [v for v in DB["ventas_facturacion"]
            if not str(v["numero_factura"]).startswith("MEN-") and v.get("estado") != "ANULADA"]
POR_ENTREGAR = [v for v in TRABAJOS if v.get("estado_lab") != "Entregado"]
ENTREGADO = next(v for v in TRABAJOS if v.get("estado_lab") == "Entregado"
                 and v.get("origen") == "ACTUAL")["numero_factura"]


async def cuantos(pg):
    # El contador de la lista («18 trabajos · Página 1 de 2»), no el
    # primer «N trabajos» de la página: el aviso de parados va antes.
    m = re.search(r"(\d+)\s+trabajos?\s*·\s*Página", await pg.inner_text("body"))
    return int(m.group(1)) if m else None


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)

        filtro = pg.get_by_role("combobox", name="Filtrar trabajos por estado:", exact=True)
        ok("arranca en «Por entregar»", await filtro.input_value() == "Por entregar",
           await filtro.input_value())
        ok("y muestra solo los que no se han entregado",
           await cuantos(pg) == len(POR_ENTREGAR), f"{await cuantos(pg)} de {len(POR_ENTREGAR)}")
        ok("ningún entregado en la lista",
           "ENTREGADO" not in (await pg.inner_text("body")).replace("Los ya entregados", ""))

        await filtro.click()
        await pg.get_by_role("option", name="Todos", exact=True).click()
        await quieta(pg)
        ok("«Todos» enseña también los entregados", await cuantos(pg) == len(TRABAJOS),
           f"{await cuantos(pg)} de {len(TRABAJOS)}")

        await filtro.click()
        await pg.get_by_role("option", name="Por entregar", exact=True).click()
        await quieta(pg)
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill(ENTREGADO)
        await caja.press("Enter")
        await quieta(pg)
        ok("buscando un número ya entregado, aparece aunque el filtro diga «Por entregar»",
           await cuantos(pg) == 1 and ENTREGADO in await pg.inner_text("body"),
           str(await cuantos(pg)))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
