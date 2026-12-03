"""
Cuando dos nombres son la MISMA persona escrita distinto y cuando no.

De esto depende el aviso de "este celular ya es de otro paciente". Si
la regla es demasiado estricta avisa de mas (molesto pero visible); si
es demasiado floja junta las fichas de dos personas distintas, y eso
no se nota nunca. Por eso la regla perdona letras de MAS o de MENOS,
pero no letras CAMBIADAS.

Los casos salieron de parejas reales de la base, pero los nombres de
aqui son inventados: se conservo la FORMA de cada caso (cuantas letras
cambian y donde, cuantos apellidos sobran, la abreviatura, el espacio
doble) que es lo que la prueba mide. Ningun nombre de paciente entra
al repositorio.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar  # noqa: E402

f = funciones_de_app(["nombres_son_la_misma_persona"])
misma = f["nombres_son_la_misma_persona"]

MISMA_PERSONA = [
    # espacios de sobra al teclear
    ("MARIO ARENAS", "MARIO   ARENAS"),
    ("ELSA PORRAS", "ELSA  PORRAS"),
    # una nota pegada al nombre ("lente de contacto")
    ("NORA CAMELO L.C", "NORA CAMELO"),
    # el segundo nombre se escribio una vez y la otra no
    ("HUGO DANIEL SALCEDO", "HUGO SALCEDO"),
    # falta el segundo apellido
    ("JAIRO ANDRES BERMEO QUINTANA", "JAIRO ANDRES BERMEO"),
    ("TANIA ESCOBAR LINARES", "TANIA ESCOBAR"),
    # una letra de mas en el nombre
    ("ESTEFANA PRIETO", "ESTEFANIA PRIETO"),
    # dos letras de mas en el apellido
    ("SILVIA CASTRO", "SILVIA CELASTRO"),
    # el segundo nombre abreviado
    ("MARIO ANDRES SOLANO", "MARIO A. SOLANO"),
]

DISTINTAS = [
    # Aviso de mas ACEPTADO a proposito: la V por la B es una letra
    # CAMBIADA, y la regla solo perdona letras de mas o de menos.
    # Admitir cambios haria que dos hermanas con el mismo celular
    # ("MARIA CALERO" y "MARTA CALERO") pasaran por la misma persona.
    # Un aviso de mas se confirma de un vistazo; dos fichas mezcladas
    # no se ven nunca.
    ("ELIAS MATEO VARGAS", "ELIAS MATEO BARGAS"),
    ("BEATRIZ OSORIO", "RAMIRO ESPINEL"),
    ("LORENA CIFUENTES", "MARCELA ARBOLEDA"),
    ("FRANCISCO JAVIER NIETO SOTO", "EUSEBIO CARMONA"),
    ("PILAR SANDOVAL", "GERMAN ESCALANTE"),
    ("AUGUSTO HERNAN BELTRAN", "YULIANA CORREDOR"),
    ("TERESA GALINDO", "AMPARO VILLEGAS"),
    ("MILENA ACEVEDO", "ORLANDO SEPULVEDA"),
    ("KATERINE OSPINA", "RODRIGO ALZATE MUÑOZ"),
    ("BLANCA TOBON", "ESTEBAN MURILLO"),
    ("YAMID CARVAJAL", "LILIANA PATIÑO"),
    ("CECILIA ARANGO", "MAURICIO ZAPATA LOZANO"),
    ("ADELA SIERRA", "FABIAN TRIANA"),
    ("HERNANDO VELEZ", "MARTHA QUICENO"),
    ("ROSMERY LADINO", "ALIRIO CUESTA"),
    ("NUBIA FORERO ANGEL", "EDUARDO MANRIQUE"),
    # un estado de factura que acabo escrito en la casilla del nombre
    ("DORA RINCON", "ANULADA"),
    ("JOSE SANTIAGO MEJIA RAMOS", "VICTOR HUGO PALOMINO"),
]

print("== NO debe avisar: es la misma persona escrita distinto ==")
for a, b in MISMA_PERSONA:
    ok(f"{a!r} / {b!r}", misma(a, b))

print("\n== SI debe avisar: son personas distintas ==")
for a, b in DISTINTAS:
    ok(f"{a!r} / {b!r}", not misma(a, b))

print(f"\n{len(MISMA_PERSONA) + len(DISTINTAS)} casos")
terminar()
