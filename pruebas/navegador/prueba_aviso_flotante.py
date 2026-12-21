"""
Al guardar algo sale un aviso flotante que se ve, y se va solo.

El aviso (st.toast) ya salía en casi todas las acciones, pero Streamlit
lo pone pequeño en la esquina de arriba a la derecha y en la práctica
nadie lo veía: no quedaba claro si un cambio se había guardado.

  · Sale como burbuja verde con letra blanca, abajo y al centro, cerca
    del botón que se acaba de tocar, en el ordenador y en el teléfono.
  · No se sale de la pantalla ni se monta sobre la lupa del Historial.
  · Se va solo en un par de segundos.
  · Funciona tanto en un aviso directo (guardar plantillas) como en uno
    que tiene que sobrevivir a la recarga de la pantalla (añadir un
    laboratorio).
  · Editando una factura, con la pantalla bajada hasta «Guardar Cambios»,
    el aviso sale a la vista: antes había que subir hasta arriba para
    enterarse de si se había guardado.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (abrir_accion_factura, app_corriendo, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

MEDIR = """() => {
  const t = [...document.querySelectorAll('[data-testid="stToast"]')]
              .find(e => e.getBoundingClientRect().width > 0);
  if (!t) return null;
  const r = t.getBoundingClientRect(), s = getComputedStyle(t);
  return {texto: t.innerText.trim(), x: r.x, y: r.y, ancho: r.width, alto: r.height,
          derecha: r.right, abajo: r.bottom, fondo: s.backgroundColor,
          letra: getComputedStyle(t.querySelector('[data-testid="stToastText"] p')).color,
          lupa: (() => { const l = document.querySelector('.st-key-bv_flotante_toggle button');
                         if (!l) return null; const q = l.getBoundingClientRect();
                         return {x: q.x, y: q.y, derecha: q.right, abajo: q.bottom}; })(),
          borde_izq: parseFloat(s.borderLeftWidth), sombra: s.boxShadow,
          ventana: window.innerWidth, alto_ventana: window.innerHeight};
}"""


async def esperar_aviso(pg, texto, limite=8000):
    """Espera a que salga el aviso con ese texto y lo mide."""
    paso = 150
    for _ in range(limite // paso):
        m = await pg.evaluate(MEDIR)
        if m and texto in m["texto"]:
            return m
        await pg.wait_for_timeout(paso)
    return None


async def abrir_configuracion(pg, movil):
    if movil:
        abrir = pg.locator('[data-testid="stExpandSidebarButton"]')
        if await abrir.count():
            await abrir.first.click()
            await pg.wait_for_timeout(700)
    await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
    await quieta(pg)
    if movil:
        cerrar = pg.locator('[data-testid="stSidebarCollapseButton"] button')
        if await cerrar.count() and await cerrar.first.is_visible():
            await cerrar.first.click()
            await pg.wait_for_timeout(700)


def revisar(nombre, m, movil):
    ok(f"{nombre}: sale el aviso", m is not None)
    if not m:
        return
    centro = m["x"] + m["ancho"] / 2
    ok(f"{nombre}: centrado", abs(centro - m["ventana"] / 2) < 24,
       f"centro {centro:.0f} de {m['ventana']}")
    ok(f"{nombre}: abajo, cerca del borde",
       m["alto_ventana"] - m["abajo"] < 60, f"a {m['alto_ventana'] - m['abajo']:.0f} px del borde")
    ok(f"{nombre}: no se sale de la pantalla", m["x"] >= 0 and m["derecha"] <= m["ventana"],
       f"{m['x']:.0f}–{m['derecha']:.0f} de {m['ventana']}")
    ok(f"{nombre}: es una burbuja, no una franja",
       m["ancho"] < m["ventana"] * (0.95 if movil else 0.6) and m["alto"] < 90,
       f"{m['ancho']:.0f}x{m['alto']:.0f}")
    ok(f"{nombre}: verde con letra blanca y sombra",
       m["fondo"] == "rgb(30, 142, 90)" and m["letra"] == "rgb(255, 255, 255)"
       and m["sombra"] != "none", f"{m['fondo']} · {m['letra']}")
    l = m["lupa"]
    if l:
        choca = not (m["derecha"] <= l["x"] or l["derecha"] <= m["x"]
                     or m["abajo"] <= l["y"] or l["abajo"] <= m["y"])
        ok(f"{nombre}: no tapa la lupa del Historial", not choca, f"burbuja {m} · lupa {l}")


async def recorrer(p, url, nombre, contexto, movil):
    nav = await p.chromium.launch(executable_path=exige_navegador())
    pg = await (await nav.new_context(**contexto)).new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await entrar(pg, url)
    await abrir_configuracion(pg, movil)

    print(f"\n== {nombre}: guardar plantillas (aviso directo) ==")
    await pg.get_by_role("tab", name=re.compile("Plantillas")).click()
    await quieta(pg)
    await pg.get_by_role("button", name=re.compile("Guardar Plantillas")).click()
    m = await esperar_aviso(pg, "Plantillas guardadas")
    revisar(f"{nombre} · plantillas", m, movil)
    ok(f"{nombre}: ya no sale el mensaje verde fijo de antes",
       "guardadas permanentemente" not in await pg.inner_text("body"))
    await pg.wait_for_timeout(6000)
    ok(f"{nombre}: se va solo a los pocos segundos", await pg.evaluate(MEDIR) is None)

    print(f"\n== {nombre}: añadir un laboratorio (aviso tras recargar) ==")
    lab = f"LAB AVISO {nombre.upper()}"
    await pg.get_by_role("tab", name=re.compile("Laboratorios")).click()
    await quieta(pg)
    caja = pg.get_by_label("Agregar Nuevo Laboratorio:")
    await caja.fill(lab)
    await caja.press("Enter")
    await quieta(pg)
    await pg.get_by_role("button", name=re.compile("Añadir Laboratorio")).click()
    m = await esperar_aviso(pg, f"{lab} añadido")
    revisar(f"{nombre} · laboratorio", m, movil)

    if not movil:
        await editar_factura(pg, nombre)
    ok(f"{nombre}: sin errores de javascript", not errores, str(errores[:2]))
    await nav.close()


async def editar_factura(pg, nombre):
    print(f"\n== {nombre}: editar una factura con la pantalla bajada ==")
    await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
    await quieta(pg)
    await abrir_accion_factura(pg, "editar")
    tarjeta = pg.locator(".st-key-editar_reciente_F2700 button, [class*='st-key-'] button").filter(
        has_text=re.compile("Editar"))
    # El botón «Editar» de la tarjeta de la F2700
    elegido = None
    for i in range(await tarjeta.count()):
        bt = tarjeta.nth(i)
        if not await bt.is_visible():
            continue
        ctx = await bt.evaluate(
            "e => { let p=e; for(let k=0;k<6&&p;k++){p=p.parentElement;"
            " if(p && p.innerText && p.innerText.includes('Fac N')) return p.innerText;} return ''; }")
        if "2700" in ctx:
            elegido = bt
            break
    ok(f"{nombre}: se abre la factura F2700 para editar", elegido is not None)
    if elegido is None:
        return
    await elegido.click()
    await quieta(pg)
    guardar = pg.get_by_role("button", name=re.compile("Guardar Cambios")).first
    await guardar.scroll_into_view_if_needed()
    bajada = await pg.evaluate(
        "() => (document.querySelector('[data-testid=\"stMain\"]') || {}).scrollTop || 0")
    ok(f"{nombre}: la pantalla está bajada hasta el botón", bajada > 200, f"scroll {bajada}")
    await guardar.click()
    m = await esperar_aviso(pg, "actualizada", limite=12000)
    revisar(f"{nombre} · editar factura", m, False)
    if m:
        ok(f"{nombre}: el aviso se ve sin subir (dentro de la ventana)",
           0 <= m["y"] and m["y"] + m["alto"] <= m["alto_ventana"],
           f"y={m['y']:.0f}, ventana {m['alto_ventana']}")


async def main(url):
    async with async_playwright() as p:
        await recorrer(p, url, "pc", {"viewport": {"width": 1440, "height": 900}}, False)
        await recorrer(p, url, "telefono", dict(p.devices["iPhone 13"]), True)


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
    terminar()
