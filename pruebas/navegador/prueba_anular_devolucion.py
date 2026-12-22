"""
Anular una factura es devolverle el dinero al paciente.

Antes, anular solo cambiaba el estado de la factura. El cuadre dejaba de
contar esa venta, así que el día en que se vendió perdía una entrada que
sí ocurrió, y la devolución no quedaba en ningún día. El mismo dinero
desaparecía de la historia de la caja.

Ahora:

  · el día de la venta conserva su entrada, marcada «anulada después»;
  · la devolución sale el día en que se hace, como gasto de categoría
    «DEVOLUCIÓN POR ANULACIÓN», y el cuadre de ese día la resta;
  · la analítica NO la cuenta como gasto: la venta ya no está en lo
    facturado, y restarla dos veces haría parecer que se perdió dinero;
  · no se puede devolver más de lo que el paciente pagó.

La base se fabrica al vuelo: la venta a anular es de hace tres días y
no hay nada más ni ese día ni hoy, así que las cuentas esperadas son
solo base, venta y devolución.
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
from comun import (abrir_accion_factura, DATOS, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, poner_fecha, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
DIA_VENTA = HOY - datetime.timedelta(days=3)
LEJOS = (HOY - datetime.timedelta(days=60)).strftime("%Y-%m-%dT10:30:00-05:00")
BASE = 200000
ANULAR, PAGADO = "F2702", 160000
OTRA, PAGADO_OTRA = "F2704", 225000
DEVOLUCION = "DEVOLUCIÓN POR ANULACIÓN"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        v["fecha_venta"] = LEJOS
        if v["numero_factura"] == ANULAR:
            v["fecha_venta"] = DIA_VENTA.strftime("%Y-%m-%dT11:00:00-05:00")
    for g in db.get("gastos_caja", []):
        g["fecha_gasto"] = LEJOS
    for r in db.get("pagos_saldos", []):
        r["fecha_pago"] = LEJOS
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-anular-"))
    ruta = carpeta / "db_anular.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def pesos(texto):
    m = re.search(r"\$\s*(-?[\d.]+)", texto or "")
    return int(m.group(1).replace(".", "")) if m else None


async def cifra(pg, etiqueta):
    m = pg.locator('[data-testid="stMetric"]').filter(has_text=etiqueta)
    return pesos(await m.first.inner_text()) if await m.count() else None


async def movimientos(pg):
    """Las celdas de la tabla de movimientos. Es un canvas: el texto no
    está en la página y solo existe con la tabla a la vista."""
    tabla = pg.locator('[data-testid="stDataFrame"]').first
    if not await tabla.count():
        return ""
    await tabla.scroll_into_view_if_needed()
    await quieta(pg)
    return " | ".join(await tabla.evaluate(
        """t => [...t.querySelectorAll('[role="gridcell"]')]
               .map(c => c.getAttribute('aria-label') || c.textContent)"""))


async def buscar_para_anular(pg, numero):
    caja = pg.get_by_label("Escribe el N° de Factura a Anular:")
    await caja.fill(numero)
    await caja.press("Enter")
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await abrir_accion_factura(pg, "anular")
        await quieta(pg)

        print("== no se puede devolver más de lo que pagó ==")
        await buscar_para_anular(pg, OTRA)
        campo = pg.get_by_label("Valor que se le devuelve ($)")
        ok("propone devolver lo que pagó",
           pesos("$" + await campo.input_value()) == PAGADO_OTRA,
           repr(await campo.input_value()))
        await campo.fill(str(PAGADO_OTRA + 100000))
        await campo.press("Tab")
        await quieta(pg)
        ok("avisa si se intenta devolver de más",
           "más de lo que el paciente pagó" in await pg.inner_text("body"))
        await pg.get_by_text(re.compile("Entiendo que esta acción es")).click()
        await quieta(pg)
        ok("y el botón de anular queda apagado",
           await pg.get_by_role("button", name=re.compile("CONFIRMAR ANULACIÓN")).is_disabled())
        ok("esa factura sigue activa",
           next(v for v in datos_actuales()["ventas_facturacion"]
                if v["numero_factura"] == OTRA)["estado"] == "ACTIVA")

        print("\n== anular de verdad ==")
        await buscar_para_anular(pg, ANULAR)
        campo = pg.get_by_label("Valor que se le devuelve ($)")
        ok("propone devolver lo que pagó (160.000)",
           pesos("$" + await campo.input_value()) == PAGADO, repr(await campo.input_value()))
        metodo = await pg.get_by_label("Forma de devolución").input_value()
        ok("y por donde pagó: «Efectivo», aunque viniera en minúsculas",
           metodo == "EFECTIVO", repr(metodo))
        await pg.get_by_text(re.compile("Entiendo que esta acción es")).click()
        await quieta(pg)
        # El día de la anulación, tomado justo antes y justo después: si la
        # prueba cruza la medianoche, «hoy» ya no es el día en que arrancó.
        _dia_antes = datetime.datetime.now(BOGOTA).date()
        await pg.get_by_role("button", name=re.compile("CONFIRMAR ANULACIÓN")).click()
        await quieta(pg)
        await quieta(pg)
        _dia_despues = datetime.datetime.now(BOGOTA).date()

        db = datos_actuales()
        venta = next(v for v in db["ventas_facturacion"] if v["numero_factura"] == ANULAR)
        ok("la factura queda ANULADA", venta["estado"] == "ANULADA", repr(venta["estado"]))
        devs = [g for g in db["gastos_caja"] if g.get("categoria_gasto") == DEVOLUCION]
        ok("queda anotada UNA devolución en la caja", len(devs) == 1, str(len(devs)))
        d = devs[0] if devs else {}
        ok("por lo que pagó", int(float(d.get("monto") or 0)) == PAGADO, repr(d.get("monto")))
        ok("en efectivo", d.get("metodo_pago") == "EFECTIVO", repr(d.get("metodo_pago")))
        ok("como gasto diario, que el cuadre de hoy resta",
           d.get("tipo_gasto") == "DIARIO", repr(d.get("tipo_gasto")))
        ok("fechada hoy (el día en que se anuló)",
           d.get("fecha_gasto") and datetime.datetime.fromisoformat(
               d["fecha_gasto"]).astimezone(BOGOTA).date() in (_dia_antes, _dia_despues),
           repr(d.get("fecha_gasto")))
        ok("y con el número de factura en el concepto, para encontrarla",
           "DEVOLUCIÓN FAC #" in str(d.get("descripcion")) and "2702" in str(d.get("descripcion")),
           repr(d.get("descripcion")))

        print("\n== el cuadre de hoy ==")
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
        gaveta = await cifra(pg, "Efectivo Físico")
        ok("hoy sale la devolución: base menos 160.000",
           gaveta == BASE - PAGADO, f"dice {gaveta}")
        ok("y se ve en los movimientos", "DEVOLUCIÓN FAC" in await movimientos(pg))

        print("\n== el cuadre del día de la venta ==")
        ok("se puede ir al día de la venta",
           await poner_fecha(pg, DIA_VENTA.strftime("%d/%m/%Y"), n=0))
        await quieta(pg)
        gaveta = await cifra(pg, "Efectivo Físico")
        # La base de un día pasado sale de la de hoy: es otro fallo,
        # apartado a propósito (ver el informe). Aquí solo importa que
        # la venta anulada siga sumando su entrada.
        ok("aquel día conserva la entrada de la venta anulada",
           gaveta == BASE + PAGADO, f"dice {gaveta}; antes daba {BASE}")
        mov = await movimientos(pg)
        ok("y la marca como «anulada después»", "anulada después" in mov, mov[:200])

        print("\n== la analítica ==")
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        gasto = await cifra(pg, "Gasto de operar")
        ok("la devolución no cuenta como gasto de operar",
           gasto == 0, f"dice {gasto}; si contara, saldría {PAGADO}")
        await pg.get_by_role("tab", name=re.compile("Gastos")).first.click()
        await quieta(pg)
        ok("y dice que la deja fuera, y por qué",
           bool(re.search(r"devoluci(ón|ones) por facturas anuladas", await pg.inner_text("body"))))

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
