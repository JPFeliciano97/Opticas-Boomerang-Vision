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
# Cuánto tiempo se da por «ya se le escribió» en el control anual: un
# mes. Pasado eso, si no ha vuelto, toca recordárselo otra vez.
DIAS_CONTACTO_RECIENTE = 30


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
    """
    if not fila:
        return False
    dia = dia_co(fila.get("cuando"))
    if dia is None:
        return False
    if motivo == MOTIVO_CUMPLE:
        return (dia.year, dia.month) == (hoy.year, hoy.month)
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
