"""
CRM: el botón de WhatsApp anota que se le escribió.

Tres pacientes cumplen un año sin venir (1, 2 y 3). Al 2 ya le escribió
Nelson hace 10 días. Al 4 se le escribió hace 60 días y volvió hace 20.

  · Por defecto la lista esconde al 2 (ya se le escribió este mes).
  · Arriba dice a cuántos se les escribió y cuántos volvieron (2 y 1).
  · Sin esconder, el 2 sale con «Le escribió NELSON el dd/mm».
  · Un toque en «Enviar WhatsApp» del 1 abre WhatsApp (otra pestaña) y,
    a la vez, deja una fila (paciente, motivo, quién): antes eran dos
    toques, el enlace y «Ya le escribí», y el segundo nunca se marcaba.
    La tarjeta pasa a decir quién le escribió y el botón queda en blanco.
  · Cumpleaños: igual, con su propio motivo.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

BOGOTA = ZoneInfo("America/Bogota")
AHORA = datetime.datetime.now(BOGOTA)
HOY = AHORA.date()
D = lambda n: (AHORA - datetime.timedelta(days=n)).isoformat()  # noqa: E731
P1, P2, P3, P4, P5 = (f"100000000{i}" for i in (1, 2, 3, 4, 5))


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for h in db["historias_clinicas"]:
        doc = h["paciente_documento"]
        if doc in (P1, P2, P3):
            h["fecha"] = D(370)
        elif doc == P4:
            h["fecha"] = D(20)
    for p in db["pacientes"]:
        if p["documento"] == P5:
            p["fecha_nacimiento"] = HOY.replace(year=1980, day=min(HOY.day, 28)).isoformat()
        elif p.get("fecha_nacimiento"):
            # Nadie más cumple este mes.
            mes = 1 if HOY.month != 1 else 2
            p["fecha_nacimiento"] = f"1975-{mes:02d}-15"
    db["contactos_crm"] = [
        {"id": 1, "paciente_documento": P2, "motivo": "CONTROL_ANUAL",
         "quien": "NELSON (Admin)", "cuando": D(10)},
        {"id": 2, "paciente_documento": P4, "motivo": "CONTROL_ANUAL",
         "quien": "ROSA (Asesora)", "cuando": D(60)},
    ]
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-crm-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def contactos():
    return datos_actuales().get("contactos_crm", [])


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        ctx = await nav.new_context(viewport={"width": 1500, "height": 1400})
        pg = await ctx.new_page()
        abiertas = []
        # WhatsApp se abre en otra pestaña: se anota a dónde iba y se cierra.
        async def _nueva(pag):
            abiertas.append(pag.url)
            await pag.close()
        ctx.on("page", lambda pag: asyncio.ensure_future(_nueva(pag)))
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("CRM y Fidelización")).first.click()
        await quieta(pg)

        print("== control anual ==")
        cuerpo = await pg.inner_text("body")
        ok("cuenta a quién se le escribió y quién volvió",
           "se le escribió a 2 pacientes" in cuerpo and "1 ya volvió" in cuerpo,
           re.findall(r"📊.*", cuerpo)[:1])
        wa1 = pg.locator(f".st-key-wa_anual_{P1} a.wa")
        ok("el 1 sale para escribirle, con un solo botón (sin «Ya le escribí» aparte)",
           await wa1.count() == 1 and await pg.locator(f".st-key-escrito_anual_{P1}").count() == 0)
        ok("el botón lleva a WhatsApp con el mensaje", (await wa1.get_attribute("href") or "").startswith(
            "https://wa.me/57"), await wa1.get_attribute("href"))
        ok("el 2 (escrito hace 10 días) no sale",
           P2 not in await pg.locator('[data-testid="stTabPanel"]').first.inner_text())

        await pg.locator(".st-key-crm_esconder_escritos label").click()
        await quieta(pg)
        panel = await pg.locator('[data-testid="stTabPanel"]').first.inner_text()
        ok("sin esconder, el 2 sale con quién le escribió",
           P2 in panel and f"Le escribió NELSON el {(HOY - datetime.timedelta(days=10)):%d/%m}" in panel,
           re.findall(r"✅ Le escribió.*", panel))
        ok("y su botón en blanco (ya se le escribió)",
           "hecho" in (await pg.locator(f".st-key-wa_anual_{P2} a.wa").get_attribute("class") or ""))

        antes = len(contactos())
        await wa1.click()
        await quieta(pg)
        await quieta(pg)
        nuevos = contactos()[antes:]
        ok("un toque abre WhatsApp", any(u.startswith("https://wa.me/") or "whatsapp" in u for u in abiertas)
           or len(abiertas) >= 1, str(abiertas))
        ok("y deja una fila", len(nuevos) == 1, str(nuevos))
        f = nuevos[0] if nuevos else {}
        ok("con paciente, motivo y quién",
           f.get("paciente_documento") == P1 and f.get("motivo") == "CONTROL_ANUAL"
           and bool(f.get("quien")), str(f))
        ok("sin «Ya le escribí»", await pg.locator(f".st-key-escrito_anual_{P1}").count() == 0)
        ok("y la tarjeta dice quién le escribió",
           f"Le escribió {str(f.get('quien', '')).split()[0]} el {HOY:%d/%m}"
           in await pg.locator('[data-testid="stTabPanel"]').first.inner_text())

        print("\n== cumpleaños ==")
        await pg.get_by_role("tab", name=re.compile("Cumpleaños")).click()
        await quieta(pg)
        boton = pg.locator(f".st-key-wa_cumple_{P5} a.wa")
        ok("el cumpleañero tiene el botón de felicitar", await boton.count() == 1)
        await boton.click()
        await quieta(pg)
        await quieta(pg)
        ult = contactos()[-1]
        ok("se anota como cumpleaños",
           ult.get("paciente_documento") == P5 and ult.get("motivo") == "CUMPLEANOS", str(ult))
        ok("y el botón queda en blanco, con quién le escribió",
           "hecho" in (await pg.locator(f".st-key-wa_cumple_{P5} a.wa").get_attribute("class") or "")
           and "Le escribió" in await pg.locator('[data-testid="stTabPanel"]').nth(1).inner_text())

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
