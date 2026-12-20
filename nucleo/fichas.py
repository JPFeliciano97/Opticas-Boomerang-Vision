"""
Corregir la ficha de un paciente desde el mostrador.

La ficha solo se podía editar en Consultorio, y a Consultorio entran los
doctores. Desde el mostrador, quien atiende no podía cambiar un celular
ni una dirección: solo editando una de las 10 últimas facturas, y de
rebote. Y hay mucho que completar: de 2.909 fichas, 208 no tienen
celular y solo 99 tienen fecha de nacimiento -- que es de donde sale la
lista de cumpleaños del CRM.

Aquí está la parte que no es pantalla:

  · qué campos cambiaron DE VERDAD, con el mismo criterio con que se
    guardan (mayúsculas, espacios, solo dígitos en el celular);
  · qué no se deja guardar.

El documento no se edita aquí: cambiarlo arrastra historias y facturas,
y tiene su propia herramienta (corregir_documento_paciente).
"""
import re
from datetime import date

CAMPOS_FICHA = ("nombre_completo", "celular", "direccion", "ocupacion",
                "fecha_nacimiento")


def _texto(valor):
    return " ".join(str(valor or "").split()).upper()


def solo_digitos(valor):
    return re.sub(r"\D", "", str(valor or ""))


def _fecha(valor):
    """date, o None. La base la devuelve como texto 'AAAA-MM-DD'."""
    if valor in (None, ""):
        return None
    if isinstance(valor, date):
        return valor
    try:
        return date.fromisoformat(str(valor)[:10])
    except ValueError:
        return None


def _normal(campo, valor):
    if campo == "celular":
        return solo_digitos(valor)
    if campo == "fecha_nacimiento":
        return _fecha(valor)
    return _texto(valor)


def cambios_de_ficha(original, propuesto):
    """
    Solo lo que cambió, ya en la forma en que se guarda.

    Devuelve {} si no hay nada que guardar: así no se deja un «modificado
    por» a quien solo abrió la ficha y le dio a guardar. Un campo vaciado
    a propósito sí es un cambio (se guarda como None): en este editor la
    persona ve lo que había antes de borrarlo.
    """
    cambios = {}
    for campo in CAMPOS_FICHA:
        if campo not in propuesto:
            continue
        nuevo = _normal(campo, propuesto[campo])
        if nuevo != _normal(campo, original.get(campo)):
            if campo == "fecha_nacimiento":
                cambios[campo] = nuevo.isoformat() if nuevo else None
            else:
                cambios[campo] = nuevo or None
    return cambios


def problema_en_ficha(propuesto, hoy):
    """Por qué no se puede guardar la ficha, o None."""
    if not _texto(propuesto.get("nombre_completo")):
        return "El nombre no puede quedar vacío."
    cel = solo_digitos(propuesto.get("celular"))
    # 10 dígitos un celular, 7 un fijo; con el 57 delante, 12. Un número
    # de otro largo casi siempre es una cédula pegada en la casilla.
    if cel and not (len(cel) in (7, 10) or (len(cel) == 12 and cel.startswith("57"))):
        return (f"El celular tiene {len(cel)} dígitos. Un celular tiene 10 "
                f"(o 7 si es un fijo).")
    nac = _fecha(propuesto.get("fecha_nacimiento"))
    if nac and nac > hoy:
        return "La fecha de nacimiento no puede ser posterior a hoy."
    if nac and nac.year < 1900:
        return "La fecha de nacimiento no parece correcta."
    return None


# Lo que la ficha necesita para que el CRM funcione: el celular, para
# escribirle; la fecha de nacimiento, para la lista de cumpleaños.
CAMPOS_PARA_COMPLETAR = (("celular", "el celular"),
                         ("fecha_nacimiento", "la fecha de nacimiento"))


def lo_que_falta(paciente):
    """
    Los campos de CAMPOS_PARA_COMPLETAR que la ficha no tiene, en orden.

    Un celular «N/A» o con solo guiones cuenta como vacío: es lo que
    quedó de las fichas migradas.
    """
    falta = []
    for campo, _ in CAMPOS_PARA_COMPLETAR:
        valor = paciente.get(campo)
        vacio = (not solo_digitos(valor)) if campo == "celular" else _fecha(valor) is None
        if vacio:
            falta.append(campo)
    return falta
