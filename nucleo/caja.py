"""
El cierre de caja: contar la gaveta al final del día y compararla.

La Caja calculaba cuánto efectivo DEBERÍA haber (base + ventas y cobros
en efectivo − gastos diarios en efectivo), pero no había dónde anotar
cuánto HABÍA de verdad al cerrar. Un faltante de $20.000 un martes no
quedaba en ningún sitio, y al mes nadie se acordaba de él.

Aquí está la parte que no es pantalla, para poder probarla sola:

  · si lo contado cuadra, sobra o falta, dicho en pesos;
  · las explicaciones que se pueden ver sin adivinar: los gastos
    MENSUALES no se restan del cuadre diario, así que si se pagaron con
    billetes de la gaveta, la gaveta tiene justo eso de menos.
"""

from nucleo.formato import format_currency_co

CUADRA, SOBRA, FALTA = "cuadra", "sobra", "falta"


def resultado_arqueo(esperado, contado):
    """(estado, diferencia) de contar la gaveta.

    diferencia = contado − esperado: positiva si sobra, negativa si falta.
    Se compara en pesos enteros: el efectivo no tiene centavos.
    """
    dif = int(round(float(contado or 0))) - int(round(float(esperado or 0)))
    if dif == 0:
        return CUADRA, 0
    return (SOBRA if dif > 0 else FALTA), dif


def pistas_de_la_diferencia(diferencia, mensuales_efectivo=0, gastos_otro_metodo=0):
    """Lo que puede explicar un faltante, sin inventar.

    mensuales_efectivo: suma de los gastos MENSUALES del día pagados en
      efectivo. No se restan del cuadre diario (van al balance del mes),
      pero si salieron de la gaveta, la gaveta tiene eso de menos.
    gastos_otro_metodo: gastos DIARIOS del día anotados con una forma de
      salida que no es efectivo. Si en verdad se pagaron con billetes de
      la gaveta, explican un faltante de ese tamaño.

    Devuelve una lista de frases cortas (vacía si cuadra o sobra).
    """
    if diferencia >= 0:
        return []
    falta = -diferencia
    pistas = []
    if mensuales_efectivo:
        if falta == mensuales_efectivo:
            pistas.append(f"El faltante es justo lo de los gastos mensuales pagados hoy "
                          f"en efectivo (${format_currency_co(mensuales_efectivo)}). Si "
                          f"ese dinero salió de la gaveta, la caja cuadra.")
        else:
            pistas.append(f"Hoy hubo ${format_currency_co(mensuales_efectivo)} en gastos "
                          f"mensuales pagados en efectivo, que este cuadre no resta. Si "
                          f"salieron de la gaveta, cuentan en esta diferencia.")
    if gastos_otro_metodo and falta == gastos_otro_metodo:
        pistas.append(f"El faltante es justo lo de los gastos de hoy anotados como "
                      f"Nequi, Daviplata u otro medio (${format_currency_co(gastos_otro_metodo)}). "
                      f"¿Se pagó alguno con billetes de la gaveta?")
    return pistas
