"""
Corregir la ficha de un paciente: qué se escribe y qué no.

Guardar sin tocar nada no escribe nada. Un mismo dato escrito de otra
manera ("300 111 2222" y "3001112222") no es un cambio. Y no se deja
guardar una ficha sin nombre, un celular con el largo de una cédula, ni
una fecha de nacimiento futura.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.fichas import cambios_de_ficha, lo_que_falta, problema_en_ficha  # noqa: E402

FICHA = {"documento": "90000001", "nombre_completo": "JUAN PEREZ GOMEZ",
         "celular": "3001112222", "direccion": "CLL 1 #2-3",
         "ocupacion": "ESTUDIANTE", "fecha_nacimiento": "1990-05-04"}
HOY = datetime.date(2026, 12, 20)

print("== guardar sin tocar nada no escribe nada ==")
igual = dict(FICHA, nombre_completo=" juan  perez gomez ", celular="300 111 2222",
             fecha_nacimiento=datetime.date(1990, 5, 4))
ok("el mismo dato escrito de otra manera no es un cambio",
   cambios_de_ficha(FICHA, igual) == {}, str(cambios_de_ficha(FICHA, igual)))

print("\n== lo que cambia, llega, como se guarda ==")
c = cambios_de_ficha(FICHA, dict(FICHA, celular="(310) 555-0101",
                                 direccion="cra 5 # 10-20",
                                 fecha_nacimiento=datetime.date(1991, 1, 2)))
ok("el celular, solo con dígitos", c.get("celular") == "3105550101", str(c))
ok("la dirección, en mayúsculas", c.get("direccion") == "CRA 5 # 10-20", str(c))
ok("la fecha, como texto de fecha", c.get("fecha_nacimiento") == "1991-01-02", str(c))
ok("y solo eso", set(c) == {"celular", "direccion", "fecha_nacimiento"}, str(sorted(c)))
ok("el documento nunca entra, aunque venga distinto",
   "documento" not in cambios_de_ficha(FICHA, dict(FICHA, documento="123")))
ok("vaciar un campo a propósito sí es un cambio (queda vacío)",
   cambios_de_ficha(FICHA, dict(FICHA, ocupacion="  ")) == {"ocupacion": None})
ok("completar una fecha que faltaba",
   cambios_de_ficha(dict(FICHA, fecha_nacimiento=None),
                    dict(FICHA, fecha_nacimiento=datetime.date(1990, 5, 4)))
   == {"fecha_nacimiento": "1990-05-04"})

print("\n== lo que no se deja guardar ==")
ok("sin nombre", problema_en_ficha(dict(FICHA, nombre_completo=" "), HOY))
ok("un celular con el largo de una cédula",
   problema_en_ficha(dict(FICHA, celular="39652595"), HOY))
ok("una fecha de nacimiento futura",
   problema_en_ficha(dict(FICHA, fecha_nacimiento=datetime.date(2027, 1, 1)), HOY))
for cel in ("3001112222", "6012345", "573001112222", ""):
    ok(f"pero sí el celular {cel or '(vacío)'}",
       problema_en_ficha(dict(FICHA, celular=cel), HOY) is None,
       repr(problema_en_ficha(dict(FICHA, celular=cel), HOY)))

print("\n== lo que le falta a la ficha (aviso al facturar) ==")
ok("una ficha completa no pide nada", lo_que_falta(FICHA) == [], str(lo_que_falta(FICHA)))
ok("sin celular ni fecha, pide las dos, en orden",
   lo_que_falta(dict(FICHA, celular="", fecha_nacimiento=None)) == ["celular", "fecha_nacimiento"])
ok("«N/A» de las fichas migradas cuenta como vacío",
   lo_que_falta(dict(FICHA, celular="N/A")) == ["celular"])
ok("una fecha que no es fecha, también",
   lo_que_falta(dict(FICHA, fecha_nacimiento="sin dato")) == ["fecha_nacimiento"])

terminar()
