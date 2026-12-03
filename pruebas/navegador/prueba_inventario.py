"""Vender una montura de vitrina y luego anular la factura:
¿baja el stock y vuelve a subir, sin descuadres?"""
import asyncio
import json
import re

from playwright.async_api import async_playwright




import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
S = str(carpeta_salida())
VIGILADOS = ("KNM28", "ESTUCHE-GENERICO")


def stock():
    d = datos_actuales()
    return {x["codigo"]: x.get("cantidad") for x in d["inventario"]
            if x["codigo"] in VIGILADOS}


def movs(factura=None):
    d = datos_actuales()
    m = d.get("movimientos_inventario", [])
    if factura:
        m = [x for x in m if x.get("numero_factura") == factura]
    return m


async def esc(pg, et, v):
    i = pg.locator(f'input[aria-label="{et}"]')
    if await i.count() == 0:
        print(f"  !! falta el campo {et!r}")
        return False
    await i.first.fill(v)
    await i.first.press("Tab")
    await pg.wait_for_timeout(2300)
    return True


async def main():
    inicial = stock()
    print("=== stock al empezar ===", inicial)

    async with async_playwright() as pw:
        b = await pw.chromium.launch(
            executable_path=exige_navegador())
        pg = await b.new_page(viewport={"width": 1450, "height": 1400})
        err = []
        pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await pg.wait_for_timeout(10000)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await pg.wait_for_timeout(5000)
        await esc(pg, "🔍 Buscar Cédula del Paciente:", "1000000000")
        await pg.wait_for_timeout(3500)

        num = await pg.locator(
            'input[aria-label="N° de Factura"]').first.input_value()
        print("· factura que se va a crear:", num)
        ok("hay un numero de factura para la venta", bool(num), f"{num!r}")

        # Montura de vitrina viene por defecto; hay que elegir cuál.
        sels = pg.locator('[data-testid="stSelectbox"]')
        elegido = False
        for k in range(await sels.count()):
            if not await sels.nth(k).is_visible():
                continue
            t = await sels.nth(k).inner_text()
            if "montura" in t.lower() or "KNM28" in t:
                await sels.nth(k).click()
                await pg.wait_for_timeout(1200)
                op = pg.get_by_role("option", name=re.compile("KNM28"))
                if await op.count():
                    await op.first.click()
                    await pg.wait_for_timeout(3000)
                    elegido = True
                    break
                await pg.keyboard.press("Escape")
        ok("se puede elegir la montura KNM28 de la vitrina", elegido)

        await esc(pg, "Descripción final:", "LENTES POLY + MONTURA KNM28")
        await esc(pg, "Valor Subtotal ($)", "300000")
        await esc(pg, "Abono Inicial ($)", "300000")

        btn = pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes"))
        await btn.first.click()
        await pg.wait_for_timeout(11000)
        print("· avisos:", [a.replace("\n", " ")[:120]
                            for a in await pg.locator('[data-testid="stAlert"]').all_inner_texts()][:3])

        tras_venta = stock()
        print("\n=== tras la venta ===", tras_venta)
        print("· movimientos de esta factura:",
              [(m.get("codigo"), m.get("delta")) for m in movs(num)])
        ok("al vender se descuenta la montura del inventario",
           tras_venta.get("KNM28") == (inicial.get("KNM28") or 0) - 1,
           f"antes {inicial.get('KNM28')}, ahora {tras_venta.get('KNM28')}")
        ok("y queda apuntado el movimiento con su factura",
           any(m.get("codigo") == "KNM28" for m in movs(num)),
           f"movimientos: {[(m.get('codigo'), m.get('delta')) for m in movs(num)]}")

        # --- anular ---
        await pg.get_by_role("tab", name=re.compile("Anular")).click()
        await pg.wait_for_timeout(3000)
        # Por el nombre parcial: la etiqueta de verdad es "Ingrese el N°
        # de Factura a Anular:". Buscandola completa y mal escrita, la
        # prueba no encontraba el campo y se saltaba TODA la anulacion
        # sin que eso fallara.
        caja = pg.locator('input[aria-label*="Factura a Anular"]')
        ok("existe el campo para anular una factura", await caja.count() > 0)
        if await caja.count() == 0:
            vis = await pg.evaluate("""()=>[...document.querySelectorAll('input')]
                .filter(i=>i.offsetParent).map(i=>i.getAttribute('aria-label'))""")
            print("  !! campos visibles en Anular:", vis)
        else:
            await caja.first.fill(num)
            await pg.keyboard.press("Enter")
            await pg.wait_for_timeout(6000)
            # La casilla que hay que marcar es la del "entiendo que es
            # irreversible": el boton de confirmar no aparece hasta que
            # esta puesta. Antes se marcaba la PRIMERA casilla visible
            # de la pagina, que no siempre es esa, y entonces no habia
            # boton y la prueba se saltaba la anulacion entera.
            chk = pg.locator('[data-testid="stCheckbox"]')
            marcada = False
            for k in range(await chk.count()):
                if not await chk.nth(k).is_visible():
                    continue
                texto = await chk.nth(k).inner_text()
                if "irreversible" in texto.lower() or "anular" in texto.lower():
                    await chk.nth(k).locator("label").first.click()
                    await pg.wait_for_timeout(2500)
                    marcada = True
                    break
            ok("se puede marcar el 'entiendo que es irreversible'", marcada,
               "sin esa casilla no sale el boton de confirmar")
            bt = pg.get_by_role("button",
                                name=re.compile("CONFIRMAR ANULACIÓN|Anular"))
            bv = [k for k in range(await bt.count()) if await bt.nth(k).is_visible()]
            print("· botones de anular:", [await bt.nth(k).inner_text() for k in bv])
            ok("y el boton para confirmar la anulacion", bool(bv))
            if bv:
                await bt.nth(bv[-1]).click()
                await pg.wait_for_timeout(9000)
            print("· avisos:", [a.replace("\n", " ")[:130]
                                for a in await pg.locator('[data-testid="stAlert"]').all_inner_texts()][:3])

        exc = await pg.locator('[data-testid="stException"]').all_inner_texts()
        ok("nada de esto revienta", not exc, str(exc)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/prueba_inventario.png", full_page=True)
        await b.close()

    final = stock()
    print("\n=== tras anular ===", final)
    print("· TODOS los movimientos de la factura:",
          [(m.get("codigo"), m.get("delta"), str(m.get("motivo"))[:30])
           for m in movs(num)])
    # Lo importante de anular: la montura vuelve a la vitrina. Si no
    # vuelve, el inventario miente y alguien la busca y no la encuentra.
    ok("al anular la factura la montura vuelve al inventario",
       final.get("KNM28") == inicial.get("KNM28"),
       f"empezo en {inicial.get('KNM28')} y acabo en {final.get('KNM28')}")
    ok("y queda el rastro de la devolucion",
       len(movs(num)) >= 2,
       f"{len(movs(num))} movimientos: "
       f"{[(m.get('codigo'), m.get('delta')) for m in movs(num)]}")


with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()