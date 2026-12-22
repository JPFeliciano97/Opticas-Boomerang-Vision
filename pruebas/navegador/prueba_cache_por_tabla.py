"""
Guardar algo solo vuelve a leer la tabla en la que se guardó.

Antes cualquier escritura vaciaba TODAS las cachés de lectura del
servidor: registrar una queja hacía que el siguiente clic volviera a traer
de la base las historias, los pacientes, las ventas... aunque nada de eso
hubiera cambiado (en producción, miles de filas por clic).

Aquí se cuenta cada viaje a la base (CONTAR_CONSULTAS) y se comprueba:
  · con la caché ya llena, cambiar de pestaña no lee nada;
  · al guardar una queja se vuelve a leer «quejas», y NO las historias,
    los pacientes ni las ventas;
  · y lo guardado se ve al instante (la caché de esa tabla sí se vació).
"""
import asyncio
import collections
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

FAC = "F2702"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for t in ("tecnovigilancia", "quejas", "equipos", "mantenimientos_equipo", "capacitaciones"):
        db[t] = []
    ruta = pathlib.Path(carpeta) / "cache.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def lecturas(conteo):
    """{tabla: cuántas lecturas} desde la última vez que se vació el conteo."""
    if not conteo.exists():
        return {}
    c = collections.Counter()
    for linea in conteo.read_text(encoding="utf-8").splitlines():
        op, tabla = (linea.split("\t") + ["", ""])[:2]
        if op == "select":
            c[tabla] += 1
    return dict(c)


async def main(url, app, conteo):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator('[data-testid="stSidebar"]').get_by_role(
            "button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Quejas")).click()
        await quieta(pg)

        print("== con la caché llena ==")
        conteo.write_text("", encoding="utf-8")
        await pg.get_by_role("tab", name=re.compile("Trazabilidad")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Quejas")).click()
        await quieta(pg)
        l0 = lecturas(conteo)
        print(f"  lecturas al cambiar de pestaña: {l0}")
        ok("sin guardar nada, no se vuelven a leer las historias ni los pacientes",
           not l0.get("historias_clinicas") and not l0.get("pacientes"), str(l0))

        print("\n== guardar una queja ==")
        caja = pg.locator(".st-key-qj_factura input").first
        await caja.fill(FAC)
        await caja.press("Tab")
        await quieta(pg)
        await pg.locator(".st-key-qj_tipo").get_by_role("combobox").first.click()
        await pg.wait_for_timeout(400)
        await pg.get_by_role("option", name=re.compile("GARANTÍA")).first.click()
        await quieta(pg)
        area = pg.locator(".st-key-qj_descripcion textarea").first
        await area.fill("la montura se partió en la bisagra")
        await area.press("Tab")
        await quieta(pg)
        conteo.write_text("", encoding="utf-8")
        await pg.locator(".st-key-qj_guardar button").click()
        await quieta(pg)
        l1 = lecturas(conteo)
        print(f"  lecturas tras guardar: {l1}")
        ok("la queja quedó guardada", len(app.tabla("quejas")) == 1, str(app.tabla("quejas")))
        ok("se vuelve a leer la tabla de quejas", l1.get("quejas", 0) >= 1, str(l1))
        ok("y NO las historias, los pacientes ni las ventas",
           not l1.get("historias_clinicas") and not l1.get("pacientes")
           and not l1.get("ventas_facturacion"), str(l1))
        ok("lo guardado se ve al instante", "Responder a más tardar el" in
           (await pg.inner_text('[data-testid="stMain"]')).replace("**", ""))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        conteo = pathlib.Path(carpeta) / "conteo.txt"
        with app_corriendo(base(carpeta), entorno_extra={"CONTAR_CONSULTAS": str(conteo)}) as app:
            asyncio.run(main(app.url, app, conteo))
    terminar()
