"""
El NaN de pandas no puede acabar siendo un laboratorio llamado "NAN".

En la grafica de proveedores salia una barra "NAN" con 4.403 facturas:
eran las facturas SIN laboratorio, que pandas devuelve como NaN y el
codigo convertia a texto. Ademas la cobertura decia "8 de 8 asignadas"
cuando en realidad habia 4 sin asignar.
"""
import pathlib
import sys

import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar  # noqa: E402

normalizar_lab = funciones_de_app(["normalizar_lab"])["normalizar_lab"]

print("== lo vacio se queda vacio ==")
# pd.NA tambien: no es un float, asi que una comprobacion de
# isinstance(x, float) lo dejaba pasar y reventaba.
for v in (float("nan"), None, "", "   ", pd.NA, pd.NaT):
    try:
        r = normalizar_lab(v)
    except Exception as e:
        r = f"EXCEPCION {e}"
    ok(f"{v!r} -> cadena vacia", r == "", f"dio {r!r}")

print("\n== lo que SI es un laboratorio sigue igual ==")
for v, esperado in (("falcon", "FALCON"), ("  FALCON  ", "FALCON"),
                    ("CERLENS", "CERLENTS"), ("Cerléntes", "CERLENTS"),
                    ("ZEISS", "ZEISS")):
    r = normalizar_lab(v)
    ok(f"{v!r} -> {esperado!r}", r == esperado, f"dio {r!r}")

print("\n== la grafica, con una columna como la real ==")
# Mismo filtro que usa la pantalla: _lab != ""
df = pd.DataFrame({"laboratorio": ["FALCON", None, float("nan"), "falcon",
                                   "", "ZEISS", None, "CERLENS"]})
df["_lab"] = df["laboratorio"].apply(normalizar_lab)
asignadas = df[df["_lab"] != ""]
cuenta = asignadas["_lab"].value_counts().to_dict()
print(f"  barras que saldrian: {cuenta}")
ok("no hay ninguna barra llamada NAN", "NAN" not in cuenta, str(cuenta))
ok("tampoco una vacia", "" not in cuenta, str(cuenta))
ok("FALCON junta sus dos formas", cuenta.get("FALCON") == 2, str(cuenta))
ok("quedan solo los 3 laboratorios de verdad", len(cuenta) == 3, str(cuenta))
ok("la cobertura ya no miente",
   len(asignadas) == 4 and len(df) == 8,
   f"{len(asignadas)} de {len(df)} con laboratorio -- antes los 4 vacios "
   f"contaban como asignados y decia 8 de 8")

terminar()
