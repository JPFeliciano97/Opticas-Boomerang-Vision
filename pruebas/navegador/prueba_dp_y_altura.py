"""
La DP (DNP, la de cada ojo) y la altura focal no se pierden por el camino.

  · Consultorio: con graduación y sin DP, el Cierre lo avisa antes de
    guardar; una DP de 65 en un solo ojo se señala como la de los dos.
  · Nueva Venta: si la historia no trae DP, se puede anotar ahí mismo y
    queda en la factura.
  · Al facturar, el formato bifocal/progresivo (o una fórmula externa
    con adición) recuerda tomar la altura focal, sin frenar la factura;
    y en Control de Trabajos se puede anotar después.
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

DOC = "1000000001"


async def escribir(pg, etiqueta, valor):
    c = pg.locator(f'input[aria-label="{etiqueta}"]').first
    await c.fill(str(valor))
    await c.press("Tab")
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== Consultorio ==")
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Siguiente: .*Refracción")).click()
        await quieta(pg)
        await escribir(pg, "Esfera OD", "-1.50")
        await escribir(pg, "D.P. OD (mm)", "65")
        ok("una DP de 65 en un ojo se señala como la de los dos",
           "DP de los dos ojos juntos" in await pg.inner_text("body"))
        await pg.get_by_role("button", name=re.compile("Siguiente: .*Cierre")).click()
        await quieta(pg)
        ok("con graduación y sin la DP del OI, el Cierre lo avisa",
           "Falta la D.P. de OI" in await pg.inner_text("body"))
        await pg.get_by_role("tab", name=re.compile("Refracción")).click()
        await quieta(pg)
        await escribir(pg, "D.P. OD (mm)", "31")
        await escribir(pg, "D.P. OI (mm)", "31")
        cuerpo = await pg.inner_text("body")
        ok("con 31/31 ya no hay nada que señalar",
           "Falta la D.P." not in cuerpo and "DP de los dos ojos" not in cuerpo)

        print("\n== Nueva Venta, historia sin DP ==")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        # Lo escrito en el Consultorio no se guardó: la app lo pregunta.
        await pg.get_by_role("button", name=re.compile("Salir sin guardar")).click()
        await quieta(pg)
        await escribir(pg, "🔍 Buscar paciente (cédula o nombre):", DOC)
        cuerpo = await pg.inner_text("body")
        ok("dice que la historia no trae la DP", "la historia clínica no la trae" in cuerpo)
        ok("y avisa encima del botón", "Falta la DP de OD y OI" in cuerpo)
        await escribir(pg, "DP OD (mm)", "31")
        await escribir(pg, "DP OI (mm)", "32 mm")
        ok("anotada, el aviso se va", "Falta la DP" not in await pg.inner_text("body"))

        ok("en formato Lejos no hay recordatorio de altura",
           "Recuerda tomar la altura focal" not in await pg.inner_text("body"))
        await pg.get_by_label("Formato de Impresión:").click()
        await pg.get_by_role("option", name=re.compile("Bifocal")).click()
        await quieta(pg)
        ok("con «Montura de Vitrina» sin elegir, avisa que no se descontaría",
           "No elegiste la montura de la vitrina" in await pg.inner_text("body"))
        mp = pg.get_by_role("radio", name=re.compile("Montura del Paciente"))
        if (await mp.first.get_attribute("aria-checked")) != "true":
            await mp.first.click()
            await quieta(pg)
        await escribir(pg, "Descripción final:", "LENTES PROGRESIVOS")
        await escribir(pg, "Valor Subtotal ($)", "300000")
        await escribir(pg, "Abono Inicial ($)", "300000")
        ok("con la montura del paciente, ese aviso se va",
           "No elegiste la montura de la vitrina" not in await pg.inner_text("body"))
        ok("el formato bifocal/progresivo recuerda tomar la altura focal",
           "Recuerda tomar la altura focal" in await pg.inner_text("body"))
        gen = pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes")).first
        ok("pero deja facturar sin ella", await gen.is_enabled())
        numero = await pg.locator('input[aria-label="N° de Factura"]').input_value()
        await gen.click()
        await quieta(pg)
        venta = next((v for v in datos_actuales()["ventas_facturacion"]
                      if str(v.get("numero_factura")) == numero), None)
        ok("la venta se guardó", venta is not None, numero)
        if venta:
            ok("con la DP anotada en la venta", venta.get("dp") == "31/32", repr(venta.get("dp")))
            ok("y sin altura todavía", not venta.get("altura_focal"), repr(venta.get("altura_focal")))
        ok("la confirmación vuelve a recordar la altura",
           "Recuerda tomar la altura focal" in await pg.inner_text("body"))

        print("\n== Control de Trabajos ==")
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)
        # Las alturas de la base de prueba están como «18», sin «MM»: abrir
        # la pantalla no puede dar por cambiada ninguna.
        ok("ninguna tarjeta saca «Guardar» sin haber tocado nada",
           await pg.get_by_role("button", name=re.compile("Guardar #")).count() == 0,
           str(await pg.get_by_role("button", name=re.compile("Guardar #")).count()))
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill(numero)
        await caja.press("Enter")
        await quieta(pg)
        # La altura va en «⋯ Más datos» de la tarjeta.
        await pg.get_by_role("button", name=re.compile("Más datos")).first.click()
        await pg.wait_for_timeout(400)
        await escribir(pg, "Altura focal", "18,5")
        await pg.get_by_role("button", name=re.compile(f"Guardar #")).first.click()
        await quieta(pg)
        venta = next(v for v in datos_actuales()["ventas_facturacion"]
                     if str(v.get("numero_factura")) == numero)
        ok("la altura se anota después, con su coma", venta.get("altura_focal") == "18.5 MM",
           repr(venta.get("altura_focal")))

        print("\n== La fórmula que se propone es la más reciente ==")
        # MARIA GOMEZ tiene una historia de 2023 (con DP) y otra de 2019
        # (sin DP) con un número de registro MAYOR. La factura tiene que
        # proponer la de 2023.
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await escribir(pg, "🔍 Buscar paciente (cédula o nombre):", "1000000000")
        ok("propone la historia de 2023, no la de 2019",
           "la historia clínica no la trae" not in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
        for h in db["historias_clinicas"]:
            if h.get("paciente_documento") == DOC:
                h["dp"] = ""
        base = pathlib.Path(carpeta) / "sin_dp.json"
        base.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
        with app_corriendo(base) as app:
            asyncio.run(main(app.url))
    terminar()
