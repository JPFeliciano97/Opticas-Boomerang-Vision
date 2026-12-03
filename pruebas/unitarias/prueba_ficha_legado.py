"""
Que se trae la ficha de un paciente del registro antiguo, y que no.

Dos cosas tienen que pasar a la vez: que SI aparezcan sus facturas
viejas (que no llevan documento, asi que solo se encuentran por el
camino de vuelta: registro -> numero de factura -> venta), y que NO
aparezca nada de otra persona por tener el numero repetido.

Nombres, cedulas y celulares inventados; la estructura y los choques
de numero son los que se midieron en la base real.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import cliente_falso, funciones_de_app, ok, terminar  # noqa: E402

HOJA_AJENA = "SR ROSA / SR EUGENIA"   # esta en HOJAS_NUMERO_NO_ES_FACTURA

DB = {
    "pacientes": [],
    "historias_clinicas": [],
    "registro_legado": [
        # A) Persona con cedula en el registro. Sus facturas NO tienen
        #    documento: solo el camino de vuelta las encuentra.
        {"id": 1, "hoja": "TRABAJOS 2022", "fecha": "2020-11-13",
         "numero_factura": "LEG-2638", "numero_origen": "2638",
         "factura_norm": "2638", "nombre": "CARLOS PRUEBA",
         "nombre_norm": "CARLOS PRUEBA", "cedula": "1099999001",
         "celular": "3101110011", "celular_norm": "3101110011",
         "formula": "OD: -3.00-2.00X165 OI: -2.50", "tipo_lente": "POLY AR",
         "laboratorio": "FALCON", "es_lente_contacto": False},
        {"id": 2, "hoja": "LENTES OFTALMICOS", "fecha": "2019-07-17",
         "numero_factura": "LEG-1621", "numero_origen": "1621",
         "factura_norm": "1621", "nombre": "CARLOS PRUEBA",
         "nombre_norm": "CARLOS PRUEBA", "cedula": "1099999001",
         "celular": "3101110011", "celular_norm": "3101110011",
         "formula": "OD:-300-100 X 0 OI: -175", "tipo_lente": "PROGRESIVO",
         "laboratorio": None, "es_lente_contacto": False},
        # B) Hoja que choca: mismo numero 1621, otro ano, otra persona.
        #    NUNCA debe salir en la ficha de CARLOS.
        {"id": 3, "hoja": "TRABAJOS PARA REALIZAR (B)", "fecha": "2022-11-19",
         "numero_factura": "LEG-1621", "numero_origen": "1621",
         "factura_norm": "1621", "nombre": "", "nombre_norm": "",
         "cedula": None, "celular": None, "celular_norm": None,
         "formula": "AO +3.00 (DE OTRA PERSONA)", "tipo_lente": "BIFOCAL",
         "laboratorio": "FALCON", "es_lente_contacto": False},
        # C) Cuaderno de un tercero, sin fecha, con un numero que
        #    coincide con una factura del sistema nuevo. Tampoco enlaza.
        {"id": 4, "hoja": HOJA_AJENA, "fecha": None,
         "numero_factura": "LEG-1270", "numero_origen": "1270",
         "factura_norm": "1270", "nombre": "DIEGO TERCERO",
         "nombre_norm": "DIEGO TERCERO", "cedula": "1099999004",
         "celular": None, "celular_norm": None, "formula": "",
         "tipo_lente": None, "laboratorio": None, "es_lente_contacto": False},
        # D) Celda con DOS celulares: el primero es el que se busca.
        {"id": 5, "hoja": "TRABAJOS 2022", "fecha": "2021-03-02",
         "numero_factura": "LEG-2900", "numero_origen": "2900",
         "factura_norm": "2900", "nombre": "ANA DOSTEL",
         "nombre_norm": "ANA DOSTEL", "cedula": None,
         "celular": "3103330033-3104440044",
         "celular_norm": "31033300333104440044", "formula": "ODI: -100",
         "tipo_lente": "MONOFOCAL", "laboratorio": None,
         "es_lente_contacto": False},
        # E) Nombre que discrepa: la factura va a nombre de quien pago.
        {"id": 6, "hoja": "TRABAJOS 2022", "fecha": "2020-07-21",
         "numero_factura": "LEG-2387", "numero_origen": "2387",
         "factura_norm": "2387", "nombre": "VALERIA HIJA",
         "nombre_norm": "VALERIA HIJA", "cedula": "1099999006",
         "celular": "3102220022", "celular_norm": "3102220022",
         "formula": "OD:-1,00-1,00X0 OI:N-1,00", "tipo_lente": "POLY",
         "laboratorio": None, "es_lente_contacto": False},
    ],
    "ventas_facturacion": [
        {"id_venta": 1, "numero_factura": "LEG-2638", "factura_norm": "2638",
         "fecha_venta": "2020-11-13", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "CARLOS PRUEBA",
         "titular_tel": "3101110011", "total": 160000, "descripcion": "",
         "rx_final_od": "", "rx_final_oi": ""},
        {"id_venta": 2, "numero_factura": "LEG-1621", "factura_norm": "1621",
         "fecha_venta": "2019-07-17", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "CARLOS PRUEBA",
         "titular_tel": "3101110011", "total": 165000, "descripcion": "",
         "rx_final_od": "", "rx_final_oi": ""},
        # Factura del sistema nuevo cuyo numero coincide con el cuaderno
        # del tercero.
        {"id_venta": 3, "numero_factura": "1270", "factura_norm": "1270",
         "fecha_venta": "2019-05-12", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "", "titular_tel": "",
         "total": 960000, "descripcion": "", "rx_final_od": "",
         "rx_final_oi": ""},
        {"id_venta": 4, "numero_factura": "LEG-2900", "factura_norm": "2900",
         "fecha_venta": "2021-03-02", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "ANA DOSTEL",
         "titular_tel": "3103330033", "total": 90000, "descripcion": "",
         "rx_final_od": "", "rx_final_oi": ""},
        {"id_venta": 5, "numero_factura": "LEG-2387", "factura_norm": "2387",
         "fecha_venta": "2020-07-21", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "GLORIA MADRE",
         "titular_tel": "3102220022", "total": 75000, "descripcion": "",
         "rx_final_od": "", "rx_final_oi": ""},
    ],
}

f = funciones_de_app(["_cargar_detalle_historial", "normalizar_texto_busqueda"],
                     extras={"supabase": cliente_falso(DB)})
cargar = f["_cargar_detalle_historial"]
normalizar = f["normalizar_texto_busqueda"]

print("== Ficha de CARLOS PRUEBA (cedula 1099999001) ==")
print("   Sus 2 facturas NO tienen documento: antes no aparecian.")
pac, hist, ventas, legado = cargar("1099999001", "CARLOS PRUEBA")
nums = sorted(v["numero_factura"] for v in ventas)
ids = sorted(r["id"] for r in legado)
ok("trae sus 2 facturas por el camino de vuelta",
   nums == ["LEG-1621", "LEG-2638"], f"facturas={nums}")
ok("trae sus 2 filas del registro", ids == [1, 2], f"ids={ids}")
ok("NO cuela la fila de la hoja que choca (id 3)", 3 not in ids, f"ids={ids}")
ok("ninguna formula ajena en la ficha",
   not any("OTRA PERSONA" in (r.get("formula") or "") for r in legado))

print("\n== El cuaderno del tercero no se enlaza ==")
pac, hist, ventas, legado = cargar("1099999004", "DIEGO TERCERO")
nums = sorted(v["numero_factura"] for v in ventas)
ok("encuentra su fila del registro", [r["id"] for r in legado] == [4])
ok("NO se trae la factura 1270 del sistema nuevo", "1270" not in nums,
   f"facturas={nums}")

print("\n== Celda con dos celulares ==")
pac, hist, ventas, legado = cargar(None, "ANA DOSTEL")
ids = sorted(r["id"] for r in legado)
ok("la encuentra aunque su celda traiga dos numeros", 5 in ids, f"ids={ids}")

print("\n== Nombre que discrepa: se enlaza, y la pantalla avisa ==")
pac, hist, ventas, legado = cargar("1099999006", "VALERIA HIJA")
ids = sorted(r["id"] for r in legado)
nums = sorted(v["numero_factura"] for v in ventas)
ok("enlaza la factura pagada por otra persona", "LEG-2387" in nums,
   f"facturas={nums}")
ok("y conserva la formula del paciente", any(r["id"] == 6 for r in legado),
   f"ids={ids}")
_v = next(v for v in ventas if v["numero_factura"] == "LEG-2387")
_r = next(r for r in legado if r["id"] == 6)
ok("la condicion del aviso se cumple",
   normalizar(_v["titular_nombre"]) != normalizar(_r["nombre"]),
   f"factura='{_v['titular_nombre']}' registro='{_r['nombre']}'")

terminar()
