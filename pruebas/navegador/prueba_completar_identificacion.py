"""
Dirección Científica › Historias: completar ahí mismo la ficha del paciente.

La pestaña decía qué le faltaba a cada historia del mes (nacimiento,
ocupación, dirección, estado civil...) pero había que ir paciente por
paciente al Directorio a completarlo. Ahora hay una tabla con los
pacientes del mes a los que les falta algo de la identificación:
  · solo salen los que tienen algo pendiente;
  · lo escrito va a la ficha (en mayúsculas), con quién lo cambió y su
    rastro en el historial de cambios;
  · lo que se deja vacío no borra nada.
"""
import asyncio
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
import prueba_direccion_cientifica as DC  # noqa: E402
from comun import app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1500})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator('[data-testid="stSidebar"]').get_by_role(
            "button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Historias")).click()
        await quieta(pg)
        resumen = pg.get_by_text(re.compile(r"Completar los datos de 1 paciente"))
        ok("se ofrece completar la ficha del único paciente con datos pendientes",
           await resumen.count() == 1)
        await resumen.click()
        await quieta(pg)

        # La tabla se dibuja en un lienzo y sus columnas tienen ancho fijo
        # (ANCHOS_IDENTIFICACION en app.py): doble clic en la celda de
        # «Ocupación» de la fila 1, la única. La base de prueba no tiene
        # sexo ni estado civil: Documento, Paciente, Nacimiento, Ocupación...
        lienzo = pg.locator(f".st-key-dc_ident_{DC.HOY.strftime('%Y-%m')} canvas").first
        boton = pg.locator(".st-key-dc_ident_guardar button")
        await lienzo.wait_for(state="visible", timeout=30000)
        x_ocupacion = 100 + 190 + 110 + 75
        for pausa in (500, 1500, 3000):
            await lienzo.scroll_into_view_if_needed()
            await pg.wait_for_timeout(pausa)
            caja = await lienzo.bounding_box()
            await pg.mouse.click(caja["x"] + x_ocupacion, caja["y"] + 35 + 17)
            await pg.wait_for_timeout(pausa)
            await pg.mouse.dblclick(caja["x"] + x_ocupacion, caja["y"] + 35 + 17)
            await pg.wait_for_timeout(pausa)
            await pg.keyboard.type("comerciante", delay=60)
            await pg.wait_for_timeout(pausa)
            await pg.keyboard.press("Enter")
            await quieta(pg)
            if await boton.count():
                break
        ok("al escribir algo aparece «Guardar»", await boton.count() == 1)
        if await boton.count():
            await boton.click()
            await quieta(pg)
        ficha = next((f for f in app.tabla("pacientes") if f.get("documento") == "88000003"), {})
        ok("la ocupación queda en la ficha, en mayúsculas", ficha.get("ocupacion") == "COMERCIANTE",
           str(ficha))
        ok("con quién la cambió", ficha.get("modificado_por") == "Dr. Mateo F.", str(ficha))
        ok("el celular que nadie tocó sigue igual", ficha.get("celular") == "3005550003", str(ficha))
        ok("y su rastro en el historial de cambios", any(
            c.get("tabla") == "pacientes" and c.get("registro") == "88000003"
            and c.get("campo") == "ocupacion" and c.get("despues") == "COMERCIANTE"
            for c in app.tabla("historial_cambios")))
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(DC.base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
