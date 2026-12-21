"""
⚙️ Configuración junta lo que se toca poco.

  · Laboratorios, Plantillas de WhatsApp y Respaldo están ahí, y
    funcionan (la lista de laboratorios sale, las plantillas traen su
    texto, el respaldo tiene su botón y «Qué se cambió»).
  · Y ya no están donde estaban: ni «Gestionar Laboratorios» en Control
    de Trabajos, ni «Plantillas» en CRM, ni «Respaldo» en Analítica.
  · Los módulos de donde salieron siguen funcionando.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, entrar, exige_navegador, ok, quieta,  # noqa: E402
                   terminar)


async def pestanas(pg):
    return [(await t.inner_text()).strip() for t in await pg.get_by_role("tab").all()]


async def abrir(pg, modulo):
    await pg.get_by_role("button", name=re.compile(modulo)).first.click()
    await quieta(pg)
    await pg.wait_for_timeout(1000)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== Configuración ==")
        await abrir(pg, "Configuración")
        t = await pestanas(pg)
        ok("tiene sus pestañas",
           any("Laboratorios" in x for x in t) and any("Plantillas" in x for x in t)
           and any("Respaldo" in x for x in t), str(t))
        ok("tiene también Usuarios", any("Usuarios" in x for x in t), str(t))
        await pg.get_by_role("tab", name=re.compile("Laboratorios")).click()
        await quieta(pg)
        ok("la lista de laboratorios sale",
           "🧪 Laboratorios externos" in await pg.inner_text("body"))
        # Así entró «0» al catálogo de verdad.
        campo = pg.get_by_label("Agregar Nuevo Laboratorio:")
        await campo.fill("0")
        await campo.press("Tab")
        await quieta(pg)
        anadir = pg.get_by_role("button", name=re.compile("Añadir Laboratorio"))
        ok("«0» no se puede añadir como laboratorio", await anadir.is_disabled())
        ok("y dice por qué", "no parece un laboratorio" in await pg.inner_text("body"))
        await campo.fill("OPTILAB")
        await campo.press("Tab")
        await quieta(pg)
        ok("un nombre de verdad sí", await anadir.is_enabled())
        await campo.fill("")
        await campo.press("Tab")
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Plantillas")).click()
        await quieta(pg)
        plantilla = await pg.get_by_role("textbox", name="Plantilla Control Anual").input_value()
        ok("las plantillas traen su texto", "[NOMBRE]" in plantilla, plantilla[:60])
        await pg.get_by_role("tab", name=re.compile("Respaldo")).click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        ok("el respaldo tiene su botón", "Generar Respaldo Completo" in cuerpo)
        ok("y «Qué se cambió»", "Qué se cambió" in cuerpo)

        print("\n== y ya no están donde estaban ==")
        await abrir(pg, "Control de Trabajos")
        ok("Control de Trabajos sin «Gestionar Laboratorios»",
           not any("Gestionar" in x for x in await pestanas(pg)), str(await pestanas(pg)))
        ok("pero con sus trabajos", "🧪 Laboratorios externos" not in await pg.inner_text("body"))
        # Sin pestañas, la pantalla no puede quedar metida en un recuadro:
        # el CSS de la app le pone borde a todo st.container().
        con_borde = await pg.evaluate("""() => {
          const i = [...document.querySelectorAll('input')]
            .find(x => (x.getAttribute('aria-label') || '').includes('Buscar por N'));
          let e = i ? i.parentElement : null, n = 0;
          while (e && e !== document.body) {
            const s = getComputedStyle(e);
            if (parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none'
                && !e.closest('[data-baseweb="input"]')) n++;
            e = e.parentElement; }
          return n; }""")
        ok("y sin un recuadro alrededor de toda la pantalla", con_borde == 0, str(con_borde))
        await abrir(pg, "CRM")
        t = await pestanas(pg)
        ok("CRM sin «Plantillas»", not any("Plantillas" in x for x in t) and any("Control Anual" in x for x in t), str(t))
        await abrir(pg, "Analítica")
        t = await pestanas(pg)
        ok("Analítica sin «Respaldo»", not any("Respaldo" in x for x in t) and any("Resumen" in x for x in t), str(t))

        # Ni rayas grises: un contenedor vacío con borde (el que envuelve al
        # panel flotante salía al final de todas las pantallas).
        vacios = await pg.evaluate("""() => [...document.querySelectorAll('[data-testid="stVerticalBlock"]')]
          .filter(e => { const s = getComputedStyle(e);
            return e.offsetParent && parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none'
                   && e.getBoundingClientRect().height < 30; }).length""")
        ok("sin recuadros vacíos (rayas grises)", vacios == 0, str(vacios))

        # El menú lateral: blancos los módulos cerrados, rojo el abierto.
        menu = await pg.evaluate("""() => [...document.querySelectorAll(
            '[data-testid="stSidebar"] .stButton > button')].map(b =>
            [b.getAttribute('kind'), getComputedStyle(b).backgroundColor])""")
        ok("menú: los módulos cerrados, en blanco",
           all(c == "rgb(255, 255, 255)" for k, c in menu if k == "secondary"), str(menu))
        ok("y el abierto, en rojo", any(k == "primary" and c != "rgb(255, 255, 255)" for k, c in menu), str(menu))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
