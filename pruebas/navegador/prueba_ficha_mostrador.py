"""
Corregir la ficha de un paciente desde el Directorio del CRM.

Desde el mostrador no se podía cambiar un celular: la ficha solo se
editaba en Consultorio, y ahí entran los doctores. Se busca al paciente
en el Directorio, se abre su ficha, se corrige y se ABRE LA BASE para
ver qué quedó escrito de verdad.

Y lo que no puede pasar:

  · que guardar reviente: tras guardar hay que vaciar el desplegable,
    y hacerlo en la misma pasada en que ya está dibujado es justo el
    error que Streamlit no perdona (regla 2 del skill del proyecto);
  · que entre un celular con el largo de una cédula;
  · que «Cancelar» escriba algo;
  · que se toque el documento o un campo que no se cambió.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
CARLOS, LUIS = "1000000001", "1000000003"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for p in db["pacientes"]:
        if p["documento"] == LUIS:
            p["fecha_nacimiento"] = None   # una ficha sin fecha, como 2.810 reales
            # Y sin Habeas Data, como 2.719 reales.
            p["habeas_data"], p["habeas_data_fecha"] = False, None
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-ficha-"))
    ruta = carpeta / "db_ficha.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def ficha(doc):
    return next(p for p in datos_actuales()["pacientes"] if p["documento"] == doc)


async def buscar(pg, texto):
    caja = pg.get_by_label(re.compile("Filtrar por nombre o cédula"))
    await caja.fill(texto)
    await caja.press("Enter")
    await quieta(pg)


async def elegir_paciente(pg, doc):
    await pg.locator(".st-key-ficha_a_editar").get_by_role("combobox").first.click()
    await pg.wait_for_timeout(500)
    await pg.get_by_role("option", name=re.compile(doc)).first.click()
    await quieta(pg)


async def escribir(pg, clave, texto):
    caja = pg.locator(f".st-key-{clave} input").first
    await caja.fill(texto)
    await caja.press("Tab")
    await quieta(pg)


async def guardar(pg):
    await pg.locator(".st-key-ef_guardar button").click()
    await quieta(pg)
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Directorio")).click()
        await quieta(pg)

        print("== se llega a la ficha ==")
        ok("sin buscar, explica cómo editar una ficha",
           "búscalo arriba" in await pg.inner_text("body"))
        await buscar(pg, "CARLOS")
        ok("al buscar aparece el desplegable para editar",
           await pg.locator(".st-key-ficha_a_editar").count() == 1)
        await elegir_paciente(pg, CARLOS)
        ok("se abre la ficha con lo que tiene",
           await pg.locator(f".st-key-ef_cel_{CARLOS} input").input_value() == "3001234561",
           repr(await pg.locator(f".st-key-ef_cel_{CARLOS} input").input_value()))
        base_carlos = ficha(CARLOS)
        abiertos = [await pg.locator(f".st-key-ef_{c}_{CARLOS} input").input_value() for c in ("dir", "ocu")]
        ok("con su dirección y su ocupación, no vacías (el directorio traía solo 4 columnas)",
           abiertos == [base_carlos["direccion"], base_carlos["ocupacion"]] and all(abiertos), str(abiertos))
        tablas = await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
            .filter(g => g.getBoundingClientRect().height > 10)
            .flatMap(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
                Array.from(f.querySelectorAll('[role="gridcell"]')).map(x => x.getAttribute('aria-label') || x.innerText).join(' ¦ ')))""")
        fila_carlos = next((f for f in tablas if CARLOS in f), "")
        ok("el directorio dice que autorizó el Habeas Data", fila_carlos.endswith("Sí"), fila_carlos)
        ok("sin tocar nada, «Guardar» está apagado",
           await pg.locator(".st-key-ef_guardar button").is_disabled())

        print("\n== cancelar no escribe nada ==")
        antes = ficha(CARLOS)
        await escribir(pg, f"ef_dir_{CARLOS}", "ESTO NO SE GUARDA")
        await pg.locator(".st-key-ef_cancelar button").click()
        await quieta(pg)
        ok("«Cancelar» cierra la ficha", await pg.locator(".st-key-editor_ficha").count() == 0)
        ok("y no escribe nada", ficha(CARLOS) == antes)

        print("\n== un celular que no es un celular ==")
        await elegir_paciente(pg, CARLOS)
        await escribir(pg, f"ef_cel_{CARLOS}", "39652595")
        await guardar(pg)
        ok("avisa del largo", "dígitos" in await pg.inner_text("body"))
        ok("y no lo guarda", ficha(CARLOS) == antes)

        print("\n== corregir de verdad ==")
        await escribir(pg, f"ef_cel_{CARLOS}", "301 555 0101")
        await escribir(pg, f"ef_dir_{CARLOS}", "calle 9 # 9-9")
        ok("antes de guardar dice qué va a cambiar",
           "3001234561 → 3015550101" in await pg.inner_text("body"))
        await guardar(pg)
        c = ficha(CARLOS)
        # Se busca el recuadro de excepción que pinta Streamlit, no la
        # palabra «StreamlitAPIException»: el primer intento buscaba el
        # texto, y con el error puesto a propósito esta comprobación
        # pasaba igual.
        _exc = pg.locator('[data-testid="stException"]')
        ok("guardar no revienta (vaciar el desplegable tras guardar)",
           await _exc.count() == 0 and not errores,
           (await _exc.first.inner_text())[:160] if await _exc.count() else str(errores[:1]))
        ok("el celular queda solo con dígitos", c.get("celular") == "3015550101",
           repr(c.get("celular")))
        ok("la dirección, en mayúsculas", c.get("direccion") == "CALLE 9 # 9-9",
           repr(c.get("direccion")))
        ok("lo que no se tocó sigue igual",
           all(c.get(k) == antes.get(k) for k in
               ("documento", "nombre_completo", "ocupacion", "fecha_nacimiento")),
           str({k: (antes.get(k), c.get(k)) for k in antes if antes.get(k) != c.get(k)}))
        ok("queda constancia de quién lo cambió", bool(c.get("modificado_por")),
           repr(c.get("modificado_por")))
        ok("y la ficha se cierra", await pg.locator(".st-key-editor_ficha").count() == 0)

        print("\n== completar una fecha de nacimiento que faltaba ==")
        await buscar(pg, "LUIS")
        await elegir_paciente(pg, LUIS)
        trozos = pg.locator(f".st-key-ef_nac_{LUIS} [role='spinbutton']")
        await trozos.nth(0).click()
        for t in ("03", "02", "1980"):
            await pg.keyboard.type(t, delay=90)
        await pg.keyboard.press("Escape")
        await quieta(pg)
        await guardar(pg)
        ok("la fecha queda guardada", ficha(LUIS).get("fecha_nacimiento") == "1980-02-03",
           repr(ficha(LUIS).get("fecha_nacimiento")))

        print("\n== anotar el Habeas Data desde el Directorio ==")
        await elegir_paciente(pg, LUIS)
        await pg.locator(f".st-key-ef_hab_{LUIS}").get_by_text("Autoriza el tratamiento").click()
        await quieta(pg)
        ok("antes de guardar dice el cambio",
           "Habeas Data no autorizado → autorizado" in (await pg.inner_text("body")).replace("**", ""))
        await guardar(pg)
        ok("queda autorizado, con su fecha",
           ficha(LUIS).get("habeas_data") is True and ficha(LUIS).get("habeas_data_fecha"),
           str((ficha(LUIS).get("habeas_data"), ficha(LUIS).get("habeas_data_fecha"))))
        ok("y en el historial de cambios", any(
            h.get("registro") == LUIS and h.get("campo") == "habeas_data"
            for h in datos_actuales().get("historial_cambios", [])))

        await pg.screenshot(path=str(S / "ficha_mostrador.png"))
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
