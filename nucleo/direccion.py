"""
Dirección científica: lo que se calcula solo con lo que ya está guardado.

La óptica tiene un director científico (optómetra) que responde ante la
Secretaría de Salud por las historias clínicas, la trazabilidad de los
lentes que se entregan, la tecnovigilancia, las quejas, los equipos y,
como prestador inscrito en el REPS, por los RIPS. Aquí está la parte que
no es pantalla:

  · el diagnóstico (CIE-10) que se deduce de la fórmula;
  · primera vez o control;
  · qué le falta a cada historia;
  · la trazabilidad de cada trabajo, paso por paso;
  · cuánto tarda cada laboratorio.

Normas: Decreto 1030 de 2007 y Resolución 4396 de 2008 (dispositivos
médicos sobre medida para la salud visual), Resolución 1995 de 1999 y
839 de 2017 (historia clínica y su conservación), Resolución 4816 de 2008
(tecnovigilancia) y Resolución 948 de 2026 (RIPS).
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

from nucleo.graduaciones import _rx_a_numeros, interpretar_adicion

BOGOTA = ZoneInfo("America/Bogota")

# CIE-10. Z01.0 es la consulta en la que no se encontró defecto
# refractivo: el examen se hizo y hay que poder reportarlo igual.
DIAGNOSTICOS = {
    "H52.1": "Miopía",
    "H52.0": "Hipermetropía",
    "H52.2": "Astigmatismo",
    "H52.3": "Anisometropía",
    "H52.4": "Presbicia",
    "Z01.0": "Examen de ojos y de la visión (sin defecto refractivo)",
}
# Lo demás que se ve en una consulta de optometría y que la fórmula no
# dice: se elige a mano.
OTROS_DIAGNOSTICOS = {
    "H52.5": "Trastornos de la acomodación",
    "H53.0": "Ambliopía",
    "H50.9": "Estrabismo",
    "H04.1": "Ojo seco (otros trastornos de la glándula lagrimal)",
    "H10.9": "Conjuntivitis",
    "H11.0": "Pterigión",
    "H25.9": "Catarata senil",
    "H40.0": "Sospecha de glaucoma",
    "H53.1": "Alteraciones visuales subjetivas (astenopía)",
    "H51.1": "Insuficiencia y exceso de convergencia",
    "H01.0": "Blefaritis",
    "H18.6": "Queratocono",
}
TODOS_LOS_DIAGNOSTICOS = {**DIAGNOSTICOS, **OTROS_DIAGNOSTICOS}

# Los datos de identificación que piden la historia clínica (Res. 1995 de
# 1999) y los RIPS (Res. 948 de 2026). Se guardan los códigos de RIPS.
TIPOS_DOCUMENTO = {
    "CC": "Cédula de ciudadanía",
    "TI": "Tarjeta de identidad",
    "RC": "Registro civil",
    "CE": "Cédula de extranjería",
    "PA": "Pasaporte",
    "PT": "Permiso por protección temporal",
    "PE": "Permiso especial de permanencia",
    "DE": "Documento extranjero",
}
# Los códigos del RIPS (tabla «Sexo», columna Extra III, Documento Técnico
# 1 de la Res. 948 de 2026): M masculino, F femenino, I indeterminado.
SEXOS = {"F": "Mujer", "M": "Hombre", "I": "Indeterminado"}
ESTADOS_CIVILES = ("SOLTERO(A)", "CASADO(A)", "UNIÓN LIBRE", "SEPARADO(A)", "DIVORCIADO(A)",
                   "VIUDO(A)")

# Umbrales habituales en la clínica: ±0,50 D de equivalente esférico para
# miopía e hipermetropía, 0,50 D de cilindro para astigmatismo y 2,00 D
# de diferencia entre ojos para anisometropía.
UMBRAL_ESFERA = 0.50
UMBRAL_CILINDRO = 0.50
UMBRAL_ANISOMETROPIA = 2.00

# La historia se conserva 15 años desde la última atención (Res. 839/2017).
ANIOS_DE_RETENCION = 15


def dia(valor):
    """El día en Colombia de una fecha o un timestamptz; None si no se lee."""
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        dt = valor
    elif isinstance(valor, date):
        return valor
    else:
        texto = str(valor).strip()
        try:
            dt = datetime.fromisoformat(texto.replace("Z", "+00:00"))
        except ValueError:
            try:
                return date.fromisoformat(texto[:10])
            except ValueError:
                return None
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(BOGOTA).date()


def _adicion(valor):
    texto, fiable = interpretar_adicion(valor)
    if not fiable or not texto:
        return 0.0
    try:
        return float(texto)
    except ValueError:
        return 0.0


def diagnosticos_desde_rx(rx_od, rx_oi, adicion=None):
    """
    Los códigos CIE-10 que se deducen de la fórmula, el principal primero.
    [] si no hay fórmula que leer: mejor sin diagnóstico que uno inventado.
    """
    ojos = [n for n in (_rx_a_numeros(rx_od), _rx_a_numeros(rx_oi)) if n]
    add = _adicion(adicion)
    if not ojos and add <= 0:
        return []
    equivalentes = [esf + cil / 2 for esf, cil, _ in ojos]
    codigos = []
    if any(se <= -UMBRAL_ESFERA for se in equivalentes):
        codigos.append("H52.1")
    if any(se >= UMBRAL_ESFERA for se in equivalentes):
        codigos.append("H52.0")
    if any(abs(cil) >= UMBRAL_CILINDRO for _, cil, _ in ojos):
        codigos.append("H52.2")
    if len(equivalentes) == 2 and abs(equivalentes[0] - equivalentes[1]) >= UMBRAL_ANISOMETROPIA:
        codigos.append("H52.3")
    if add > 0:
        codigos.append("H52.4")
    if not codigos:
        codigos.append("Z01.0")
    return codigos


def leer_diagnostico(texto):
    """'H52.1, H52.2' → ['H52.1', 'H52.2']."""
    return [c.strip().upper() for c in str(texto or "").split(",") if c.strip()]


def diagnosticos_de_historia(historia):
    """
    (códigos, deducido): los que anotó el optómetra si los anotó; si no,
    los que se deducen de la fórmula (las historias de antes de que se
    guardara el diagnóstico).
    """
    anotados = leer_diagnostico(historia.get("diagnostico"))
    if anotados:
        return anotados, False
    return diagnosticos_desde_rx(historia.get("rx_final_od"), historia.get("rx_final_oi"),
                                 historia.get("adicion")), True


def edad_en(fecha_nacimiento, el_dia):
    """Años cumplidos ese día, o None sin fecha."""
    nac = dia(fecha_nacimiento)
    if not nac or not el_dia or nac > el_dia:
        return None
    return el_dia.year - nac.year - ((el_dia.month, el_dia.day) < (nac.month, nac.day))


def tipo_documento_probable(documento, fecha_nacimiento, el_dia):
    """
    El tipo de documento cuando no se anotó: con letras, pasaporte; un
    menor de 7 años, registro civil; de 7 a 17, tarjeta de identidad; si
    no, cédula. Es lo que casi siempre es, y se dice que es deducido.
    """
    doc = str(documento or "").strip().upper()
    if any(ch.isalpha() for ch in doc):
        return "PA"
    edad = edad_en(fecha_nacimiento, el_dia)
    if edad is not None and edad < 7:
        return "RC"
    if edad is not None and edad < 18:
        return "TI"
    return "CC"


GRUPOS_DE_EDAD = ("0 a 12", "13 a 17", "18 a 39", "40 a 59", "60 y más")


def grupo_de_edad(fecha_nacimiento, el_dia):
    """El grupo de edad que tenía el paciente ese día, o None sin fecha."""
    edad = edad_en(fecha_nacimiento, el_dia)
    if edad is None:
        return None
    for etiqueta, tope in zip(GRUPOS_DE_EDAD, (12, 17, 39, 59)):
        if edad <= tope:
            return etiqueta
    return GRUPOS_DE_EDAD[-1]


def es_consulta(historia):
    """Una consulta hecha en la óptica: ni del cuaderno viejo ni una fórmula
    externa traída por el paciente."""
    return (str(historia.get("origen") or "").upper() != "LEGADO"
            and str(historia.get("motivo_consulta") or "").upper() != "FÓRMULA EXTERNA")


def tipo_de_consulta(historias):
    """
    {id_consulta: "Primera vez" | "Control"}: control si el paciente ya
    tenía una historia ANTES (también del cuaderno viejo o una fórmula
    externa: ya era paciente de la óptica).
    """
    por_paciente = {}
    for h in historias or []:
        doc = str(h.get("paciente_documento") or "").strip().upper()
        if doc:
            por_paciente.setdefault(doc, []).append(h)
    out = {}
    for lista in por_paciente.values():
        lista.sort(key=lambda h: (dia(h.get("fecha")) or date.min, str(h.get("id_consulta"))))
        for i, h in enumerate(lista):
            out[h.get("id_consulta")] = "Primera vez" if i == 0 else "Control"
    return out


# Lo que la auditoría mira de cada historia. La identificación del
# paciente es la que pide el artículo 10 de la Res. 1995 de 1999
# (nacimiento, sexo, estado civil, ocupación, dirección y teléfono).
CAMPOS_AUDITADOS = (
    ("motivo", "Motivo de consulta"),
    ("formula", "Fórmula legible"),
    ("dp", "Distancia pupilar"),
    ("diagnostico", "Diagnóstico"),
    ("nacimiento", "Fecha de nacimiento del paciente"),
    ("ocupacion", "Ocupación del paciente"),
    ("direccion", "Dirección del paciente"),
    ("telefono", "Teléfono del paciente"),
    ("habeas", "Autorización de datos (Habeas Data)"),
)
# Los que se empezaron a guardar con la fase 33. Las historias de antes
# no los tienen; se miran solo si la base ya tiene las columnas.
CAMPOS_FASE_33 = (
    ("profesional", "Quién atendió"),
    ("av", "Agudeza visual"),
    ("sexo", "Sexo del paciente"),
    ("estado_civil", "Estado civil del paciente"),
)


def _anotado(valor):
    """Un dato escrito de verdad: ni vacío ni un «N/A» o «NO REFIERE» de relleno."""
    texto = " ".join(str(valor or "").split()).upper().strip(" .-")
    return bool(texto) and texto not in ("N/A", "NA", "NO", "NINGUNO", "NINGUNA", "NO REFIERE",
                                         "NO APLICA", "SIN DATO", "SIN DATOS", "NAN", "NONE", "0")


def completitud(historia, paciente, con_fase_33=False):
    """{campo: True/False} para CAMPOS_AUDITADOS (y CAMPOS_FASE_33)."""
    from nucleo.graduaciones import dnp_de, falta_dnp
    paciente = paciente or {}
    formula = bool(_rx_a_numeros(historia.get("rx_final_od")) or _rx_a_numeros(historia.get("rx_final_oi")))
    out = {
        "motivo": bool(str(historia.get("motivo_consulta") or "").strip()),
        "formula": formula,
        "dp": not falta_dnp(*dnp_de(historia.get("dp"))),
        "diagnostico": bool(diagnosticos_de_historia(historia)[0]),
        "nacimiento": dia(paciente.get("fecha_nacimiento")) is not None,
        "ocupacion": _anotado(paciente.get("ocupacion")),
        "direccion": _anotado(paciente.get("direccion")),
        "telefono": _anotado(paciente.get("celular")),
        "habeas": bool(paciente.get("habeas_data")),
    }
    if con_fase_33:
        out.update({
            "profesional": bool(str(historia.get("profesional") or "").strip()),
            "av": any(str(historia.get(k) or "").strip()
                      for k in ("av_sc_od", "av_sc_oi", "av_od", "av_oi")),
            "sexo": str(paciente.get("sexo") or "").strip() in SEXOS,
            "estado_civil": bool(str(paciente.get("estado_civil") or "").strip()),
        })
    return out


# Los pasos de un trabajo, en orden.
PASOS = ("Pendiente de enviar", "En Laboratorio", "Recibido en Óptica", "Entregado")


def pasos_del_trabajo(cambios):
    """
    {paso: primer momento (datetime) en que el trabajo llegó a ese paso},
    desde las filas de historial_cambios del campo estado_lab. El
    historial de estados existe desde el 20/12/2026: antes, no hay fechas.
    """
    out = {}
    for c in sorted(cambios or [], key=lambda c: str(c.get("cuando") or "")):
        paso = str(c.get("despues") or "").strip()
        if paso in PASOS and paso not in out:
            try:
                out[paso] = datetime.fromisoformat(str(c.get("cuando")).replace("Z", "+00:00"))
            except ValueError:
                continue
    return out


def ultima_llegada(cambios, paso="Recibido en Óptica"):
    """
    La ÚLTIMA vez (datetime) que el trabajo llegó a `paso`, o None.
    pasos_del_trabajo() da la primera; un lente devuelto al laboratorio
    vuelve a «Recibido en Óptica» con otro lente, y el que se revisa y se
    entrega es ese: su ingreso es la última llegada.
    """
    momentos = []
    for c in cambios or ():
        if str(c.get("despues") or "").strip() == paso:
            try:
                momentos.append(datetime.fromisoformat(str(c.get("cuando")).replace("Z", "+00:00")))
            except ValueError:
                continue
    return max(momentos) if momentos else None


def dias_en_laboratorio(pasos):
    """Días entre «En Laboratorio» y «Recibido en Óptica», o None."""
    ida, vuelta = pasos.get("En Laboratorio"), pasos.get("Recibido en Óptica")
    if not ida or not vuelta or vuelta < ida:
        return None
    return round((vuelta - ida).total_seconds() / 86400, 1)


def entregado_a_tiempo(pasos, entrega_prometida):
    """True/False si se sabe cuándo se entregó y qué se había prometido;
    None si falta alguno de los dos."""
    entregado = pasos.get("Entregado")
    if not entregado or not entrega_prometida:
        return None
    return dia(entregado) <= entrega_prometida.date() if isinstance(entrega_prometida, datetime) \
        else dia(entregado) <= entrega_prometida


def ultima_atencion_hace_anios(fechas, hoy):
    """Años completos desde la atención más reciente de una lista de fechas."""
    dias_ = [d for d in (dia(f) for f in fechas or []) if d]
    if not dias_:
        return None
    ultima = max(dias_)
    return hoy.year - ultima.year - ((hoy.month, hoy.day) < (ultima.month, ultima.day))


def cumplieron_retencion(historias, hoy, anios=ANIOS_DE_RETENCION):
    """
    Los documentos cuya última atención (de todas sus historias, también
    las del cuaderno viejo) fue hace `anios` o más: ya cumplieron el tiempo
    mínimo de conservación de la historia clínica (Res. 839 de 2017).
    """
    por_doc = {}
    for h in historias or []:
        doc = str(h.get("paciente_documento") or "").strip().upper()
        if doc:
            por_doc.setdefault(doc, []).append(h.get("fecha"))
    return sorted(doc for doc, fechas in por_doc.items()
                  if (ultima_atencion_hace_anios(fechas, hoy) or 0) >= anios)


def identificacion_para_guardar(nacimiento, sexo, estado_civil, ocupacion, direccion, celular):
    """
    Lo que se escribió en la tabla de «completar los datos» (Dirección
    Científica › Historias), como se guarda en pacientes: la fecha en ISO,
    el sexo con su código del RIPS, el texto en mayúsculas y el celular
    solo con sus dígitos (sin el 57). Lo vacío queda en None.
    Devuelve (datos, problema): problema es un texto si algo no vale.
    """
    cel = "".join(ch for ch in str(celular or "") if ch.isdigit())
    if cel.startswith("57") and len(cel) == 12:
        cel = cel[2:]
    if cel and len(cel) != 10:
        return None, f"el celular «{celular}» no tiene 10 dígitos"
    por_nombre = {v: k for k, v in SEXOS.items()}
    sexo = str(sexo or "").strip()
    if sexo and sexo not in SEXOS and sexo not in por_nombre:
        return None, f"«{sexo}» no es un sexo de la lista"
    civil = str(estado_civil or "").strip().upper()
    if civil and civil not in ESTADOS_CIVILES:
        return None, f"«{estado_civil}» no es un estado civil de la lista"
    texto = lambda v: " ".join(str(v or "").split()).upper() or None
    nac = dia(nacimiento)
    return {
        "fecha_nacimiento": nac.isoformat() if nac else None,
        "sexo": por_nombre.get(sexo, sexo) or None,
        "estado_civil": civil or None,
        "ocupacion": texto(ocupacion),
        "direccion": texto(direccion),
        "celular": cel or None,
    }, None


def cambios_de_identificacion(antes, despues):
    """
    {campo: valor nuevo} con lo que cambió. Lo que se dejó vacío no borra
    lo que había: esta tabla es para completar, no para borrar datos.
    """
    return {campo: nuevo for campo, nuevo in (despues or {}).items()
            if nuevo not in (None, "") and nuevo != (antes or {}).get(campo)}
