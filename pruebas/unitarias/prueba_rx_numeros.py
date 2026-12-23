"""
Pasar una graduacion escrita a mano a numeros.

En las 3.546 historias migradas las columnas numericas estan vacias:
la graduacion esta escrita como texto, y cada persona la escribio a su
manera (con coma, con punto, sin separador, con grados, con erratas).
De aqui depende la tabla de evolucion y el prellenado del consultorio,
asi que la regla es: antes de inventar un numero, no devolver nada.

El barrido no corre contra un ejemplo elegido a mano sino contra un
catalogo de 325 formas DISTINTAS de escribirlo sacadas de la base, una
por cada manera de escribir que se encontro. Del catalogo se quitaron
las casillas que traian texto ajeno (nombres, notas, telefonos
teclados dentro del campo), asi que lo que hay en el repositorio son
graduaciones sueltas, sin nombre, documento ni fecha: no se puede
saber de quien es ninguna.
"""
import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, funciones_de_app, ok, terminar  # noqa: E402

rx_a_numeros = funciones_de_app(["_rx_a_numeros"])["_rx_a_numeros"]

print("== casos escritos a mano, con el resultado que DEBE dar ==")
casos = [
    ("N",             (0.0, 0.0, 0)),
    ("NEUTRO",        (0.0, 0.0, 0)),
    ("-0,50",         (-0.50, 0.0, 0)),
    ("+0.50",         (0.50, 0.0, 0)),
    ("-075",          (-0.75, 0.0, 0)),   # sin separador: son 0,75
    ("+250",          (2.50, 0.0, 0)),
    ("N-0,50X0",      (0.0, -0.50, 0)),
    ("N-050 X 0",     (0.0, -0.50, 0)),
    ("+0,50-0,50X0",  (0.50, -0.50, 0)),
    ("-0,75-0,50X90", (-0.75, -0.50, 90)),
    ("N-1,00X180",    (0.0, -1.00, 180)),
]
for texto, esperado in casos:
    obtenido = rx_a_numeros(texto)
    ok(f"{texto!r} -> {esperado}", obtenido == esperado, f"dio {obtenido}")

print("\n== lo que NO se debe interpretar ==")
print("   (mejor nada que un numero inventado en una graduacion)")
for texto in ["USA LENTE DE CONTACTO", "-50", "+1.00 -0.50 X 200",
              "OD: -1.00 OI: -2.00", "", None, "NO VE"]:
    obtenido = rx_a_numeros(texto)
    ok(f"{texto!r} se rechaza", obtenido is None, f"dio {obtenido}")

print("\n== barrido contra las 325 formas distintas de la base ==")
formas = json.loads((DATOS / "formas_rx_muestra.json").read_text(encoding="utf-8"))
leidas, rechazadas, fuera_de_rango = [], [], []
for texto in formas:
    r = rx_a_numeros(texto)
    if r is None:
        rechazadas.append(texto)
        continue
    leidas.append(texto)
    esf, cil, eje = r
    if not (-30 <= esf <= 30 and -15 <= cil <= 0 and 0 <= eje <= 180):
        fuera_de_rango.append((texto, r))

print(f"  formas del catalogo ... {len(formas)}")
print(f"  se leen .............. {len(leidas)} "
      f"({100 * len(leidas) / len(formas):.1f}%)")
print(f"  se rechazan .......... {len(rechazadas)}")
print("  algunas de las rechazadas:")
for texto in rechazadas[:10]:
    print(f"    {texto[:62]!r}")

ok("ninguna graduacion se interpreta con un valor imposible",
   not fuera_de_rango, str(fuera_de_rango[:3]))
# El catalogo tiene UNA forma por cada manera de escribir, asi que las
# raras pesan lo mismo que las comunes y el porcentaje sale mas bajo
# que contando historias: por historias se lee mas del 80%.
ok("se lee al menos el 65% de las formas distintas",
   len(leidas) / len(formas) >= 0.65,
   f"{100 * len(leidas) / len(formas):.1f}%")
ok("el catalogo no se quedo vacio ni a medias", len(formas) >= 300,
   f"{len(formas)} formas")

print("\n== cuánto cambió frente a la anterior ==")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from nucleo.graduaciones import cambios_de_formula  # noqa: E402
_ant = {"od": (-2.0, -1.0, 10), "oi": (-2.25, -0.75, 170), "adicion": 1.5}
ok("igual: nada", cambios_de_formula(_ant, dict(_ant)) == [])
ok("esfera, cilindro, eje y adición, con su signo",
   cambios_de_formula(_ant, {"od": (-2.5, -1.0, 10), "oi": (-2.25, -1.0, 5), "adicion": 1.75})
   == ["OD esfera −0.50", "OI cilindro −0.25", "OI eje 170° → 5°", "ADD +0.25"],
   str(cambios_de_formula(_ant, {"od": (-2.5, -1.0, 10), "oi": (-2.25, -1.0, 5), "adicion": 1.75})))
ok("el eje como ángulo: 175° y 0° son 5° de diferencia, no 175°",
   cambios_de_formula({"od": (0, -1, 175)}, {"od": (0, -1, 0)}) == ["OD eje 175° → 0°"])
ok("sin cilindro, el eje no cuenta",
   cambios_de_formula({"od": (-1, 0, 10)}, {"od": (-1, 0, 90)}) == [])
ok("un ojo sin graduación anterior no se compara",
   cambios_de_formula({"od": None, "oi": (1, 0, 0)}, {"od": (-1, 0, 0), "oi": (1.5, 0, 0)}) == ["OI esfera +0.50"])

terminar()
