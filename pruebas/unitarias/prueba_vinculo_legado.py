"""
Cuando una fila del cuaderno viejo es la MISMA venta que una factura.

Los numeros del cuaderno se repiten entre anos y entre hojas, asi que
el numero por si solo no basta: tienen que cuadrar tambien la hoja y
la fecha. Si no, a un paciente le aparece en su ficha el trabajo de
otra persona de otro ano, que es el peor error posible aqui.

Los celulares son inventados y conservan la forma de las celdas
reales (dos numeros en una celda, un numero pegado a una nota, un
fijo de 7 digitos junto a un celular).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar  # noqa: E402

f = funciones_de_app(["legado_cuadra_con_factura", "telefonos_de",
                      "HOJAS_NUMERO_NO_ES_FACTURA"])
cuadra = f["legado_cuadra_con_factura"]
tels = f["telefonos_de"]
# La hoja del tercero se toma de app.py en vez de copiarla aqui: si
# manana cambia la lista, la prueba la sigue sola.
HOJA_AJENA = f["HOJAS_NUMERO_NO_ES_FACTURA"][-1]
HOJA_B = "TRABAJOS PARA REALIZAR (B)"


def comparar(caso, obtenido, esperado):
    ok(caso, obtenido == esperado, f"esperado={esperado!r} obtenido={obtenido!r}")


print("== legado_cuadra_con_factura ==")
# Una hoja cuyos numeros NO son numeros de factura: el 1406 del
# cuaderno de 2022 cae sobre una factura de 2019 que es de otra venta.
comparar("hoja (B) con numero que choca -> se rechaza",
         cuadra({"hoja": HOJA_B, "fecha": "2022-11-06"}, "2019-04-13"), False)
comparar("misma fecha exacta -> se acepta",
         cuadra({"hoja": "LENTES OFTALMICOS", "fecha": "2019-04-13"},
                "2019-04-13"), True)
comparar("dos dias de diferencia -> se acepta",
         cuadra({"hoja": "TRABAJOS PARA REALIZAR (A)", "fecha": "2019-04-15"},
                "2019-04-13"), True)
comparar("ocho dias de diferencia -> se rechaza",
         cuadra({"hoja": "LENTES OFTALMICOS", "fecha": "2019-04-21"},
                "2019-04-13"), False)
comparar("hoja que no choca y sin fecha -> se acepta",
         cuadra({"hoja": "TRABAJOS 2022", "fecha": None}, "2023-07-18"), True)
# De la hoja del tercero solo 3 nombres coinciden y 14 discrepan, y 64
# de sus 81 numeros caen sobre facturas del sistema nuevo: se excluye
# entera, con fecha o sin ella.
comparar("cuaderno de un tercero, sin fecha -> se rechaza",
         cuadra({"hoja": HOJA_AJENA, "fecha": None}, "2023-07-18"), False)
comparar("cuaderno de un tercero, aun con la fecha igual -> se rechaza",
         cuadra({"hoja": HOJA_AJENA, "fecha": "2023-07-18"}, "2023-07-18"), False)
comparar("hoja (B) sin fecha -> se rechaza igual",
         cuadra({"hoja": HOJA_B, "fecha": None}, "2023-07-18"), False)
comparar("factura con fecha con hora completa",
         cuadra({"hoja": "TRABAJOS 2022", "fecha": "2022-03-04"},
                "2022-03-04T15:22:01+00:00"), True)
comparar("fecha ilegible -> se rechaza, no revienta",
         cuadra({"hoja": "TRABAJOS 2022", "fecha": "no-es-fecha"},
                "2022-03-04"), False)

print("\n== telefonos_de: celdas con la forma de las reales ==")
comparar("dos celulares separados por guion",
         tels("3103330033-3104440044"), ["3103330033", "3104440044"])
comparar("dos celulares separados por barra",
         tels("3105550055/3106660066"), ["3105550055", "3106660066"])
comparar("celular pegado a una nota (el caso que arruinaba la busqueda)",
         tels("310777007782LENTE IZQUIERDO"), ["3107770077"])
comparar("fijo de 7 digitos y celular juntos",
         tels("7700078-3108880088"), ["3108880088"])
comparar("solo un fijo -> se devuelve el fijo", tels("7700072"), ["7700072"])
comparar("vacio", tels(""), [])
comparar("None", tels(None), [])
comparar("no repite el mismo celular dos veces",
         tels("3104440044 / 3104440044"), ["3104440044"])

terminar()
