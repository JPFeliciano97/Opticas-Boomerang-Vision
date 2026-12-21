"""
Control de calidad de los lentes: qué hace falta para guardarlo, cuál es
el control que vale de cada trabajo y qué se cuenta en Dirección
Científica.
"""
import datetime
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.calidad import (CUMPLE, NO_CUMPLE, en_el_periodo, indicadores,  # noqa: E402
                            problema_control, ultimo_por_factura)

print("== qué hace falta para guardarlo ==")
ok("si cumple, el lote es lo único que se escribe", "lote" in (problema_control(CUMPLE, "  ", None) or ""))
ok("con el lote, se guarda", problema_control(CUMPLE, "L-123", None) is None)
ok("si no cumple, hay que decir qué", "no cumple" in (problema_control(NO_CUMPLE, "", " ") or ""))
ok("y entonces el lote no hace falta", problema_control(NO_CUMPLE, "", "EJE OD A 20") is None)

print("\n== el control que vale de cada trabajo ==")
r = [{"id": 1, "numero_factura": "F1", "resultado": NO_CUMPLE, "fecha": "2026-12-10T10:00:00-05:00",
      "laboratorio": "FALCON", "motivo": "EJE"},
     {"id": 2, "numero_factura": "F1", "resultado": CUMPLE, "fecha": "2026-12-14T10:00:00-05:00",
      "laboratorio": "FALCON"},
     {"id": 3, "numero_factura": 2, "resultado": NO_CUMPLE, "fecha": "2026-12-15T10:00:00-05:00",
      "laboratorio": "qarzo", "motivo": "RAYA"}]
u = ultimo_por_factura(r)
ok("el más reciente: el de después de devolverlo", u["F1"]["id"] == 2)
ok("el número de factura se lee como texto", "2" in u)

print("\n== lo que se cuenta ==")
i = indicadores(r, ["F1", "2", "F9"])
ok("con control que cumple: solo F1", i["con_control"] == 1 and i["entregados"] == 3)
ok("sin control: el rechazado y el que nunca se revisó", i["sin_control"] == ["2", "F9"])
ok("los rechazos, por laboratorio", i["rechazos"] == {"FALCON": ["EJE"], "QARZO": ["RAYA"]}, str(i["rechazos"]))
ok("los del mes, en hora Colombia",
   [x["id"] for x in en_el_periodo(r, datetime.date(2026, 12, 11), datetime.date(2026, 12, 15))] == [2])

terminar()
