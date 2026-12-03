"""
Que graduacion del cuaderno viejo se puede llevar a la tabla de
evolucion del paciente y cual hay que dejar fuera.

La regla es: mejor no mostrar nada que mostrar una graduacion que no
es del paciente. Por eso una casilla que trae dos personas, dos
graduaciones, o un nombre con un telefono dentro, se rechaza entera.

Los nombres y celulares son inventados; la FORMA de cada texto es la
que de verdad aparece en el cuaderno.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar  # noqa: E402

rx = funciones_de_app(["rx_del_trabajo"])["rx_del_trabajo"]

print("== Formulas del cuaderno que SI deben entrar ==")
casos = [
    ("OD: -1,50-1,25X85 OI: -0,25-0,50X100 ALT 22 ADD +2,00",
     "una de lejos con adicion: entra con su adicion"),
    ("CERCA OD: +0,25-1,25X85 OI: +1,50-1,50X100",
     "una de cerca: entra, pero marcada CERCA"),
]
for formula, desc in casos:
    od, oi, add, etq, fiable = rx(formula)
    print(f"\n  {formula!r}")
    print(f"      OD={od!r}")
    print(f"      OI={oi!r}  ADD={add!r}  etiqueta={etq!r}")
    ok(desc, fiable and bool(od) and bool(oi))

ok("la de CERCA queda marcada, no se confunde con una de lejos",
   rx("CERCA OD: +0,25-1,25X85 OI: +1,50-1,50X100")[3] == "CERCA")
ok("la ALT (altura de la montura) no se cuela como adicion",
   rx("OD: -1,50-1,25X85 OI: -0,25-0,50X100 ALT 22 ADD +2,00")[2] == "+2.00")

print("\n== ODI y AO valen para los dos ojos ==")
od, oi, _, _, f = rx("ODI:+2,25-2,00X0")
ok("ODI llena los dos ojos", f and od == oi and od != "", f"OD={od!r} OI={oi!r}")
od, oi, add, _, f = rx("AO: N ADD: +2.50")
ok("AO tambien", f and od == oi, f"OD={od!r} OI={oi!r} ADD={add!r}")

print("\n== Lo que NO debe entrar en la tabla ==")
for mala, por_que in [
    ("SIN FORMULA", "no es una formula"),
    ("OD: +0.50 OI: +1.25-2.50X175 ADD: +2.50 LAURA OD: +3.50-5.00X5 "
     "OI: +3.25-5.00X5", "trae la de DOS personas"),
    ("OD: +0,75-0,50X0 OI: +0,75/ OD : -1,75-2,25X0 OI: -1,75-2,25X0",
     "trae DOS graduaciones"),
    ("MARIA GOMEZ 3109990099", "es un nombre y un telefono"),
    ("OD:+1.25-0.75X0  OI:+1.25-0-25X0", "errata: -0-25"),
]:
    ok(f"se queda fuera: {por_que}", not rx(mala)[4], f"{mala[:46]!r}")

terminar()
