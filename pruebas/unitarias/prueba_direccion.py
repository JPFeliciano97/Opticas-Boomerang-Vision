"""
Dirección científica: el diagnóstico que se deduce de la fórmula, primera
vez o control, qué le falta a cada historia y el paso a paso de cada
trabajo.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.direccion import (cambios_de_identificacion, completitud, cumplieron_retencion,
                              identificacion_para_guardar, dia, diagnosticos_desde_rx,  # noqa: E402
                              dias_en_laboratorio, entregado_a_tiempo, es_consulta,
                              grupo_de_edad, pasos_del_trabajo, tipo_de_consulta,
                              ultima_atencion_hace_anios)

D = datetime.date

print("== el día es el de Colombia ==")
ok("las 2 de la mañana UTC son el día anterior en Bogotá",
   dia("2026-12-20T02:00:00+00:00") == D(2026, 12, 19))
ok("una fecha sola se lee tal cual", dia("2026-12-20") == D(2026, 12, 20))
ok("lo que no es fecha no lo es", dia("PENDIENTE") is None and dia("") is None)

print("\n== diagnóstico desde la fórmula ==")
ok("miopía con astigmatismo y presbicia",
   diagnosticos_desde_rx("-2.00 -1.00 x 10°", "-1.75", "+2.00") == ["H52.1", "H52.2", "H52.4"])
ok("hipermetropía en un ojo y miopía en el otro: también anisometropía",
   diagnosticos_desde_rx("+1.50", "-1.00") == ["H52.1", "H52.0", "H52.3"])
ok("el equivalente esférico decide: +0.25 -0.50 es astigmatismo, sin miopía",
   diagnosticos_desde_rx("+0.25 -0.50 x 180", "+0.25 -0.50 x 180") == ["H52.2"])
ok("neutro: examen sin defecto refractivo", diagnosticos_desde_rx("NEUTRO", "NEUTRO") == ["Z01.0"])
ok("solo la adición: presbicia", diagnosticos_desde_rx("NEUTRO", "NEUTRO", "+1.50") == ["H52.4"])
ok("sin fórmula legible no se inventa un diagnóstico", diagnosticos_desde_rx("N/A", "") == [])
ok("1.75 D de diferencia aún no es anisometropía",
   "H52.3" not in diagnosticos_desde_rx("-2.00", "-0.25"))

print("\n== grupos de edad ==")
ok("36 años: 18 a 39", grupo_de_edad("1990-05-05", D(2026, 12, 20)) == "18 a 39")
ok("cumple 40 mañana: todavía 18 a 39", grupo_de_edad("1986-12-21", D(2026, 12, 20)) == "18 a 39")
ok("cumplió 40 hoy: 40 a 59", grupo_de_edad("1986-12-20", D(2026, 12, 20)) == "40 a 59")
ok("12 años: 0 a 12", grupo_de_edad("2014-01-01", D(2026, 12, 20)) == "0 a 12")
ok("sin fecha: nada", grupo_de_edad(None, D(2026, 12, 20)) is None)

print("\n== consulta, primera vez o control ==")
ok("una fórmula externa no es una consulta",
   not es_consulta({"motivo_consulta": "FÓRMULA EXTERNA", "origen": "ACTUAL"}))
ok("lo del cuaderno viejo tampoco", not es_consulta({"motivo_consulta": "", "origen": "LEGADO"}))
hs = [{"id_consulta": 1, "paciente_documento": "a", "fecha": "2024-03-01", "origen": "LEGADO"},
      {"id_consulta": 2, "paciente_documento": "a", "fecha": "2026-12-01T10:00:00-05:00"},
      {"id_consulta": 3, "paciente_documento": "b", "fecha": "2026-12-02T10:00:00-05:00"},
      {"id_consulta": 4, "paciente_documento": " B ", "fecha": "2026-12-05T10:00:00-05:00"}]
t = tipo_de_consulta(hs)
ok("ya venía del cuaderno: control", t[2] == "Control")
ok("la primera del paciente: primera vez", t[3] == "Primera vez")
ok("la segunda (aunque el documento venga con espacios): control", t[4] == "Control")

print("\n== qué le falta a la historia ==")
c = completitud({"motivo_consulta": "CONTROL", "rx_final_od": "-1.00", "rx_final_oi": "-1.00",
                 "dp": "31/31"}, {"fecha_nacimiento": "1990-01-01", "habeas_data": True,
                                  "ocupacion": "DOCENTE", "direccion": "CALLE 1 # 2-3",
                                  "celular": "3000000000"})
ok("completa", all(c.values()), str(c))
c = completitud({"motivo_consulta": "CONTROL", "rx_final_od": "-1.00", "rx_final_oi": "-1.00",
                 "dp": "31/31"}, {"fecha_nacimiento": "1990-01-01", "habeas_data": True,
                                  "ocupacion": "N/A", "direccion": " ", "celular": "3000000000"})
ok("un «N/A» o un espacio no cuentan como ocupación ni dirección",
   not c["ocupacion"] and not c["direccion"] and c["telefono"], str(c))
c = completitud({"motivo_consulta": "", "rx_final_od": "N/A", "rx_final_oi": "", "dp": ""}, None)
ok("sin nada: falta todo", not any(c.values()), str(c))

print("\n== completar la identificación ==")
d, prob = identificacion_para_guardar("1990-05-05", "Mujer", "casado(a)", " docente  de colegio",
                                      "", "+57 300 123 4567")
ok("se guarda como en la ficha: código de sexo, mayúsculas, celular sin el 57",
   prob is None and d == {"fecha_nacimiento": "1990-05-05", "sexo": "F", "estado_civil": "CASADO(A)",
                          "ocupacion": "DOCENTE DE COLEGIO", "direccion": None,
                          "celular": "3001234567"}, str(d))
ok("un celular incompleto no se guarda", identificacion_para_guardar(None, "", "", "", "", "300123")[1])
ok("un estado civil fuera de la lista tampoco",
   identificacion_para_guardar(None, "", "COMPROMETIDO", "", "", "")[1])
ok("solo lo que cambió, y lo vacío no borra lo que había",
   cambios_de_identificacion({"ocupacion": "DOCENTE", "direccion": "CALLE 1", "sexo": None},
                             {"ocupacion": "DOCENTE", "direccion": None, "sexo": "F"}) == {"sexo": "F"})

print("\n== el paso a paso de un trabajo ==")
p = pasos_del_trabajo([
    {"despues": "Recibido en Óptica", "cuando": "2026-12-10T15:00:00+00:00"},
    {"despues": "En Laboratorio", "cuando": "2026-12-07T15:00:00+00:00"},
    {"despues": "En Laboratorio", "cuando": "2026-12-11T15:00:00+00:00"},   # volvió al laboratorio
    {"despues": "Entregado", "cuando": "2026-12-12T20:00:00+00:00"},
    {"despues": "ANULADO", "cuando": "2026-12-13T20:00:00+00:00"},
])
ok("cuenta la primera vez que llegó a cada paso",
   p["En Laboratorio"].day == 7 and set(p) == {"En Laboratorio", "Recibido en Óptica", "Entregado"})
ok("3 días en el laboratorio", dias_en_laboratorio(p) == 3.0)
from nucleo.direccion import ultima_llegada  # noqa: E402
_idas = [{"despues": "Recibido en Óptica", "cuando": "2026-12-10T15:00:00+00:00"},
         {"despues": "En Laboratorio", "cuando": "2026-12-11T15:00:00+00:00"},   # devuelto
         {"despues": "Recibido en Óptica", "cuando": "2026-12-15T15:00:00+00:00"},
         {"despues": "Recibido en Óptica", "cuando": "no es fecha"}]
ok("la llegada del lente es la última (el devuelto volvió con otro lente)",
   ultima_llegada(_idas).day == 15 and ultima_llegada([]) is None and ultima_llegada(None) is None)
ok("sin ida y vuelta no hay días", dias_en_laboratorio({"Entregado": p["Entregado"]}) is None)
ok("entregado el 12 con entrega acordada el 12: a tiempo", entregado_a_tiempo(p, D(2026, 12, 12)))
ok("acordada el 11: tarde", entregado_a_tiempo(p, datetime.datetime(2026, 12, 11, 17, 30)) is False)
ok("sin fecha acordada no se sabe", entregado_a_tiempo(p, None) is None)

print("\n== conservación ==")
ok("última atención hace 15 años",
   ultima_atencion_hace_anios(["2010-01-01", "2011-12-20"], D(2026, 12, 20)) == 15)
ok("cumplieron los 15 años: cuenta la atención más reciente de cada paciente",
   cumplieron_retencion([{"paciente_documento": "1", "fecha": "2010-01-01"},
                         {"paciente_documento": "2", "fecha": "2010-01-01"},
                         {"paciente_documento": " 2 ", "fecha": "2020-05-05"},
                         {"paciente_documento": "3", "fecha": None}], D(2026, 12, 20)) == ["1"])

terminar()
