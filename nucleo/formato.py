"""
Dinero, fechas y plazos de entrega: leerlos y escribirlos.

Esto vivía dentro de app.py. Se movió aquí tal cual, sin cambiar una
línea: lo único distinto es dónde está.

Dos cosas que parecen detalles y no lo son:

  · El dinero se muestra con punto de miles y SIN perder el signo. Una
    ganancia neta en pérdida tiene que poder verse negativa.
  · La hora es la de Colombia. Postgres devuelve los timestamptz
    normalizados a UTC, así que comparar el texto tal cual llega de la
    base pone una venta de las 8 de la noche del 31 de julio en agosto.
    Para eso están now_co() y hora_co().
"""
import functools
import re
from datetime import date, datetime, timedelta, timezone


# ---------------------------------------------------------------------
# La zona horaria de Colombia
# ---------------------------------------------------------------------

# =====================================================================
# 1. CONFIGURACIÓN INICIAL DE PÁGINA Y ESTILOS (MODO CLARO CON ACENTOS SUAVES)
# =====================================================================
# Zona horaria Colombia GMT-5
TZ_CO = timezone(timedelta(hours=-5))

def now_co():
    """Retorna datetime actual en hora Colombia (GMT-5)."""
    return datetime.now(TZ_CO)

@functools.lru_cache(maxsize=60000)
def fecha_iso_co(texto):
    """
    Un timestamp ISO de la base (texto) como datetime en hora Colombia, o
    None si no se puede leer. Sin zona, se toma como hora Colombia.

    Con memoria: Streamlit vuelve a correr la pantalla en cada clic y
    Analítica convertía las mismas ~11.000 fechas (ventas y gastos) varias
    veces por clic. La misma fecha da siempre el mismo resultado, así que
    se convierte una sola vez por servidor. El datetime es inmutable: se
    puede compartir sin copiarlo.
    """
    try:
        dt = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return None
    return dt.astimezone(TZ_CO) if dt.tzinfo else dt.replace(tzinfo=TZ_CO)


def hora_co(fecha_iso_str, formato="%H:%M"):
    """
    Extrae la hora de un timestamp ISO guardado en la BD, garantizando
    que se muestre en hora Colombia sin importar en qué zona horaria
    la haya devuelto Postgres/PostgREST. Postgres normaliza las
    columnas timestamptz a UTC al leerlas de vuelta -- tomar el string
    crudo con [11:16] asumiendo que sigue en hora Colombia mostraba la
    hora equivocada (esto causó el reporte de gastos "guardados 4
    horas tarde"). Nunca lanza excepción: ante formato irreconocible
    devuelve "--:--".
    """
    if not fecha_iso_str:
        return "--:--"
    dt = fecha_iso_co(str(fecha_iso_str))
    return dt.strftime(formato) if dt else "--:--"


# ---------------------------------------------------------------------
# Dinero
# ---------------------------------------------------------------------

# =====================================================================
# 4. FUNCIONES DE FORMATEO Y PDF (sin cambios)
# =====================================================================
def clean_numeric_string(val_str):
    """Deja solo los dígitos. Sirve para teléfonos y documentos.
    NO usar para dinero: descarta el separador decimal, de modo que
    "5.500,00" se convierte en 550000. Para importes usar parse_money_co."""
    val = str(val_str).strip()
    if not val: return ""
    return "".join(c for c in val if c.isdigit())

def parse_money_co(val_str):
    """
    Interpreta un importe en pesos tal y como lo escribe una persona.

    El problema que resuelve: antes los montos se leían con
    clean_numeric_string, que borra TODO lo que no sea dígito. Así,
    escribir "5.500,00" guardaba 550.000 y "2.100.000,00" guardaba
    210 millones -- el importe quedaba multiplicado por 10 elevado al
    número de decimales, en silencio y sin ningún aviso.

    Regla: si tras el último separador quedan 1 o 2 dígitos, ese
    separador es el decimal y esa parte se descarta (el peso colombiano
    no maneja centavos en caja). Cualquier otro punto o coma es
    separador de miles. Acepta símbolos y texto alrededor.
    """
    if val_str is None:
        return 0
    if isinstance(val_str, (int, float)):
        return int(val_str)
    txt = str(val_str).strip()
    if not txt:
        return 0
    negativo = txt.startswith("-")
    limpio = re.sub(r"[^0-9.,]", "", txt)
    if not limpio:
        return 0
    ultimo = max(limpio.rfind("."), limpio.rfind(","))
    if ultimo != -1 and len(limpio) - ultimo - 1 in (1, 2):
        limpio = limpio[:ultimo]          # descarta la parte decimal
    digitos = re.sub(r"[^0-9]", "", limpio)
    if not digitos:
        return 0
    valor = int(digitos)
    return -valor if negativo else valor

def format_currency_co(val):
    """
    Formatea un número como moneda colombiana: separador de miles con
    punto, consistente en cualquier magnitud (nunca apóstrofe -- el
    código anterior alternaba entre punto y apóstrofe cada 6 dígitos,
    dando resultados como "1'234.567" o "1.234'567.890" para cifras
    sobre el millón, que no es el formato colombiano estándar y podía
    confundirse con notación de otros países). También preserva el
    signo negativo: antes, un valor negativo (ej. una "Ganancia Neta"
    en pérdida) se mostraba idéntico al positivo, sin ningún indicador
    de que en realidad era una pérdida.
    """
    if val is None or val == "": return ""
    if isinstance(val, (int, float)): val = int(val)
    val_str = str(val).strip()
    if val_str.endswith(".0"): val_str = val_str[:-2]
    es_negativo = val_str.strip().startswith("-")
    digits = clean_numeric_string(val_str)
    if not digits: return ""
    rev = digits[::-1]; res = ""
    for i, char in enumerate(rev):
        if i > 0 and i % 3 == 0: res += "."
        res += char
    resultado = res[::-1]
    return f"-{resultado}" if es_negativo else resultado

def formatear_campo_money(val_str):
    """Normaliza lo que hay en un campo de dinero: interpreta y reescribe.
    Al salir del campo, "5.500,00" se muestra ya como "5.500", de modo
    que la persona ve el importe que realmente se va a guardar."""
    return format_currency_co(parse_money_co(val_str))


# ---------------------------------------------------------------------
# Números de factura
# ---------------------------------------------------------------------

def formatear_numero_factura_display(numero_factura):
    """
    Solo para VISUALIZACIÓN: convierte 'LEG-2670' -> '2670' y preserva
    sufijos de desambiguación ('LEG-2347-B' -> '2347-B'). Las ventas
    menores ('MEN-...') se muestran como 'Venta menor'. Las facturas
    reales (sin prefijo especial) se muestran tal cual. El valor
    original completo se sigue usando internamente para keys de
    widgets y operaciones en BD.

    'LEG-TR02385' se muestra como 'TR2385', CON el prefijo visible: el
    contador TR NO es un número de factura (ver
    filtro_busqueda_factura), y mostrarlo como '2385' hacía que un
    registro legado sin número apareciera -- incluido en el PDF
    impreso que se entrega al paciente -- con el número de factura de
    otra persona distinta.
    """
    nf = str(numero_factura or "")
    if nf.startswith("MEN-"):
        return "Venta menor"
    if not nf.startswith("LEG-"):
        return nf
    resto = nf[4:]
    if resto.startswith("TR") and resto[2:].isdigit():
        return f"TR{resto[2:].lstrip('0') or '0'}"
    partes = resto.split("-", 1)
    numero = partes[0].lstrip("0") or "0"
    sufijo = f"-{partes[1]}" if len(partes) > 1 else ""
    return f"{numero}{sufijo}"


# ---------------------------------------------------------------------
# Plazos de entrega
# ---------------------------------------------------------------------

# =====================================================================
# LA FECHA DE ENTREGA
# =====================================================================
# Venia siendo texto libre -- "3 dias", "manana", "15-ago" -- asi que no
# se podia ordenar ni saber que estaba atrasado. Las nuevas se guardan en
# un formato fijo, 'YYYY-MM-DD HH:MM', y las viejas se siguen mostrando
# tal como se escribieron: no se puede convertir "3 dias" en una fecha
# sin saber desde cuando se contaban.
ENTREGA_PENDIENTE = "PENDIENTE"

# El estado de laboratorio con el que un trabajo deja de necesitar
# seguimiento: ya se lo llevaron.
ESTADO_LAB_ENTREGADO = "Entregado"

def pascua(anio):
    """El domingo de Pascua (algoritmo de Meeus para el calendario gregoriano)."""
    a, b, c = anio % 19, anio // 100, anio % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 19 * l_) // 433
    mes = (h + l_ - 7 * m + 90) // 25
    return date(anio, mes, (h + l_ - 7 * m + 33 * mes + 19) % 32)


def _lunes_siguiente(d):
    """El mismo día si es lunes; si no, el lunes que sigue (Ley 51 de 1983)."""
    return d + timedelta(days=(7 - d.weekday()) % 7)


@functools.lru_cache(maxsize=None)
def festivos_colombia(anio):
    """
    Los festivos de un año: los de fecha fija; los que la Ley 51 de 1983
    (Ley Emiliani) pasa al lunes siguiente; y los que dependen de la
    Pascua (Jueves y Viernes Santo, y Ascensión, Corpus Christi y Sagrado
    Corazón, pasados al lunes).
    """
    fijos = {date(anio, m, d) for m, d in ((1, 1), (5, 1), (7, 20), (8, 7), (12, 8), (12, 25))}
    trasladables = {_lunes_siguiente(date(anio, m, d))
                    for m, d in ((1, 6), (3, 19), (6, 29), (8, 15), (10, 12), (11, 1), (11, 11))}
    p = pascua(anio)
    santos = {p - timedelta(days=3), p - timedelta(days=2)}
    movibles = {_lunes_siguiente(p + timedelta(days=n)) for n in (39, 60, 68)}
    return frozenset(fijos | trasladables | santos | movibles)


def sumar_dias_habiles(desde, dias):
    """
    Suma dias habiles contando de lunes a sabado -- la optica abre el
    sabado, asi que descontarlo prometeria entregas mas tarde de lo real
    --, sin domingos ni festivos: esos dias el laboratorio no trabaja.
    """
    d = desde
    while dias > 0:
        d += timedelta(days=1)
        if d.weekday() != 6 and _sin_hora(d) not in festivos_colombia(d.year):
            dias -= 1
    return d


def _sin_hora(d):
    """El día de una fecha o de una fecha con hora."""
    return d.date() if isinstance(d, datetime) else d


def _leer_entrega(valor):
    """(fecha, trae_hora) o (None, False). Entiende las dos formas que
    escribe la app ('YYYY-MM-DD HH:MM' y 'YYYY-MM-DD') y la que se tecleaba
    a mano antes, día/mes/año ('6/11/2026'), que en Colombia no tiene
    duda: el día va primero. 52 facturas la tienen y, sin leerla, un
    trabajo así no salía nunca como atrasado."""
    t = str(valor or "").strip()
    if not t or t.upper() == ENTREGA_PENDIENTE:
        return None, False
    for formato, largo, hora in (("%Y-%m-%d %H:%M", 16, True), ("%Y-%m-%d", 10, False)):
        try:
            return datetime.strptime(t[:largo], formato), hora
        except ValueError:
            pass
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", t)
    if m:
        try:
            return datetime(int(m.group(3)), int(m.group(2)), int(m.group(1))), False
        except ValueError:
            return None, False
    return None, False

def entrega_a_fecha(valor):
    """
    La fecha de entrega como fecha de verdad, o None si no se puede leer
    (las de texto libre de antes, y las que estan en PENDIENTE).
    """
    return _leer_entrega(valor)[0]

def formatear_entrega(valor):
    """Como se le ensena al cliente. Lo viejo pasa tal cual. Sin hora
    acordada no se inventa una: '6/11/2026' no es «12:00 a. m.»."""
    t = str(valor or "").strip()
    if not t:
        return ""
    if t.upper() == ENTREGA_PENDIENTE:
        return ENTREGA_PENDIENTE
    d, trae_hora = _leer_entrega(t)
    if not d:
        return t
    if not trae_hora:
        return d.strftime('%d/%m/%Y')
    am_pm = "a. m." if d.hour < 12 else "p. m."
    h12 = d.hour % 12 or 12
    return f"{d.strftime('%d/%m/%Y')} {h12}:{d.strftime('%M')} {am_pm}"

def estado_entrega(valor, ahora=None):
    """
    En que punto esta la entrega: ('atrasado'|'hoy'|'manana'|'proximo'|
    'pendiente'|'sin_fecha', texto para mostrar). Solo lo sabe de las
    fechas nuevas; de "3 dias" no se puede deducir nada.
    """
    t = str(valor or "").strip()
    if t.upper() == ENTREGA_PENDIENTE:
        return "pendiente", "Sin fecha acordada"
    d = entrega_a_fecha(t)
    if not d:
        return "sin_fecha", ""
    hoy = (ahora or now_co()).replace(tzinfo=None).date()
    dias = (d.date() - hoy).days
    if dias < 0:
        return "atrasado", f"Atrasado {abs(dias)} {'día' if abs(dias) == 1 else 'días'}"
    if dias == 0:
        return "hoy", "Se entrega hoy"
    if dias == 1:
        return "manana", "Se entrega mañana"
    return "proximo", f"En {dias} días"

def orden_por_entrega(trabajo):
    """
    Para poner arriba lo que hay que atender hoy.

    Primero lo que no se ha entregado y tiene fecha, de lo mas atrasado a
    lo mas lejano. Despues lo que esta en PENDIENTE o con una fecha vieja
    escrita a mano, que no se puede comparar. Y al final lo ya entregado,
    que no hay que perseguir.
    """
    entregado = str(trabajo.get("estado_lab") or "") == ESTADO_LAB_ENTREGADO
    reciente = -valor_numerico_factura(trabajo.get("numero_factura"))
    if entregado:
        return (2, datetime.max, reciente)
    d = entrega_a_fecha(trabajo.get("fecha_entrega"))
    if d:
        return (0, d, reciente)
    return (1, datetime.max, reciente)

def dias_abierto(trabajo, ahora=None):
    """Días transcurridos desde la venta de un trabajo que todavía no
    está entregado. Devuelve None si ya se entregó o si la fecha no se
    puede leer -- nunca lanza excepción."""
    if str((trabajo or {}).get("estado_lab") or "") == ESTADO_LAB_ENTREGADO:
        return None
    try:
        dt = datetime.fromisoformat(
            str(trabajo.get("fecha_venta")).replace("Z", "+00:00"))
        dt = dt.astimezone(TZ_CO) if dt.tzinfo else dt.replace(tzinfo=TZ_CO)
    except (ValueError, TypeError, AttributeError):
        return None
    return ((ahora or now_co()).date() - dt.date()).days

def dias_en_vitrina(fecha_ingreso):
    """Días desde que entró. None si la fecha no se puede leer."""
    try:
        d = datetime.strptime(str(fecha_ingreso)[:10], "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None
    return (now_co().date() - d).days


# ---------------------------------------------------------------------
# Control anual: cuánto hace que no viene un paciente
# ---------------------------------------------------------------------

# El volcado del cuaderno viejo puso esta fecha a las historias que no
# traían una. No es la última visita de nadie: es "no se sabe". Hay 798
# historias con ella, y para 537 pacientes es la fecha más reciente que
# tienen, así que enseñarla como "última visita" sería mentir.
FECHA_DEL_VOLCADO = "2019-01-01"

# Los tramos del control anual. Antes la pantalla solo miraba de 330 a
# 400 días: quien llevaba más de 400 sin volver no salía en ninguna
# lista -- justo el que más falta hace contactar. Son 2.315 personas
# contra las 27 del tramo de siempre, así que no se pueden mezclar en
# una sola lista: se eligen por tramo.
#
# (etiqueta, desde_dias, hasta_dias o None si no hay tope)
TRAMOS_CONTROL = (
    ("Justo al año (330 a 400 días)",        330,  400),
    ("Más de un año (401 días a 2 años)",    401,  730),
    ("Entre 2 y 4 años",                     731, 1460),
    ("Más de 4 años",                       1461, None),
    ("Todos los que ya pasaron el año",      330, None),
)


def tramo_contiene(dias, desde, hasta):
    """¿Caen `dias` dentro del tramo? `hasta=None` es sin tope."""
    if dias is None or dias < desde:
        return False
    return hasta is None or dias <= hasta


def hace_cuanto(dias):
    """
    'hace 8 meses', 'hace 1 año y 2 meses', 'hace 3 años'.

    Para que quien va a escribir por WhatsApp vea de un vistazo si le
    está diciendo "ha pasado un año" a alguien que lleva seis sin
    aparecer.
    """
    if dias is None or dias < 0:
        return ""
    if dias < 30:
        return "hace unos días" if dias else "hoy"
    # Se redondea al mes más cercano, y nunca a cero: 30 días son "1
    # mes", no "0 meses". 365 días salen como "1 año", que es lo que
    # diría una persona.
    meses_totales = max(1, round(dias / 30.44))
    anios, meses = divmod(meses_totales, 12)

    def plural(n, uno, varios):
        return f"{n} {uno if n == 1 else varios}"

    if not anios:
        return "hace " + plural(meses, "mes", "meses")
    if not meses:
        return "hace " + plural(anios, "año", "años")
    return f"hace {plural(anios, 'año', 'años')} y {plural(meses, 'mes', 'meses')}"



# Lo que se contesta en «Último control» casi siempre. Era texto libre y en
# la base salía «6 MSES», «11 MESE S», «1 AÑOS»: con estas a un toque no
# hay que teclearlo, y se sigue pudiendo escribir otra cosa.
OPCIONES_ULTIMO_CONTROL = ("PRIMERA VEZ", "6 MESES", "1 AÑO", "2 AÑOS", "3 AÑOS",
                           "4 AÑOS", "5 AÑOS", "MÁS DE 5 AÑOS", "NO RECUERDA")


def ultimo_control_desde(fecha, hoy):
    """«1 AÑO Y 2 MESES» desde una fecha 'aaaa-mm-dd...' hasta `hoy` (date).

    Para dejar puesto el «Último control» de quien ya vino: su última
    consulta aquí es un dato, no algo que haya que preguntarle. Con la
    misma forma de decirlo que hace_cuanto, en mayúsculas como el resto
    de la historia. Vacío si la fecha no se puede leer o es futura.
    """
    try:
        d = datetime.strptime(str(fecha or "")[:10], "%Y-%m-%d").date()
    except ValueError:
        return ""
    dias = (hoy - d).days
    if dias < 0:
        return ""
    if dias < 30:
        return "MENOS DE 1 MES"
    return hace_cuanto(dias).removeprefix("hace ").upper()

_MESES_ES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
             "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


def fecha_corta(valor, vacio="—"):
    """Una fecha guardada como 'aaaa-mm-dd...' en dd/mm/aaaa, como se lee
    en Colombia y como la piden los date_input de la aplicación. Lo que no
    sea una fecha se devuelve tal cual; un valor vacío, como `vacio`."""
    t = str(valor or "")[:10]
    if not t or t in ("None", "nan"):
        return vacio
    try:
        return datetime.strptime(t, "%Y-%m-%d").strftime("%d/%m/%Y")
    except ValueError:
        return t


def nombre_mes(aaaa_mm):
    """'2026-03' → 'Marzo 2026'. Un desplegable de meses con «2026-03» se
    lee peor que con el nombre del mes."""
    try:
        a, m = str(aaaa_mm).split("-")[:2]
        return f"{_MESES_ES[int(m) - 1].capitalize()} {int(a)}"
    except (ValueError, IndexError):
        return str(aaaa_mm)



def mismo_tramo_mes_anterior(hoy):
    """(desde, hasta) del mes pasado hasta el mismo día que `hoy` (date).

    Para comparar «lo facturado este mes» sin trampa: el 23 de diciembre
    se compara con el 1–23 de noviembre, no con noviembre entero. Si el
    mes pasado no tenía ese día (31 contra un mes de 30), hasta su último
    día."""
    primero = hoy.replace(day=1)
    fin_anterior = primero - timedelta(days=1)
    return (fin_anterior.replace(day=1),
            fin_anterior.replace(day=min(hoy.day, fin_anterior.day)))


def cambio_frente_a(actual, anterior):
    """'+12%' o '-20%': cuánto cambió una cifra frente a la anterior, o None.

    Sin nada el mes pasado no hay con qué comparar (un «+∞ %» no dice
    nada). El signo va con guion normal delante cuando baja: así
    Streamlit pinta la flecha roja hacia abajo."""
    if not anterior:
        return None
    cambio = (actual - anterior) / anterior * 100
    return f"{'+' if cambio >= 0 else '-'}{abs(cambio):.0f}%"

def porcentaje(valor, decimales=1):
    """66.25 → '66,3%'. Con coma decimal, como el resto de cifras de la
    aplicación ('66.3%' se lee a la inglesa)."""
    try:
        return f"{float(valor):.{decimales}f}%".replace(".", ",")
    except (TypeError, ValueError):
        return ""


def pl(n, texto):
    """
    Resuelve los «(s)» y «(es)» de un texto según la cantidad:
    pl(1, " trabajo(s) listo(s)") → " trabajo listo";
    pl(3, " venta(s) menor(es)") → " ventas menores".
    «7 día(s)» en pantalla se lee a medio hacer. «(n)» es para el verbo
    que concuerda: pl(1, " producto(s) no cuadra(n)") → " producto no cuadra".
    """
    try:
        uno = abs(float(n)) == 1
    except (TypeError, ValueError):
        uno = False
    if uno:
        return re.sub(r"\((?:e?s|n)\)", "", texto)
    # devolución(es) → devoluciones: el plural pierde la tilde.
    texto = re.sub(r"ión\(es\)", "iones", texto)
    return re.sub(r"\((e?s|n)\)", r"\1", texto)
