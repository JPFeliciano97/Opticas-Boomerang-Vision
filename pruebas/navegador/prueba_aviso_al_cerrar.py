"""
Cerrar la pestaña con algo escrito sin guardar: el navegador avisa.

El aviso nativo del navegador (beforeunload) cubre lo que el diálogo de
la app no ve: cerrar la pestaña o recargarla. Iba por un iframe de
st.components.v1.html en cada vuelta, que Streamlit va a quitar; ahora
va por st.html. Se comprueba que se prenda al escribir en la historia y
se apague al borrar lo escrito.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

AVISO = "typeof window.onbeforeunload === 'function'"


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1440, "height": 1000})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator('[data-testid="stSidebar"]').get_by_role(
            "button", name=re.compile("Consultorio")).click()
        await quieta(pg)
        ok("sin nada escrito, el navegador no avisa", not await pg.evaluate(AVISO))
        nombre = pg.get_by_label("Nombre Completo *")
        await nombre.fill("PACIENTE DE PRUEBA")
        await nombre.press("Tab")
        await quieta(pg)
        ok("con un nombre a medio registrar, avisa antes de cerrar", await pg.evaluate(AVISO))
        # Y junto al botón de guardar (pestaña de cierre), lo que la historia
        # clínica pide y aún no está. La base de prueba no tiene las columnas
        # de sexo y estado civil (fase 33): esas no se piden aquí.
        pide = await pg.get_by_text("La historia clínica pide también").all_inner_texts()
        ok("recuerda la identificación que falta (sin frenar el guardado)",
           len(pide) == 1 and all(x in pide[0] for x in ("fecha de nacimiento", "ocupación",
                                                          "dirección")), str(pide))
        await nombre.fill("")
        await nombre.press("Tab")
        await quieta(pg)
        ok("borrado lo escrito, deja de avisar", not await pg.evaluate(AVISO))
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
    terminar()
