"""
Los registros que la dirección científica lleva a mano: tecnovigilancia,
quejas y garantías, equipos (calibración y mantenimiento) y capacitación.

Aquí está lo que se calcula: plazos, vencimientos y avisos. La pantalla
está en app.py (Dirección Científica).

  · Tecnovigilancia (Resolución 4816 de 2008): un evento o incidente
    adverso SERIO se reporta al INVIMA dentro de las 72 horas; los NO
    serios van en el reporte trimestral. Aquí no se pone fecha límite a
    ese reporte: se dice en qué trimestre va y si ese trimestre ya cerró.
  · Quejas, reclamos y garantías: se responden en 15 días hábiles
    (Ley 1755 de 2015): de lunes a viernes, sin los festivos de Colombia.
  · Equipos: cada uno con su periodicidad de calibración o mantenimiento;
    se avisa 30 días antes de que se venza.
"""
import functools
from datetime import date, timedelta

from nucleo.direccion import dia

# ---------------------------------------------------------------- tecnovigilancia
CLASIFICACIONES = (
    "EVENTO ADVERSO SERIO",
    "EVENTO ADVERSO NO SERIO",
    "INCIDENTE ADVERSO SERIO",
    "INCIDENTE ADVERSO NO SERIO",
)
AYUDA_CLASIFICACION = (
    "Evento: le hizo daño al paciente. Incidente: pudo hacerlo y no lo hizo. "
    "Serio: amenazó su vida, le dejó una lesión o un daño permanente, o necesitó "
    "intervención médica para evitarlo.")
DISPOSITIVOS = ("LENTE OFTÁLMICO", "MONTURA", "LENTE DE CONTACTO",
                "SOLUCIÓN PARA LENTES DE CONTACTO", "EQUIPO", "OTRO")
HORAS_REPORTE_SERIO = 72


def es_serio(clasificacion):
    return "NO SERIO" not in str(clasificacion or "").upper() and "SERIO" in str(clasificacion or "").upper()


def trimestre(fecha):
    """(año, 1..4) del trimestre de una fecha."""
    d = dia(fecha)
    return (d.year, (d.month - 1) // 3 + 1) if d else None


def nombre_trimestre(t):
    anio, n = t
    return f"{('ene-mar', 'abr-jun', 'jul-sep', 'oct-dic')[n - 1]} {anio}"


def fin_del_trimestre(t):
    anio, n = t
    return date(anio + (n == 4), (n * 3) % 12 + 1, 1) - timedelta(days=1)


def plazo_reporte(evento):
    """
    Para un evento SERIO, hasta cuándo hay que reportarlo al INVIMA: 72
    horas desde que se detectó (o desde el evento). Uno no serio no tiene
    plazo propio: va en el reporte del trimestre, y aquí da None.
    """
    inicio = dia(evento.get("fecha_deteccion")) or dia(evento.get("fecha_evento"))
    if not inicio or not es_serio(evento.get("clasificacion")):
        return None
    return inicio + timedelta(days=HORAS_REPORTE_SERIO // 24)


def aviso_reporte(evento, hoy):
    """Qué decir del reporte al INVIMA de un evento, o None si ya se reportó."""
    if evento.get("reportado_invima"):
        return None
    if es_serio(evento.get("clasificacion")):
        plazo = plazo_reporte(evento)
        if not plazo:
            return None
        if plazo < hoy:
            return f"Serio sin reportar: el plazo de 72 horas venció el {plazo:%d/%m/%Y}."
        return f"Serio: hay que reportarlo al INVIMA a más tardar el {plazo:%d/%m/%Y}."
    t = trimestre(evento.get("fecha_deteccion") or evento.get("fecha_evento"))
    if not t:
        return None
    if fin_del_trimestre(t) < hoy:
        return f"No serio sin reportar: el trimestre {nombre_trimestre(t)} ya cerró."
    return f"No serio: va en el reporte del trimestre {nombre_trimestre(t)}."


def problema_evento(evento):
    """Por qué no se puede guardar el evento, o None."""
    if not dia(evento.get("fecha_evento")):
        return "Falta la fecha del evento."
    if evento.get("clasificacion") not in CLASIFICACIONES:
        return "Elige si fue evento o incidente, y si fue serio."
    if not str(evento.get("descripcion") or "").strip():
        return "Describe qué pasó."
    if evento.get("fecha_deteccion") and dia(evento["fecha_deteccion"]) < dia(evento["fecha_evento"]):
        return "La fecha en que se detectó no puede ser anterior al evento."
    return None


# ---------------------------------------------------------------- quejas
TIPOS_QUEJA = ("QUEJA", "RECLAMO", "GARANTÍA", "PETICIÓN", "SUGERENCIA", "FELICITACIÓN")
DIAS_HABILES_RESPUESTA = 15


def pascua(anio):
    """El domingo de Pascua (algoritmo de Meeus para el calendario gregoriano)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l_) // 433
    mes = (h + l_ - 7 * m + 90) // 25
    return date(anio, mes, (h + l_ - 7 * m + 33 * mes + 19) % 32)


def _lunes_siguiente(d):
    """El mismo día si es lunes; si no, el lunes que sigue (Ley 51 de 1983)."""
    return d + timedelta(days=(7 - d.weekday()) % 7)


@functools.lru_cache(maxsize=None)
def festivos_colombia(anio):
    """
    Los festivos de un año: los de fecha fija; los que la Ley 51 de 1983
    (Ley Emiliani) pasa al lunes siguiente; y los que dependen de la
    Pascua (Jueves y Viernes Santo, y Ascensión, Corpus Christi y Sagrado
    Corazón, pasados al lunes).
    """
    fijos = {date(anio, m, d) for m, d in ((1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25))}
    trasladables = {_lunes_siguiente(date(anio, m, d))
                    for m, d in ((1, 6), (3, 19), (6, 29), (8, 15), (10, 12), (11, 1), (11, 11))}
    p = pascua(anio)
    santos = {p - timedelta(days=3), p - timedelta(days=2)}
    movibles = {_lunes_siguiente(p + timedelta(days=n)) for n in (39, 60, 68)}
    return frozenset(fijos | trasladables | santos | movibles)


def es_dia_habil(d):
    return d.weekday() < 5 and d not in festivos_colombia(d.year)


def sumar_dias_habiles(desde, dias):
    """`desde` más tantos días hábiles (de lunes a viernes, sin festivos)."""
    d = dia(desde)
    while dias > 0:
        d += timedelta(days=1)
        if es_dia_habil(d):
            dias -= 1
    return d


def vence_queja(queja):
    """El día en que vence el plazo para responderla."""
    inicio = dia(queja.get("fecha"))
    return sumar_dias_habiles(inicio, DIAS_HABILES_RESPUESTA) if inicio else None


def estado_queja(queja, hoy):
    """'cerrada', 'vencida', 'por vencer' (3 días o menos) o 'abierta'."""
    if str(queja.get("estado") or "").upper() == "CERRADA":
        return "cerrada"
    vence = vence_queja(queja)
    if vence and vence < hoy:
        return "vencida"
    if vence and (vence - hoy).days <= 3:
        return "por vencer"
    return "abierta"


def problema_queja(queja):
    if not dia(queja.get("fecha")):
        return "Falta la fecha."
    if queja.get("tipo") not in TIPOS_QUEJA:
        return "Elige el tipo."
    if not str(queja.get("descripcion") or "").strip():
        return "Escribe qué dijo el paciente."
    return None


def problema_cierre(respuesta):
    if not str(respuesta or "").strip():
        return "Para cerrarla, escribe qué se le respondió o qué se hizo."
    return None


# ---------------------------------------------------------------- equipos
EQUIPOS_SUGERIDOS = ("LENSÓMETRO", "AUTORREFRACTÓMETRO", "FORÓPTERO", "PROYECTOR DE OPTOTIPOS",
                     "RETINOSCOPIO", "OFTALMOSCOPIO", "CAJA DE PRUEBAS", "QUERATÓMETRO",
                     "LÁMPARA DE HENDIDURA", "BISELADORA", "PUPILÓMETRO")
TIPOS_MANTENIMIENTO = ("CALIBRACIÓN", "MANTENIMIENTO PREVENTIVO", "MANTENIMIENTO CORRECTIVO")
DIAS_AVISO_EQUIPO = 30


def sumar_meses(d, meses):
    mes = d.month - 1 + meses
    anio, mes = d.year + mes // 12, mes % 12 + 1
    ultimo = (date(anio + (mes == 12), mes % 12 + 1, 1) - timedelta(days=1)).day
    return date(anio, mes, min(d.day, ultimo))


def proximo_mantenimiento(equipo, mantenimientos):
    """La fecha en que toca el próximo (desde el último que no fue
    correctivo: uno correctivo arregla, no calibra), o None."""
    propios = [m for m in mantenimientos or []
               if str(m.get("equipo_id")) == str(equipo.get("id"))
               and str(m.get("tipo") or "").upper() != "MANTENIMIENTO CORRECTIVO" and dia(m.get("fecha"))]
    if not propios:
        return None
    ultimo = max(dia(m["fecha"]) for m in propios)
    return sumar_meses(ultimo, int(equipo.get("periodicidad_meses") or 12))


def estado_equipo(equipo, mantenimientos, hoy):
    """('vencido' | 'por vencer' | 'al día' | 'sin registro', próxima fecha)."""
    prox = proximo_mantenimiento(equipo, mantenimientos)
    if not prox:
        return "sin registro", None
    if prox < hoy:
        return "vencido", prox
    if (prox - hoy).days <= DIAS_AVISO_EQUIPO:
        return "por vencer", prox
    return "al día", prox


# ---------------------------------------------------------------- capacitación
def problema_capacitacion(c):
    if not dia(c.get("fecha")):
        return "Falta la fecha."
    if not str(c.get("tema") or "").strip():
        return "Falta el tema."
    if not str(c.get("asistentes") or "").strip():
        return "Anota quiénes asistieron."
    return None
