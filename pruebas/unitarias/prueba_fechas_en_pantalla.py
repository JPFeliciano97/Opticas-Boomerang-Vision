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

from nucleo.formato import fecha_corta, nombre_mes  # noqa: E402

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

terminar()
