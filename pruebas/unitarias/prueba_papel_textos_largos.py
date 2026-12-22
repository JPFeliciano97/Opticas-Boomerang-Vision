"""
En el papel, ningún texto se sale de su casilla.

cell() de fpdf no corta nada. Con una descripción de 105 letras (en la
base las hay; 1 de cada 20 pasa de 64) el texto quedaba encima de CANT.,
V.UNIT. y TOTAL y se salía de la hoja; una dirección larga se montaba
sobre la cédula, y en la orden del laboratorio un nombre largo tapaba
la etiqueta «C.C.» y la descripción, el precio.

Se dibujan la factura, la orden y la receta con textos así de largos y se revisa
CADA casilla que se pinta: el texto tiene que caber en su ancho.
"""
import ast
import base64
import calendar
import datetime
import difflib
import html as _html
import io
import os
import pathlib
import re
import sys
import unicodedata
import urllib.parse

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import archivos_de_la_app, ok, terminar, texto_de_pdf  # noqa: E402

from fpdf import FPDF  # noqa: E402
from fpdf.errors import FPDFUnicodeEncodingException  # noqa: E402

trozos = []
for archivo in archivos_de_la_app():
    fuente = archivo.read_text(encoding="utf-8")
    for nodo in ast.parse(fuente).body:
        if isinstance(nodo, (ast.FunctionDef, ast.ClassDef)):
            trozos.append(ast.get_source_segment(fuente, nodo))
        elif isinstance(nodo, ast.Assign):
            try:
                compile(ast.Expression(nodo.value), "<x>", "eval")
                trozos.append(ast.get_source_segment(fuente, nodo))
            except Exception:
                pass


class PapelQueMide(FPDF):
    """Un FPDF que anota cada casilla con texto que no le cabe."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.desbordes = []

    def cell(self, w=None, h=None, text="", *a, **k):
        texto = str(text or "")
        if w and texto and self.get_string_width(texto) > w - 2 * self.c_margin + 0.01:
            self.desbordes.append((round(w), texto[:50]))
        return super().cell(w, h, text, *a, **k)


ns = {"re": re, "os": os, "datetime": datetime.datetime, "timezone": datetime.timezone,
      "timedelta": datetime.timedelta, "time": datetime.time, "FPDF": PapelQueMide,
      "unicodedata": unicodedata, "difflib": difflib, "calendar": calendar,
      "base64": base64, "io": io, "urllib": urllib, "_html": _html,
      "FPDFUnicodeEncodingException": FPDFUnicodeEncodingException}
class _StFalso:
    """Lo único de streamlit que necesitan las funciones de dibujo: el
    decorador de caché, que aquí no hace nada."""
    @staticmethod
    def cache_data(*a, **k):
        return (lambda f: f) if not a or not callable(a[0]) else a[0]


ns["st"] = _StFalso()
ns["json"] = __import__("json")
for t in trozos:
    try:
        exec(t, ns)
    except Exception:
        pass
# La receta busca en usuarios_app quién atendió (su nombre completo y su
# tarjeta profesional). Aquí, una optómetra con un nombre bien largo.
ns["_filas_usuarios"] = lambda: [{"usuario": "52000111", "nombre": "Dra. Ana",
                                  "nombre_profesional": "ANA MARIA DE LOS ANGELES CASTAÑEDA VILLAMIZAR",
                                  "tarjeta_profesional": "52000111-9"}]
ok("las funciones de dibujo se pudieron aislar",
   "dibujar_media_carta" in ns and "dibujar_orden_laboratorio" in ns and "celda_ajustada" in ns)

NOMBRE = "MARIA DE LOS ANGELES RODRIGUEZ GUTIERREZ"          # 40 letras (el más largo: 38)
DESCRIPCION = ("LENTES PROGRESIVOS DIGITALES GAMMA ALTA ANTIRREFLEJO BLUE + FOTOSENSIBLE "
               "TRANSITIONS + MONTURA REF. DZM110")               # 105 letras, como la más larga
paciente = {"documento": "1020304050", "nombre_completo": NOMBRE,
            "direccion": "CALLE 123 SUR # 45-67 APTO 1203 TORRE 4 CONJUNTO LOS PINOS"}
historia = {"rx_final_od": "-3.25 -1.75 x 175°", "rx_final_oi": "-2.75 -2.00 x 5°",
            "adicion": "+2.50", "dp": "31/32"}
venta = {"numero_factura": "5612", "titular_nombre": NOMBRE, "titular_doc": "1020304050",
         "titular_tel": "3001234567", "descripcion": DESCRIPCION,
         "subtotal": 1730000, "descuento": 173000, "total": 1557000, "abono": 800000,
         "saldo": 757000, "fecha_entrega": "2026-12-23 17:30", "altura_focal": "18.5 MM",
         "metodo_pago": "BOLD", "av_od": "20/20", "av_oi": "20/25", "av_cerca_od": "J1",
         "av_cerca_oi": "J1",
         "observaciones": "LENTE DERECHO CON RAYON LEVE, EL CLIENTE LO ACEPTA Y FIRMA"}

for nombre_doc, dibujar, args in (
        ("la factura", "dibujar_media_carta", ("COPIA CLIENTE",)),
        ("la orden del laboratorio", "dibujar_orden_laboratorio", ("ADICIÓN (BIFOCAL/PROGRESIVO)",))):
    pdf = PapelQueMide(orientation="P", unit="mm", format="Letter")
    pdf.add_page()
    ns[dibujar](pdf, paciente, historia, venta, *args)
    ok(f"en {nombre_doc} ningún texto se sale de su casilla", not pdf.desbordes,
       str(pdf.desbordes[:4]))

detalles = {"tipo_lente": "BIFOCAL INVISIBLE", "filtro": "ANTIRREFLEJO + FOTOSENSIBLE",
            "uso": "PERMANENTE", "av_od": "20/20", "av_oi": "20/25",
            "prox_control": "EN UN AÑO O ANTES SI PRESENTA MOLESTIAS O DOLOR DE CABEZA"}
pdf = PapelQueMide(orientation="P", unit="mm", format="Letter")
pdf.add_page()
ns["dibujar_prescripcion_clinica"](pdf, paciente, dict(historia, observaciones="USO PERMANENTE"), detalles)
ok("en la receta ningún texto se sale de su casilla", not pdf.desbordes, str(pdf.desbordes[:4]))

pdf = PapelQueMide(orientation="P", unit="mm", format="Letter")
pdf.add_page()
ns["dibujar_prescripcion_clinica"](pdf, paciente, dict(historia, profesional_usuario="52000111"), detalles)
ok("ni con el nombre largo de la optómetra que atendió", not pdf.desbordes, str(pdf.desbordes[:4]))
prof = ns["profesional_de_la_receta"]({"profesional_usuario": "52000111"})
ok("la receta la firma quien atendió, con su tarjeta profesional",
   prof["nombre"].startswith("ANA MARIA") and prof["tarjeta"] == "52000111-9" and prof["documento"] == "52000111",
   str(prof))
ok("sin saber quién atendió, la firma el director, como siempre",
   ns["profesional_de_la_receta"]({})["firma"] == "Mateo F. Feliciano L.")
ok("ni si quien atendió no tiene su tarjeta anotada",
   ns["profesional_de_la_receta"]({"profesional_usuario": "otro"})["tarjeta"] == "1022396649")

print("\n== el listado de control de calidad ==")
fila = ("21/12/2026 17:30", "5612", NOMBRE, "CC 1020304050", "-3.25 -1.75 x 175°", "-2.75 -2.00 x 5°",
        "+2.50", "LABORATORIO OFTALMICO DEL SUR", "INVIMA 2019DM-0012345-R1", "L-2026-0457-AB",
        "NO CUMPLE", "EL EJE DEL OJO DERECHO LLEGÓ A 20 GRADOS Y SE PIDIÓ A 10", "Dra. Ana María")
datos = ns["pdf_listado_calidad"](tuple([fila] * 30), "Diciembre 2026", "{}")
paginas = datos.count(b"/Type /Page") - datos.count(b"/Type /Pages")
ok("30 controles, en 3 hojas de 14", paginas == 3, str(paginas))
pdf_l = PapelQueMide(orientation="L", unit="mm", format="Letter")
ns_l = dict(ns, FPDFLegible=lambda *a, **k: pdf_l)
exec(next(t for t in trozos if t.lstrip().startswith(("@st.cache_data(ttl=300, show_spinner=False, max_entries=20)\ndef pdf_listado_calidad",
                                                    "def pdf_listado_calidad"))), ns_l)
ns_l["pdf_listado_calidad"](tuple([fila] * 15), "Diciembre 2026", "{}")
ok("y en el listado ningún texto se sale de su casilla", not pdf_l.desbordes, str(pdf_l.desbordes[:4]))

print("\n== el formato de control de calidad del mes ==")
fila_f = ("21/12/2026", "24/12/2026", "5612", "OD -10.25 -2.50 x 175° / OI -9.75 -2.25 x 5° / ADD +3.00",
          "LABORATORIO OFTALMICO DEL SUR", ("HOYALUX ID MYSELF GEN 2 BLUECONTROL", "RODENSTOCK"),
          "INVIMA 2019DM-0012345-R1", "L-2026-0457-AB",
          "OD -10.25 -2.50 x 175° / OI -9.75 -2.25 x 5° / ADD +3.00", "Policarbonato", "SÍ")
FABS = '{"RODENSTOCK": "CARRERA 7 # 123-45 OFICINA 1201, EDIFICIO CENTRO EMPRESARIAL, BOGOTÁ D.C."}'
datos_f = ns["pdf_formato_calidad"](tuple([fila_f] * 31), "Diciembre 2026", "{}", fabricantes_json=FABS)
paginas_f = datos_f.count(b"/Type /Page") - datos_f.count(b"/Type /Pages")
ok("31 trabajos, en 3 hojas de 15", paginas_f == 3, str(paginas_f))
pathlib.Path(os.environ.get("BV_SALIDA_PAPEL", "/nonexistent")).is_dir() and (
    pathlib.Path(os.environ["BV_SALIDA_PAPEL"]) / "formato_calidad.pdf").write_bytes(datos_f)
pdf_f = PapelQueMide(orientation="L", unit="mm", format="Letter")
ns_f = dict(ns, FPDFLegible=lambda *a, **k: pdf_f)
exec(next(t for t in trozos if re.search(r"^def pdf_formato_calidad\(", t, re.M)), ns_f)
ns_f["pdf_formato_calidad"](tuple([fila_f] * 15), "Diciembre 2026", "{}", fabricantes_json=FABS)
ok("y en el formato ningún texto se sale de su casilla", not pdf_f.desbordes, str(pdf_f.desbordes[:4]))

print("\n== las letras que no son de la máquina de escribir ==")
# 1.025 facturas del cuaderno viejo traen la raya «—» en la descripción, y
# del teléfono llegan comillas “ ”, puntos suspensivos «…» y emojis. Con
# uno solo, el PDF entero no salía: esas facturas no se podían reimprimir.
RAYA = "MONTURA REF. X — LENTES “AR” … 50€ ’OK’ 😀"
venta_r = dict(venta, descripcion=RAYA, observaciones="ENTREGAR — SIN FALTA 👍")
paciente_r = dict(paciente, nombre_completo="ANA “LA FLACA” PÉREZ — 😀")
detalles_r = dict(detalles, prox_control="EN UN AÑO — O ANTES… 👀")
control_r = {"resultado": "NO CUMPLE", "lote": "L—12", "laboratorio": "LAB “SUR”",
             "motivo": "EL EJE LLEGÓ A 20° — SE PIDIÓ A 10… 😕", "verificado_por": "Dra. Ana"}
for nombre_doc, dibujar, args in (
        ("la factura", "dibujar_media_carta", (paciente_r, historia, venta_r, "COPIA CLIENTE")),
        ("la orden del laboratorio", "dibujar_orden_laboratorio",
         (paciente_r, historia, venta_r, "ADICIÓN (BIFOCAL/PROGRESIVO)")),
        ("la receta", "dibujar_prescripcion_clinica", (paciente_r, historia, detalles_r)),
        ("el control de calidad", "dibujar_control_calidad", (venta_r, control_r, paciente_r, {}))):
    pdf = ns["FPDFLegible"](orientation="P", unit="mm", format="Letter")
    pdf.add_page()
    try:
        ns[dibujar](pdf, *args)
        texto = texto_de_pdf(bytes(pdf.output()))
    except Exception as e:
        texto = f"NO SALIÓ: {type(e).__name__}: {e}"
    ok(f"{nombre_doc} sale con la raya «—», las comillas “ ” y los «…»",
       "—" in texto and "“" in texto and "…" in texto, texto[:300])
    ok(f"y en {nombre_doc} el emoji sale como «?», sin tumbar el papel",
       "?" in texto and "😀" not in texto and "👍" not in texto, texto[:300])
listado_r = ns["pdf_listado_calidad"](tuple([("21/12/2026", "5612", "ANA — 😀", "CC 1", "", "", "",
                                              "LAB “SUR”", "INVIMA …", "L—12", "CUMPLE", "", "Ana")] * 3),
                                      "Diciembre 2026 — 😀", "{}")
ok("y el listado de control de calidad también", "LAB “SUR”" in texto_de_pdf(listado_r))

print("\n== la casilla ajustada ==")
pdf = PapelQueMide(orientation="P", unit="mm", format="Letter")
pdf.add_page()
pdf.set_font("helvetica", "", 9)
ns["celda_ajustada"](pdf, 40, 6, "CORTO")
ok("un texto que cabe sale igual, con su letra", pdf.font_size_pt == 9 and not pdf.desbordes)
ns["celda_ajustada"](pdf, 40, 6, "X" * 200)
ok("uno imposible se recorta, no se sale", not pdf.desbordes, str(pdf.desbordes))
ok("y la letra vuelve a la de antes", pdf.font_size_pt == 9)

terminar()
