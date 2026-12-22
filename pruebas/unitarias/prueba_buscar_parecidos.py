"""
Buscar a un paciente aunque no se escriba exacto (nucleo/buscar.py).

Lo exacto lo trae la búsqueda de siempre; esto añade los PARECIDOS: el
nombre con una letra de más, de menos, cambiada o volteada, en otro
orden o a medias, otra grafía que suena igual (JHON/JOHN, KAREN/CAREN),
y el documento o el celular completos, en parte o con una cifra mal
tecleada. Todos los nombres y números son inventados.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import ok, terminar  # noqa: E402
from nucleo.buscar import (armar_indice, buscar_parecidos, celular_limpio,  # noqa: E402
                           clave_fonetica, distancia, palabras_de_busqueda)

print("== cómo suena ==")
iguales = [("JHON", "JOHN"), ("JOHN", "JON"), ("GONZALES", "GONZÁLEZ"), ("KAREN", "CAREN"),
           ("CASTILLO", "CASTIYO"), ("JESSICA", "JESICA"), ("YURY", "YURI"), ("PEÑA", "PENA"),
           ("VIVIANA", "BIBIANA"), ("WILSON", "UILSON"), ("JHONATAN", "JONATHAN"),
           ("CÉSAR", "SESAR"), ("QUINTERO", "KINTERO")]
for a, b in iguales:
    ok(f"{a} suena como {b}", clave_fonetica(a) == clave_fonetica(b),
       f"{clave_fonetica(a)} / {clave_fonetica(b)}")
ok("la CH no se pierde al quitar la H (CHAVEZ no es CAVEZ)",
   clave_fonetica("CHAVEZ") != clave_fonetica("CAVEZ"))
ok("la G y la J no se juntan: RODRIGUEZ y RODRIGES quedan a una letra",
   distancia(clave_fonetica("RODRIGUEZ"), clave_fonetica("RODRIGES")) == 1)
ok("dos letras volteadas cuentan como una", distancia("ALEJANDRA", "ALEJNADRA") == 1)
ok("y la distancia se corta en el tope", distancia("ANA", "TORRES", 2) == 3)
ok("las palabras vacías no cuentan para buscar",
   [p for p, _ in palabras_de_busqueda("María del Carmen de la Vega")] == ["MARIA", "CARMEN", "VEGA"])
ok("el celular sin el 57", celular_limpio("+57 300 123 4567") == "3001234567")

FILAS = [
    {"documento": "1022334455", "nombre": "MARIA ALEJANDRA RODRIGUEZ GOMEZ",
     "celular": "3001234567", "activo": True},
    {"documento": "1022334455", "nombre": "MARIA A RODRIGUEZ", "celular": "", "legado": True},
    {"documento": "", "nombre": "JHON JAIRO PEÑA", "celular": "3109876543", "legado": True},
    {"documento": "52345678", "nombre": "KAREN LOPEZ", "celular": "3155550000"},
    {"documento": "41111111", "nombre": "ANA TORRES", "celular": "3201112233", "activo": True},
    {"documento": "41222222", "nombre": "ANDREA TORRES", "celular": "3201112244", "activo": True},
    {"documento": "", "nombre": "PEDRO PABLO SUELTO", "celular": "", "legado": True},
    {"documento": "79000001", "nombre": "PEDRO PABLO SUELTO", "celular": "", "legado": True},
]
IND = armar_indice(FILAS)


def primero(texto, **k):
    r = buscar_parecidos(IND, texto, **k)
    return (r[0][1]["nombre"], round(r[0][2], 2), r[0][3]) if r else None


print("\n== el índice ==")
ok("las filas de la misma persona se juntan por documento",
   IND["identidades"]["DOC:1022334455"]["n_legado"] == 1
   and IND["identidades"]["DOC:1022334455"]["nombre"] == "MARIA ALEJANDRA RODRIGUEZ GOMEZ")
ok("y el nombre suelto se junta con el documento que alguna fila le da",
   "NOM:PEDRO PABLO SUELTO" not in IND["identidades"]
   and IND["identidades"]["DOC:79000001"]["n_legado"] == 2)

print("\n== por el nombre ==")
casos = [
    ("rodriges gomez", "MARIA ALEJANDRA RODRIGUEZ GOMEZ", "RODRIGES"),
    ("gomez alejandra", "MARIA ALEJANDRA RODRIGUEZ GOMEZ", None),
    ("alej rodr", "MARIA ALEJANDRA RODRIGUEZ GOMEZ", "ALEJ"),
    ("alejnadra rodriguez", "MARIA ALEJANDRA RODRIGUEZ GOMEZ", "ALEJNADRA"),
    ("john pena", "JHON JAIRO PEÑA", None),
    ("caren lopes", "KAREN LOPEZ", None),
    ("maria rodriguez castro", "MARIA ALEJANDRA RODRIGUEZ GOMEZ", None),
]
for texto, esperado, en_motivo in casos:
    r = primero(texto)
    ok(f"«{texto}» encuentra a {esperado}", r and r[0] == esperado
       and (en_motivo is None or en_motivo in (r[2] or "")), str(r))
r = primero("maria alejandra rodriguez")
ok("si lo hallado está en el nombre que se enseña, no se añade «aparece como»",
   r and "aparece como" not in (r[2] or ""), str(r))
IND2 = armar_indice(FILAS + [{"documento": "41111111", "nombre": "ANITA TORRES DE PEREZ", "legado": True}])
r = buscar_parecidos(IND2, "anita perez")
ok("«anita perez» encuentra a ANA TORRES por su nombre en el cuaderno, y lo dice",
   r and r[0][1]["nombre"] == "ANA TORRES" and "aparece como ANITA TORRES DE PEREZ" in r[0][3], str(r[:1]))
r = buscar_parecidos(IND, "ana torres")
ok("«ana torres»: ANA TORRES primero, y no ANDREA (ANA es muy corto para perdonarle letras)",
   r and r[0][1]["nombre"] == "ANA TORRES" and all(x[1]["nombre"] != "ANDREA TORRES" for x in r), str(r))
ok("lo escrito igual da más puntos que lo parecido",
   primero("maria rodriguez")[1] > primero("maria rodriges")[1])
ok("algo que no se parece a nadie no trae nada", buscar_parecidos(IND, "xyzqw") == [])

print("\n== por las cifras ==")
for texto, motivo in [("4567", "el celular termina en 4567"),
                      ("1022334", "el documento empieza en 1022334"),
                      ("1022334456", "el documento tiene 1 cifra distinta"),
                      ("233445", "el documento contiene 233445"),
                      ("3001234567", "mismo celular"),
                      ("3001234568", "el celular tiene 1 cifra distinta")]:
    r = primero(texto)
    ok(f"«{texto}»: {motivo}", r and r[0] == "MARIA ALEJANDRA RODRIGUEZ GOMEZ" and r[2] == motivo, str(r))
ok("tres cifras no bastan para buscar por número", buscar_parecidos(IND, "456") == [])

IND3 = armar_indice([{"documento": "pa123456", "nombre": "TURISTA EXTRANJERA", "activo": True}])
r = buscar_parecidos(IND3, "turista extrangera")
ok("un pasaporte se guarda tal cual (con sus letras), para poder abrir su historial",
   r and r[0][1]["documento"] == "PA123456", str(r[:1]))

print("\n== nombre y cifras juntos ==")
r = buscar_parecidos(IND, "torres 2244")
ok("«torres 2244»: ANDREA (las dos cosas) antes que ANA (solo el apellido)",
   r and r[0][1]["nombre"] == "ANDREA TORRES" and r[0][2] > r[1][2], str(r[:2]))

r = buscar_parecidos(IND, "karen lopez 9999")
ok("si nadie coincide en las dos cosas, salen los que coinciden en una, y se dice",
   r and r[0][1]["nombre"] == "KAREN LOPEZ" and "el número no coincide" in r[0][3], str(r[:1]))

print("\n== lo que ya salió exacto no se repite ==")
ok("excluir deja fuera lo que ya trajo la búsqueda exacta",
   all(x[0] != "DOC:1022334455" for x in buscar_parecidos(IND, "rodriges", excluir={"DOC:1022334455"})))

terminar()
