"""
CRM › 💰 Por cobrar: a quién hay que recordarle un saldo.

  · Cuadra con la cartera: la suma es la de las facturas con saldo,
    sin anuladas ni migradas.
  · Primero las gafas ya entregadas, y dentro de cada paso la deuda
    más vieja.
  · El WhatsApp lleva el número de la factura y el saldo.
  · El botón de WhatsApp, al tocarlo, deja anotado el recordatorio
    (motivo COBRO) y la tarjeta lo dice.
  · La plantilla se edita en Configuración.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile
import urllib.parse

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        ctx = await nav.new_context(viewport={"width": 1450, "height": 1300})
        pg = await ctx.new_page()
        # WhatsApp se abre en otra pestaña: se cierra.
        ctx.on("page", lambda pag: asyncio.ensure_future(pag.close()))
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        db = datos_actuales()
        con_saldo = [v for v in db["ventas_facturacion"]
                     if float(v.get("saldo") or 0) > 0 and v.get("estado") != "ANULADA"
                     and str(v.get("origen") or "").upper() != "LEGADO"]
        total = sum(int(float(v["saldo"])) for v in con_saldo)
        entregado = sum(int(float(v["saldo"])) for v in con_saldo if v.get("estado_lab") == "Entregado")

        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Por cobrar")).click()
        await quieta(pg)
        cuerpo = await pg.inner_text('[data-testid="stMain"]')
        fmt = lambda n: f"${n:,}".replace(",", ".")
        ok(f"el total cuadra con la cartera ({fmt(total)})", fmt(total) in cuerpo)
        ok(f"y aparte lo de gafas ya entregadas ({fmt(entregado)})", fmt(entregado) in cuerpo)
        ok(f"una tarjeta por factura con saldo ({len(con_saldo)})",
           len(re.findall(r"🧾 Fac N°", cuerpo)) == len(con_saldo),
           str(len(re.findall(r"🧾 Fac N°", cuerpo))))

        orden = [m.group(1) for m in re.finditer(r"🧾 Fac N° (\S+)", cuerpo)]
        print("  orden:", orden)
        ok("primero las entregadas, la más vieja delante", orden[:2] == ["F2711", "F2707"], str(orden[:3]))
        ok("luego las que esperan en la óptica", orden[2:4] == ["F2710", "F2702"], str(orden[2:5]))

        enlaces = await pg.locator('a[href*="wa.me"]').evaluate_all("as => as.map(a => a.href)")
        primero = urllib.parse.unquote(enlaces[0]) if enlaces else ""
        ok("el WhatsApp lleva la factura y el saldo", "F2711" in primero and "$90.000" in primero,
           primero[-140:])

        antes = len(datos_actuales().get("contactos_crm", []))
        await pg.locator('[class*="st-key-wa_cobro_"] a.wa').first.click()
        await quieta(pg)
        await quieta(pg)
        filas = datos_actuales().get("contactos_crm", [])
        ok("el toque en WhatsApp queda anotado como cobro",
           len(filas) == antes + 1 and filas[-1].get("motivo") == "COBRO", str(filas[-1:]))
        ok("y la tarjeta lo dice", "Le escribió" in await pg.inner_text('[data-testid="stMain"]'))

        await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Plantillas")).click()
        await quieta(pg)
        plantilla = await pg.get_by_role("textbox", name="Plantilla Cobro de saldo").input_value()
        ok("la plantilla se edita en Configuración", "[SALDO]" in plantilla, plantilla[:60])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
        db["contactos_crm"] = []
        base = pathlib.Path(carpeta) / "con_contactos.json"
        base.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
        with app_corriendo(base) as app:
            asyncio.run(main(app.url))
    terminar()
