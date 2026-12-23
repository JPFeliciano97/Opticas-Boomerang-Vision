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

# Para lo que se registró en gastos pero no es un gasto: el saldo del día
# anotado por error, un duplicado, una nota. Borrar la fila perdería el
# rastro de lo que pasó, así que se marca y no entra en ninguna cuenta. La
# fila sigue ahí para quien vaya a mirar por qué las cuentas de ese día
# no cuadran.
CATEGORIA_NO_CONTABLE = "NO ES UN GASTO"

# Lo que se le devuelve a un paciente al anular su factura. Es dinero que
# SALE de la caja -- el cuadre lo resta --, pero no es un gasto del
# negocio: la venta ya no cuenta como facturada, así que contarla además
# como gasto restaría dos veces lo mismo. La analítica la deja fuera.
#
# NO es la misma que «DEVOLUCIONES A CLIENTES», que ya existía: esa es
# devolver parte de una venta que SIGUE en pie (un descuento después, un
# reembolso parcial). Ahí la venta cuenta como facturada y la devolución
# tiene que restar como gasto. Son 43 del cuaderno, de 2017 a 2025.
CATEGORIA_DEVOLUCION = "DEVOLUCIÓN POR ANULACIÓN"


def gastos_vigentes(filas):
    """
    Los gastos que no están anulados.

    Un gasto anulado se queda en la base -- para saber que existio y quien
    lo deshizo -- pero no es dinero que salio. Se filtra aqui y no en cada
    suma: olvidarlo en una sola daria cifras que no cuadran entre si.

    OJO: la fila tiene que traer la columna 'estado'. Sin ella todos
    parecen activos y los anulados se cuelan en la suma. Pasaba en el
    balance de Gastos Mensuales, que pedía solo 'monto'.
    """
    return [g for g in filas
            if str(g.get("estado") or "ACTIVO").upper() != "ANULADO"]


def gastos_que_cuentan(filas):
    """
    Los gastos que son dinero que salió: ni anulados, ni «NO ES UN GASTO».

    Es lo que tiene que sumar el cuadre de caja. Antes el cuadre usaba
    gastos_vigentes y un gasto anotado por error y marcado «NO ES UN
    GASTO» se seguía restando de la gaveta: la analítica lo ignoraba y el
    cuadre no. Medido en la base: 90.000 en efectivo de menos en un día
    de diciembre.

    No es lo que tiene que enseñar la lista de «Corregir gastos»: ahí
    tienen que seguir apareciendo, o una marca puesta por error ya no se
    podría quitar. Para esa lista, gastos_vigentes.
    """
    return [g for g in gastos_vigentes(filas)
            if str(g.get("categoria_gasto") or "").strip().upper() != CATEGORIA_NO_CONTABLE]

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


# ---------------------------------------------------------------------
# La devolución al anular una factura
# ---------------------------------------------------------------------
# Anular una factura es devolverle el dinero al paciente. Antes, anular
# solo cambiaba el estado: el cuadre dejaba de contar esa venta, así que
# el día en que se vendió perdía una entrada que sí ocurrió, y el día en
# que se devolvió el dinero no quedaba ninguna salida. Ahora la venta
# sigue contando el día en que entró y la devolución sale el día en que
# se hace. Los dos cuadres dicen la verdad.

def metodo_de_devolucion(venta, permitidos):
    """
    La forma de pago que se propone para devolver.

    La misma con la que pagó, si el negocio puede devolver por ahí. Si
    pagó con ADDI o CODENSA (créditos al cliente, no una caja del
    negocio), se propone efectivo y quien anula lo cambia si hace falta.
    """
    pago = str(venta.get("metodo_pago") or "").strip().upper()
    return pago if pago in permitidos else "EFECTIVO"


def problema_devolucion(monto, abonado):
    """Por qué no se puede devolver ese importe, o None."""
    if monto is None or monto < 0:
        return "El valor a devolver no puede ser negativo."
    if monto > abonado:
        return ("No se puede devolver más de lo que el paciente pagó "
                f"(${abonado:,.0f}).".replace(",", "."))
    return None


def fila_devolucion(venta, monto, metodo, momento_iso, numero_visible):
    """
    La salida de caja de la devolución, lista para insertar en gastos.

    Diaria: sale de la gaveta hoy, y el cuadre de hoy la tiene que restar.
    El concepto lleva el número de factura para encontrarla desde Caja.
    """
    titular = " ".join(str(venta.get("titular_nombre") or "").split()).upper()
    concepto = f"DEVOLUCIÓN FAC #{numero_visible}"
    if titular:
        concepto += f" - {titular}"
    return {
        "descripcion": concepto,
        "monto": int(monto),
        "metodo_pago": metodo,
        "fecha_gasto": momento_iso,
        "tipo_gasto": "DIARIO",
        "categoria_gasto": CATEGORIA_DEVOLUCION,
    }


# ---------------------------------------------------------------------
# Pagos fijos del mes pasado que este mes aún no aparecen
# ---------------------------------------------------------------------
# El arriendo, los servicios, las cuotas: se pagan cada mes, con el mismo
# concepto. Si el del mes pasado no aparece en este, o falta pagarlo o se
# anotó con otro nombre. La nómina no entra: se paga a trozos y con
# nombres que cambian, y saldría siempre.
CATEGORIAS_FIJAS = ("ARRIENDO Y ADMINISTRACION", "ARRIENDO APTO",
                    "SERVICIOS PUBLICOS", "OBLIGACIONES FINANCIERAS")


def _concepto(g):
    return " ".join(str(g.get("descripcion") or "").split()).upper()


def fijos_sin_pagar(gastos_anteriores, gastos_este_mes, categorias=CATEGORIAS_FIJAS):
    """
    [(concepto, monto, categoría, 'AAAA-MM')] de los pagos fijos de los
    meses anteriores que se pasen (los dos últimos, para que entren los
    recibos que llegan cada dos meses, como la luz) cuyo concepto no
    aparece en ningún gasto de este mes. El monto y el mes son los de la
    última vez que se pagó.

    Se compara el concepto tal cual (en mayúsculas y sin espacios de más),
    sea el gasto diario o mensual. De los anteriores, solo los que cuentan
    (ni anulados ni «NO ES UN GASTO»).
    """
    este = {_concepto(g) for g in gastos_que_cuentan(gastos_este_mes)}
    ultimo = {}     # concepto -> (mes, monto del mes, categoría)
    for g in gastos_que_cuentan(gastos_anteriores):
        cat = str(g.get("categoria_gasto") or "").upper()
        con = _concepto(g)
        if cat not in categorias or not con or con in este:
            continue
        _f = fecha_co(g.get("fecha_gasto"))      # en hora Colombia, no UTC
        mes = _f.strftime("%Y-%m") if _f else str(g.get("fecha_gasto") or "")[:7]
        m_prev, monto_prev, _ = ultimo.get(con, ("", 0, cat))
        if mes > m_prev:
            ultimo[con] = (mes, int(float(g.get("monto") or 0)), cat)
        elif mes == m_prev:
            ultimo[con] = (mes, monto_prev + int(float(g.get("monto") or 0)), cat)
    return sorted(((c, m, cat, mes) for c, (mes, m, cat) in ultimo.items()), key=lambda x: -x[1])
