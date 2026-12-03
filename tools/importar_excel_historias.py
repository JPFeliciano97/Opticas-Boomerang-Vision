#!/usr/bin/env python3
"""
Saca la ocupación y la dirección del Excel viejo y rellena las fichas.

La hoja HISTORIAS CLINICAS de NUEVO_REGISTRO.xlsx trae, por cada visita,
la ocupación y la dirección del paciente. En la base esos dos campos
estaban casi siempre vacíos: 2.736 fichas sin ocupación y 2.714 sin
dirección, de 2.830.

Este script lee el Excel, limpia lo que hay que limpiar y lo deja en la
tabla de paso `importado_excel_historias`. Desde ahí, el SQL de
`migraciones/fase26_ocupacion_y_direccion.sql` rellena SOLO los campos
que están vacíos -- nunca pisa lo que alguien escribió en el sistema,
que es más nuevo que el Excel.

    python3 tools/importar_excel_historias.py NUEVO_REGISTRO.xlsx
    python3 tools/importar_excel_historias.py NUEVO_REGISTRO.xlsx --escribir

El Excel NO va en el repositorio: lleva datos personales y clínicos de
pacientes. Se pasa por la ruta, desde donde lo tenga el dueño.
Necesita SUPABASE_URL y SUPABASE_KEY (del .env) para --escribir.
"""
import collections
import datetime
import difflib
import os
import re
import sys

SEPARADOR_FILAS = 1          # la primera fila es la cabecera
COL_DOCUMENTO, COL_FECHA, COL_OCUPACION, COL_DIRECCION = 0, 1, 3, 4

# Las abreviaturas que usa la óptica, siempre con el mismo significado.
ABREVIATURAS = {
    "EST": "ESTUDIANTE", "EST.": "ESTUDIANTE", "ESTUD": "ESTUDIANTE",
    "INDEP": "INDEPENDIENTE", "INDE": "INDEPENDIENTE", "INDP": "INDEPENDIENTE",
    "IND": "INDEPENDIENTE", "IND.": "INDEPENDIENTE",
    "AUX": "AUXILIAR", "AUX.": "AUXILIAR",
    "SERV": "SERVICIOS", "SERV.": "SERVICIOS",
    "ADMIN": "ADMINISTRATIVO", "ADMIN.": "ADMINISTRATIVO",
}


def texto(v):
    return re.sub(r"\s+", " ", str(v)).strip() if v is not None else ""


def vale_la_pena(v, es_direccion):
    """
    Lo que NO se importa, y por qué:

      · menos de 3 caracteres: no dice nada;
      · solo números o guiones: es una edad, una cédula o un relleno;
      · una ocupación que es solo "NN AÑOS": es la edad, no un oficio;
      · una dirección con "OD:" o "OI:" dentro: es una fórmula que se
        escribió en la casilla equivocada.
    """
    v = texto(v).upper()
    if len(v) < 3:
        return ""
    if re.fullmatch(r"[\d.,\-/]+", v):
        return ""
    if not es_direccion and re.fullmatch(r"\d+\s*A+[ÑN]OS?[,. ]*", v):
        return ""
    if es_direccion and re.search(r"\bO[DI]\s*:", v):
        return ""
    return v


def quitar_edad(v, conocidas=frozenset()):
    """
    Quita la edad que viene pegada a la ocupación.

    "25 AÑOS, OPERARIO", "48, ENFERMERA", "HOGAR 47 AÑOS". Un número
    suelto delante solo se quita si lo que queda es un oficio conocido:
    así "24 HORAS" se queda como está (es el horario, no una edad) y
    "4-72 ADMIN" tampoco pierde el 4-72, que es la empresa.
    """
    v = re.sub(r"^\s*\d+\s*[,.]?\s*A+[ÑN]OS?\b[\s,./-]*", "", v)
    v = re.sub(r"[\s,./-]*\b\d+\s*A+[ÑN]OS?\s*$", "", v)
    v = re.sub(r"^\s*\d+\s*[,/]\s*", "", v)
    v = re.sub(r"\s+", " ", v).strip(" ,.-/")
    m = re.match(r"^\d+\s+(.*)$", v)
    if m and m.group(1) in conocidas:
        v = m.group(1)
    return v


def arreglar_palabra(p, vocabulario):
    """
    Corrige una errata, y SOLO una errata.

    La condición es que el cambio sea INTERIOR a la palabra: las dos
    últimas letras tienen que coincidir. Si la diferencia está en la
    terminación casi nunca es una errata, es otra palabra distinta:
    SOLDADO/SOLDADOR, GUARDIA/GUARDA, PSICOLOGIA/PSICOLOGA,
    SISTEMA/SISTEMAS, GENERAL/GENERALES, CONTADOR/CONTADORA. Sin esta
    regla el corrector convertía "SOLDADO PROFESIONAL" (un grado
    militar) en "SOLDADOR", y cambiaba el género de las personas.
    """
    crudo = p.strip(".,")
    if not crudo.isalpha() or len(crudo) < 5 or crudo in vocabulario:
        return p
    cerca = difflib.get_close_matches(crudo, vocabulario, n=1, cutoff=0.86)
    if not cerca or cerca[0][-2:] != crudo[-2:]:
        return p
    return p.replace(crudo, cerca[0])


def limpiar_ocupacion(v, vocabulario=frozenset(), conocidas=frozenset()):
    """La ocupación tal como debería quedar en la ficha."""
    v = quitar_edad(v, conocidas)
    v = " ".join(ABREVIATURAS.get(p, p) for p in v.split())
    v = " ".join(arreglar_palabra(p, vocabulario) for p in v.split())
    v = re.sub(r"\s+", " ", v).strip(" ,.-/")
    v = re.sub(r"^ESTUDIANTE[\s.]*\d+$", "ESTUDIANTE", v)
    if re.fullmatch(r"[0-9,. ]*A+[ÑN]OS?[0-9,. ]*", v):
        return ""
    return v


def vocabulario_de(valores):
    """Las palabras bien escritas: las que se repiten cinco veces o más."""
    cuenta = collections.Counter()
    for v, n in collections.Counter(valores).items():
        for p in re.split(r"\s+", v):
            p = p.strip(".,/-")
            if len(p) >= 4 and p.isalpha():
                cuenta[p] += n
    return {p for p, n in cuenta.items() if n >= 5}


def leer_excel(ruta):
    """{documento: {ocupacion, direccion}}, con el valor más reciente."""
    import openpyxl
    hoja = openpyxl.load_workbook(ruta, read_only=True,
                                  data_only=True)["HISTORIAS CLINICAS"]
    filas = list(hoja.iter_rows(values_only=True))[SEPARADOR_FILAS:]
    datos = {}
    for f in filas:
        doc = texto(f[COL_DOCUMENTO])
        if not re.fullmatch(r"\d{5,12}", doc):
            continue
        fecha = f[COL_FECHA] if isinstance(f[COL_FECHA], datetime.datetime) else None
        ocup = vale_la_pena(f[COL_OCUPACION], False)
        direc = vale_la_pena(f[COL_DIRECCION], True)
        if not ocup and not direc:
            continue
        reg = datos.setdefault(doc, {"ocupacion": "", "direccion": "",
                                     "_fo": None, "_fd": None})
        for campo, valor, clave in (("ocupacion", ocup, "_fo"),
                                    ("direccion", direc, "_fd")):
            if not valor:
                continue
            if not reg[campo] or (fecha and (reg[clave] is None or fecha > reg[clave])):
                reg[campo], reg[clave] = valor, fecha
    for r in datos.values():
        r.pop("_fo"), r.pop("_fd")
    return datos


def main():
    argumentos = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not argumentos:
        sys.exit(__doc__)
    ruta = argumentos[0]
    escribir = "--escribir" in sys.argv

    datos = leer_excel(ruta)
    ocupaciones = [r["ocupacion"] for r in datos.values() if r["ocupacion"]]
    vocab = vocabulario_de(ocupaciones)
    conocidas = set(ocupaciones) | vocab
    cambiadas = 0
    for r in datos.values():
        if r["ocupacion"]:
            limpia = limpiar_ocupacion(r["ocupacion"], vocab, conocidas)
            cambiadas += limpia != r["ocupacion"]
            r["ocupacion_limpia"] = limpia or None
        else:
            r["ocupacion_limpia"] = None

    print(f"documentos con algo aprovechable : {len(datos)}")
    print(f"  con ocupación                  : {len(ocupaciones)}")
    print(f"  con dirección                  : "
          f"{sum(1 for r in datos.values() if r['direccion'])}")
    print(f"  ocupaciones limpiadas          : {cambiadas}")

    if not escribir:
        print("\n(no se escribió nada; añade --escribir para guardarlo)")
        return

    try:
        from supabase import create_client
    except ImportError:
        sys.exit("Falta la librería supabase: pip install -r requirements.txt")
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    url, clave = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not url or not clave:
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (mira el .env).")
    supabase = create_client(url, clave)

    lote = [{"documento": d, "ocupacion": r["ocupacion"] or None,
             "direccion": r["direccion"] or None,
             "ocupacion_limpia": r["ocupacion_limpia"]}
            for d, r in sorted(datos.items())]
    for i in range(0, len(lote), 500):
        supabase.table("importado_excel_historias").upsert(lote[i:i + 500]).execute()
        print(f"  subidas {min(i + 500, len(lote))}/{len(lote)}")
    print("\nListo. Ahora corre el PASO 2 de "
          "migraciones/fase26_ocupacion_y_direccion.sql para rellenar las fichas.")


if __name__ == "__main__":
    main()
