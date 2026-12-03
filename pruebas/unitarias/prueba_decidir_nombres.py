"""
La regla que decide si una cédula lleva una persona o dos.

`tools/clasificar_nombres_duplicados.py` es el script que marca, de las
161 cédulas con varios nombres, cuáles son la misma persona escrita de
dos maneras. Lo que marca ahí decide si se crea una ficha, y el nombre
de la ficha manda sobre el de la historia en todas las pantallas: si se
equivoca, empieza a tapar el nombre correcto de un paciente.

Por eso se prueba la regla aparte del script: la parte que habla con la
base no se puede probar sin base, pero la DECISIÓN sí, y es la que
puede hacer daño.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ / "arnes"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tools"))

from comun import ok, terminar  # noqa: E402

import clasificar_nombres_duplicados as clasi  # noqa: E402

decidir = clasi.decidir

print("== casos reales ==")
ok("un apellido de más es la misma persona",
   decidir(["JUAN PEREZ", "JUAN PEREZ GOMEZ"]) == "misma_persona")
ok("dos nombres sin nada que ver NO se juntan solos",
   decidir(["ANA RUIZ", "CARLOS SOTO"]) == "por_decidir")
ok("una letra CAMBIADA tampoco se junta sola",
   # LUCELI / LUCELLY, AGUILERA / AGUILERO: pueden ser la misma persona
   # o dos hermanos. Lo decide una persona, no el script.
   decidir(["LUCELI GUTIERREZ MORENO", "LUCELLY GUTIERREZ MORENO"])
   == "por_decidir")
ok("una letra de MÁS sí se junta",
   decidir(["MARIA LOPEZ", "MARIA LOPEZZ"]) == "misma_persona")

print("\n== bordes ==")
ok("un solo nombre no es un caso dudoso",
   decidir(["JUAN PEREZ"]) == "misma_persona")
ok("los nombres en blanco no cuentan",
   decidir(["JUAN PEREZ", "", "   ", "JUAN PEREZ"]) == "misma_persona")
ok("ni la misma escritura repetida",
   decidir(["ANA RUIZ", "ana ruiz"]) == "misma_persona")
ok("tres nombres: si uno sobra, hay que mirarlo a mano",
   decidir(["ANA RUIZ", "ANA MARIA RUIZ", "CARLOS SOTO"]) == "por_decidir")

print("\n== se comparan TODAS las parejas, no solo las seguidas ==")
# El fallo que esto caza: comparar solo parejas consecutivas. Con tres
# nombres, que A y B sean la misma y B y C también NO garantiza que A y
# C lo sean -- y bastaría para crear una ficha con el nombre de otro.
# Se sustituye la comparación por una que solo acepta las parejas
# seguidas: si `decidir` mirara solo esas, diría "misma_persona".
original = clasi.nombres_son_la_misma_persona
seguidas = {("A", "B"), ("B", "C")}
try:
    clasi.nombres_son_la_misma_persona = (
        lambda x, y: (x, y) in seguidas or (y, x) in seguidas)
    veredicto = decidir(["A", "B", "C"])
finally:
    clasi.nombres_son_la_misma_persona = original

ok("A~B y B~C no bastan para decir que A~C", veredicto == "por_decidir",
   "" if veredicto == "por_decidir" else
   f"dio '{veredicto}': se comparan solo las parejas seguidas")

# Y que la sustitución no quedó pegada.
ok("la comparación de verdad sigue en su sitio",
   clasi.nombres_son_la_misma_persona is original)

terminar()
