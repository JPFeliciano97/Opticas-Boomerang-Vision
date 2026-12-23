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
from comun import (DATOS, PANEL_FLOTANTE, app_corriendo, datos_actuales, entrar,  # noqa: E402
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
        import urllib.parse as _up
        _msg = _up.unquote(await boton.get_attribute("href") or "")
        ok("el mensaje le recuerda el saldo que debe ($160.000)",
           "saldo pendiente: $160.000" in _msg, _msg)
        ok("con tildes y sin espacios dobles", "Visión" in _msg and "  " not in _msg, _msg)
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

        # La ficha de la paciente (panel del historial) dice qué se le mandó.
        await pg.locator(PANEL_FLOTANTE).get_by_role("button").first.click()
        await quieta(pg)
        _busc = pg.locator(PANEL_FLOTANTE).get_by_role("textbox").first
        await _busc.fill("1000000002")
        await pg.keyboard.press("Enter")
        await quieta(pg)
        _panel = await pg.locator(PANEL_FLOTANTE).inner_text()
        ok("la ficha dice qué mensajes se le mandaron",
           "1 mensaje enviado" in _panel and f"Sus gafas están listas (factura {FAC})" in _panel,
           _panel[-400:].replace("\n", " | "))
        await pg.locator(PANEL_FLOTANTE).get_by_role("button").first.click()
        await quieta(pg)

        # «📣 Listas sin avisar»: ya avisada, la F2702 no sale; las otras
        # dos recibidas (F2706 y F2710) sí.
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill("")
        await caja.press("Enter")
        await quieta(pg)
        await pg.get_by_label("Filtrar por entrega:").click()
        await pg.get_by_role("option", name="📣 Listas sin avisar").click()
        await quieta(pg)
        _wa = await pg.eval_on_selector_all(
            "[class*=st-key-wa_listo_]", "els => els.map(e => [...e.classList].find(c => c.startsWith('st-key-wa_listo_')))")
        ok("el filtro «Listas sin avisar» deja las recibidas sin aviso",
           sorted(_wa) == ["st-key-wa_listo_F2706", "st-key-wa_listo_F2710"], str(_wa))
        await pg.get_by_label("Filtrar por entrega:").click()
        await pg.get_by_role("option", name="Todas", exact=True).click()
        await quieta(pg)

        # La plantilla se cambia en Configuración › Plantillas.
        await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Plantillas")).click()
        await quieta(pg)
        caja_tpl = pg.get_by_role("textbox", name="Plantilla Gafas listas")
        ok("Configuración trae la plantilla de «gafas listas»",
           "[SALDO]" in await caja_tpl.input_value(), await caja_tpl.input_value())
        await caja_tpl.fill("Hola [NOMBRE], ya puedes pasar por tus gafas.[SALDO]")
        await caja_tpl.press("Control+Enter")
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Guardar Plantillas")).click()
        await quieta(pg)
        _guardada = [c.get("valor") for c in datos_actuales().get("configuracion", [])
                     if c.get("clave") == "tpl_listo"]
        ok("se guarda en la base", _guardada == ["Hola [NOMBRE], ya puedes pasar por tus gafas.[SALDO]"],
           str(_guardada))
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill(FAC)
        await caja.press("Enter")
        await quieta(pg)
        _msg2 = _up.unquote(await pg.locator(f".st-key-wa_listo_{FAC} a.wa").get_attribute("href") or "")
        ok("y el aviso usa la plantilla nueva",
           _msg2.endswith("?text=Hola Ana, ya puedes pasar por tus gafas. Recuerda el saldo pendiente: $160.000."),
           _msg2)

        # Debe $160.000: la tarjeta ofrece cobrarlo, y al cobrar se entrega.
        cobrar = pg.locator(f".st-key-cobrar_trab_{FAC} button").first
        ok("con saldo, la tarjeta ofrece «Cobrar y entregar»",
           await cobrar.count() == 1 and "160.000" in await cobrar.inner_text())
        await cobrar.click()
        await quieta(pg)
        await quieta(pg)
        ok("que abre Recaudar Saldo con esa factura ya buscada",
           await pg.locator(".st-key-bf_panel_cobrar").is_visible()
           and await pg.get_by_label("Escribe el N° de Factura o Cédula a buscar:").input_value() == FAC,
           await pg.get_by_label("Escribe el N° de Factura o Cédula a buscar:").input_value())

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(DATOS / "db_demo.json") as app:
        asyncio.run(main(app.url))
