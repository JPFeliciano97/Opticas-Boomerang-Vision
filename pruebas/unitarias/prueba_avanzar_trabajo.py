"""
Avanzar un trabajo de un toque: el paso siguiente y lo que lo impide.

El botón tiene que decir exactamente lo que va a pasar ("→ Enviar a
CERLENS", "→ Entregar sin cobrar el saldo"), no dejar enviar un trabajo
sin laboratorio, y la acción en lote solo puede juntar los trabajos que
de verdad están en ese paso, de ese laboratorio, y no los migrados.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.trabajos import (EN_LAB, ENTREGADO, PENDIENTE, RECIBIDO,  # noqa: E402
                             agrupar_por_laboratorio, problema_para_avanzar,
                             siguiente_estado, texto_avanzar,
                             trabajo_parado)

print("== el paso siguiente ==")
ok("pendiente -> en el laboratorio", siguiente_estado(PENDIENTE) == EN_LAB)
ok("en el laboratorio -> recibido", siguiente_estado(EN_LAB) == RECIBIDO)
ok("recibido -> entregado", siguiente_estado(RECIBIDO) == ENTREGADO)
ok("entregado no tiene siguiente", siguiente_estado(ENTREGADO) is None)

print("\n== lo que dice el botón ==")
ok("con laboratorio, dice a cuál va",
   texto_avanzar({"estado_lab": PENDIENTE, "laboratorio": "cerlens"}) == "→ Enviar a CERLENS")
ok("en el laboratorio: «llegó»",
   texto_avanzar({"estado_lab": EN_LAB, "laboratorio": "X"}) == "→ Llegó a la óptica")
ok("pagado: «entregar»",
   texto_avanzar({"estado_lab": RECIBIDO, "saldo": 0}) == "→ Entregar")
ok("con saldo: lo dice, para que no se entregue sin cobrar sin querer",
   texto_avanzar({"estado_lab": RECIBIDO, "saldo": 90000}) == "→ Entregar sin cobrar el saldo")
ok("una fila migrada sin estado cuenta como pendiente",
   texto_avanzar({"estado_lab": None, "laboratorio": None}) == "→ Enviar al laboratorio")

print("\n== lo que impide avanzar ==")
ok("no se envía sin laboratorio",
   problema_para_avanzar({"estado_lab": PENDIENTE, "laboratorio": "NO ASIGNADO"}))
ok("ni se avanza lo entregado", problema_para_avanzar({"estado_lab": ENTREGADO}))
ok("lo demás, sí",
   problema_para_avanzar({"estado_lab": EN_LAB, "laboratorio": None}) is None)

print("\n== la tanda de cada laboratorio ==")
T = [
    {"numero_factura": "1", "estado_lab": EN_LAB, "laboratorio": "CERLENS"},
    {"numero_factura": "2", "estado_lab": EN_LAB, "laboratorio": "cerlens "},
    {"numero_factura": "3", "estado_lab": EN_LAB, "laboratorio": "VISIONLAB"},
    {"numero_factura": "4", "estado_lab": RECIBIDO, "laboratorio": "CERLENS"},
    {"numero_factura": "5", "estado_lab": EN_LAB, "laboratorio": None},
    {"numero_factura": "6", "estado_lab": EN_LAB, "laboratorio": "CERLENS", "origen": "LEGADO"},
]
g = agrupar_por_laboratorio(T, EN_LAB)
ok("agrupa por laboratorio, escrito como sea",
   [t["numero_factura"] for t in g.get("CERLENS", [])] == ["1", "2"], str(g))
ok("cada laboratorio aparte", [t["numero_factura"] for t in g.get("VISIONLAB", [])] == ["3"])
ok("sin los que están en otro paso, sin laboratorio, ni los migrados",
   sorted(n["numero_factura"] for ts in g.values() for n in ts) == ["1", "2", "3"])

print("\n== parados, según el paso ==")
ok("pendiente 7 días: todavía no", trabajo_parado({"estado_lab": PENDIENTE}, 7) is None)
ok("pendiente 8 días: sin enviar", trabajo_parado({"estado_lab": PENDIENTE}, 8) == (PENDIENTE, "SIN ENVIAR"))
ok("con saldo y «PENDIENTE ABONO»: esperando abono",
   trabajo_parado({"estado_lab": PENDIENTE, "saldo": 370000, "fecha_entrega": "PENDIENTE ABONO"}, 63)
   == (PENDIENTE, "ESPERANDO ABONO"))
ok("en el laboratorio 15 días: todavía no", trabajo_parado({"estado_lab": EN_LAB}, 15) is None)
ok("en el laboratorio 16 días: sí", trabajo_parado({"estado_lab": EN_LAB}, 16) == (EN_LAB, "EN EL LABORATORIO"))
ok("llegado y sin recoger", trabajo_parado({"estado_lab": RECIBIDO}, 32) == (RECIBIDO, "SIN RECOGER"))
ok("entregado nunca", trabajo_parado({"estado_lab": ENTREGADO}, 400) is None)
ok("los migrados no cuentan", trabajo_parado({"estado_lab": PENDIENTE, "origen": "LEGADO"}, 900) is None)
ok("sin fecha de venta, nada", trabajo_parado({"estado_lab": PENDIENTE}, None) is None)

terminar()
