"""
El historial de cambios: una fila por campo que cambió de verdad.

Lo que importa es tanto lo que se anota como lo que no: guardar sin
cambiar nada no deja historia, el sello de auditoría no es un dato, y
15.000 escrito como 15000.0 no es un cambio.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.historial import filas_de_historial  # noqa: E402

ANTES = {"id_gasto": 7, "descripcion": "MENSAJERIA", "monto": 50000.0,
         "metodo_pago": "Efectivo", "categoria_gasto": None}
CUANDO = "2026-12-20T10:00:00-05:00"

print("== se anota lo que cambia ==")
f = filas_de_historial("gastos_caja", 7, ANTES,
                       {"monto": 5000, "modificado_por": "X", "modificado_fecha": CUANDO},
                       "Rosa (Asesora)", CUANDO)
ok("una fila, la del valor", len(f) == 1 and f[0]["campo"] == "monto", str(f))
ok("con el antes y el después como texto",
   f and (f[0]["antes"], f[0]["despues"]) == ("50000", "5000"), str(f))
ok("con quién, cuándo, la tabla y el registro",
   f and f[0]["quien"] == "Rosa (Asesora)" and f[0]["cuando"] == CUANDO
   and f[0]["tabla"] == "gastos_caja" and f[0]["registro"] == "7", str(f))
ok("el sello de auditoría no se anota: no es un dato",
   not any(x["campo"].startswith("modificado_") for x in f))

print("\n== no se anota lo que no cambia ==")
ok("guardar sin cambiar nada no deja historia",
   filas_de_historial("gastos_caja", 7, ANTES, {"monto": 50000, "descripcion": "MENSAJERIA"},
                      "X", CUANDO) == [])
ok("15.000 como 15000.0 o '15000' es el mismo valor",
   filas_de_historial("t", 1, {"m": 15000.0}, {"m": "15000"}, "X", CUANDO) == [])
ok("vacío y nada son lo mismo",
   filas_de_historial("t", 1, {"c": None}, {"c": "  "}, "X", CUANDO) == [])

print("\n== pero sí lo que alguien cambió aunque parezca poco ==")
ok("'Efectivo' -> 'EFECTIVO' es un cambio que alguien hizo",
   len(filas_de_historial("t", 1, ANTES, {"metodo_pago": "EFECTIVO"}, "X", CUANDO)) == 1)
f = filas_de_historial("t", 1, ANTES, {"categoria_gasto": "OPERATIVOS"}, "X", CUANDO)
ok("completar un campo vacío queda con «antes» vacío",
   f and f[0]["antes"] is None and f[0]["despues"] == "OPERATIVOS", str(f))
f = filas_de_historial("t", 1, {"estado": "ACTIVA"}, {"estado": "ANULADA", "saldo": 0},
                       "X", CUANDO)
ok("varios campos, una fila por cada uno", len(f) == 2, str(f))

terminar()
