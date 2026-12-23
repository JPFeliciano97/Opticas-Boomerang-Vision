"""
«🔍 Buscar Factura»: se busca una vez y cada acción lleva a su pestaña
con la factura ya cargada.

  · Por número sale la factura con sus acciones: con saldo, «Cobrar
    saldo»; pagada, sin él.
  · Por nombre salen todas las de esa persona.
  · Una anulada sale marcada y sin acciones.
  · Al cobrar un trabajo sin laboratorio anotado, pide elegir a cuál se
    envió (todos pasan por uno) antes de registrar el pago.
  · Cobrar → abre «Recaudar Saldo» con esa factura y su saldo. Si el
    lente no tiene el control de calidad aprobado, lo avisa pero no frena
    la entrega: queda pendiente en Dirección Científica.
  · Editar → abre «Editar Reciente» con el formulario de esa factura.
  · Reimprimir → abre «Reimprimir» con esa factura.
  · Anular → abre «Anular» con el número puesto.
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
from comun import (DATOS, app_corriendo, datos_actuales, entrar, exige_navegador,  # noqa: E402
                   ok, quieta, terminar)

BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
CON_SALDO, PAGADA, ANULADA = "5430", "5431", "5432"
SIN_LAB = "5433"   # con saldo y sin laboratorio anotado (nombre inventado)


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    molde = next(v for v in db["ventas_facturacion"]
                 if v.get("origen") == "ACTUAL" and not str(v["numero_factura"]).startswith("MEN-"))
    for i, (num, abono, estado) in enumerate([(CON_SALDO, 200000, "ACTIVA"),
                                              (PAGADA, 500000, "ACTIVA"),
                                              (ANULADA, 100000, "ANULADA")]):
        db["ventas_facturacion"].append(dict(
            molde, numero_factura=num, titular_nombre="RAMIRO QUINTERO",
            titular_doc="1099887766", paciente_documento="1099887766", titular_tel="3157778899",
            total=500000, abono=abono, saldo=500000 - abono, estado=estado,
            laboratorio="FALCON", estado_lab="Recibido en Óptica",
            fecha_venta=(HOY - datetime.timedelta(days=3 + i)).strftime("%Y-%m-%dT10:00:00-05:00")))
    db["ventas_facturacion"].append(dict(
        molde, numero_factura=SIN_LAB, titular_nombre="LUCIA ARANGO", titular_doc="1088776655",
        paciente_documento="1088776655", total=400000, abono=100000, saldo=300000, estado="ACTIVA",
        laboratorio=None, estado_lab="Pendiente de enviar", tipo_venta="GAFAS",
        fecha_venta=(HOY - datetime.timedelta(days=2)).strftime("%Y-%m-%dT10:00:00-05:00")))
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-buscar-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def panel_visible(pg):
    """Cuál de las cuatro pantallas de acción se ve bajo la búsqueda."""
    vistos = []
    for a in ("cobrar", "editar", "reimprimir", "anular"):
        if await pg.locator(f".st-key-bf_panel_{a}").is_visible():
            vistos.append(a)
    return vistos


async def pestana_abierta(pg):
    t = pg.locator('[role="tab"][aria-selected="true"]').first
    return (await t.inner_text()).strip() if await t.count() else ""


async def buscar(pg, texto):
    await pg.get_by_role("tab", name=re.compile("Buscar Factura")).click()
    await quieta(pg)
    # Con una acción abierta el buscador se esconde: se vuelve a él.
    if await pg.locator(".st-key-bf_cerrar button").count():
        await pg.locator(".st-key-bf_cerrar button").click()
        await quieta(pg)
    caja = pg.get_by_label("N° de factura, cédula o nombre", exact=True)
    await caja.fill(texto)
    await caja.press("Enter")
    await quieta(pg)
    await pg.wait_for_timeout(800)


async def accion(pg, acc, num):
    await pg.locator(f".st-key-bf_{acc}_{num} button").click()
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)

        print("== buscar ==")
        await buscar(pg, "QUINTERO")
        ok("por nombre salen las tres",
           all([await pg.locator(f".st-key-bf_card_{n}").count() == 1
                for n in (CON_SALDO, PAGADA, ANULADA)]))
        ok("la de saldo tiene «Cobrar saldo»", await pg.locator(f".st-key-bf_cobrar_{CON_SALDO}").count() == 1)
        ok("la pagada no", await pg.locator(f".st-key-bf_cobrar_{PAGADA}").count() == 0)
        tarjeta = await pg.locator(f".st-key-bf_card_{ANULADA}").inner_text()
        ok("la anulada sale marcada y sin acciones",
           "ANULADA" in tarjeta and await pg.locator(f".st-key-bf_anular_{ANULADA}").count() == 0, tarjeta)

        await buscar(pg, "315 777 8899")
        ok("por el celular (con espacios) también salen",
           all([await pg.locator(f".st-key-bf_card_{n}").count() == 1
                for n in (CON_SALDO, PAGADA, ANULADA)]))

        print("\n== cada acción lleva a su pestaña ==")
        await buscar(pg, CON_SALDO)
        _tarjeta = pg.locator(f".st-key-bf_card_{CON_SALDO}")
        ok("el resultado dice cómo va el trabajo",
           "📦 Recibido en Óptica · FALCON" in await _tarjeta.inner_text(),
           (await _tarjeta.inner_text())[:300])
        await accion(pg, "cobrar", CON_SALDO)
        ok("Cobrar abre debajo «Recaudar Saldo», y solo esa", await panel_visible(pg) == ["cobrar"], str(await panel_visible(pg)))
        ok("con la factura y su saldo",
           await pg.get_by_label("Escribe el N° de Factura o Cédula a buscar:", exact=True).input_value() == CON_SALDO
           and "$300.000" in await pg.inner_text("body"))
        cuerpo = await pg.inner_text("body")
        ok("sin el control de calidad, lo avisa sin frenar la entrega",
           "aún no tiene el control de calidad aprobado" in cuerpo, cuerpo[-1500:])
        caja = pg.get_by_label("Monto a Abonar/Liquidar ($)", exact=True)
        await caja.fill("100000")
        await caja.press("Tab")
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Registrar Pago y Actualizar Estado")).click()
        await quieta(pg)
        _v = next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == CON_SALDO)
        ok("se cobra y se entrega, como siempre",
           _v.get("estado_lab") == "Entregado" and int(float(_v.get("saldo"))) == 200000
           and [x for x in datos_actuales().get("pagos_saldos", []) if x.get("numero_factura") == CON_SALDO],
           str((_v.get("estado_lab"), _v.get("saldo"))))
        ok("y la entrega queda en el historial, con su hora", any(
            h.get("registro") == CON_SALDO and h.get("campo") == "estado_lab" and h.get("despues") == "Entregado"
            and h.get("cuando") for h in datos_actuales().get("historial_cambios", [])))
        # El comprobante: la factura reimpresa, con el abono y el saldo de ahora.
        recien = pg.locator(".st-key-cobro_recien")
        ok("tras cobrar, lo dice y ofrece reimprimir la factura con el pago",
           await recien.count() == 1 and "Le quedan $200.000" in await recien.inner_text(),
           (await recien.inner_text())[:200] if await recien.count() else "sin aviso")
        import urllib.parse as _up
        _rec = recien.locator(f".st-key-wa_recibo_{CON_SALDO} a.wa")
        _msg = _up.unquote(await _rec.get_attribute("href") or "") if await _rec.count() else ""
        ok("y mandarle el recibo por WhatsApp",
           _msg.startswith("https://wa.me/573157778899") and "¡Hola Ramiro!" in _msg
           and "Recibimos tu pago de $100.000 a la factura N° 5430" in _msg
           and "Te queda un saldo de $200.000" in _msg, _msg)
        if await _rec.count():
            await _rec.click()
            await pg.wait_for_timeout(1500)
            await quieta(pg)
        ok("que queda anotado (sale en su ficha)", any(
            c.get("motivo") == f"RECIBO:{CON_SALDO}" and c.get("paciente_documento") == "1099887766"
            for c in datos_actuales().get("contactos_crm", [])),
           str(datos_actuales().get("contactos_crm", [])[-2:]))
        if await recien.count():
            await pg.get_by_role("button", name=re.compile("Reimprimir con el pago")).click()
            await quieta(pg)
            ok("y abre Reimprimir con esa factura ya cargada",
               await panel_visible(pg) == ["reimprimir"]
               and await pg.locator(".st-key-reimp_search input").input_value() == CON_SALDO,
               f"{await panel_visible(pg)} · {await pg.locator('.st-key-reimp_search input').input_value()}")

        print("\n== al cobrar, un trabajo sin laboratorio pide elegirlo ==")
        await buscar(pg, SIN_LAB)
        await accion(pg, "cobrar", SIN_LAB)
        lab_rec = pg.locator(f".st-key-lab_rec_{SIN_LAB}")
        ok("pregunta a qué laboratorio se envió", await lab_rec.count() == 1
           and "¿A qué laboratorio se envió este trabajo?" in await pg.inner_text("body"))
        caja = pg.get_by_label("Monto a Abonar/Liquidar ($)", exact=True)
        await caja.fill("300000")
        await caja.press("Tab")
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Registrar Pago y Actualizar Estado")).click()
        await quieta(pg)
        _v = next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == SIN_LAB)
        ok("sin elegirlo no se registra nada", "Elige a qué laboratorio se envió" in await pg.inner_text("body")
           and int(float(_v.get("saldo"))) == 300000 and _v.get("estado_lab") == "Pendiente de enviar",
           str((_v.get("estado_lab"), _v.get("saldo"))))
        await lab_rec.get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="FALCON", exact=True).click()
        await quieta(pg)
        ok("elegido, avisa que falta el control (sin frenar)",
           "aún no tiene el control de calidad aprobado" in await pg.inner_text("body"))
        await pg.get_by_role("button", name=re.compile("Registrar Pago y Actualizar Estado")).click()
        await quieta(pg)
        _v = next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == SIN_LAB)
        ok("se cobra, se entrega y queda el laboratorio", _v.get("laboratorio") == "FALCON"
           and _v.get("estado_lab") == "Entregado" and int(float(_v.get("saldo"))) == 0,
           str((_v.get("laboratorio"), _v.get("estado_lab"), _v.get("saldo"))))
        ok("con su rastro en el historial", any(
            h.get("registro") == SIN_LAB and h.get("campo") == "laboratorio" and h.get("despues") == "FALCON"
            for h in datos_actuales().get("historial_cambios", [])))

        await buscar(pg, CON_SALDO)
        await accion(pg, "editar", CON_SALDO)
        ok("Editar abre debajo «Editar Reciente», y solo esa", await panel_visible(pg) == ["editar"], str(await panel_visible(pg)))
        ok("con el formulario de esa factura",
           f"Editando Factura N° {CON_SALDO}" in await pg.inner_text("body"))

        await buscar(pg, CON_SALDO)
        await accion(pg, "reimprimir", CON_SALDO)
        ok("Reimprimir abre debajo «Reimprimir», y solo esa", await panel_visible(pg) == ["reimprimir"], str(await panel_visible(pg)))
        ok("con esa factura", await pg.get_by_label("N° de Factura o Cédula del paciente:", exact=True).input_value() == CON_SALDO)

        await buscar(pg, CON_SALDO)
        await accion(pg, "anular", CON_SALDO)
        ok("Anular abre debajo «Anular», y solo esa", await panel_visible(pg) == ["anular"], str(await panel_visible(pg)))
        ok("con el número puesto",
           await pg.get_by_label("Escribe el N° de Factura a Anular:", exact=True).input_value() == CON_SALDO)

        print("\n== tres pestañas, y los atajos ==")
        t_fac = [(await x.inner_text()).strip() for x in await pg.get_by_role("tab").all()]
        ok("Facturación tiene tres pestañas", len(t_fac) == 3 and "Buscar" in t_fac[1], str(t_fac))
        buscador = pg.locator(".st-key-bf_buscador")
        ok("con una acción abierta, el buscador se esconde", not await buscador.is_visible())
        await pg.locator(".st-key-bf_cerrar button").click()
        await quieta(pg)
        ok("«Buscar otra factura» esconde la acción y vuelve al buscador",
           await panel_visible(pg) == [] and await buscador.is_visible())
        ok("con lo que se había escrito",
           await pg.get_by_label("N° de factura, cédula o nombre", exact=True).input_value() == CON_SALDO)
        await pg.locator(".st-key-bf_ir_cobrar button").click()
        await quieta(pg)
        ok("el atajo «Recaudar Saldo» la abre sin buscar",
           await panel_visible(pg) == ["cobrar"] and "Corregir cobros recientes" in await pg.inner_text("body"))
        await pg.locator(".st-key-bf_ir_cobrar button").click()
        await quieta(pg)
        ok("tocar otra vez el atajo abierto vuelve al buscador",
           await panel_visible(pg) == [] and await buscador.is_visible())

        print("\n== el control que faltó queda pendiente ==")
        await pg.get_by_role("button", name=re.compile("Dirección Científica")).first.click()
        await quieta(pg)
        # Lo escrito en la venta nueva pide confirmar al salir.
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.first.click()
            await quieta(pg)
        t = await pg.inner_text("body")
        _linea_cc = next((l for l in t.splitlines() if "sin el control de calidad aprobado" in l), "")
        ok("el Tablero de Dirección Científica lo pide (también el que se cobró sin laboratorio)",
           "2 trabajos entregados" in _linea_cc and f"#{CON_SALDO}" in _linea_cc and f"#{SIN_LAB}" in _linea_cc,
           _linea_cc or t[:1200])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
