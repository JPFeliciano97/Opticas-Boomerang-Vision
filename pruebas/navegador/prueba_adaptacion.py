"""
CRM › 👓 Adaptación: preguntarle al cliente cómo le van sus gafas nuevas.

F2703 (progresivos) se entregó hace 10 días: sale primero, con el botón de
WhatsApp y un mensaje que menciona la adaptación a la adición. Al tocarlo
queda anotado (contactos_crm, ADAPTACION:F2703). F2707 (hace 40 días) y
F2711 (hace 2) no salen.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile
import urllib.parse
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

HOY = datetime.datetime.now(ZoneInfo("America/Bogota")).date()


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    cambios = {"F2703": (10, "LENTES PROGRESIVOS + MONTURA REF. 1"),
               "F2707": (40, "LENTES BLUE"), "F2711": (2, "LENTES BLUE")}
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] in cambios:
            d, desc = cambios[v["numero_factura"]]
            v.update(estado_lab="Entregado", descripcion=desc, titular_tel="3001112233",
                     fecha_entrega=f"{HOY - datetime.timedelta(days=d):%Y-%m-%d} 10:00",
                     fecha_venta=f"{HOY - datetime.timedelta(days=d + 5):%Y-%m-%d}T10:00:00-05:00")
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-adapt-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        ctx = await nav.new_context(viewport={"width": 1500, "height": 1400})
        pg = await ctx.new_page()

        async def _nueva(pag):
            await pag.close()
        ctx.on("page", lambda pag: asyncio.ensure_future(_nueva(pag)))
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Adaptación")).click()
        await quieta(pg)
        boton = pg.locator(".st-key-wa_adapt_F2703 a.wa")
        ok("la entregada hace 10 días sale para preguntar", await boton.count() == 1)
        _msg = urllib.parse.unquote(await boton.get_attribute("href") or "") if await boton.count() else ""
        ok("con un mensaje sobre su adaptación (y la adición)",
           "cómo te has sentido con tus gafas nuevas" in _msg and "adición" in _msg, _msg)
        ok("las de hace 40 y 2 días no salen",
           await pg.locator(".st-key-wa_adapt_F2707").count() == 0
           and await pg.locator(".st-key-wa_adapt_F2711").count() == 0)
        await boton.click()
        await pg.wait_for_timeout(1500)
        await quieta(pg)
        ok("al tocarlo queda anotado", any(c.get("motivo") == "ADAPTACION:F2703"
                                           for c in datos_actuales().get("contactos_crm", [])),
           str(datos_actuales().get("contactos_crm", [])[-1:]))
        ok("y la tarjeta lo dice", "Le escribió" in await pg.inner_text('[data-testid="stMain"]'))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
