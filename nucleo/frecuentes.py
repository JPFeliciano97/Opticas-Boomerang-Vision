"""
Los gastos que se repiten, listos para registrarlos de un toque.

La nómina es el 40 % de todos los gastos (178 de 444 desde agosto) y
casi siempre del mismo valor: 40.000 en 6 de cada 10. Los buses son
10.000; la consulta de la Dra. Astrid, siempre 50.000. Y cada vez se
escribía a mano el concepto, el valor y la categoría.

Además, el mismo concepto salía escrito de varias maneras: la nómina de
Rosa como «NOMINA ROSA» (75), «PAGO NOMINA ROSA» (11) y «ROSA NOMINA»
(6). Aquí esas variantes cuentan juntas, y el botón propone siempre un
solo nombre, así que dejan de crearse variantes nuevas.

Esto calcula, a partir de los gastos de los últimos días, cuáles se
repiten y con qué valor, categoría, tipo y forma de pago. La pantalla
solo RELLENA el formulario: guardar sigue siendo un toque aparte, con
el freno al doble clic y la confirmación de los valores altos.
"""
import re
import unicodedata
from collections import Counter
from difflib import SequenceMatcher
from datetime import datetime, timedelta, timezone

TZ_CO = timezone(timedelta(hours=-5))

# Palabras que no distinguen un concepto de otro: «PAGO NOMINA ROSA» y
# «NOMINA ROSA» son lo mismo.
RELLENO = {"PAGO", "PAGOS", "DE", "DEL", "LA", "EL", "LOS", "LAS", "A", "AL", "Y"}

# Lo que no se propone: no son gastos que alguien registre a mano cada día.
CATEGORIAS_FUERA = {"NO ES UN GASTO", "DEVOLUCIÓN POR ANULACIÓN"}


def _sin_tildes(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto)
                   if unicodedata.category(c) != "Mn")


def clave_concepto(descripcion):
    """La misma clave para las variantes de un mismo concepto.

    «PAGO NOMINA ROSA», «Rosa nómina» y «NOMINA ROSA» -> «NOMINA ROSA».
    Las palabras se ordenan: el orden en que alguien las escribió no
    cambia de qué gasto se trata.
    """
    palabras = _sin_tildes(" ".join(str(descripcion or "").split()).upper()).split()
    utiles = sorted({p for p in palabras if p not in RELLENO})
    return " ".join(utiles)


def _fecha(valor):
    try:
        dt = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ_CO)
    return dt


def _moda(valores, por_reciente=None):
    """El valor que más se repite. Si empatan, el más reciente."""
    cuenta = Counter(v for v in valores if v not in (None, ""))
    if not cuenta:
        return None
    tope = max(cuenta.values())
    empatados = {v for v, n in cuenta.items() if n == tope}
    if len(empatados) == 1 or not por_reciente:
        return next(iter(empatados)) if len(empatados) == 1 else sorted(empatados)[0]
    for v in por_reciente:            # ya vienen del más reciente al más viejo
        if v in empatados:
            return v
    return sorted(empatados)[0]


def pagos_frecuentes(gastos, ahora, conocidos=None, metodos=None,
                     dias=90, minimo=3, cuantos=6):
    """
    Los gastos que se repiten, del más frecuente al menos.

    Cada uno: {"concepto", "monto", "categoria", "tipo", "metodo",
    "veces"}. `conocidos` es {concepto: categoría} de los conceptos que la
    casa ya tiene con nombre fijo: si un grupo coincide con uno, se usa
    ese nombre y esa categoría. `metodos` son las formas de pago que el
    formulario ofrece; una que no esté (DESCONOCIDO, de la migración) no
    se propone.
    """
    conocidos = conocidos or {}
    por_clave_conocida = {clave_concepto(c): c for c in conocidos}
    desde = ahora - timedelta(days=dias)
    grupos = {}
    for g in gastos:
        if str(g.get("estado") or "ACTIVO").upper() == "ANULADO":
            continue
        if str(g.get("categoria_gasto") or "").upper() in CATEGORIAS_FUERA:
            continue
        dt = _fecha(g.get("fecha_gasto"))
        if dt is None or dt < desde:
            continue
        clave = clave_concepto(g.get("descripcion"))
        if not clave:
            continue
        grupos.setdefault(clave, []).append((dt, g))

    salida = []
    for clave, filas in grupos.items():
        if len(filas) < minimo:
            continue
        filas.sort(key=lambda x: x[0], reverse=True)          # lo más reciente primero
        gs = [g for _, g in filas]
        nombre = por_clave_conocida.get(clave) or _moda(
            [" ".join(str(g.get("descripcion") or "").split()).upper() for g in gs])
        montos = [int(round(float(g.get("monto") or 0))) for g in gs]
        categoria = conocidos.get(nombre) or _moda(
            [g.get("categoria_gasto") for g in gs
             if str(g.get("categoria_gasto") or "").upper() not in ("", "SIN CLASIFICAR")])
        tipo = _moda([str(g.get("tipo_gasto") or "DIARIO").upper() for g in gs]) or "DIARIO"
        mets = [str(g.get("metodo_pago") or "").upper() for g in gs]
        if metodos is not None:
            mets = [m for m in mets if m in metodos]
        salida.append({
            "concepto": nombre,
            "monto": _moda(montos, por_reciente=montos),
            "categoria": categoria,
            "tipo": tipo,
            "metodo": _moda(mets, por_reciente=mets),
            "veces": len(gs),
        })
    salida.sort(key=lambda f: (-f["veces"], f["concepto"]))
    return salida[:cuantos]


# Lo que no se propone: lo escribe la app sola («FÓRMULA EXTERNA» en el
# motivo; «FÓRMULA EXTERNA, TRAÍDA POR EL PACIENTE…» en las observaciones).
TEXTOS_FUERA = ("FORMULA EXTERNA",)


def textos_frecuentes(textos, n=6, minimo=2, parecido=0.9, largo_max=90):
    """
    Lo que más se escribe en un campo de la historia (el motivo de consulta,
    las observaciones), para ponerlo de un toque.

    El doctor escribía a mano casi siempre lo mismo, y salía con erratas:
    «PERMANENTES», «PERMENENTES», «PERMNENTES»; «CONTROL» y «CONTRO». Las
    variantes casi iguales (sin mirar tildes ni espacios) cuentan juntas, y
    de cada grupo se propone la forma más escrita (si empatan, la de las
    palabras más usadas), así que la errata no se sigue copiando. Sin lo
    que escribe la app sola, sin lo que salió una sola vez y sin los textos
    largos (esos son de un paciente, no una fórmula de siempre).
    """
    cuenta = Counter()
    for m in textos or []:
        t = " ".join(str(m or "").upper().split())
        if t and len(t) <= largo_max and not _sin_tildes(t).startswith(TEXTOS_FUERA):
            cuenta[t] += 1
    palabras = Counter()
    for t, c in cuenta.items():
        for w in t.split():
            palabras[w] += c

    def _puntos(t):
        """Lo usadas que son sus palabras: la errata saca menos."""
        ws = t.split()
        return sum(palabras[w] for w in ws) / max(1, len(ws))

    grupos = []   # [clave sin tildes, total, variantes]
    for t, c in cuenta.most_common():
        clave = _sin_tildes(t)
        for g in grupos:
            sm = SequenceMatcher(None, g[0], clave)
            if (sm.real_quick_ratio() >= parecido and sm.quick_ratio() >= parecido
                    and sm.ratio() >= parecido):
                g[1] += c
                g[2].append(t)
                break
        else:
            grupos.append([clave, c, [t]])
    elegidos = [(max(v, key=lambda x: (cuenta[x], _puntos(x))), tot)
                for _, tot, v in grupos if tot >= minimo]
    elegidos.sort(key=lambda x: -x[1])
    return [m for m, _ in elegidos[:n]]


# El primer uso fue el motivo de consulta.
motivos_frecuentes = textos_frecuentes


# ---------------------------------------------------------------------
# El tipo de lente en la descripción de la venta
# ---------------------------------------------------------------------
# La descripción sale sola al elegir la montura («LENTES + MONTURA KRYSTAL
# REF. KNM28») y casi siempre se le escribía a mano el lente: «LENTES BLUE
# + MONTURA…», «LENTES FOTOSENSIBLE BLUE + …». Con esto el lente se pone de
# un toque y la montura se puede elegir antes o después sin pisarlo.

_CABEZA_LENTE = re.compile(r"^(LENTES?)\b(.*?)(\s*\bEN MONTURA\b.*)?$")


def _limpio(texto):
    return " ".join(str(texto or "").upper().split())


def tipo_de_lente(descripcion):
    """«LENTES FOTOSENSIBLE BLUE + MONTURA…» -> «FOTOSENSIBLE BLUE»; '' si
    la descripción no empieza por LENTES o no dice cuál."""
    cabeza = _limpio(descripcion).split("+", 1)[0].strip()
    m = _CABEZA_LENTE.match(cabeza)
    return m.group(2).strip() if m else ""


def con_tipo_de_lente(descripcion, tipo):
    """La descripción con ese lente: cambia el que dijera, o lo pone, sin
    tocar lo demás (la montura, «+ KIT», «EN MONTURA DEL PACIENTE»)."""
    t, tipo = _limpio(descripcion), _limpio(tipo)
    cabeza, sep, cola = t.partition("+")
    m = _CABEZA_LENTE.match(cabeza.strip())
    if not m:
        return f"LENTES {tipo} + {t}" if t else f"LENTES {tipo}"
    nueva = f"LENTES {tipo}{m.group(3) or ''}"
    return f"{nueva} + {cola.strip()}" if sep else nueva


def con_montura(descripcion, marca, codigo):
    """
    La descripción con la montura elegida, o None si es mejor no tocarla.

    Solo se cambia lo que puso la app: «LENTES [lo que sea] + MONTURA …».
    El lente que ya se había puesto se conserva, y lo que va después de la
    montura («+ KIT») también. Una descripción escrita a mano de otra forma
    no se pisa.
    """
    t = _limpio(descripcion)
    nuevo = _limpio(f"+ MONTURA {marca} REF. {codigo}")
    if not t:
        return f"LENTES {nuevo}"
    if not re.match(r"^LENTES?\b[^+]*\+ ?MONTURA\b", t):
        return None
    return _limpio(re.sub(r"\+ ?MONTURA\b[^+]*", nuevo + " ", t, count=1))



# Lo que la app pone en la descripción según de dónde sale la montura.
SERVICIO_OTRO = "SERVICIO / OTRO (TRASPASO / SOLDADURA / PROVEEDOR)"
ORIGEN_VITRINA, ORIGEN_PACIENTE, ORIGEN_NO_APLICA = (
    "Montura de Vitrina", "Montura del Paciente", "No aplica")


def descripcion_para_origen(descripcion, origen):
    """
    La descripción al cambiar de dónde sale la montura, o None si es mejor
    no tocarla.

    Antes no cambiaba: se quedaba «LENTES + MONTURA REF.» aunque la montura
    fuera del paciente, y había que reescribirla. Solo se cambia lo que puso
    la app (con el lente que se le hubiera puesto); lo escrito a mano de
    otra forma se respeta.
    """
    t = _limpio(descripcion)
    de_la_app = (not t or t == SERVICIO_OTRO
                 or re.match(r"^LENTES?\b[^+]*\+ ?MONTURA\b", t)
                 or re.match(r"^LENTES?\b.*\bEN MONTURA DEL PACIENTE$", t))
    if not de_la_app or origen not in (ORIGEN_VITRINA, ORIGEN_PACIENTE, ORIGEN_NO_APLICA):
        return None
    if origen == ORIGEN_NO_APLICA:
        return SERVICIO_OTRO
    lentes = _limpio(f"LENTES {tipo_de_lente(t)}")
    if origen == ORIGEN_PACIENTE:
        return f"{lentes} EN MONTURA DEL PACIENTE"
    return f"{lentes} + MONTURA REF."

# ---------------------------------------------------------------------
# Lo que se vende suelto en Venta Menor
# ---------------------------------------------------------------------
_CANTIDAD_AL_FINAL = re.compile(r"^(.*?)\s+X(\d+)$")


def ventas_menores_frecuentes(ventas, n=8, minimo=2, parecido=0.9):
    """
    [(descripción, precio)] de lo que más se vende suelto, para ponerlo de
    un toque: tornillos, spray, cola de ratón, plaquetas... Se escribía a
    mano cada vez, con su precio.

    `ventas`: las ventas menores, las más recientes primero. El precio es
    el que más se repite por unidad («TORNILLO x2» por $5.000 es $2.500 la
    unidad); si empatan, el más reciente. Sin las consultas (tienen su
    propio desplegable) ni lo que no tiene valor.
    """
    filas = []
    for v in ventas or []:
        d = " ".join(str(v.get("descripcion") or "").upper().split())
        m = _CANTIDAD_AL_FINAL.match(d)
        cant = int(m.group(2)) if m and int(m.group(2)) > 0 else 1
        d = m.group(1) if m else d
        try:
            total = float(v.get("total") or 0)
        except (TypeError, ValueError):
            total = 0
        if not d or total <= 0 or _sin_tildes(d).startswith("CONSULTA"):
            continue
        filas.append((d, int(round(total / cant))))
    res = []
    for t in textos_frecuentes([d for d, _ in filas], n=n, minimo=minimo, parecido=parecido):
        kt = _sin_tildes(t)
        precios = Counter(p for d, p in filas
                          if SequenceMatcher(None, kt, _sin_tildes(d)).ratio() >= parecido)
        res.append((t, precios.most_common(1)[0][0] if precios else 0))
    return res
