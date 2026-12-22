"""
El formato de control de calidad del mes (Dirección Científica › Control
de calidad): un trabajo por renglón, casi todo solo.

  · Fecha de ingreso = el día que el lente llegó a la óptica (Res. 4396,
    8.2 c), del historial de estados; de salida = el día que se entregó.
    Lo que sigue en el laboratorio no tiene ninguna; un lente que llegó
    sin el paso anotado, la de la venta. La fórmula y el laboratorio, los
    de la factura; el registro sanitario, el del laboratorio («PENDIENTE»
    si no se ha anotado).
  · El material viene sugerido de la descripción de la factura («POLY» →
    Policarbonato, «1,60» → 1.60).
  · El lote y el material se escriben ahí mismo o en la ventana del
    control de calidad de Control de Trabajos, y lo de un lado aparece en
    el otro (es la misma fila).
  · La lensometría es, por defecto, la misma fórmula solicitada; si el
    lente midió distinto, se corrige ahí mismo y se guarda.
  · «Aprobado» pide el lote y que el lente haya llegado.
  · Se descarga en PDF (15 por hoja) y en Excel.
  · El Tablero avisa de los laboratorios sin registro sanitario anotado
    con trabajos en el mes (en el formato saldrían «PENDIENTE»).
"""
import ast
import asyncio
import io
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import openpyxl
from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, entrar, exige_navegador,  # noqa: E402
                   ok, quieta, terminar, texto_de_pdf)

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()
MES = HOY.strftime("%Y-%m")
REGISTRO = "INVIMA 2019DM-0012345"
# (factura, estado, hora de la venta, laboratorio, descripción)
TRABAJOS = (("F2702", "Recibido en Óptica", "09", "FALCON", "LENTES POLY AR BLUE"),
            ("F2701", "En Laboratorio", "10", "FALCON", "LENTES CR BLANCO"),
            ("F2703", "Entregado", "11", "QARZO", "MONTURA REF. DZM110"),
            ("F2706", "Recibido en Óptica", "12", "FALCON", "LENTES 1,60 AR"))


# Los anchos de las columnas en pantalla, tal como los pone la app: con
# ellos se sabe dónde hacer clic en la tabla (se dibuja en un lienzo).
_FUENTE = (pathlib.Path(__file__).resolve().parents[2] / "app.py").read_text(encoding="utf-8")
ANCHOS = ast.literal_eval(next(
    ast.get_source_segment(_FUENTE, n.value) for n in ast.parse(_FUENTE).body
    if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "ANCHOS_FORMATO_CC"))


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for l in db["laboratorios"]:
        l["registro_sanitario"] = REGISTRO if l["nombre"] == "FALCON" else None
    datos = {fac: (est, hora, lab, desc) for fac, est, hora, lab, desc in TRABAJOS}
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] in datos:
            est, hora, lab, desc = datos[v["numero_factura"]]
            v.update(estado_lab=est, laboratorio=lab, descripcion=desc,
                     fecha_venta=f"{HOY.isoformat()}T{hora}:00:00-05:00",
                     fecha_entrega=f"{(HOY + timedelta(days=3)).isoformat()} 17:30",
                     rx_final_od="-2.00 -1.00 x 10°", rx_final_oi="-1.75", adicion="+2.00")
        elif v.get("tipo_venta") == "GAFAS":
            # Que en el mes estén solo los cuatro trabajos de la prueba.
            v["fecha_venta"] = "2020-01-10T10:00:00-05:00"
    # F2706: el lote ya se anotó antes de revisar el lente.
    db["control_calidad"] = [{"id": 1, "numero_factura": "F2706", "laboratorio": "FALCON",
                              "lote": "L-PRE", "material": None, "resultado": None,
                              "nombre_comercial": None, "fabricante": None,
                              "fecha": f"{HOY.isoformat()}T08:00:00-05:00"}]
    # Cuándo llegaron y cuándo se entregó, en el historial de estados.
    # F2706 llegó sin el paso anotado (como los de antes del historial).
    def _paso(fac, paso, dia, hora):
        return {"tabla": "ventas_facturacion", "registro": fac, "campo": "estado_lab",
                "antes": None, "despues": paso, "usuario": "Dr. Mateo F.",
                "cuando": f"{dia.isoformat()}T{hora}:00-05:00"}
    db.setdefault("historial_cambios", []).extend([
        _paso("F2702", "Recibido en Óptica", HOY - timedelta(days=1), "10:00"),
        _paso("F2703", "Recibido en Óptica", HOY - timedelta(days=2), "16:00"),
        _paso("F2703", "Entregado", HOY, "09:30")])
    # El domicilio de un fabricante ya anotado (inventado).
    db["configuracion"].append({"clave": "fabricantes_lentes",
                                "valor": json.dumps({"ESSILOR": "CALLE FALSA 123, BOGOTÁ"})})
    ruta = pathlib.Path(carpeta) / "formato.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def cerrar_ventana(pg):
    """Cierra la ventana (st.dialog) con su «×», como se haría a mano."""
    if await pg.get_by_role("dialog").count():
        await pg.get_by_role("dialog").get_by_role("button", name=re.compile("Close|Cerrar")).first.click()
        await quieta(pg)


async def texto(pg):
    return (await pg.inner_text('[data-testid="stMain"]')).replace("**", "")


async def filas_tabla(pg):
    """Lo que dice cada renglón de la tabla (se lee de su versión accesible)."""
    return await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
        .filter(g => g.getBoundingClientRect().height > 10)
        .flatMap(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
            Array.from(f.querySelectorAll('[role="gridcell"]')).map(x => x.getAttribute('aria-label') || x.innerText).join(' ¦ ')))""")


async def clic_celda(pg, renglon, columna, veces=1):
    """Clic en el centro de la celda (renglón desde 1, columna por su nombre)."""
    lienzo = pg.locator(f".st-key-dc_cc_editor_{MES} canvas").first
    await lienzo.scroll_into_view_if_needed()
    await pg.wait_for_timeout(400)
    caja = await lienzo.bounding_box()
    x = 0
    for nombre, ancho in ANCHOS:
        if nombre == columna:
            x += ancho / 2
            break
        x += ancho
    for _ in range(veces):
        await pg.mouse.click(caja["x"] + x, caja["y"] + 35 + 35 * (renglon - 1) + 17)
        await pg.wait_for_timeout(500)


async def escribir_lote(pg, renglon, lote):
    """Dos clics abren la celda; se escribe y se confirma con Enter."""
    await clic_celda(pg, renglon, "Lote", veces=2)
    await pg.keyboard.type(lote, delay=60)
    await pg.keyboard.press("Enter")
    await quieta(pg)


async def guardar(pg):
    boton = pg.locator(".st-key-dc_cc_guardar button")
    hay = await boton.count() == 1
    if hay:
        await boton.click()
        await quieta(pg)
    return hay


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 2400, "height": 1300}, accept_downloads=True)
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        lateral = pg.locator('[data-testid="stSidebar"]')

        print("== en Control de Trabajos: la ventana del control de calidad ==")
        await lateral.get_by_role("button", name=re.compile("Control de Trabajos")).click()
        await quieta(pg)
        caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
        await caja.fill("F2706")
        await caja.press("Enter")
        await quieta(pg)
        await pg.locator(".st-key-cc_abrir_F2706 button").first.click()
        await quieta(pg)
        ventana = pg.get_by_role("dialog")
        ok("la ventana trae el lote anotado antes",
           await ventana.locator(".st-key-ccd_lote_F2706 input").input_value() == "L-PRE")
        ok("y el material de la factura («1,60»)",
           await ventana.locator(".st-key-ccd_mat_F2706 input").input_value() == "1.60")
        await ventana.locator(".st-key-ccd_cumple_F2706 button").first.click()
        await quieta(pg)
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2706"]
        ok("«Cumple» completa esa misma fila, no abre otra",
           len(cc) == 1 and cc[0].get("resultado") == "CUMPLE" and cc[0].get("lote") == "L-PRE"
           and cc[0].get("material") == "1.60" and cc[0].get("registro_sanitario") == REGISTRO, str(cc))
        ok("y la ventana se cierra", await pg.get_by_role("dialog").count() == 0)
        await caja.fill("F2706")
        await caja.press("Enter")
        await quieta(pg)
        t = await texto(pg)
        ok("la tarjeta dice el lente y que cumple", "1.60 · lote L-PRE" in t and "Control: cumple" in t, t[-600:])
        await pg.locator(".st-key-cc_abrir_F2706 button").first.click()
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("dialog").locator(".st-key-cc_pdf_F2706 button").click()
        papel = texto_de_pdf(pathlib.Path(await (await espera.value).path()).read_bytes())
        ok("y desde la ventana sale el formato de ese trabajo", "Material" in papel and "1.60" in papel)
        await cerrar_ventana(pg)

        print("\n== en el laboratorio, el control espera ==")
        await caja.fill("F2701")
        await caja.press("Enter")
        await quieta(pg)
        b = pg.locator(".st-key-cc_abrir_F2701 button").first
        ok("aun en el laboratorio, el control se hace al llegar el lente",
           await b.is_disabled() and "al llegar el lente" in await b.inner_text())
        ok("y sin tocar nada no sale «Guardar»", await pg.locator(".st-key-btn_est_F2701 button").count() == 0)

        print("\n== la pestaña del formato ==")
        await lateral.get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        _tab = (await pg.inner_text('[data-testid="stMain"]')).replace("**", "")
        ok("el Tablero avisa del registro sanitario que falta, por laboratorio (QARZO no lo tiene)",
           "1 trabajo sale con el registro sanitario «PENDIENTE»: QARZO (1)" in _tab,
           _tab[_tab.find("pendiente"):][:900])
        await pg.get_by_role("tab", name=re.compile("Calidad")).click()
        await quieta(pg)
        filas = await filas_tabla(pg)
        (carpeta_salida() / "formato_calidad_tabla.txt").write_text("\n".join(filas), encoding="utf-8")
        f1 = next((f for f in filas if "F2702" in f), "")
        f3 = next((f for f in filas if "F2703" in f), "")
        f4 = next((f for f in filas if "F2706" in f), "")
        f2 = next((f for f in filas if "F2701" in f), "")
        ok("un renglón por trabajo del mes", sum(1 for f in filas if re.search(r"F27\d\d", f)) == 4,
           "\n".join(filas[:6]))
        ok("ingreso = el día que llegó; sin entregar, sin salida (ni la venta ni la entrega acordada)",
           f1.startswith((HOY - timedelta(days=1)).strftime("%d/%m/%Y") + " ¦  ¦")
           and (HOY + timedelta(days=3)).strftime("%d/%m/%Y") not in f1, f1)
        ok("entregado: llegó y salió", f3.startswith(
            f"{(HOY - timedelta(days=2)):%d/%m/%Y} ¦ {HOY:%d/%m/%Y} ¦"), f3)
        ok("la fórmula de la factura, con la adición", "OD -2.00 -1.00 x 10° / OI -1.75 / ADD +2.00" in f1, f1)
        ok("el laboratorio y su registro sanitario", "FALCON" in f1 and REGISTRO in f1, f1)
        ok("sin registro anotado en el laboratorio: PENDIENTE", "QARZO" in f3 and "PENDIENTE" in f3, f3)
        ok("el material, sugerido de la descripción («POLY»)", "Policarbonato" in f1, f1)
        ok("la lensometría ya es la fórmula solicitada, aun sin aprobar",
           f1.count("OD -2.00 -1.00 x 10° / OI -1.75 / ADD +2.00") == 2
           and f3.count("OD -2.00 -1.00 x 10° / OI -1.75 / ADD +2.00") == 2, f1)
        ok("el material sugerido de la factura («CR» → 1.56)", "1.56" in f2, f2)
        ok("lo aprobado en Control de Trabajos aparece aquí, con la lensometría",
           "L-PRE" in f4 and f4.count("OD -2.00 -1.00 x 10°") == 2, f4)

        print("\n== escribir el lote y aprobar ==")
        await escribir_lote(pg, 1, "l-77")
        ok("al escribir el lote aparece «Guardar»", await guardar(pg))
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2702"]
        ok("se guarda el lote con el material sugerido, todavía sin aprobar",
           len(cc) == 1 and cc[0].get("lote") == "L-77" and cc[0].get("material") == "Policarbonato"
           and not cc[0].get("resultado"), str(cc))

        await clic_celda(pg, 2, "Aprobado")
        await quieta(pg)
        await guardar(pg)
        ok("un trabajo que sigue en el laboratorio no se aprueba",
           "todavía no ha llegado del laboratorio" in await texto(pg)
           and not [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2701" and c.get("resultado")])
        await clic_celda(pg, 2, "Aprobado")
        await quieta(pg)

        await clic_celda(pg, 1, "Aprobado")
        await quieta(pg)
        ok("al marcar «Aprobado» aparece «Guardar»", await guardar(pg))
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2702"]
        ok("queda aprobado en la misma fila, con quién y el registro sanitario",
           len(cc) == 1 and cc[0].get("resultado") == "CUMPLE" and cc[0].get("verificado_por") == "Dr. Mateo F."
           and cc[0].get("registro_sanitario") == REGISTRO and cc[0].get("lote") == "L-77", str(cc))
        f1 = next((f for f in await filas_tabla(pg) if "F2702" in f), "")
        ok("y la lensometría es la fórmula solicitada", f1.count("OD -2.00 -1.00 x 10° / OI -1.75 / ADD +2.00") == 2, f1)

        print("\n== el nombre comercial del lente y su fabricante (Res. 4396, 8.2) ==")
        await clic_celda(pg, 1, "Nombre comercial", veces=2)
        await pg.keyboard.type("crizal sapphire", delay=40)
        await pg.keyboard.press("Enter")
        await quieta(pg)
        await clic_celda(pg, 1, "Fabricante", veces=2)
        await pg.wait_for_timeout(500)
        await pg.get_by_role("option", name="ESSILOR", exact=True).click()
        await quieta(pg)
        ok("al escribirlos aparece «Guardar»", await guardar(pg))
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2702"]
        ok("se guardan con el trabajo, que sigue aprobado", len(cc) == 1
           and cc[0].get("nombre_comercial") == "CRIZAL SAPPHIRE" and cc[0].get("fabricante") == "ESSILOR"
           and cc[0].get("resultado") == "CUMPLE", str(cc))
        ok("el fabricante tiene su domicilio: no lo pide", "falta el de" not in await texto(pg))

        print("\n== corregir la lensometría ==")
        await clic_celda(pg, 3, "Lensometría", veces=2)
        await pg.keyboard.press("Control+A")
        await pg.keyboard.type("OD -2.00 -0.75 x 10° / OI -1.75 / ADD +2.00", delay=30)
        await pg.keyboard.press("Enter")
        await quieta(pg)
        ok("al corregirla aparece «Guardar»", await guardar(pg))
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2703"]
        ok("se guarda lo que midió el lente", len(cc) == 1
           and cc[0].get("lensometria") == "OD -2.00 -0.75 x 10° / OI -1.75 / ADD +2.00"
           and not cc[0].get("resultado"), str(cc))
        f3 = next((f for f in await filas_tabla(pg) if "F2703" in f), "")
        ok("y la tabla la muestra", "OD -2.00 -0.75 x 10°" in f3, f3)
        ok("la de los demás sigue siendo la fórmula (no se guarda)",
           not [c for c in app.tabla("control_calidad") if c.get("lensometria") and c["numero_factura"] != "F2703"])

        print("\n== un lente fuera de tolerancia no se aprueba ==")
        t = await texto(pg)
        ok("avisa que ese lente no cumple la fórmula, y en qué",
           "1 lente no cumple la fórmula" in t and "#F2703" in t
           and "OD cilindro: pedido -1.00 D, medido -0.75 D (tolerancia ±0.13 D)" in t, t[-1500:])
        await escribir_lote(pg, 3, "l-99")
        await clic_celda(pg, 3, "Aprobado")
        await quieta(pg)
        await guardar(pg)
        t = await texto(pg)
        ok("al aprobarlo, no deja: dice por qué y qué hacer",
           "#F2703: no se puede aprobar, el lente no cumple la fórmula" in t
           and "Control de Trabajos (❌ No cumple)" in t, t[-1500:])
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2703"]
        ok("y no queda aprobado", len(cc) == 1 and not cc[0].get("resultado"), str(cc))
        await clic_celda(pg, 3, "Aprobado")
        await quieta(pg)
        ok("sin marcar «Aprobado», el lote sí se guarda", await guardar(pg))
        cc = [c for c in app.tabla("control_calidad") if c["numero_factura"] == "F2703"]
        ok("con la lensometría que midió", len(cc) == 1 and cc[0].get("lote") == "L-99"
           and not cc[0].get("resultado") and "-0.75 x 10°" in str(cc[0].get("lensometria")), str(cc))

        print("\n== para imprimir y archivar ==")
        # El clic de descarga vuelve a cargar la app: se espera a que
        # acabe antes del siguiente, o ese clic se pierde (pasó en el CI).
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.locator(".st-key-dc_desc_formato_cc button").click()
        papel = texto_de_pdf(pathlib.Path(await (await espera.value).path()).read_bytes())
        (carpeta_salida() / "formato_calidad.txt").write_text(papel, encoding="utf-8")
        for que, buscado in (("el título", "FORMATO DE CONTROL DE CALIDAD"), ("la hoja", "Hoja 1 de 1"),
                             ("las columnas", "LENSOMETRÍA"), ("el lote", "L-77"),
                             ("el material", "Policarbonato"), ("el registro sanitario", REGISTRO),
                             ("lo pendiente", "PENDIENTE"),
                             ("la lensometría corregida", "-0.75 x 10°"),
                             ("el total", "Total: 4 trabajo(s) · 2 aprobado(s) · 2 sin aprobar"),
                             ("la firma del director", "T.P. 1022396649"),
                             ("el criterio de aprobación", "Criterio de aprobación"),
                             ("el nombre comercial", "CRIZAL SAPPHIRE"),
                             ("el fabricante con su domicilio", "ESSILOR, CALLE FALSA 123, BOGOTÁ"),
                             ("las tolerancias", "adición ±0,12 D")):
            ok(f"el PDF trae {que}", buscado in papel, papel[:400] if que == "el título" else "")
        # El clic de descarga vuelve a cargar la app: se espera a que
        # acabe antes del siguiente, o ese clic se pierde (pasó en el CI).
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.locator(".st-key-dc_desc_formato_cc_xlsx button").click()
        libro = openpyxl.load_workbook(io.BytesIO(pathlib.Path(await (await espera.value).path()).read_bytes()))
        hoja = libro[libro.sheetnames[0]]
        cab = [c.value for c in hoja[1]]
        filas_x = [dict(zip(cab, r)) for r in hoja.iter_rows(min_row=2, values_only=True)]
        ok("el Excel con las columnas del formato", cab[:13] == [
            "Fecha ingreso", "Fecha de salida", "Factura", "Fórmula solicitada", "Laboratorio",
            "Nombre comercial", "Fabricante", "Domicilio del fabricante",
            "Registro sanitario", "Lote", "Lensometría", "Material", "Aprobado"], str(cab))
        ok("con el fabricante y su domicilio", any(
            f.get("Fabricante") == "ESSILOR" and f.get("Domicilio del fabricante") == "CALLE FALSA 123, BOGOTÁ"
            and f.get("Nombre comercial") == "CRIZAL SAPPHIRE" for f in filas_x), str(filas_x[:1]))
        _d = lambda n: (HOY - timedelta(days=n)).strftime("%d/%m/%Y")
        fechas = {f.get("Factura"): (f.get("Fecha ingreso") or "", f.get("Fecha de salida") or "")
                  for f in filas_x}
        ok("las fechas: el día que llegó y el que se entregó; nada si sigue en el laboratorio; "
           "la venta si llegó sin el paso anotado",
           fechas == {"F2702": (_d(1), ""), "F2701": ("", ""), "F2703": (_d(2), _d(0)),
                      "F2706": (_d(0), "")}, str(fechas))
        ok("y lo aprobado dice SÍ", [f.get("Aprobado") for f in filas_x] == ["SÍ", "PENDIENTE", "PENDIENTE", "SÍ"],
           str([f.get("Aprobado") for f in filas_x]))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
