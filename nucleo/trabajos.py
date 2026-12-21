"""
Avanzar un trabajo de laboratorio de un toque.

Cada trabajo pasa por cuatro estados: pendiente de enviar, en el
laboratorio, recibido en la óptica y entregado. Cambiar de uno al
siguiente pedía abrir un desplegable, elegir el estado y pulsar
«Guardar», tarjeta por tarjeta. Con 181 trabajos desde agosto y hasta
tres cambios cada uno, era lo que más pulsaciones se llevaba de toda la
app. Y cuando el laboratorio devolvía una tanda de diez, eran treinta
pulsaciones.

Aquí está la parte que no es pantalla: cuál es el paso siguiente, qué
impide darlo, y qué trabajos de cada laboratorio se pueden avanzar
juntos.
"""

PENDIENTE = "Pendiente de enviar"
EN_LAB = "En Laboratorio"
RECIBIDO = "Recibido en Óptica"
ENTREGADO = "Entregado"
FLUJO = (PENDIENTE, EN_LAB, RECIBIDO, ENTREGADO)

SIN_LAB = "NO ASIGNADO"


def estado_de(trabajo):
    """El estado del trabajo. Sin estado (filas migradas) es pendiente."""
    est = str((trabajo or {}).get("estado_lab") or "").strip()
    return est if est in FLUJO else PENDIENTE


def siguiente_estado(estado):
    """El paso siguiente, o None si ya se entregó."""
    if estado not in FLUJO or estado == ENTREGADO:
        return None
    return FLUJO[FLUJO.index(estado) + 1]


def laboratorio_de(trabajo):
    lab = str((trabajo or {}).get("laboratorio") or "").strip().upper()
    return lab if lab and lab != SIN_LAB else None


def problema_nombre_laboratorio(nombre):
    """Por qué lo escrito no sirve como laboratorio nuevo, o None.

    El desplegable deja escribir uno nuevo, y así entró «0» al catálogo
    y quedó como el laboratorio de un trabajo. Un nombre de verdad tiene
    al menos dos letras."""
    t = str(nombre or "").strip()
    if not t or t.upper() == SIN_LAB:
        return None
    if sum(c.isalpha() for c in t) < 2:
        return f"«{t}» no parece un laboratorio: escribe su nombre."
    return None


def texto_avanzar(trabajo):
    """Lo que dice el botón: el paso que se va a dar, en palabras."""
    sig = siguiente_estado(estado_de(trabajo))
    if sig == EN_LAB:
        lab = laboratorio_de(trabajo)
        return f"→ Enviar a {lab}" if lab else "→ Enviar al laboratorio"
    if sig == RECIBIDO:
        return "→ Llegó a la óptica"
    if sig == ENTREGADO:
        saldo = _entero(trabajo.get("saldo"))
        return "→ Entregar sin cobrar el saldo" if saldo > 0 else "→ Entregar"
    return None


def problema_para_avanzar(trabajo):
    """Por qué no se puede dar el paso siguiente, o None."""
    sig = siguiente_estado(estado_de(trabajo))
    if sig is None:
        return "Este trabajo ya está entregado."
    if sig == EN_LAB and not laboratorio_de(trabajo):
        return "Elige primero a qué laboratorio va."
    return None


def es_migrado(trabajo):
    """Los trabajos del registro antiguo entraron con el estado que
    tuvieran el día del volcado y nadie los va a mover uno a uno: no
    entran en las listas para avanzar en lote."""
    return str((trabajo or {}).get("origen") or "").upper() == "LEGADO"


def agrupar_por_laboratorio(trabajos, estado):
    """
    {laboratorio: [trabajos]} de los que están en `estado` y tienen
    laboratorio asignado, sin los migrados. Es la tanda que llega o sale
    junta.
    """
    grupos = {}
    for t in trabajos:
        if es_migrado(t) or estado_de(t) != estado:
            continue
        lab = laboratorio_de(t)
        if not lab:
            continue
        grupos.setdefault(lab, []).append(t)
    return dict(sorted(grupos.items()))


# Cuántos días puede llevar un trabajo, contando desde la venta, antes
# de que se le pregunte por él. Antes había un solo límite, 60 días sin
# entregar, y en diciembre de 2026 de los 10 trabajos parados de verdad
# solo avisaba de uno. Cada paso tiene su ritmo: enviarlo al laboratorio
# es cosa de días; el laboratorio tarda, como mucho, un par de semanas.
LIMITE_PARADO = {PENDIENTE: 7, EN_LAB: 15, RECIBIDO: 15}


def trabajo_parado(trabajo, dias):
    """
    Si el trabajo lleva demasiado en su paso, (paso, sello) o None. El
    sello es la etiqueta corta de la tarjeta: SIN ENVIAR, ESPERANDO
    ABONO, EN EL LABORATORIO o SIN RECOGER.

    `dias` son los días desde la venta (dias_abierto). Los migrados no
    cuentan: entraron con el estado del día del volcado y nadie los va a
    mover uno a uno.
    """
    if es_migrado(trabajo) or dias is None:
        return None
    paso = estado_de(trabajo)
    limite = LIMITE_PARADO.get(paso)
    if limite is None or dias <= limite:
        return None
    if paso == PENDIENTE:
        entrega = str(trabajo.get("fecha_entrega") or "").upper()
        if _entero(trabajo.get("saldo")) > 0 and "ABONO" in entrega:
            return paso, "ESPERANDO ABONO"
        return paso, "SIN ENVIAR"
    if paso == EN_LAB:
        return paso, "EN EL LABORATORIO"
    return paso, "SIN RECOGER"


def _entero(valor):
    try:
        return int(round(float(valor or 0)))
    except (TypeError, ValueError):
        return 0
