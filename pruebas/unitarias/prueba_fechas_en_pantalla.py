"""
Fechas y meses como se leen en Colombia.

Las tablas de Pagos a Laboratorios enseñaban «2026-03-15» y los
desplegables de mes «2026-03»; el resto de la app usa dd/mm/aaaa y el
nombre del mes. Estas dos funciones son las que lo igualan.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.formato import fecha_corta, nombre_mes, pl, porcentaje  # noqa: E402

print("== fecha_corta ==")
for valor, esperado in (("2026-03-15", "15/03/2026"),
                        ("2026-03-15T10:30:00-05:00", "15/03/2026"),
                        (None, "—"), ("", "—"), ("None", "—"), ("nan", "—"),
                        ("sin fecha", "sin fecha")):
    ok(f"{valor!r} → {esperado!r}", fecha_corta(valor) == esperado, repr(fecha_corta(valor)))
ok("lo vacío puede decir otra cosa", fecha_corta(None, vacio="") == "")

print("\n== nombre_mes ==")
for valor, esperado in (("2026-03", "Marzo 2026"), ("2025-12", "Diciembre 2025"),
                        ("2026-01-15", "Enero 2026"), ("raro", "raro"), ("2026-13", "2026-13")):
    ok(f"{valor!r} → {esperado!r}", nombre_mes(valor) == esperado, repr(nombre_mes(valor)))

print("\n== pl: singular y plural en vez de «(s)» ==")
for n, texto, esperado in ((1, " día(s)", " día"), (7, " día(s)", " días"),
                           (0, " trabajo(s)", " trabajos"),
                           (1, " venta(s) menor(es)", " venta menor"),
                           (3, " venta(s) menor(es)", " ventas menores"),
                           (2, " devolución(es)", " devoluciones"),
                           (1, " producto(s) no cuadra(n)", " producto no cuadra"),
                           (5, " producto(s) no cuadra(n)", " productos no cuadran"),
                           (1.0, " pago(s)", " pago"), (None, " pago(s)", " pagos")):
    ok(f"{n} ·{texto} →{esperado}", pl(n, texto) == esperado, repr(pl(n, texto)))

print("\n== porcentaje con coma decimal ==")
for v, d, esperado in ((66.34, 1, "66,3%"), (100, 1, "100,0%"), (82.0, 0, "82%"), ("x", 1, "")):
    ok(f"{v!r} → {esperado!r}", porcentaje(v, d) == esperado, repr(porcentaje(v, d)))

terminar()
