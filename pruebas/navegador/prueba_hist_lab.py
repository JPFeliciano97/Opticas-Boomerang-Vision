"""Historial de Pagos a Laboratorios: filtro por laboratorio y orden
por el abono mas reciente."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_lab.json"
CHROME = exige_navegador()
S = str(carpeta_salida())

async def celdas(pg):
    """El contenido de la tabla: st.dataframe dibuja en un lienzo y su
    texto NO esta en la pagina."""
    for _ in range(20):
        # Las pestañas que no estan abiertas dejan sus tablas en el DOM
        # con tamaño cero: querySelector cogia una de esas y la prueba
        # creia que la tabla estaba vacia. Se busca la VISIBLE.
        c = await pg.evaluate("""() => {
          const tablas = Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
                              .filter(g => g.getBoundingClientRect().height > 10);
          const out = [];
          tablas.forEach(g => g.querySelectorAll('[role="gridcell"],[data-testid="glide-cell"]')
                               .forEach(x => out.push(x.getAttribute('aria-label') || x.innerText)));
          return out;
        }""")
        if c: return c
        await pg.wait_for_timeout(700)
    return []

async def elegir(pg, etiqueta, texto):
    sel = pg.get_by_label(etiqueta, exact=True).locator("visible=true").first
    await sel.click(); await pg.wait_for_timeout(1200)
    await pg.get_by_role("option", name=re.compile(re.escape(texto))).first.click()
    await pg.wait_for_timeout(5000)
    for _ in range(8):
        if not await pg.get_by_role("option").count(): break
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(400)

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1200})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await pg.wait_for_timeout(8000)
        await pg.get_by_role("button", name=re.compile("Pagos a Laboratorios")).first.click()
        await pg.wait_for_timeout(7000)
        await pg.get_by_role("tab", name=re.compile("Historial")).first.click()
        await pg.wait_for_timeout(5000)
        cuerpo = await pg.inner_text("body")

        print("\n== lo que hay al entrar ==")
        ok("hay un selector de laboratorio", "Laboratorio" in cuerpo)
        ok("sigue el interruptor de solo con saldo", "Solo las que tienen saldo" in cuerpo)

        c = await celdas(pg)
        print(f"  primeras celdas: {c[:18]}")
        ok("la tabla tiene datos", len(c) > 10, f"{len(c)} celdas")
        ok("hay una columna con el ultimo abono",
           any(re.fullmatch(r"\d{2}/\d{2}/\d{4}", x or "") for x in c)
           or "sin abonos" in c,
           "sin ella no se ve POR QUE la lista va en ese orden")

        # Las fechas de ultimo abono, en el orden en que salen
        fechas = [x for x in c if re.fullmatch(r"\d{2}/\d{2}/\d{4}", x or "")]
        # La columna Fecha tambien es una fecha: se toman de dos en dos por
        # fila es fragil, asi que se comprueba el bloque de las que tienen
        # abono mirando la primera fila completa.
        print(f"  fechas visibles en la tabla: {fechas[:10]}")
        # Cada fila son 8 columnas: Laboratorio, N° factura, Fecha,
        # Último abono, Total, Abonado, Saldo, Estado. La de "Último
        # abono" es la de indice 3 -- con el 4 se estaba leyendo el
        # Total y la prueba decia que el orden fallaba.
        COLS = 8
        ultimos = [c[i*COLS + 3] for i in range(len(c)//COLS)]
        print(f"  columna «Último abono» en orden: {ultimos[:8]}")
        _con = [u for u in ultimos if u != "sin abonos"]
        _pos_sin = [i for i, u in enumerate(ultimos) if u == "sin abonos"]
        # En pantalla van en dd/mm/aaaa: el orden se comprueba por la fecha
        # de verdad (como texto, «15/01» quedaría detrás de «02/03»).
        _iso = lambda d: d[6:10] + d[3:5] + d[:2]
        ok("las que tienen abono van de la mas reciente a la mas antigua",
           _con == sorted(_con, key=_iso, reverse=True), str(_con[:8]))
        ok("las que nunca han recibido un abono quedan al final",
           not _pos_sin or min(_pos_sin) >= len(_con),
           f"sin abonos en las posiciones {_pos_sin[:5]} de {len(ultimos)}")

        print("\n== filtrar por un laboratorio ==")
        sel = pg.get_by_label("Laboratorio", exact=True).locator("visible=true").first
        await sel.click(); await pg.wait_for_timeout(1200)
        ops = [t.strip() for t in await pg.get_by_role("option").all_inner_texts()]
        await pg.keyboard.press("Escape"); await pg.wait_for_timeout(800)
        ok("el selector ofrece los laboratorios", len(ops) > 2, str(ops[:6]))
        lab = next(o for o in ops if o != "Todos")
        await elegir(pg, "Laboratorio", lab)
        c2 = await celdas(pg)
        _labs_en_tabla = {x for x in c2 if x and x.isupper() and x.isalpha()}
        print(f"  laboratorios que quedan en la tabla: {_labs_en_tabla}")
        ok(f"solo quedan filas de {lab}",
           bool(c2) and lab in _labs_en_tabla
           and _labs_en_tabla <= {lab, "PENDIENTE", "PAGADA", "ANULADA"},
           f"{_labs_en_tabla} sobre {len(c2)} celdas — con la tabla vacía "
           f"esto pasaba sin comprobar nada")
        cuerpo2 = await pg.inner_text("body")
        ok("los pagos de abajo tambien se filtran",
           f"de {lab}" in cuerpo2 or "pagos registrados" in cuerpo2)
        await pg.screenshot(path=f"{S}/lab_hist.png", full_page=True)

        ok("sin errores de javascript", not err, str(err[:2]))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()