"""El cuadre de un día pasado, ¿cuenta la plata que entró ESE día o
también la que se cobró después?"""
import asyncio
import re

from playwright.async_api import async_playwright




import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (quieta, app_lista, app_corriendo, carpeta_salida, exige_navegador,  # noqa: E402
                   ok, poner_fecha, terminar)

BASE = "db_caja.json"
S = str(carpeta_salida())


async def ver_dia(pg, dia):
    # Por qué no se rellena el input a secas: ver poner_fecha() en el
    # arnés. El input de verdad está escondido fuera de la pantalla.
    puesto = await poner_fecha(pg, dia)
    ok(f"se puede escribir la fecha {dia}", puesto,
       "no se encontró el campo de fecha partido en día/mes/año")
    cuerpo = await pg.inner_text("body")
    enc = re.search(r"Movimientos de Caja del Día \(([^)]+)\)", cuerpo)
    mostrado = enc.group(1) if enc else "??"
    print(f"  [la pantalla está mostrando el día {mostrado}]")
    ok(f"la pantalla cambia al dia {dia}", dia in mostrado or mostrado in dia,
       f"se pidio {dia} y muestra {mostrado}")
    mets = await pg.locator('[data-testid="stMetric"]').all_inner_texts()
    return cuerpo, [m.replace("\n", " = ") for m in mets]


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(
            executable_path=exige_navegador())
        pg = await b.new_page(viewport={"width": 1500, "height": 1300})
        err = []
        pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle")
        await app_lista(pg)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)
        # El módulo pide confirmar la base en gaveta antes de dejar ver nada.
        # La base hay que escribirla (el campo arranca vacío): la misma
        # de la base de demo, 50.000.
        conf = pg.get_by_role("button", name=re.compile("Confirmar base de hoy"))
        if await conf.count():
            campo = pg.get_by_label("Base Inicial en Gaveta ($)")
            await campo.first.fill("50000")
            await campo.first.press("Tab")
            await quieta(pg)
            await conf.first.click()
            await quieta(pg)

        # El día 20 se cobró un abono de 100.000 en efectivo; el 25, un
        # recaudo de 200.000 por banco. Cada movimiento tiene que
        # contarse en SU día y por SU medio de pago: si los dos caen el
        # mismo día, el cuadre de caja no cierra y hay que buscar a mano
        # de dónde sale la diferencia.
        for dia, cuanto, medio in (("20/11/2026", "100.000", "efectivo"),
                                   ("25/11/2026", "200.000", "banco")):
            cuerpo, mets = await ver_dia(pg, dia)
            print(f"\n=== {dia} — se esperan {cuanto} por {medio} ===")
            for m in mets:
                print("   ", m)
            filas = [l for l in cuerpo.split("\n")
                     if "CASO CUADRE" in l or "Saldo Fac" in l
                     or "F2800" in l or "2800" in l]
            for f in filas:
                print("    movimiento:", f[:110])
            cifras = " | ".join(mets)
            ok(f"el {dia} aparecen los {cuanto}",
               cuanto in cifras or cuanto in cuerpo, f"cifras: {cifras[:150]}")
            otro = "200.000" if cuanto == "100.000" else "100.000"
            ok(f"y NO se cuela el movimiento del otro día ({otro})",
               otro not in cifras, f"cifras: {cifras[:150]}")

        exc = await pg.locator('[data-testid="stException"]').all_inner_texts()
        ok("el cuadre no revienta", not exc, str(exc)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/prueba_cuadre.png", full_page=True)
        await b.close()


with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()