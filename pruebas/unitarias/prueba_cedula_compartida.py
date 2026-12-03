"""
Tres personas distintas bajo UNA sola cedula.

Esto aparecio en produccion: al importar el Excel la columna de la
cedula se arrastro hacia abajo y tres filas seguidas (4, 5 y 6 de
enero) quedaron con el mismo documento. Si la ficha se fia solo de la
cedula, al paciente le salen la graduacion y la factura de otras dos
personas, y eso no se nota nunca mirando la pantalla.

La ficha tiene que repartir: lo que es suyo dentro, lo demas aparte y
con su nombre a la vista para poder corregirlo.

Nombres, cedulas y celulares inventados.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import cliente_falso, funciones_de_app, ok, terminar  # noqa: E402

DOC = "1000000777"
CEL = "3190000001"

DB = {
    "pacientes": [],
    "historias_clinicas": [
        {"id_consulta": 1, "paciente_documento": DOC, "fecha": "2022-07-22",
         "nombre_legado": "PEDRO MARTIN LOPEZ", "celular_legado": CEL,
         "rx_final_od": "N-1.00X175", "rx_final_oi": "-0.25-0.75X5",
         "adicion": "", "dp": "", "motivo_consulta": "", "observaciones": "",
         "ultimo_control": "1 ANO", "origen": "LEGADO",
         "pendiente_revisar": False},
    ],
    "registro_legado": [
        {"id": 1, "hoja": "TRABAJOS 2022", "fecha": "2024-01-04",
         "numero_factura": None, "numero_origen": None, "factura_norm": None,
         "nombre": "PEDRO MARTIN LOPEZ RUIZ",
         "nombre_norm": "PEDRO MARTIN LOPEZ RUIZ", "cedula": DOC,
         "celular": CEL, "celular_norm": CEL,
         "formula": "OD: -0,25-0,75X175 OI: -0,25-0,75X5",
         "tipo_lente": "ZEISS BLUE GUARD", "laboratorio": None,
         "es_lente_contacto": False, "fila_excel": 2921},
        # La de OTRA PERSONA, con la cedula de PEDRO arrastrada:
        {"id": 2, "hoja": "TRABAJOS 2022", "fecha": "2024-01-05",
         "numero_factura": "LEG-7001", "numero_origen": "7001",
         "factura_norm": "7001", "nombre": "CAROLINA SUAREZ DIAZ",
         "nombre_norm": "CAROLINA SUAREZ DIAZ", "cedula": DOC,
         "celular": CEL, "celular_norm": CEL,
         "formula": "OD: +1,00-5,50X0 OI: +1,00-5,50X0", "tipo_lente": "CR AR",
         "laboratorio": "FALCON", "es_lente_contacto": False,
         "fila_excel": 2922},
        # Y OTRA MAS:
        {"id": 3, "hoja": "TRABAJOS 2022", "fecha": "2024-01-06",
         "numero_factura": None, "numero_origen": None, "factura_norm": None,
         "nombre": "ANDRES FLOREZ GOMEZ", "nombre_norm": "ANDRES FLOREZ GOMEZ",
         "cedula": DOC, "celular": CEL, "celular_norm": CEL,
         "formula": "OD: -2,00-2,00X0 OI: -2,50-2,00X0",
         "tipo_lente": "ZEISS DURAVISION", "laboratorio": None,
         "es_lente_contacto": False, "fila_excel": 2925},
    ],
    "ventas_facturacion": [
        # La factura de CAROLINA. No debe acabar en la ficha de PEDRO.
        {"id_venta": 1, "numero_factura": "LEG-7001", "factura_norm": "7001",
         "fecha_venta": "2024-01-05", "paciente_documento": "",
         "titular_doc": "", "titular_nombre": "CAROLINA SUAREZ DIAZ",
         "titular_tel": CEL, "total": 150000, "descripcion": "",
         "rx_final_od": "", "rx_final_oi": ""},
    ],
}

f = funciones_de_app(["_cargar_detalle_historial", "nombres_son_la_misma_persona"],
                     extras={"supabase": cliente_falso(DB)})
cargar = f["_cargar_detalle_historial"]
misma = f["nombres_son_la_misma_persona"]

print(f"== Ficha de PEDRO (cedula {DOC}, compartida con otras 2) ==")
pac, hist, ventas, legado = cargar(DOC, "PEDRO MARTIN LOPEZ")
ids = sorted(r["id"] for r in legado)
nums = sorted(v["numero_factura"] for v in ventas)
print(f"   filas del registro traidas: {ids}")
print(f"   facturas traidas: {nums}")
ok("NO se trae la factura de CAROLINA", "LEG-7001" not in nums,
   f"facturas={nums}")

# El reparto que hace la pantalla
nombre_ficha = "PEDRO MARTIN LOPEZ"
propias = [r for r in legado
           if not (r.get("nombre") or "").strip()
           or misma(r["nombre"], nombre_ficha)]
ajenas = [r for r in legado if r not in propias]
print(f"   -> suyas: {[r['id'] for r in propias]}  "
      f"ajenas: {[r['id'] for r in ajenas]}")

ok("su propia fila (con un apellido de mas) se queda como suya",
   1 in [r["id"] for r in propias])
ok("la de CAROLINA se aparta", 2 in [r["id"] for r in ajenas])
ok("la de ANDRES se aparta", 3 in [r["id"] for r in ajenas])
ok("ninguna formula ajena entre las suyas",
   not any("+1,00-5,50" in (r.get("formula") or "")
           or "-2,50-2,00" in (r.get("formula") or "") for r in propias),
   f"formulas suyas={[r.get('formula') for r in propias]}")
ok("las apartadas conservan su nombre para poder avisarlo",
   all((r.get("nombre") or "").strip() for r in ajenas))

terminar()
