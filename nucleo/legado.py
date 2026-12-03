"""
El cuaderno viejo: enlazar sus filas con las facturas del sistema.

Esto vivía dentro de app.py. Se movió aquí tal cual, sin cambiar una
línea: lo único distinto es dónde está.

El problema que resuelve: los números del cuaderno SE REPITEN entre años
y entre hojas, así que el número por sí solo no sirve para decidir que
una fila antigua y una factura son la misma venta. Tienen que cuadrar
también la hoja y la fecha. Si esto se afloja, a un paciente le aparece
en su ficha el trabajo de otra persona de otro año, y ese es el peor
error que puede cometer este sistema.

Lo cubre pruebas/unitarias/prueba_vinculo_legado.py.
"""
import re
from datetime import datetime


# ---------------------------------------------------------------------
# Qué hojas del cuaderno no llevan número de factura
# ---------------------------------------------------------------------

# Hojas del registro antiguo cuyo número NO es un número de factura.
# Llevan numeración propia, y choca con la de las facturas: la fila 596
# de "TRABAJOS PARA REALIZAR (B)" lleva el número 1406, que en 2019 fue
# la factura de otra persona.
#
# No es una sospecha, está medido. Se comprobó de dos maneras
# independientes -- si la fecha cuadra, y si el nombre del registro es
# el mismo que el de la factura -- y las dos señalan a las mismas
# hojas:
#
#   hoja                         nombre ok   nombre mal
#   LENTES OFTALMICOS                  685            2
#   TRABAJOS 2022                      904           18
#   LENTES DE CONTACTO                  43            1
#   TRABAJOS PARA REALIZAR (A)          34           11
#   SR ROSA / SR EUGENIA                 3           14   <- falso
#   TRABAJOS PARA REALIZAR (B)           0            5   <- falso
#
# "SR ROSA / SR EUGENIA" es el cuaderno de un tercero: 64 de sus 81
# coincidencias caen sobre facturas del sistema NUEVO, y ninguna de sus
# filas tiene fecha, así que no hay con qué desmentirlas. (B) y (C) son
# el cuaderno de pedidos al laboratorio y no traen nombre, cédula ni
# celular: no son la ficha de nadie.
#
# Estas filas NO se cruzan por número. Se siguen viendo por nombre,
# cédula o celular como cualquier otra.
HOJAS_NUMERO_NO_ES_FACTURA = ("TRABAJOS PARA REALIZAR (B)",
                              "TRABAJOS PARA REALIZAR (C)",
                              "SR ROSA / SR EUGENIA")

# Margen al comparar la fecha del registro con la de la factura. El
# mismo trabajo quedó anotado en el cuaderno y facturado con uno o dos
# días de diferencia bastantes veces; más de una semana ya no es el
# mismo trabajo, es el número repetido de otro año.
DIAS_MARGEN_FECHA_LEGADO = 7

def legado_cuadra_con_factura(fila_legado, fecha_venta):
    """
    ¿La fila del registro antiguo y la factura son el MISMO trabajo?

    Coincidir en el número no alcanza: la numeración del cuaderno de
    pedidos se repite con la de las facturas de otros años. Se exige
    que las fechas estén a menos de una semana. Si la fila del registro
    no tiene fecha no se puede comprobar, y entonces solo se acepta
    cuando viene de una hoja que no choca.

    Sobre los datos reales esto deja ~1.700 uniones comprobadas y
    descarta las ~190 que eran el número repetido de otro año.
    """
    if (fila_legado or {}).get("hoja") in HOJAS_NUMERO_NO_ES_FACTURA:
        return False
    f_leg = str((fila_legado or {}).get("fecha") or "")[:10]
    f_ven = str(fecha_venta or "")[:10]
    if not f_leg:
        # Sin fecha en el registro: no hay con qué comprobarlo, pero la
        # hoja no choca, así que el número vale.
        return True
    if not f_ven:
        return True
    try:
        d_leg = datetime.strptime(f_leg, "%Y-%m-%d")
        d_ven = datetime.strptime(f_ven, "%Y-%m-%d")
    except ValueError:
        return False
    return abs((d_ven - d_leg).days) <= DIAS_MARGEN_FECHA_LEGADO


# ---------------------------------------------------------------------
# Leer el número de una factura
# ---------------------------------------------------------------------

def valor_numerico_factura(numero_factura):
    """
    Extrae el valor numérico de un numero_factura para ORDENAR, sin
    importar si es real ('5422'), legado ('LEG-2385', 'LEG-TR00001')
    o una venta menor ('MEN-20260805114523123456'). Como TRABAJOS.xlsx
    y REGISTRO_DIARIO.xlsx comparten la misma numeración secuencial del
    negocio, ordenar por este valor da un orden cronológico confiable
    -- más confiable que fecha_venta como texto, que puede tener
    inconsistencias de formato entre orígenes. Las ventas menores usan
    un timestamp como número, que naturalmente las ordena de últimas
    (son siempre las más recientes al momento de crearse).
    """
    nf = str(numero_factura or "")
    if nf.startswith("LEG-"):
        resto = nf[4:]
        if resto.startswith("TR"):
            resto = resto[2:]
        resto = resto.split("-", 1)[0]  # quita sufijo de desambiguación (-B, -C...)
    elif nf.startswith("MEN-"):
        resto = nf[4:]
    else:
        resto = nf
    try:
        return int(resto)
    except ValueError:
        return -1  # no interpretable: al final

def filtro_busqueda_factura(termino):
    """
    Construye la parte 'numero_factura.eq...' de un filtro .or_() que
    encuentra una factura sin importar si el usuario escribió el
    número corto ('2385'), el número con sufijo de desambiguación tal
    como quedó guardado ('2096A', '2087 .A', '2075 VILLAS') o el valor
    completo de la BD ('LEG-2385').

    'LEG-TR{contador:05d}' NO es un número de factura: es un contador
    interno que se asignó al migrar los registros legados que NO
    traían número. Sus valores (1..3437) chocan por casualidad con
    números de factura reales -- en la base de producción hay 1.589
    números en los que existen a la vez 'LEG-{n}' y 'LEG-TR{n}', y son
    transacciones de pacientes DISTINTOS (ni una comparte fecha ni
    nombre). Mientras un número escrito a secas resolvía también al
    contador TR, buscar '2385' en Reimprimir, Recaudar Saldo o Anular
    devolvía el registro equivocado, porque esos tres sitios toman la
    primera fila ordenada por fecha y el registro TR siempre es el más
    reciente.

    Por eso un número a secas nunca resuelve a un TR. Para llegar a
    esos registros hay que escribir el contador explícitamente
    ('TR2385') o buscarlos por cédula / nombre del paciente.

    Devuelve una lista de condiciones para unir con coma en .or_().
    """
    t = str(termino or "").strip().upper()
    # Los separadores de PostgREST romperían la expresión .or_() que se
    # arma con estas condiciones; ningún número de factura real los usa.
    for caracter in ',()"\'':
        t = t.replace(caracter, "")
    if not t:
        return []
    condiciones = [f"numero_factura.eq.{t}"]
    if not t.startswith("LEG-"):
        condiciones.append(f"numero_factura.eq.LEG-{t}")
    if t.startswith("TR") and t[2:].isdigit():
        condiciones.append(f"numero_factura.eq.LEG-TR{t[2:].zfill(5)}")
    return condiciones


# ---------------------------------------------------------------------
# Leer los teléfonos de una celda
# ---------------------------------------------------------------------

def telefonos_de(texto):
    """
    Saca TODOS los celulares de una celda del registro antiguo.

    En el Excel es normal que una misma casilla traiga dos números
    ("3001112233-3004445566": el del paciente y el de quien lo
    acompaña), y a veces un número pegado a una nota
    ("313111223344LENTE IZQUIERDO").

    Por eso aquí no vale quedarse con un solo número: se buscan todas
    las tiras de 10 dígitos que empiecen por 3, que es como son los
    celulares en Colombia. Los fijos de 7 dígitos se devuelven aparte
    solo si no apareció ningún celular, porque un fijo lo comparte
    media familia y agrupa de más.
    """
    digitos = re.sub(r"\D", " ", str(texto or ""))
    celulares = []
    for tira in digitos.split():
        # Barrido de izquierda a derecha SIN solaparse. Si se probaran
        # todas las posiciones, "313111223344" daría dos números: el
        # bueno (3131112233) y uno inventado dos dígitos más allá
        # (3111223344), que podría ser el celular de otra persona real.
        # Ese fue el error de la columna tel10 y no se repite aquí.
        i = 0
        while i <= len(tira) - 10:
            if tira[i] == "3":
                cand = tira[i:i + 10]
                if cand not in celulares:
                    celulares.append(cand)
                i += 10
            else:
                i += 1
    if celulares:
        return celulares
    fijos = [t for t in digitos.split() if len(t) == 7]
    return fijos
