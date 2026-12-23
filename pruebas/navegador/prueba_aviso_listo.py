"""
«Tus gafas están listas»: el WhatsApp de Control de Trabajos anota solo.

El botón ya existía, pero no dejaba rastro: no se sabía si ya se le había
avisado al cliente ni quién. Ahora es el mismo botón del CRM: al tocarlo
abre WhatsApp y deja anotado el aviso (contactos_crm, motivo
TRABAJO_LISTO:<factura>), y la tarjeta dice «✅ Avisado por … el …».
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

FAC = "F2702"   # Recibido en Óptica, con celular, en db_demo


def avisos():
    return [c for c in datos_actuales().get("contactos_crm", [])
            if c.get("motivo") == f"TRABAJO_LISTO:{FAC}"]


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
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill(FAC)
        await caja.press("Enter")
        await quieta(pg)

        boton = pg.locator(f".st-key-wa_listo_{FAC} a.wa")
        if not await boton.count():
            # La lista puede no estar filtrada por el buscador: se busca la tarjeta.
            await pg.wait_for_timeout(500)
        ok("la tarjeta recibida trae el botón de avisar", await boton.count() == 1)
        ok("que lleva a WhatsApp con el mensaje de «listas»",
           (await boton.get_attribute("href") or "").startswith("https://wa.me/57")
           and "listas" in (await boton.get_attribute("href") or ""), await boton.get_attribute("href"))
        ok("todavía sin aviso anotado", not avisos())
        await boton.click()
        await pg.wait_for_timeout(1500)
        await quieta(pg)
        # (En las pruebas wa.me está bloqueado: basta con que se abra la pestaña.)
        ok("al tocarlo, abre WhatsApp en otra pestaña", len(abiertas) == 1, str(abiertas))
        ok("y deja anotado el aviso, con quién", len(avisos()) == 1 and avisos()[0].get("quien"),
           str(avisos()))
        ok("la tarjeta dice que ya se avisó",
           "Avisado por" in await pg.inner_text("body"))
        ok("y el botón queda marcado como hecho",
           "hecho" in (await pg.locator(f".st-key-wa_listo_{FAC} a.wa").get_attribute("class") or ""))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(DATOS / "db_demo.json") as app:
        asyncio.run(main(app.url))
