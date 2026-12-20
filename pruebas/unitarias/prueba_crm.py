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

from nucleo.crm import (MOTIVO_CONTROL, MOTIVO_CUMPLE, dia_co,  # noqa: E402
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

terminar()
