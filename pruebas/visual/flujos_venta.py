"""
Recorrido visual de Nueva Venta por dentro, en ordenador y en teléfono.

recorrido.py captura cada pantalla tal como se abre; Nueva Venta, que es
la pantalla que más se usa, cambia mucho según lo que se elija. Aquí se
recorren sus estados y se captura cada uno, con las mismas mediciones:

  1. cédula que no existe → formulario de paciente nuevo;
  2. paciente cargado y la factura a nombre de OTRA persona;
  3. fórmula externa (la que trae el paciente de otra óptica);
  4. formato «Dos Pares»;
  5. subtotal y abono escritos → total y saldo;
  6. después de «Generar Factura y Órdenes».

No es una prueba: no pasa ni falla. Deja capturas e informe.json para el
agente revisor-visual. Usa una COPIA de la base de prueba (los pacientes
son ficticios), así que facturar aquí no ensucia nada.

    python3 pruebas/visual/flujos_venta.py [carpeta_de_salida]
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "arnes"))
sys.path.insert(0, str(AQUI))
from comun import app_corriendo, entrar, exige_navegador, quieta  # noqa: E402
from recorrido import capturar  # noqa: E402

from playwright.async_api import async_playwright  # noqa: E402

MODULO = "Óptica y Facturación"
PACIENTE = "1000000000"        # ficticio, de db_demo.json
NO_EXISTE = "1999999999"


async def ir_a_nueva_venta(pg, movil):
    if movil:
        abrir = pg.locator('[data-testid="stExpandSidebarButton"]')
        if await abrir.count():
            await abrir.first.click()
            await pg.wait_for_timeout(600)
    await pg.get_by_role("button", name=re.compile(re.escape(MODULO))).first.click()
    await quieta(pg)
    if movil:
        cerrar = pg.locator('[data-testid="stSidebarCollapseButton"] button')
        if await cerrar.count() and await cerrar.first.is_visible():
            await cerrar.first.click()
            await pg.wait_for_timeout(600)
    await pg.get_by_role("tab", name=re.compile("Nueva Venta")).click()
    await quieta(pg)


async def cedula(pg, doc):
    caja = pg.get_by_label("🔍 Buscar paciente (cédula o nombre):")
    await caja.fill(doc)
    await caja.press("Enter")
    await quieta(pg)


async def escribir(pg, etiqueta, valor):
    campo = pg.get_by_label(etiqueta, exact=True)
    if await campo.count():
        await campo.first.fill(valor)
        await campo.first.press("Tab")
        await quieta(pg)


async def pildora(pg, texto):
    """Toca una opción de st.pills por su texto."""
    b = pg.locator('[data-testid="stButtonGroup"] button, [data-testid="stPills"] button').filter(
        has_text=texto).first
    if await b.count():
        await b.click()
        await quieta(pg)
    else:
        print(f"  (no encontré la píldora «{texto}»)")


async def elegir(pg, etiqueta, opcion):
    """Elige una opción de un desplegable de Streamlit. La lista tarda unos
    cientos de ms en dibujarse: se espera a la opción antes de tocarla."""
    caja = pg.locator('[data-testid="stSelectbox"]').filter(has_text=etiqueta).first
    if not await caja.count():
        return
    await caja.get_by_role("combobox").first.click()
    op = pg.locator('[data-testid="stSelectboxVirtualDropdown"] [role="option"]').filter(
        has_text=opcion).first
    try:
        await op.wait_for(state="visible", timeout=5000)
    except Exception:
        print(f"  ({etiqueta}: no salió la opción «{opcion}»)")
        await pg.keyboard.press("Escape")
        return
    await op.click()
    await quieta(pg)


async def recorrer(p, url, salida, nombre, contexto, movil):
    nav = await p.chromium.launch(executable_path=exige_navegador())
    pg = await (await nav.new_context(**contexto)).new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
    await entrar(pg, url)
    await ir_a_nueva_venta(pg, movil)
    informe = []

    async def foto(paso):
        await capturar(pg, salida, nombre, "Nueva Venta", paso, informe)

    await cedula(pg, NO_EXISTE)
    await foto("1 paciente nuevo")

    await cedula(pg, PACIENTE)
    # La casilla de Streamlit se toca por su texto: el <input> está tapado
    # por el dibujo de la casilla.
    titular = pg.locator('[data-testid="stCheckbox"]').filter(
        has_text="¿La factura queda a nombre del paciente registrado?").first
    if await titular.count():
        await titular.click()
        await quieta(pg)
    await foto("2 a nombre de otra persona")
    if await titular.count():
        await titular.click()
        await quieta(pg)

    await pildora(pg, "Fórmula Externa")
    await foto("3 formula externa")
    await pildora(pg, "Fórmula del Sistema")

    await elegir(pg, "Formato de Impresión:", "Dos Pares")
    await foto("4 dos pares")      # y se sigue así: facturar dos pares es un caso real

    await escribir(pg, "Valor Subtotal ($)", "300000")
    await escribir(pg, "Abono Inicial ($)", "100000")
    await foto("5 subtotal y abono")

    generar = pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes"))
    if await generar.count() and await generar.first.is_enabled():
        await generar.first.click()
        await quieta(pg)
        await pg.wait_for_timeout(1500)     # los PDF se arman después
        await quieta(pg)
    await foto("6 despues de facturar")

    await nav.close()
    return {"pantallas": informe, "errores_js": errores}


async def main(url, salida):
    async with async_playwright() as p:
        pc = await recorrer(p, url, salida, "venta_pc", {"viewport": {"width": 1440, "height": 900}}, False)
        movil = await recorrer(p, url, salida, "venta_movil", dict(p.devices["iPhone 13"]), True)
    datos = {"pc": pc, "movil": movil}
    (salida / "informe.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    for nombre, d in datos.items():
        print(f"== {nombre}: {len(d['pantallas'])} pantallas, errores js: {len(d['errores_js'])} ==")
        for r in d["pantallas"]:
            raro = [k for k in ("excepciones", "recuadros_vacios", "recuadros_pantalla_entera") if r[k]]
            if r["scroll_horizontal"] > 2:
                raro.append(f"scroll {r['scroll_horizontal']}px")
            for k, txt in (("botones_chicos", "botones chicos"), ("huecos", "huecos grandes"),
                           ("contraste_bajo", "textos con poco contraste")):
                if r[k]:
                    raro.append(f"{len(r[k])} {txt}")
            print(f"  {r['pestana']}: {', '.join(raro) or 'ok'}")
    print(f"\nCapturas e informe.json en: {salida}")


if __name__ == "__main__":
    salida = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
        tempfile.mkdtemp(prefix="bv-venta-"))
    salida.mkdir(parents=True, exist_ok=True)
    with app_corriendo() as app:
        asyncio.run(main(app.url, salida.resolve()))
