"""
Corregir un gasto de caja ya guardado.

Hasta ahora, de un gasto registrado solo se podía cambiar el tipo
(diario o mensual) y la categoría. Un concepto mal escrito, un valor
con un cero de más, una forma de salida equivocada o un gasto anotado
el día que no era se quedaban así para siempre: lo único que se podía
hacer era marcarlo «NO ES UN GASTO» y volver a crearlo.

Aquí está la parte que no es pantalla, para poder probarla sola:

  · qué campos cambiaron DE VERDAD -- guardar sin tocar nada no escribe
    nada, ni deja un «modificado por» que no corresponde;
  · mover un gasto de día conservando su hora, que es la que decide en
    qué lugar sale dentro de los movimientos del cuadre;
  · qué campos no se pueden tocar desde Caja cuando el gasto nació de un
    pago a laboratorio.
"""
from datetime import datetime, timedelta, timezone

TZ_CO = timezone(timedelta(hours=-5))

# Un gasto que nació de un pago a laboratorio está atado a ese pago: el
# pago guarda el id del gasto (pagos_laboratorio.id_gasto). Si desde
# Caja se cambiara el valor, el pago diría una cosa y el gasto otra, y
# la deuda con el laboratorio dejaría de cuadrar con lo que salió de
# caja. Esos tres campos se corrigen desde «Pagos a Laboratorios», que
# mueve el pago y el gasto a la vez. El concepto, el tipo y la
# categoría no afectan a esa cuenta y se pueden cambiar desde aquí.
CAMPOS_DEL_PAGO_LAB = ("monto", "metodo_pago", "fecha_gasto")

# Los campos que se pueden corregir, en el orden en que se enseñan.
CAMPOS_EDITABLES = ("descripcion", "monto", "metodo_pago", "fecha_gasto",
                    "tipo_gasto", "categoria_gasto")


def fecha_co(fecha_iso_str):
    """El timestamp de la base como datetime en hora Colombia, o None."""
    if not fecha_iso_str:
        return None
    try:
        dt = datetime.fromisoformat(str(fecha_iso_str).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_CO)
    return dt.astimezone(TZ_CO)


def mover_a_fecha(fecha_iso_str, nueva_fecha):
    """
    El mismo gasto en otro DÍA, a la misma hora.

    Solo se cambia el día. La hora se conserva porque es la que ordena
    los movimientos del cuadre: un gasto de las 9 de la mañana anotado
    el día equivocado tiene que salir a las 9 en el día bueno, no a
    medianoche. La cuenta se hace en hora Colombia; hacerla sobre el
    texto en UTC que devuelve la base movería de día los gastos de
    después de las 7 de la noche.
    """
    dt = fecha_co(fecha_iso_str)
    if dt is None:
        dt = datetime(nueva_fecha.year, nueva_fecha.month, nueva_fecha.day,
                      12, 0, tzinfo=TZ_CO)
    return dt.replace(year=nueva_fecha.year, month=nueva_fecha.month,
                      day=nueva_fecha.day).isoformat()


def _normal(campo, valor):
    """Lo que cuenta como «el mismo valor» para cada campo."""
    if campo == "descripcion":
        return " ".join(str(valor or "").split()).upper()
    if campo == "monto":
        try:
            return int(round(float(valor or 0)))
        except (TypeError, ValueError):
            return None
    if campo in ("metodo_pago", "tipo_gasto", "categoria_gasto"):
        return str(valor or "").strip().upper()
    if campo == "fecha_gasto":
        # Dos textos distintos pueden ser el mismo instante ('...Z' y
        # '...-05:00'): se comparan como instantes, no como texto.
        dt = fecha_co(valor)
        return dt.isoformat() if dt else str(valor or "")
    return valor


def cambios_de_gasto(original, propuesto, bloqueados=()):
    """
    Solo lo que cambió de verdad, listo para el UPDATE.

    Devuelve {} si no hay nada que guardar. Los campos de `bloqueados`
    nunca entran, aunque vengan distintos: es la segunda barrera, por si
    la pantalla dejara pasar algo que no debía.
    """
    cambios = {}
    for campo in CAMPOS_EDITABLES:
        if campo in bloqueados or campo not in propuesto:
            continue
        if _normal(campo, propuesto[campo]) != _normal(campo, original.get(campo)):
            nuevo = propuesto[campo]
            if campo == "descripcion":
                nuevo = _normal(campo, nuevo)
            elif campo == "monto":
                nuevo = _normal(campo, nuevo)
            cambios[campo] = nuevo
    return cambios


def problema_al_corregir(propuesto, hoy):
    """
    Por qué no se puede guardar la corrección, o None si se puede.

    Las mismas reglas que al registrar un gasto nuevo, más una: un gasto
    no puede tener fecha de mañana. La caja de un día que no ha llegado
    no existe.
    """
    if not _normal("descripcion", propuesto.get("descripcion")):
        return "El concepto no puede quedar vacío."
    monto = _normal("monto", propuesto.get("monto"))
    if not monto or monto <= 0:
        return "El valor tiene que ser mayor que cero."
    dt = fecha_co(propuesto.get("fecha_gasto"))
    if dt is not None and dt.date() > hoy:
        return "La fecha no puede ser posterior a hoy."
    return None
