"""
Documentos de identificación: distinguir uno válido de un nombre mal puesto.

Esto vivía dentro de app.py. Se movió aquí tal cual, sin cambiar una
línea: lo único distinto es dónde está.

Existe porque pasó de verdad: alguien tecleó un nombre en el campo del
documento. En Consultorio se admite alfanumérico (hay cédulas de
extranjería y pasaportes); en Facturación, solo dígitos.
"""


# ---------------------------------------------------------------------
# Validar
# ---------------------------------------------------------------------

def documento_parece_valido(doc):
    """
    Un documento de identificación (cédula, TI, CE, pasaporte, NIT)
    SIEMPRE tiene al menos un dígito -- ningún tipo de documento válido
    es puro texto. Esto detecta el caso real que se encontró: un campo
    de "Documento" con el nombre completo del paciente tecleado por
    error, que el sistema guardaba sin avisar.
    No exige que sea NUMÉRICO PURO porque cédulas de extranjería y
    pasaportes pueden ser alfanuméricos.
    """
    doc = str(doc or "").strip()
    return bool(doc) and any(c.isdigit() for c in doc)

def es_documento_numerico(doc):
    """
    Validación ESTRICTA (solo dígitos) para los campos de "Documento"
    en Facturación, donde casi siempre se trata de una cédula
    colombiana. Más estricta que documento_parece_valido (que permite
    alfanumérico para CE/pasaporte) -- aquí, si alguien escribe una
    letra, es casi siempre un error de captura, no un tipo de
    documento legítimo distinto.
    """
    doc = str(doc or "").strip()
    return bool(doc) and doc.isdigit()
