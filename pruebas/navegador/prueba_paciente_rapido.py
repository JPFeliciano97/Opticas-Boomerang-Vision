"""
Registrar un paciente nuevo desde Nueva Venta, con su fecha de nacimiento.

Quien compra con fórmula de otro lado no pasa por el Consultorio: se
registra aquí. Sin fecha de nacimiento no sale en Cumpleaños, y en
diciembre de 2026 así entraron 11 de los 15 pacientes nuevos sin ella.

  · El registro rápido pide la fecha (opcional) y la guarda con la edad.
  · Con la fecha ya puesta, el recuadro «A esta ficha le falta…» no la
    vuelve a pedir.
  · Si ya hay una ficha con el mismo nombre y una cédula casi igual,
    avisa (en Nueva Venta y en el Consultorio): suele ser un error al
    teclear la cédula, y el historial queda partido en dos fichas.
"""
import asyncio
import re
import pathlib
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, datos_actuales, entrar, exige_navegador,  # noqa: E402
                   ok, poner_fecha, quieta, terminar)

DOC = "1099888777"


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

        print("== la misma persona con otra cédula ==")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        # MARIA GOMEZ es la 1000000000: esta cambia en una cifra.
        await escribir(pg, "🔍 Buscar paciente (cédula o nombre):", "1000000010")
        await escribir(pg, "Nombre Completo *", "MARIA GOMEZ")
        cuerpo = await pg.inner_text('[data-testid="stMain"]')
        ok("Nueva Venta avisa de la ficha con cédula casi igual",
           "se parece mucho" in cuerpo and "1000000000" in cuerpo)
        await escribir(pg, "Nombre Completo *", "OTRA PERSONA DISTINTA")
        ok("con otro nombre no dice nada",
           "se parece mucho" not in await pg.inner_text('[data-testid="stMain"]'))

        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.click()
            await quieta(pg)
        await escribir(pg, "Documento *", "1000000011")
        await escribir(pg, "Nombre Completo *", "CARLOS RUIZ")
        ok("el Consultorio también avisa (CARLOS RUIZ es la 1000000001)",
           "se parece mucho" in await pg.inner_text('[data-testid="stMain"]'))
        await escribir(pg, "Documento *", "1000000001")
        ok("y no dice nada si se está editando su propia ficha",
           "se parece mucho" not in await pg.inner_text('[data-testid="stMain"]'))

        print("\n== registro rápido con fecha de nacimiento ==")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.click()
            await quieta(pg)
        await escribir(pg, "🔍 Buscar paciente (cédula o nombre):", DOC)
        ok("un documento nuevo abre el registro rápido",
           "Registrar paciente nuevo" in await pg.inner_text("body"))
        ok("y pide la fecha de nacimiento",
           "Fecha de nacimiento (Opcional)" in await pg.inner_text("body"))
        guardar = pg.locator(".st-key-q_guardar_nuevo button")
        # Antes, sin nombre o sin celular, el botón no hacía nada y no decía por qué.
        await guardar.click()
        await quieta(pg)
        ok("sin nombre ni celular, dice qué falta",
           "Falta el nombre y el celular" in await pg.inner_text("body"))
        await escribir(pg, "Nombre Completo *", "PACIENTE DE PRUEBA")
        await escribir(pg, "Celular *", "300 999 887")
        await guardar.click()
        await quieta(pg)
        ok("un celular de 9 cifras no se guarda", "El celular tiene 9 cifras" in await pg.inner_text("body"))
        await escribir(pg, "Celular *", "+57 300 999 8877")
        await poner_fecha(pg, "15/03/1980")
        await guardar.click()
        await quieta(pg)
        # El Habeas Data se pregunta, como en el Consultorio: antes se
        # guardaba «autorizado» sin preguntarlo.
        ok("sin el Habeas Data confirmado, no se guarda",
           "Confirma que el paciente autoriza" in await pg.inner_text("body")
           and not any(x.get("documento") == DOC for x in datos_actuales().get("pacientes", [])))
        await pg.get_by_text("El paciente autoriza el tratamiento de sus datos").first.click()
        await quieta(pg)
        await guardar.click()
        await quieta(pg)

        pac = next((x for x in datos_actuales().get("pacientes", [])
                    if x.get("documento") == DOC), None)
        ok("el paciente se guardó", pac is not None)
        if pac:
            ok("con el celular solo en cifras y sin el 57", pac.get("celular") == "3009998877",
               repr(pac.get("celular")))
            ok("y el Habeas Data autorizado, con su fecha",
               pac.get("habeas_data") is True and pac.get("habeas_data_fecha"))
        if pac:
            ok("con su fecha de nacimiento", str(pac.get("fecha_nacimiento"))[:10] == "1980-03-15",
               repr(pac.get("fecha_nacimiento")))
            ok("y la edad calculada", str(pac.get("edad")).isdigit() and int(pac["edad"]) >= 46,
               repr(pac.get("edad")))
        cuerpo = await pg.inner_text("body")
        ok("queda encontrado para facturar", "Paciente Encontrado" in cuerpo)
        ok("y no se le vuelve a pedir la fecha", "fecha de nacimiento" not in cuerpo.split(
            "Paciente Encontrado")[-1].lower().split("n° de factura")[0])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
    terminar()
