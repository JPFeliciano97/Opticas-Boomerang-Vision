
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from nucleo.formato import ultimo_control_desde  # noqa: E402
from comun import (app_lista, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_cargador.json"
# Lo que pidio el usuario: al teclear el documento en Consultorio, que
# cargue la informacion antigua y no haya que teclearla toda a mano.
# Esta prueba abre la app de verdad y mira los campos de Refraccion.
import asyncio, re
from datetime import datetime, timedelta, timezone
from playwright.async_api import async_playwright



CHROME = exige_navegador()

async def valor(pg, etiqueta):
    return await pg.get_by_label(etiqueta, exact=True).first.input_value()

async def cargar(pg, doc):
    caja = pg.get_by_label("🔍 Cargar paciente existente (cédula o nombre):")
    await caja.fill(doc)
    # Streamlit no se queda con lo escrito hasta que el campo pierde el
    # foco o se pulsa Enter. Sin esto, el clic en Buscar llegaba con el
    # documento ANTERIOR y la prueba medía la busqueda equivocada.
    await caja.press("Enter")
    await quieta(pg)
    ok(f"el campo quedo con {doc}", (await caja.input_value()) == doc,
       await caja.input_value())
    await pg.get_by_role("button", name="Buscar", exact=True).first.click()
    await quieta(pg)

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME,
                                      args=["--no-sandbox", "--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1100})).new_page()
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await app_lista(pg)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin")
            await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click()
            await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)

        print("\n== 1. Paciente registrado con historia: la formula se carga ==")
        await cargar(pg, "1000000001")
        ok("el nombre se carga como antes",
           "CARLOS" in (await valor(pg, "Nombre Completo *")).upper(),
           await valor(pg, "Nombre Completo *"))
        # Ya vino: su último control sale de su última consulta aquí, sin
        # teclearlo (a mano salía «6 MSES», «11 MESE S»).
        _ctrl = await pg.locator(".st-key-ctrl_input input").input_value()
        _esperado = ultimo_control_desde("2026-11-27", datetime.now(timezone(timedelta(hours=-5))).date())
        ok("el último control se pone solo, por su última consulta aquí",
           _ctrl == _esperado and "Por su última consulta aquí, el 27/11/2026" in await pg.inner_text("body"),
           f"{_ctrl!r} (esperado {_esperado!r})")
        # Ya autorizó el Habeas Data: el interruptor queda puesto.
        _hab = pg.locator(".st-key-habeas_check input")
        # (Está en la pestaña de Cierre, escondida: se lee con text_content.)
        _txt_main = await pg.locator('[data-testid="stMain"]').text_content()
        ok("ya autorizó el Habeas Data: queda puesto, con la fecha",
           await _hab.is_checked() and "Ya lo había autorizado el 27/11/2026" in _txt_main,
           f"puesto={await _hab.is_checked()}")
        await pg.get_by_role("tab", name=re.compile("Refracción")).first.click()
        await quieta(pg)
        leido = {e: await valor(pg, e) for e in
                 ("Esfera OD", "Cilindro OD", "Eje OD", "Esfera OI", "Cilindro OI", "Eje OI")}
        print(f"  campos: {leido}")
        ok("Esfera OD = -2.00", leido["Esfera OD"] == "-2.00", leido["Esfera OD"])
        ok("Cilindro OD = -1.00", leido["Cilindro OD"] == "-1.00", leido["Cilindro OD"])
        ok("Eje OD = 10", leido["Eje OD"] == "10", leido["Eje OD"])
        ok("Esfera OI = -2.25", leido["Esfera OI"] == "-2.25", leido["Esfera OI"])
        ok("Cilindro OI = -0.75", leido["Cilindro OI"] == "-0.75", leido["Cilindro OI"])
        ok("Eje OI = 170", leido["Eje OI"] == "170", leido["Eje OI"])
        ok("la D.P. tambien se carga",
           (await valor(pg, "D.P. OD (mm)")) == "63", await valor(pg, "D.P. OD (mm)"))
        cuerpo = await pg.inner_text("body")
        ok("AVISA de que es la graduacion ANTERIOR, no una medida de hoy",
           "graduación anterior" in cuerpo)
        ok("y dice de donde salio", "historia clínica" in cuerpo)
        ok("sin tocarla, dice que es igual a la anterior",
           "= Igual que la anterior (del 27/11/2026)" in cuerpo)
        _esf = pg.get_by_label("Esfera OD", exact=True).first
        await _esf.fill("-2.50")
        await _esf.press("Tab")
        await quieta(pg)
        ok("al cambiarla, dice cuánto cambió",
           "Frente a la anterior (del 27/11/2026): OD esfera −0.50" in (await pg.inner_text("body")).replace("**", ""))

        print("\n== 2. Documento que solo esta en el registro antiguo ==")
        await pg.get_by_role("tab", name=re.compile("Admisión")).first.click()
        await quieta(pg)
        await cargar(pg, "1000000020")
        ok("otro documento (sin ficha): el Habeas Data vuelve a apagarse",
           not await pg.locator(".st-key-habeas_check input").is_checked())
        cuerpo = await pg.inner_text("body")
        ok("avisa que lo encontro en el registro antiguo",
           "registro antiguo" in cuerpo, "")
        await pg.get_by_role("tab", name=re.compile("Refracción")).first.click()
        await quieta(pg)
        leido2 = {e: await valor(pg, e) for e in
                  ("Esfera OD", "Cilindro OD", "Eje OD", "Esfera OI", "Cilindro OI", "Eje OI")}
        print(f"  campos: {leido2}")
        ok("Esfera OD = -1.00 (del cuaderno)", leido2["Esfera OD"] == "-1.00", leido2["Esfera OD"])
        ok("Eje OD = 20", leido2["Eje OD"] == "20", leido2["Eje OD"])
        ok("Esfera OI = -1.25", leido2["Esfera OI"] == "-1.25", leido2["Esfera OI"])
        ok("Eje OI = 160", leido2["Eje OI"] == "160", leido2["Eje OI"])

        print("\n== 3. Solo hay formula de CERCA: NO se siembra en los campos de lejos ==")
        await pg.get_by_role("tab", name=re.compile("Admisión")).first.click()
        await quieta(pg)
        await cargar(pg, "1000000021")
        await pg.get_by_role("tab", name=re.compile("Refracción")).first.click()
        await quieta(pg)
        leido3 = {e: await valor(pg, e) for e in ("Esfera OD", "Esfera OI")}
        print(f"  campos: {leido3}")
        ok("no mete la formula de cerca en los campos de lejos",
           leido3["Esfera OD"] != "2.00" and leido3["Esfera OI"] != "2.00", str(leido3))
        # Lo importante: no se puede quedar la formula del paciente
        # ANTERIOR en pantalla. Eso seria mostrar la graduacion de otra
        # persona sin ningun aviso.
        ok("y NO deja la formula del paciente anterior",
           leido3["Esfera OD"] == "0.00" and leido3["Esfera OI"] == "0.00",
           f"{leido3} -- antes se quedaba con la de 1000000020")

        print("\n== 4. El aviso se va al cambiar de modulo ==")
        await pg.get_by_role("button", name=re.compile("Inventario|Caja|Reportes")).first.click()
        await quieta(pg)
        # Con datos cargados, salir del modulo pide confirmacion. Eso ya
        # pasaba antes de este cambio (el nombre y el documento tambien
        # cuentan como "algo escrito"), asi que la prueba confirma.
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            print("  (salta el aviso de cambios sin guardar, como se espera)")
            await salir.first.click()
            await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        ok("ya no queda el aviso de la graduacion anterior",
           "graduación anterior" not in cuerpo)

        ok("sin errores de javascript", not errores, str(errores[:3]))
        await pg.screenshot(path=str(carpeta_salida() / "cargador.png"), full_page=True)
        await nav.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()