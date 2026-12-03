"""¿Un segundo clic en Guardar vuelve a crear el mismo gasto?"""
import asyncio, json, re
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
S = str(carpeta_salida())

def guardados():
    d = datos_actuales()
    return [g for g in d["gastos_caja"] if "PRUEBA DOBLE" in str(g.get("descripcion","")).upper()]

async def desplegable(pg, etiqueta, texto):
    sels = pg.locator('[data-testid="stSelectbox"]')
    for k in range(await sels.count()):
        if await sels.nth(k).is_visible() and etiqueta in (await sels.nth(k).inner_text()):
            await sels.nth(k).click(); await pg.wait_for_timeout(1200)
            await pg.keyboard.type(texto, delay=55); await pg.wait_for_timeout(1300)
            await pg.keyboard.press("Enter"); await pg.wait_for_timeout(3200)
            return True
    return False

async def llenar(pg):
    await desplegable(pg, "Concepto / Descripción del Gasto", "PRUEBA DOBLE")
    i = pg.locator('input[aria-label="Valor ($)"]')
    await i.first.fill("25000"); await i.first.press("Tab"); await pg.wait_for_timeout(2300)
    await desplegable(pg, "Categoría del gasto", "TRANSPORTE")

async def main():
    print("gastos de prueba al empezar:", len(guardados()))
    async with async_playwright() as pw:
        b = await pw.chromium.launch(executable_path=exige_navegador())
        pg = await b.new_page(viewport={"width":1500,"height":1500})
        err=[]; pg.on("pageerror", lambda x: err.append(str(x)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(11000)
        await pg.get_by_role("button", name=re.compile("Cuadre de Caja")).first.click(); await pg.wait_for_timeout(6000)
        c = pg.get_by_role("button", name=re.compile("Confirmar y Continuar"))
        if await c.count(): await c.first.click(); await pg.wait_for_timeout(8000)
        await pg.get_by_role("tab", name=re.compile("Registrar Gasto")).click(); await pg.wait_for_timeout(5000)

        await llenar(pg)
        print("\n>>> PRIMER clic en Guardar")
        await pg.get_by_role("button", name=re.compile("Guardar Gasto de Caja")).first.click()
        await pg.wait_for_timeout(7000)
        print("    avisos:", [a.replace("\n", " ")[:80] for a in
                              await pg.locator('[data-testid="stAlert"]').all_inner_texts()][:2])
        ok("el primer clic guarda el gasto", len(guardados()) == 1,
           f"guardados: {len(guardados())}")

        await llenar(pg)
        print("\n>>> SEGUNDO clic, el repetido")
        await pg.get_by_role("button", name=re.compile("Guardar Gasto de Caja")).first.click()
        await pg.wait_for_timeout(7000)
        cuerpo = await pg.inner_text("body")
        av = [l.strip() for l in cuerpo.split("\n") if "ya se registró" in l]
        print("    aviso:", av[0][:140] if av else "(no salió)")
        ok("el clic repetido NO guarda un segundo gasto", len(guardados()) == 1,
           f"guardados: {len(guardados())} -- se duplico el gasto")
        ok("y avisa de que ese gasto ya se registro", bool(av),
           "no salio el aviso: nadie se enteraria del duplicado")
        t = pg.get_by_role("button"); ops=[]
        for k in range(await t.count()):
            if await t.nth(k).is_visible():
                x = (await t.nth(k).inner_text()).strip()
                if "doble clic" in x or "dos gastos" in x: ops.append(x)
        print("    opciones:", ops)

        if ops:
            print("\n>>> pulso «Sí, son dos gastos distintos»")
            await pg.get_by_role("button", name=re.compile("dos gastos distintos")).first.click()
            await pg.wait_for_timeout(7000)
            ok("al confirmar que son dos, SI se guarda el segundo",
               len(guardados()) == 2, f"guardados: {len(guardados())}")
        exc = await pg.locator('[data-testid="stException"]').all_inner_texts()
        ok("nada de esto revienta", not exc, str(exc)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        await b.close()

with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()