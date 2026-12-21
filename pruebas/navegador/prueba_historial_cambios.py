"""
Cada corrección deja qué había antes.

Antes, una corrección dejaba quién y cuándo, pero no el valor anterior:
si alguien cambiaba un gasto de 900.000 a 90.000, los 900.000
desaparecían sin rastro. Ahora queda en historial_cambios.

Se corrigen un gasto y un cobro desde la app y se ABRE LA BASE:

  · el gasto: una fila «monto 900000 -> 90000», con quién y cuándo;
  · el cobro: su fila, y también las de su factura (abono y saldo),
    que se movieron con él;
  · el sello de auditoría (modificado_por/fecha) no se anota: no es un
    dato, cambia siempre.

Y en Configuración -> Respaldo, «Qué se cambió» los enseña.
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
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
ENEL, FAC, COBRO = 802, "5423", 700


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for i, g in enumerate(db["gastos_caja"]):
        g["fecha_gasto"] = (HOY - datetime.timedelta(days=1 + i % 3)).strftime(
            "%Y-%m-%dT10:30:00-05:00")
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] == FAC:
            v.update(total=500000, abono=300000, saldo=200000, estado="ACTIVA")
    db["pagos_saldos"] = [{
        "id_pago": COBRO, "numero_factura": FAC, "paciente_documento": "1000000009",
        "monto_pagado": 100000, "metodo_pago": "EFECTIVO",
        "fecha_pago": HOY.strftime("%Y-%m-%dT00:30:00-05:00"),
        "recargo_pct": None, "recargo_valor": 0, "recibido_por": "Rosa (Asesora)",
        "estado": "ACTIVO", "modificado_por": None, "modificado_fecha": None}]
    db["historial_cambios"] = []
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-historial-"))
    ruta = carpeta / "db_historial.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def historial():
    return datos_actuales().get("historial_cambios", [])


def fila(tabla, registro, campo):
    return next((h for h in historial() if h["tabla"] == tabla
                 and str(h["registro"]) == str(registro) and h["campo"] == campo), None)


async def escribir(pg, clave, texto):
    caja = pg.locator(f".st-key-{clave} input").first
    await caja.fill(texto)
    await caja.press("Tab")
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== corregir un gasto ==")
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
        if await base.count():
            await base.first.fill("200000")
            await base.first.press("Tab")  # el número se confirma al salir del campo
            await quieta(pg)  # y entonces el botón se enciende
            await pg.get_by_role("button", name=re.compile("Confirmar base de hoy")).first.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)
        await pg.locator(f".st-key-editar_gasto_{ENEL} button").click()
        await quieta(pg)
        await escribir(pg, f"eg_monto_{ENEL}", "90000")
        await pg.locator(f".st-key-eg_guardar_{ENEL} button").click()
        await quieta(pg)
        await quieta(pg)
        f = fila("gastos_caja", ENEL, "monto")
        ok("queda el valor de antes y el de después",
           f and (f["antes"], f["despues"]) == ("900000", "90000"), str(f))
        ok("con quién lo cambió", f and f.get("quien") == "Dr. Mateo F.", str(f))
        ok("y cuándo", f and str(f.get("cuando", "")).startswith(HOY.isoformat()), str(f))
        ok("el sello de auditoría no se anota",
           not any(h["campo"].startswith("modificado_") for h in historial()))
        ok("solo se anota lo que cambió (un campo, una fila)",
           len([h for h in historial() if h["tabla"] == "gastos_caja"]) == 1,
           str([h["campo"] for h in historial() if h["tabla"] == "gastos_caja"]))

        print("\n== corregir un cobro ==")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await abrir_accion_factura(pg, "cobrar")
        await quieta(pg)
        await pg.locator(f".st-key-cobro_editar_{COBRO} button").click()
        await quieta(pg)
        await escribir(pg, f"ec_monto_{COBRO}", "10000")
        await pg.locator(f".st-key-ec_guardar_{COBRO} button").click()
        await quieta(pg)
        await quieta(pg)
        f = fila("pagos_saldos", COBRO, "monto_pagado")
        ok("el cobro deja su fila", f and (f["antes"], f["despues"]) == ("100000", "10000"), str(f))
        fa, fs = fila("ventas_facturacion", FAC, "abono"), fila("ventas_facturacion", FAC, "saldo")
        ok("y su factura, que se movió con él (abono)",
           fa and (fa["antes"], fa["despues"]) == ("300000", "210000"), str(fa))
        ok("(saldo)", fs and (fs["antes"], fs["despues"]) == ("200000", "290000"), str(fs))

        print("\n== se ve en Configuración ==")
        await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Respaldo")).click()
        await quieta(pg)
        ok("está la sección «Qué se cambió»", "Qué se cambió" in await pg.inner_text("body"))
        # La primera tabla de la página está en otra pestaña de Analítica,
        # escondida: hay que coger la que se ve.
        tabla = pg.locator('[data-testid="stDataFrame"]').locator("visible=true").first
        texto = ""
        if await tabla.count():
            await tabla.scroll_into_view_if_needed()
            await quieta(pg)
            texto = " | ".join(await tabla.evaluate(
                """t => [...t.querySelectorAll('[role="gridcell"]')]
                       .map(c => c.getAttribute('aria-label') || c.textContent)"""))
        ok("enseña el gasto corregido, con su valor de antes",
           "Gasto de caja" in texto and "900000" in texto, texto[:200])
        ok("y el cobro", "Cobro de saldo" in texto, texto[:200])

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
