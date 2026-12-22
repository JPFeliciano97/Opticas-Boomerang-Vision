"""
Los registros de la dirección científica: el reporte al INVIMA de un
evento de tecnovigilancia, el plazo de una queja y la calibración de un
equipo.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.registros import (aviso_reporte, es_serio, estado_equipo, estado_queja,  # noqa: E402
                              fin_del_trimestre, plazo_reporte, problema_capacitacion,
                              problema_cierre, problema_evento, problema_queja,
                              festivos_colombia, pascua, proximo_mantenimiento, sumar_dias_habiles, sumar_meses,
                              vence_queja)

D = datetime.date
HOY = D(2026, 12, 21)   # lunes

print("== tecnovigilancia ==")
ok("«serio» es serio y «no serio» no", es_serio("EVENTO ADVERSO SERIO") and not es_serio("INCIDENTE ADVERSO NO SERIO"))
serio = {"clasificacion": "EVENTO ADVERSO SERIO", "fecha_evento": "2026-12-18", "fecha_deteccion": "2026-12-19"}
ok("un serio se reporta 72 horas después de detectarlo", plazo_reporte(serio) == D(2026, 12, 22))
ok("y avisa hasta cuándo", "22/12/2026" in aviso_reporte(serio, HOY))
ok("pasado el plazo, dice que venció", "venció" in aviso_reporte(serio, D(2026, 12, 23)))
ok("ya reportado, no avisa", aviso_reporte(dict(serio, reportado_invima=True), HOY) is None)
no_serio = {"clasificacion": "INCIDENTE ADVERSO NO SERIO", "fecha_evento": "2026-11-05"}
ok("un no serio no tiene plazo propio", plazo_reporte(no_serio) is None)
ok("va en el reporte de su trimestre", "oct-dic 2026" in aviso_reporte(no_serio, HOY))
ok("y si el trimestre ya cerró, lo dice", "ya cerró" in aviso_reporte(no_serio, D(2027, 1, 2)))
ok("fin de cada trimestre", [fin_del_trimestre((2026, n)) for n in (1, 2, 3, 4)]
   == [D(2026, 3, 31), D(2026, 6, 30), D(2026, 9, 30), D(2026, 12, 31)])
ok("sin clasificar no se guarda", "Elige" in problema_evento({"fecha_evento": "2026-12-20", "descripcion": "X"}))
ok("sin describir, tampoco", "Describe" in problema_evento(dict(serio, descripcion=" ")))
ok("detectado antes del evento, tampoco",
   "anterior" in problema_evento(dict(serio, descripcion="X", fecha_deteccion="2026-12-01")))
ok("completo, se guarda", problema_evento(dict(serio, descripcion="ARDOR")) is None)

print("\n== quejas ==")
ok("los festivos de 2026, con los trasladados al lunes y los de Semana Santa",
   sorted(festivos_colombia(2026)) == [
       D(2026, 1, 1), D(2026, 1, 12), D(2026, 3, 23), D(2026, 4, 2), D(2026, 4, 3),
       D(2026, 5, 1), D(2026, 5, 18), D(2026, 6, 8), D(2026, 6, 15), D(2026, 6, 29),
       D(2026, 7, 20), D(2026, 8, 7), D(2026, 8, 17), D(2026, 10, 12), D(2026, 11, 2),
       D(2026, 11, 16), D(2026, 12, 8), D(2026, 12, 25)], str(sorted(festivos_colombia(2026))))
ok("Pascua 2027: 28 de marzo", pascua(2027) == D(2027, 3, 28))
ok("15 días hábiles desde el lunes 21 de diciembre: sin Navidad, Año Nuevo ni Reyes "
   "(lunes 11 de enero), el jueves 14",
   sumar_dias_habiles(D(2026, 12, 21), 15) == D(2027, 1, 14))
q = {"fecha": "2026-12-21", "tipo": "QUEJA", "descripcion": "X"}
ok("vence a los 15 días hábiles", vence_queja(q) == D(2027, 1, 14))
ok("recién puesta, abierta", estado_queja(q, HOY) == "abierta")
ok("a 3 días, por vencer", estado_queja(q, D(2027, 1, 11)) == "por vencer")
ok("pasado el plazo, vencida", estado_queja(q, D(2027, 1, 15)) == "vencida")
ok("cerrada es cerrada aunque haya pasado el plazo", estado_queja(dict(q, estado="CERRADA"), D(2027, 3, 1)) == "cerrada")
ok("sin tipo no se guarda", problema_queja(dict(q, tipo=None)) is not None)
ok("para cerrarla hay que decir qué se respondió", problema_cierre("  ") is not None and problema_cierre("SE CAMBIÓ") is None)

print("\n== equipos ==")
ok("sumar meses sin pasarse del mes", sumar_meses(D(2026, 1, 31), 1) == D(2026, 2, 28)
   and sumar_meses(D(2026, 11, 15), 3) == D(2027, 2, 15))
eq = {"id": 7, "periodicidad_meses": 12}
m = [{"equipo_id": 7, "tipo": "CALIBRACIÓN", "fecha": "2026-01-10"},
     {"equipo_id": 7, "tipo": "MANTENIMIENTO CORRECTIVO", "fecha": "2026-06-01"},
     {"equipo_id": 8, "tipo": "CALIBRACIÓN", "fecha": "2026-12-01"}]
ok("el siguiente cuenta desde la última calibración, no desde un arreglo",
   proximo_mantenimiento(eq, m) == D(2027, 1, 10))
ok("a 20 días, por vencer", estado_equipo(eq, m, HOY)[0] == "por vencer")
ok("pasada la fecha, vencido", estado_equipo(eq, m, D(2027, 1, 11))[0] == "vencido")
ok("con tiempo, al día", estado_equipo(eq, m, D(2026, 6, 1))[0] == "al día")
ok("sin nada registrado, lo dice", estado_equipo({"id": 9}, m, HOY) == ("sin registro", None))

print("\n== capacitación ==")
ok("hay que anotar quiénes asistieron", "asistieron" in problema_capacitacion({"fecha": "2026-12-01", "tema": "X"}))
ok("completa, se guarda", problema_capacitacion({"fecha": "2026-12-01", "tema": "X", "asistentes": "ROSA"}) is None)

terminar()
