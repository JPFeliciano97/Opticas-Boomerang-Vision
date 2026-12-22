"""¿Se guarda bien la edición de una factura, y la Rx llega a la
historia clínica del examen correspondiente?"""
import asyncio
import json
import re

from playwright.async_api import async_playwright




import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_lista, abrir_accion_factura, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar, DATOS)
import tempfile  # noqa: E402


def _base():
    """La base de prueba, con F2700 vendida con descuento: el editor
    reescribía «subtotal = total» en cada guardado y el descuento ya no
    cuadraba en el papel."""
    datos = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in datos["ventas_facturacion"]:
        if v["numero_factura"] == "F2700":
            v.update(subtotal=500000, descuento=50000, total=450000)
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-editar-")) / "editar.json"
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    return ruta


BASE = _base()
S = str(carpeta_salida())


def db():
    return datos_actuales()


async def main():
    async with async_playwright() as pw:
        b = await pw.chromium.launch(
            executable_path=exige_navegador())
        pg = await b.new_page(viewport={"width": 1400, "height": 1300})
        err = []
        pg.on("pageerror", lambda e: err.append(str(e)))

        await pg.goto(URL, wait_until="networkidle")
        await app_lista(pg)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await abrir_accion_factura(pg, "editar")
        await quieta(pg)

        # Se elige con un botón "Editar" dentro de la tarjeta de cada factura
        botones = pg.get_by_role("button", name=re.compile("Editar"))
        elegido = None
        for i in range(await botones.count()):
            bt = botones.nth(i)
            if not await bt.is_visible():
                continue
            try:
                ctx = await bt.evaluate(
                    "e => { let p=e; for(let k=0;k<6&&p;k++){p=p.parentElement;"
                    " if(p && p.innerText && p.innerText.includes('Fac N')) return p.innerText;} return ''; }")
            except Exception:
                ctx = ""
            if "2700" in ctx:
                elegido = bt
                break
        ok("se encuentra la tarjeta de la factura F2700", elegido is not None,
           "sin tarjeta no hay nada que editar: mira la captura")
        if elegido is None:
            await pg.screenshot(path=f"{S}/prueba_editar.png", full_page=True)
            await b.close()
            return
        await elegido.click()
        await quieta(pg)

        cuerpo = await pg.inner_text("body")
        ok("se abre el formulario de edicion", "Editando Factura" in cuerpo)
        m = re.search(r"Aplicar también esta fórmula a la historia clínica "
                      r"del ([\d/]+)", cuerpo)
        print("· casilla de historia clínica:",
              f"SÍ → apunta al {m.group(1)}" if m else "NO aparece")
        # La casilla viene MARCADA a proposito: si se corrige la
        # graduacion de unas gafas, la historia del paciente tiene que
        # quedar igual que las gafas que se llevo. Se deja a la vista
        # para poder desmarcarla, pero lo normal es que se aplique.
        ok("ofrece aplicar la correccion tambien a la historia", m is not None)

        campos = await pg.evaluate("""() => {
            const r=[]; const vis=e=>e.offsetParent!==null;
            for (const w of document.querySelectorAll('[data-testid="stNumberInput"]')) {
                if(!vis(w)) continue;
                const l=w.querySelector('[data-testid="stWidgetLabel"]'), i=w.querySelector('input');
                if(l&&i) r.push({et:l.innerText.trim(), v:i.value});
            } return r; }""")
        print("· campos numéricos visibles:", [c["et"] for c in campos])

        et_od = next((c["et"] for c in campos
                      if "OD" in c["et"] and "sf" in c["et"]), None)
        antes_od = next((c["v"] for c in campos if c["et"] == et_od), None)
        print("· campo esfera OD:", et_od, "| valor actual:", antes_od)
        ok("el formulario trae el campo de la esfera del OD",
           et_od is not None, f"campos: {[c['et'] for c in campos]}")
        if et_od:
            inp = pg.locator(f'input[aria-label="{et_od}"]')
            await inp.fill("-2.25")
            await inp.press("Tab")
            await quieta(pg)

        guardar = pg.get_by_role("button", name=re.compile("Guardar Cambios"))
        ok("existe el boton de guardar los cambios", await guardar.count() > 0)
        await guardar.first.click()
        await quieta(pg)

        exc = await pg.locator('[data-testid="stException"]').all_inner_texts()
        cuerpo = await pg.inner_text("body")
        aviso = [l for l in cuerpo.split("\n") if "actualizada" in l.lower()]
        print("· mensaje en pantalla:", aviso[:2] if aviso else "(ninguno)")
        ok("la edicion no revienta", not exc, str(exc)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        # El aviso de "actualizada" es un st.toast y se desvanece en
        # unos segundos, asi que no se puede comprobar con una espera
        # fija: antes esto fallaba siempre. Lo que si se puede mirar es
        # que el formulario se cerro y que no quedo ningun error en
        # pantalla; que los datos se guardaron se comprueba abajo,
        # leyendo la base.
        errores_pantalla = [a for a in
                            await pg.locator('[data-testid="stAlert"]'
                                             ).all_inner_texts()
                            if "rror" in a or "⚠" in a]
        ok("no queda ningun error en pantalla", not errores_pantalla,
           str(errores_pantalla)[:200])
        ok("el formulario de edicion se cierra al guardar",
           "Editando Factura" not in cuerpo)

        d = db()
        f = [v for v in d["ventas_facturacion"] if v["numero_factura"] == "F2700"][0]
        h = [x for x in d["historias_clinicas"] if x.get("id_consulta") == 9001][0]
        print("\n=== DESPUÉS ===")
        print("  factura F2700  rx_od :", f.get("rx_final_od"))
        print("  factura F2700  total :", f.get("total"))
        print("  factura F2700  sello :", f.get("modificado_por"))
        print("  historia 9001  rx_od :", h.get("rx_final_od"))
        print("  historia 9001  adicion:", h.get("adicion"))
        print("  historia 9001  sello :", h.get("modificado_por"))

        ok("la correccion queda en la factura",
           "-2.25" in str(f.get("rx_final_od") or ""),
           f"od={f.get('rx_final_od')!r}")
        ok("corregir la fórmula no le toca el dinero: subtotal, descuento y total siguen",
           (f.get("subtotal"), f.get("descuento"), f.get("total")) == (500000, 50000, 450000),
           str((f.get("subtotal"), f.get("descuento"), f.get("total"))))
        ok("y queda el sello de quien la cambio",
           bool((f.get("modificado_por") or "").strip()),
           "sin sello no se sabe quien corrigio la factura")
        # La casilla venia marcada, asi que la correccion tiene que
        # haber llegado tambien a la historia: la graduacion de la
        # historia y la de las gafas que se llevo no pueden discrepar.
        ok("la correccion llega tambien a la historia clinica",
           "-2.25" in str(h.get("rx_final_od") or ""),
           f"historia od={h.get('rx_final_od')!r}")
        ok("y la historia tambien queda sellada",
           bool((h.get("modificado_por") or "").strip()),
           f"sello={h.get('modificado_por')!r}")
        await pg.screenshot(path=f"{S}/prueba_editar.png", full_page=True)
        await b.close()


with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()