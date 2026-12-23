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

from nucleo.calidad import (CUMPLE, NO_CUMPLE, control_abierto, en_el_periodo,  # noqa: E402
                            fila_formato, indicadores, lensometria_a_guardar,
                            material_de_descripcion, problema_aprobar, problema_control,
                            ultimo_por_factura)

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

print("\n== el material, de la descripción de la factura ==")
for desc, esperado in (("LENTES POLY AR BLUE", "Policarbonato"), ("LENTE POLICARBONATO", "Policarbonato"),
                       ("CR BLANCO AR", "1.56"), ("LENTES CR-39", "1.56"), ("LENTES 1,56 AR", "1.56"),
                       ("LENTES 1,60 AR", "1.60"),
                       ("LENTES 1.6 AR", "1.60"), ("ALTO INDICE 1.67", "1.67"), ("1.74 AR", "1.74"),
                       ("MONTURA REF. DZM110", None), (None, None)):
    ok(f"«{desc}» → {esperado}", material_de_descripcion(desc) == esperado, str(material_de_descripcion(desc)))
ok("un precio no es un índice («1.600.000»)", material_de_descripcion("PROMO 1.600.000") is None)
ok("si dice dos materiales, no se adivina", material_de_descripcion("POLY O 1.60") is None)

print("\n== qué control se completa y qué se puede aprobar ==")
ok("el pendiente (lote anotado antes de revisar) se completa", control_abierto({"id": 1, "resultado": None})["id"] == 1)
ok("el aprobado se corrige en su misma fila", control_abierto({"id": 2, "resultado": CUMPLE})["id"] == 2)
ok("tras un rechazo, el lente que llega es otro: fila nueva", control_abierto({"id": 3, "resultado": NO_CUMPLE}) is None)
ok("sin control, fila nueva", control_abierto(None) is None)
ok("lo que sigue en el laboratorio no se aprueba", "no ha llegado" in (problema_aprobar("En Laboratorio", "L1") or ""))
ok("ni lo que no se ha enviado", "no ha llegado" in (problema_aprobar("Pendiente de enviar", "L1") or ""))
ok("sin lote, tampoco", "lote" in (problema_aprobar("Recibido en Óptica", " ") or ""))
ok("recibido o entregado, con lote, sí", problema_aprobar("Recibido en Óptica", "L1") is None
   and problema_aprobar("Entregado", "L1") is None)

print("\n== la fila del formato ==")
venta = {"numero_factura": "5612", "fecha_venta": "2026-12-02T10:00:00-05:00",
         "fecha_entrega": "2026-12-05 17:30", "rx_final_od": "-1.00 -0.50 x 180",
         "rx_final_oi": "-1.25", "adicion": "+2.00", "laboratorio": "falcon",
         "descripcion": "LENTES POLY AR", "estado_lab": "Entregado"}
f = fila_formato(venta, None, "")
ok("de antes del historial: ingreso = venta, salida = entrega acordada (sin la hora)",
   f["Fecha ingreso"] == "02/12/2026" and f["Fecha de salida"] == "05/12/2026", str(f))

print("\n== las fechas del formato (Res. 4396, 8.2 c: la de ingreso del lente) ==")
from nucleo.calidad import fechas_formato  # noqa: E402
ok("con el historial: el día que llegó y el día que se entregó, en hora de Colombia",
   fechas_formato(venta, None, "2026-12-21T02:30:00+00:00", "2026-12-23T15:00:00+00:00")
   == ("20/12/2026", "23/12/2026"))
ok("sin el paso anotado, el día del control ya revisado",
   fechas_formato(venta, {"resultado": CUMPLE, "fecha": "2026-12-22T11:00:00-05:00"})[0] == "22/12/2026")
ok("un control sin revisar (solo el lote) no cuenta como llegada",
   fechas_formato({**venta, "estado_lab": "En Laboratorio"},
                  {"resultado": None, "lote": "L1", "fecha": "2026-12-22T11:00:00-05:00"}) == ("", ""))
ok("en el laboratorio: ni ingreso ni salida (no la fecha de la venta ni la entrega acordada)",
   fechas_formato({**venta, "estado_lab": "En Laboratorio"}) == ("", ""))
ok("recibido sin entregar: el ingreso, sin salida",
   fechas_formato({**venta, "estado_lab": "Recibido en Óptica"}, None, "2026-12-21T15:00:00+00:00")
   == ("21/12/2026", ""))
ok("la fórmula solicitada, con la adición", f["Fórmula solicitada"] == "OD -1.00 -0.50 x 180° / OI -1.25 / ADD +2.00")
ok("sin registro sanitario anotado: PENDIENTE", f["Registro sanitario"] == "PENDIENTE")
ok("la lensometría es, por defecto, la fórmula solicitada (aun sin aprobar)",
   f["Lensometría"] == f["Fórmula solicitada"] and f["Aprobado"] is False and f["Resultado"] == "PENDIENTE")
ok("el material sugerido de la descripción", f["Material"] == "Policarbonato")
f = fila_formato(venta, {"resultado": CUMPLE, "lote": "L-9", "material": "1.67",
                         "registro_sanitario": "INVIMA X"}, "INVIMA NUEVO")
ok("aprobado: la lensometría es la misma fórmula", f["Lensometría"] == f["Fórmula solicitada"]
   and f["Aprobado"] is True and f["Resultado"] == "SÍ")
ok("lo guardado manda sobre lo sugerido", f["Material"] == "1.67" and f["Lote"] == "L-9")
ok("y el registro sanitario es el que tenía al aprobarlo", f["Registro sanitario"] == "INVIMA X")
ok("si se corrigió, la lensometría guardada", fila_formato(
    venta, {"lensometria": "OD -1.00 -0.75 x 180° / OI -1.25 / ADD +2.00"}, "")["Lensometría"]
   == "OD -1.00 -0.75 x 180° / OI -1.25 / ADD +2.00")
_formula = "OD -1.00 -0.50 x 180° / OI -1.25 / ADD +2.00"
ok("igual a la fórmula no se guarda (sigue a la fórmula)", lensometria_a_guardar(_formula, _formula) is None
   and lensometria_a_guardar("od -1.00  -0.50 X 180° / oi -1.25 / add +2.00", _formula) is None)
ok("vacía tampoco: vuelve a ser la fórmula", lensometria_a_guardar("  ", _formula) is None)
ok("con los mismos números escrita de otra manera, tampoco (sin «°», con coma)",
   lensometria_a_guardar("OD -1,00 -0,50 x 180 / OI -1,25 / ADD +2,00", _formula) is None)
ok("pero un solo ojo no basta para decir que es la misma",
   lensometria_a_guardar("OD -1.00 -0.50 x 180", _formula) == "OD -1.00 -0.50 x 180")
ok("distinta se guarda tal cual", lensometria_a_guardar(" OD -1.00 -0.75 x 180° ", _formula) == "OD -1.00 -0.75 x 180°")
ok("un rechazo dice NO", fila_formato(venta, {"resultado": NO_CUMPLE}, "")["Resultado"] == "NO")

print("\n== no se entrega sin el control aprobado (Res. 4396, 10.1 f) ==")
from nucleo.calidad import problema_entregar  # noqa: E402
con_lab = {"laboratorio": "FALCON"}
ok("con laboratorio y sin control, no se entrega", "control de calidad" in (problema_entregar(con_lab, None) or ""))
ok("con el lote anotado pero sin revisar, tampoco",
   problema_entregar(con_lab, {"lote": "L-1", "resultado": None}) is not None)
ok("devuelto al laboratorio, tampoco", problema_entregar(con_lab, {"resultado": NO_CUMPLE}) is not None)
ok("aprobado, sí", problema_entregar(con_lab, {"resultado": CUMPLE}) is None)
ok("sin laboratorio (una montura sola, una venta menor), no aplica",
   all(problema_entregar({"laboratorio": x}, None) is None for x in (None, "", "NO ASIGNADO", "nan")))

print("\n== en el laboratorio sin decir cuál: no se escapa del control ==")
from nucleo.calidad import falta_laboratorio  # noqa: E402
for _est in ("En Laboratorio", "Recibido en Óptica"):
    ok(f"«{_est}» sin laboratorio: falta el laboratorio y no se entrega sin el control",
       falta_laboratorio({"estado_lab": _est, "laboratorio": None})
       and "laboratorio" in (problema_entregar({"estado_lab": _est, "laboratorio": "NO ASIGNADO"}, None) or ""))
ok("aprobado, ya se entrega", problema_entregar({"estado_lab": "Recibido en Óptica"}, {"resultado": CUMPLE}) is None)
ok("un traspaso o una montura sola (sin pasar por el laboratorio) no lleva control",
   not falta_laboratorio({"estado_lab": "Pendiente de enviar"})
   and problema_entregar({"estado_lab": "Pendiente de enviar", "laboratorio": None}, None) is None)
ok("con laboratorio no falta nada de eso",
   not falta_laboratorio({"estado_lab": "Recibido en Óptica", "laboratorio": "FALCON"}))
ok("un «0» (o algo sin letras) anotado como laboratorio cuenta como si faltara",
   all(falta_laboratorio({"estado_lab": "Recibido en Óptica", "laboratorio": x})
       for x in ("0", " 0 ", "00", "1", "-")))
ok("un laboratorio de nombre corto pero con letras sí vale (J+N)",
   not falta_laboratorio({"estado_lab": "Recibido en Óptica", "laboratorio": "J+N"}))

print("\n== entregados sin el control (al cobrar no se frena) ==")
from nucleo.calidad import entregados_sin_control  # noqa: E402
ventas = [{"numero_factura": "F1", "laboratorio": "FALCON", "estado_lab": "Entregado"},
          {"numero_factura": "F2", "laboratorio": "FALCON", "estado_lab": "Entregado"},
          {"numero_factura": "F3", "laboratorio": "FALCON", "estado_lab": "Entregado"},
          {"numero_factura": "F4", "laboratorio": None, "estado_lab": "Entregado"},
          {"numero_factura": "F5", "laboratorio": "FALCON", "estado_lab": "Recibido en Óptica"}]
entregas = {"F1": datetime.date(2026, 12, 23), "F2": datetime.date(2026, 12, 23),
            "F3": datetime.date(2026, 12, 1), "F4": datetime.date(2026, 12, 23)}
ultimos = {"F2": {"resultado": CUMPLE}}
ok("solo el entregado sin control aprobado, desde que se lleva el control (ni el aprobado, ni "
   "uno de antes, ni uno sin laboratorio, ni uno sin entregar)",
   entregados_sin_control(ventas, entregas, ultimos) == ["F1"])

print("\n== los lentes que esperan su control en la óptica ==")
from nucleo.calidad import esperan_control  # noqa: E402
trabajos = [{"numero_factura": 7, "laboratorio": "FALCON", "estado_lab": "Recibido en Óptica"},
            {"numero_factura": 8, "laboratorio": "FALCON", "estado_lab": "Recibido en Óptica"},
            {"numero_factura": 9, "laboratorio": "FALCON", "estado_lab": "Recibido en Óptica"},
            {"numero_factura": 10, "laboratorio": "FALCON", "estado_lab": "En Laboratorio"},
            {"numero_factura": 11, "laboratorio": "NO ASIGNADO", "estado_lab": "Recibido en Óptica"},
            {"numero_factura": 12, "laboratorio": "FALCON", "estado_lab": "Entregado"}]
ultimos = {"8": {"resultado": CUMPLE}, "9": {"resultado": NO_CUMPLE}}
ok("esperan el que llegó sin revisar, el que volvió tras devolverlo y el recibido sin el "
   "laboratorio anotado (no el aprobado, ni el que sigue en el laboratorio, ni uno ya entregado)",
   esperan_control(trabajos, ultimos) == ["11", "7", "9"])
ok("sin trabajos, nada", esperan_control(None, {}) == [])

print("\n== el fabricante y los nombres comerciales de cada laboratorio ==")
from nucleo.calidad import lista_de_nombres, nombres_comerciales_para  # noqa: E402
ok("la lista guardada: en mayúscula, sin espacios de más ni repetidos ni vacíos",
   lista_de_nombres(["varilux  comfort", "Crizal", "VARILUX COMFORT", "", None]) == ["VARILUX COMFORT", "CRIZAL"])
ok("también si viene como texto (JSON o separado por comas)",
   lista_de_nombres('["hoyalux"]') == ["HOYALUX"] and lista_de_nombres("a, b\nc") == ["A", "B", "C"]
   and lista_de_nombres(None) == [] and lista_de_nombres(7) == [])
_usados = [{"laboratorio": "FALCON", "nombre_comercial": "eyezen"},
           {"laboratorio": "falcon", "nombre_comercial": "Varilux"},
           {"laboratorio": "FALCON", "nombre_comercial": "VARILUX"},
           {"laboratorio": "QARZO", "nombre_comercial": "HOYALUX"},
           {"laboratorio": "FALCON", "nombre_comercial": "crizal"},
           {"laboratorio": "FALCON", "nombre_comercial": None}]
ok("para escoger: los anotados primero y luego los usados con ESE laboratorio, el más usado primero",
   nombres_comerciales_para("Falcon", ["CRIZAL", "transitions"], _usados)
   == ("CRIZAL", "TRANSITIONS", "VARILUX", "EYEZEN"))
ok("sin nada anotado ni usado, ninguno", nombres_comerciales_para("CERLENTS", [], _usados) == ())
_v_fab = {"numero_factura": "1", "laboratorio": "FALCON", "rx_final_od": "-1.00", "rx_final_oi": "-1.00"}
ok("en el formato, sin fabricante en el control, el del laboratorio",
   fila_formato(_v_fab, None, "", fabricante_lab="ESSILOR")["Fabricante"] == "ESSILOR"
   and fila_formato(_v_fab, {"fabricante": "HOYA"}, "", fabricante_lab="ESSILOR")["Fabricante"] == "HOYA")

print("\n== los trabajos que saldrían con el registro sanitario PENDIENTE ==")
from nucleo.calidad import sin_registro_sanitario  # noqa: E402
_registros = {"FALCON": "INVIMA 1"}
ventas = [{"numero_factura": 1, "laboratorio": "falcon"},
          {"numero_factura": 2, "laboratorio": "QARZO"},
          {"numero_factura": 3, "laboratorio": "QARZO "},
          {"numero_factura": 4, "laboratorio": "GIRALENS"},
          {"numero_factura": 5, "laboratorio": "GIRALENS"},
          {"numero_factura": 6, "laboratorio": "CERLENTS"},
          {"numero_factura": 7, "laboratorio": "NO ASIGNADO"},
          {"numero_factura": 8, "laboratorio": None, "estado_lab": "Recibido en Óptica"}]
ok("por laboratorio, el que más primero (ni el que lo tiene anotado, ni el que su control ya lo "
   "guardó, ni uno sin laboratorio aunque esté recibido)",
   list(sin_registro_sanitario(ventas, {"5": {"registro_sanitario": "INVIMA 9"}},
                               lambda lab: _registros.get(str(lab).strip().upper(), "")).items())
   == [("QARZO", 2), ("CERLENTS", 1), ("GIRALENS", 1)])

terminar()
