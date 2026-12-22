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

from nucleo.rips import (CODIGOS, MUNICIPIOS, SUGERIDOS, armar_rips,  # noqa: E402
                         aviso_tipo_documento, cie10_rips, codigo_municipio,
                         con_sugeridos, consultas_del_periodo, faltan_codigos, fecha_hora_rips, meses_sin_rips,
                         opciones)

D = datetime.date
# Los sugeridos (de las tablas de SISPRO) y un código de habilitación de
# mentira.
CFG = dict(SUGERIDOS, cod_prestador="257540000001")

print("== formatos ==")
ok("el diagnóstico va sin punto y con 4 caracteres", cie10_rips("H52.1") == "H521" and cie10_rips("z01.0") == "Z010")
ok("lo que no da 4 caracteres no se manda", cie10_rips("H52") is None and cie10_rips("") is None)
ok("la hora de la atención, en hora de Colombia", fecha_hora_rips("2026-12-21T15:30:00+00:00") == "2026-12-21 10:30")
ok("sin fecha, None", fecha_hora_rips(None) is None)
ok("sin ajustes, dice cuáles faltan", len(faltan_codigos({})) == len(CODIGOS) and faltan_codigos(CFG) == [])
ok("y si uno no está en su tabla de SISPRO, también", len(faltan_codigos(dict(CFG, finalidad="99"))) == 1
   and "no está en la tabla" in faltan_codigos(dict(CFG, finalidad="99"))[0])
ok("el código de habilitación son 12 dígitos", "12 dígitos" in " ".join(faltan_codigos(dict(CFG, cod_prestador="2575404692"))))
ok("la cédula del optómetra viene puesta: la del director científico",
   CFG["doc_profesional"] == "1022396649")
_guardado_antes = {k: v for k, v in CFG.items() if k != "doc_profesional"}
ok("guardados antes de existir la cédula del optómetra, no falta nada: toma la sugerida",
   faltan_codigos(con_sugeridos(_guardado_antes)) == []
   and con_sugeridos(_guardado_antes)["doc_profesional"] == "1022396649")
ok("lo guardado no se toca", con_sugeridos(dict(CFG, finalidad="10"))["finalidad"] == "10")
ok("sin nada guardado, no se completa nada (se revisan y se guardan)", con_sugeridos({}) == {})
ok("y si se cambia, que sean solo dígitos", "dígitos" in " ".join(faltan_codigos(dict(CFG, doc_profesional="MATEO"))))

print("\n== las tablas de SISPRO ==")
ok("lo sugerido es lo de una consulta de optometría de un particular",
   opciones("tipo_usuario")[SUGERIDOS["tipo_usuario"]] == "Particular"
   and opciones("servicios")[SUGERIDOS["cod_servicio"]] == "OPTOMETRIA"
   and opciones("cups_consulta")[SUGERIDOS["cups_primera_vez"]] == "CONSULTA DE PRIMERA VEZ POR OPTOMETRIA"
   and opciones("cups_consulta")[SUGERIDOS["cups_control"]].startswith("CONSULTA DE CONTROL")
   and opciones("finalidad")[SUGERIDOS["finalidad"]] == "DIAGNOSTICO"
   and opciones("causa")[SUGERIDOS["causa"]] == "ENFERMEDAD GENERAL"
   and opciones("zona")[SUGERIDOS["zona_urbana"]] == "Urbano")
ok("los 1.123 municipios, los de la zona primero", len(MUNICIPIOS) == 1123 and list(MUNICIPIOS)[:2] == ["25754", "11001"])
ok("el municipio, por código, por nombre o como se muestra",
   codigo_municipio("25754") == codigo_municipio("soacha") == codigo_municipio("SOACHA, CUNDINAMARCA (25754)") == "25754")
ok("un nombre que está en varios departamentos no se adivina", codigo_municipio("GRANADA") is None)
ok("ni un código que no existe", codigo_municipio("99999") is None)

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
ok("la que no tiene ficha completa se queda fuera; la que no dice quién atendió, no",
   sorted(i["historia"]["id_consulta"] for i, _ in dejadas) == [4], str([(i["historia"]["id_consulta"], p) for i, p in dejadas]))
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
ok("el código del servicio es un número", c[0]["codServicio"] == 337)
ok("tipo de diagnóstico: confirmado nuevo en primera vez, repetido en control",
   c[0]["tipoDiagnosticoPrincipal"] == "02" and c[1]["tipoDiagnosticoPrincipal"] == "03")
ok("particular, zona urbana y sin incapacidad", u1["tipoUsuario"] == "12" and u1["codZonaTerritorialResidencia"] == "02"
   and u1["incapacidad"] == "NO")
ok("gratis con las gafas: valor 0; la que se cobró, lo que pagó",
   c[0]["vrServicio"] == 0 and us[1]["servicios"]["consultas"][0]["vrServicio"] == 50000)
ok("en todas va el optómetra de los ajustes, por su cédula", c[0]["tipoDocumentoIdentificacion"] == "CC"
   and {x["numDocumentoIdentificacion"] for u in us for x in u["servicios"]["consultas"]} == {"1022396649"})
_otro = armar_rips(dict(CFG, doc_profesional="52000111"), items)[0]
ok("aunque en la historia diga otra persona, o nadie",
   {x["numDocumentoIdentificacion"] for u in _otro["usuarios"] for x in u["servicios"]["consultas"]} == {"52000111"})
ok("sin pago moderador", c[0]["valorPagoModerador"] == 0 and c[0]["numFEVPagoModerador"] is None)
texto = json.dumps(rips, ensure_ascii=False)
ok("se escribe como JSON con null de verdad", '"numFactura": null' in texto and '"codigoVIDA": null' in texto)

print("\n== los meses que deben su RIPS ==")
import datetime as _dt  # noqa: E402
_hoy = _dt.date(2026, 12, 22)
ok("todos los meses cerrados con consultas y sin RIPS, del más viejo al más nuevo",
   meses_sin_rips({"2026-08", "2026-09", "2026-11", "2026-12"}, {"2026-09"}, _hoy) == ["2026-08", "2026-11"])
ok("el mes en curso todavía no se debe", meses_sin_rips({"2026-12"}, set(), _hoy) == [])
ok("con todo generado, nada", meses_sin_rips({"2026-10", "2026-11"}, {"2026-10", "2026-11"}, _hoy) == [])

terminar()
