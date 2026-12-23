"""
Eliminar un laboratorio creado por error.

Configuración solo dejaba OCULTAR un laboratorio; uno creado por error
(como «0») había que borrarlo a mano en la base.

  · Se ofrece «Eliminar» solo en uno oculto que no esté en ningún trabajo,
    factura de laboratorio ni control de calidad.
  · Pide confirmación, lo borra y lo deja en «Qué se cambió».
  · Uno oculto CON historial no se puede eliminar (se queda oculto).
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

BORRABLE, CON_HISTORIAL = 901, 902


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["laboratorios"] += [{"id": BORRABLE, "nombre": "LAB DE PRUEBA BORRABLE", "activo": False},
                           {"id": CON_HISTORIAL, "nombre": "LAB VIEJO CON TRABAJOS", "activo": False}]
    # Un trabajo del que tiene historial.
    v = dict(db["ventas_facturacion"][0])
    v.update({"numero_factura": "9901", "laboratorio": "LAB VIEJO CON TRABAJOS"})
    db["ventas_facturacion"].append(v)
    db["historial_cambios"] = []
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-lab-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def labs():
    return {l["id"]: l for l in datos_actuales()["laboratorios"]}


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Laboratorios")).click()
        await quieta(pg)

        borrable = pg.locator(f".st-key-tarjeta_lab_{BORRABLE}")
        con_hist = pg.locator(f".st-key-tarjeta_lab_{CON_HISTORIAL}")
        ok("el oculto sin historial ofrece «Eliminar»",
           await borrable.locator(f".st-key-eliminar_lab_{BORRABLE}").count() >= 1)
        ok("el oculto con trabajos no (se queda oculto)",
           await con_hist.count() == 1
           and await con_hist.locator(f".st-key-eliminar_lab_{CON_HISTORIAL}").count() == 0)
        ok("ni uno visible", await pg.locator(".st-key-eliminar_lab_1").count() == 0)

        await borrable.locator(f".st-key-eliminar_lab_{BORRABLE} button").first.click()
        await quieta(pg)
        ok("pide confirmación antes de borrar",
           "del todo" in await borrable.inner_text() and BORRABLE in labs())
        await pg.locator(f".st-key-no_eliminar_lab_{BORRABLE} button").first.click()
        await quieta(pg)
        ok("«Cancelar» no borra nada", BORRABLE in labs())

        await borrable.locator(f".st-key-eliminar_lab_{BORRABLE} button").first.click()
        await quieta(pg)
        await pg.locator(f".st-key-si_eliminar_lab_{BORRABLE} button").first.click()
        await quieta(pg)
        await quieta(pg)
        ok("«Sí, eliminarlo» lo borra", BORRABLE not in labs() and CON_HISTORIAL in labs())
        hist = [h for h in datos_actuales().get("historial_cambios", [])
                if h.get("tabla") == "laboratorios"]
        ok("y queda en «Qué se cambió»", len(hist) == 1 and "eliminado" in str(hist[0].get("despues")),
           str(hist))
        ok("ya no sale en la lista", await pg.locator(f".st-key-tarjeta_lab_{BORRABLE}").count() == 0)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
