"""
Venta Menor: lo que más se vende suelto, con su precio de siempre.

El precio es por unidad («x2» se divide) y el que más se repite (si
empatan, el más reciente). Las consultas no salen: tienen su desplegable.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.frecuentes import ventas_menores_frecuentes  # noqa: E402


def v(desc, total):
    return {"descripcion": desc, "total": total}


# Las más recientes primero.
VENTAS = [
    v("TORNILLO x2", 5000), v("TORNILLO", 3000), v("tornillo", 2500),
    v("SPRAY 60ML", 14000), v("SPRAY 60 ML", 13000), v("SPRAY 60ML", 13000),
    v("CONSULTA VIVIANA", 50000), v("CONSULTA VIVIANA", 50000),
    v("COLA RATON", 8000),
    v("PLAQUETAS", 0), v("PLAQUETAS", None),
]
r = ventas_menores_frecuentes(VENTAS)
print(r)
d = dict(r)
ok("lo más vendido primero", [x for x, _ in r] == ["TORNILLO", "SPRAY 60ML"], str(r))
ok("el precio por unidad: «TORNILLO x2» por $5.000 cuenta como $2.500", d.get("TORNILLO") == 2500, str(d))
ok("el que más se repite, con las variantes juntas", d.get("SPRAY 60ML") == 13000, str(d))
ok("sin las consultas", not any(x.startswith("CONSULTA") for x in d), str(d))
ok("sin lo que salió una vez ni lo que no tiene valor", "COLA RATON" not in d and "PLAQUETAS" not in d)
ok("sin datos, nada", ventas_menores_frecuentes([]) == [] and ventas_menores_frecuentes(None) == [])
terminar()
