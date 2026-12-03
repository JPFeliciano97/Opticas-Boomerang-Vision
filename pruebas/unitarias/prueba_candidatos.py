"""
Al buscar un paciente, cada persona debe salir UNA vez.

La misma persona puede estar en el registro antiguo con cedula y en su
factura vieja solo con el nombre: antes salia dos veces como dos
candidatos distintos y habia que adivinar cual abrir. Pero juntar de
mas tampoco vale: una madre y su hija con el mismo celular son dos
personas y tienen que seguir separadas.

Nombres, cedulas y celulares inventados.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import cliente_falso, funciones_de_app, ok, terminar  # noqa: E402

CEL_COMPARTIDO = "3102220022"      # el de la madre y la hija

DB = {
    "pacientes": [],
    "historias_clinicas": [],
    "registro_legado": [
        {"id": 1, "hoja": "TRABAJOS 2022", "fecha": "2020-11-13",
         "numero_factura": "LEG-2638", "numero_origen": "2638",
         "factura_norm": "2638", "nombre": "CARLOS PRUEBA",
         "nombre_norm": "CARLOS PRUEBA", "cedula": "1099999001",
         "celular": "3101110011", "celular_norm": "3101110011",
         "origen": "LEGADO"},
        {"id": 6, "hoja": "TRABAJOS 2022", "fecha": "2020-07-21",
         "numero_factura": "LEG-2387", "numero_origen": "2387",
         "factura_norm": "2387", "nombre": "VALERIA HIJA",
         "nombre_norm": "VALERIA HIJA", "cedula": "1099999006",
         "celular": CEL_COMPARTIDO, "celular_norm": CEL_COMPARTIDO,
         "origen": "LEGADO"},
        {"id": 7, "hoja": "TRABAJOS 2022", "fecha": "2021-01-05",
         "numero_factura": "LEG-2700", "numero_origen": "2700",
         "factura_norm": "2700", "nombre": "GLORIA MADRE",
         "nombre_norm": "GLORIA MADRE", "cedula": None,
         "celular": CEL_COMPARTIDO, "celular_norm": CEL_COMPARTIDO,
         "origen": "LEGADO"},
    ],
    "ventas_facturacion": [
        {"id_venta": 2, "numero_factura": "LEG-1621", "factura_norm": "1621",
         "fecha_venta": "2019-07-17", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "CARLOS PRUEBA",
         "titular_tel": "3101110011", "origen": "LEGADO", "total": 165000},
    ],
}

buscar = funciones_de_app(["_buscar_candidatos_historial"],
                          extras={"supabase": cliente_falso(DB)}
                          )["_buscar_candidatos_historial"]

print("== Buscar por nombre: 'CARLOS PRUEBA' ==")
print("   Sus filas del registro tienen cedula; su factura vieja solo")
print("   el nombre. Antes salia DOS veces como candidato.")
ids, err, sueltos = buscar("CARLOS PRUEBA")
claves = sorted(ids)
print(f"   candidatos: {claves}")
ok("sale UNA sola vez", len(claves) == 1, f"candidatos={claves}")
ok("su clave por nombre desaparecio (se fusiono)",
   "NOM:CARLOS PRUEBA" not in claves)
ok("quedo agrupado bajo su cedula", "DOC:1099999001" in claves)
ok("y suma los registros de las dos partes",
   ids.get("DOC:1099999001", {}).get("n_legado", 0) >= 2,
   f"n_legado={ids.get('DOC:1099999001', {}).get('n_legado')}")

print(f"\n== Buscar el celular que comparten madre e hija: {CEL_COMPARTIDO} ==")
ids2, err2, sueltos2 = buscar(CEL_COMPARTIDO)
claves2 = sorted(ids2)
print(f"   candidatos: {claves2}")
ok("las encuentra a las dos por el celular", len(claves2) == 2,
   f"candidatos={claves2}")
ok("siguen SEPARADAS, no se mezclan",
   "DOC:1099999006" in claves2 and "NOM:GLORIA MADRE" in claves2,
   f"candidatos={claves2}")
ok("la madre conserva su propio nombre",
   ids2.get("NOM:GLORIA MADRE", {}).get("nombre") == "GLORIA MADRE",
   f"madre={ids2.get('NOM:GLORIA MADRE')}")

# Buscar una PERSONA no debe devolver trabajos del cuaderno sin dueño:
# esos solo salen al teclear el numero que llevan anotado.
ok("buscar un nombre no devuelve trabajos sueltos", not sueltos, str(sueltos)[:70])
ok("buscar un celular tampoco", not sueltos2, str(sueltos2)[:70])

terminar()
