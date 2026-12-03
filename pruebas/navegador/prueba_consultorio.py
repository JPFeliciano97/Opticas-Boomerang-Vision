"""Consultorio: si se escribe la cédula a mano (sin pulsar «Buscar»)


y se guarda la historia, ¿se le borran al paciente los datos que ya
tenía?"""
import asyncio
import os
import re

from playwright.async_api import async_playwright


import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
S = str(carpeta_salida())
CAMPOS = ("nombre_completo", "celular", "ocupacion", "direccion",
          "edad", "fecha_nacimiento", "habeas_data_fecha")


def paciente():
    d = datos_actuales()
    return next(x for x in d["pacientes"] if x["documento"] == "1000000000")


def historias():
    d = datos_actuales()
    return [h for h in d["historias_clinicas"] if h.get("paciente_documento") == "1000000000"]


async def esc(pg, et, v):
    i = pg.locator(f'input[aria-label="{et}"]')
    if await i.count() == 0:
        print(f"  !! no existe el campo {et!r}")
        return False
    await i.first.fill(v)
    await i.first.press("Tab")
    await pg.wait_for_timeout(1800)
    return True


async def main():
    antes = paciente()
    n_hist_antes = len(historias())
    print("=== ANTES ===")
    for c in CAMPOS:
        print(f"   {c:20} = {antes.get(c)!r}")
    print(f"   historias del paciente = {n_hist_antes}")

    async with async_playwright() as pw:
        b = await pw.chromium.launch(
            executable_path=exige_navegador())
        pg = await b.new_page(viewport={"width": 1450, "height": 1400})
        err = []
        pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(10000)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await pg.wait_for_timeout(6000)

        # A PROPÓSITO no se usa «Buscar»: se teclea la cédula, como
        # haría quien ya se la sabe.
        await esc(pg, "Documento *", "1000000000")
        await esc(pg, "Nombre Completo *", "MARIA GOMEZ")
        await esc(pg, "Celular *", "3001234560")
        # Un dato NUEVO sí debe mandar sobre el anterior: solo el campo
        # vacío es el que no debe borrar.
        if os.environ.get("ESCRIBIR_DIRECCION"):
            await esc(pg, "Dirección", "CALLE NUEVA 99")

        vis = await pg.evaluate("""() => {
            const r = {};
            for (const i of document.querySelectorAll('input')) {
                if (!i.offsetParent) continue;
                const a = i.getAttribute('aria-label');
                if (a) r[a] = i.value;
            } return r; }""")
        print("\n=== lo que muestra el formulario (sin pulsar Buscar) ===")
        for et in ("Documento *", "Nombre Completo *", "Celular *", "Dirección",
                   "Ocupación", "Edad"):
            if et in vis:
                print(f"   {et:22} = {vis[et]!r}")

        ok("el formulario muestra el documento que se tecleo",
           vis.get("Documento *") == "1000000000", str(vis.get("Documento *")))
        ok("y el nombre", vis.get("Nombre Completo *") == "MARIA GOMEZ",
           str(vis.get("Nombre Completo *")))

        # El botón de guardar vive en la pestaña 3, "Diagnóstico y Cierre".
        await pg.get_by_role("tab", name=re.compile("Diagnóstico y Cierre")).click()
        await pg.wait_for_timeout(4000)

        # Habeas data + guardar
        # El toggle de Habeas Data: se busca por su texto y se pulsa el
        # control, no la etiqueta.
        tg = pg.locator('[data-testid="stCheckbox"], [data-testid="stToggle"]')
        print("· controles de tipo casilla en la pestaña:", await tg.count())
        pulsado = False
        for i in range(await tg.count()):
            t = await tg.nth(i).inner_text()
            if "Habeas" in t:
                await tg.nth(i).locator("label").first.click()
                await pg.wait_for_timeout(2500)
                pulsado = True
                break
        ok("se encontro y activo el Habeas Data", pulsado)
        btn = pg.get_by_role("button", name=re.compile("Guardar Historia Clínica"))
        ok("existe el boton de guardar", await btn.count() > 0)
        await btn.first.click()
        await pg.wait_for_timeout(9000)

        avisos = [a.replace("\n", " ")[:150] for a in
                  await pg.locator('[data-testid="stAlert"]').all_inner_texts()]
        excepciones = await pg.locator('[data-testid="stException"]').all_inner_texts()
        print("· avisos:", avisos[:3])
        ok("el guardado no revienta", not excepciones, str(excepciones)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/prueba_consultorio.png", full_page=True)
        await b.close()

    desp = paciente()
    print("\n=== DESPUÉS ===")
    perdidos = []
    for c in CAMPOS:
        a, d2 = antes.get(c), desp.get(c)
        marca = "   "
        if a and not d2:
            marca = "❌ "
            perdidos.append(c)
        elif a != d2:
            marca = "⚠️ "
        print(f"{marca}{c:20} = {d2!r}")
    print(f"   historias del paciente = {len(historias())} (antes {n_hist_antes})")

    ok("se guardo la historia nueva", len(historias()) == n_hist_antes + 1,
       f"{len(historias())} historias, antes {n_hist_antes}")
    ok("NO se le borro ningun dato al paciente", not perdidos,
       f"se perdieron: {', '.join(perdidos)}" if perdidos else "")
    ok("el nombre y el celular que se teclearon si se guardaron",
       desp.get("nombre_completo") == "MARIA GOMEZ"
       and desp.get("celular") == "3001234560",
       f"nombre={desp.get('nombre_completo')!r} celular={desp.get('celular')!r}")


with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()