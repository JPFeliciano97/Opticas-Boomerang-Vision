"""
RIPS sin factura (Res. 948 de 2026, Documento Técnico 1): la forma del
JSON, los formatos de fecha y de diagnóstico, y lo que deja una consulta
por fuera.
"""
import datetime
import json
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.rips import (CODIGOS, armar_rips, aviso_tipo_documento, cie10_rips,  # noqa: E402
                         consultas_del_periodo, faltan_codigos, fecha_hora_rips)

D = datetime.date
# Valores de mentira para probar la forma del archivo: los de verdad salen
# de las tablas de SISPRO y se ponen en la configuración.
CFG = {clave: f"X{i:02d}" for i, (clave, _, _) in enumerate(CODIGOS)}
CFG.update(nit="1022396649", cod_prestador="257540000001", cod_servicio="999")

print("== formatos ==")
ok("el diagnóstico va sin punto y con 4 caracteres", cie10_rips("H52.1") == "H521" and cie10_rips("z01.0") == "Z010")
ok("lo que no da 4 caracteres no se manda", cie10_rips("H52") is None and cie10_rips("") is None)
ok("la hora de la atención, en hora de Colombia", fecha_hora_rips("2026-12-21T15:30:00+00:00") == "2026-12-21 10:30")
ok("sin fecha, None", fecha_hora_rips(None) is None)
ok("sin ajustes, dice cuáles faltan", len(faltan_codigos({})) == len(CODIGOS) and faltan_codigos(CFG) == [])

print("\n== tipo de documento y edad (RVC007) ==")
hoy = D(2026, 12, 21)
ok("cédula a los 30: bien", aviso_tipo_documento("CC", "1996-01-01", hoy) is None)
ok("cédula a los 15: avisa", "15 años" in (aviso_tipo_documento("CC", "2011-01-01", hoy) or ""))
ok("tarjeta de identidad a los 18: dentro del margen", aviso_tipo_documento("TI", "2008-06-01", hoy) is None)
ok("pasaporte: no se mira", aviso_tipo_documento("PA", "2011-01-01", hoy) is None)

print("\n== el archivo ==")
pacientes = {
    "100": {"documento": "100", "fecha_nacimiento": "1990-05-05", "sexo": "F",
            "cod_municipio_residencia": "25754"},
    "200": {"documento": "200", "fecha_nacimiento": "1950-01-01", "sexo": "M",
            "cod_municipio_residencia": "11001", "tipo_documento": "CC"},
    "300": {"documento": "300"},
}
h = lambda i, doc, fecha, dx="", prof="1022396649", od="-1.00", oi="-1.00": {
    "id_consulta": i, "paciente_documento": doc, "fecha": fecha, "diagnostico": dx,
    "profesional_usuario": prof, "rx_final_od": od, "rx_final_oi": oi}
historias = [h(1, "100", "2026-12-02T14:00:00+00:00", "H52.1, H52.2"),
             h(2, "200", "2026-12-03T15:00:00+00:00", "H52.4"),
             h(3, "100", "2026-12-10T16:00:00+00:00", "", od="+2.00", oi="+2.00"),
             h(4, "300", "2026-12-11T16:00:00+00:00", "H52.1"),
             h(5, "200", "2026-12-12T16:00:00+00:00", "H52.4", prof="")]
items = consultas_del_periodo(historias, pacientes, {1: "Primera vez", 3: "Control"}, {2: 50000})
rips, incluidas, dejadas = armar_rips(CFG, items)
ok("el objeto raíz no se nombra y lleva sus cuatro datos",
   list(rips)[:4] == ["numDocumentoIdObligado", "numFactura", "tipoNota", "numNota"])
ok("sin factura: numFactura, tipoNota y numNota en null",
   rips["numFactura"] is None and rips["tipoNota"] is None and rips["numNota"] is None)
ok("la que no tiene ficha completa y la que no dice quién atendió se quedan fuera",
   sorted(i["historia"]["id_consulta"] for i, _ in dejadas) == [4, 5], str([(i["historia"]["id_consulta"], p) for i, p in dejadas]))
ok("y se dice por qué", "sin fecha de nacimiento" in dejadas[0][1] and "sin sexo" in dejadas[0][1])
us = rips["usuarios"]
ok("un usuario por paciente, numerados desde 1", [u["consecutivo"] for u in us] == [1, 2]
   and [u["numDocumentoIdentificacion"] for u in us] == ["100", "200"])
u1 = us[0]
ok("el usuario con sus datos en el formato del documento",
   u1["fechaNacimiento"] == "1990-05-05" and u1["codSexo"] == "F" and u1["codPaisResidencia"] == "170"
   and u1["codMunicipioResidencia"] == "25754" and u1["tipoDocumentoIdentificacion"] == "CC"
   and u1["registroSIRAS"] is None)
c = u1["servicios"]["consultas"]
ok("sus dos consultas, numeradas desde 1", [x["consecutivo"] for x in c] == [1, 2])
ok("primera vez y control con su CUPS", c[0]["codConsulta"] == CFG["cups_primera_vez"]
   and c[1]["codConsulta"] == CFG["cups_control"])
ok("diagnóstico principal y relacionado", c[0]["codDiagnosticoPrincipal"] == "H521"
   and c[0]["codDiagnosticoRelacionado1"] == "H522" and c[0]["codDiagnosticoRelacionado2"] is None)
ok("sin diagnóstico anotado, el que se deduce de la fórmula", c[1]["codDiagnosticoPrincipal"] == "H520")
ok("la fecha de atención en hora de Colombia", c[0]["fechaInicioAtencion"] == "2026-12-02 09:00")
ok("el código del servicio es un número", c[0]["codServicio"] == 999)
ok("gratis con las gafas: valor 0; la que se cobró, lo que pagó",
   c[0]["vrServicio"] == 0 and us[1]["servicios"]["consultas"][0]["vrServicio"] == 50000)
ok("quien atendió, por su cédula", c[0]["tipoDocumentoIdentificacion"] == "CC"
   and c[0]["numDocumentoIdentificacion"] == "1022396649")
ok("sin pago moderador", c[0]["valorPagoModerador"] == 0 and c[0]["numFEVPagoModerador"] is None)
texto = json.dumps(rips, ensure_ascii=False)
ok("se escribe como JSON con null de verdad", '"numFactura": null' in texto and '"codigoVIDA": null' in texto)

terminar()
