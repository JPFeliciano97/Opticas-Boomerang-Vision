"""
El papel de la factura trae TODO lo que el PDF dice leer.

El fallo que esto caza: el PDF leia venta['observaciones'], el campo se
guardaba bien en la base, pero el diccionario que recibe el PDF de una
venta RECIEN creada no llevaba esa clave. Resultado: el recuadro OBS
salia en blanco justo en el papel que se le entrega al cliente, y bien
al reimprimir (ahi la venta se relee de la base).

No se comprueba un campo suelto: se comparan TODAS las claves que el
PDF lee contra las que el diccionario trae, y ademas se dibuja el PDF
de verdad para ver si el texto sale en el papel.
"""
import ast
import datetime
import pathlib
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (archivos_de_la_app, carpeta_salida,  # noqa: E402
                   fuente_app, ok, terminar)  # noqa: E402

src = fuente_app()

# 1. Que lee el PDF del diccionario de la venta
dibujo = re.search(r"def dibujar_media_carta\(.*?(?=\ndef )", src, re.S).group(0)
lee = set(re.findall(r"venta\.get\(\s*['\"]([a-z_]+)['\"]", dibujo))
lee |= set(re.findall(r"venta\[\s*['\"]([a-z_]+)['\"]\s*\]", dibujo))
print(f"  el PDF lee {len(lee)} campos de la venta")

# 2. Que trae el diccionario que se le pasa al crear la factura
m = re.search(r"\n(\s+)venta_data = \{(.*?)\n\1\}", src, re.S)
trae = set(re.findall(r"['\"]([a-z_]+)['\"]\s*:", m.group(2)))
print(f"  el diccionario de una venta nueva trae {len(trae)} campos")

faltan = sorted(lee - trae)
print()
ok("el PDF no lee ningun campo que el diccionario no traiga", not faltan,
   ("faltan: " + ", ".join(faltan)) if faltan else "")
ok("'observaciones' llega al PDF de la factura nueva", "observaciones" in trae)
ok("el recuadro OBS del PDF lee la venta, no la historia clinica",
   "venta.get('observaciones'" in dibujo or 'venta.get("observaciones"' in dibujo)

insert = re.search(
    r"supabase\.table\(\"ventas_facturacion\"\)\.insert\(\{.*?\n\s+\}\)", src, re.S)
ok("y se guarda en la base con el mismo valor",
   "obs_factura" in insert.group(0) if insert else False)

# 3. Y que el texto SALE de verdad en el papel, no solo que viaja.
print("\n  == el papel de verdad ==")
try:
    from fpdf import FPDF
except ImportError:
    ok("se pudo dibujar un PDF", False, "falta fpdf2 (pip install fpdf2)")
    terminar()

# Antes se nombraba a mano cada funcion que necesita dibujar_media_carta.
# Cada nombre que faltaba hacia reventar el exec, y un except se tragaba
# el error: la prueba decia "saltada" y seguia diciendo "todos pasan" sin
# haber dibujado nada. Ahora se traen TODAS las definiciones del archivo
# de una vez, leyendolo con ast, y no se ejecuta ni una linea de interfaz.
import base64  # noqa: E402
import calendar  # noqa: E402
import difflib  # noqa: E402
import html as _html  # noqa: E402
import io  # noqa: E402
import os  # noqa: E402
import unicodedata  # noqa: E402
import urllib.parse  # noqa: E402

# Se recorren TODOS los ficheros de la aplicacion, no solo app.py: al
# partirlo en modulos, funciones que dibujar_media_carta necesita
# (format_rx_ui, dp_para_imprimir...) se fueron a nucleo/ y aqui
# faltaban. La prueba lo caza al intentar dibujar el PDF de verdad.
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

ns = {"re": re, "os": os, "datetime": datetime.datetime,
      "timezone": datetime.timezone, "timedelta": datetime.timedelta,
      "time": datetime.time, "FPDF": FPDF, "unicodedata": unicodedata,
      "difflib": difflib, "calendar": calendar, "base64": base64, "io": io,
      "urllib": urllib, "_html": _html}
puestos = 0
for t in trozos:
    try:
        exec(t, ns)
        puestos += 1
    except Exception:
        pass   # lo que dependa de streamlit o de la base no hace falta aqui
print(f"  {puestos} de {len(trozos)} definiciones cargadas sin interfaz")
ok("dibujar_media_carta se pudo aislar", "dibujar_media_carta" in ns)

OBS = "LENTE DERECHO CON RAYON, EL CLIENTE LO ACEPTA"
try:
    pdf = FPDF(orientation="P", unit="mm", format="Letter")
    # Sin comprimir, para poder buscar el texto dentro del fichero sin
    # depender de que la maquina tenga pdftotext instalado.
    pdf.set_compression(False)
    pdf.add_page()
    ns["dibujar_media_carta"](
        pdf,
        {"documento": "1", "nombre_completo": "PACIENTE DE PRUEBA",
         "direccion": ""},
        {"rx_final_od": "N", "rx_final_oi": "N", "adicion": "", "dp": ""},
        {"numero_factura": "9999", "titular_nombre": "PACIENTE DE PRUEBA",
         "titular_doc": "1", "titular_tel": "3000000000",
         "descripcion": "LENTES", "subtotal": 1000, "descuento": 0,
         "total": 1000, "abono": 1000, "saldo": 0, "fecha_entrega": "",
         "altura_focal": "", "metodo_pago": "EFECTIVO", "av_od": "",
         "av_oi": "", "av_cerca_od": "", "av_cerca_oi": "",
         "observaciones": OBS},
        "COPIA CLIENTE")
    ruta = carpeta_salida() / "obs_en_papel.pdf"
    pdf.output(str(ruta))
    crudo = ruta.read_bytes()
    ok("la observacion aparece impresa en el papel",
       b"RAYON" in crudo.upper(), f"{len(crudo)} bytes de PDF")
    if shutil.which("pdftotext"):
        txt = subprocess.run(["pdftotext", str(ruta), "-"],
                             capture_output=True, text=True).stdout.upper()
        ok("y tambien al leer el PDF como lo leeria una persona",
           "RAYON" in txt, txt[:160].replace("\n", " "))
    else:
        print("  (sin pdftotext: se leyo el PDF en crudo, que basta)")
except Exception as e:
    # Saltarse esto es un FALLO, no un aviso: es la unica comprobacion
    # que mira el papel de verdad en vez del codigo fuente.
    ok("la observacion aparece impresa en el papel", False,
       f"no se pudo dibujar el PDF: {type(e).__name__}: {e}")

terminar()
