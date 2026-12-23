"""
Graduaciones: leerlas escritas a mano y volverlas a escribir.

Esto vivía dentro de app.py. Se movió aquí tal cual, sin cambiar una
línea: lo único distinto es dónde está.

Es la lógica más delicada del sistema. En las 3.546 historias migradas
las columnas numéricas están vacías: la graduación es texto, y cada
persona la escribió a su manera -- con coma, con punto, sin separador
(-075 son 0,75), con grados, con erratas. De aquí salen la tabla de
evolución del paciente, el prellenado del consultorio y lo que se
imprime en la factura.

La regla que gobierna todo esto: antes de inventar un número, no
devolver nada. Una graduación mal leída acaba en unas gafas mal hechas.

Lo cubren pruebas/unitarias/prueba_rx_numeros.py (contra un catálogo de
325 formas distintas sacadas de la base) y prueba_rx_del_trabajo.py.
"""
import re


# ---------------------------------------------------------------------
# Lo que se admite como graduación
# ---------------------------------------------------------------------

_RX_OJO = r"(?:ODI|AMBOS|AO|OD|OI)"

_RX_NEUTRO = ("NEUTROS", "NEUTRO", "NEUTR", "BALANCE", "BALANC", "PLANO", "BAL", "PL", "N")

# Por encima de esta medida, en milímetros, una cifra de DP ya no puede
# ser de un solo ojo: es la distancia de los dos. Una DNP monocular
# ronda los 30 mm y una DP binocular los 60, así que 40 cae en mitad del
# hueco -- en la base, el monocular más grande es 33 y el binocular más
# pequeño es 53.
DP_MONOCULAR_MAXIMA = 40


# ---------------------------------------------------------------------
# De texto a números
# ---------------------------------------------------------------------

def _rx_a_dioptrias(tok):
    t = str(tok).strip().replace(",", ".")
    signo = -1.0 if t.startswith("-") else 1.0
    cuerpo = t.lstrip("+-")
    if not cuerpo:
        return None
    if "." in cuerpo:
        # Una dioptría no tiene más de dos decimales.
        if cuerpo.count(".") > 1 or len(cuerpo.split(".")[-1]) > 2:
            return None
        try:
            return signo * float(cuerpo)
        except ValueError:
            return None
    if not cuerpo.isdigit():
        return None
    n = len(cuerpo)
    if n == 1:
        return signo * float(cuerpo)
    if n == 2:
        return None            # "-50": casi siempre un punto decimal perdido
    if n in (3, 4):
        return signo * (int(cuerpo) / 100.0)
    return None

def _rx_un_ojo(txt):
    original = re.sub(r"^[\s:=;.]+", "", str(txt)).rstrip(" /.,;-")
    original = re.sub(r"([+-])\s+(?=\d)", r"\1", original)
    if not original:
        return "", True
    if re.search(r"[+-]\s*[+-]", original):
        return original, False

    eje = None
    m = re.search(r"[X×]\s*([0-9]{1,3})\s*°?\s*$", original, re.I) or \
        re.search(r"[X×]\s*([0-9]{1,3})\s*°?", original, re.I)
    resto = original
    if m:
        eje = int(m.group(1))
        if eje > 180:
            return original, False
        resto = original[:m.start()] + " " + original[m.end():]

    neutra = bool(re.match(r"^\s*(" + "|".join(_RX_NEUTRO) + r")\b", resto, re.I))
    if neutra:
        resto = re.sub(r"^\s*(" + "|".join(_RX_NEUTRO) + r")\b", " ", resto,
                       count=1, flags=re.I)
    if re.search(r"[A-Za-zÁÉÍÓÚÑ]", resto):
        return original, False

    nums = re.findall(r"[+-]?\d+(?:[.,]\d+)?", resto)
    if len(nums) > 2:
        return original, False

    if neutra:
        esf, cil = 0.0, None
        if nums:
            cil = _rx_a_dioptrias(nums[0])
            if cil is None:
                return original, False
    else:
        if not nums:
            return original, False
        esf = _rx_a_dioptrias(nums[0])
        if esf is None:
            return original, False
        cil = _rx_a_dioptrias(nums[1]) if len(nums) > 1 else None
        if len(nums) > 1 and cil is None:
            return original, False

    if abs(esf) > 30 or (cil is not None and abs(cil) > 15):
        return original, False

    t_esf = "NEUTRO" if esf == 0.0 else f"{esf:+.2f}"
    if cil is None or cil == 0.0:
        return (t_esf if eje is None else f"{t_esf} x {eje}°"), True
    return f"{t_esf} {-abs(cil):.2f} x {eje if eje is not None else 0}°", True

def _rx_bloque(txt):
    """Un bloque = (etiqueta opcional) + uno o varios ojos."""
    partes = re.split(r"\b(" + _RX_OJO + r")\b", txt, flags=re.I)
    etiqueta = re.sub(r"[\s:;.,/=-]+$", "", partes[0]).strip()
    etiqueta = re.sub(r"\s{2,}", " ", etiqueta)
    if len(partes) <= 1:
        # Sin marca de ojo todo el texto ES la fórmula; tomarlo además
        # como etiqueta duplicaba el valor ("+125 · +1.25").
        return _rx_un_ojo(txt)

    ojos, fiable = [], True
    i = 1
    while i < len(partes):
        nombre = partes[i].upper()
        t, ok = _rx_un_ojo(partes[i + 1] if i + 1 < len(partes) else "")
        if not ok:
            fiable = False
        if t:
            ojos.append(f"{nombre}: {t}")
        i += 2
    if not ojos:
        return txt, False
    cuerpo = " | ".join(ojos)
    return (f"{etiqueta} · {cuerpo}" if etiqueta else cuerpo), fiable

def _rx_a_numeros(texto):
    """
    De la graduación de UN ojo escrita a mano saca (esfera, cilindro, eje)
    en números, para poder sembrarla en los campos de Refracción.

    En la base no hay ni una sola historia con las columnas numéricas
    (esfera_od y compañía) llenas: las 3.546 guardan la graduación como
    texto en rx_final_od / rx_final_oi, y escrito de todas las maneras
    posibles -- "N", "NEUTRO", "-0,50", "-075" (que son -0,75),
    "+250" (que son +2,50), "N-050 X 0". Por eso esto no lee el texto
    directamente: se lo pasa a _rx_un_ojo(), que ya sabe normalizar todo
    eso y además avisa cuando no se puede fiar, y solo interpreta su
    salida, que tiene un único formato fijo.

    Devuelve None cuando no se puede leer con seguridad. Preferible a
    adivinar: una esfera mal sembrada se puede guardar como si fuera la
    medida nueva del paciente.
    """
    # Dos maneras de escribir que _rx_un_ojo no reconoce y aquí sí hacen
    # falta. El asterisco como eje importa más de lo que parece: sin
    # cambiarlo, una fórmula del tipo "N -X,XX*90" se leía con eje 0 y
    # el eje se perdía en silencio, que es peor que no leer la fórmula.
    # Y "ESF" al final solo quiere decir que no hay cilindro.
    crudo = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", "X", str(texto or ""))
    crudo = re.sub(r"\s+ESF\.?\s*$", "", crudo, flags=re.I)
    norm, fiable = _rx_un_ojo(crudo)
    if not norm or not fiable:
        return None
    if norm.upper().startswith("NEUTRO"):
        esfera = 0.0
        resto = norm[norm.upper().index("NEUTRO") + 6:]
    else:
        m = re.match(r"\s*([+-]\d+\.\d{2})", norm)
        if not m:
            return None
        esfera = float(m.group(1))
        resto = norm[m.end():]
    m_cil = re.search(r"(-\d+\.\d{2})", resto)
    cilindro = float(m_cil.group(1)) if m_cil else 0.0
    m_eje = re.search(r"x\s*(\d{1,3})\s*°", resto, re.I)
    eje = int(m_eje.group(1)) if m_eje else 0
    if not (0 <= eje <= 180):
        return None
    return esfera, cilindro, eje

def rx_string_a_numeros(rx_str):
    """
    Inverso de build_rx_string(): convierte '+1.75 -0.75 x 0°' de vuelta
    a (esfera, cilindro, eje) como floats/int, para prellenar los
    number_input al editar una fórmula ya guardada. Nunca lanza
    excepción -- ante cualquier formato no reconocido, devuelve ceros.
    """
    if not rx_str or str(rx_str).upper() in ("N/A", "NEUTRO", ""):
        return 0.0, 0.0, 0
    try:
        s = str(rx_str).upper().replace('X', ' ').replace('°', '')
        parts = s.split()
        # "NEUTRO" como primer token es el placeholder de esfera=0 (lo usa
        # build_rx_string cuando la esfera es cero pero SÍ hay cilindro/eje,
        # ej: "NEUTRO -3.75 x 160°"). Antes, intentar convertir "NEUTRO" a
        # float lanzaba una excepción que descartaba TODO el resultado
        # (incluyendo cilindro y eje, que sí eran válidos) y devolvía ceros
        # -- por eso al reabrir para editar, esos dos campos aparecían en
        # blanco aunque sí estaban guardados correctamente en la BD.
        if parts and parts[0] == "NEUTRO":
            parts[0] = "0"
        if len(parts) == 1:
            return float(parts[0]), 0.0, 0
        if len(parts) >= 3:
            return float(parts[0]), float(parts[1]), int(float(parts[2]))
    except (ValueError, IndexError):
        pass
    return 0.0, 0.0, 0

def normalizar_cil_eje(cilindro, eje):
    """
    Misma corrección que force_negative_cyl/wrap_eje, pero como función
    pura (sin session_state) para usar DESPUÉS de un st.form_submit_button
    -- Streamlit no permite on_change en widgets dentro de un st.form(),
    así que en "Editar Historia" y "Editar Reciente" (que sí usan forms)
    la corrección se aplica aquí, sobre el valor ya enviado, en vez de
    en vivo mientras se digita.
    """
    if cilindro > 0:
        cilindro = -abs(cilindro)
    if eje < 0:
        eje = 175
    elif eje > 175:
        eje = 0
    return cilindro, eje


# ---------------------------------------------------------------------
# Leer una fórmula entera
# ---------------------------------------------------------------------

def interpretar_rx(texto):
    """Devuelve (texto, fiable). Si no es fiable, el texto es el original."""
    if texto is None:
        return "", True
    crudo = str(texto).strip()
    if not crudo:
        return "", True

    # --- limpieza general ---
    t = re.sub(r"-{2,}", "-", crudo).strip()          # doble guion
    t = re.sub(r"[\s/.,-]+$", "", t)                  # barra/basura final
    t = re.sub(r"(?<=\d)\s*\*\s*(?=\d)", "X", t)      # * como eje
    t = re.sub(r"([X×])\s*[Oo](?![A-Za-z0-9])", r"\g<1>0", t)   # eje con letra O
    t = re.sub(r"(?<=\d)\.{2,}(?=\d)", ".", t)        # punto doble
    t = re.sub(r"(?<=\d)\.{2,}(?!\d)", " ", t)
    # "+3.00X0.75X100" -> la primera X es el menos del cilindro
    t = re.sub(r"(\d)[X×]\s*(\d+[.,]\d+)\s*[X×]\s*(\d{1,3})\b", r"\1 -\2 X\3", t)
    t = re.sub(r"(\d)[X×]\s*-(\d+[.,]\d+)\s*[X×]\s*(\d{1,3})\b", r"\1 -\2 X\3", t)
    # "N-0,5090" -> "N -0,50 X 90": el eje quedó pegado al valor
    t = re.sub(r"(\d[.,]\d{2})(\d{2,3})(?![\d.,])", r"\1 X\2", t)

    extra = []

    def _sacar(patron, etq=None, trans=None):
        nonlocal t
        m = re.search(patron, t, re.I)
        if not m:
            return
        val = re.sub(r"\s+", " ", m.group(1)).strip(" .,-:")
        if trans:
            val = trans(val)
        if val:
            extra.append(f"{etq} {val}" if etq else val)
        t = t[:m.start()] + " " + t[m.end():]

    # La AV va al final y se lo lleva todo; se saca la primera.
    _sacar(r"\bAV\b\s*:?\s*(.+)$", "AV")
    _sacar(r"\bALT\.?\s*(?:BIF\.?)?\s*:?\s*([0-9].{0,20})$", "ALT")
    m_add = re.search(r"\b(?:ADD|ADIC(?:ION)?)\s*[:.]?\s*([+-]?\d+(?:[.,]\d+)?)\b", t, re.I)
    if m_add:
        v = _rx_a_dioptrias(m_add.group(1))
        if v is not None and 0 < abs(v) <= 6:
            extra.append(f"ADD {abs(v):+.2f}")
            t = t[:m_add.start()] + " " + t[m_add.end():]
    _sacar(r"\bDP\s*[:.]?\s*(\d{2,3}\s*/\s*\d{2,3}|\d{2,3})\b", "DP",
           lambda v: re.sub(r"\s+", "", v))
    t = re.sub(r"\bESF(?:ERICO)?\b", " ", t, flags=re.I)

    cola = " · ".join(extra)
    t = re.sub(r"^[\s/.,;]+", "", t).rstrip(" /.,;-")
    if not t:
        return (cola, True) if cola else ("", True)

    # --- varias personas o varias graduaciones en el mismo campo ---
    # Un bloque nuevo empieza donde aparece texto (un nombre, "CERCA",
    # "LEJOS") justo antes de un ojo, estando ya dentro de la cadena.
    cortes = [0]
    for m in re.finditer(r"(?<=[\s/])([A-ZÁÉÍÓÚÑ][A-ZÁÉÍÓÚÑ.\s]{1,28}?)\s*:?\s*(?=\b" + _RX_OJO + r"\b)",
                         t, re.I):
        if re.fullmatch(r"\s*" + _RX_OJO + r"[\s:.]*", m.group(1), re.I):
            continue
        # Un corte solo vale si ANTES ya apareció un ojo. Sin esto,
        # "DRA ASTRID OD: -1,00" se partía en "DRA" + "ASTRID OD: ...".
        if m.start() > 0 and re.search(r"\b" + _RX_OJO + r"\b", t[:m.start()], re.I):
            cortes.append(m.start())
    cortes.append(len(t))
    trozos = [re.sub(r"^[\s/.,;]+", "", t[cortes[i]:cortes[i + 1]]).rstrip(" /.,;-")
              for i in range(len(cortes) - 1)]
    trozos = [z for z in trozos if z]

    salida, fiable = [], True
    for z in trozos:
        r, ok = _rx_bloque(z)
        if not ok:
            fiable = False
        if r:
            salida.append(r)
    if not salida:
        return crudo, False
    if not fiable:
        return crudo, False
    texto_final = "   //   ".join(salida)
    return (f"{texto_final} · {cola}" if cola else texto_final), True

def interpretar_adicion(texto):
    if not texto:
        return "", True
    crudo = str(texto).strip()
    nums = re.findall(r"[+-]?\d+(?:[.,]\d+)?", crudo)
    sin_etq = re.sub(r"\b(ADD|ADIC(?:ION)?)\b", "", crudo, flags=re.I)
    if len(nums) != 1 or re.search(r"[A-Za-zÁÉÍÓÚÑ]", sin_etq):
        return crudo, False
    v = _rx_a_dioptrias(nums[0])
    if v is None or not (0 < abs(v) <= 6):
        return crudo, False
    return f"{abs(v):+.2f}", True

def rx_del_trabajo(formula):
    """
    Saca de la fórmula de un trabajo del registro antiguo la graduación
    de cada ojo y la adición, para poder ponerla en la tabla de
    evolución al lado de las historias clínicas.

    Hasta ahora esa tabla se armaba SOLO con las historias, y en el
    archivo viejo la mayoría de la gente no tiene historia: su
    graduación está anotada en el trabajo. Quedaba a la vista más abajo,
    dentro de cada trabajo, pero no se podía comparar de un vistazo --
    que es justo para lo que sirve la tabla.

    Devuelve (od, oi, adicion, etiqueta, fiable). Cuando no se puede
    interpretar, o cuando la casilla trae DOS graduaciones (lejos y
    cerca, o dos personas), devuelve fiable=False y no se mete en la
    tabla: ahí la fórmula se sigue leyendo entera en su trabajo.
    """
    texto, fiable = interpretar_rx(formula)
    if not texto or not fiable or "//" in texto:
        return "", "", "", "", False

    adicion = ""
    m_add = re.search(r"\bADD\s*:?\s*([+-]?\d+[.,]\d+)", texto)
    if m_add:
        # Con coma o con punto: en el Excel se escribía de las dos
        # maneras, y en la tabla tienen que verse iguales.
        adicion = m_add.group(1).replace(",", ".")

    # La etiqueta va delante del primer ojo ("CERCA · OD: ..."): dice
    # que esa graduación no es la de lejos, y sin ella la tabla mentiría.
    etiqueta = ""
    m_etq = re.match(r"\s*([^·|]+?)\s*·\s*(?=" + _RX_OJO + r"\s*:)", texto)
    if m_etq:
        etiqueta = m_etq.group(1).strip()

    hallados = re.findall(r"\b(" + _RX_OJO + r")\s*:\s*([^|·]+)", texto)
    etiquetas = [k.upper() for k, _ in hallados]
    # Un ojo repetido significa DOS graduaciones en la misma casilla
    # ("OD: ... OI: ... / OD : ... OI: ..."), que es la de lejos y la de
    # cerca, o la de dos personas. Quedarse con una sin decirlo sería
    # peor que no mostrarla: la fórmula se lee entera en su trabajo.
    if len(etiquetas) != len(set(etiquetas)):
        return "", "", "", "", False
    ojos = {k: v.strip() for k, v in zip(etiquetas, [v for _, v in hallados])}
    ambos = ojos.get("ODI") or ojos.get("AO") or ojos.get("AMBOS") or ""
    od = ojos.get("OD") or ambos
    oi = ojos.get("OI") or ambos
    if not (od or oi):
        return "", "", "", "", False
    return od, oi, adicion, etiqueta, True

def tiene_formula(historia):
    """¿Esta historia clínica trae una fórmula de verdad?

    No basta con mirar si el campo está vacío: cuando se factura con
    "No aplica", la fórmula se guarda como el TEXTO "N/A", que no está
    vacío y pasaba por fórmula buena.
    """
    for campo in ("rx_final_od", "rx_final_oi"):
        valor = str((historia or {}).get(campo) or "").strip().upper()
        if valor and valor not in ("N/A", "NA", "-", "NINGUNA", "SIN RX"):
            return True
    return False

def get_cerca_rx(rx_str, adicion_val):
    if not rx_str or rx_str == "N/A": return "N/A"
    try:
        add_f = float(str(adicion_val).replace('+', '').strip()) if adicion_val else 0.0
        if "X" not in rx_str.upper():
            esfera = 0.0 if "NEUTRO" in rx_str.upper() else float(rx_str)
            esf_cerca = esfera + add_f
            return "NEUTRO" if esf_cerca == 0.0 else f"{esf_cerca:+.2f}"
        parts = rx_str.upper().replace('X', ' ').split()
        if len(parts) >= 3:
            esfera = 0.0 if parts[0] in ['N', 'NEUTRO'] else float(parts[0])
            cilindro = float(parts[1])
            eje = int(float(parts[2].replace('°', '')))
            esf_cerca = esfera + add_f
            sph_cerca_str = "NEUTRO" if esf_cerca == 0.0 else f"{esf_cerca:+.2f}"
            if cilindro == 0.0: return sph_cerca_str
            return f"{sph_cerca_str} {cilindro:.2f} x {eje}°"
    except Exception: pass
    return rx_str


# ---------------------------------------------------------------------
# De números a texto
# ---------------------------------------------------------------------

def build_rx_string(sph, cyl, axis):
    sph_str = "NEUTRO" if sph == 0.0 else f"{sph:+.2f}"
    if cyl == 0.0: return sph_str
    cyl_neg = -abs(cyl)
    return f"{sph_str} {cyl_neg:.2f} x {int(axis)}°"

def format_rx_ui(rx_str):
    """Como se MUESTRA e IMPRIME una formula. Pasa por el interprete,
    asi que una Rx del registro antiguo ("+150-050X105") sale en el
    formato de hoy ("+1.50 -0.50 x 105°") tanto en pantalla como en el
    PDF y en la factura impresa. Lo que no se puede leer con certeza
    sale tal como se escribio."""
    if not rx_str or rx_str == "N/A": return "N/A"
    rx_str = str(rx_str).strip().upper()
    _leida, _fiable = interpretar_rx(rx_str)
    if _fiable and _leida:
        return _leida
    if "0.00 X 0" in rx_str or "0.0 X 0" in rx_str:
        clean = rx_str.split("0.0")[0].strip()
        if clean: return clean
    return rx_str

def format_add(add_val):
    if not add_val: return ""
    val_str = str(add_val).strip().upper()
    if val_str in ["0", "0.0", "0.00", "+0.00", "-0.00", "N/A", "NEUTRO"]: 
        return ""
    # El registro antiguo escribia la adicion como "+275" en vez de
    # "+2.75", y asi salia impresa en la factura que se le entrega al
    # paciente. Si no se puede leer con certeza se deja el texto tal cual.
    leida, fiable = interpretar_adicion(val_str)
    return leida if fiable else val_str


# ---------------------------------------------------------------------
# Distancia pupilar
# ---------------------------------------------------------------------

def parse_dp_individual(dp_str):
    if not dp_str or dp_str == "N/A": return "N/A", "N/A"
    dp_str = str(dp_str).upper()
    if "/" in dp_str:
        parts = dp_str.split("/")
        return parts[0].strip(), parts[1].strip()
    return dp_str, "N/A"

def calcular_dp_combinada(dp_od, dp_oi):
    """
    Devuelve la DP lista para imprimir, en formato 'cerca/lejos'
    (ej: '60/62'), o '' si no se puede leer.

    El campo de DP admite DOS anotaciones distintas, y las dos son
    válidas en la óptica:

      · DNP, una por ojo (31/31). Son distancias naso-pupilares: del
        centro de la nariz a cada pupila. La DP de lejos es la SUMA.
      · La DP binocular ya calculada, anotada lejos y cerca (64/62 o
        62/64, que se escribe de las dos formas).

    Sumar las dos cifras siempre era el error: una anotación binocular
    acababa impresa como 126 mm, que ningún laboratorio puede montar.
    Se distinguen por el tamaño, y no hay zona gris: una DNP de un ojo
    anda por los 30 mm y una DP binocular por los 60. Medido sobre la
    base real: 156 parejas monoculares, ninguna pasa de 33; 4 parejas
    binoculares, ninguna baja de 53; y cero casos mezclados.

    Cuál de las dos cifras binoculares es la de cerca no hace falta
    adivinarlo por el orden en que se escribió: la de cerca SIEMPRE es
    la menor, porque los ojos convergen al enfocar de cerca.
    """
    try:
        od = float(str(dp_od).strip())
        oi = float(str(dp_oi).strip())
    except (ValueError, TypeError):
        return ""

    fmt = lambda v: f"{v:.0f}" if v == int(v) else f"{v:.1f}"
    if od > DP_MONOCULAR_MAXIMA and oi > DP_MONOCULAR_MAXIMA:
        # Ya es binocular: no se suma nada, solo se ordena.
        return f"{fmt(min(od, oi))}/{fmt(max(od, oi))}"
    lejos = od + oi
    return f"{fmt(lejos - 2)}/{fmt(lejos)}"

def dnp_por_ojo(dp_bruta):
    """Las DNP de cada ojo para la cuadrícula de la receta clínica, o
    ('', '') si el campo no las trae.

    La columna se llama DNP: es la distancia de la nariz a CADA pupila.
    Cuando lo anotado es la DP binocular (lejos y cerca), esos números
    no son de un ojo ni del otro, y ponerlos ahí diría que el paciente
    tiene 62 mm en el derecho y 64 en el izquierdo. En ese caso las
    casillas van vacías: el dato real sale completo en la línea
    'DP TOTAL (Cerca/Lejos)' de más abajo.
    """
    od, oi = parse_dp_individual(dp_bruta)
    try:
        if float(str(od).strip()) > DP_MONOCULAR_MAXIMA and \
           float(str(oi).strip()) > DP_MONOCULAR_MAXIMA:
            return "", ""
    except (ValueError, TypeError):
        pass
    def limpio(v):
        # Solo números: 'N/A/N/A' se parte en cuatro trozos y dejaba una
        # "N" en la casilla de un ojo y una "A" en la del otro.
        v = str(v or "").strip()
        try:
            float(v.replace(",", "."))
        except ValueError:
            return ""
        return v
    return limpio(od), limpio(oi)

def dp_para_imprimir(dp_bruta):
    """El texto de la DP tal como va en la factura, la orden y la
    receta, o '' si no hay nada que imprimir.

    Sin esto, un campo con '/', 'N/A' o 'N/A/N/A' --hay 26 así en la
    base-- salía impreso como un escueto 'DP: /'.
    """
    calculada = calcular_dp_combinada(*parse_dp_individual(dp_bruta))
    if calculada:
        return calculada
    bruta = str(dp_bruta or "").strip()
    if bruta.upper().replace("/", "").replace("N/A", "").replace("NA", "").strip() == "":
        return ""
    return bruta


# ---------------------------------------------------------------------
# DNP: la DP de cada ojo
# ---------------------------------------------------------------------
# En la óptica la DP se anota como DNP, una por ojo: OD/OI, p. ej. 31/31.
# Una de cada tres gafas vendidas desde agosto de 2026 salió sin ella:
# el Consultorio dejaba guardar la historia sin DP, la venta la copiaba
# vacía y la orden llegaba así al laboratorio.

DNP_MIN, DNP_MAX = 20, 40


def normalizar_dnp(valor):
    """'31 mm' -> '31', '31,5' -> '31.5', 'N/A' -> ''. Lo que no es un
    número se deja tal cual, en mayúsculas, para poder avisarlo."""
    t = str(valor or "").strip().upper().replace("MM", "").replace(",", ".").strip()
    if t in ("N/A", "NA", "-", "/"):
        return ""
    try:
        return f"{float(t):g}"
    except ValueError:
        return t


def problema_dnp(valor):
    """Qué tiene de raro lo escrito como DNP de un ojo, o None. Vacío no
    es un problema aquí: de eso se encarga falta_dnp()."""
    t = normalizar_dnp(valor)
    if not t:
        return None
    try:
        mm = float(t)
    except ValueError:
        return f"«{str(valor).strip()}» no es una medida: escribe solo los milímetros, p. ej. 31."
    if 50 <= mm <= 80:
        return (f"{t} mm es la DP de los dos ojos juntos. Aquí va la de este "
                f"ojo (DNP), más o menos la mitad: p. ej. 31/31.")
    if not DNP_MIN <= mm <= DNP_MAX:
        return f"{t} mm no parece una DNP: la de un ojo suele estar entre 25 y 38 mm."
    return None


def dnp_de(dp):
    """La DP guardada, partida en (OD, OI). '31/31' -> ('31', '31');
    'N/A/N/A' -> ('', ''); '/30' -> ('', '30')."""
    t = str(dp or "").strip().upper().replace("N/A", "")
    od, _, oi = t.partition("/")
    return normalizar_dnp(od), normalizar_dnp(oi)


def dp_desde_dnp(od, oi):
    """Cómo se guarda: 'OD/OI'. Sin ninguna de las dos, ''; con una sola,
    la otra queda vacía en su sitio ('31/', '/30') para que no se lea
    la del OI como si fuera la del OD."""
    od, oi = normalizar_dnp(od), normalizar_dnp(oi)
    if not od and not oi:
        return ""
    return f"{od}/{oi}"


def falta_dnp(od, oi):
    """Los ojos a los que les falta la DNP: [], ['OD'], ['OI'] o los dos."""
    return [ojo for ojo, v in (("OD", od), ("OI", oi)) if not normalizar_dnp(v)]


# ---------------------------------------------------------------------
# Altura focal
# ---------------------------------------------------------------------
# Un bifocal o un progresivo no se puede montar sin la altura focal. De
# las 36 ventas así desde agosto de 2026, solo 3 la llevaban. Al facturar
# se recuerda tomarla en dos casos: cuando se elige el formato
# bifocal/progresivo, y cuando la fórmula se escribe a mano y trae
# adición.

def necesita_altura_focal(formato="", formula_externa=False, adicion=0):
    """¿Hay que recordar la altura focal en esta factura?"""
    f = str(formato or "").upper()
    if "BIFOCAL" in f or "PROGRESIV" in f:
        return True
    if not formula_externa:
        return False
    try:
        return float(str(adicion or 0).replace("+", "").replace(",", ".")) > 0
    except ValueError:
        return False


def normalizar_altura_focal(valor):
    """'18' -> '18 MM', '18,5' -> '18.5 MM', '' -> ''. En mayúsculas
    porque así están guardadas ('23 MM'): la factura pasa todo a
    mayúsculas. Antes se quedaba solo con los dígitos, y '18,5' acababa
    en '185 mm'."""
    m = re.search(r"\d+(?:[.,]\d+)?", str(valor or ""))
    if not m:
        return ""
    return f"{float(m.group(0).replace(',', '.')):g} MM"


# ---------------------------------------------------------------------
# Cuánto cambió frente a la graduación anterior
# ---------------------------------------------------------------------

def _dif(v):
    """+0.50 / −0.25, con el signo menos de verdad."""
    return f"{'+' if v > 0 else '−'}{abs(v):.2f}"


def cambios_de_formula(anterior, actual):
    """
    Lo que cambió de la graduación anterior a la de hoy, en frases cortas:
    ["OD esfera −0.50", "OI cilindro −0.25", "OI eje 170° → 10°", "ADD +0.25"].

    anterior / actual: {"od": (esf, cil, eje) o None, "oi": …, "adicion": float}.
    Un ojo sin graduación anterior no se compara. El eje solo cuenta si hay
    cilindro (sin él no significa nada) y como ángulo: 175° y 0° son casi
    iguales. Diferencias de menos de 0,125 no cuentan (son el redondeo).
    Lista vacía: no cambió nada.
    """
    out = []
    for ojo in ("od", "oi"):
        a, h = (anterior or {}).get(ojo), (actual or {}).get(ojo)
        if not a or not h:
            continue
        nombre = ojo.upper()
        d_esf = float(h[0]) - float(a[0])
        d_cil = float(h[1]) - float(a[1])
        if abs(d_esf) >= 0.125:
            out.append(f"{nombre} esfera {_dif(d_esf)}")
        if abs(d_cil) >= 0.125:
            out.append(f"{nombre} cilindro {_dif(d_cil)}")
        if float(h[1]) and float(a[1]):
            ea, eh = int(a[2]) % 180, int(h[2]) % 180
            if min(abs(ea - eh), 180 - abs(ea - eh)) >= 5:
                out.append(f"{nombre} eje {ea}° → {eh}°")
    d_add = float((actual or {}).get("adicion") or 0) - float((anterior or {}).get("adicion") or 0)
    if abs(d_add) >= 0.125:
        out.append(f"ADD {_dif(d_add)}")
    return out

