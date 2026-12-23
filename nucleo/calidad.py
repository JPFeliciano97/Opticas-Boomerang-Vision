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
import json
import re
from datetime import date

from nucleo.direccion import dia
from nucleo.formato import formatear_entrega, formatear_numero_factura_display
from nucleo.graduaciones import _rx_a_numeros, format_add, format_rx_ui, interpretar_adicion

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
MATERIALES = ("Policarbonato", "1.56", "1.60", "1.67", "1.74")

# Los fabricantes de lentes más comunes, para elegir en el formato. El
# domicilio de cada uno (Res. 4396 de 2008, numeral 8.2 g) se anota una
# vez en la configuración («fabricantes_lentes»: {nombre: domicilio}).
FABRICANTES_SUGERIDOS = ("ESSILOR", "HOYA", "ZEISS", "SHAMIR", "RODENSTOCK", "KODAK", "INDO")

# Como lo escriben las facturas: «LENTES POLY AR», «CR BLANCO», «1,60».
# El CR-39 de siempre es el índice 1.56: así se llama en la óptica.
# Un índice se busca suelto: «1.600.000» es un precio, no un 1.60.
_PISTAS_MATERIAL = (
    ("Policarbonato", re.compile(r"\bPOLY\b|POLICARB")),
    ("1.56", re.compile(r"\bCR\b|\bCR-?\s?39\b|(?<![\d.,])1[.,]56(?![\d]|[.,]\d)")),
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


# Los pasos en que el trabajo está en un laboratorio o volvió de él.
ESTADOS_DEL_LABORATORIO = ("En Laboratorio", "Recibido en Óptica")


def laboratorio_valido(venta):
    """¿La venta tiene anotado un laboratorio de verdad?

    Con al menos dos letras, la misma regla que para crear uno nuevo
    (problema_nombre_laboratorio): un «0» anotado como laboratorio no es
    un laboratorio, y no puede saltarse el control de calidad por eso."""
    lab = str((venta or {}).get("laboratorio") or "").strip().upper()
    return (lab not in ("NO ASIGNADO", "NAN", "NONE")
            and sum(c.isalpha() for c in lab) >= 2)


def falta_laboratorio(venta):
    """¿Está en el laboratorio (o volvió de él) sin decir cuál? Así se
    escapaba del control de calidad, que dependía de tener laboratorio."""
    return (str((venta or {}).get("estado_lab") or "") in ESTADOS_DEL_LABORATORIO
            and not laboratorio_valido(venta))


def lleva_control(venta):
    """¿La venta lleva lentes de un laboratorio? Solo esas pasan por el
    control de calidad antes de entregarse (una montura sola, un traspaso
    de los lentes del paciente o una venta menor, no). Cuenta también la
    que está en el laboratorio o volvió de él aunque no diga cuál."""
    return laboratorio_valido(venta) or falta_laboratorio(venta)


def problema_entregar(venta, control):
    """
    Por qué el trabajo no se puede entregar todavía, o None. La Resolución
    4396 de 2008 (anexo técnico 1, numeral 10.1, literal f) pide que un
    dispositivo no se entregue antes de que el responsable lo libere: aquí,
    el control de calidad aprobado («Cumple»).
    """
    if not lleva_control(venta) or (control or {}).get("resultado") == CUMPLE:
        return None
    if falta_laboratorio(venta):
        return ("Falta anotar a qué laboratorio se envió y el control de calidad del lente: "
                "se entrega cuando esté aprobado (✅ Cumple)")
    return "Falta el control de calidad del lente: se entrega cuando esté aprobado (✅ Cumple)"


# El control de calidad empezó a llevarse el 22/12/2026: lo entregado
# antes no se cuenta como pendiente.
CONTROL_ANTES_DE_ENTREGAR_DESDE = date(2026, 12, 22)


def entregados_sin_control(ventas, entregas, ultimos, desde=CONTROL_ANTES_DE_ENTREGAR_DESDE):
    """
    Las facturas con lentes de laboratorio entregadas (desde `desde`) sin
    el control de calidad aprobado: al cobrar el saldo se entrega sin
    frenar, y el control queda por completar. `entregas`: {factura: fecha
    de entrega}; `ultimos`: {factura: su último control}.
    """
    out = []
    for v in ventas or ():
        fac = str(v.get("numero_factura"))
        cuando = entregas.get(fac)
        if (v.get("estado_lab") == "Entregado" and cuando and cuando >= desde
                and problema_entregar(v, ultimos.get(fac))):
            out.append(fac)
    return sorted(out)


def esperan_control(trabajos, ultimos):
    """
    Las facturas cuyo lente ya llegó a la óptica y espera su control de
    calidad aprobado: hasta entonces no se puede entregar. `ultimos`:
    {factura: su último control}. Un lente devuelto al laboratorio
    (último control «No cumple») que volvió a llegar también espera: el
    que llegó es otro y hay que revisarlo.
    """
    return sorted(str(t.get("numero_factura")) for t in trabajos or ()
                  if t.get("estado_lab") == "Recibido en Óptica"
                  and problema_entregar(t, ultimos.get(str(t.get("numero_factura")))))


def sin_registro_sanitario(ventas, ultimos, registro_de):
    """
    {laboratorio: cuántos trabajos} de las ventas con lentes de laboratorio
    que en el formato saldrían con el registro sanitario «PENDIENTE»: ni
    su control lo guardó, ni el laboratorio lo tiene anotado.
    `registro_de(lab)` da el anotado para el laboratorio ('' si no hay).
    """
    out = {}
    for v in ventas or ():
        if not laboratorio_valido(v):
            continue
        guardado = (ultimos.get(str(v.get("numero_factura"))) or {}).get("registro_sanitario")
        if str(guardado or "").strip() or str(registro_de(v.get("laboratorio")) or "").strip():
            continue
        lab = str(v.get("laboratorio")).strip().upper()
        out[lab] = out.get(lab, 0) + 1
    return dict(sorted(out.items(), key=lambda kv: (-kv[1], kv[0])))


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
    if not igual and texto:
        # Escrita de otra manera («x 10» en vez de «x 10°», con coma…) pero
        # con los mismos números: es la misma fórmula.
        a, b = _partes_formula(texto), _partes_formula(formula)
        igual = a["OD"] is not None and a["OI"] is not None and a == b
    return None if not texto or igual else texto


def fechas_formato(venta, control=None, recibido=None, entregado=None):
    """
    (ingreso, salida) del lente en el formato, como 'dd/mm/aaaa' o ''.

    Ingreso (Res. 4396 de 2008, numeral 8.2, literal c: la fecha en que el
    insumo entra a la óptica): el día en que el trabajo pasó a «Recibido
    en Óptica»; si no quedó anotado, el del control ya revisado (el lente
    estaba en la mano); y en un trabajo que ya llegó pero es de antes del
    historial de estados (20/12/2026), el de la venta. Si el lente no ha
    llegado, ninguna.

    Salida: el día en que se entregó; de antes del historial, la entrega
    acordada de la factura. Sin entregar, ninguna.

    `recibido` y `entregado`: los momentos del historial (datetime o
    texto ISO), o None.
    """
    estado = str((venta or {}).get("estado_lab") or "")
    c = control or {}
    ingreso = dia(recibido) or (dia(c.get("fecha")) if c.get("resultado") else None)
    if not ingreso and estado in ESTADOS_CON_LENTE:
        ingreso = dia(venta.get("fecha_venta"))
    salida = dia(entregado)
    if salida:
        salida = salida.strftime("%d/%m/%Y")
    elif estado == "Entregado":
        salida = formatear_entrega(venta.get("fecha_entrega"))
        salida = salida[:10] if re.match(r"\d{2}/\d{2}/\d{4}", salida) else ""
    return (ingreso.strftime("%d/%m/%Y") if ingreso else ""), (salida or "")


def fila_formato(venta, control, registro_lab, recibido=None, entregado=None, fabricante_lab=""):
    """
    La fila de un trabajo en el formato. Las fechas, las de fechas_formato().
    Sin fabricante en el control, el del laboratorio (van uno a uno).
    La lensometría es, por defecto, la misma fórmula solicitada; si se
    corrigió, la corregida. Sin material guardado, el que dice la
    descripción de la factura.
    """
    c = control or {}
    aprobado = c.get("resultado") == CUMPLE
    formula = formula_solicitada(venta)
    ingreso, salida = fechas_formato(venta, c, recibido, entregado)
    return {
        "Fecha ingreso": ingreso,
        "Fecha de salida": salida,
        "Factura": formatear_numero_factura_display(venta.get("numero_factura")),
        "Fórmula solicitada": formula,
        "Laboratorio": str(c.get("laboratorio") or venta.get("laboratorio") or "").upper(),
        "Nombre comercial": str(c.get("nombre_comercial") or ""),
        "Fabricante": str(c.get("fabricante") or fabricante_lab or "").upper(),
        "Registro sanitario": str(c.get("registro_sanitario") or registro_lab or "PENDIENTE"),
        "Lote": str(c.get("lote") or ""),
        "Lensometría": lensometria_de(c, formula),
        "Material": str(c.get("material") or material_de_descripcion(venta.get("descripcion")) or ""),
        "Aprobado": aprobado,
        "Resultado": "SÍ" if aprobado else "NO" if c.get("resultado") == NO_CUMPLE else "PENDIENTE",
    }


# ---------------------------------------------------------------------
# ¿El lente medido es el que se pidió? Tolerancias de un lente terminado
# ---------------------------------------------------------------------
# Las de la norma ANSI Z80.1 para lentes oftálmicos montados (la ISO
# 21987 trae otras del mismo orden). Con lentes que vienen de 0,25 en 0,25
# D, en la práctica: una esfera, un cilindro o una adición que difieren
# en 0,25 D ya no cumplen; el eje se perdona más cuanto menos cilindro.
# Son la referencia de la industria para decidir «cumple / no cumple»
# con números y no a ojo.

RESUMEN_TOLERANCIAS = (
    "Tolerancias (ANSI Z80.1): esfera y cilindro ±0,13 D (una diferencia de 0,25 D ya no "
    "cumple; algo más en fórmulas altas), adición ±0,12 D y eje de ±14° (cilindro de 0,25) "
    "a ±2° (cilindro de más de 1,50).")


def tolerancia_esfera(esfera):
    return 0.13 if abs(esfera) <= 6.50 else round(abs(esfera) * 0.02, 2)


def tolerancia_cilindro(cilindro):
    c = abs(cilindro)
    return 0.13 if c <= 2.00 else 0.15 if c <= 4.50 else round(c * 0.04, 2)


def tolerancia_eje(cilindro):
    c = abs(cilindro)
    return 14 if c <= 0.25 else 7 if c <= 0.50 else 5 if c <= 0.75 else 3 if c <= 1.50 else 2


def tolerancia_adicion(adicion):
    return 0.12 if adicion <= 4.00 else 0.18


# El cilindro escrito en positivo («-1.50 +0.75 x 180»): el mismo lente
# que «-0.75 -0.75 x 90». En las facturas no hay ninguno (siempre se
# escribe en negativo), pero una lensometría anotada a mano sí puede.
_CIL_POSITIVO = re.compile(r"^\s*(?:[+-]?\s*\d[\d.,]*|N(?:EUTRO)?|PLANO)\s*\+\s*\d", re.I)
_ETIQUETA = re.compile(r"^\s*(OD|OI|ADD|ADICI[OÓ]N)\b\s*[:.=]?\s*(.*)$", re.I | re.S)


def _ojo_a_numeros(texto):
    """(esfera, cilindro negativo, eje) de un ojo; None si no se lee."""
    rx = _rx_a_numeros(texto)
    if not rx or not _CIL_POSITIVO.match(str(texto or "")) or not rx[1]:
        return rx
    esfera, cilindro, eje = rx
    return round(esfera - cilindro, 2), cilindro, (eje + 90) % 180 or 180


def _adicion_a_numero(texto):
    valor, fiable = interpretar_adicion(str(texto or "").strip())
    try:
        return float(valor) if fiable and valor else None
    except ValueError:
        return None


def _partes_formula(texto):
    """'OD -1.00 -0.50 x 180° / OI -1.25 / ADD +2.00' → {'OD': ..., 'OI': ..., 'ADD': ...}
    con cada ojo como (esfera, cilindro, eje) y la adición en número; lo que
    no se pueda leer, None. Sin las etiquetas OD y OI, el primer ojo
    escrito es el derecho y el segundo el izquierdo."""
    out = {"OD": None, "OI": None, "ADD": None}
    sueltos = []
    for trozo in re.split(r"[/;\n]", str(texto or "")):
        if not trozo.strip():
            continue
        m = _ETIQUETA.match(trozo)
        if not m:
            sueltos.append(trozo)
        elif m.group(1).upper() in ("OD", "OI"):
            out[m.group(1).upper()] = _ojo_a_numeros(m.group(2))
        else:
            out["ADD"] = _adicion_a_numero(m.group(2))
    for trozo in sueltos:
        libre = next((o for o in ("OD", "OI") if out[o] is None), None)
        if libre:
            out[libre] = _ojo_a_numeros(trozo)
    return out


def _txt(v, cero="neutra"):
    return cero if not v else f"{v:+.2f} D"


def fuera_de_tolerancia(formula, lensometria):
    """
    Lo que del lente medido (`lensometria`) se sale de la tolerancia
    frente a lo pedido (`formula`), en frases cortas; [] si todo cumple o
    si no se puede leer (entonces decide quien revisa).
    """
    pedida, medida = _partes_formula(formula), _partes_formula(lensometria)
    problemas = []
    for ojo in ("OD", "OI"):
        p, m = pedida[ojo], medida[ojo]
        if not p or not m:
            continue
        (pe, pc, pj), (me, mc, mj) = p, m
        tol = tolerancia_esfera(pe)
        if abs(me - pe) > tol + 1e-9:
            problemas.append(f"{ojo} esfera: pedida {_txt(pe)}, medida {_txt(me)} (tolerancia ±{tol:.2f} D)")
        tol = tolerancia_cilindro(pc)
        if abs(mc - pc) > tol + 1e-9:
            problemas.append(f"{ojo} cilindro: pedido {_txt(pc, 'sin cilindro')}, "
                             f"medido {_txt(mc, 'sin cilindro')} (tolerancia ±{tol:.2f} D)")
        if pc and mc:
            dif = abs(pj - mj) % 180
            dif = min(dif, 180 - dif)
            tol = tolerancia_eje(pc)
            if dif > tol:
                problemas.append(f"{ojo} eje: pedido {pj}°, medido {mj}° (tolerancia ±{tol}°)")
    pa, ma = pedida["ADD"], medida["ADD"]
    if pa and ma is not None and abs(ma - pa) > tolerancia_adicion(pa) + 1e-9:
        problemas.append(f"adición: pedida {_txt(pa)}, medida {_txt(ma)} "
                         f"(tolerancia ±{tolerancia_adicion(pa):.2f} D)")
    return problemas


def fabricantes_para_elegir(domicilios, controles=()):
    """Los fabricantes del formato: los sugeridos, los que tienen domicilio
    anotado y los que ya se usaron, sin repetir."""
    usados = {str(c.get("fabricante") or "").strip().upper() for c in controles or ()}
    return tuple(dict.fromkeys(
        [*FABRICANTES_SUGERIDOS, *sorted(k.upper() for k in (domicilios or {})), *sorted(usados - {""})]))


def lista_de_nombres(valor):
    """
    Los nombres comerciales guardados de un laboratorio, como lista de
    textos en mayúscula y sin repetir. La columna es una lista JSON; se
    acepta también texto (una lista JSON escrita, o separada por comas o
    renglones) para no fallar con lo que venga de un respaldo.
    """
    if isinstance(valor, str):
        texto = valor.strip()
        try:
            valor = json.loads(texto) if texto.startswith("[") else re.split(r"[,\n;]", texto)
        except ValueError:
            valor = re.split(r"[,\n;]", texto)
    if not isinstance(valor, (list, tuple)):
        return []
    return list(dict.fromkeys(n for n in (" ".join(str(x or "").split()).upper() for x in valor) if n))


def nombres_comerciales_para(laboratorio, configurados, controles=()):
    """
    Los nombres comerciales para elegir en el control de un trabajo de ese
    laboratorio: primero los anotados en Configuración, en su orden; luego
    los que ya se usaron con ese laboratorio, el más usado primero.
    """
    lab = str(laboratorio or "").strip().upper()
    usados = {}
    for c in controles or ():
        nc = " ".join(str(c.get("nombre_comercial") or "").split()).upper()
        if nc and str(c.get("laboratorio") or "").strip().upper() == lab:
            usados[nc] = usados.get(nc, 0) + 1
    por_uso = [n for n, _ in sorted(usados.items(), key=lambda kv: (-kv[1], kv[0]))]
    return tuple(dict.fromkeys([*lista_de_nombres(configurados), *por_uso]))


def fabricantes_sin_domicilio(filas, domicilios):
    """Los fabricantes usados en el formato a los que les falta el domicilio."""
    con = {k.upper() for k, v in (domicilios or {}).items() if str(v or "").strip()}
    return sorted({f["Fabricante"].upper() for f in filas if f.get("Fabricante")} - con)

