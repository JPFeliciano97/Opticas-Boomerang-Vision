"""
Antes de guardar, un resumen para confirmar.

La factura de laboratorio y la venta menor eran lo que más se corregía, y
casi siempre a los pocos minutos. Ahora el botón del formulario solo
prepara: muestra lo que se va a guardar y pide un «Sí».

Factura de laboratorio:
  · «Registrar factura» NO inserta: sale el resumen con lab, N°, total.
  · «Corregir» quita el resumen y deja lo escrito en el formulario.
  · Corregido el total, «Sí, registrar» inserta una sola vez, con el
    valor corregido, y el formulario queda vacío.
  · Si otra persona registró la misma factura entre el primer clic y el
    «Sí», no se duplica.

Venta menor:
  · «Registrar Venta» NO inserta: resumen con artículo, cantidad y total.
  · «Corregir» deja lo escrito (antes el form se vaciaba solo).
  · «Sí, registrar» inserta, baja el stock y vacía el formulario.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
from zoneinfo import ZoneInfo

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, base_actual, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")


def facturas_lab():
    return datos_actuales().get("facturas_laboratorio", [])


def menores():
    return [v for v in datos_actuales().get("ventas_facturacion", [])
            if str(v.get("numero_factura", "")).startswith("MEN-")]


def stock(codigo):
    return next(int(q.get("cantidad") or 0) for q in datos_actuales()["inventario"]
                if q.get("codigo") == codigo)


async def elegir(pg, etiqueta, texto):
    caja = pg.get_by_role("combobox", name=etiqueta, exact=True).locator("visible=true").first
    await caja.click()
    await pg.wait_for_timeout(600)
    await pg.get_by_role("option", name=re.compile(re.escape(texto))).first.click()
    await quieta(pg)


async def confirmacion(pg, clave):
    return pg.locator(f".st-key-{clave}")


async def factura_de_laboratorio(pg):
    print("== factura de laboratorio ==")
    await pg.get_by_role("button", name=re.compile("Pagos a Laboratorios")).first.click()
    await pg.wait_for_timeout(3000)
    await pg.get_by_role("tab", name=re.compile("Registrar factura")).click()
    await quieta(pg)

    await elegir(pg, "Laboratorio", "QARZO")
    await pg.get_by_label("N° de factura del laboratorio").fill("lb-9001")
    await pg.get_by_label("Total de la factura ($)").fill("125.000")
    antes = len(facturas_lab())
    await pg.get_by_role("button", name=re.compile("Registrar factura")).click()
    await quieta(pg)
    caja = await confirmacion(pg, "confirmar_factura_lab")
    ok("sale el resumen", await caja.count() == 1)
    txt = await caja.inner_text() if await caja.count() else ""
    ok("con laboratorio, número y total",
       "QARZO" in txt and "LB-9001" in txt and "$125.000" in txt, repr(txt))
    ok("y todavía NO se guardó", len(facturas_lab()) == antes)

    print("\n  -- corregir --")
    await caja.get_by_role("button", name=re.compile("Corregir")).click()
    await quieta(pg)
    ok("el resumen se va", await (await confirmacion(pg, "confirmar_factura_lab")).count() == 0)
    ok("y lo escrito sigue ahí",
       await pg.get_by_label("N° de factura del laboratorio").input_value() == "lb-9001"
       and await pg.get_by_label("Total de la factura ($)").input_value() == "125.000")
    ok("sin guardar nada", len(facturas_lab()) == antes)

    await pg.get_by_label("Total de la factura ($)").fill("152.000")
    await pg.get_by_role("button", name=re.compile("Registrar factura")).click()
    await quieta(pg)
    caja = await confirmacion(pg, "confirmar_factura_lab")
    ok("el resumen trae el total corregido", "$152.000" in await caja.inner_text())
    await caja.get_by_role("button", name=re.compile("Sí, registrar")).click()
    await pg.wait_for_timeout(2500)
    await quieta(pg)
    nuevas = [f for f in facturas_lab() if f.get("numero_factura_lab") == "LB-9001"]
    ok("«Sí» la guarda una vez", len(nuevas) == 1 and len(facturas_lab()) == antes + 1,
       str(len(nuevas)))
    ok("con el total corregido", nuevas and int(nuevas[0].get("total") or 0) == 152000,
       str(nuevas[:1]))
    ok("el resumen se va", await (await confirmacion(pg, "confirmar_factura_lab")).count() == 0)
    ok("y el formulario queda vacío",
       await pg.get_by_label("N° de factura del laboratorio").input_value() == ""
       and await pg.get_by_label("Total de la factura ($)").input_value() == "")

    print("\n  -- alguien la registró mientras tanto --")
    await elegir(pg, "Laboratorio", "FALCON")
    await pg.get_by_label("N° de factura del laboratorio").fill("LB-9002")
    await pg.get_by_label("Total de la factura ($)").fill("80.000")
    await pg.get_by_role("button", name=re.compile("Registrar factura")).click()
    await quieta(pg)
    # Otra sesión la registra por su cuenta, directo en la base.
    ruta = base_actual()
    db = json.loads(ruta.read_text(encoding="utf-8"))
    db["facturas_laboratorio"].append({
        "id": 99001, "laboratorio": "FALCON", "numero_factura_lab": "LB-9002",
        "fecha_factura": datetime.datetime.now(BOGOTA).date().isoformat(),
        "total": 80000, "estado": "ACTIVA"})
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    caja = await confirmacion(pg, "confirmar_factura_lab")
    await caja.get_by_role("button", name=re.compile("Sí, registrar")).click()
    await pg.wait_for_timeout(2500)
    await quieta(pg)
    ok("no se duplica",
       len([f for f in facturas_lab() if f.get("numero_factura_lab") == "LB-9002"]) == 1)


async def venta_menor(pg):
    print("\n== venta menor ==")
    await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
    await pg.wait_for_timeout(3000)
    await pg.get_by_role("tab", name=re.compile("Venta Menor")).click()
    await quieta(pg)

    await elegir(pg, "¿Sale del inventario?", "CORD-01")
    await pg.wait_for_timeout(800)
    await pg.get_by_label("Cantidad").locator("visible=true").first.fill("2")
    stock0, antes = stock("CORD-01"), len(menores())
    await pg.get_by_role("button", name=re.compile("Registrar Venta")).click()
    await quieta(pg)
    caja = await confirmacion(pg, "confirmar_venta_menor")
    ok("sale el resumen", await caja.count() == 1)
    txt = await caja.inner_text() if await caja.count() else ""
    ok("con artículo, cantidad y total", "× 2" in txt and "$12.000" in txt, repr(txt))
    ok("avisa que baja el stock", "CORD-01" in txt, repr(txt))
    ok("y todavía NO se guardó", len(menores()) == antes and stock("CORD-01") == stock0)

    print("\n  -- corregir --")
    await caja.get_by_role("button", name=re.compile("Corregir")).click()
    await quieta(pg)
    desc = pg.get_by_label("Descripción del artículo").locator("visible=true").first
    cant = pg.get_by_label("Cantidad").locator("visible=true").first
    ok("el resumen se va", await (await confirmacion(pg, "confirmar_venta_menor")).count() == 0)
    ok("lo escrito sigue ahí", (await desc.input_value()) != "" and await cant.input_value() == "2",
       repr(await desc.input_value()))

    await cant.fill("3")
    await pg.get_by_role("button", name=re.compile("Registrar Venta")).click()
    await quieta(pg)
    caja = await confirmacion(pg, "confirmar_venta_menor")
    ok("el resumen trae la cantidad corregida", "$18.000" in await caja.inner_text())
    await caja.get_by_role("button", name=re.compile("Sí, registrar")).click()
    await pg.wait_for_timeout(2500)
    await quieta(pg)
    nuevas = menores()[antes:] if len(menores()) > antes else []
    ok("«Sí» la guarda una vez", len(menores()) == antes + 1, str(len(menores()) - antes))
    ok("por el total corregido", nuevas and int(nuevas[-1].get("total") or 0) == 18000, str(nuevas[-1:]))
    ok("y baja el stock", stock("CORD-01") == stock0 - 3, f"{stock0} → {stock('CORD-01')}")
    ok("el formulario queda vacío",
       await desc.input_value() == "" and await cant.input_value() == "1",
       f"{await desc.input_value()!r} {await cant.input_value()!r}")


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await factura_de_laboratorio(pg)
        await venta_menor(pg)
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "confirmar_antes.png"))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
