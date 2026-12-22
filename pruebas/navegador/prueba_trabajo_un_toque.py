"""
Avanzar un trabajo de laboratorio de un toque, y una tanda de una vez.

Cambiar de estado pedía desplegable + elegir + guardar, tarjeta por
tarjeta: con hasta tres cambios por trabajo, era lo que más pulsaciones
se llevaba de la app. Ahora:

  · cada tarjeta tiene un botón con el paso siguiente, que dice lo que
    va a pasar ("→ Enviar a CERLENS", "→ Entregar sin cobrar el saldo");
  · no se puede enviar un trabajo que no tiene laboratorio;
  · la tanda que llega junta de un laboratorio se marca de una vez,
    quitando de la lista los que no llegaron;
  · cada cambio queda en el historial con su hora (para saber cuánto
    tarda cada laboratorio).

Se ABRE LA BASE para comprobar qué quedó escrito.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
LABS = {"F2700": "CERLENS", "F2701": "CERLENS", "F2705": "CERLENS",
        "F2709": "VISIONLAB", "F2702": "CERLENS", "F2706": "CERLENS"}


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] in LABS:
            v["laboratorio"] = LABS[v["numero_factura"]]
    db["historial_cambios"] = []
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-trabajos-"))
    ruta = carpeta / "db_trabajos.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def estado(num):
    return next(v for v in datos_actuales()["ventas_facturacion"]
                if v["numero_factura"] == num).get("estado_lab")


async def buscar(pg, num):
    caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
    await caja.fill(num)
    await caja.press("Enter")
    await quieta(pg)


async def boton(pg, num):
    # .first: apagado lleva además el icono de ayuda, que también es un botón.
    return pg.locator(f".st-key-avanzar_{num} button").first


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await quieta(pg)

        print("== el botón dice lo que va a pasar ==")
        for num, texto in (("F2700", "→ Enviar a CERLENS"),
                           ("F2706", "→ Entregar"),
                           ("F2702", "→ Entregar sin cobrar el saldo")):
            await buscar(pg, num)
            b = await boton(pg, num)
            ok(f"#{num}: «{texto}»", await b.count() == 1
               and (await b.inner_text()).strip() == texto,
               repr((await b.inner_text()).strip()) if await b.count() else "no hay botón")
        await buscar(pg, "F2703")
        ok("un trabajo entregado no tiene botón", await (await boton(pg, "F2703")).count() == 0)

        print("\n== sin laboratorio no se envía ==")
        await buscar(pg, "F2704")
        b = await boton(pg, "F2704")
        ok("el botón está apagado", await b.is_disabled())
        ok("y dice por qué", "Elige primero a qué laboratorio va" in await pg.inner_text("body"))

        print("\n== el laboratorio se elige en la misma tarjeta ==")
        # El desplegable va encima del botón, y elegirlo basta: antes había
        # que guardar el laboratorio y volver a buscar el botón.
        await pg.locator(".st-key-lab_F2704 input").first.click()
        await pg.get_by_role("option", name="ZEISS", exact=True).first.click()
        await quieta(pg)
        b = await boton(pg, "F2704")
        ok("al elegirlo, el botón se enciende", not await b.is_disabled())
        ok("y dice a dónde va", (await b.inner_text()).strip() == "→ Enviar a ZEISS",
           repr((await b.inner_text()).strip()))
        await b.click()
        await quieta(pg)
        await quieta(pg)
        _f = next(v for v in datos_actuales()["ventas_facturacion"] if v["numero_factura"] == "F2704")
        ok("el toque lo envía y guarda el laboratorio",
           (_f.get("estado_lab"), _f.get("laboratorio")) == ("En Laboratorio", "ZEISS"),
           repr((_f.get("estado_lab"), _f.get("laboratorio"))))

        print("\n== un toque ==")
        await buscar(pg, "F2700")
        await (await boton(pg, "F2700")).click()
        await quieta(pg)
        await quieta(pg)
        ok("pasa al laboratorio de un toque", estado("F2700") == "En Laboratorio",
           repr(estado("F2700")))
        h = [x for x in datos_actuales().get("historial_cambios", [])
             if x["registro"] == "F2700" and x["campo"] == "estado_lab"]
        ok("y queda en el historial con su hora",
           h and (h[0]["antes"], h[0]["despues"]) == ("Pendiente de enviar", "En Laboratorio")
           and h[0].get("cuando"), str(h))

        print("\n== la tanda que llegó junta ==")
        await buscar(pg, "")
        await pg.get_by_text(re.compile("Avanzar varios a la vez")).click()
        await quieta(pg)
        # El laboratorio elegido se lee del valor del combobox: el texto
        # del desplegable cerrado solo trae su etiqueta.
        # El de la tanda (cada tarjeta tiene también su «Laboratorio»).
        _tanda = pg.locator('[data-testid="stExpander"]').filter(has_text="Avanzar varios a la vez")
        _lab = await _tanda.get_by_role("combobox", name="Laboratorio", exact=True).input_value()
        ok("ofrece CERLENS con sus 3 trabajos en el laboratorio",
           _lab == "CERLENS · 3 trabajos", repr(_lab))
        # Uno no llegó: se quita de la lista antes de marcar.
        # El clic va directo al elemento: con la página desplazada, la
        # etiqueta cae debajo de la pastilla flotante de «Historial», que
        # se queda con el ratón.
        await pg.locator('button[aria-label^="Remove #F2705"]').evaluate("b => b.click()")
        await quieta(pg)
        # Lo que destapó un fallo real: el trabajo que acababa de entrar
        # en el laboratorio salía contado pero sin marcar en la lista.
        ok("la lista trae marcados los 3 menos el que se quitó",
           await pg.locator('[data-tag]').count() == 2,
           f"{await pg.locator('[data-tag]').count()} marcados")
        await pg.get_by_role("button", name=re.compile(r"Marcar 2 como recibidos")).click()
        await quieta(pg)
        await quieta(pg)
        ok("los que llegaron quedan recibidos",
           estado("F2701") == "Recibido en Óptica" and estado("F2700") == "Recibido en Óptica",
           f"{estado('F2701')} / {estado('F2700')}")
        ok("el que se quitó de la lista sigue en el laboratorio",
           estado("F2705") == "En Laboratorio", repr(estado("F2705")))
        ok("y los de otro laboratorio no se tocan",
           estado("F2709") == "En Laboratorio", repr(estado("F2709")))

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
