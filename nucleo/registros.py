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
    se avisa 30 días antes de que se venza. Y los que toda óptica debe
    tener (Resolución 4396 de 2008, anexo técnico 1, numeral 5.2.1).
  · Limpieza y desinfección, y control de plagas: cada uno con su
    registro (la misma resolución, numeral 3, literales e y g).
"""
import unicodedata
from datetime import date, timedelta

from nucleo.direccion import dia
from nucleo.formato import festivos_colombia, pascua  # noqa: F401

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
# Lo mínimo de una óptica según la Resolución 4396 de 2008 (anexo técnico
# 1, numeral 5.2.1), con las palabras con que se reconoce cada uno en la
# lista de equipos (sin tildes). A todos les toca mantenimiento y
# verificación periódica (numeral 5.1, literal g); a los de medir, además,
# calibración (literal h).
EQUIPOS_MINIMOS_OPTICA = (
    ("CALENTADOR DE ARENILLA U HORNILLA", ("ARENILLA", "HORNILLA", "CALENTADOR")),
    ("DESTORNILLADORES, PINZAS Y TUERQUEROS", ("DESTORNILLADOR", "PINZA", "TUERQUERO")),
    ("ESFERÓMETRO", ("ESFEROMETRO",)),
    ("EXHIBIDORES O ESTANTERÍAS", ("EXHIBIDOR", "ESTANTERIA", "GANCHERA")),
    ("LÁMPARA DE LUZ ULTRAVIOLETA", ("ULTRAVIOLETA", "LAMPARA UV", "LUZ UV")),
    ("LENSÓMETRO", ("LENSOMETRO", "FRONTOFOCOMETRO")),
    ("UVEÓMETRO", ("UVEOMETRO", "UVIMETRO")),
    ("REGLILLAS MILIMETRADAS", ("REGLILLA", "REGLA MILIMETRADA")),
)
EQUIPOS_SUGERIDOS = tuple(dict.fromkeys(
    [n for n, _ in EQUIPOS_MINIMOS_OPTICA]
    + ["AUTORREFRACTÓMETRO", "FORÓPTERO", "PROYECTOR DE OPTOTIPOS", "RETINOSCOPIO", "OFTALMOSCOPIO",
       "CAJA DE PRUEBAS", "QUERATÓMETRO", "LÁMPARA DE HENDIDURA", "BISELADORA", "PUPILÓMETRO"]))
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


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", str(texto or "").upper())
                   if unicodedata.category(c) != "Mn")


def equipos_minimos_faltantes(equipos):
    """Los equipos mínimos de una óptica que no están en la lista (los
    dados de baja no cuentan)."""
    nombres = [_sin_tildes(e.get("nombre")) for e in equipos or [] if e.get("activo", True) is not False]
    return [nombre for nombre, claves in EQUIPOS_MINIMOS_OPTICA
            if not any(c in n for c in claves for n in nombres)]


# ---------------------------------------------------------------- limpieza y plagas
LIMPIEZA = "LIMPIEZA Y DESINFECCIÓN"
PLAGAS = "CONTROL DE PLAGAS"
TIPOS_SANEAMIENTO = (LIMPIEZA, PLAGAS)
# Las zonas de una óptica en la misma resolución (numeral 4.2.1).
AREAS_OPTICA = ("RECEPCIÓN Y DISPENSACIÓN", "CONSULTORIO", "CONTROL DE CALIDAD", "ALMACENAMIENTO",
                "BAÑO Y ZONA DE ASEO")
DIAS_AVISO_LIMPIEZA = 7
# La resolución deja la periodicidad al cronograma de cada establecimiento.
# En la óptica la fumigación la hace el centro comercial: a la óptica le
# toca guardar la constancia (la copia del certificado). Se avisa si en seis
# meses no se ha anotado ninguna.
MESES_CONTROL_PLAGAS = 6
FUMIGA_POR_DEFECTO = "ADMINISTRACIÓN C.C. UNISUR"


def ultimo_saneamiento(registros, tipo):
    fechas = [dia(r.get("fecha")) for r in registros or [] if r.get("tipo") == tipo and dia(r.get("fecha"))]
    return max(fechas) if fechas else None


def problema_saneamiento(r):
    if r.get("tipo") not in TIPOS_SANEAMIENTO:
        return "Elige qué se hizo."
    if not dia(r.get("fecha")):
        return "Falta la fecha."
    if r["tipo"] == LIMPIEZA and not str(r.get("areas") or "").strip():
        return "Elige las áreas que se limpiaron."
    if r["tipo"] == PLAGAS and not str(r.get("realizado_por") or "").strip():
        return "Escribe quién hizo la fumigación: el centro comercial o la empresa que contrató."
    return None


def filas_saneamiento(registros):
    """El registro para la tabla y el Excel, lo más reciente primero."""
    return [{"Fecha": dia(r.get("fecha")).strftime("%d/%m/%Y") if dia(r.get("fecha")) else "",
             "Qué se hizo": str(r.get("tipo") or "").capitalize(),
             "Áreas": r.get("areas") or "", "Productos": r.get("productos") or "",
             "Quién": r.get("realizado_por") or "", "Certificado": r.get("certificado") or "",
             "Observaciones": r.get("observaciones") or ""}
            for r in sorted(registros or [], key=lambda r: (str(r.get("fecha")), r.get("id") or 0),
                            reverse=True)]


def avisos_saneamiento(registros, hoy):
    """[(nivel, texto)] para los pendientes del Tablero."""
    avisos = []
    ult = ultimo_saneamiento(registros, LIMPIEZA)
    if not ult:
        avisos.append(("warning", "🧽 No hay ninguna limpieza y desinfección registrada."))
    elif (hoy - ult).days > DIAS_AVISO_LIMPIEZA:
        avisos.append(("warning", f"🧽 La última limpieza y desinfección registrada fue el {ult:%d/%m/%Y}."))
    ult = ultimo_saneamiento(registros, PLAGAS)
    if not ult:
        avisos.append(("warning", "🪳 No hay ninguna fumigación registrada: la hace el centro comercial; "
                                  "se anota con la copia del certificado que da la administración."))
    elif sumar_meses(ult, MESES_CONTROL_PLAGAS) < hoy:
        avisos.append(("warning", f"🪳 La última fumigación registrada fue el {ult:%d/%m/%Y}: se pide a la "
                                  "administración del centro comercial el certificado de la más reciente."))
    return avisos


# ---------------------------------------------------------------- capacitación
def problema_capacitacion(c):
    if not dia(c.get("fecha")):
        return "Falta la fecha."
    if not str(c.get("tema") or "").strip():
        return "Falta el tema."
    if not str(c.get("asistentes") or "").strip():
        return "Anota quiénes asistieron."
    return None


# ---------------------------------------------------------------- ¿lista para la visita?
OK, ATENCION, FALTA = "ok", "atencion", "falta"
DIAS_AVISO_REPS = 60


def preparacion_visita(hoy, datos_dc, equipos, mantenimientos, saneamiento, capacitaciones,
                       quejas, eventos, meses_rips_pendientes=(), entregados_sin_control=(),
                       sin_laboratorio=(), labs_sin_registro=None):
    """
    Lo que la Secretaría de Salud revisa de la Resolución 4396 de 2008 y
    lleva la app, punto por punto: [(punto, estado, qué hay, dónde se
    arregla)], con estado OK, ATENCION (está, pero algo vence pronto) o
    FALTA. Todo sale de lo que ya está registrado: no se pregunta nada.
    """
    puntos = []

    def punto(nombre, estado, detalle, donde=""):
        puntos.append((nombre, estado, detalle, donde))

    # 1. Quién responde y la inscripción en el REPS.
    d = datos_dc or {}
    vence = None
    try:
        vence = date.fromisoformat(d["reps_vence"]) if d.get("reps_vence") else None
    except ValueError:
        vence = None
    # El director y su tarjeta tienen valores por defecto en la app; el
    # código de habilitación no (no se escribe en el código).
    donde_dc = "🏥 Establecimiento › Datos"
    reps = "Inscripción en el REPS"
    if not d.get("codigo_reps"):
        punto(reps, FALTA, "Falta el código de habilitación.", donde_dc)
    elif not vence:
        punto(reps, ATENCION, "Falta anotar cuándo vence la inscripción.", donde_dc)
    elif vence < hoy:
        punto(reps, FALTA, f"La inscripción venció el {vence:%d/%m/%Y}.", donde_dc)
    elif (vence - hoy).days <= DIAS_AVISO_REPS:
        punto(reps, ATENCION, f"La inscripción vence el {vence:%d/%m/%Y}.", donde_dc)
    else:
        punto(reps, OK, f"Vigente hasta el {vence:%d/%m/%Y}.")

    # 2 y 3. Los equipos y su calibración.
    activos = [e for e in equipos or [] if e.get("activo", True) is not False]
    faltan = equipos_minimos_faltantes(activos)
    donde_eq = "🏥 Establecimiento › Equipos"
    if faltan:
        punto("Los 8 equipos mínimos", FALTA,
              f"Falta{'n' if len(faltan) != 1 else ''} {len(faltan)} de "
              f"{len(EQUIPOS_MINIMOS_OPTICA)} por anotar.", donde_eq)
    else:
        punto("Los 8 equipos mínimos", OK, "Están todos anotados.")
    if not activos:
        punto("Calibración y mantenimiento", FALTA, "Primero hay que anotar los equipos.", donde_eq)
    else:
        estados = [estado_equipo(e, mantenimientos, hoy)[0] for e in activos]
        malos = sum(1 for s in estados if s in ("vencido", "sin registro"))
        pronto = sum(1 for s in estados if s == "por vencer")
        if malos:
            punto("Calibración y mantenimiento", FALTA,
                  f"{malos} equipo{'s' if malos != 1 else ''} vencido{'s' if malos != 1 else ''} "
                  f"o sin registro.", donde_eq)
        elif pronto:
            punto("Calibración y mantenimiento", ATENCION,
                  f"{pronto} equipo{'s' if pronto != 1 else ''} por vencer.", donde_eq)
        else:
            punto("Calibración y mantenimiento", OK, f"Los {len(activos)} equipos al día.")

    # 4 y 5. Limpieza y control de plagas.
    donde_san = "🏥 Establecimiento › Limpieza y plagas"
    ult = ultimo_saneamiento(saneamiento, LIMPIEZA)
    if not ult:
        punto("Limpieza y desinfección", FALTA, "No hay ninguna registrada.", donde_san)
    elif (hoy - ult).days > DIAS_AVISO_LIMPIEZA:
        punto("Limpieza y desinfección", ATENCION, f"La última fue el {ult:%d/%m/%Y}.", donde_san)
    else:
        punto("Limpieza y desinfección", OK, f"La última fue el {ult:%d/%m/%Y}.")
    ult = ultimo_saneamiento(saneamiento, PLAGAS)
    if not ult:
        punto("Control de plagas", FALTA, "No hay el certificado del centro comercial.", donde_san)
    elif sumar_meses(ult, MESES_CONTROL_PLAGAS) < hoy:
        punto("Control de plagas", FALTA, f"La última fumigación anotada fue el {ult:%d/%m/%Y}.", donde_san)
    else:
        punto("Control de plagas", OK, f"Fumigación del {ult:%d/%m/%Y}.")

    # 6. Capacitación del personal, en el último año.
    recientes = [c for c in capacitaciones or [] if dia(c.get("fecha")) and (hoy - dia(c.get("fecha"))).days <= 365]
    if recientes:
        punto("Capacitación del personal", OK,
              f"{len(recientes)} en el último año.")
    else:
        punto("Capacitación del personal", FALTA, "Ninguna registrada en el último año.",
              "🏥 Establecimiento › Capacitación")

    # 7. Quejas respondidas a tiempo.
    vencidas = [q for q in quejas or [] if estado_queja(q, hoy) == "vencida"]
    if vencidas:
        punto("Quejas y reclamos", FALTA,
              f"{len(vencidas)} sin responder a tiempo.", "🗣️ Quejas")
    else:
        punto("Quejas y reclamos", OK,
              "Ninguna pendiente." if quejas else "Ninguna recibida; el registro está listo.")

    # 8. Tecnovigilancia: eventos reportados al INVIMA.
    avisos_tv = [aviso_reporte(e, hoy) for e in eventos or []]
    sin_reportar = [a for a in avisos_tv if a and "sin reportar" in a]
    en_plazo = [a for a in avisos_tv if a and "sin reportar" not in a]
    if sin_reportar:
        punto("Tecnovigilancia", FALTA,
              f"{len(sin_reportar)} evento{'s' if len(sin_reportar) != 1 else ''} sin reportar "
              f"al INVIMA a tiempo.", "⚠️ Tecnovigilancia")
    elif en_plazo:
        punto("Tecnovigilancia", ATENCION,
              f"{len(en_plazo)} por reportar al INVIMA (aún en plazo).", "⚠️ Tecnovigilancia")
    else:
        punto("Tecnovigilancia", OK,
              "Todo reportado." if eventos else "Ningún evento; el registro está listo.")

    # 9. RIPS de cada mes.
    if meses_rips_pendientes:
        n = len(meses_rips_pendientes)
        punto("RIPS", FALTA, f"Falta{'n' if n != 1 else ''} {n} mes{'es' if n != 1 else ''}.", "📤 Reportes")
    else:
        punto("RIPS", OK, "Generados todos los meses con consultas.")

    # 10. Control de calidad de los lentes.
    n_sc, n_sl = len(entregados_sin_control or ()), len(sin_laboratorio or ())
    if n_sc or n_sl:
        partes = ([f"{n_sc} entregado{'s' if n_sc != 1 else ''} sin control"] if n_sc else []) + \
                 ([f"{n_sl} sin laboratorio anotado"] if n_sl else [])
        punto("Control de calidad de los lentes", FALTA, "; ".join(partes) + ".",
              "🔬 Calidad y 🔬 Control de Trabajos")
    else:
        punto("Control de calidad de los lentes", OK, "Cada lente entregado con su control.")

    # 11. Registro sanitario de los insumos (los lentes).
    if labs_sin_registro:
        punto("Registro sanitario de los lentes", FALTA,
              f"Sin anotar: {', '.join(labs_sin_registro)}.", "⚙️ Configuración › Laboratorios")
    else:
        punto("Registro sanitario de los lentes", OK, "Anotado en todos los laboratorios con trabajos.")
    return puntos
