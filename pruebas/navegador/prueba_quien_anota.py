"""
Quién hizo cada venta y quién anotó cada gasto.

La app la usan seis personas. Los cobros ya guardaban quién los recibió,
pero las ventas y los gastos no: si la caja no cuadraba, no había a quién
preguntar.

  · Una venta (aquí, una venta menor) guarda quién la registró.
  · Un gasto guarda quién lo anotó.
  · Los movimientos de Caja dicen «Quién» en cada fila; lo de antes, «—».
  · Buscar Factura dice quién la registró.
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
    # Las columnas nuevas (fase 43) existen, vacías en lo de antes.
    for v in db.get("ventas_facturacion", []):
        v.setdefault("vendido_por", None)
    for g in db.get("gastos_caja", []):
        g.setdefault("registrado_por", None)
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-quien-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def menores():
    return [v for v in datos_actuales().get("ventas_facturacion", [])
            if str(v.get("numero_factura", "")).startswith("MEN-")]


async def elegir(pg, etiqueta, texto):
    caja = pg.get_by_role("combobox", name=etiqueta, exact=True).locator("visible=true").first
    await caja.click()
    await pg.wait_for_timeout(600)
    await pg.get_by_role("option", name=re.compile(re.escape(texto))).first.click()
    await quieta(pg)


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


async def tablas_visibles(pg):
    return await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
        .filter(g => g.getBoundingClientRect().height > 10)
        .flatMap(g => Array.from(g.querySelectorAll('[role="gridcell"],[role="columnheader"],[data-testid="glide-cell"]')))
        .map(x => x.getAttribute('aria-label') || x.innerText).join(' | ')""")


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        usuario = (await pg.locator('[data-testid="stSidebar"]').inner_text()).split("Sesión activa:")[1].split("\n")[0].strip()
        print(f"  (usuario: {usuario})")

        lateral = pg.locator('[data-testid="stSidebar"]')
        _m0 = re.search(r"Hoy: (\d+) venta", await lateral.inner_text())
        ok("el menú dice cuántas ventas van hoy", bool(_m0), (await lateral.inner_text())[:200])
        print("== una venta menor ==")
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Venta Menor")).click()
        await quieta(pg)
        await elegir(pg, "¿Sale del inventario?", "CORD-01")
        await pg.wait_for_timeout(800)
        antes = len(menores())
        await pg.get_by_role("button", name=re.compile("Registrar Venta")).click()
        await quieta(pg)
        await pg.locator(".st-key-confirmar_venta_menor").get_by_role(
            "button", name=re.compile("Sí, registrar")).click()
        await quieta(pg)
        await quieta(pg)
        nuevas = menores()[antes:]
        ok("la lista de ventas menores de hoy dice quién la registró",
           f"✍️ {usuario}" in await pg.inner_text("body"))
        ok("se guarda con quién la registró", len(nuevas) == 1 and nuevas[0].get("vendido_por") == usuario,
           str([v.get("vendido_por") for v in nuevas]))

        if nuevas:
            await pg.get_by_role("tab", name=re.compile("Buscar Factura")).click()
            await quieta(pg)
            caja_bf = pg.locator(".st-key-bf_q input")
            await caja_bf.fill(nuevas[0]["numero_factura"])
            await caja_bf.press("Enter")
            await quieta(pg)
            tarjeta = pg.locator(f'.st-key-bf_card_{nuevas[0]["numero_factura"]}')
            ok("Buscar Factura dice quién la registró",
               await tarjeta.count() == 1 and f"La registró: {usuario}" in await tarjeta.inner_text(),
               (await tarjeta.inner_text())[:200] if await tarjeta.count() else "sin tarjeta")

        _m1 = re.search(r"Hoy: (\d+) venta", await lateral.inner_text())
        ok("y al registrar una, suma una más",
           _m0 and _m1 and int(_m1[1]) == int(_m0[1]) + 1, f"{_m0 and _m0[0]} → {_m1 and _m1[0]}")

        print("\n== un gasto ==")
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        antes_g = len(datos_actuales()["gastos_caja"])
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click()
        await quieta(pg)
        await desplegable(pg, "Concepto / Descripción del Gasto", "PARQUEADERO QUIEN")
        valor = pg.locator('input[aria-label="Valor ($)"]').first
        await valor.fill("4000")
        await valor.press("Tab")
        await quieta(pg)
        await desplegable(pg, "Categoría del gasto", "TRANSPORTE")
        await pg.get_by_role("button", name=re.compile("Guardar Gasto de Caja")).click()
        await quieta(pg)
        await quieta(pg)
        g_nuevos = datos_actuales()["gastos_caja"][antes_g:]
        ok("se guarda con quién lo anotó", len(g_nuevos) == 1 and g_nuevos[0].get("registrado_por") == usuario,
           str([g.get("registrado_por") for g in g_nuevos]))

        ok("y la lista para corregir gastos dice quién lo anotó",
           f"PARQUEADERO QUIEN" in await pg.inner_text("body")
           and f"✍️ {usuario}" in await pg.inner_text("body"))

        print("\n== los movimientos de Caja ==")
        await pg.get_by_role("tab", name=re.compile("Resumen")).click()
        await quieta(pg)
        movs = await tablas_visibles(pg)
        ok("tienen la columna «Quién»", "Quién" in movs, movs[:200])
        ok("y dicen quién anotó la venta y el gasto", movs.count(usuario) >= 2, movs[:400])

        print("\n== Analítica ==")
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Ventas")).first.click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        ok("dice quién registró las ventas del mes", "Quién registró las ventas del mes" in cuerpo
           and usuario in await tablas_visibles(pg), (await tablas_visibles(pg))[:300])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
