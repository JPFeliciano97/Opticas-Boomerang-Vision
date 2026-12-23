"""
Corregir un gasto ya guardado: qué se escribe y qué no.

Lo que importa aquí no es solo que el cambio llegue, sino que NO llegue
lo que no cambió. Guardar sin tocar nada no puede escribir nada: si lo
hiciera, el gasto quedaría marcado como «modificado por» alguien que no
cambió nada, y al revisar quién tocó la caja saldría gente que solo
abrió el editor y le dio a guardar.

Y un gasto que nació de un pago a laboratorio no puede cambiar de valor
desde Caja: el pago diría una cosa y el gasto otra.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.gastos import (CAMPOS_DEL_PAGO_LAB, CATEGORIA_DEVOLUCION,  # noqa: E402
                           cambios_de_gasto, fecha_co, fila_devolucion,
                           gastos_que_cuentan, gastos_vigentes,
                           metodo_de_devolucion, mover_a_fecha,
                           problema_al_corregir, problema_devolucion)

# Así llega un gasto de la base: el timestamp normalizado a UTC.
# 14:30 UTC son las 9:30 de la mañana en Colombia.
GASTO = {"id_gasto": 7, "descripcion": "MENSAJERIA", "monto": 15000.0,
         "metodo_pago": "EFECTIVO", "fecha_gasto": "2026-12-10T14:30:00+00:00",
         "tipo_gasto": "DIARIO", "categoria_gasto": "OPERATIVOS"}

print("== guardar sin tocar nada no escribe nada ==")
igual = dict(GASTO, monto="15000", descripcion="  mensajeria ",
             fecha_gasto="2026-12-10T09:30:00-05:00")
ok("mismo valor escrito de otra manera: no es un cambio",
   cambios_de_gasto(GASTO, igual) == {}, str(cambios_de_gasto(GASTO, igual)))
ok("la misma hora en UTC y en hora Colombia es el mismo instante",
   "fecha_gasto" not in cambios_de_gasto(GASTO, igual))

print("\n== lo que cambia, llega ==")
c = cambios_de_gasto(GASTO, dict(GASTO, monto=150000, metodo_pago="NEQUI",
                                 descripcion="mensajería urgente"))
ok("el valor nuevo, como número entero", c.get("monto") == 150000, str(c))
ok("la forma de salida nueva", c.get("metodo_pago") == "NEQUI", str(c))
ok("el concepto en mayúsculas, como todos los gastos",
   c.get("descripcion") == "MENSAJERÍA URGENTE", str(c))
ok("y solo eso: el tipo y la categoría no estaban cambiados",
   set(c) == {"monto", "metodo_pago", "descripcion"}, str(sorted(c)))

print("\n== el gasto de un pago a laboratorio ==")
c = cambios_de_gasto(GASTO, dict(GASTO, monto=1, metodo_pago="BOLD",
                                 fecha_gasto="2026-12-01T09:30:00-05:00",
                                 descripcion="PAGO LAB CORREGIDO"),
                     bloqueados=CAMPOS_DEL_PAGO_LAB)
ok("el valor, la forma de pago y la fecha NO se escriben",
   not set(c) & set(CAMPOS_DEL_PAGO_LAB), str(sorted(c)))
ok("pero el concepto sí", c.get("descripcion") == "PAGO LAB CORREGIDO", str(c))

print("\n== mover de día ==")
movido = mover_a_fecha(GASTO["fecha_gasto"], datetime.date(2026, 12, 8))
dt = fecha_co(movido)
ok("cambia el día", dt.date() == datetime.date(2026, 12, 8), movido)
ok("y conserva la hora de Colombia (9:30, no 14:30 ni medianoche)",
   (dt.hour, dt.minute) == (9, 30), movido)
# Un gasto de las 8 de la noche en Colombia ya es el día SIGUIENTE en
# UTC. Si la cuenta se hiciera sobre el texto UTC, al moverlo «al 5»
# acabaría el 4 por la noche.
noche = mover_a_fecha("2026-12-11T01:00:00+00:00", datetime.date(2026, 12, 5))
ok("un gasto de las 8 de la noche no se cuela en el día anterior",
   fecha_co(noche).date() == datetime.date(2026, 12, 5)
   and fecha_co(noche).hour == 20, noche)

print("\n== lo que no se deja guardar ==")
HOY = datetime.date(2026, 12, 19)
ok("concepto vacío", problema_al_corregir(dict(GASTO, descripcion="  "), HOY))
ok("valor cero", problema_al_corregir(dict(GASTO, monto=0), HOY))
ok("valor negativo", problema_al_corregir(dict(GASTO, monto=-5000), HOY))
ok("fecha de mañana",
   problema_al_corregir(dict(GASTO, fecha_gasto=mover_a_fecha(
       GASTO["fecha_gasto"], datetime.date(2026, 12, 20))), HOY))
ok("y un gasto correcto sí se deja", problema_al_corregir(GASTO, HOY) is None,
   repr(problema_al_corregir(GASTO, HOY)))

print("\n== qué gastos cuentan en el cuadre ==")
FILAS = [dict(GASTO, id_gasto=1),
         dict(GASTO, id_gasto=2, categoria_gasto="NO ES UN GASTO"),
         dict(GASTO, id_gasto=3, estado="ANULADO"),
         dict(GASTO, id_gasto=4, categoria_gasto=" no es un gasto ")]
ok("gastos_vigentes quita solo los anulados (la lista de Corregir los necesita)",
   [g["id_gasto"] for g in gastos_vigentes(FILAS)] == [1, 2, 4])
ok("gastos_que_cuentan quita también los «NO ES UN GASTO», escritos como sea",
   [g["id_gasto"] for g in gastos_que_cuentan(FILAS)] == [1],
   str([g["id_gasto"] for g in gastos_que_cuentan(FILAS)]))

print("\n== la devolución al anular ==")
PERMITIDOS = ["EFECTIVO", "BOLD", "NEQUI", "DAVIPLATA"]
ok("se propone devolver por donde pagó, aunque venga en minúsculas",
   metodo_de_devolucion({"metodo_pago": "Nequi"}, PERMITIDOS) == "NEQUI")
ok("si pagó con un crédito (ADDI), se propone efectivo",
   metodo_de_devolucion({"metodo_pago": "ADDI"}, PERMITIDOS) == "EFECTIVO")
ok("no se devuelve más de lo pagado", problema_devolucion(200001, 200000))
ok("ni un valor negativo", problema_devolucion(-1, 200000))
ok("devolverlo todo, o parte, o nada, sí",
   all(problema_devolucion(m, 200000) is None for m in (200000, 50000, 0)))
fila = fila_devolucion({"titular_nombre": "  ana   torres "}, 160000.0, "EFECTIVO",
                       "2026-12-19T10:00:00-05:00", "2702")
ok("la fila es una salida diaria con su categoría propia",
   fila["tipo_gasto"] == "DIARIO" and fila["categoria_gasto"] == CATEGORIA_DEVOLUCION)
ok("con el número de factura y el titular en el concepto",
   fila["descripcion"] == "DEVOLUCIÓN FAC #2702 - ANA TORRES", repr(fila["descripcion"]))
ok("y el valor como número entero", fila["monto"] == 160000 and isinstance(fila["monto"], int))
ok("la devolución SÍ cuenta en el cuadre: es dinero que sale de la gaveta",
   len(gastos_que_cuentan([dict(GASTO, categoria_gasto=CATEGORIA_DEVOLUCION)])) == 1)

print("\n== pagos fijos de los meses anteriores que este mes no aparecen ==")
from nucleo.gastos import fijos_sin_pagar  # noqa: E402
_ant = [
    {"descripcion": "ARRIENDO LOCAL", "monto": 2095600, "categoria_gasto": "ARRIENDO Y ADMINISTRACION", "fecha_gasto": "2026-10-05T10:00:00-05:00"},
    {"descripcion": "ARRIENDO LOCAL", "monto": 2095000, "categoria_gasto": "ARRIENDO Y ADMINISTRACION", "fecha_gasto": "2026-11-05T10:00:00-05:00"},
    {"descripcion": "ENEL", "monto": 239550, "categoria_gasto": "SERVICIOS PUBLICOS", "fecha_gasto": "2026-10-20T10:00:00-05:00"},
    {"descripcion": "Agua  y alcantarillado", "monto": 80000, "categoria_gasto": "SERVICIOS PUBLICOS", "fecha_gasto": "2026-11-12T10:00:00-05:00"},
    {"descripcion": "NOMINA ROSA", "monto": 400000, "categoria_gasto": "NOMINA", "fecha_gasto": "2026-11-15T10:00:00-05:00"},
    {"descripcion": "LABORATORIO QARZO FACT 1", "monto": 90000, "categoria_gasto": "LABORATORIO Y PROVEEDORES", "fecha_gasto": "2026-11-15T10:00:00-05:00"},
    {"descripcion": "CUOTA COOPERATIVA", "monto": 180000, "categoria_gasto": "OBLIGACIONES FINANCIERAS",
     "estado": "ANULADO", "fecha_gasto": "2026-11-15T10:00:00-05:00"},
]
_este = [{"descripcion": "agua y alcantarillado", "monto": 85000, "categoria_gasto": "SERVICIOS PUBLICOS"}]
_pend = fijos_sin_pagar(_ant, _este)
ok("faltan el arriendo (con lo de noviembre) y la luz (de octubre, cada dos meses)",
   _pend == [("ARRIENDO LOCAL", 2095000, "ARRIENDO Y ADMINISTRACION", "2026-11"),
             ("ENEL", 239550, "SERVICIOS PUBLICOS", "2026-10")], str(_pend))
ok("el agua ya está (aunque en minúsculas); ni nómina, ni laboratorio, ni lo anulado", not any(
   c in ("AGUA Y ALCANTARILLADO", "NOMINA ROSA", "LABORATORIO QARZO FACT 1", "CUOTA COOPERATIVA")
   for c, _, _, _ in _pend))
ok("con todo pagado, nada", fijos_sin_pagar(_ant, _ant) == [])

terminar()
