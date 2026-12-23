"""¿Se crea bien una factura nueva, y queda lista para imprimir sin
descargar nada?"""
import asyncio
import json
import re

from playwright.async_api import async_playwright




import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (quieta, app_lista, app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   exige_navegador, marco_de_impresion, ok,
                   pdf_para_imprimir, terminar, texto_de_pdf)

BASE = None
S = str(carpeta_salida())


def db():
    return datos_actuales()


async def escribir(pg, etiqueta, valor):
    inp = pg.locator(f'input[aria-label="{etiqueta}"]')
    if await inp.count() == 0:
        print(f"  !! no existe el campo {etiqueta!r}")
        return False
    await inp.first.fill(valor)
    await inp.first.press("Tab")
    await quieta(pg)
    return True


async def main():
    antes = {v["numero_factura"] for v in db()["ventas_facturacion"]}
    n_antes = len(antes)

    async with async_playwright() as pw:
        b = await pw.chromium.launch(
            executable_path=exige_navegador())
        ctx = await b.new_context(viewport={"width": 1400, "height": 1400})
        await ctx.add_init_script("""
            window.__printed = false;
            const o = window.print;
            window.print = function () {
                try { top.__anyPrint = (top.__anyPrint || 0) + 1; } catch (e) {}
                return o && o.apply(this, arguments);
            };
        """)
        pg = await ctx.new_page()
        err = []
        pg.on("pageerror", lambda e: err.append(str(e)))

        await pg.goto(URL, wait_until="networkidle")
        await app_lista(pg)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)

        # --- 1. buscar al paciente ---
        await escribir(pg, "🔍 Buscar paciente (cédula o nombre):", "1000000000")
        await quieta(pg)
        cuerpo = await pg.inner_text("body")
        ok("encuentra al paciente por su cedula",
           "Paciente Encontrado" in cuerpo, cuerpo[:150].replace("\n", " "))
        # La fórmula que va a salir, a la vista, con su fecha; si tiene más
        # de un año, que avise de que quizá toca examen nuevo.
        await pg.wait_for_timeout(1500)
        cuerpo = await pg.inner_text("body")
        import datetime as _dtm
        import re as _re
        _m = _re.search(r"Se usa la de su última consulta, el (\d\d)/(\d\d)/(\d{4})", cuerpo)
        ok("dice qué fórmula se usa y de cuándo", bool(_m) and "OD " in cuerpo,
           [l for l in cuerpo.splitlines() if "Se usa" in l][:1])
        if _m:
            _dias = (_dtm.date.today() - _dtm.date(int(_m[3]), int(_m[2]), int(_m[1]))).days
            ok("avisa de examen nuevo solo si la fórmula tiene más de un año",
               ("¿No le toca un examen nuevo" in cuerpo) == (_dias > 365), f"{_dias} días")

        # --- 2. número sugerido ---
        num_inp = pg.locator('input[aria-label="N° de Factura"]')
        sugerido = await num_inp.first.input_value() if await num_inp.count() else None
        print("· N° de factura sugerido:", sugerido)
        ok("propone un numero de factura", bool(sugerido), f"{sugerido!r}")
        ok("y no es uno que ya exista", sugerido not in antes,
           f"{sugerido!r} ya estaba: " + ("si" if "ya existe" in cuerpo else "no"))

        # --- 3. Rx del sistema (por defecto) y montura del paciente, para
        #        que la fórmula SÍ viaje a la factura y el inventario no se
        #        mezcle en la prueba. Ojo: hay dos opciones "No aplica" en
        #        la pantalla (origen de la Rx y montura); por eso se elige
        #        "Montura del Paciente", que es inequívoca.
        #        "Fórmula del Sistema" ya viene elegida y NO se toca: los
        #        st.pills se APAGAN al pulsar la opción ya activa.
        try:
            await pg.get_by_role("radio", name=re.compile("Montura del Paciente")).first.click()
            await quieta(pg)
        except Exception as e:
            print("  (no se pudieron elegir las opciones:", e, ")")
        try:
            await pg.get_by_role("combobox", name=re.compile("Formato de Impresión")).first.click()
            await pg.wait_for_timeout(900)
            await pg.get_by_role("option", name=re.compile("Adición")).first.click()
            await quieta(pg)
        except Exception as e:
            print("  (no se pudo elegir el formato de impresión:", e, ")")

        # --- 4. llenar la venta ---
        await escribir(pg, "Descripción final:", "LENTE PROGRESIVO ANTIRREFLEJO + MONTURA DEL PACIENTE")
        await escribir(pg, "Valor Subtotal ($)", "500000")
        await escribir(pg, "Abono Inicial ($)", "200000")

        cuerpo = await pg.inner_text("body")
        for et in ("Subtotal", "Total a Pagar", "Abono", "Saldo"):
            m = re.search(re.escape(et) + r"\s*\$?\s*([\d.,\-]+)", cuerpo)
            print(f"· en pantalla {et:14} = {m.group(1) if m else '?'}")

        # --- 5. generar ---
        btn = pg.get_by_role("button", name=re.compile("Generar Factura y Órdenes"))
        ok("el boton de generar la factura esta listo",
           await btn.count() > 0 and await btn.first.is_enabled())
        await btn.first.click()
        await quieta(pg)

        exc = await pg.locator('[data-testid="stException"]').all_inner_texts()
        cuerpo = await pg.inner_text("body")
        for frase in ("Venta registrada", "Error técnico BD", "Descargar Factura",
                      "listas para imprimir"):
            print(f"    pantalla dice {frase!r}: {'SI' if frase in cuerpo else 'no'}")
        ok("la venta no revienta", not exc, str(exc)[:200])
        ok("sin errores de javascript", not err, str(err[:2]))
        ok("la pantalla confirma que la venta se registro",
           "Venta registrada" in cuerpo)
        ok("y no muestra un error de base de datos",
           "Error técnico BD" not in cuerpo)

        # --- 6. el papel que se imprime tras la venta ---
        #        La factura no se dibuja como HTML: se arma un PDF y se
        #        mete en un visor. Se lee ESE PDF, el que sale impreso.
        marco = await marco_de_impresion(pg)
        ok("tras la venta queda el boton de imprimir listo",
           marco is not None)

        # Los dos botones de la factura recien hecha, uno al lado del
        # otro: imprimir y descargar. Antes habia ademas un visor con el
        # PDF incrustado, que en Chrome y en Brave salia como un cuadro
        # gris que decia "bloqueado" -- ese es el motivo de que ya no
        # este, y de que esta prueba vigile que no vuelva.
        ok("y NO hay ningun PDF incrustado que pueda salir bloqueado",
           marco is None or await marco.locator("#visor").count() == 0)
        ok("el boton de descargar esta al lado",
           await pg.get_by_role("button", name=re.compile("Descargar PDF")).count() > 0
           or await pg.get_by_text("Descargar PDF").count() > 0)
        # El comprobante para el cliente, por WhatsApp: lo que pagó, lo
        # que debe y cuándo están sus gafas.
        import urllib.parse as _up
        _wa = pg.get_by_role("link", name=re.compile("Enviar el comprobante por WhatsApp"))
        _msg = _up.unquote(await _wa.first.get_attribute("href") or "") if await _wa.count() else ""
        ok("ofrece mandarle el comprobante por WhatsApp",
           _msg.startswith("https://wa.me/57") and "Gracias por tu compra" in _msg
           and "total $500.000, abonaste $200.000" in _msg
           and "Queda un saldo de $300.000" in _msg and " a las " in _msg and ".." not in _msg, _msg)
        await pg.screenshot(path=f"{S}/factura_recien_hecha.png", full_page=True)
        papel = await pdf_para_imprimir(pg, guardar_en=f"{S}/factura_nueva.pdf")
        ok("y lleva dentro el PDF de la factura", bool(papel),
           f"{len(papel or b'')} bytes")
        if papel:
            txt = texto_de_pdf(papel)
            print("    copias en el papel:",
                  txt.count("COPIA CLIENTE"), "cliente /",
                  txt.count("COPIA ÓPTICA"), "óptica")
            ok("salen las dos copias",
               "COPIA CLIENTE" in txt and "COPIA ÓPTICA" in txt)
            faltan = [d for d in ("500.000", "200.000", "LENTE PROGRESIVO",
                                  "MARIA GOMEZ") if d not in txt]
            ok("el papel trae lo que se tecleo", not faltan,
               f"falta en el papel: {faltan}")
            # La formula de la historia esta en formato antiguo (+125 /
            # +250): la factura impresa tiene que reescribirla.
            ok("la graduacion se reescribe a formato legible (+1.25)",
               "+1.25" in txt, "sigue en crudo" if "+125" in txt else "")
            ok("y la adicion tambien (+2.50)", "+2.50" in txt)
            ok("no queda ningun '+125' en crudo", "+125" not in txt)
            m = re.search(r"OD:\s*(.+)", txt)
            print("    linea OD impresa:", m.group(1).strip() if m else "?")

        # --- 7. lo que quedó guardado ---
        d = db()
        nuevas = [v for v in d["ventas_facturacion"]
                  if v["numero_factura"] not in antes]
        print(f"\n=== GUARDADO ===  filas antes {n_antes} / ahora {len(d['ventas_facturacion'])}")
        ok("se guardo UNA factura nueva", len(nuevas) == 1,
           f"se guardaron {len(nuevas)}")
        for v in nuevas:
            for k in ("numero_factura", "paciente_documento", "titular_nombre",
                      "titular_doc", "titular_tel", "descripcion", "subtotal",
                      "descuento", "total", "abono", "saldo", "estado",
                      "estado_lab", "tipo_venta", "origen_rx", "metodo_pago",
                      "fecha_venta", "fecha_entrega", "rx_final_od",
                      "rx_final_oi", "adicion", "dp", "av_od", "montura_codigo"):
                print(f"   {k:20} = {v.get(k)!r}")
        if nuevas:
            v = nuevas[0]
            ok("con el paciente correcto",
               v.get("paciente_documento") == "1000000000",
               f"{v.get('paciente_documento')!r}")
            ok("con el subtotal que se tecleo", float(v.get("subtotal") or 0) == 500000,
               f"{v.get('subtotal')!r}")
            ok("con el abono que se tecleo", float(v.get("abono") or 0) == 200000,
               f"{v.get('abono')!r}")
            ok("y el saldo bien calculado (500.000 - 200.000)",
               float(v.get("saldo") or 0) == 300000, f"{v.get('saldo')!r}")
            ok("la graduacion viaja a la factura",
               bool((v.get("rx_final_od") or "").strip()),
               f"od={v.get('rx_final_od')!r}")
            ok("queda en estado activa",
               (v.get("estado") or "").upper().startswith("ACTIV"),
               f"{v.get('estado')!r}")

        movs = [m for m in d.get("movimientos_inventario", [])
                if nuevas and m.get("numero_factura") == nuevas[0]["numero_factura"]]
        print("· movimientos de inventario de esta factura:", len(movs))
        # Se eligio "Montura del Paciente" a proposito: no se descuenta
        # ninguna montura del inventario.
        ok("con montura del paciente no se toca el inventario",
           len(movs) == 0, f"{len(movs)} movimientos")

        await pg.screenshot(path=f"{S}/prueba_crear.png", full_page=True)
        await b.close()


# La factura propone la historia MÁS RECIENTE del paciente. Para probar
# que una fórmula en el formato antiguo (+125 / +250) se reescribe al
# imprimirla, esa historia tiene que ser la última: en la base de prueba
# es de 2019 y hay otra de 2023, así que en una copia se le pone fecha
# posterior.
import tempfile  # noqa: E402

from comun import DATOS  # noqa: E402

with tempfile.TemporaryDirectory() as _carpeta:
    _db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for _h in _db["historias_clinicas"]:
        if _h.get("id_consulta") == 9002:
            _h["fecha"] = "2026-11-20T10:00:00-05:00"
    BASE = pathlib.Path(_carpeta) / "formula_antigua_reciente.json"
    BASE.write_text(json.dumps(_db, ensure_ascii=False), encoding="utf-8")
    with app_corriendo(BASE) as app:
        URL = app.url
        asyncio.run(main())
terminar()