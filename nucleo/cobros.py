"""
Corregir o anular un cobro de saldo.

Un cobro de saldo (pagos_saldos) solo se podía crear. Si se anotaba con
el valor o la forma de pago equivocados, o en la factura que no era, no
había arreglo sin tocar la base a mano. En los 99 cobros desde agosto
no ha pasado; esto es para el día en que pase.

Un cobro y su factura van atados: cobrar sube el abono de la venta y
baja su saldo. Corregirlo o anularlo tiene que mover las dos cosas a la
vez -- igual que Pagos a Laboratorios mueve el gasto enlazado a cada
abono --, o el saldo de la factura dejaría de cuadrar con lo cobrado.

Un cobro anulado se queda en la base, para saber que existió y quién lo
deshizo, pero deja de contar en todas las sumas: el cuadre del día, el
balance del mes y la reconstrucción del abono inicial de cada venta.
"""


def cobros_vigentes(filas):
    """Los cobros que cuentan: fuera los anulados.

    La fila tiene que traer 'estado' para poder saberlo. Mientras la
    columna no exista en la base, todos se toman por vigentes, que es lo
    que eran.
    """
    return [c for c in filas
            if str(c.get("estado") or "ACTIVO").strip().upper() != "ANULADO"]


def _entero(valor):
    try:
        return int(round(float(valor or 0)))
    except (TypeError, ValueError):
        return 0


def ajuste_de_venta(venta, monto_antes, monto_despues):
    """
    Cómo quedan el abono y el saldo de la venta si el cobro pasa de
    `monto_antes` a `monto_despues` (0 para anularlo).

    Devuelve (cambios, problema): cambios es {"abono", "saldo"} listo para
    el UPDATE, o None si no se puede, y problema dice por qué.
    """
    if str(venta.get("estado") or "").upper() == "ANULADA":
        return None, ("La factura está anulada: sus cobros ya no se tocan. "
                      "Lo pagado se devolvió al anularla.")
    if monto_despues < 0:
        return None, "El valor del cobro no puede ser negativo."
    diferencia = _entero(monto_despues) - _entero(monto_antes)
    total = _entero(venta.get("total"))
    abono = _entero(venta.get("abono")) + diferencia
    if abono > total:
        return None, (f"Con ese valor se cobraría más que el total de la factura "
                      f"(${total:,.0f}).".replace(",", "."))
    if abono < 0:
        return None, "Con ese valor el abono de la factura quedaría negativo."
    return {"abono": abono, "saldo": total - abono}, None


def recargo_de(monto, metodo, pct, metodos_con_recargo):
    """La comisión del cobro, con la misma cuenta que al cobrarlo."""
    if metodo not in metodos_con_recargo or not pct:
        return 0
    return int(round(_entero(monto) * (float(pct) / 100.0)))
