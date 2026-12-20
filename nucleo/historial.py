"""
Qué había antes de cada corrección.

Cada corrección dejaba quién y cuándo (modificado_por, modificado_fecha),
pero no el valor anterior. Si alguien cambiaba un gasto de 50.000 a
5.000, quedaba su nombre y los 50.000 desaparecían sin rastro. En un
negocio donde varias personas tocan la caja, eso es no poder revisar un
descuadre.

Ahora cada corrección deja, en la tabla historial_cambios, una fila por
campo cambiado: qué tabla, qué registro, qué campo, antes, después,
quién y cuándo. Aquí está la parte que no toca la base: calcular esas
filas a partir de la fila de antes y lo que se va a escribir.
"""

# Lo que no se anota: el propio sello de auditoría (cambia siempre y no
# es un dato) y las columnas internas.
NO_SE_ANOTAN = {"modificado_por", "modificado_fecha",
                # El hash de una contraseña nunca va al historial.
                "hash"}


def _texto(valor):
    """El valor como texto para guardarlo. None se queda en None: vacío
    y «no había nada» son lo mismo para quien lo lea."""
    if valor is None:
        return None
    if isinstance(valor, float) and valor.is_integer():
        valor = int(valor)
    texto = str(valor).strip()
    return texto or None


def _igual(a, b):
    """¿Es el mismo valor? 15000, 15000.0 y '15000' lo son; 'Efectivo'
    y 'EFECTIVO' no, porque eso también es un cambio que alguien hizo."""
    ta, tb = _texto(a), _texto(b)
    if ta == tb:
        return True
    try:
        return ta is not None and tb is not None and float(ta) == float(tb)
    except ValueError:
        return False


def filas_de_historial(tabla, registro, antes, escrito, quien, cuando_iso):
    """
    Una fila por campo que cambia de verdad.

    `antes` es la fila tal como estaba; `escrito`, lo que se le manda al
    UPDATE. Lo que se manda igual que estaba no se anota: guardar sin
    cambiar nada no deja historia.
    """
    filas = []
    for campo, nuevo in (escrito or {}).items():
        if campo in NO_SE_ANOTAN:
            continue
        viejo = (antes or {}).get(campo)
        if _igual(viejo, nuevo):
            continue
        filas.append({
            "tabla": tabla,
            "registro": str(registro),
            "campo": campo,
            "antes": _texto(viejo),
            "despues": _texto(nuevo),
            "quien": quien,
            "cuando": cuando_iso,
        })
    return filas
