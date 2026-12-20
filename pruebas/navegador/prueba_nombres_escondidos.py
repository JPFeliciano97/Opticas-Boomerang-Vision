"""
CRM: «Nombres por revisar» solo sale cuando hay algo que revisar.

  · Sin ningún caso por decidir, la pestaña no está.
  · Si aparece uno, la pestaña vuelve a salir sola y lo enseña.
"""
import asyncio
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, base_actual, entrar, exige_navegador, ok,  # noqa: E402
                   quieta, terminar)


async def pestanas(pg):
    return [(await t.inner_text()).strip() for t in await pg.get_by_role("tab").all()]


async def abrir_crm(pg):
    await pg.get_by_role("button", name=re.compile("CRM")).first.click()
    await quieta(pg)
    await pg.wait_for_timeout(1000)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        await abrir_crm(pg)
        t = await pestanas(pg)
        ok("sin casos por decidir, la pestaña no está",
           not any("Nombres por revisar" in x for x in t) and any("Directorio" in x for x in t), str(t))

        ruta = base_actual()
        db = json.loads(ruta.read_text(encoding="utf-8"))
        db["revision_nombres_duplicados"] = [{
            "documento": "1000000003", "nombres": ["ANA TORRES", "ANA TORRES DIAZ"],
            "cuantos": 2, "decision": "por_decidir"}]
        ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")

        await pg.get_by_role("button", name=re.compile("Caja")).first.click()
        await quieta(pg)
        await abrir_crm(pg)
        t = await pestanas(pg)
        ok("con uno por decidir, vuelve a salir", any("Nombres por revisar" in x for x in t), str(t))
        await pg.get_by_role("tab", name=re.compile("Nombres por revisar")).click()
        await quieta(pg)
        ok("y lo enseña", "Quedan **1**" in await pg.inner_text("body")
           or "Quedan 1 por revisar" in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
