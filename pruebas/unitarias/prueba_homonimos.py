"""
La misma persona con dos documentos: cuándo avisar al registrar.

En diciembre de 2026 había 30 nombres completos con dos documentos; en
14 la cédula solo cambiaba en 1 o 2 cifras (un error al teclearla).
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.nombres import cifras_distintas, homonimos  # noqa: E402

print("== cuánto se parecen dos documentos ==")
ok("una cifra cambiada", cifras_distintas("1022396649", "1022396694") == 2)
ok("una cifra de más", cifras_distintas("102239664", "1022396649") == 1)
ok("documentos sin parecido", cifras_distintas("52111222", "1022396649") is None)

PACIENTES = [
    {"documento": "1000000000", "nombre_completo": "MARÍA  GÓMEZ", "celular": "3001234560"},
    {"documento": "52111222", "nombre_completo": "Maria Gomez"},
    {"documento": "1000000001", "nombre_completo": "CARLOS RUIZ"},
]
print("\n== fichas con el mismo nombre ==")
h = homonimos("maria gomez", "1000000010", PACIENTES)
ok("las encuentra sin importar tildes, mayúsculas ni espacios", len(h) == 2, str(h))
ok("la de cédula casi igual va primero y se marca", h[0]["documento"] == "1000000000" and h[0]["parecido"])
ok("la otra se dice, pero no como parecida", h[1]["documento"] == "52111222" and not h[1]["parecido"])
ok("su propia ficha no cuenta", homonimos("CARLOS RUIZ", "1000000001", PACIENTES) == [])
ok("un nombre de una palabra no dice nada", homonimos("MARIA", "1", PACIENTES) == [])
ok("otro nombre, nada", homonimos("PEDRO PEREZ", "1000000010", PACIENTES) == [])

terminar()
