"""
Caja se puede usar sin haber confirmado la base del día.

Antes, hasta confirmar la Base Inicial en Gaveta no se veía nada: ni el
cuadre de ayer ni los gastos. Ahora la base se pide arriba, sin bloquear.

  · Sin base confirmada se ven las pestañas y se puede registrar un gasto.
  · El efectivo de hoy avisa que va con la última base guardada.
  · Confirmar la base la guarda, quita el aviso y la deja bloqueada.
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


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    # La base guardada es de otro día: hoy falta confirmarla.
    db["configuracion"] = [c for c in db.get("configuracion", [])
                           if not str(c.get("clave", "")).startswith("base_caja")]
    db["historial_cambios"] = []
    db["configuracion"] += [{"clave": "base_caja_inicial", "valor": "70000"},
                            {"clave": "base_caja_confirmada_fecha", "valor": "2020-01-01"}]
    # El último cierre, de otro día: sale como referencia al pedir la base.
    db["cierres_caja"] = [{"fecha": "2020-01-01", "base": 70000, "esperado": 150000,
                           "contado": 148000, "diferencia": -2000, "nota": None,
                           "cerrado_por": "PRUEBA", "cerrado_en": "2020-01-01T19:00:00-05:00"}]
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-caja-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def desplegable(pg, etiqueta, texto):
    sels = pg.locator('[data-testid="stSelectbox"]')
    for k in range(await sels.count()):
        if await sels.nth(k).is_visible() and etiqueta in (await sels.nth(k).inner_text()):
            await sels.nth(k).click()
            await pg.wait_for_timeout(800)
            await pg.keyboard.type(texto, delay=40)
            await pg.wait_for_timeout(800)
            await pg.keyboard.press("Enter")
            await quieta(pg)
            return True
    return False


def config():
    return {c["clave"]: c["valor"] for c in datos_actuales().get("configuracion", [])}


async def movimientos(pg):
    """El texto de las tablas VISIBLES (st.dataframe dibuja en un lienzo y
    las de pestañas cerradas siguen en la página con tamaño cero)."""
    return await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
        .filter(g => g.getBoundingClientRect().height > 10)
        .flatMap(g => Array.from(g.querySelectorAll('[role="gridcell"],[data-testid="glide-cell"]')))
        .map(x => x.getAttribute('aria-label') || x.innerText).join(' ')""")


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)

        print("== sin base confirmada ==")
        ok("pide la base, sin bloquear", await pg.locator(".st-key-caja_base_pendiente").count() == 1)
        t = [(await x.inner_text()).strip() for x in await pg.get_by_role("tab").all()]
        ok("y se ven las pestañas", any("Registrar Gasto" in x for x in t), str(t))
        cuerpo = await pg.inner_text("body")
        ok("el efectivo de hoy avisa que va con la última base",
           "Con la última base guardada" in cuerpo and "$70.000" in cuerpo)
        # La fila de la base en los movimientos decía «Apertura de Caja
        # Inicial» con la hora de otro día: parecía que se abría sola.
        movs = await movimientos(pg)
        ok("los movimientos no la dan por abierta hoy",
           "Base sin confirmar hoy" in movs and "Apertura de Caja Inicial" not in movs, movs[:160])

        antes = len(datos_actuales()["gastos_caja"])
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)
        # Como en prueba_doble_clic: se escribe en el desplegable y Enter.
        await desplegable(pg, "Concepto / Descripción del Gasto", "PARQUEADERO PRUEBA")
        valor = pg.locator('input[aria-label="Valor ($)"]').first
        await valor.fill("5000")
        await valor.press("Tab")
        await quieta(pg)
        await desplegable(pg, "Categoría del gasto", "TRANSPORTE")
        await pg.get_by_role("button", name=re.compile("Guardar Gasto de Caja")).click()
        await quieta(pg)
        await quieta(pg)
        ok("y se puede registrar un gasto", len(datos_actuales()["gastos_caja"]) == antes + 1,
           f"{antes} → {len(datos_actuales()['gastos_caja'])}")

        print("\n== confirmar la base ==")
        # La cifra la escribe quien abre la caja: antes venía con la última
        # base y bastaba pulsar «Confirmar» sin contar (46.100 varios días).
        campo_base = pg.get_by_label("Base Inicial en Gaveta ($)")
        ok("el campo de la base arranca vacío", await campo_base.input_value() == "",
           repr(await campo_base.input_value()))
        boton_base = pg.get_by_role("button", name=re.compile("Confirmar base de hoy"))
        ok("y sin escribirla no se puede confirmar", await boton_base.is_disabled())
        ok("la última base sale solo como referencia", "La última confirmada" in await pg.inner_text("body"))
        ok("y lo que se contó en el último cierre, para comparar",
           "En el último cierre (01/01/2020) se contaron $148.000" in await pg.inner_text("body"))
        await pg.get_by_label("Base Inicial en Gaveta ($)").fill("90000")
        await pg.get_by_label("Base Inicial en Gaveta ($)").press("Tab")  # el número se confirma al salir del campo
        await quieta(pg)  # y entonces el botón se enciende
        await pg.get_by_role("button", name=re.compile("Confirmar base de hoy")).click()
        await quieta(pg)
        await quieta(pg)
        c = config()
        ok("se guarda", c.get("base_caja_inicial") == "90000" and c.get("base_caja_confirmada_fecha") != "2020-01-01", str(c))
        hist = [h for h in datos_actuales().get("historial_cambios", [])
                if h.get("tabla") == "configuracion" and h.get("registro") == "base_caja"]
        ok("y queda en el historial, con su día y la cifra",
           len(hist) == 1 and "90.000" in str(hist[0].get("despues")), str(hist))
        ok("y el aviso se va", await pg.locator(".st-key-caja_base_pendiente").count() == 0)
        ok("queda bloqueada", "bloqueada" in await pg.inner_text("body"))
        await pg.get_by_role("tab", name=re.compile("Resumen")).click()
        await quieta(pg)
        movs = await movimientos(pg)
        ok("confirmada, los movimientos ya dicen «Apertura de Caja Inicial»",
           "Apertura de Caja Inicial" in movs, movs[:160])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
