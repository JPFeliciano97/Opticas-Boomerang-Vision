"""
CRM › Cumpleaños: en orden, con la edad que cumple, y por páginas.

  · Primero el que cumple hoy, luego los que vienen.
  · La edad es la que va a cumplir (antes decía un año menos a quien
    todavía no había cumplido).
  · De 10 en 10: antes se dibujaban todos en cada clic del CRM, y con
    la fecha de nacimiento en cada ficha serían unos 240 al mes.
"""
import asyncio
import calendar
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

HOY = datetime.now(timezone(timedelta(hours=-5))).date()
ULTIMO = calendar.monthrange(HOY.year, HOY.month)[1]


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for p in db["pacientes"]:
        if p.get("fecha_nacimiento", "")[5:7] == f"{HOY.month:02d}":
            p["fecha_nacimiento"] = f"1960-{(HOY.month % 12) + 1:02d}-01"   # fuera de este mes
    dias = [HOY.day] + [d for d in range(1, ULTIMO + 1) if d != HOY.day][:22]
    for i, d in enumerate(dias):
        db["pacientes"].append({
            "documento": f"77000{i:03d}", "nombre_completo": f"CUMPLE {'HOY' if d == HOY.day else f'DIA {d:02d}'}",
            "celular": f"30055500{i:02d}", "fecha_nacimiento": f"{1980 + i}-{HOY.month:02d}-{d:02d}"})
    ruta = pathlib.Path(carpeta) / "cumples.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta, dias


async def main(url, dias):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Cumpleaños")).click()
        await quieta(pg)
        cuerpo = await pg.inner_text('[data-testid="stMain"]')
        ok("dice cuántos cumplen este mes", f"cumplen años {len(dias)}" in cuerpo.replace("**", ""))
        nombres = re.findall(r"🎂 (CUMPLE [A-Z0-9 ]+?) · cumple (\d+) años", cuerpo)
        ok("se ven 10, no todos", len(nombres) == 10, str(len(nombres)))
        ok("primero el que cumple hoy", nombres and nombres[0][0] == "CUMPLE HOY", str(nombres[:2]))
        ok("con «Hoy» al lado", "Hoy (" in cuerpo)
        proximo = next((d for d in sorted(dias) if d > HOY.day), None)
        if proximo:
            ok("luego el siguiente que viene", nombres[1][0] == f"CUMPLE DIA {proximo:02d}", str(nombres[1]))
            i = dias.index(proximo)
            ok("con la edad que va a cumplir, no la de hoy",
               nombres[1][1] == str(HOY.year - (1980 + i)), f"{nombres[1]} vs {HOY.year - (1980 + i)}")
        ok("con páginas", "Página 1 de 3" in cuerpo.replace("**", ""))
        await pg.get_by_role("button", name=re.compile("Siguientes")).click()
        await quieta(pg)
        cuerpo2 = await pg.inner_text('[data-testid="stMain"]')
        ok("«Siguientes» lleva a la página 2", "Página 2 de 3" in cuerpo2.replace("**", "")
           and "CUMPLE HOY" not in cuerpo2)
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        ruta, dias = base(carpeta)
        with app_corriendo(ruta) as app:
            asyncio.run(main(app.url, dias))
    terminar()
