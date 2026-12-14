"""
«Por cobrar» se despliega en las facturas que lo forman.

En Analítica, debajo de la cifra «⏳ Por cobrar», hay un desplegable con
las facturas del mes a las que les falta dinero: número y saldo. Lo que
se juega aquí es que la lista CUADRE con su propio título. Si la cifra
dice $2.185.000, las facturas de debajo tienen que sumar $2.185.000 --
ni una de más, ni una de menos.

Por eso la base de la prueba lleva dos trampas que NO pueden salir:

  · una factura ANULADA con saldo pendiente: una anulada no se cobra;
  · una factura del MES PASADO con saldo: la cifra es la del mes.

Si cualquiera de las dos aparece, la lista sumaría más que la cifra.

Las bases de demo traen fechas fijas, así que en cuanto cambia el mes
«Por cobrar» se queda en cero y no hay nada que desplegar: la prueba
pasaría sin mirar nada. Por eso la base se fabrica al vuelo, con las
ventas puestas en el mes en curso.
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


def fabricar_base():
    """db_demo con las ventas en este mes, más las dos trampas."""
    ahora = datetime.datetime.now(BOGOTA)
    este_mes = ahora.strftime("%Y-%m-%dT10:30:00-05:00")
    mes_pasado = (ahora.replace(day=1) - datetime.timedelta(days=5)
                  ).strftime("%Y-%m-%dT10:30:00-05:00")

    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    ventas = db["ventas_facturacion"]
    for v in ventas:
        v["fecha_venta"] = este_mes

    modelo = dict(ventas[0])
    anulada = dict(modelo, numero_factura="T-ANULADA", estado="ANULADA",
                   fecha_venta=este_mes, total=700000, abono=100000,
                   saldo=600000)
    vieja = dict(modelo, numero_factura="T-MESPASADO", estado="ACTIVA",
                 fecha_venta=mes_pasado, total=500000, abono=0,
                 saldo=500000)
    ventas += [anulada, vieja]

    esperado = {}
    for v in ventas:
        if v.get("estado") == "ANULADA" or v["fecha_venta"] != este_mes:
            continue
        resto = int(v.get("total", 0)) - int(v.get("abono", 0))
        if resto > 0:
            esperado[str(v["numero_factura"])] = resto

    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-por-cobrar-"))
    ruta = carpeta / "db_por_cobrar.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta, esperado


def pesos(texto):
    """'$2.185.000' -> 2185000, y '2185000' -> 2185000.

    La cifra de arriba se lee con su $ y sus puntos. Las celdas de la
    tabla, en cambio, se leen por su etiqueta de accesibilidad, que lleva
    el valor CRUDO: el formato con puntos solo existe en el canvas.
    """
    m = re.search(r"\$?\s*(\d[\d.]*)", texto or "")
    return int(m.group(1).replace(".", "")) if m else None


async def filas_de_la_tabla(tabla):
    """
    Las filas del st.dataframe como (factura, fecha, saldo).

    La tabla se pinta en un canvas, así que el texto no está en el DOM:
    se saca de las etiquetas de accesibilidad de cada celda, que vienen
    en orden de lectura, fila a fila.
    """
    textos = []
    for c in await tabla.locator('[role="gridcell"]').all():
        textos.append(((await c.get_attribute("aria-label"))
                       or (await c.inner_text()) or "").strip())
    return [tuple(textos[i:i + 3]) for i in range(0, len(textos) - 2, 3)]


async def main(url, esperado):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1100})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        await pg.wait_for_timeout(3000)

        print("== la cifra y su desplegable ==")
        # Más abajo, en una pestaña del mismo módulo, hay OTRA cifra que
        # se llama «Por cobrar del mes». Filtrar solo por «Por cobrar»
        # cogía las dos; se busca la etiqueta exacta.
        metrica = pg.locator('[data-testid="stMetric"]').filter(
            has=pg.locator('[data-testid="stMetricLabel"]').filter(
                has_text=re.compile(r"^\W*Por cobrar\s*$")))
        ok("está la cifra «Por cobrar»", await metrica.count() == 1)
        cifra = pesos(await metrica.first.inner_text())
        ok("y vale lo que deben las facturas del mes",
           cifra == sum(esperado.values()),
           f"la cifra dice {cifra}, las facturas suman {sum(esperado.values())}")

        etiqueta = pg.get_by_text(re.compile(r"Ver las \d+ facturas"))
        ok("debajo hay un desplegable para ver las facturas",
           await etiqueta.count() == 1)
        texto_et = (await etiqueta.first.inner_text()) if await etiqueta.count() else ""
        ok("y dice cuántas son",
           f"Ver las {len(esperado)} facturas" in texto_et, repr(texto_et))

        # El desplegable va DENTRO de la columna de «Por cobrar», no
        # suelto debajo de las cuatro cifras: tiene que quedar alineado
        # con ella.
        caja_m = await metrica.first.bounding_box()
        caja_e = await etiqueta.first.bounding_box()
        ok("y está en la columna de «Por cobrar», no debajo de otra cifra",
           caja_m and caja_e and abs(caja_e["x"] - caja_m["x"]) < 60,
           f"cifra en x={caja_m and round(caja_m['x'])}, "
           f"desplegable en x={caja_e and round(caja_e['x'])}")

        print("\n== lo que hay dentro ==")
        await etiqueta.first.click()
        await pg.wait_for_timeout(2500)
        tabla = (pg.locator('[data-testid="stExpander"]')
                 .filter(has_text=re.compile(r"Ver las \d+ facturas"))
                 .locator('[data-testid="stDataFrame"]'))
        ok("al abrirlo sale una tabla", await tabla.count() == 1)
        filas = await filas_de_la_tabla(tabla.first) if await tabla.count() else []
        en_pantalla = {f: pesos(s) for f, _fecha, s in filas}
        print(f"  {len(filas)} filas: {sorted(en_pantalla)}")

        ok("salen exactamente las facturas con saldo del mes",
           set(en_pantalla) == set(esperado),
           f"sobran {sorted(set(en_pantalla) - set(esperado))}, "
           f"faltan {sorted(set(esperado) - set(en_pantalla))}")
        ok("cada una con su saldo",
           all(en_pantalla.get(f) == s for f, s in esperado.items()),
           str({f: (en_pantalla.get(f), s) for f, s in esperado.items()
                if en_pantalla.get(f) != s}))
        ok("y entre todas suman lo que dice la cifra de arriba",
           sum(v for v in en_pantalla.values() if v) == cifra,
           f"suman {sum(v for v in en_pantalla.values() if v)}, la cifra dice {cifra}")
        ok("la ANULADA no sale (una anulada no se cobra)",
           "T-ANULADA" not in en_pantalla)
        ok("la del MES PASADO no sale (la cifra es la del mes)",
           "T-MESPASADO" not in en_pantalla)
        # Que el saldo se PINTE con $ y puntos de miles no se puede leer
        # desde aquí: la tabla es un canvas y la etiqueta de cada celda
        # lleva el número sin formato. Lo que sí se comprueba es que el
        # dato siga siendo un NÚMERO y no un texto: si se formateara como
        # texto, ordenar por la columna pondría "$90.000" delante de
        # "$300.000". El formato se revisa en la captura.
        ok("el saldo sigue siendo un número (para poder ordenar por él)",
           all(re.fullmatch(r"\d+", s) for _f, _d, s in filas),
           str([s for _f, _d, s in filas][:3]))
        ok("cada fila trae su fecha",
           all(re.fullmatch(r"\d{2}/\d{2}/\d{4}", d) for _f, d, _s in filas),
           str([d for _f, d, _s in filas][:3]))
        saldos = [pesos(s) for _f, _d, s in filas]
        ok("la que más debe va primero", saldos == sorted(saldos, reverse=True),
           str(saldos))
        await pg.screenshot(path=str(S / "por_cobrar.png"), full_page=True)

        print("\n== en el teléfono ==")
        # Ahí las cuatro cifras se apilan. El desplegable tiene que salir
        # pegado a «Por cobrar», no al final de la pila ni después del
        # texto de lo recaudado.
        await pg.set_viewport_size({"width": 390, "height": 844})
        await pg.wait_for_timeout(2500)
        caja_m = await metrica.first.bounding_box()
        caja_e = await etiqueta.first.bounding_box()
        caja_t = await pg.get_by_text(
            re.compile("De lo facturado este mes ya entraron")).first.bounding_box()
        ok("sale justo debajo de «Por cobrar»",
           caja_m and caja_e and 0 <= caja_e["y"] - (caja_m["y"] + caja_m["height"]) < 80,
           f"cifra acaba en {caja_m and round(caja_m['y'] + caja_m['height'])}, "
           f"desplegable empieza en {caja_e and round(caja_e['y'])}")
        ok("y antes del texto de lo recaudado",
           caja_e and caja_t and caja_e["y"] < caja_t["y"],
           f"desplegable {caja_e and round(caja_e['y'])}, texto {caja_t and round(caja_t['y'])}")
        await pg.screenshot(path=str(S / "por_cobrar_movil.png"), full_page=False)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA, ESPERADO = fabricar_base()
    print(f"  {len(ESPERADO)} facturas del mes con saldo, "
          f"suman {sum(ESPERADO.values())}")
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url, ESPERADO))
