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
                "fecha_nacimiento", "tipo_documento", "sexo", "estado_civil",
                "cod_municipio_residencia")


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


# ---------------------------------------------------------------------
# Unir fichas repetidas
# ---------------------------------------------------------------------
# La misma persona registrada con dos documentos: en diciembre de 2026
# había 30 nombres completos así, 14 con la cédula cambiada en 1 o 2
# cifras. Su historial quedó partido en dos fichas. Aquí, la parte que no
# es pantalla: qué grupos mostrar, cuál proponer conservar y qué datos de
# la ficha que se borra hay que pasar a la que queda.

from itertools import combinations  # noqa: E402

from nucleo.nombres import cifras_distintas, normalizar_texto_busqueda  # noqa: E402

CAMPOS_QUE_SE_PASAN = ("celular", "direccion", "ocupacion", "edad", "fecha_nacimiento",
                       "tipo_documento", "sexo", "estado_civil", "cod_municipio_residencia",
                       "zona_residencia")


def _vacio(campo, valor):
    if campo == "celular":
        return not solo_digitos(valor)
    if campo == "fecha_nacimiento":
        return _fecha(valor) is None
    return not _texto(valor)


def grupos_de_fichas_repetidas(pacientes, distintas=()):
    """
    Grupos de fichas con el mismo nombre completo y distinto documento.

    `distintas` son las claves («doc1|doc2», ordenadas) de los grupos que
    alguien ya marcó como personas distintas: no vuelven a salir, salvo
    que aparezca una ficha nueva con ese nombre (la clave cambia).
    Primero los más claros: cédula casi igual y mismo celular.
    """
    por_nombre = {}
    for p in pacientes or []:
        nombre = normalizar_texto_busqueda(p.get("nombre_completo"))
        doc = str(p.get("documento") or "").strip().upper()
        if len(nombre.split()) < 2 or not doc:
            continue
        por_nombre.setdefault(nombre, {})[doc] = p
    distintas = set(distintas or ())
    grupos = []
    for nombre, fichas in por_nombre.items():
        if len(fichas) < 2:
            continue
        docs = sorted(fichas)
        clave = "|".join(docs)
        if clave in distintas:
            continue
        parecido = False
        for a, b in combinations(docs, 2):
            dif = cifras_distintas(a, b)
            if dif is not None and dif <= 2:
                parecido = True
        celulares = [solo_digitos(fichas[d].get("celular")) for d in docs]
        celulares = [c for c in celulares if c]
        grupos.append({
            "nombre": nombre, "clave": clave, "documentos": docs,
            "fichas": [fichas[d] for d in docs],
            "parecido": parecido,
            "mismo_celular": len(celulares) != len(set(celulares)),
        })
    grupos.sort(key=lambda g: (not (g["parecido"] and g["mismo_celular"]),
                               not g["parecido"], not g["mismo_celular"], g["nombre"]))
    return grupos


def proponer_documento(documentos, actividad):
    """
    El documento que se propone conservar: el que tiene más historias y
    facturas; a igualdad, el de actividad más reciente. `actividad` es
    {documento: (cuántas, fecha_iso_más_reciente)}.
    """
    return max(documentos, key=lambda d: (actividad.get(d, (0, ""))[0],
                                          actividad.get(d, (0, ""))[1] or ""))


def datos_de_la_otra_ficha(conservar, eliminar):
    """
    Lo que la ficha que se queda no tiene y la que se borra sí. Sin
    esto, unir dos fichas perdía el celular o la fecha de nacimiento que
    solo estaban en la que se borraba.
    """
    out = {}
    for campo in CAMPOS_QUE_SE_PASAN:
        if _vacio(campo, conservar.get(campo)) and not _vacio(campo, eliminar.get(campo)):
            valor = eliminar.get(campo)
            out[campo] = _fecha(valor).isoformat() if campo == "fecha_nacimiento" else valor
    if not conservar.get("habeas_data") and eliminar.get("habeas_data"):
        out["habeas_data"] = True
        out["habeas_data_fecha"] = eliminar.get("habeas_data_fecha")
    return out
