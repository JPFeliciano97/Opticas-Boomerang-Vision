"""
El respaldo tiene que llevarse TODAS las tablas.

Supabase en plan gratuito no hace copias automáticas: el único respaldo
que existe es el que se baja el dueño. Y el respaldo que había se
llamaba "completo" llevando cinco tablas de veintiséis -- faltaban los
abonos, los pagos a laboratorios, el cuaderno viejo entero y nueve años
de histórico. El archivo se descargaba igual, así que nadie se enteraba.

Lo que esta prueba vigila de verdad: que toda tabla que la aplicación
toca esté en la lista del respaldo. Si mañana se añade una tabla y se
olvida en la lista, esto falla.
"""
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import archivos_de_la_app, funciones_de_app, ok, terminar  # noqa: E402

f = funciones_de_app(["TABLAS_RESPALDO", "TABLAS_FUERA_DEL_RESPALDO", "_celda_para_excel"])
FUERA = f["TABLAS_FUERA_DEL_RESPALDO"]
TABLAS_RESPALDO = f["TABLAS_RESPALDO"]
celda = f["_celda_para_excel"]

tablas = [t for t, _hoja, _grupo in TABLAS_RESPALDO]
hojas = [h for _t, h, _grupo in TABLAS_RESPALDO]

print(f"== la lista del respaldo tiene {len(TABLAS_RESPALDO)} tablas ==")

# Lo que la aplicación lee o escribe de verdad, sacado del código.
src = "\n".join(f.read_text(encoding="utf-8") for f in archivos_de_la_app())
usadas = set(re.findall(r'table\("([a-z_0-9]+)"\)', src))
usadas |= set(re.findall(r'traer_todas_las_filas\(\s*"([a-z_0-9]+)"', src))
# Las lecturas con caché: consulta("tabla", ...).
usadas |= set(re.findall(r'consulta\(\s*"([a-z_0-9]+)"', src))
print(f"   la aplicación toca {len(usadas)} tablas: {', '.join(sorted(usadas))}")

faltan = sorted(usadas - set(tablas) - set(FUERA))
ok("todas las tablas que la aplicación toca están en el respaldo",
   not faltan, f"faltan en TABLAS_RESPALDO: {faltan}" if faltan else "")
# Las que se dejan fuera, solo con su porqué y sin estar a la vez dentro.
ok("las que se dejan fuera dicen por qué, y no están también dentro",
   all(str(r).strip() for r in FUERA.values()) and not set(FUERA) & set(tablas), str(FUERA))
ok("los hashes de las contraseñas no van al Excel", "usuarios_app" not in tablas)

# Las que faltaban antes, nombradas una por una: si alguien vuelve a
# recortar la lista, se sabe exactamente qué se perdería.
for tabla, que_es in [
    ("pagos_saldos", "los abonos y recaudos de las facturas"),
    ("movimientos_inventario", "el rastro de qué entró y salió de la vitrina"),
    ("laboratorios", "el catálogo de laboratorios"),
    ("facturas_laboratorio", "lo que los laboratorios cobran"),
    ("pagos_laboratorio", "lo que ya se les pagó"),
    ("registro_legado", "el cuaderno viejo entero"),
    ("configuracion", "las plantillas y los ajustes"),
    ("historico_ventas", "nueve años de ventas del Excel"),
    ("historico_gastos", "nueve años de gastos del Excel"),
    ("historico_monturas", "el histórico de monturas"),
    ("historico_control_diario", "el control diario viejo"),
]:
    ok(f"el respaldo lleva {tabla} ({que_es})", tabla in tablas)

print("\n== las hojas del Excel son válidas ==")
ok("no hay dos hojas con el mismo nombre", len(set(hojas)) == len(hojas),
   f"{len(hojas)} hojas, {len(set(hojas))} nombres distintos")
largas = [h for h in hojas if len(h) > 31]
ok("ninguna pasa de 31 caracteres (el límite de Excel)", not largas,
   f"demasiado largas: {largas}")
raros = [h for h in hojas if re.search(r"[\[\]:*?/\\]", h)]
ok("ninguna lleva caracteres que Excel no admite", not raros, f"{raros}")
ok("cada tabla aparece una sola vez", len(set(tablas)) == len(tablas))

print("\n== celdas que tumbarían el archivo ==")
# Un solo valor raro revienta la generación del Excel entero y el
# usuario se queda sin respaldo.
ok("un diccionario se guarda como texto", celda({"a": 1}) == "{'a': 1}",
   repr(celda({"a": 1})))
ok("una lista también", celda([1, 2]) == "[1, 2]", repr(celda([1, 2])))
ok("un texto larguísimo se recorta", len(celda("x" * 40000)) == 32000,
   f"quedó en {len(celda('x' * 40000))}")
ok("los caracteres de control se quitan", celda("ab\x00\x07c") == "abc",
   repr(celda("ab\x00\x07c")))
for v in (None, 1, 1.5, True):
    ok(f"{v!r} se queda igual", celda(v) is v or celda(v) == v, repr(celda(v)))

terminar()
