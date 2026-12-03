"""El aviso de trabajos sin entregar debe contar solo desde que se
empezo a usar el sistema, no los que vienen de la migracion."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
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
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await pg.wait_for_timeout(8000)
        await pg.get_by_role("button", name=re.compile("Control de Trabajos")).first.click()
        await pg.wait_for_timeout(9000)
        cuerpo = await pg.inner_text("body")
        m = re.search(r"⏳\s*\*{0,2}(\d+)\s*trabajo", cuerpo) or re.search(r"(\d+)\s*trabajo\(s\)\*{0,2} llevan", cuerpo)
        print("  aviso:", " | ".join(l.strip() for l in cuerpo.split("\n")
                                     if "trabajo(s)" in l or "registro antiguo" in l)[:300])
        ok("sale el aviso de trabajos estancados", bool(m), cuerpo[:120].replace("\n"," "))
        if m:
            n = int(m.group(1))
            ok("cuenta SOLO los 3 registrados en el sistema", n == 3,
               f"dice {n} — con los migrados dirían 8")
        _viejo = re.search(r"el más antiguo, ([\d.]+) días", cuerpo)
        if _viejo:
            d = int(_viejo.group(1).replace(".", ""))
            print(f"  el mas antiguo que reporta: {d} dias")
            ok("el más antiguo ya no es uno de hace años", d < 365,
               f"{d} días — 2.789 sería el migrado")
        ok("dice aparte cuántos migrados hay sin cerrar",
           "registro antiguo" in cuerpo and "5" in cuerpo,
           "no se esconden: se dicen, pero no como tarea pendiente")
        ok("y aclara que no son algo por hacer", "no son algo por hacer" in cuerpo)

        # El sello de cada tarjeta tiene que seguir al recuento
        sellos = len(re.findall(r"DÍAS SIN ENTREGAR", cuerpo))
        print(f"  sellos ⏳ visibles en la página: {sellos}")
        ok("ningún trabajo migrado lleva el sello ⏳",
           sellos <= 3, f"{sellos} sellos — más de 3 significa que marca migrados")
        ok("sin errores de javascript", not err, str(err[:2]))
        await pg.screenshot(path=f"{S}/estancados.png", full_page=True)
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()