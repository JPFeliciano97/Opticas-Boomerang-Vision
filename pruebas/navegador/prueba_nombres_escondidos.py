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
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, entrar, exige_navegador, ok,  # noqa: E402
                   quieta, terminar)


async def pestanas(pg):
    return [(await t.inner_text()).strip() for t in await pg.get_by_role("tab").all()]


async def abrir_crm(pg):
    await pg.get_by_role("button", name=re.compile("CRM")).first.click()
    await quieta(pg)
    await pg.wait_for_timeout(1000)


async def main(url, con_caso):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        await abrir_crm(pg)
        t = await pestanas(pg)
        if not con_caso:
            ok("sin casos por decidir, la pestaña no está",
               not any("Nombres por revisar" in x for x in t) and any("Directorio" in x for x in t), str(t))
        else:
            ok("con uno por decidir, vuelve a salir", any("Nombres por revisar" in x for x in t), str(t))
            await pg.get_by_role("tab", name=re.compile("Nombres por revisar")).click()
            await quieta(pg)
            ok("y lo enseña", "Quedan **1**" in await pg.inner_text("body")
               or "Quedan 1 por revisar" in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url, con_caso=False))

    # El caso nuevo lo mete una herramienta aparte, no la app, así que la
    # app lo ve cuando vence su caché de 5 minutos. Para no esperar ese
    # rato, la prueba arranca otra app con el caso ya en la base.
    with tempfile.TemporaryDirectory() as carpeta:
        db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
        db["revision_nombres_duplicados"] = [{
            "documento": "1000000003", "nombres": ["ANA TORRES", "ANA TORRES DIAZ"],
            "cuantos": 2, "decision": "por_decidir"}]
        base = pathlib.Path(carpeta) / "con_caso.json"
        base.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
        with app_corriendo(base) as app:
            asyncio.run(main(app.url, con_caso=True))
    terminar()
