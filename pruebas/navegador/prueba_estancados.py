"""Control de Trabajos avisa de los trabajos parados, por paso.

  · Cuenta solo los registrados en la app, no los de la migración.
  · Dice en qué paso está cada uno y qué hacer (sin enviar, en el
    laboratorio, sin recoger), con sus números de factura.
  · «⏳ Parados» en el filtro de entrega deja solo esos.
"""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from nucleo.formato import dias_abierto  # noqa: E402
from nucleo.trabajos import trabajo_parado  # noqa: E402
from comun import (app_lista, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_estancados.json"
CHROME = exige_navegador()
S = str(carpeta_salida())

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1250})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await app_lista(pg)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        # Lo esperado se saca de la misma base con la misma regla: los
        # días cuentan desde la venta y la fecha de hoy cambia.
        filas = datos_actuales()["ventas_facturacion"]
        parados = [f for f in filas if trabajo_parado(f, dias_abierto(f))]
        migrados_viejos = [f for f in filas if str(f.get("origen")).upper() == "LEGADO"
                           and (dias_abierto(f) or 0) > 60]
        print(f"  esperados: {len(parados)} parados, {len(migrados_viejos)} migrados sin cerrar")
        m = re.search(r"⏳\s*(\d+)\s*trabajos? parados?", cuerpo)
        ok("sale el aviso de trabajos parados", bool(m), cuerpo[:200].replace("\n", " "))
        if m:
            ok(f"cuenta los {len(parados)} de la app, ninguno migrado",
               int(m.group(1)) == len(parados), f"dice {m.group(1)}")
        ok("en una línea, cuántos en cada paso", bool(re.search(
            r"trabajos? parados?\s*·\s*\d+ sin enviar\s*·\s*\d+ en el laboratorio\s*·\s*\d+ sin recoger", cuerpo)),
           cuerpo[:300].replace("\n", " "))
        # El detalle, al abrirlo.
        await pg.get_by_text(re.compile(r"trabajos? parados?")).first.click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        ok("separa los que no se enviaron", "sin enviar al laboratorio" in cuerpo)
        ok("los que siguen en el laboratorio", "pregunta cómo van" in cuerpo)
        ok("y los que no recogen", "llama al cliente" in cuerpo)
        ok("con sus números de factura", "#F2704" in cuerpo or "#2704" in cuerpo,
           "F2704 lleva semanas sin enviarse")
        ok("dice aparte cuántos migrados hay sin cerrar",
           "registro antiguo" in cuerpo and bool(migrados_viejos),
           "no se esconden: se dicen, pero no como tarea pendiente")
        ok("y aclara que no son algo por hacer", "no son algo por hacer" in cuerpo)

        sellos = len(re.findall(r"⏳ \d+ DÍAS · ", cuerpo))
        print(f"  sellos ⏳ en la página: {sellos}")
        ok("los sellos de las tarjetas no pasan de los parados",
           0 < sellos <= len(parados), f"{sellos} sellos para {len(parados)} parados")

        await pg.get_by_role("combobox", name="Filtrar por entrega:").click()
        await pg.get_by_role("option", name=re.compile("Parados")).click()
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        tarjetas = len(re.findall(r"⏳ \d+ DÍAS · ", cuerpo))
        ok("«⏳ Parados» deja solo esos", tarjetas == min(len(parados), 15)
           and "SIN ENVIAR" in cuerpo, f"{tarjetas} tarjetas con sello")
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/estancados.png", full_page=True)
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()