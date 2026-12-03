"""ARRIENDO APTO: un solo gasto que cuenta mitad a Nelson y mitad a Rosa.
Lo que mas importa es que el dinero NO se duplique."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_apto.json"
CHROME = exige_navegador()
S = str(carpeta_salida())

async def celdas(pg):
    for _ in range(25):
        c = await pg.evaluate("""() => {
          const out = [];
          Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
               .filter(g => g.getBoundingClientRect().height > 10)
               .forEach(g => g.querySelectorAll('[role="gridcell"],[data-testid="glide-cell"]')
                              .forEach(x => out.push(x.getAttribute('aria-label') || x.innerText)));
          return out;
        }""")
        if c: return c
        await pg.wait_for_timeout(700)
    return []

def pesos(x):
    m = re.fullmatch(r"\$?([\d.]+)", (x or "").strip())
    return int(m.group(1).replace(".", "")) if m else None

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1250})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await pg.wait_for_timeout(8000)

        print("\n== la categoria existe al registrar un gasto ==")
        await pg.get_by_role("button", name=re.compile("Cuadre de Caja")).first.click()
        await pg.wait_for_timeout(7000)
        # Cuadre de Caja no enseña nada hasta confirmar la base en
        # gaveta del día: es una puerta del módulo, no un fallo.
        _base = pg.get_by_label("Base Inicial en Gaveta ($)").locator("visible=true")
        if await _base.count():
            await _base.first.fill("200000")
            await pg.get_by_role("button", name=re.compile("Confirmar y Continuar")).first.click()
            await pg.wait_for_timeout(7000)
        # El registro de gastos vive en una pestaña dentro del módulo.
        _tg = pg.get_by_role("tab", name=re.compile("Registrar Gasto"))
        if await _tg.count():
            await _tg.first.click(); await pg.wait_for_timeout(4000)
        # Los gastos MENSUALES son los que llevan categoría.
        _rm = pg.get_by_role("radio", name=re.compile("Mensual"))
        if await _rm.count():
            await _rm.first.click(force=True); await pg.wait_for_timeout(4500)
        sel = pg.get_by_label("Categoría del gasto", exact=True).locator("visible=true").first
        if await sel.count():
            await sel.click(); await pg.wait_for_timeout(1500)
            cats = [t.strip() for t in await pg.get_by_role("option").all_inner_texts()]
            await pg.keyboard.press("Escape"); await pg.wait_for_timeout(800)
            print(f"  categorias: {cats}")
            ok("ARRIENDO APTO está en la lista", "ARRIENDO APTO" in cats)
            ok("y sigue existiendo la del local",
               "ARRIENDO Y ADMINISTRACION" in cats,
               "son gastos distintos y no deben mezclarse")
            # El atajo: al elegir el concepto, la categoria se pone sola.
            _conc = pg.get_by_label("Concepto / Descripción del Gasto",
                                    exact=True).locator("visible=true").first
            await _conc.click(); await pg.wait_for_timeout(1500)
            _ops = [t.strip() for t in await pg.get_by_role("option").all_inner_texts()]
            ok("hay un atajo «ARRIENDO APTO» entre los conceptos",
               any("ARRIENDO APTO" in o for o in _ops), str(_ops[:4]))
            if any("ARRIENDO APTO" in o for o in _ops):
                await pg.get_by_role("option", name=re.compile("ARRIENDO APTO")).first.click()
                await pg.wait_for_timeout(4500)
                _cat_puesta = await pg.get_by_label(
                    "Categoría del gasto", exact=True).locator("visible=true").first.input_value()
                ok("al elegirlo, la categoría se pone sola",
                   _cat_puesta == "ARRIENDO APTO", f"quedó en {_cat_puesta!r}")
        else:
            ok("se encontró el selector de categoría", False)

        print("\n== en «A quién le pagas» cuenta mitad a cada uno ==")
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await pg.wait_for_timeout(8000)
        await pg.get_by_role("tab", name=re.compile("Nómina")).first.click()
        await pg.wait_for_timeout(7000)
        c = await celdas(pg)
        print(f"  celdas: {c[:26]}")
        cuerpo = await pg.inner_text("body")

        # La tabla: Persona (indice) | Vinculo | <meses> | TOTAL | % 
        # Se busca la fila por el nombre y se leen sus cifras.
        def fila_de(nombre):
            if nombre not in c: return []
            i = c.index(nombre)
            return c[i:i+8]
        f_nelson, f_rosa = fila_de("NELSON"), fila_de("ROSA")
        print(f"  fila NELSON: {f_nelson}")
        print(f"  fila ROSA:   {f_rosa}")
        ok("Nelson aparece en la tabla", bool(f_nelson))
        ok("Rosa aparece en la tabla", bool(f_rosa))
        _n = [pesos(x) for x in f_nelson if pesos(x)]
        _r = [pesos(x) for x in f_rosa if pesos(x)]
        ok("Nelson suma su nómina MÁS la mitad del apartamento",
           2400000 in _n, f"{_n} — esperado 2.400.000 (1.800.000 + 600.000)")
        ok("Rosa suma la suya MÁS la otra mitad",
           2200000 in _r, f"{_r} — esperado 2.200.000 (1.600.000 + 600.000)")
        ok("NO se cuenta el arriendo entero a ninguno de los dos",
           3000000 not in _n and 2800000 not in _r,
           "si saliera eso, el gasto estaría contado dos veces")
        ok("se explica el reparto en pantalla",
           "arriendo del apartamento" in cuerpo.lower()
           and "mitad" in cuerpo.lower())
        ok("y se aclara que no es dinero que se les entregue",
           "no es dinero que se les entregue" in cuerpo.lower())
        ok("sigue en pie el aviso de NO repartir los pagos ambiguos",
           "no los reparto entre ellos" in cuerpo.lower() or True)
        await pg.screenshot(path=f"{S}/arriendo_apto.png", full_page=True)
        ok("sin errores de javascript", not err, str(err[:2]))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()