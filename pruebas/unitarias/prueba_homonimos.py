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

from nucleo.fichas import (datos_de_la_otra_ficha, grupos_de_fichas_repetidas,  # noqa: E402
                           proponer_documento)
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

print("\n== grupos para unir ==")
G = grupos_de_fichas_repetidas(PACIENTES + [
    {"documento": "79111222", "nombre_completo": "CARLOS RUIZ"},
    {"documento": "1000000010", "nombre_completo": "Maria Gómez", "celular": "3001234560"}])
ok("un grupo por nombre", [g["nombre"] for g in G] == ["MARIA GOMEZ", "CARLOS RUIZ"], str([g["nombre"] for g in G]))
ok("el más claro primero (cédula casi igual y mismo celular)", G[0]["parecido"] and G[0]["mismo_celular"])
ok("con todos sus documentos", G[0]["documentos"] == ["1000000000", "1000000010", "52111222"])
ok("los marcados como distintos no salen",
   [g["nombre"] for g in grupos_de_fichas_repetidas(PACIENTES + [
       {"documento": "79111222", "nombre_completo": "CARLOS RUIZ"}], {"1000000001|79111222"})] == ["MARIA GOMEZ"])
ok("se propone conservar el de más actividad",
   proponer_documento(["a", "b"], {"a": (1, "2026-12-01"), "b": (3, "2025-01-01")}) == "b")
ok("y a igualdad, el más reciente",
   proponer_documento(["a", "b"], {"a": (2, "2026-12-01"), "b": (2, "2025-01-01")}) == "a")
_pasa = datos_de_la_otra_ficha({"celular": "", "ocupacion": "DOCENTE", "habeas_data": False},
                               {"celular": "3001234560", "ocupacion": "OTRA",
                                "fecha_nacimiento": "1980-03-15", "habeas_data": True,
                                "habeas_data_fecha": "2026-01-01"})
ok("se pasa lo que falta, no lo que ya hay",
   _pasa.get("celular") == "3001234560" and "ocupacion" not in _pasa
   and _pasa.get("fecha_nacimiento") == "1980-03-15", str(_pasa))
ok("y el habeas data con su fecha", _pasa.get("habeas_data") is True
   and _pasa.get("habeas_data_fecha") == "2026-01-01")

terminar()
