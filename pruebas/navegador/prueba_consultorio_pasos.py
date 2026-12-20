"""
Consultorio: «Siguiente» lleva al paso siguiente, y al guardar se vuelve
a Admisión.

  · Admisión → «Siguiente: Refracción» abre Refracción.
  · Refracción → «Siguiente: Diagnóstico y Cierre» abre Cierre.
  · Lo escrito en Admisión sigue ahí después de pasar por los otros.
  · Al guardar la historia, la pantalla vuelve a Admisión, lista para el
    próximo paciente, y la historia queda en la base.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, datos_actuales, entrar, exige_navegador,  # noqa: E402
                   ok, quieta, terminar)

DOC = "1000000004"


async def abierta(pg):
    t = pg.locator('[role="tab"][aria-selected="true"]').first
    return (await t.inner_text()).strip() if await t.count() else ""


async def escribir(pg, etiqueta, valor):
    campo = pg.locator(f'input[aria-label="{etiqueta}"]').first
    await campo.fill(valor)
    await campo.press("Tab")
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        historias_antes = len(datos_actuales()["historias_clinicas"])

        await escribir(pg, "Documento *", DOC)
        await escribir(pg, "Nombre Completo *", "SOFIA LARA")
        await escribir(pg, "Celular *", "3001234564")

        await pg.get_by_role("button", name=re.compile("Siguiente: .*Refracción")).click()
        await quieta(pg)
        ok("«Siguiente» en Admisión abre Refracción", "Refracción" in await abierta(pg), await abierta(pg))

        await pg.get_by_role("button", name=re.compile("Siguiente: .*Cierre")).click()
        await quieta(pg)
        ok("y en Refracción abre Diagnóstico y Cierre", "Cierre" in await abierta(pg), await abierta(pg))
        ok("lo escrito en Admisión sigue ahí",
           await pg.locator('input[aria-label="Documento *"]').first.input_value() == DOC)

        habeas = pg.locator('[data-testid="stCheckbox"], [data-testid="stToggle"]').filter(has_text="Habeas")
        await habeas.first.locator("label").first.click()
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Guardar Historia Clínica")).click()
        await pg.wait_for_timeout(3000)
        await quieta(pg)
        ok("la historia se guarda", len(datos_actuales()["historias_clinicas"]) == historias_antes + 1)
        ok("y la pantalla vuelve a Admisión para el próximo", "Admisión" in await abierta(pg), await abierta(pg))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
