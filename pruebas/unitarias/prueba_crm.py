"""
«Ya le escribí»: cuándo cuenta, y quién volvió.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.crm import (MOTIVO_COBRO, MOTIVO_CONTROL, MOTIVO_CUMPLE,  # noqa: E402
                        cuando_cumple, cumpleanos_del_mes, dia_co, por_cobrar,
                        resultado_control, ultimo_contacto, ya_escrito)

HOY = datetime.date(2026, 12, 20)


def c(doc, motivo, cuando, quien="ROSA"):
    return {"paciente_documento": doc, "motivo": motivo, "cuando": cuando, "quien": quien}


print("== el día es el de Colombia ==")
ok("las 2 de la mañana UTC son el día anterior en Bogotá",
   dia_co("2026-12-20T02:00:00+00:00") == datetime.date(2026, 12, 19))

print("\n== el último, por motivo ==")
filas = [c("1", MOTIVO_CONTROL, "2026-11-01T15:00:00+00:00", "ROSA"),
         c("1", MOTIVO_CONTROL, "2026-12-10T15:00:00+00:00", "NELSON"),
         c("1", MOTIVO_CUMPLE, "2026-12-15T15:00:00+00:00")]
u = ultimo_contacto(filas, MOTIVO_CONTROL)
ok("se queda con el más reciente", u["1"]["quien"] == "NELSON", str(u))
ok("y no mezcla motivos", len(ultimo_contacto(filas, MOTIVO_CUMPLE)) == 1)

print("\n== cuándo cuenta como «ya se le escribió» ==")
ok("control: hace 10 días, sí",
   ya_escrito(c("1", MOTIVO_CONTROL, "2026-12-10T15:00:00+00:00"), MOTIVO_CONTROL, HOY))
ok("control: hace 40 días, ya toca otra vez",
   not ya_escrito(c("1", MOTIVO_CONTROL, "2026-11-10T15:00:00+00:00"), MOTIVO_CONTROL, HOY))
ok("cumpleaños: este mes, sí",
   ya_escrito(c("1", MOTIVO_CUMPLE, "2026-12-01T15:00:00+00:00"), MOTIVO_CUMPLE, HOY))
ok("cumpleaños: el de diciembre pasado no cuenta",
   not ya_escrito(c("1", MOTIVO_CUMPLE, "2025-12-20T15:00:00+00:00"), MOTIVO_CUMPLE, HOY))
ok("sin fila, no", not ya_escrito(None, MOTIVO_CONTROL, HOY))

print("\n== quién volvió ==")
filas = [c("1", MOTIVO_CONTROL, "2026-11-01T15:00:00+00:00"),
         c("1", MOTIVO_CONTROL, "2026-11-20T15:00:00+00:00"),  # recordatorio
         c("2", MOTIVO_CONTROL, "2026-11-05T15:00:00+00:00"),
         c("3", MOTIVO_CONTROL, "2026-11-05T15:00:00+00:00"),
         c("4", MOTIVO_CUMPLE, "2026-11-05T15:00:00+00:00"),   # otro motivo
         c("5", MOTIVO_CONTROL, "2026-08-01T15:00:00+00:00")]  # antes del periodo
visitas = {"1": datetime.date(2026, 11, 10),   # volvió después del 1er mensaje
           "2": datetime.date(2026, 10, 1),    # su última visita es de antes
           "4": datetime.date(2026, 12, 1),
           "5": datetime.date(2026, 9, 1)}
escritos, volvieron = resultado_control(filas, visitas, datetime.date(2026, 10, 1))
ok("cuenta a cada paciente una vez, solo por control, desde la fecha",
   escritos == 3, str(escritos))
ok("volvió quien tuvo consulta después del primer mensaje", volvieron == 1, str(volvieron))

print("\n== por cobrar ==")
_ventas = [
    {"numero_factura": "10", "saldo": 100000, "estado_lab": "Pendiente de enviar",
     "fecha_venta": "2026-11-01T10:00:00-05:00", "total": 300000},
    {"numero_factura": "11", "saldo": 50000, "estado_lab": "Entregado",
     "fecha_venta": "2026-12-01T10:00:00-05:00"},
    {"numero_factura": "12", "saldo": 80000, "estado_lab": "Entregado",
     "fecha_venta": "2026-10-01T10:00:00-05:00"},
    {"numero_factura": "13", "saldo": 70000, "estado_lab": "Recibido en Óptica",
     "fecha_venta": "2026-12-10T10:00:00-05:00"},
    {"numero_factura": "LEG-1", "saldo": 50000, "estado_lab": "Entregado", "origen": "LEGADO"},
    {"numero_factura": "14", "saldo": 0, "estado_lab": "Entregado"},
    {"numero_factura": "15", "saldo": 9000, "estado": "ANULADA"},
    {"numero_factura": "16", "saldo": 20000, "estado_lab": None,
     "fecha_venta": "2026-12-19T10:00:00-05:00"},
]
_c = por_cobrar(_ventas, HOY)
ok("fuera pagadas, anuladas y del cuaderno viejo",
   [x["numero_factura"] for x in _c] == ["12", "11", "13", "10", "16"],
   str([x["numero_factura"] for x in _c]))
ok("primero las entregadas, la más vieja delante", _c[0]["numero_factura"] == "12")
ok("con sus días", _c[0]["dias"] == 80, str(_c[0]["dias"]))
ok("sin estado cuenta como sin enviar", _c[-1]["paso"] == "Pendiente de enviar")
_f = {"cuando": "2026-12-15T10:00:00-05:00", "motivo": MOTIVO_COBRO}
ok("un recordatorio de pago vale una semana", ya_escrito(_f, MOTIVO_COBRO, HOY))
ok("a los 8 días se puede recordar otra vez",
   not ya_escrito({"cuando": "2026-12-12T10:00:00-05:00"}, MOTIVO_COBRO, HOY))

print("\n== cumpleaños del mes ==")
_pac = [
    {"documento": "a", "nombre_completo": "ya paso", "fecha_nacimiento": "1990-12-03"},
    {"documento": "b", "nombre_completo": "hoy", "fecha_nacimiento": "1975-12-20"},
    {"documento": "c", "nombre_completo": "dentro de poco", "fecha_nacimiento": "1980-12-25"},
    {"documento": "d", "nombre_completo": "mañana", "fecha_nacimiento": "1999-12-21T00:00:00"},
    {"documento": "e", "nombre_completo": "otro mes", "fecha_nacimiento": "1970-11-20"},
    {"documento": "f", "nombre_completo": "sin fecha"},
]
_cu = cumpleanos_del_mes(_pac, HOY)       # HOY es el 20 de diciembre
ok("solo los de este mes", [c["documento"] for c in _cu] == ["b", "d", "c", "a"],
   str([c["documento"] for c in _cu]))
ok("primero el de hoy, luego los que vienen y al final los que pasaron", _cu[0]["dias"] == 0
   and _cu[-1]["dias"] < 0)
ok("la edad es la que CUMPLE, aunque todavía no haya cumplido",
   next(c for c in _cu if c["documento"] == "c")["cumple"] == 46)
ok("cómo se dice cuándo", [cuando_cumple(d) for d in (0, 1, 5, -1, -17)] ==
   ["Hoy", "Mañana", "En 5 días", "Fue ayer", "Fue hace 17 días"])

print("\n== ¿cumple años estos días? ==")
from datetime import date as _d  # noqa: E402
from nucleo.crm import cumple_cerca, texto_cumple  # noqa: E402
_h = _d(2026, 12, 23)
ok("hoy", cumple_cerca("1981-12-23", _h) == (0, 45) and texto_cumple(0, 45) == "¡Hoy cumple 45 años! Felicítalo.")
ok("en 3 días", cumple_cerca("1981-12-26", _h) == (3, 45) and texto_cumple(3, 45) == "Cumple 45 años en 3 días.")
ok("mañana y ayer, dichos así", texto_cumple(1, 30) == "Cumple 30 años mañana."
   and texto_cumple(-1, 30) == "Cumplió 30 años ayer.")
ok("hace 2 días", cumple_cerca("1981-12-21", _h) == (-2, 45))
ok("más lejos, nada", cumple_cerca("1981-12-27", _h) is None and cumple_cerca("1990-06-01", _h) is None)
ok("cruza el año: el 30 de dic., quien cumple el 2 de enero",
   cumple_cerca("1990-01-02", _d(2026, 12, 30)) == (3, 37))
ok("y el 1 de enero, quien cumplió el 30 de dic.",
   cumple_cerca("1985-12-30", _d(2027, 1, 1)) == (-2, 41))
ok("nacido un 29 de febrero: en un año sin él, el 28",
   cumple_cerca("2000-02-29", _d(2027, 2, 27)) == (1, 27))
ok("sin fecha, o nacido hoy, nada", cumple_cerca(None, _h) is None and cumple_cerca("2026-12-23", _h) is None)

print("\n== clientes que vuelven ==")
from nucleo.crm import vuelven_del_mes  # noqa: E402
_vs = [
    {"numero_factura": "LEG-1", "paciente_documento": "A", "fecha_venta": "2023-05-10T10:00:00-05:00"},
    {"numero_factura": "5001", "paciente_documento": "A", "fecha_venta": "2026-12-05T10:00:00-05:00"},
    {"numero_factura": "5002", "paciente_documento": "B", "fecha_venta": "2026-12-06T10:00:00-05:00"},
    {"numero_factura": "5003", "paciente_documento": "B", "fecha_venta": "2026-12-06T16:00:00-05:00"},
    {"numero_factura": "5004", "paciente_documento": "C", "fecha_venta": "2026-12-07T10:00:00-05:00", "estado": "ANULADA"},
    {"numero_factura": "MEN-1", "paciente_documento": "D", "fecha_venta": "2026-12-08T10:00:00-05:00"},
    {"numero_factura": "5005", "paciente_documento": "", "fecha_venta": "2026-12-09T10:00:00-05:00"},
    {"numero_factura": "4900", "paciente_documento": "E", "fecha_venta": "2026-11-20T10:00:00-05:00"},
    {"numero_factura": "5006", "paciente_documento": "E", "fecha_venta": "2026-12-20T10:00:00-05:00"},
]
ok("vuelven A (del cuaderno viejo) y E (de noviembre); B, dos el mismo día, no",
   vuelven_del_mes(_vs, "2026-12") == (2, 4), str(vuelven_del_mes(_vs, "2026-12")))
ok("sin ventas del mes, (0, 0)", vuelven_del_mes(_vs, "2026-07") == (0, 0))

print("\n== consultas que terminan en compra ==")
from nucleo.crm import compraron_tras_consulta  # noqa: E402
_hs = [{"paciente_documento": "A", "fecha": "2026-12-01T10:00:00-05:00"},
       {"paciente_documento": "A", "fecha": "2026-12-03T10:00:00-05:00"},   # el mismo, una vez
       {"paciente_documento": "B", "fecha": "2026-12-10T10:00:00-05:00"},
       {"paciente_documento": "C", "fecha": "2026-12-12T10:00:00-05:00"},
       {"paciente_documento": "D", "fecha": "2026-11-28T10:00:00-05:00"}]   # de otro mes
_vs2 = [{"numero_factura": "1", "paciente_documento": "A", "fecha_venta": "2026-12-03T12:00:00-05:00"},
        {"numero_factura": "2", "paciente_documento": "B", "fecha_venta": "2027-02-10T12:00:00-05:00"},  # muy tarde
        {"numero_factura": "MEN-3", "paciente_documento": "C", "fecha_venta": "2026-12-12T12:00:00-05:00"}]
ok("de 3 examinados en diciembre, compró 1 (A); B compró tarde y C solo una venta menor",
   compraron_tras_consulta(_hs, _vs2, "2026-12") == (1, 3), str(compraron_tras_consulta(_hs, _vs2, "2026-12")))

from nucleo.crm import texto_contacto  # noqa: E402
ok("qué se le dijo en cada mensaje",
   texto_contacto("TRABAJO_LISTO:5430") == "📣 Sus gafas están listas (factura 5430)"
   and texto_contacto("TRABAJO_DEMORA:5431") == "⏳ Sus gafas se demoran (factura 5431)"
   and texto_contacto(MOTIVO_CONTROL) == "🔄 Invitación al control anual"
   and texto_contacto("OTRA COSA") == "OTRA COSA" and texto_contacto(None) == "Mensaje")

from nucleo.crm import para_seguimiento  # noqa: E402
_hoy_s = _d(2026, 12, 23)
_vs_s = [
    {"numero_factura": "A1", "estado_lab": "Entregado", "fecha_entrega": "2026-12-10 10:00",
     "titular_nombre": "ANA", "descripcion": "LENTES BLUE"},                         # 13 días
    {"numero_factura": "A2", "estado_lab": "Entregado", "fecha_entrega": "2026-12-01 10:00",
     "descripcion": "LENTES PROGRESIVOS", "adicion": ""},                            # se entregó el 15
    {"numero_factura": "A3", "estado_lab": "Entregado", "fecha_entrega": "2026-12-20 10:00"},  # 3 días
    {"numero_factura": "A4", "estado_lab": "Recibido en Óptica", "fecha_entrega": "2026-12-10 10:00"},
    {"numero_factura": "A5", "estado_lab": "Entregado", "fecha_entrega": "2026-11-01 10:00"},  # 52 días
    {"numero_factura": "MEN-1", "estado_lab": "Entregado", "fecha_entrega": "2026-12-10"},
    {"numero_factura": "LEG-7", "estado_lab": "Entregado", "fecha_entrega": "2026-12-10", "origen": "LEGADO"},
]
_r_s = para_seguimiento(_vs_s, {"A2": _d(2026, 12, 15)}, _hoy_s)
ok("seguimiento: las entregadas hace 1 a 3 semanas, progresivos primero",
   [(x["numero_factura"], x["dias"], x["adicion"]) for x in _r_s] == [("A2", 8, True), ("A1", 13, False)],
   str(_r_s))
ok("y el mensaje queda en la ficha", texto_contacto("ADAPTACION:A1") == "👓 Seguimiento de la adaptación (factura A1)")

terminar()
