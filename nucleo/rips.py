"""
RIPS de las consultas de optometría, según la Resolución 948 de 2026 y su
Documento Técnico 1 (versión 001, 4 de junio de 2026).

La óptica no está obligada a facturar electrónicamente, así que reporta
«RIPS sin factura»: numFactura en null, y en cada consulta el valor que
pagó el paciente (regla RVC091). Se reporta como máximo cada mes, en los
5 primeros días calendario del mes siguiente.

Lo que dice el documento y se sigue aquí al pie de la letra:

  · El objeto raíz no se nombra: {"numDocumentoIdObligado", "numFactura",
    "tipoNota", "numNota", "usuarios": [...]}.
  · Cada usuario lleva sus servicios en "servicios": {"consultas": [...]}.
  · Fecha y hora como "AAAA-MM-DD HH:MM"; la fecha de nacimiento como
    "AAAA-MM-DD".
  · El diagnóstico CIE-10 va con 4 caracteres, sin punto: "H521".
  · Sexo: M masculino, F femenino, I indeterminado.
  · Lo que no se tenga va en null (cadenas) o 0 (números).
  · Los consecutivos empiezan en 1 y no se repiten.

Lo que el documento NO dice, porque está en las tablas de referencia de
web.sispro.gov.co (tipo de usuario, modalidad, grupo de servicios,
servicio, finalidad, causa, tipo de diagnóstico, concepto de recaudo,
zona, sí/no): son ajustes de la óptica (CODIGOS). Mientras falte alguno,
no se arma el archivo: un RIPS con un código adivinado lo rechaza el MUV.
"""
from datetime import datetime

from nucleo.direccion import (BOGOTA, dia, diagnosticos_de_historia, edad_en,
                              tipo_documento_probable)

PAIS_COLOMBIA = "170"
VERSION_DOCUMENTO = "Documento Técnico 1, versión 001 (4 de junio de 2026)"

# El tipo de documento del profesional que atendió: solo estos (campo C15).
TIPOS_DOC_PROFESIONAL = ("CC", "CE", "CD", "PA", "SC", "PE", "DE", "PT")

# (clave, qué es, de dónde sale). Se guardan en la configuración de la app.
CODIGOS = (
    ("nit", "NIT de la óptica, sin dígito de verificación",
     "El de la factura; debe estar en la tabla IPSCodHabilitación."),
    ("cod_prestador", "Código de habilitación (12 dígitos)", "El del REPS."),
    ("tipo_usuario", "Tipo de usuario de un paciente particular", "Tabla RIPSTipoUsuarioVersion2."),
    ("modalidad", "Modalidad del grupo de servicios", "Tabla ModalidadAtencion."),
    ("grupo_servicios", "Grupo de servicios", "Tabla GrupoServicios."),
    ("cod_servicio", "Código del servicio habilitado (optometría)", "Tabla Servicios; el del REPS."),
    ("finalidad", "Finalidad de la consulta", "Tabla RIPSFinalidadConsultaVersion2."),
    ("causa", "Causa que motiva la atención", "Tabla RIPSCausaExternaVersion2."),
    ("tipo_diagnostico", "Tipo de diagnóstico principal", "Tabla RIPSTipoDiagnosticoPrincipalVersion2."),
    ("concepto_recaudo", "Concepto de recaudo (sin pago moderador)", "Tabla conceptoRecaudo."),
    ("cups_primera_vez", "CUPS de la consulta de primera vez", "Tabla CUPSRips."),
    ("cups_control", "CUPS de la consulta de control", "Tabla CUPSRips."),
    ("incapacidad_no", "«No» en la tabla de sí/no", "Tabla LstSiNo."),
    ("zona_urbana", "Zona territorial urbana", "Tabla ZonaVersion2."),
)


# Los municipios de la zona con su código DANE (DIVIPOLA). PROVISIONAL:
# se reemplaza por la tabla «Municipio» de SISPRO en cuanto esté. Otro
# municipio se puede escribir con su código de 5 dígitos.
MUNICIPIOS = {
    "25754": "SOACHA", "11001": "BOGOTÁ, D.C.", "25740": "SIBATÉ", "25312": "GRANADA",
    "25290": "FUSAGASUGÁ", "25743": "SILVANIA", "25473": "MOSQUERA", "25286": "FUNZA",
    "25430": "MADRID", "25269": "FACATATIVÁ", "25175": "CHÍA", "25307": "GIRARDOT",
}


def nombre_municipio(codigo):
    """'25754' → 'SOACHA (25754)'; un código que no está en la lista, tal cual."""
    c = str(codigo or "").strip()
    return f"{MUNICIPIOS[c]} ({c})" if c in MUNICIPIOS else c


def codigo_municipio(texto):
    """De lo que se eligió o se escribió, el código de 5 dígitos; None si no lo es."""
    t = str(texto or "").strip()
    if t in MUNICIPIOS:
        return t
    for cod, nombre in MUNICIPIOS.items():
        if t.upper() in (nombre, f"{nombre} ({cod})"):
            return cod
    return t if len(t) == 5 and t.isdigit() else None


def faltan_codigos(cfg):
    """Los ajustes que faltan para poder armar el RIPS."""
    return [etiqueta for clave, etiqueta, _ in CODIGOS if not str((cfg or {}).get(clave) or "").strip()]


def cie10_rips(codigo):
    """'H52.1' → 'H521'; 'Z01.0' → 'Z010'. None si no queda un código de 4."""
    c = str(codigo or "").replace(".", "").strip().upper()
    return c if len(c) == 4 else None


def fecha_hora_rips(valor):
    """Un timestamptz de la base como 'AAAA-MM-DD HH:MM' en hora de Colombia."""
    if not valor:
        return None
    try:
        dt = valor if isinstance(valor, datetime) else datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is not None:
        dt = dt.astimezone(BOGOTA)
    return dt.strftime("%Y-%m-%d %H:%M")


def problemas_consulta(item):
    """
    Lo que impide (o se marcaría) en una consulta: el paciente sin fecha de
    nacimiento, sin sexo, sin municipio; la historia sin diagnóstico o sin
    quién atendió. `item` es lo que arma `consultas_del_periodo`.
    """
    h, p = item["historia"], item["paciente"] or {}
    out = []
    if not dia(p.get("fecha_nacimiento")):
        out.append("sin fecha de nacimiento")
    if str(p.get("sexo") or "") not in ("M", "F", "I"):
        out.append("sin sexo")
    if not str(p.get("cod_municipio_residencia") or "").strip():
        out.append("sin municipio de residencia")
    if not item["diagnosticos"]:
        out.append("sin diagnóstico")
    if not str(h.get("profesional_usuario") or "").strip().isdigit():
        out.append("sin quién atendió")
    if not fecha_hora_rips(h.get("fecha")):
        out.append("sin fecha de atención")
    return out


def aviso_tipo_documento(tipo, fecha_nacimiento, el_dia):
    """
    La regla RVC007 (notificación): el tipo de documento debe ir con la
    edad (registro civil hasta 6 años, tarjeta de identidad de 7 a 17,
    cédula desde los 18). Solo mira esos tres: con pasaporte, cédula de
    extranjería y demás no hay nada que decir.
    """
    edad = edad_en(fecha_nacimiento, el_dia)
    if edad is None or tipo not in ("RC", "TI", "CC"):
        return None
    esperado = "RC" if edad <= 6 else "TI" if edad <= 17 else "CC"
    # Margen del documento: un año menos un día (p. ej. una TI a los 18).
    if tipo == esperado or (tipo == "TI" and edad == 18) or (tipo == "RC" and edad == 7):
        return None
    return f"tiene {edad} años y documento {tipo}"


def consultas_del_periodo(historias, pacientes, tipos_consulta, valores):
    """
    Las consultas que van en el RIPS, cada una con su paciente, su tipo
    (primera vez o control), sus diagnósticos y lo que pagó.
    `valores`: {id_consulta: valor pagado}; lo que no esté, 0.
    """
    out = []
    for h in historias:
        doc = str(h.get("paciente_documento") or "").strip().upper()
        # El anotado; en las historias de antes de anotarlo, el que se
        # deduce de la fórmula (igual que en Dirección Científica).
        dx = [c for c in (cie10_rips(x) for x in diagnosticos_de_historia(h)[0]) if c]
        out.append({"historia": h, "paciente": pacientes.get(doc), "documento": doc,
                    "tipo": tipos_consulta.get(h.get("id_consulta"), "Primera vez"),
                    "diagnosticos": dx,
                    "valor": int(valores.get(h.get("id_consulta")) or 0)})
    return out


def armar_rips(cfg, items):
    """
    El JSON del RIPS sin factura con las consultas que no tienen problemas.
    Devuelve (rips, incluidas, dejadas): dejadas = [(item, [problemas])].
    """
    incluidas, dejadas = [], []
    for it in items:
        prob = problemas_consulta(it)
        (dejadas.append((it, prob)) if prob else incluidas.append(it))
    usuarios = {}
    for it in sorted(incluidas, key=lambda i: (i["documento"], str(i["historia"].get("fecha")))):
        usuarios.setdefault(it["documento"], []).append(it)
    lista = []
    for n_u, (doc, its) in enumerate(usuarios.items(), start=1):
        p = its[0]["paciente"]
        tipo_doc = p.get("tipo_documento") or tipo_documento_probable(
            doc, p.get("fecha_nacimiento"), dia(its[0]["historia"].get("fecha")))
        consultas = []
        for n_c, it in enumerate(its, start=1):
            h, dx = it["historia"], it["diagnosticos"]
            consultas.append({
                "codPrestador": str(cfg["cod_prestador"]).strip(),
                "fechaInicioAtencion": fecha_hora_rips(h.get("fecha")),
                "numAutorizacion": None,
                "codConsulta": str(cfg["cups_primera_vez"] if it["tipo"] == "Primera vez"
                                   else cfg["cups_control"]).strip(),
                "modalidadGrupoServicioTecSal": str(cfg["modalidad"]).strip(),
                "grupoServicios": str(cfg["grupo_servicios"]).strip(),
                "codServicio": int(str(cfg["cod_servicio"]).strip()),
                "finalidadTecnologiaSalud": str(cfg["finalidad"]).strip(),
                "causaMotivoAtencion": str(cfg["causa"]).strip(),
                "codDiagnosticoPrincipal": dx[0],
                "codDiagnosticoPrincipalCIE11": None,
                "nomCodDiagnosticoPrincipalCIE11": None,
                "codDiagnosticoRelacionado1": dx[1] if len(dx) > 1 else None,
                "codDiagnosticoRelacionado1CIE11": None,
                "nomCodDiagnosticoRelacionado1CIE11": None,
                "codDiagnosticoRelacionado2": dx[2] if len(dx) > 2 else None,
                "codDiagnosticoRelacionado2CIE11": None,
                "nomCodDiagnosticoRelacionado2CIE11": None,
                "codDiagnosticoRelacionado3": dx[3] if len(dx) > 3 else None,
                "codDiagnosticoRelacionado3CIE11": None,
                "nomCodDiagnosticoRelacionado3CIE11": None,
                "tipoDiagnosticoPrincipal": str(cfg["tipo_diagnostico"]).strip(),
                "tipoDocumentoIdentificacion": "CC",
                "numDocumentoIdentificacion": str(h.get("profesional_usuario")).strip(),
                "vrServicio": it["valor"],
                "conceptoRecaudo": str(cfg["concepto_recaudo"]).strip(),
                "valorPagoModerador": 0,
                "numFEVPagoModerador": None,
                "consecutivo": n_c,
                "codigoVIDA": None,
            })
        lista.append({
            "tipoDocumentoIdentificacion": tipo_doc,
            "numDocumentoIdentificacion": doc,
            "tipoUsuario": str(cfg["tipo_usuario"]).strip(),
            "fechaNacimiento": dia(p.get("fecha_nacimiento")).isoformat(),
            "codSexo": p.get("sexo"),
            "codPaisResidencia": PAIS_COLOMBIA,
            "codMunicipioResidencia": str(p.get("cod_municipio_residencia")).strip(),
            "codZonaTerritorialResidencia": str(p.get("zona_residencia") or cfg["zona_urbana"]).strip(),
            "incapacidad": str(cfg["incapacidad_no"]).strip(),
            "consecutivo": n_u,
            "codPaisOrigen": PAIS_COLOMBIA,
            "registroSIRAS": None,
            "servicios": {"consultas": consultas},
        })
    rips = {"numDocumentoIdObligado": str(cfg["nit"]).strip(), "numFactura": None,
            "tipoNota": None, "numNota": None, "usuarios": lista}
    return rips, incluidas, dejadas
