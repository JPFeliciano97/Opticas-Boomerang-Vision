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

print("\n== los equipos que toda óptica debe tener (Res. 4396, 5.2.1) ==")
from nucleo.registros import (EQUIPOS_MINIMOS_OPTICA, LIMPIEZA, PLAGAS,  # noqa: E402
                              avisos_saneamiento, equipos_minimos_faltantes, filas_saneamiento,
                              problema_saneamiento)
ok("son ocho", len(EQUIPOS_MINIMOS_OPTICA) == 8)
ok("sin ninguno, faltan todos", len(equipos_minimos_faltantes([])) == 8)
f = equipos_minimos_faltantes([{"nombre": "Lensómetro Topcon"}, {"nombre": "LAMPARA UV"},
                               {"nombre": "UVÍMETRO"}, {"nombre": "PINZAS"}])
ok("se reconocen escritos de otra manera (con o sin tilde, en plural)",
   not {"LENSÓMETRO", "LÁMPARA DE LUZ ULTRAVIOLETA", "UVEÓMETRO",
        "DESTORNILLADORES, PINZAS Y TUERQUEROS"} & set(f) and len(f) == 4, f)
ok("uno dado de baja no cuenta",
   "LENSÓMETRO" in equipos_minimos_faltantes([{"nombre": "LENSÓMETRO", "activo": False}]))
ok("con los ocho, no falta nada",
   equipos_minimos_faltantes([{"nombre": n} for n, _ in EQUIPOS_MINIMOS_OPTICA]) == [])

print("\n== limpieza y control de plagas (Res. 4396, 3 e y g) ==")
hoy = datetime.date(2026, 12, 22)
ok("sin nada, pide las dos cosas", [a[1][0] for a in avisos_saneamiento([], hoy)] == ["🧽", "🪳"])
al_dia = [{"tipo": LIMPIEZA, "fecha": "2026-12-20"}, {"tipo": PLAGAS, "fecha": "2026-08-01"}]
ok("al día, no avisa", avisos_saneamiento(al_dia, hoy) == [])
viejo = [{"tipo": LIMPIEZA, "fecha": "2026-12-10"}, {"tipo": PLAGAS, "fecha": "2026-06-01"}]
a = avisos_saneamiento(viejo, hoy)
ok("una limpieza de hace más de 7 días avisa", any("10/12/2026" in x[1] for x in a), a)
ok("una fumigación de hace más de 6 meses avisa", any("01/06/2026" in x[1] for x in a), a)
ok("la limpieza pide las áreas", "áreas" in problema_saneamiento({"tipo": LIMPIEZA, "fecha": "2026-12-22"}))
ok("la fumigación pide quién la hizo",
   "centro comercial" in problema_saneamiento({"tipo": PLAGAS, "fecha": "2026-12-22"}))
ok("completos, se guardan",
   problema_saneamiento({"tipo": LIMPIEZA, "fecha": "2026-12-22", "areas": "CONSULTORIO"}) is None
   and problema_saneamiento({"tipo": PLAGAS, "fecha": "2026-12-22", "realizado_por": "FUMIGAX"}) is None)
filas = filas_saneamiento(viejo + [{"tipo": LIMPIEZA, "fecha": "2026-12-21", "areas": "BAÑO"}])
ok("la tabla, lo más reciente primero y legible",
   [x["Fecha"] for x in filas] == ["21/12/2026", "10/12/2026", "01/06/2026"]
   and filas[0]["Qué se hizo"] == "Limpieza y desinfección", filas[0])

print("\n== ¿lista para la visita de la Secretaría? ==")
from nucleo.registros import ATENCION, CLASIFICACIONES, FALTA, OK, preparacion_visita  # noqa: E402
hoy = datetime.date(2026, 12, 23)
vacio = preparacion_visita(hoy, {}, [], [], [], [], [], [])
ok("once puntos, cada uno con su estado y dónde se arregla",
   len(vacio) == 11 and all(len(x) == 4 for x in vacio), vacio)
_est = {n: e for n, e, *_ in vacio}
ok("sin nada registrado, faltan los registros de la óptica",
   all(_est[n] == FALTA for n in ("Inscripción en el REPS", "Los 8 equipos mínimos",
                                  "Calibración y mantenimiento", "Limpieza y desinfección",
                                  "Control de plagas", "Capacitación del personal")), _est)
ok("sin quejas ni eventos, esos registros están en orden (vacíos no es un problema)",
   _est["Quejas y reclamos"] == OK and _est["Tecnovigilancia"] == OK, _est)
_equipos = [{"id": i, "nombre": n, "frecuencia_meses": 12} for i, (n, _) in enumerate(EQUIPOS_MINIMOS_OPTICA, 1)]
_mant = [{"equipo_id": e["id"], "fecha": "2026-12-01", "tipo": "CALIBRACIÓN"} for e in _equipos]
lleno = preparacion_visita(
    hoy, {"director": "X", "tarjeta_profesional": "1", "codigo_reps": "2", "reps_vence": "2028-01-01"},
    _equipos, _mant, al_dia + [{"tipo": LIMPIEZA, "fecha": "2026-12-22"}],
    [{"fecha": "2026-06-01", "tema": "Bioseguridad", "asistentes": "Todos"}], [], [])
_est2 = {n: (e, d) for n, e, d, _ in lleno}
ok("con todo registrado y al día, todo en orden",
   all(e == OK for e, _ in _est2.values()), {n: v for n, v in _est2.items() if v[0] != OK})
ok("el REPS que vence en menos de 60 días pide atención",
   dict((n, e) for n, e, *_ in preparacion_visita(
       hoy, {"director": "X", "tarjeta_profesional": "1", "codigo_reps": "2", "reps_vence": "2027-01-15"},
       [], [], [], [], [], []))["Inscripción en el REPS"] == ATENCION)
_sc = dict((n, (e, d)) for n, e, d, _ in preparacion_visita(
    hoy, {}, [], [], [], [], [{"fecha": "2026-11-01", "tipo": "QUEJA"}], [],
    meses_rips_pendientes=["2026-11"], entregados_sin_control=["5600"], sin_laboratorio=["5596"],
    labs_sin_registro=["QARZO"]))
_ev_plazo = [{"fecha_evento": "2026-12-22", "clasificacion": CLASIFICACIONES[0]}]
ok("un evento serio aún en plazo pide atención; ya vencido, falta",
   dict((n, e) for n, e, *_ in preparacion_visita(
       hoy, {}, [], [], [], [], [], [{**_ev_plazo[0], "fecha_evento": "2026-12-23"}]))["Tecnovigilancia"]
   == ATENCION
   and dict((n, e) for n, e, *_ in preparacion_visita(
       hoy, {}, [], [], [], [], [], [{**_ev_plazo[0], "fecha_evento": "2026-11-01"}]))["Tecnovigilancia"]
   == FALTA)
ok("lo que falta se dice con su número",
   _sc["Quejas y reclamos"][0] == FALTA and _sc["RIPS"][1] == "Falta 1 mes."
   and "1 entregado sin control" in _sc["Control de calidad de los lentes"][1]
   and "1 sin laboratorio" in _sc["Control de calidad de los lentes"][1]
   and "QARZO" in _sc["Registro sanitario de los lentes"][1], _sc)

terminar()
