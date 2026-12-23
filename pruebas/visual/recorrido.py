"""
Recorrido visual de toda la app, en ordenador y en teléfono.

Abre cada módulo y cada pestaña (y en Facturación, cada atajo de «Buscar
Factura»), guarda una captura de pantalla completa y mide lo que se puede
medir sin mirar:

  · excepciones de Streamlit en pantalla y errores de JavaScript;
  · scroll horizontal (algo se sale por el lado);
  · recuadros con borde vacíos o casi vacíos (rayas grises);
  · recuadros con borde que envuelven casi toda la pantalla;
  · botones visibles de menos de 32 px de alto (difíciles para el dedo);
  · textos con poco contraste contra su fondo (menos de 4,5:1);
  · los colores de fondo de los botones, para ver cuáles se salen de la
    paleta de la casa.

No es una prueba: no pasa ni falla. Deja las capturas y un informe.json
para que el agente revisor-visual (o una persona) los revise.

    python3 pruebas/visual/recorrido.py [carpeta_de_salida]

Usa la base de prueba (pruebas/arnes/datos/db_demo.json): no toca datos
reales.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "arnes"))
from comun import app_corriendo, entrar, exige_navegador, quieta  # noqa: E402

from playwright.async_api import async_playwright  # noqa: E402

MODULOS = ["Consultorio", "Óptica y Facturación", "Caja", "Control de Trabajos",
           "Pagos a Laboratorios", "Inventario", "Analítica", "CRM",
           "Dirección Científica", "Configuración"]
ATAJOS_FACTURA = ["cobrar", "editar", "reimprimir", "anular"]
PACIENTE_DE_PRUEBA = "1000000000"   # paciente ficticio de db_demo.json

MEDIR = r"""() => {
  const r = {};
  const vis = e => e.offsetParent !== null && e.getBoundingClientRect().width > 0;
  // Streamlit desplaza dentro de su propio contenedor (stMain), no la
  // página: el scroll de lado hay que medirlo también ahí dentro.
  const sc = document.querySelector('[data-testid="stMain"]');
  r.scroll_horizontal = Math.max(
    document.documentElement.scrollWidth - window.innerWidth,
    sc ? sc.scrollWidth - sc.clientWidth : 0);
  r.excepciones = document.querySelectorAll('[data-testid="stException"]').length;

  const main = document.querySelector('[data-testid="stMainBlockContainer"]') || document.body;
  const ancho = main.getBoundingClientRect().width;
  const conBorde = [...document.querySelectorAll('[data-testid="stVerticalBlock"]')].filter(e => {
    const s = getComputedStyle(e);
    return vis(e) && parseFloat(s.borderTopWidth) > 0 && s.borderTopStyle !== 'none';
  });
  r.recuadros_vacios = conBorde.filter(e => e.getBoundingClientRect().height < 30).length;
  r.recuadros_pantalla_entera = conBorde.filter(e => {
    const b = e.getBoundingClientRect();
    return b.width > ancho * 0.97 && b.height > window.innerHeight * 0.9;
  }).length;

  r.botones_chicos = [...document.querySelectorAll('button')].filter(b => {
    if (!vis(b) || b.closest('[data-testid="stToolbar"],[data-testid="stHeader"],[data-testid="stSidebarCollapseButton"]')) return false;
    const h = b.getBoundingClientRect().height;
    return h > 0 && h < 32 && (b.innerText || '').trim();
  }).map(b => (b.innerText || '').trim().slice(0, 40)).slice(0, 15);

  // Contraste WCAG del texto contra el primer fondo opaco hacia arriba.
  const rgb = c => (c.match(/[\d.]+/g) || []).map(Number);
  const lum = ([r, g, b]) => {
    const f = v => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  };
  const fondo = e => {
    for (let x = e; x; x = x.parentElement) {
      const c = rgb(getComputedStyle(x).backgroundColor);
      if (c.length >= 3 && (c.length < 4 || c[3] > 0.9)) return c.slice(0, 3);
    }
    return [255, 255, 255];
  };
  const vistos = new Set();
  r.contraste_bajo = [];
  for (const e of document.querySelectorAll('p, span, label, button, h1, h2, h3, h4, a, li, td')) {
    if (!vis(e)) continue;
    // El número sobre la bolita del slider se pinta encima de la barra
    // roja, no del fondo que se encuentra subiendo por el árbol: el
    // cálculo daría un contraste falso.
    if (e.closest('[data-testid="stSlider"]')) continue;
    // Un botón desactivado va en gris a propósito: las pautas de
    // contraste no aplican a controles desactivados.
    if (e.closest('button:disabled')) continue;
    const t = [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
    if (!t || vistos.has(t)) continue;
    const s = getComputedStyle(e);
    const a = lum(rgb(s.color).slice(0, 3)), b = lum(fondo(e));
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    if (ratio < 4.5) { vistos.add(t); r.contraste_bajo.push({texto: t.slice(0, 50), ratio: +ratio.toFixed(2), color: s.color}); }
    if (r.contraste_bajo.length >= 15) break;
  }

  const colores = {};
  for (const b of document.querySelectorAll('button')) {
    if (!vis(b)) continue;
    const c = getComputedStyle(b).backgroundColor;
    colores[c] = (colores[c] || 0) + 1;
  }
  r.colores_de_botones = colores;

  // Huecos grandes entre un elemento y el siguiente de una misma columna
  // (suelen ser contenedores escondidos o espaciadores que siguen ocupando
  // su sitio).
  r.huecos = [];
  for (const bloque of document.querySelectorAll('[data-testid="stMainBlockContainer"] [data-testid="stVerticalBlock"]')) {
    if (!vis(bloque)) continue;
    const hijos = [...bloque.children].filter(h => h.getBoundingClientRect().height > 0);
    for (let i = 1; i < hijos.length; i++) {
      const a = hijos[i - 1].getBoundingClientRect(), b = hijos[i].getBoundingClientRect();
      const hueco = Math.round(b.top - a.bottom);
      // Encima de una tabla el hueco es a propósito: en el teléfono deja
      // sitio a su barrita (lupa, descarga, pantalla completa).
      if (hijos[i].querySelector('[data-testid="stDataFrame"]')) continue;
      if (hueco > 40 && Math.abs(a.left - b.left) < 5)
        r.huecos.push({px: hueco, antes: (hijos[i - 1].innerText || '').trim().slice(0, 40),
                       despues: (hijos[i].innerText || '').trim().slice(0, 40)});
    }
    if (r.huecos.length >= 10) break;
  }
  return r;
}"""


async def capturar(pg, salida, nombre, modulo, pestana, informe):
    await quieta(pg)
    await pg.wait_for_timeout(700)
    slug = re.sub(r"[^a-z0-9]+", "_", f"{nombre}_{modulo}_{pestana}".lower())[:70].strip("_")
    archivo = salida / f"{slug}.png"
    medidas = await pg.evaluate(MEDIR)
    await captura_completa(pg, archivo)
    informe.append({"pantalla": nombre, "modulo": modulo, "pestana": pestana,
                    "captura": archivo.name, **medidas})


async def captura_completa(pg, archivo):
    """
    Captura de TODO el contenido, no solo de lo que cabe en la ventana.

    full_page=True no basta: Streamlit no deja crecer la página, desplaza
    dentro de su propio contenedor, y la captura salía cortada a la altura
    de la ventana (lo de más abajo nunca llegaba a revisarse). Se agranda
    la ventana hasta la altura del contenido, se captura y se devuelve a
    su tamaño.
    """
    vp = pg.viewport_size
    alto = await pg.evaluate("""() => {
        const m = document.querySelector('[data-testid="stMain"]');
        // Arriba del todo: si quedó desplazado, la captura empieza a media
        // pantalla y corta el título.
        if (m) m.scrollTop = 0;
        window.scrollTo(0, 0);
        return m ? m.scrollHeight : document.documentElement.scrollHeight;
    }""")
    alto = min(max(alto, vp["height"]), 12000)
    if alto > vp["height"]:
        await pg.set_viewport_size({"width": vp["width"], "height": alto})
        await quieta(pg, quietud=500, limite=6000)
    await pg.screenshot(path=str(archivo), full_page=True)
    if alto > vp["height"]:
        await pg.set_viewport_size(vp)
        await quieta(pg, quietud=400, limite=4000)


def modulos_a_recorrer():
    """Todos, o los que diga RECORRIDO_MODULOS (separados por coma): para
    mirar una sola pantalla después de un cambio sin recorrerlas todas."""
    import os
    pedidos = [m.strip() for m in os.environ.get("RECORRIDO_MODULOS", "").split(",") if m.strip()]
    return [m for m in MODULOS if not pedidos or any(x.lower() in m.lower() for x in pedidos)]


async def recorrer(p, url, salida, nombre, contexto, movil):
    nav = await p.chromium.launch(executable_path=exige_navegador())
    pg = await (await nav.new_context(**contexto)).new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
    await entrar(pg, url)
    informe = []
    for m in modulos_a_recorrer():
        if movil:
            abrir = pg.locator('[data-testid="stExpandSidebarButton"]')
            if await abrir.count():
                await abrir.first.click()
                await pg.wait_for_timeout(600)
        boton = pg.get_by_role("button", name=re.compile(re.escape(m)))
        if not await boton.count():
            continue
        await boton.first.click()
        await quieta(pg)
        if movil:
            cerrar = pg.locator('[data-testid="stSidebarCollapseButton"] button')
            if await cerrar.count() and await cerrar.first.is_visible():
                await cerrar.first.click()
                await pg.wait_for_timeout(600)
        pestanas = [(await t.inner_text()).strip() for t in await pg.get_by_role("tab").all()]
        if not pestanas:
            await capturar(pg, salida, nombre, m, "-", informe)
            continue
        for i, t in enumerate(pestanas):
            await pg.get_by_role("tab").nth(i).click()
            await capturar(pg, salida, nombre, m, t, informe)
            if "Nueva Venta" in t:
                # La pantalla más usada, pero vacía no se ve casi nada: se
                # carga un paciente (ficticio, de la base de prueba) para
                # ver el formulario de venta completo.
                caja = pg.get_by_label("🔍 Buscar paciente (cédula o nombre):")
                if await caja.count():
                    await caja.fill(PACIENTE_DE_PRUEBA)
                    await caja.press("Enter")
                    await capturar(pg, salida, nombre, m, f"{t} > con paciente", informe)
                    await caja.fill("")
                    await caja.press("Enter")
                    await quieta(pg)
            if "Buscar Factura" in t:
                for a in ATAJOS_FACTURA:
                    atajo = pg.locator(f".st-key-bf_ir_{a} button")
                    if await atajo.count():
                        await atajo.click()
                        await capturar(pg, salida, nombre, m, f"{t} > {a}", informe)
                        await atajo.click()      # tocarlo otra vez lo cierra
                        await quieta(pg)
    await nav.close()
    return {"pantallas": informe, "errores_js": errores}


async def main(url, salida):
    async with async_playwright() as p:
        pc = await recorrer(p, url, salida, "pc", {"viewport": {"width": 1440, "height": 900}}, False)
        movil = await recorrer(p, url, salida, "movil", dict(p.devices["iPhone 13"]), True)
    datos = {"pc": pc, "movil": movil}
    (salida / "informe.json").write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding="utf-8")
    for nombre, d in datos.items():
        print(f"== {nombre}: {len(d['pantallas'])} pantallas, errores js: {len(d['errores_js'])} ==")
        for r in d["pantallas"]:
            raro = [k for k in ("excepciones", "recuadros_vacios", "recuadros_pantalla_entera") if r[k]]
            if r["scroll_horizontal"] > 2:
                raro.append(f"scroll {r['scroll_horizontal']}px")
            if r["botones_chicos"]:
                raro.append(f"{len(r['botones_chicos'])} botones chicos")
            if r["huecos"]:
                raro.append(f"{len(r['huecos'])} huecos grandes")
            if r["contraste_bajo"]:
                raro.append(f"{len(r['contraste_bajo'])} textos con poco contraste")
            print(f"  {r['modulo']} › {r['pestana']}: {', '.join(raro) or 'ok'}")
    print(f"\nCapturas e informe.json en: {salida}")


if __name__ == "__main__":
    salida = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
        tempfile.mkdtemp(prefix="bv-visual-"))
    salida.mkdir(parents=True, exist_ok=True)
    with app_corriendo() as app:
        asyncio.run(main(app.url, salida.resolve()))
