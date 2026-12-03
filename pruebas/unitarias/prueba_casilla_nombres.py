"""
Una casilla de nombre puede traer mas de una cosa dentro.

En el cuaderno viejo la casilla del nombre se uso para todo: el
paciente y su empresa ("JUAN PEREZ / METALICAS SAS"), o una madre y su
hijo ("NELLY PARDO / JUAN SEBASTIAN ARIAS PARDO"). Al vincular una
fila antigua con una factura hay que distinguir las dos situaciones:
la empresa no es otra persona, el hijo si.

Los nombres son inventados y conservan la forma de los casos reales
que se encontraron (la empresa delante o detras, el apellido repetido,
la errata de una letra junto a un apellido de menos).
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar  # noqa: E402

f = funciones_de_app(["nombres_son_la_misma_persona", "casilla_nombra_a_varios",
                      "nombres_en_la_casilla"])
misma = f["nombres_son_la_misma_persona"]
varios = f["casilla_nombra_a_varios"]
partes = f["nombres_en_la_casilla"]

print("== La EMPRESA no es otra persona ==")
E1 = "HECTOR SALDAÑA MORENO / METALICAS DEL NORTE SAS"
E2 = "METALICAS DEL NORTE SAS /HECTOR SALDAÑA"
# Ojo: lo que sale viene sin tildes ni Ñ, porque la casilla se
# normaliza antes de comparar. Es a proposito -- en el cuaderno el
# mismo apellido esta escrito con Ñ y con N -- y por eso el resultado
# que se espera aqui va con N.
ok("la empresa se descarta del nombre",
   partes(E1) == ["HECTOR SALDANA MORENO"], f"{partes(E1)}")
ok("y tambien cuando va primero",
   partes(E2) == ["HECTOR SALDANA"], f"{partes(E2)}")
ok("la fila sigue siendo suya (empresa al final)",
   misma(E1, "HECTOR SALDAÑA MORENO"))
ok("la fila sigue siendo suya (empresa al principio)",
   misma(E2, "HECTOR SALDAÑA MORENO"))
ok("no se avisa de 'dos personas' por la empresa", not varios(E1))
ok("ni al reves", not varios(E2))

print("\n== Dos PERSONAS en la casilla (madre e hijo) ==")
M1 = "NELLY PARDO / JUAN SEBASTIAN ARIAS PARDO"
M2 = "DIANA BOTERO BOTERO/ CLARA LUNA"
# A PROPOSITO no coincide: "NELLY PARDO" frente a "NELLI PARDO ACOSTA"
# trae una errata de letra Y un apellido de menos a la vez. Aflojar la
# regla para que coincidan haria que "MARIA CALERO" y "MARTA CALERO"
# --dos hermanas con el mismo celular-- pasaran por la misma persona,
# y eso es peor: asi la fila se aparta y se ve con su nombre, que
# cualquiera puede corregir de un vistazo.
ok("con el nombre mal escrito Y un apellido de menos, se aparta",
   not misma(M1, "NELLI PARDO ACOSTA"))
ok("pero si el nombre esta bien escrito, SI es suya",
   misma(M1, "NELLY PARDO ACOSTA"))
ok("y dos hermanas con una letra de diferencia NO se mezclan",
   not misma("MARIA CALERO", "MARTA CALERO"))
ok("se avisa de que hay dos personas", varios(M1), f"{partes(M1)}")
ok("el apellido repetido no confunde", misma(M2, "DIANA BOTERO BOTERO"))
ok("y tambien se avisa", varios(M2), f"{partes(M2)}")
ok("el hijo tambien la encuentra por su nombre",
   misma(M1, "JUAN SEBASTIAN ARIAS PARDO"))

print("\n== Un tercero sigue siendo un tercero ==")
ok("otra familia NO coincide",
   not misma("ALEJANDRA LOZANO PINEDA /VALERY SOFIA",
             "NICOL MARIANA CAMACHO MENDOZA"))
ok("ni al reves",
   not misma("SAHRICK MICHELL BAYONA DIAZ", "JUAN PABLO GARCIA OSORIO"))

print("\n== Lo de siempre sigue funcionando ==")
ok("abreviatura", misma("MARIO A. SOLANO", "MARIO ANDRES SOLANO"))
ok("errata", misma("SILVIA CASTRO", "SILVIA CELASTRO"))
ok("un nombre con cuatro palabras no 'nombra a varios'",
   not varios("ANA ROSA PEREA CARDOZO"))
ok("vacio no revienta", not varios(""))

terminar()
