"""
Los pagos frecuentes rellenan el gasto de un toque.

La base trae, de las últimas semanas, la nómina de Rosa escrita de tres
maneras (5 «NOMINA ROSA», 2 «PAGO NOMINA ROSA», 1 «ROSA NOMINA», casi
todas de 40.000) y cuatro de buses.

  · Sale una ficha «NOMINA ROSA · $40.000», con un solo nombre.
  · Tocarla rellena concepto, valor, categoría, forma de pago y tipo.
  · NO guarda sola: guardar es un toque aparte.
  · Al guardar, el gasto queda con el nombre de la casa, no con una
    variante.
  · Tocar otra vez la misma ficha la vuelve a aplicar (un st.pills
    normal se apagaría: regla 10 del skill).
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
from comun import (DATOS, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   entrar, exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
BOGOTA = ZoneInfo("America/Bogota")
HOY = datetime.datetime.now(BOGOTA).date()
FICHA = "NOMINA ROSA · $40.000"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    lejos = (HOY - datetime.timedelta(days=200)).strftime("%Y-%m-%dT10:30:00-05:00")
    for g in db["gastos_caja"]:
        g["fecha_gasto"] = lejos
    def gasto(i, desc, monto, dias, cat):
        return {"id_gasto": 5000 + i, "descripcion": desc, "monto": monto,
                "metodo_pago": "EFECTIVO", "tipo_gasto": "DIARIO", "estado": "ACTIVO",
                "categoria_gasto": cat,
                "fecha_gasto": (HOY - datetime.timedelta(days=dias)).strftime(
                    "%Y-%m-%dT09:00:00-05:00")}
    nuevos = ([("NOMINA ROSA", 40000, d) for d in (2, 3, 4, 5, 6)]
              + [("PAGO NOMINA ROSA", 40000, d) for d in (7, 8)]
              + [("ROSA NOMINA", 30000, 9)])
    db["gastos_caja"] += [gasto(i, d, m, dd, "NOMINA") for i, (d, m, dd) in enumerate(nuevos)]
    db["gastos_caja"] += [gasto(50 + i, "BUSES Y TRANSMILENIO", 10000, d, "TRANSPORTE")
                          for i, d in enumerate((2, 3, 4, 5))]
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-frecuente-"))
    ruta = carpeta / "db_frecuente.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def gastos_de_hoy():
    return [g for g in datos_actuales()["gastos_caja"]
            if str(g.get("fecha_gasto", "")).startswith(HOY.isoformat())]


async def campos(pg):
    return {
        "concepto": await pg.get_by_role("combobox", name="Concepto / Descripción del Gasto").input_value(),
        "valor": await pg.get_by_label("Valor ($)").input_value(),
        "categoria": await pg.get_by_role("combobox", name="Categoría del gasto").input_value(),
        "forma": await pg.get_by_role("combobox", name="Forma de Salida").input_value(),
        "diario": await pg.get_by_role("radio", name=re.compile("Diario")).is_checked(),
    }


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1200})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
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

        print("== las fichas ==")
        ficha = pg.get_by_role("radio", name=FICHA)
        ok(f"sale «{FICHA}»: las tres variantes juntas, con un solo nombre",
           await ficha.count() == 1)
        ok("no sale ninguna variante",
           await pg.get_by_role("radio", name=re.compile("PAGO NOMINA ROSA|ROSA NOMINA ·")).count() == 0)
        ok("y la de los buses", await pg.get_by_role("radio", name=re.compile("BUSES Y TRANSMILENIO · \\$10\\.000")).count() == 1)

        print("\n== un toque rellena ==")
        antes = len(datos_actuales()["gastos_caja"])
        await ficha.click()
        await quieta(pg)
        c = await campos(pg)
        ok("el concepto", c["concepto"] == "NOMINA ROSA", repr(c["concepto"]))
        ok("el valor", c["valor"] == "40.000", repr(c["valor"]))
        ok("la categoría", c["categoria"] == "NOMINA", repr(c["categoria"]))
        ok("la forma de pago", c["forma"] == "EFECTIVO", repr(c["forma"]))
        ok("el tipo", c["diario"])
        ok("y NO guarda solo", len(datos_actuales()["gastos_caja"]) == antes)
        ok("la ficha no se queda marcada (cada toque es un botón)",
           await ficha.get_attribute("aria-checked") != "true",
           repr(await ficha.get_attribute("aria-checked")))

        print("\n== guardar ==")
        await pg.get_by_role("button", name=re.compile("Guardar Gasto de Caja")).click()
        await quieta(pg)
        await quieta(pg)
        hoy = gastos_de_hoy()
        ok("se guarda un gasto", len(hoy) == 1, str(len(hoy)))
        g = hoy[0] if hoy else {}
        ok("con el nombre de la casa", g.get("descripcion") == "NOMINA ROSA", repr(g.get("descripcion")))
        ok("y lo que rellenó la ficha",
           (int(g.get("monto") or 0), g.get("categoria_gasto"), g.get("metodo_pago"), g.get("tipo_gasto"))
           == (40000, "NOMINA", "EFECTIVO", "DIARIO"), str(g))

        print("\n== tocar la misma ficha otra vez ==")
        await pg.get_by_role("radio", name=FICHA).click()
        await quieta(pg)
        c = await campos(pg)
        ok("la vuelve a aplicar, no la apaga",
           c["concepto"] == "NOMINA ROSA" and c["valor"] == "40.000", str(c))

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    RUTA = fabricar_base()
    with app_corriendo(RUTA) as app:
        asyncio.run(main(app.url))
