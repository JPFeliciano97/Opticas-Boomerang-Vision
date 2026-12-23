"""
Control de Trabajos: avisarle al cliente que sus gafas se demoran.

Un trabajo que sigue en el laboratorio con la entrega ya vencida (F2701,
se le pone la de ayer) trae «Avisar que se demoran»: abre WhatsApp con el
mensaje y deja anotado el aviso (contactos_crm, TRABAJO_DEMORA:<factura>).
Uno en el laboratorio que todavía está a tiempo no lo trae.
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
ATRASADO, A_TIEMPO = "F2701", "F2705"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] == ATRASADO:
            v.update(estado_lab="En Laboratorio", titular_tel="3004445566",
                     fecha_entrega=f"{HOY - datetime.timedelta(days=1):%Y-%m-%d} 10:00")
        if v["numero_factura"] == A_TIEMPO:
            v.update(estado_lab="En Laboratorio", titular_tel="3004445577",
                     fecha_entrega=f"{HOY + datetime.timedelta(days=3):%Y-%m-%d} 10:00")
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-demora-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def avisos():
    return [c for c in datos_actuales().get("contactos_crm", [])
            if c.get("motivo") == f"TRABAJO_DEMORA:{ATRASADO}"]


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        ctx = await nav.new_context(viewport={"width": 1500, "height": 1400})
        pg = await ctx.new_page()
        abiertas = []

        async def _nueva(pag):
            abiertas.append(pag.url)
            await pag.close()
        ctx.on("page", lambda pag: asyncio.ensure_future(_nueva(pag)))
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)

        boton = pg.locator(f".st-key-wa_demora_{ATRASADO} a.wa")
        ok("el atrasado que no ha llegado trae «Avisar que se demoran»", await boton.count() == 1)
        _msg = urllib.parse.unquote(await boton.get_attribute("href") or "") if await boton.count() else ""
        ok("con el mensaje de la demora", _msg.startswith("https://wa.me/573004445566")
           and "se están demorando" in _msg, _msg)
        ok("el que está a tiempo no lo trae",
           await pg.locator(f".st-key-wa_demora_{A_TIEMPO}").count() == 0)
        await boton.click()
        await pg.wait_for_timeout(1500)
        await quieta(pg)
        ok("al tocarlo abre WhatsApp y deja anotado el aviso, con quién",
           len(abiertas) == 1 and len(avisos()) == 1 and avisos()[0].get("quien"), str(avisos()))
        ok("la tarjeta lo dice", "Avisado de la demora por" in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
