"""
A quién se le escribió desde el CRM, y quién volvió.

El CRM arma el mensaje de WhatsApp, pero el botón abre WhatsApp y la app
no se entera de nada: dos personas podían escribirle al mismo paciente,
y no había forma de saber si la campaña de control anual traía a alguien.
«Ya le escribí» deja una fila en contactos_crm; aquí está lo que se
calcula con esas filas, sin pantalla ni base de datos.
"""
from datetime import date, datetime
from zoneinfo import ZoneInfo

BOGOTA = ZoneInfo("America/Bogota")
MOTIVO_CONTROL = "CONTROL_ANUAL"
MOTIVO_CUMPLE = "CUMPLEANOS"
MOTIVO_COBRO = "COBRO"
# Cuánto tiempo se da por «ya se le escribió» en el control anual: un
# mes. Pasado eso, si no ha vuelto, toca recordárselo otra vez.
DIAS_CONTACTO_RECIENTE = 30
# Un recordatorio de pago se puede repetir antes: a la semana.
DIAS_COBRO_RECIENTE = 7


def dia_co(valor):
    """El día en Colombia de un timestamptz (la base lo devuelve en UTC)."""
    if valor in (None, ""):
        return None
    if isinstance(valor, datetime):
        dt = valor
    elif isinstance(valor, date):
        return valor
    else:
        try:
            dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
        except ValueError:
            return None
    if dt.tzinfo is None:
        return dt.date()
    return dt.astimezone(BOGOTA).date()


def ultimo_contacto(contactos, motivo):
    """{documento: la fila más reciente de ese motivo}."""
    ultimo = {}
    for c in contactos or []:
        if c.get("motivo") != motivo or not c.get("paciente_documento"):
            continue
        doc = str(c["paciente_documento"])
        if doc not in ultimo or str(c.get("cuando") or "") > str(ultimo[doc].get("cuando") or ""):
            ultimo[doc] = c
    return ultimo


def ya_escrito(fila, motivo, hoy):
    """
    ¿Cuenta como «ya se le escribió»?

    Control anual: si fue en los últimos DIAS_CONTACTO_RECIENTE días.
    Cumpleaños: si fue en este mismo mes y año -- la felicitación es una
    por cumpleaños.
    Cobro: si fue en los últimos DIAS_COBRO_RECIENTE días.
    """
    if not fila:
        return False
    dia = dia_co(fila.get("cuando"))
    if dia is None:
        return False
    if motivo == MOTIVO_CUMPLE:
        return (dia.year, dia.month) == (hoy.year, hoy.month)
    if motivo == MOTIVO_COBRO:
        return 0 <= (hoy - dia).days < DIAS_COBRO_RECIENTE
    return 0 <= (hoy - dia).days < DIAS_CONTACTO_RECIENTE


def resultado_control(contactos, ultima_visita, desde):
    """
    De los pacientes a los que se les escribió por control anual desde
    `desde`, cuántos volvieron a consulta después del PRIMER mensaje.

    ultima_visita: {documento: date de su consulta más reciente}.
    Devuelve (escritos, volvieron).
    """
    primero = {}
    for c in contactos or []:
        if c.get("motivo") != MOTIVO_CONTROL or not c.get("paciente_documento"):
            continue
        dia = dia_co(c.get("cuando"))
        if dia is None or dia < desde:
            continue
        doc = str(c["paciente_documento"])
        if doc not in primero or dia < primero[doc]:
            primero[doc] = dia
    volvieron = sum(1 for doc, dia in primero.items()
                    if ultima_visita.get(doc) and ultima_visita[doc] > dia)
    return len(primero), volvieron


# ---------------------------------------------------------------------
# Por cobrar
# ---------------------------------------------------------------------
# La cartera solo se veía en Analítica, como una cifra: desde el
# mostrador no había una lista de quién debe para escribirle. En
# diciembre de 2026 había 3 gafas ENTREGADAS debiendo $1.520.000 (de 32
# a 106 días) y 5 sin enviar esperando abono.

# Primero lo que más urge: si ya se llevó las gafas, la plata ya salió;
# si están listas en la óptica, que venga a recogerlas y pague.
PASOS_COBRO = (
    ("Entregado", "Ya se llevó las gafas"),
    ("Recibido en Óptica", "Listas en la óptica: que venga por ellas"),
    ("En Laboratorio", "En el laboratorio"),
    ("Pendiente de enviar", "Sin enviar: esperando abono"),
)


def _saldo(valor):
    try:
        return int(round(float(valor or 0)))
    except (TypeError, ValueError):
        return 0


def por_cobrar(ventas, hoy):
    """
    Las facturas con saldo, de la más urgente a la menos: por paso
    (PASOS_COBRO) y, dentro de cada paso, de la más vieja a la más nueva.

    Fuera las anuladas y las del cuaderno viejo: las migradas entraron
    con su saldo original y sin los pagos posteriores, así que figuran
    pendientes para siempre (el mismo criterio que la cartera de
    Analítica).
    """
    orden = {paso: i for i, (paso, _) in enumerate(PASOS_COBRO)}
    textos = dict(PASOS_COBRO)
    out = []
    for v in ventas or []:
        if str(v.get("estado") or "").upper() == "ANULADA":
            continue
        numero = str(v.get("numero_factura") or "")
        if str(v.get("origen") or "").upper() == "LEGADO" or numero.upper().startswith("LEG-"):
            continue
        saldo = _saldo(v.get("saldo"))
        if saldo <= 0:
            continue
        paso = str(v.get("estado_lab") or "").strip()
        if paso not in orden:
            paso = "Pendiente de enviar"
        dia = dia_co(v.get("fecha_venta"))
        out.append({
            "numero_factura": numero,
            "documento": str(v.get("paciente_documento") or ""),
            "nombre": str(v.get("titular_nombre") or "").strip(),
            "celular": str(v.get("titular_tel") or "").strip(),
            "saldo": saldo,
            "total": _saldo(v.get("total")),
            "dias": (hoy - dia).days if dia else None,
            "paso": paso,
            "paso_texto": textos[paso],
            "orden": orden[paso],
        })
    out.sort(key=lambda x: (x["orden"], -(x["dias"] if x["dias"] is not None else -1)))
    return out


# ---------------------------------------------------------------------
# Cumpleaños del mes
# ---------------------------------------------------------------------
# La lista salía en el orden en que estaban guardadas las fichas, sin
# decir quién cumple hoy, y con la edad de HOY: a quien todavía no había
# cumplido le decía un año menos de los que iba a cumplir.

def _fecha_nacimiento(valor):
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor or "")[:10])
    except ValueError:
        return None


def cumpleanos_del_mes(pacientes, hoy):
    """
    Los que cumplen años en el mes de `hoy`: {documento, nombre,
    celular, nacimiento (date), cumple (los años que cumple este año),
    dias (cuántos faltan; negativo si ya pasó)}.
    """
    out = []
    for p in pacientes or []:
        nac = _fecha_nacimiento(p.get("fecha_nacimiento"))
        if not nac or nac.month != hoy.month or nac.year >= hoy.year:
            continue
        out.append({
            "documento": str(p.get("documento") or ""),
            "nombre": str(p.get("nombre_completo") or "").strip().upper(),
            "celular": str(p.get("celular") or "").strip(),
            "nacimiento": nac,
            "cumple": hoy.year - nac.year,
            "dias": nac.day - hoy.day,
        })
    # Primero el de hoy, luego los que vienen (el más cercano antes) y al
    # final los que ya pasaron (el más reciente antes): una felicitación
    # con unos días de retraso todavía se agradece.
    out.sort(key=lambda c: (0 if c["dias"] == 0 else 1 if c["dias"] > 0 else 2,
                            abs(c["dias"]), c["nombre"]))
    return out


def cuando_cumple(dias):
    """'Hoy', 'Mañana', 'En 5 días', 'Fue ayer', 'Fue hace 3 días'."""
    if dias == 0:
        return "Hoy"
    if dias == 1:
        return "Mañana"
    if dias > 1:
        return f"En {dias} días"
    if dias == -1:
        return "Fue ayer"
    return f"Fue hace {-dias} días"


# ---------------------------------------------------------------------
# ¿Cumple años estos días? (al atenderlo)
# ---------------------------------------------------------------------
DIAS_CUMPLE_CERCA = 3


def cumple_cerca(fecha_nacimiento, hoy, margen=DIAS_CUMPLE_CERCA):
    """
    (dias, años) si cumple años dentro de `margen` días antes o después
    de `hoy`, o None. dias: 0 hoy, positivo si falta, negativo si pasó.

    Para que quien atiende lo vea y lo felicite. Cruza el cambio de año
    (el 30 de diciembre, alguien que cumple el 2 de enero) y a quien nació
    un 29 de febrero se le cuenta el 28 en los años que no lo tienen.
    """
    nac = _fecha_nacimiento(fecha_nacimiento)
    if not nac or nac >= hoy:
        return None
    for anio in (hoy.year - 1, hoy.year, hoy.year + 1):
        try:
            cumple = nac.replace(year=anio)
        except ValueError:          # 29 de febrero en un año que no lo tiene
            cumple = date(anio, 2, 28)
        dias = (cumple - hoy).days
        if abs(dias) <= margen:
            return dias, anio - nac.year
    return None


def texto_cumple(dias, anios):
    """«¡Hoy cumple 45 años!», «Cumple 45 años en 3 días», «Cumplió 45 años ayer»."""
    if dias == 0:
        return f"¡Hoy cumple {anios} años! Felicítalo."
    if dias > 0:
        return f"Cumple {anios} años {'mañana' if dias == 1 else f'en {dias} días'}."
    return f"Cumplió {anios} años {'ayer' if dias == -1 else f'hace {-dias} días'}."


# ---------------------------------------------------------------------
# Clientes que vuelven
# ---------------------------------------------------------------------

def vuelven_del_mes(ventas, mes):
    """
    (vuelven, total): de las ventas de gafas del mes 'AAAA-MM', cuántas son
    de clientes que ya habían comprado antes (más de un día antes: dos
    facturas del mismo día son la misma visita).

    Sin ventas menores ni anuladas, y solo las que tienen documento. Las
    compras de antes cuentan aunque vengan del cuaderno viejo: también son
    clientes que vuelven.
    """
    primera = {}
    del_mes = []
    for v in ventas or []:
        num = str(v.get("numero_factura") or "")
        doc = str(v.get("paciente_documento") or "").strip()
        if (not doc or num.startswith("MEN-")
                or str(v.get("estado") or "").upper() == "ANULADA"):
            continue
        dia = dia_co(v.get("fecha_venta"))
        if not dia:
            continue
        if doc not in primera or dia < primera[doc]:
            primera[doc] = dia
        if dia.strftime("%Y-%m") == mes:
            del_mes.append((doc, dia))
    vuelven = sum(1 for doc, dia in del_mes if (dia - primera[doc]).days > 1)
    return vuelven, len(del_mes)


def compraron_tras_consulta(historias, ventas, mes, dias=30):
    """
    (compraron, consultas): de los pacientes examinados en el mes 'AAAA-MM'
    (una vez por paciente), cuántos compraron gafas entre dos días antes y
    `dias` días después de su consulta. Sin ventas menores ni anuladas.
    """
    compras = {}
    for v in ventas or []:
        num = str(v.get("numero_factura") or "")
        doc = str(v.get("paciente_documento") or "").strip()
        if (not doc or num.startswith("MEN-")
                or str(v.get("estado") or "").upper() == "ANULADA"):
            continue
        dia = dia_co(v.get("fecha_venta"))
        if dia:
            compras.setdefault(doc, []).append(dia)
    examinados = {}
    for h in historias or []:
        doc = str(h.get("paciente_documento") or "").strip()
        dia = dia_co(h.get("fecha"))
        if doc and dia and dia.strftime("%Y-%m") == mes:
            examinados[doc] = max(examinados.get(doc, dia), dia)
    compraron = sum(1 for doc, dia in examinados.items()
                    if any(-2 <= (c - dia).days <= dias for c in compras.get(doc, [])))
    return compraron, len(examinados)



# Lo que se le dijo en cada mensaje, como se le enseña al que mira la ficha.
_QUE_SE_LE_DIJO = {
    MOTIVO_CONTROL: "🔄 Invitación al control anual",
    MOTIVO_CUMPLE: "🎂 Saludo de cumpleaños",
    MOTIVO_COBRO: "💰 Recordatorio del saldo",
    "TRABAJO_LISTO": "📣 Sus gafas están listas",
    "TRABAJO_DEMORA": "⏳ Sus gafas se demoran",
    "COMPRA": "🧾 Comprobante de la compra",
    "RECIBO": "🧾 Recibo de un pago",
}


def texto_contacto(motivo):
    """«TRABAJO_LISTO:5430» -> «📣 Sus gafas están listas (factura 5430)».
    Un motivo que no se conoce sale tal cual."""
    tipo, _, factura = str(motivo or "").partition(":")
    texto = _QUE_SE_LE_DIJO.get(tipo, str(motivo or "").strip() or "Mensaje")
    return f"{texto} (factura {factura})" if factura else texto


# ---------------------------------------------------------------------
# Seguimiento de la adaptación a las gafas nuevas
# ---------------------------------------------------------------------
MOTIVO_ADAPTACION = "ADAPTACION"
_QUE_SE_LE_DIJO[MOTIVO_ADAPTACION] = "👓 Seguimiento de la adaptación"


def lleva_adicion(venta):
    """¿Progresivos o bifocales? Son los que más cuesta adaptarse."""
    desc = str((venta or {}).get("descripcion") or "").upper()
    return bool(str((venta or {}).get("adicion") or "").strip()
                or "PROGRES" in desc or "BIFOCAL" in desc)


def para_seguimiento(ventas, entregas, hoy, desde=7, hasta=21):
    """
    Las gafas entregadas hace entre `desde` y `hasta` días, para preguntar
    cómo se ha adaptado el paciente: a la semana ya se sabe si algo
    molesta, y todavía se puede ajustar o reclamar al laboratorio.

    `entregas`: {factura: fecha en que se entregó} (del historial de
    cambios); si no está, cuenta la fecha de entrega acordada. Sin las
    ventas menores ni las del cuaderno viejo. Primero los progresivos y
    bifocales, y dentro de cada grupo lo entregado hace más tiempo.
    """
    out = []
    for v in ventas or ():
        fac = str(v.get("numero_factura") or "")
        if (not fac or fac.startswith("MEN-") or v.get("estado_lab") != "Entregado"
                or str(v.get("estado") or "").upper() == "ANULADA"
                or str(v.get("origen") or "").upper() == "LEGADO"):
            continue
        cuando = entregas.get(fac)
        if cuando is None:
            try:
                cuando = date.fromisoformat(str(v.get("fecha_entrega") or "")[:10])
            except ValueError:
                continue
        dias = (hoy - cuando).days
        if desde <= dias <= hasta:
            out.append({"numero_factura": fac, "documento": str(v.get("paciente_documento") or ""),
                        "nombre": str(v.get("titular_nombre") or "").strip(),
                        "celular": str(v.get("titular_tel") or "").strip(),
                        "descripcion": str(v.get("descripcion") or "").strip(),
                        "dias": dias, "adicion": lleva_adicion(v)})
    return sorted(out, key=lambda x: (not x["adicion"], -x["dias"]))
