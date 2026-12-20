"""La interfaz en un telefono de verdad: desbordes, panel y botones."""
import asyncio, re
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (PANEL_FLOTANTE, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = None
CHROME = exige_navegador()
S = str(carpeta_salida())


async def abrir_menu(pg):
    """En el telefono el menu va recogido: hay que abrirlo para cambiar
    de modulo, igual que hace una persona."""
    for sel in ('[data-testid="stSidebarCollapsedControl"] button',
                '[data-testid="stSidebarCollapsedControl"]',
                '[data-testid="stExpandSidebarButton"]',
                'button[kind="header"]'):
        loc = pg.locator(sel)
        if await loc.count():
            try:
                await loc.first.click(timeout=4000)
                await pg.wait_for_timeout(1200)
                return True
            except Exception:
                continue
    return False

async def ir_a(pg, modulo):
    b = pg.get_by_role("button", name=re.compile(re.escape(modulo)))
    if not await b.count():
        return False
    try:
        await b.first.click(timeout=4000)
    except Exception:
        if not await abrir_menu(pg):
            return False
        await b.first.click(timeout=8000)
    await pg.wait_for_timeout(5500)
    return True

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        tel = p.devices["iPhone 13"]
        ctx = await nav.new_context(**tel)
        pg = await ctx.new_page()
        err = []; pg.on("pageerror", lambda e: err.append(str(e)))
        print(f"  pantalla: {tel['viewport']['width']}x{tel['viewport']['height']}")
        await pg.goto(URL, wait_until="networkidle"); await pg.wait_for_timeout(5000)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin")
            await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click()
            await pg.wait_for_timeout(8000)
        await pg.screenshot(path=f"{S}/movil_inicio.png")

        print("\n== el botón flotante del historial (cerrado) ==")
        lupa = pg.get_by_role("button", name=re.compile("Historial"))
        caja = await lupa.bounding_box() if await lupa.count() else None
        ok("en el teléfono es un círculo con la lupa, no la pastilla con la palabra",
           caja and 40 <= caja["width"] <= 50 and abs(caja["width"] - caja["height"]) < 3, str(caja))

        print("\n== el menu lateral al entrar ==")
        sb = await pg.evaluate("""() => { const s=document.querySelector('[data-testid=\"stSidebar\"]');
            if(!s) return null; const r=s.getBoundingClientRect();
            return {x:Math.round(r.x), w:Math.round(r.width), tapa: r.x+r.width > 0 && r.x < window.innerWidth};
        }""")
        print(f"  menu lateral: {sb}")
        ok("el menu NO tapa la pantalla al entrar en el telefono",
           not (sb and sb["tapa"] and sb["w"] > tel["viewport"]["width"]*0.5),
           f"{sb}")

        print("\n== el panel flotante en el telefono ==")
        panel = pg.locator(PANEL_FLOTANTE)
        ok("el panel existe", await panel.count() == 1)
        caja = await panel.bounding_box()
        ancho_pantalla = tel["viewport"]["width"]
        print(f"  panel cerrado: {round(caja['width'])}x{round(caja['height'])} "
              f"en x={round(caja['x'])} (pantalla {ancho_pantalla})")
        ok("cerrado NO ocupa todo el ancho de la pantalla",
           caja["width"] < ancho_pantalla * 0.75,
           f"ocupa {round(100*caja['width']/ancho_pantalla)}% del ancho")
        ok("el panel cabe dentro de la pantalla",
           caja["x"] >= -1 and caja["x"] + caja["width"] <= ancho_pantalla + 1,
           f"de x={round(caja['x'])} a x={round(caja['x']+caja['width'])}")

        print("\n== desborde horizontal ==")
        for modulo in ("Consultorio", "Óptica y Facturación", "Control de Trabajos",
                       "Inventario", "Analítica"):
            await ir_a(pg, modulo)
            d = await pg.evaluate("""() => ({
                doc: document.documentElement.scrollWidth,
                vis: document.documentElement.clientWidth })""")
            ok(f"{modulo}: sin barra horizontal",
               d["doc"] <= d["vis"] + 2, f"contenido {d['doc']}px en {d['vis']}px")

        print("\n== el panel abierto ==")
        await ir_a(pg, "Consultorio")
        await panel.locator("button").locator("visible=true").first.click(); await pg.wait_for_timeout(5000)
        ab = await panel.bounding_box()
        print(f"  panel abierto: {round(ab['width'])}x{round(ab['height'])} en x={round(ab['x'])}")
        ok("abierto cabe en la pantalla",
           ab["x"] >= -1 and ab["x"] + ab["width"] <= ancho_pantalla + 1,
           f"de x={round(ab['x'])} a x={round(ab['x']+ab['width'])}")
        ok("abierto no tapa la pantalla entera de alto",
           ab["height"] <= tel["viewport"]["height"] * 0.92,
           f"{round(ab['height'])}px de {tel['viewport']['height']}px")
        ok("se puede buscar desde el panel",
           await panel.get_by_role("textbox").count() > 0)
        await pg.screenshot(path=f"{S}/movil_panel.png")

        print("\n== botones y campos alcanzables con el dedo ==")
        chicos = await pg.evaluate("""() => {
            const malos = [];
            document.querySelectorAll('button, input, [role="tab"]').forEach(e => {
              const r = e.getBoundingClientRect();
              if (r.width === 0 || r.height === 0) return;
              if (r.height < 32) malos.push((e.innerText||e.getAttribute('aria-label')||e.tagName)
                                            .trim().slice(0,26) + ' h=' + Math.round(r.height));
            });
            return malos.slice(0, 10);
        }""")
        # Dos controles PROPIOS de Streamlit se quedan por debajo de 32px:
        # la flecha de recoger el menu lateral (28) y el icono de
        # calendario del selector de fecha (16). No los dibuja esta
        # aplicacion y estilarlos exige apuntar a clases internas de
        # Streamlit, cosa que en este proyecto ya ha fallado varias
        # veces. Se dejan fuera a conciencia y se anotan aqui para que
        # no se olviden; lo que la prueba vigila es que no aparezca
        # NINGUN otro.
        DE_STREAMLIT = ("keyboard_double_arrow", "Choose date")
        nuestros = [c for c in chicos if not any(x in c for x in DE_STREAMLIT)]
        print(f"     (de Streamlit, aceptados: "
              f"{[c for c in chicos if any(x in c for x in DE_STREAMLIT)]})")
        ok("ningun boton o campo NUESTRO baja de 32px de alto",
           not nuestros, f"{len(nuestros)} pequeños: {nuestros}")
        ok("sin errores de javascript", not err, str(err[:2]))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()