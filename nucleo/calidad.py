"""
Control de calidad de los lentes que llegan del laboratorio.

Antes de entregar unas gafas se comprueba que el lente es el que se
pidió: la fórmula de cada ojo, la adición, el centrado, la altura, los
tratamientos y el estado del lente y la montura. El formato deja
constancia de eso, con el registro sanitario del lente y su lote, que
es lo que permite rastrear un lente defectuoso hasta el laboratorio
(Decreto 1030 de 2007, Resolución 4396 de 2008, Resolución 4816 de 2008).

Casi todo sale solo de lo que ya está guardado: la fórmula (Consultorio
o factura), el laboratorio, la orden, el registro sanitario (uno por
laboratorio, en Configuración). Lo único que se escribe es el lote.
"""
from nucleo.direccion import dia

CUMPLE = "CUMPLE"
NO_CUMPLE = "NO CUMPLE"

# Lo que se comprueba en cada trabajo, en el orden del formato.
PUNTOS_VERIFICADOS = (
    "Potencia esférica de cada ojo",
    "Cilindro y eje de cada ojo",
    "Adición",
    "Distancia pupilar y centrado",
    "Altura focal",
    "Tratamientos y filtros pedidos",
    "Lentes y montura sin rayas, grietas ni defectos",
)


def problema_control(resultado, lote, motivo):
    """Por qué no se puede guardar el control, o None."""
    if resultado == CUMPLE and not str(lote or "").strip():
        return "Escribe el lote del lente: es lo único que no está en el sistema."
    if resultado == NO_CUMPLE and not str(motivo or "").strip():
        return "Escribe qué no cumple, para el laboratorio y para el registro."
    if resultado not in (CUMPLE, NO_CUMPLE):
        return "Resultado desconocido."
    return None


def ultimo_por_factura(registros):
    """{numero_factura: el control más reciente de ese trabajo}."""
    out = {}
    for r in sorted(registros or [], key=lambda r: (str(r.get("fecha") or ""), r.get("id") or 0)):
        out[str(r.get("numero_factura"))] = r
    return out


def indicadores(registros, entregados):
    """
    De los trabajos `entregados` (números de factura), cuántos tienen un
    control que CUMPLE, y los rechazos por laboratorio y motivo.
    """
    ultimo = ultimo_por_factura(registros)
    con_control = [f for f in entregados if (ultimo.get(str(f)) or {}).get("resultado") == CUMPLE]
    rechazos = {}
    for r in registros or []:
        if r.get("resultado") == NO_CUMPLE:
            lab = str(r.get("laboratorio") or "SIN LABORATORIO").upper()
            rechazos.setdefault(lab, []).append(str(r.get("motivo") or "").strip())
    return {"entregados": len(entregados), "con_control": len(con_control),
            "sin_control": [f for f in entregados if f not in con_control],
            "rechazos": rechazos}


def en_el_periodo(registros, inicio, fin):
    """Los controles hechos entre `inicio` (incluido) y `fin` (excluido)."""
    return [r for r in registros or [] if dia(r.get("fecha")) and inicio <= dia(r.get("fecha")) < fin]
