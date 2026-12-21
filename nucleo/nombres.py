"""
Nombres de personas: compararlos, buscarlos y leer lo que trae una casilla.

Esto vivía dentro de app.py. Se movió aquí tal cual, sin cambiar una
línea: lo único distinto es dónde está.

De estas funciones depende algo que no se ve y que importa: el aviso de
"este celular ya es de otro paciente", y si dos filas del cuaderno viejo
son la misma persona o no. La regla perdona letras de MÁS o de MENOS,
pero no letras CAMBIADAS, para que dos hermanas con el mismo celular no
acaben con la ficha mezclada. Un aviso de más se confirma de un vistazo;
dos fichas mezcladas no se ven nunca.

Lo cubren tres pruebas con más de sesenta casos:
pruebas/unitarias/prueba_nombres.py, prueba_casilla_nombres.py y
prueba_busqueda_nombres.py.
"""
import difflib
import re


# ---------------------------------------------------------------------
# Constantes
# ---------------------------------------------------------------------

# Letras que suenan igual y se escriben distinto, para poder encontrar
# a alguien sin copiar su nombre tal cual está guardado.
#
# Dos cosas se mezclan aquí:
#
#   · La TILDE. "PENA" tiene que encontrar a "PEÑA" y "GOMEZ" a
#     "GÓMEZ": hay unas 500 filas con tilde entre pacientes, facturas
#     e historias.
#   · El SONIDO. En Colombia la misma persona aparece escrita de las
#     dos maneras según quién teclee. El caso que lo destapó: un
#     apellido escrito con S en el sistema y con Z en el registro
#     antiguo -- la misma persona, confirmado por su celular. Lo
#     mismo pasa con la B y la V, y con la I y la Y.
#
# No se mezcla la G con la J ni se hace opcional la H: ahí los falsos
# positivos empiezan a salir más caros que los aciertos.
_LETRAS_CON_TILDE = {"A": "AÁÀÂÄ", "E": "EÉÈÊË", "I": "IÍÌÎÏY",
                     "O": "OÓÒÔÖ", "U": "UÚÙÛÜ", "N": "NÑ",
                     "C": "CÇSZ", "S": "SZCÇ", "Z": "ZSCÇ",
                     "B": "BV", "V": "VB", "Y": "YIÍÌÎÏ"}

# Palabras más cortas que esto no se exigen: son los "DE", "LA", "DEL"
# que unos escriben y otros no, y exigirlos deja fuera al paciente.
LARGO_MINIMO_PALABRA = 3

# Lo que delata a una empresa dentro del campo del nombre. En el
# registro hay 12 filas así: la gafa es de una persona y la factura va a
# nombre de su empresa, con las dos cosas en la misma casilla
# separadas por una barra.
# La empresa no es un paciente y no cuenta como "otra persona".
_MARCAS_DE_EMPRESA = ("SAS", "S.A.S", "SA.S", "LTDA", "S.A.", "E.U.", "EU",
                      "SOCIEDAD", "COMPANIA", "COMPAÑIA", "EMPRESA")


# ---------------------------------------------------------------------
# Normalizar
# ---------------------------------------------------------------------

def normalizar_texto_busqueda(v):
    """Mayúsculas, sin tildes, espacios colapsados -- para agrupar identidades."""
    if not v:
        return ""
    s = str(v).strip().upper()
    reemplazos = {"Á":"A","É":"E","Í":"I","Ó":"O","Ú":"U","Ñ":"N","Ü":"U"}
    for a, b in reemplazos.items():
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip()

def _sanitizar_para_filtro_postgrest(texto):
    """
    Quita caracteres que PostgREST interpreta como separadores especiales
    dentro del mini-lenguaje de .or_() (coma, paréntesis) antes de
    interpolar texto de búsqueda del usuario en un filtro. Sin esto, un
    nombre con coma o paréntesis podía romper el parseo del filtro
    completo (la búsqueda fallaba silenciosamente, capturada solo por
    el try/except general).
    """
    return re.sub(r"[,()]", " ", str(texto or "")).strip()


# ---------------------------------------------------------------------
# Buscar por palabras
# ---------------------------------------------------------------------

def _patron_con_tildes(palabra):
    """Una palabra convertida en expresión regular tolerante a tildes."""
    trozos = []
    for ch in palabra:
        variantes = _LETRAS_CON_TILDE.get(ch)
        if variantes:
            trozos.append("[" + variantes + "]")
        elif ch.isalnum():
            trozos.append(ch)
        # Lo demás (puntos, guiones, comillas) se descarta: no ayuda a
        # buscar y además son caracteres con significado en el filtro.
    return "".join(trozos)

def filtro_nombre_por_palabras(columna, texto):
    """
    Busca un nombre por PALABRAS SUELTAS, en cualquier orden.

    Antes se exigía que lo escrito apareciera tal cual y SEGUIDO, así
    que escribir el nombre y el último apellido no encontraba a quien
    lleva un segundo nombre en medio.

    Medido sobre la base: de 14.217 nombres de dos o más palabras,
    así solo se hallaban 5.701. Fallaba en 8.516, el 60%.

    Ahora cada palabra va por su cuenta y tienen que estar TODAS, en el
    orden que sea y sin importar lo que haya en medio. Así se puede
    escribir lo que se recuerde del paciente -- el nombre y un
    apellido, o los dos apellidos -- sin copiarlo textual.

    Las tildes dan igual en los dos sentidos: se escriban o no.
    """
    # Se parte por cualquier cosa que no sea letra o número, no solo
    # por el espacio: "PEREZ-GOMEZ" y "PEREZ GOMEZ" son lo mismo para
    # quien busca, y un guion no debe pegar las dos palabras en una.
    palabras = [p for p in re.split(r"[^0-9A-ZÁÉÍÓÚÑÜ]+",
                                    normalizar_texto_busqueda(texto)) if p]
    largas = [p for p in palabras if len(p) >= LARGO_MINIMO_PALABRA]
    # Si todo lo escrito son palabras cortas, se usan ésas: más vale
    # buscar por "ANA" que no buscar por nada.
    usar = largas or palabras
    patrones = [x for x in (_patron_con_tildes(p) for p in usar) if x]
    if not patrones:
        return []
    if len(patrones) == 1:
        return [f"{columna}.imatch.{patrones[0]}"]
    return ["and(" + ",".join(f"{columna}.imatch.{p}" for p in patrones) + ")"]


# ---------------------------------------------------------------------
# Varias personas en una casilla
# ---------------------------------------------------------------------

def nombres_en_la_casilla(texto):
    """
    Los nombres de PERSONA que trae una casilla de nombre.

    En el Excel hay 37 casillas con una barra. Casi siempre son dos
    personas de la misma familia -- la mamá y el hijo, con la gafa
    anotada en una sola línea --, y en 2 de ellas lo que va al otro
    lado es la empresa que pagó, que no es un paciente.

    Devuelve solo las personas, en orden, sin la empresa.
    """
    partes = [p.strip() for p in re.split(r"[/\\]", str(texto or "")) if p.strip()]
    personas = []
    for p in partes:
        up = normalizar_texto_busqueda(p)
        if any(re.search(r"(?:^|[\s.])" + re.escape(m) + r"(?:$|[\s.])", up)
               for m in _MARCAS_DE_EMPRESA):
            continue            # es la empresa, no una persona
        if up:
            personas.append(up)
    return personas

def casilla_nombra_a_varios(texto):
    """¿La casilla trae a DOS personas distintas? (sin contar la empresa)"""
    personas = nombres_en_la_casilla(texto)
    if len(personas) < 2:
        return False
    primera = personas[0]
    return any(not _mismo_nombre_suelto(primera, otra) for otra in personas[1:])


# ---------------------------------------------------------------------
# ¿Es la misma persona?
# ---------------------------------------------------------------------

def nombres_son_la_misma_persona(uno, otro):
    """
    ¿Estos dos nombres son de la misma persona, escritos distinto?

    Sirve para no dar un aviso donde no hay nada que avisar. Sobre los
    datos reales, de 1.690 parejas de factura y registro unidas por su
    número, 1.664 traen el nombre idéntico. De las 26 que no:

      · 3 son una abreviatura de la otra: el nombre completo en un
        lado y el mismo sin el segundo nombre en el otro
      · 3 son una errata de una o dos letras en el apellido
      · 20 son personas distintas de verdad

    Solo esas 20 merecen el aviso. Un aviso que salta donde no pasa
    nada acaba ignorándose, y entonces tampoco se ve el que sí importa.

    Cuando una casilla trae dos nombres separados por barra, basta con
    que UNO de ellos sea esta persona: la fila le pertenece también. Que
    además traiga a otra persona se avisa aparte, al mostrarla, porque
    ahí lo dudoso no es de quién es la fila sino de quién es la fórmula.
    """
    for a in nombres_en_la_casilla(uno) or [normalizar_texto_busqueda(uno)]:
        for b in nombres_en_la_casilla(otro) or [normalizar_texto_busqueda(otro)]:
            if _mismo_nombre_suelto(a, b):
                return True
    return False

def _mismo_nombre_suelto(uno, otro):
    """Compara DOS nombres ya sueltos, sin barras de por medio."""
    a = normalizar_texto_busqueda(uno)
    b = normalizar_texto_busqueda(otro)
    if not a or not b:
        return True          # sin con qué comparar, no se inventa un aviso
    if a == b:
        return True
    # Uno abrevia al otro: cada palabra del corto está en el largo, sea
    # igual o como inicial ("CARLOS A. PEREZ" es "CARLOS ANDRES PEREZ").
    corto, largo = (a, b) if len(a) <= len(b) else (b, a)
    disponibles = largo.replace(".", "").split()
    todas = True
    for palabra in corto.replace(".", "").split():
        pareja = None
        for cand in disponibles:
            if cand == palabra or (
                    len(palabra) == 1 and cand.startswith(palabra)) or (
                    len(cand) == 1 and palabra.startswith(cand)):
                pareja = cand
                break
        if pareja is None:
            todas = False
            break
        disponibles.remove(pareja)
    if todas:
        return True

    # Una errata, pero SOLO de letras sobrantes o que faltan, nunca de
    # letras cambiadas.
    #
    # Un apellido al que le sobran dos letras frente al mismo apellido
    # bien escrito es la misma señora. Pero dos nombres de pila que se
    # diferencian en UNA letra cambiada se parecen igual de mucho y
    # son dos personas -- y si comparten el celular, son dos hermanas.
    # Una letra CAMBIADA en un nombre corto es casi siempre otro
    # nombre; una letra de más o de menos es casi siempre un dedazo.
    #
    # Esto deja fuera algún caso real -- un apellido con una sola letra
    # cambiada -- y se acepta a sabiendas: ahí sale un aviso de más, que
    # se confirma de un vistazo. Mezclar a dos hermanas no se ve nunca.
    comparador = difflib.SequenceMatcher(None, a, b)
    if comparador.ratio() < 0.85:
        return False
    return not any(op == "replace" for op, *_ in comparador.get_opcodes())


# ---------------------------------------------------------------------
# La misma persona con dos documentos
# ---------------------------------------------------------------------
# En diciembre de 2026 había 30 nombres completos repetidos con
# documentos distintos; en 14 los documentos solo cambiaban en 1 o 2
# cifras (un error al teclear la cédula) y en 13 compartían celular. Su
# historial queda partido en dos fichas. Se avisa al registrar, que es
# cuando todavía se puede corregir sin mover nada.

def cifras_distintas(a, b):
    """En cuántas cifras se diferencian dos documentos: las posiciones
    distintas si miden lo mismo, 1 si a uno le sobra una cifra, o None
    si son documentos sin parecido."""
    a, b = str(a or "").strip().upper(), str(b or "").strip().upper()
    if len(a) == len(b):
        return sum(x != y for x, y in zip(a, b))
    if abs(len(a) - len(b)) == 1:
        largo, corto = (a, b) if len(a) > len(b) else (b, a)
        if any(largo[:i] + largo[i + 1:] == corto for i in range(len(largo))):
            return 1
    return None


def homonimos(nombre, documento, pacientes):
    """
    Las fichas con el mismo nombre completo y OTRO documento, con
    `parecido` = True si los documentos solo cambian en 1 o 2 cifras.
    Las parecidas primero. Un nombre de una sola palabra no cuenta:
    «MARIA» no dice nada.
    """
    n = normalizar_texto_busqueda(nombre)
    if len(n.split()) < 2:
        return []
    doc = str(documento or "").strip().upper()
    out = []
    for p in pacientes or []:
        if normalizar_texto_busqueda(p.get("nombre_completo")) != n:
            continue
        d = str(p.get("documento") or "").strip().upper()
        if not d or d == doc:
            continue
        dif = cifras_distintas(d, doc) if doc else None
        out.append({"documento": d, "celular": str(p.get("celular") or ""),
                    "parecido": dif is not None and dif <= 2})
    out.sort(key=lambda x: not x["parecido"])
    return out
