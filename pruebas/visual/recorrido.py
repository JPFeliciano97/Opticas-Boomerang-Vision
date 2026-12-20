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
           "Pagos a Laboratorios", "Inventario", "Analítica", "CRM", "Configuración"]
ATAJOS_FACTURA = ["cobrar", "editar", "reimprimir", "anular"]

MEDIR = r"""() => {
  const r = {};
  const vis = e => e.offsetParent !== null && e.getBoundingClientRect().width > 0;
  r.scroll_horizontal = document.documentElement.scrollWidth - window.innerWidth;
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
    if (!vis(b) || b.closest('[data-testid="stToolbar"],[data-testid="stHeader"]')) return false;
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
  return r;
}"""


async def capturar(pg, salida, nombre, modulo, pestana, informe):
    await quieta(pg)
    await pg.wait_for_timeout(700)
    slug = re.sub(r"[^a-z0-9]+", "_", f"{nombre}_{modulo}_{pestana}".lower())[:70].strip("_")
    archivo = salida / f"{slug}.png"
    await pg.screenshot(path=str(archivo), full_page=True)
    informe.append({"pantalla": nombre, "modulo": modulo, "pestana": pestana,
                    "captura": archivo.name, **await pg.evaluate(MEDIR)})


async def recorrer(p, url, salida, nombre, contexto, movil):
    nav = await p.chromium.launch(executable_path=exige_navegador())
    pg = await (await nav.new_context(**contexto)).new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)[:200]))
    await entrar(pg, url)
    informe = []
    for m in MODULOS:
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
