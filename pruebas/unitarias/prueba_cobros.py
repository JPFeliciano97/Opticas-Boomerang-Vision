"""
Corregir o anular un cobro de saldo: la factura se mueve con él.

Un cobro sube el abono de su factura y baja su saldo. Si se corrige o se
anula el cobro y la factura no se entera, el saldo deja de cuadrar con
lo cobrado. Y un cobro anulado tiene que dejar de contar en las sumas.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.cobros import (abono_desde_inicial, ajuste_de_venta, total_corregido,  # noqa: E402
                           cobros_vigentes, recargo_de)

# Factura de 500.000: abonó 200.000 al comprar y después cobró 100.000.
VENTA = {"numero_factura": "5423", "total": 500000, "abono": 300000,
         "saldo": 200000, "estado": "ACTIVA"}

print("== corregir el valor ==")
c, prob = ajuste_de_venta(VENTA, 100000, 150000)
ok("cobrar 50.000 más sube el abono y baja el saldo",
   c == {"abono": 350000, "saldo": 150000} and prob is None, f"{c} {prob}")
c, prob = ajuste_de_venta(VENTA, 100000, 10000)
ok("un cero de más corregido (100.000 -> 10.000) devuelve el saldo",
   c == {"abono": 210000, "saldo": 290000}, f"{c} {prob}")
c, prob = ajuste_de_venta(VENTA, 100000, 100000)
ok("sin cambio de valor, la factura queda igual",
   c == {"abono": 300000, "saldo": 200000}, f"{c} {prob}")

print("\n== anular ==")
c, prob = ajuste_de_venta(VENTA, 100000, 0)
ok("anular el cobro le devuelve a la factura su saldo",
   c == {"abono": 200000, "saldo": 300000}, f"{c} {prob}")

print("\n== lo que no se deja ==")
c, prob = ajuste_de_venta(VENTA, 100000, 400000)
ok("cobrar más que el total de la factura", c is None and prob, repr(prob))
c, prob = ajuste_de_venta(dict(VENTA, estado="ANULADA"), 100000, 0)
ok("tocar los cobros de una factura anulada", c is None and prob, repr(prob))
c, prob = ajuste_de_venta(VENTA, 100000, -1)
ok("un valor negativo", c is None and prob, repr(prob))
c, prob = ajuste_de_venta(dict(VENTA, abono=50000), 100000, 0)
ok("que el abono quede negativo", c is None and prob, repr(prob))

print("\n== qué cobros cuentan ==")
FILAS = [{"id_pago": 1, "estado": "ACTIVO"}, {"id_pago": 2, "estado": "ANULADO"},
         {"id_pago": 3}, {"id_pago": 4, "estado": " anulado "}]
ok("fuera los anulados, escritos como sea",
   [f["id_pago"] for f in cobros_vigentes(FILAS)] == [1, 3])
ok("sin la columna 'estado' todos cuentan, como antes de la migración",
   len(cobros_vigentes([{"id_pago": 1}, {"id_pago": 2}])) == 2)

print("\n== la comisión ==")
CON = {"BOLD", "ADDI", "CODENSA"}
ok("se recalcula con el valor nuevo", recargo_de(200000, "BOLD", 3.5, CON) == 7000)
ok("en efectivo no hay comisión", recargo_de(200000, "EFECTIVO", 3.5, CON) == 0)

print("\n== corregir el abono INICIAL de una factura ==")
c, p = abono_desde_inicial(500000, 100000, 150000)
ok("los cobros de después se suman tal cual", c == {"abono": 250000, "saldo": 250000}, str(c))
c, p = abono_desde_inicial(500000, 400000, 150000)
ok("no deja que inicial + cobros pase del total", c is None and "cobrado después" in p, str(p))
c, p = abono_desde_inicial(500000, 500000, 0)
ok("sin cobros, puede llegar justo al total", c == {"abono": 500000, "saldo": 0}, str(c))
c, p = abono_desde_inicial(500000, -1000, 0)
ok("ni negativo", c is None, str(p))

print("\n== corregir el total de una factura con descuento ==")
_v = {"subtotal": 120000, "descuento": 30000, "total": 90000}
ok("si el total no cambia (se corrigió otra cosa), no se tocan ni el total ni el subtotal",
   total_corregido(_v, 90000) == {})
ok("si cambia, el descuento se conserva y el subtotal es total + descuento",
   total_corregido(_v, 100000) == {"total": 100000, "subtotal": 130000}, str(total_corregido(_v, 100000)))
ok("y en el papel la cuenta da: subtotal − descuento = total",
   total_corregido(_v, 100000)["subtotal"] - _v["descuento"] == 100000)
ok("sin descuento, subtotal = total", total_corregido({"total": 50000}, 60000) == {"total": 60000, "subtotal": 60000})

terminar()
