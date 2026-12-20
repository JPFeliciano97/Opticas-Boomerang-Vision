"""
Los pagos frecuentes: qué se propone, con qué nombre y con qué valor.

Las variantes de un mismo concepto cuentan juntas y se proponen con un
solo nombre. El valor es el que más se repite (y si empatan, el último).
Lo anulado, lo que no es un gasto y lo viejo no cuenta.
"""
import pathlib
import sys
from datetime import datetime, timedelta, timezone

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.frecuentes import clave_concepto, pagos_frecuentes  # noqa: E402

TZ = timezone(timedelta(hours=-5))
AHORA = datetime(2026, 12, 20, 18, 0, tzinfo=TZ)


def g(desc, monto, dias, cat=None, tipo="DIARIO", met="EFECTIVO", estado="ACTIVO"):
    return {"descripcion": desc, "monto": float(monto), "categoria_gasto": cat,
            "tipo_gasto": tipo, "metodo_pago": met, "estado": estado,
            "fecha_gasto": (AHORA - timedelta(days=dias)).isoformat()}


print("== las variantes son el mismo concepto ==")
ok("«PAGO NOMINA ROSA», «ROSA NOMINA», «Nómina Rosa» -> una clave",
   len({clave_concepto(x) for x in
        ("NOMINA ROSA", "PAGO NOMINA ROSA", "ROSA NOMINA", "  Nómina  rosa ")}) == 1)
ok("pero Rosa y Nelson no", clave_concepto("NOMINA ROSA") != clave_concepto("NOMINA NELSON"))

GASTOS = (
    [g("NOMINA ROSA", 40000, d, "NOMINA") for d in (1, 2, 3, 4, 5)]
    + [g("PAGO NOMINA ROSA", 40000, d, "NOMINA") for d in (6, 7)]
    + [g("ROSA NOMINA", 30000, 8, "NOMINA")]
    + [g("BUSES Y TRANSMILENIO", m, d, "TRANSPORTE")
       for m, d in ((10000, 1), (10000, 2), (8000, 3), (10000, 4))]
    + [g("CONSULTA DRA ASTRID", 50000, d, "HONORARIOS POR CONSULTA", met="NEQUI")
       for d in (2, 9, 16)]
    + [g("PARQUEADERO", 5000, d) for d in (1, 2)]                       # solo 2: no
    + [g("ENEL", 90000, d, "SERVICIOS PUBLICOS") for d in (100, 130, 160)]   # viejos
    + [g("SALDO MAL ANOTADO", 1000, d, "NO ES UN GASTO") for d in (1, 2, 3)]
    + [g("PAGO LAB X", 1000, d, estado="ANULADO") for d in (1, 2, 3)]
)
CONOCIDOS = {"NOMINA ROSA": "NOMINA", "BUSES Y TRANSMILENIO": "TRANSPORTE"}
f = pagos_frecuentes(GASTOS, AHORA, conocidos=CONOCIDOS,
                     metodos=["EFECTIVO", "BOLD", "NEQUI", "DAVIPLATA"])
por = {x["concepto"]: x for x in f}

print("\n== qué se propone ==")
ok("la nómina de Rosa, con sus 8 registros juntos",
   por.get("NOMINA ROSA", {}).get("veces") == 8, str(por.get("NOMINA ROSA")))
ok("con el nombre de la casa, no con una variante", "PAGO NOMINA ROSA" not in por
   and "ROSA NOMINA" not in por, str(list(por)))
ok("y va primero, porque es la que más se repite", f and f[0]["concepto"] == "NOMINA ROSA")
ok("el valor que más se repite: 40.000", por["NOMINA ROSA"]["monto"] == 40000)
ok("los buses, por 10.000 (no por el 8.000 de una vez)",
   por.get("BUSES Y TRANSMILENIO", {}).get("monto") == 10000)
ok("la consulta, con su forma de pago (NEQUI) y su categoría",
   por.get("CONSULTA DRA ASTRID", {}).get("metodo") == "NEQUI"
   and por["CONSULTA DRA ASTRID"]["categoria"] == "HONORARIOS POR CONSULTA")

print("\n== qué no se propone ==")
ok("lo que se registró menos de 3 veces", "PARQUEADERO" not in por)
ok("lo de hace más de 90 días", "ENEL" not in por)
ok("lo marcado «NO ES UN GASTO»", "SALDO MAL ANOTADO" not in por)
ok("lo anulado", "PAGO LAB X" not in por)

print("\n== empates ==")
f2 = pagos_frecuentes([g("TINTO", 2000, 3), g("TINTO", 2500, 2), g("TINTO", 2000, 5),
                       g("TINTO", 2500, 1)], AHORA)
ok("si dos valores se repiten igual, gana el último que se pagó",
   f2 and f2[0]["monto"] == 2500, str(f2))
ok("una forma de pago fuera de la lista (DESCONOCIDO) no se propone",
   pagos_frecuentes([g("X Y", 1, d, met="DESCONOCIDO") for d in (1, 2, 3)], AHORA,
                    metodos=["EFECTIVO"])[0]["metodo"] is None)

terminar()
