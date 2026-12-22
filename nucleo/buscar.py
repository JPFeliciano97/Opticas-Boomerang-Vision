"""
Buscar a un paciente aunque no se escriba exacto.

El buscador del historial le pide a la base lo EXACTO: el documento o el
celular completos, o todas las palabras del nombre (tolera tildes, S/Z,
B/V e I/Y). Eso no encuentra a quien se escribió con una letra de más o
de menos («RODRIGES» por RODRIGUEZ, «ALEJNDRA»), con otra grafía que
suena igual («JHON» y «JOHN», «KAREN» y «CAREN»), por un trozo del
documento o del celular, o con una cifra del documento mal tecleada.

Aquí está la parte que no es pantalla: un índice de todas las personas
(pacientes, historias, facturas y el cuaderno viejo) y la comparación
que da, para lo que se escribió, los PARECIDOS ordenados de más a menos
parecido, cada uno con el motivo («se escribió RODRIGES, está como
RODRIGUEZ», «el celular termina en 4567»). Lo exacto lo sigue trayendo
la búsqueda de siempre; esto añade lo que se le escapaba.
"""
import re

from nucleo.nombres import cifras_distintas, normalizar_texto_busqueda

# Palabras que unos escriben y otros no: no cuentan para buscar.
PALABRAS_VACIAS = {"DE", "DEL", "LA", "LAS", "LOS", "Y", "E", "SAS", "LTDA"}

# Puntos por cómo se parece cada palabra escrita a una del nombre.
EXACTA, SUENA_IGUAL, EMPIEZA, UNA_LETRA, DOS_LETRAS = 1.0, 0.95, 0.85, 0.8, 0.65
# Por debajo de esto no se enseña: ya no se parece.
MINIMO = 0.6


# ---------------------------------------------------------------------
# Cómo suena una palabra
# ---------------------------------------------------------------------

def clave_fonetica(palabra):
    """
    La palabra como SUENA en español de Colombia, para que la misma
    persona escrita de dos maneras dé lo mismo:

      · sin tildes (PEÑA = PENA, GÓMEZ = GOMEZ);
      · la H no suena (JHON = JOHN = JON), salvo en la CH;
      · S, Z y la C de CE/CI suenan igual (GONZALES = GONZALEZ);
      · la C de CA/CO/CU, la K y la QU suenan igual (CAREN = KAREN);
      · B y V; I e Y; LL e Y; W y U;
      · las letras dobles valen como una (JESSICA = JESICA).

    No se juntan la G y la J: RODRIGUEZ y RODRIGES deben quedar a una
    letra, no más lejos.
    """
    s = re.sub(r"[^A-Z]", "", normalizar_texto_busqueda(palabra))
    if not s:
        return ""
    s = s.replace("CH", "0")            # se guarda la CH antes de quitar la H
    s = s.replace("H", "")
    s = s.replace("LL", "Y")
    s = s.replace("QU", "K").replace("Q", "K")
    s = re.sub(r"C(?=[EI])", "S", s)
    s = s.replace("C", "K").replace("Z", "S")
    s = s.replace("V", "B").replace("W", "U").replace("Y", "I")
    s = s.replace("0", "CH")
    return re.sub(r"(.)\1+", r"\1", s)


def palabras_de_busqueda(texto):
    """Las palabras de un nombre que cuentan para buscar, tal cual
    (normalizadas) y como suenan: [(palabra, clave_fonetica), ...]."""
    out = []
    for p in re.split(r"[^A-Z]+", normalizar_texto_busqueda(texto)):
        if len(p) < 2 or p in PALABRAS_VACIAS:
            continue
        clave = clave_fonetica(p)
        if clave:
            out.append((p, clave))
    return out


def solo_cifras(texto):
    return "".join(ch for ch in str(texto or "") if ch.isdigit())


def celular_limpio(texto):
    """El celular con solo sus cifras y sin el 57 de Colombia."""
    c = solo_cifras(texto)
    return c[2:] if c.startswith("57") and len(c) == 12 else c


def distancia(a, b, tope=2):
    """
    Cuántas letras hay que poner, quitar, cambiar o voltear (dos vecinas)
    para pasar de una palabra a la otra, hasta `tope`; tope + 1 si son
    más. Damerau-Levenshtein, cortando en cuanto se pasa del tope.
    """
    if a == b:
        return 0
    if abs(len(a) - len(b)) > tope:
        return tope + 1
    previa2, previa = None, list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        actual = [i] + [0] * len(b)
        for j, cb in enumerate(b, 1):
            actual[j] = min(previa[j] + 1, actual[j - 1] + 1, previa[j - 1] + (ca != cb))
            if previa2 is not None and i > 1 and j > 1 and ca == b[j - 2] and a[i - 2] == cb:
                actual[j] = min(actual[j], previa2[j - 2] + 1)
        if min(actual) > tope:
            return tope + 1
        previa2, previa = previa, actual
    return min(previa[-1], tope + 1)


def tope_de_letras(palabra):
    """Cuántas letras distintas se le perdonan a una palabra escrita:
    ninguna si es muy corta (ANA no es ANDREA), una de 4 a 6, dos desde 7."""
    n = len(palabra)
    return 0 if n < 4 else 1 if n < 7 else 2


# ---------------------------------------------------------------------
# El índice
# ---------------------------------------------------------------------

def clave_de_identidad(documento, nombre):
    """La misma clave que usa el buscador de siempre: por el documento si
    lo hay, y si no por el nombre."""
    doc = solo_cifras(documento)
    return f"DOC:{doc}" if doc else f"NOM:{normalizar_texto_busqueda(nombre)}"


def armar_indice(filas):
    """
    filas: [{documento, nombre, celular, activo, legado}, ...], de todas
    las tablas. Junta las filas de la misma persona (por documento, y el
    nombre suelto con el documento cuando alguna fila trae los dos) y
    deja listo lo que hace falta para buscar rápido.
    """
    identidades = {}
    nombre_a_doc = {}
    for f in filas:
        nombre = " ".join(str(f.get("nombre") or "").split())
        doc_tal_cual = str(f.get("documento") or "").strip().upper()
        doc = solo_cifras(doc_tal_cual)
        cel = celular_limpio(f.get("celular"))
        if not (doc or nombre or cel):
            continue
        if nombre and doc:
            nombre_a_doc.setdefault(normalizar_texto_busqueda(nombre), doc)
        k = clave_de_identidad(doc, nombre)
        if k == "NOM:":
            continue
        # El documento se guarda tal cual (un pasaporte lleva letras: con
        # solo sus cifras no se hallaría después su historial).
        ide = identidades.setdefault(k, {"documento": doc_tal_cual or None, "nombre": None,
                                         "celular": None, "activo": False, "n_legado": 0,
                                         "nombres": set(), "celulares": set()})
        if nombre:
            ide["nombres"].add(nombre)
            # El nombre que se enseña: el de la ficha activa si la hay.
            if f.get("activo") or not ide["nombre"]:
                ide["nombre"] = nombre
        if cel:
            ide["celulares"].add(cel)
            ide["celular"] = ide["celular"] or cel
        if f.get("activo"):
            ide["activo"] = True
            ide["celular"] = cel or ide["celular"]
        if f.get("legado"):
            ide["n_legado"] += 1

    # El nombre suelto con el documento, solo si alguna fila trae los dos.
    for k in [k for k in identidades if k.startswith("NOM:")]:
        doc = nombre_a_doc.get(k[4:])
        destino = f"DOC:{doc}" if doc else None
        if not destino or destino not in identidades:
            continue
        suelta = identidades.pop(k)
        ide = identidades[destino]
        ide["n_legado"] += suelta["n_legado"]
        ide["activo"] = ide["activo"] or suelta["activo"]
        ide["nombres"] |= suelta["nombres"]
        ide["celulares"] |= suelta["celulares"]
        ide["nombre"] = ide["nombre"] or suelta["nombre"]
        ide["celular"] = ide["celular"] or suelta["celular"]

    por_palabra = {}         # clave fonética → identidades que la llevan
    for k, ide in identidades.items():
        palabras = {}
        for n in ide["nombres"]:
            for tal_cual, suena in palabras_de_busqueda(n):
                palabras.setdefault(suena, set()).add(tal_cual)
        ide["palabras"] = palabras
        for suena in palabras:
            por_palabra.setdefault(suena, set()).add(k)

    # Para hallar rápido las palabras a una o dos letras: cada palabra
    # sin una de sus letras (la idea de SymSpell). Dos palabras a una
    # letra comparten alguna de esas formas.
    sin_una = {}
    for suena in por_palabra:
        for i in range(len(suena)):
            sin_una.setdefault(suena[:i] + suena[i + 1:], set()).add(suena)
        sin_una.setdefault(suena, set()).add(suena)
    por_inicio = {}
    for suena in por_palabra:
        for n in range(3, len(suena)):
            por_inicio.setdefault(suena[:n], set()).add(suena)
    return {"identidades": identidades, "por_palabra": por_palabra,
            "sin_una": sin_una, "por_inicio": por_inicio}


# ---------------------------------------------------------------------
# Buscar
# ---------------------------------------------------------------------

def _palabras_parecidas(indice, suena):
    """{palabra del índice: (puntos, cómo)} para una palabra escrita."""
    out = {}
    if suena in indice["por_palabra"]:
        out[suena] = (SUENA_IGUAL, "igual")
    tope = tope_de_letras(suena)
    if tope:
        candidatas = set()
        formas = {suena} | {suena[:i] + suena[i + 1:] for i in range(len(suena))}
        for f in formas:
            candidatas |= indice["sin_una"].get(f, set())
        if tope >= 2:
            # A dos letras: lo que comparte una forma con dos letras menos.
            for f in list(formas):
                for i in range(len(f)):
                    candidatas |= indice["sin_una"].get(f[:i] + f[i + 1:], set())
        for c in candidatas:
            if c in out:
                continue
            d = distancia(suena, c, tope)
            if d == 1:
                out[c] = (UNA_LETRA, "una letra")
            elif d == 2 and tope >= 2:
                out[c] = (DOS_LETRAS, "dos letras")
    if len(suena) >= 3:
        for c in indice["por_inicio"].get(suena, ()):
            if c not in out:
                out[c] = (EMPIEZA, "empieza")
    return out


def _nombre_que_coincide(ide, palabras):
    """El nombre de la persona que trae lo que se halló, si no es el que
    se enseña; None si es ese mismo."""
    def de(n):
        return {p for p, _ in palabras_de_busqueda(n)}
    if palabras <= de(ide.get("nombre")):
        return None
    mejor = max(ide["nombres"], key=lambda n: (len(palabras & de(n)), -len(n)), default=None)
    return mejor if mejor and len(palabras & de(mejor)) > len(palabras & de(ide.get("nombre"))) else None


def _puntos_cifras(cifras, ide):
    """(puntos, motivo) de unas cifras escritas frente al documento y los
    celulares de una persona; (0, None) si no se parecen."""
    mejor = (0, None)
    n = len(cifras)

    def subir(p, motivo):
        nonlocal mejor
        if p > mejor[0]:
            mejor = (p, motivo)

    doc = solo_cifras(ide.get("documento"))
    if doc:
        if doc == cifras:
            subir(1.0, "mismo documento")
        elif n >= 5 and (doc.startswith(cifras) or doc.endswith(cifras)):
            subir(0.85, f"el documento {'empieza' if doc.startswith(cifras) else 'termina'} en {cifras}")
        elif n >= 6 and cifras in doc:
            subir(0.8, f"el documento contiene {cifras}")
        elif n >= 6:
            dif = cifras_distintas(doc, cifras)
            if dif == 1:
                subir(0.75, "el documento tiene 1 cifra distinta")
            elif dif == 2 and n >= 8:
                subir(0.6, "el documento tiene 2 cifras distintas")
    for cel in ide.get("celulares") or ():
        if cel == cifras:
            subir(0.97, "mismo celular")
        elif n >= 4 and cel.endswith(cifras):
            subir(0.8, f"el celular termina en {cifras}")
        elif n >= 5 and cifras in cel:
            subir(0.75, f"el celular contiene {cifras}")
        elif n == 10 and len(cel) == 10 and cifras_distintas(cel, cifras) == 1:
            subir(0.7, "el celular tiene 1 cifra distinta")
    return mejor


def buscar_parecidos(indice, texto, excluir=(), cuantos=40):
    """
    Los parecidos a lo escrito, de más a menos parecido:
    [(clave, identidad, puntos, motivo), ...]. `excluir`: las claves que
    ya salieron como coincidencia exacta.

    Lo escrito puede ser un nombre (en cualquier orden, completo o no),
    cifras (documento o celular, completos o en parte) o las dos cosas.
    Con nombre, tiene que parecerse CADA palabra escrita a alguna del
    nombre (con tres palabras o más se perdona una que no aparezca).
    """
    excluir = set(excluir or ())
    escritas = palabras_de_busqueda(texto)
    cifras = solo_cifras(texto)
    if len(cifras) < 4:
        cifras = ""
    identidades = indice["identidades"]

    por_nombre = {}            # clave → (puntos, motivo)
    if escritas:
        aciertos = {}          # clave → [(puntos, motivo) por palabra escrita]
        for i, (tal_cual, suena) in enumerate(escritas):
            for palabra, (puntos, como) in _palabras_parecidas(indice, suena).items():
                for k in indice["por_palabra"].get(palabra, ()):
                    ide = identidades[k]
                    if como == "igual" and tal_cual in ide["palabras"].get(palabra, ()):
                        p, motivo = EXACTA, (tal_cual, tal_cual)
                    elif como == "igual":
                        p, motivo = SUENA_IGUAL, (tal_cual, sorted(ide["palabras"][palabra])[0])
                    elif como == "empieza":
                        p, motivo = puntos, (tal_cual, sorted(ide["palabras"][palabra])[0])
                    else:
                        p, motivo = puntos, (tal_cual, sorted(ide["palabras"][palabra])[0])
                    fila = aciertos.setdefault(k, [None] * len(escritas))
                    if fila[i] is None or p > fila[i][0]:
                        fila[i] = (p, motivo)
        for k, fila in aciertos.items():
            faltan = sum(1 for x in fila if x is None)
            if faltan and not (len(escritas) >= 3 and faltan == 1):
                continue
            # Con una palabra que no aparece, la media de las que sí, a tres
            # cuartos: sale, pero detrás de las que coinciden todas.
            halladas = [x[0] for x in fila if x]
            puntos = sum(halladas) / len(halladas) * (0.75 if faltan else 1)
            cambios = [x[1] for x in fila if x and x[1][0] != x[1][1]]
            if cambios:
                motivo = "; ".join(f"se escribió {a}, está como {b}" for a, b in cambios[:2])
            elif faltan:
                motivo = "falta una de las palabras escritas"
            else:
                motivo = "mismo nombre"
            # Si lo hallado está en OTRO nombre de la persona (el de un
            # registro viejo), se dice: si no, la lista enseña el nombre
            # de la ficha y no se ve por qué salió.
            otro = _nombre_que_coincide(identidades[k], {x[1][1] for x in fila if x})
            if otro:
                motivo += f" (aparece como {otro})"
            por_nombre[k] = (puntos, motivo)

    por_cifras = {}
    if cifras:
        for k, ide in identidades.items():
            p, motivo = _puntos_cifras(cifras, ide)
            if p:
                por_cifras[k] = (p, motivo)

    resultado = []
    if escritas and cifras:
        # Quien coincide en las dos cosas va primero. Si nadie coincide en
        # las dos (el número estaba mal, o era de otro), se enseñan los que
        # coinciden en una, sin castigarlos tanto: mejor eso que nada.
        ambos = set(por_nombre) & set(por_cifras)
        castigo = 0.6 if ambos else 0.85
        for k in set(por_nombre) | set(por_cifras):
            a, b = por_nombre.get(k), por_cifras.get(k)
            if a and b:
                puntos = min(1.0, (a[0] + b[0]) / 2 + 0.1)
                motivo = "; ".join(m for m in (a[1], b[1]) if m)
            else:
                puntos = (a or b)[0] * castigo
                motivo = (a or b)[1] + (" (el número no coincide)" if a else " (el nombre no coincide)")
            resultado.append((k, puntos, motivo))
    else:
        resultado = [(k, p, m) for k, (p, m) in (por_nombre or por_cifras).items()]

    resultado = [(k, identidades[k], p, m) for k, p, m in resultado
                 if p >= MINIMO and k not in excluir]
    # Primero el más parecido; a igual parecido, el paciente activo y el
    # que tiene documento, y luego por nombre.
    resultado.sort(key=lambda x: (-round(x[2], 3), not x[1]["activo"],
                                  not x[1]["documento"], x[1]["nombre"] or ""))
    return resultado[:cuantos]
