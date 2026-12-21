"""
El cuadre de caja no resta lo que no es dinero que salió.

«NO ES UN GASTO» es la manera de quitar un gasto anotado por error: la
fila se queda, pero no cuenta. La analítica ya lo ignoraba; el cuadre
no, y lo seguía restando de la gaveta. Y el balance de Gastos Mensuales
pedía a la base solo la columna 'monto', así que no sabía cuáles estaban
anulados y los sumaba también.

Un día sin ventas, con una base de 200.000 y tres gastos diarios en
efectivo:

    30.000  un gasto de verdad        -> cuenta
    90.000  marcado «NO ES UN GASTO»  -> no cuenta
    50.000  anulado                   -> no cuenta

En la gaveta tiene que haber 170.000, y los gastos diarios del mes
tienen que sumar 30.000. Con el fallo daban 80.000 y 170.000.

Y el marcado como «NO ES UN GASTO» tiene que seguir saliendo en la lista
de «Corregir», o una marca puesta por error ya no se podría quitar.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
LEJOS = (HOY - datetime.timedelta(days=45)).strftime("%Y-%m-%dT10:30:00-05:00")
HOY_ISO = HOY.strftime("%Y-%m-%dT00:30:00-05:00")
BASE = 200000
REAL, NO_ES, ANULADO = 991, 992, 993


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    # Nada de hoy ni de este mes salvo los tres gastos: así la cuenta
    # esperada es solo base menos gastos, sin depender de las ventas.
    for v in db.get("ventas_facturacion", []):
        v["fecha_venta"] = LEJOS
    for r in db.get("pagos_saldos", []):
        r["fecha_pago"] = LEJOS
    for g in db.get("gastos_caja", []):
        g["fecha_gasto"] = LEJOS
    modelo = {"tipo_gasto": "DIARIO", "metodo_pago": "EFECTIVO",
              "fecha_gasto": HOY_ISO, "estado": "ACTIVO",
              "categoria_gasto": "OPERATIVOS"}
    db["gastos_caja"] += [
        dict(modelo, id_gasto=REAL, descripcion="MENSAJERIA", monto=30000),
        dict(modelo, id_gasto=NO_ES, descripcion="SALDO DEL DIA POR ERROR",
             monto=90000, categoria_gasto="NO ES UN GASTO"),
        dict(modelo, id_gasto=ANULADO, descripcion="PAGO LAB ANULADO",
             monto=50000, estado="ANULADO"),
    ]
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-no-es-gasto-"))
    ruta = carpeta / "db_no_es_gasto.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def pesos(texto):
    m = re.search(r"\$\s*(-?[\d.]+)", texto or "")
    return int(m.group(1).replace(".", "")) if m else None


async def cifra(pg, etiqueta):
    m = pg.locator('[data-testid="stMetric"]').filter(has_text=etiqueta)
    if not await m.count():
        return None
    return pesos(await m.first.inner_text())


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
        if await base.count():
            await base.first.fill(str(BASE))
            await base.first.press("Tab")  # el número se confirma al salir del campo
            await quieta(pg)  # y entonces el botón se enciende
            await pg.get_by_role("button", name=re.compile("Confirmar base de hoy")).first.click()
            await quieta(pg)
        await quieta(pg)

        print("== el cuadre del día ==")
        gaveta = await cifra(pg, "Efectivo Físico")
        ok("en la gaveta: la base menos SOLO el gasto de verdad (170.000)",
           gaveta == BASE - 30000,
           f"dice {gaveta}; con el fallo daba {BASE - 30000 - 90000}")
        # Los movimientos son un st.dataframe: se pinta en un canvas y su
        # texto NO está en la página. Leyendo el texto del cuerpo, el «no
        # sale» de abajo pasaba siempre, sin mirar nada. Se leen las
        # celdas por su etiqueta de accesibilidad.
        # Las celdas solo existen cuando la tabla está a la vista, y aquí
        # el texto va en el contenido, no en la etiqueta: se leen las dos.
        tabla = pg.locator('[data-testid="stDataFrame"]').first
        mov = ""
        if await tabla.count():
            await tabla.scroll_into_view_if_needed()
            await quieta(pg)
            mov = " | ".join(await tabla.evaluate(
                """t => [...t.querySelectorAll('[role="gridcell"]')]
                       .map(c => c.getAttribute('aria-label') || c.textContent)"""))
        ok("la tabla de movimientos se puede leer (si no, lo de abajo no prueba nada)",
           "Apertura de Caja" in mov, mov[:120])
        ok("el gasto de verdad sale en los movimientos", "MENSAJERIA" in mov)
        ok("el «NO ES UN GASTO» no sale como salida de dinero",
           "SALDO DEL DIA POR ERROR" not in mov)

        print("\n== el balance del mes ==")
        await pg.get_by_role("tab", name=re.compile("Gastos Mensuales")).click()
        await quieta(pg)
        diarios = await cifra(pg, "Gastos Diarios")
        ok("los gastos diarios del mes suman solo el de verdad (30.000)",
           diarios == 30000,
           f"dice {diarios}; con el fallo sumaba el anulado y el que no es "
           f"un gasto: {30000 + 90000 + 50000}")

        print("\n== y se puede deshacer la marca ==")
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)
        ok("el «NO ES UN GASTO» sigue en la lista de Corregir",
           await pg.locator(f".st-key-editar_gasto_{NO_ES} button").count() == 1,
           "si desaparece, una marca puesta por error ya no se puede quitar")
        ok("el anulado no sale: anular no es una marca que se quite aquí",
           await pg.locator(f".st-key-editar_gasto_{ANULADO} button").count() == 0)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
