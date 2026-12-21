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


GRUPOS_DE_EDAD = ("0 a 12", "13 a 17", "18 a 39", "40 a 59", "60 y más")


def grupo_de_edad(fecha_nacimiento, el_dia):
    """El grupo de edad que tenía el paciente ese día, o None sin fecha."""
    nac = dia(fecha_nacimiento)
    if not nac or not el_dia or nac > el_dia:
        return None
    edad = el_dia.year - nac.year - ((el_dia.month, el_dia.day) < (nac.month, nac.day))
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


# Lo que la auditoría mira de cada historia. Los demás datos que pide la
# norma (sexo, estado civil, agudeza visual, autor de la consulta) aún no
# se guardan: se empiezan a capturar en la fase 2.
CAMPOS_AUDITADOS = (
    ("motivo", "Motivo de consulta"),
    ("formula", "Fórmula legible"),
    ("dp", "Distancia pupilar"),
    ("diagnostico", "Diagnóstico (deducible de la fórmula)"),
    ("nacimiento", "Fecha de nacimiento del paciente"),
    ("habeas", "Autorización de datos (Habeas Data)"),
)


def completitud(historia, paciente):
    """{campo: True/False} para CAMPOS_AUDITADOS."""
    from nucleo.graduaciones import dnp_de, falta_dnp
    paciente = paciente or {}
    formula = bool(_rx_a_numeros(historia.get("rx_final_od")) or _rx_a_numeros(historia.get("rx_final_oi")))
    return {
        "motivo": bool(str(historia.get("motivo_consulta") or "").strip()),
        "formula": formula,
        "dp": not falta_dnp(*dnp_de(historia.get("dp"))),
        "diagnostico": bool(diagnosticos_desde_rx(historia.get("rx_final_od"),
                                                  historia.get("rx_final_oi"),
                                                  historia.get("adicion"))),
        "nacimiento": dia(paciente.get("fecha_nacimiento")) is not None,
        "habeas": bool(paciente.get("habeas_data")),
    }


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
