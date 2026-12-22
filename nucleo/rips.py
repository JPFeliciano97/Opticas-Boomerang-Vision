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

Lo que el documento remite a las tablas de referencia de SISPRO (tipo de
usuario, modalidad, grupo, servicio, finalidad, causa, concepto de
recaudo, CUPS, zona, sí/no, municipios) sale de nucleo/datos/
rips_tablas.json, sacado de las tablas oficiales. Son ajustes de la
óptica con un valor sugerido; mientras falte alguno o no esté en su
tabla (el código de habilitación, por ejemplo), no se arma el archivo.
"""
import json
import pathlib
from datetime import datetime
import re

from nucleo.direccion import (BOGOTA, dia, diagnosticos_de_historia, edad_en,
                              tipo_documento_probable)

PAIS_COLOMBIA = "170"
# Soacha: donde queda la óptica y donde vive la mayoría de los pacientes
# (son también los 5 primeros dígitos de su código de habilitación). Es el
# municipio que viene puesto en el Consultorio; se cambia si vive en otro.
MUNICIPIO_DE_LA_OPTICA = "25754"
VERSION_DOCUMENTO = "Documento Técnico 1, versión 001 (4 de junio de 2026)"

# El tipo de documento del profesional que atendió: solo estos (campo C15).
TIPOS_DOC_PROFESIONAL = ("CC", "CE", "CD", "PA", "SC", "PE", "DE", "PT")

# Las tablas de referencia de SISPRO que usa el RIPS de consultas, tal
# como las publica el Ministerio (ver «fuente» dentro del archivo).
TABLAS = json.loads((pathlib.Path(__file__).parent / "datos" / "rips_tablas.json")
                    .read_text(encoding="utf-8"))

# (clave, qué es, tabla de SISPRO o None, valor sugerido). Se guardan en la
# configuración de la app. Los sugeridos salen de las tablas: particular
# (12), intramural (01), consulta externa (01), optometría (337),
# diagnóstico (15), enfermedad general (38), no aplica pago moderador
# (05), consulta de primera vez (890207) y de control (890307) por
# optometría, «NO» en la tabla de sí/no y zona urbana (02). Todas las
# consultas las atiende el director científico: su cédula va en cada una.
CODIGOS = (
    ("nit", "NIT de la óptica, sin dígito de verificación", None, "1022396649"),
    ("cod_prestador", "Código de habilitación del REPS (12 dígitos)", None, ""),
    ("doc_profesional", "Cédula del optómetra que atiende las consultas", None, "1022396649"),
    ("tipo_usuario", "Tipo de usuario", "tipo_usuario", "12"),
    ("modalidad", "Modalidad", "modalidad", "01"),
    ("grupo_servicios", "Grupo de servicios", "grupo_servicios", "01"),
    ("cod_servicio", "Servicio habilitado", "servicios", "337"),
    ("finalidad", "Finalidad de la consulta", "finalidad", "15"),
    ("causa", "Causa que motiva la atención", "causa", "38"),
    ("concepto_recaudo", "Concepto de recaudo", "concepto_recaudo", "05"),
    ("cups_primera_vez", "CUPS de la consulta de primera vez", "cups_consulta", "890207"),
    ("cups_control", "CUPS de la consulta de control", "cups_consulta", "890307"),
    ("incapacidad_no", "Incapacidad: «no»", "si_no", "NO"),
    ("zona_urbana", "Zona de residencia por defecto", "zona", "02"),
)
SUGERIDOS = {clave: sugerido for clave, _, _, sugerido in CODIGOS if sugerido}

# Tipo de diagnóstico (tabla RIPSTipoDiagnosticoPrincipalVersion2): en la
# consulta de primera vez el de la refracción es «confirmado nuevo»; en
# la de control, «confirmado repetido».
TIPO_DX = {"Primera vez": "02", "Control": "03"}


def opciones(tabla):
    """{código: nombre} de una tabla de SISPRO."""
    return {f[0]: f[1] for f in TABLAS.get(tabla) or []}


# Los municipios de la tabla oficial (DIVIPOLA), los de la zona primero.
_CERCANOS = ("25754", "11001", "25740", "25312", "25290", "25743", "25473", "25286",
             "25430", "25269", "25175", "25307")
MUNICIPIOS = {c: TABLAS["municipios"][c] for c in _CERCANOS if c in TABLAS["municipios"]}
MUNICIPIOS.update(sorted(((c, v) for c, v in TABLAS["municipios"].items() if c not in MUNICIPIOS),
                         key=lambda x: (x[1][0], x[1][1])))


def nombre_municipio(codigo):
    """'25754' → 'SOACHA, CUNDINAMARCA (25754)'. Un código que no está, tal cual."""
    c = str(codigo or "").strip()
    if c not in MUNICIPIOS:
        return c
    nombre, depto = MUNICIPIOS[c]
    return f"{nombre} ({c})" if nombre == depto else f"{nombre}, {depto} ({c})"


def codigo_municipio(texto):
    """De lo que se eligió o se escribió, el código; None si no es uno de la tabla."""
    t = str(texto or "").strip()
    if t in MUNICIPIOS:
        return t
    hallado = re.search(r"\((\d{5})\)\s*$", t)
    if hallado and hallado.group(1) in MUNICIPIOS:
        return hallado.group(1)
    por_nombre = [c for c, (n, _) in MUNICIPIOS.items() if n == t.upper()]
    return por_nombre[0] if len(por_nombre) == 1 else None


def codigo_invalido(clave, valor):
    """Por qué un ajuste no vale, o None."""
    tabla = next((tb for cl, _, tb, _ in CODIGOS if cl == clave), None)
    v = str(valor or "").strip()
    if clave == "nit" and not (v.isdigit() and 4 <= len(v) <= 12):
        return "el NIT son de 4 a 12 dígitos, sin el de verificación"
    if clave == "cod_prestador" and not (v.isdigit() and len(v) == 12):
        return "el código de habilitación son 12 dígitos"
    if clave == "doc_profesional" and not (v.isdigit() and 4 <= len(v) <= 12):
        return "la cédula son de 4 a 12 dígitos"
    if tabla and v not in opciones(tabla):
        return f"«{v}» no está en la tabla de SISPRO"
    return None


def meses_sin_rips(meses_con_consultas, reportados, hoy):
    """
    Los meses ya cerrados (antes del mes de `hoy`) con consultas y sin RIPS
    generado, del más viejo al más nuevo. Un mes se carga en el MUV en los
    5 primeros días del siguiente: si el RIPS de un mes no se generó, se
    sigue debiendo aunque haya pasado otro mes.
    """
    actual = hoy.strftime("%Y-%m")
    return sorted({m for m in meses_con_consultas if m and m < actual} - set(reportados or ()))


def con_sugeridos(cfg):
    """
    Los ajustes guardados, con el valor sugerido de los que se agregaron a
    la app después de guardarlos (la cédula del optómetra, por ejemplo):
    sin esto, el RIPS diría que falta un código que nadie ha podido poner.
    Sin nada guardado no se completa nada: los códigos se revisan y se
    guardan una vez.
    """
    cfg = dict(cfg or {})
    if cfg:
        for clave, sugerido in SUGERIDOS.items():
            cfg.setdefault(clave, sugerido)
    return cfg


def faltan_codigos(cfg):
    """Los ajustes que faltan o no valen para poder armar el RIPS."""
    out = []
    for clave, etiqueta, _, _ in CODIGOS:
        valor = str((cfg or {}).get(clave) or "").strip()
        if not valor:
            out.append(etiqueta)
        elif codigo_invalido(clave, valor):
            out.append(f"{etiqueta} ({codigo_invalido(clave, valor)})")
    return out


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
    nacimiento, sin sexo, sin municipio; la historia sin diagnóstico.
    Quién atendió no hace falta: en el RIPS va siempre el optómetra de los
    ajustes. `item` es lo que arma `consultas_del_periodo`.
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
                "tipoDiagnosticoPrincipal": TIPO_DX.get(it["tipo"], TIPO_DX["Primera vez"]),
                "tipoDocumentoIdentificacion": "CC",
                "numDocumentoIdentificacion": str(cfg["doc_profesional"]).strip(),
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
