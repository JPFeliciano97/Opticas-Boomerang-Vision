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
import re

from nucleo.direccion import dia
from nucleo.formato import formatear_entrega, formatear_numero_factura_display
from nucleo.graduaciones import format_add, format_rx_ui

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


# ---------------------------------------------------------------------
# El formato de control de calidad (Dirección Científica): una fila por
# trabajo, con las columnas que pide la óptica.
# ---------------------------------------------------------------------

# Los materiales del lente más comunes, para elegir (se puede escribir otro).
MATERIALES = ("Policarbonato", "CR-39", "1.60", "1.67", "1.74")

# Como lo escriben las facturas: «LENTES POLY AR», «CR BLANCO», «1,60».
# Un índice se busca suelto: «1.600.000» es un precio, no un 1.60.
_PISTAS_MATERIAL = (
    ("Policarbonato", re.compile(r"\bPOLY\b|POLICARB")),
    ("CR-39", re.compile(r"\bCR\b|\bCR-?\s?39\b")),
    ("1.60", re.compile(r"(?<![\d.,])1[.,]60?(?![\d]|[.,]\d)")),
    ("1.67", re.compile(r"(?<![\d.,])1[.,]67(?![\d]|[.,]\d)")),
    ("1.74", re.compile(r"(?<![\d.,])1[.,]74(?![\d]|[.,]\d)")),
)

# El lente está en la óptica: ya se puede revisar y aprobar.
ESTADOS_CON_LENTE = ("Recibido en Óptica", "Entregado")


def material_de_descripcion(descripcion):
    """
    El material que dice la factura, o None si no dice ninguno o dice
    más de uno (entonces no se adivina).
    """
    texto = str(descripcion or "").upper()
    hallados = [m for m, patron in _PISTAS_MATERIAL if patron.search(texto)]
    return hallados[0] if len(hallados) == 1 else None


def control_abierto(control):
    """
    El control que se completa o se corrige en vez de abrir uno nuevo: el
    último del trabajo, salvo que sea un rechazo (el lente volvió al
    laboratorio y el que llegue es otro). Un control sin resultado es el
    lote o el material anotados antes de revisar.
    """
    return control if control and control.get("resultado") != NO_CUMPLE else None


def problema_aprobar(estado_lab, lote):
    """Por qué un trabajo no se puede aprobar todavía, o None."""
    if estado_lab not in ESTADOS_CON_LENTE:
        return "el lente todavía no ha llegado del laboratorio"
    if not str(lote or "").strip():
        return "falta el lote del lente"
    return None


def formula_solicitada(venta):
    """'OD -1.00 -0.50 x 180° / OI -1.25 / ADD +2.00', la de la factura."""
    partes = [f"OD {format_rx_ui(venta.get('rx_final_od') or '')}",
              f"OI {format_rx_ui(venta.get('rx_final_oi') or '')}"]
    add = format_add(venta.get("adicion"))
    if add:
        partes.append(f"ADD {add}")
    return " / ".join(partes)


def lensometria_de(control, formula):
    """La lensometría guardada, o la fórmula solicitada si no se corrigió."""
    return str((control or {}).get("lensometria") or "").strip() or formula


def lensometria_a_guardar(escrita, formula):
    """
    Lo que se guarda de la lensometría: None si es la misma fórmula (o se
    dejó vacía), para que siga a la fórmula; el texto, si difiere.
    """
    texto = " ".join(str(escrita or "").split())
    igual = texto.upper() == " ".join(str(formula or "").split()).upper()
    return None if not texto or igual else texto


def fila_formato(venta, control, registro_lab):
    """
    La fila de un trabajo en el formato. Fecha de ingreso: la de la venta;
    de salida: la de entrega de la factura. La lensometría es, por
    defecto, la misma fórmula solicitada; si se corrigió, la corregida.
    Sin material guardado, el que dice la descripción de la factura.
    """
    c = control or {}
    aprobado = c.get("resultado") == CUMPLE
    formula = formula_solicitada(venta)
    ingreso = dia(venta.get("fecha_venta"))
    salida = formatear_entrega(venta.get("fecha_entrega"))
    if re.match(r"\d{2}/\d{2}/\d{4}", salida):
        salida = salida[:10]
    return {
        "Fecha ingreso": ingreso.strftime("%d/%m/%Y") if ingreso else "",
        "Fecha de salida": salida,
        "Factura": formatear_numero_factura_display(venta.get("numero_factura")),
        "Fórmula solicitada": formula,
        "Laboratorio": str(c.get("laboratorio") or venta.get("laboratorio") or "").upper(),
        "Registro sanitario": str(c.get("registro_sanitario") or registro_lab or "PENDIENTE"),
        "Lote": str(c.get("lote") or ""),
        "Lensometría": lensometria_de(c, formula),
        "Material": str(c.get("material") or material_de_descripcion(venta.get("descripcion")) or ""),
        "Aprobado": aprobado,
        "Resultado": "SÍ" if aprobado else "NO" if c.get("resultado") == NO_CUMPLE else "PENDIENTE",
    }
