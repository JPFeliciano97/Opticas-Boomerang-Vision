"""
Consultorio: el motivo de consulta y las observaciones más usados, a un toque.

En db_demo hay cinco historias hechas en la app con «VISION BORROSA»: sale
como opción debajo de «Motivo de Consulta», al tocarla queda escrita (y se
puede seguir editando) y las opciones se van mientras el campo tenga algo.

A dos de ellas se les pone la observación «USO DE ANTEOJOS PERMANENTES»:
sale debajo de «Observaciones Clínicas» y se añade a lo ya escrito.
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


OBS = "USO DE ANTEOJOS PERMANENTES"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for h in db["historias_clinicas"]:
        if h.get("id_consulta") in (200, 201):
            h["observaciones"] = OBS
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-frecuentes-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        opcion = pg.locator(".st-key-mot_frecuente").get_by_role("radio", name="VISION BORROSA")
        ok("el motivo más usado sale a un toque", await opcion.count() == 1)
        await opcion.click()
        await quieta(pg)
        motivo = pg.get_by_label("Motivo de Consulta", exact=True)
        ok("al tocarlo queda escrito en el motivo", await motivo.input_value() == "VISION BORROSA",
           await motivo.input_value())
        ok("y las opciones se van mientras el campo tenga algo",
           await pg.locator(".st-key-mot_frecuente").count() == 0)
        await motivo.fill("VISION BORROSA DE LEJOS")
        await motivo.press("Tab")
        await quieta(pg)
        ok("se puede seguir editando", await motivo.input_value() == "VISION BORROSA DE LEJOS")

        print("\n== observaciones ==")
        await pg.get_by_role("tab", name=re.compile("Diagnóstico y Cierre")).click()
        await quieta(pg)
        obs = pg.get_by_label("Observaciones Clínicas", exact=True)
        await obs.fill("H522 ASTIGMATISMO")
        await obs.press("Tab")
        await quieta(pg)
        op_obs = pg.locator(".st-key-obs_frecuente").get_by_role("radio", name=OBS)
        ok("la observación más usada sale a un toque", await op_obs.count() == 1)
        await op_obs.click()
        await quieta(pg)
        ok("y se añade a lo ya escrito", await obs.input_value() == f"H522 ASTIGMATISMO. {OBS}",
           await obs.input_value())
        ok("ya puesta, deja de ofrecerse", await pg.locator(".st-key-obs_frecuente").count() == 0)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
