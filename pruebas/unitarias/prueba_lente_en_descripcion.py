"""
El tipo de lente en la descripción de la venta, a un toque.

Se pone o se cambia sin tocar la montura ni lo demás, y elegir la montura
después no borra el lente. Lo escrito a mano de otra forma no se pisa.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.frecuentes import con_montura, con_tipo_de_lente, textos_frecuentes, tipo_de_lente  # noqa: E402

M = "LENTES + MONTURA KRYSTAL REF. KNM28"
print("== poner el lente ==")
ok("en la de la app", con_tipo_de_lente(M, "blue") == "LENTES BLUE + MONTURA KRYSTAL REF. KNM28",
   con_tipo_de_lente(M, "blue"))
ok("cambia el que tuviera", con_tipo_de_lente("LENTES PROMO AR + MONTURA REF.", "FOTOSENSIBLE BLUE")
   == "LENTES FOTOSENSIBLE BLUE + MONTURA REF.")
ok("sin tocar lo de después", con_tipo_de_lente("LENTES AR + MONTURA X REF. 1 + KIT", "BLUE")
   == "LENTES BLUE + MONTURA X REF. 1 + KIT")
ok("en montura del paciente", con_tipo_de_lente("LENTES EN MONTURA DEL PACIENTE", "BLUE")
   == "LENTES BLUE EN MONTURA DEL PACIENTE")
ok("vacía", con_tipo_de_lente("", "BLUE") == "LENTES BLUE")
ok("de otra forma, lo antepone", con_tipo_de_lente("MONTURA FLEX", "BLUE") == "LENTES BLUE + MONTURA FLEX")

print("\n== leer el lente ==")
ok("«LENTES FOTOSENSIBLE BLUE + …» -> FOTOSENSIBLE BLUE",
   tipo_de_lente("Lentes  fotosensible blue + MONTURA REF.") == "FOTOSENSIBLE BLUE")
ok("sin lente, ''", tipo_de_lente(M) == "" and tipo_de_lente("TRASPASO MONTURA") == "")
ok("en montura del paciente", tipo_de_lente("LENTES BLUE EN MONTURA DEL PACIENTE") == "BLUE")
ok("los más vendidos salen de ahí",
   textos_frecuentes([tipo_de_lente(d) for d in
                      ["LENTES BLUE + MONTURA REF. 1"] * 3 + ["LENTES POLY BLUE + X"] * 2 + [M]])
   == ["BLUE", "POLY BLUE"])

print("\n== elegir la montura después ==")
ok("conserva el lente", con_montura("LENTES BLUE + MONTURA REF.", "krystal", "KNM28")
   == "LENTES BLUE + MONTURA KRYSTAL REF. KNM28", con_montura("LENTES BLUE + MONTURA REF.", "krystal", "KNM28"))
ok("cambia otra montura", con_montura("LENTES BLUE + MONTURA A REF. 1 + KIT", "B", "2")
   == "LENTES BLUE + MONTURA B REF. 2 + KIT")
ok("vacía", con_montura("", "B", "2") == "LENTES + MONTURA B REF. 2")
ok("lo escrito a mano de otra forma no se pisa", con_montura("GAFAS DE SOL", "B", "2") is None)
terminar()
