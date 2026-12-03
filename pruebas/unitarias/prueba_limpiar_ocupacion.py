"""
La limpieza de las ocupaciones del Excel viejo.

Esto decide qué acaba escrito en la ficha de 2.300 pacientes, así que
lo que importa no es lo que corrige: es lo que NO corrige. Un corrector
que se pase de listo convierte "SOLDADO PROFESIONAL" (un grado militar)
en "SOLDADOR", "EST. PSICOLOGIA" en "PSICOLOGA" -- estudiar psicología
no es serlo -- y, lo peor, le cambia el género a la persona:
CONTADOR -> CONTADORA, ENFERMERO -> ENFERMERA.

La regla que lo evita: una palabra solo se arregla si el cambio es
INTERIOR, o sea si las dos últimas letras coinciden. Las erratas de
dedo caen en medio de la palabra; las diferencias de terminación son
otra palabra distinta.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ / "tools"))

from comun import ok, terminar  # noqa: E402

from importar_excel_historias import (limpiar_ocupacion,  # noqa: E402
                                      quitar_edad, vale_la_pena,
                                      vocabulario_de)

# El vocabulario que sale de los datos de verdad: las palabras que se
# repiten mucho en la hoja.
VOCAB = {"ESTUDIANTE", "CONDUCTOR", "DOCENTE", "HOGAR", "OPERARIO", "OPERARIA",
         "INDEPENDIENTE", "CONSTRUCCION", "MECANICO", "QUINTO", "SEPTIMO",
         "CONTADOR", "CONTADORA", "ENFERMERO", "ENFERMERA", "PSICOLOGA",
         "SOLDADOR", "GUARDA", "SISTEMAS", "GENERALES", "ADMINISTRATIVO",
         "ADMINISTRADORA", "ELECTRICISTA", "SERVICIOS", "AUXILIAR", "PROFESORA",
         "ATENCION", "SEGURIDAD", "COMERCIAL", "TECNICO", "VENDEDORA"}
CONOCIDAS = VOCAB | {"CONTROL CALIDAD", "CALL CENTER"}


def limpia(v):
    return limpiar_ocupacion(v, VOCAB, CONOCIDAS)


print("== lo que NO se puede tocar: tiene que salir IDENTICO ==")
for v, por_que in (
        ("CONTADOR", "cambiarle el género a la persona"),
        ("ENFERMERO", "cambiarle el género a la persona"),
        ("SOLDADO PROFESIONAL", "un grado militar no es un soldador"),
        ("GUARDIA", "guardia y guarda son dos palabras"),
        ("SISTEMA", "singular y plural no son una errata"),
        ("GERENTE GENERAL", "general no es generales"),
        ("24 HORAS", "es el horario, no una edad")):
    salida = limpia(v)
    ok(f"{v!r} sale igual  ({por_que})", salida == v,
       f"quedó {salida!r}" if salida != v else "")

ok("'EST. PSICOLOGIA' sigue siendo estudiante, no psicóloga",
   limpia("EST. PSICOLOGIA") == "ESTUDIANTE PSICOLOGIA",
   repr(limpia("EST. PSICOLOGIA")))
ok("y '4-72 ADMIN' conserva el 4-72 (solo expande la abreviatura)",
   limpia("4-72 ADMIN") == "4-72 ADMINISTRATIVO", repr(limpia("4-72 ADMIN")))

print("\n== las erratas que sí se arreglan ==")
for malo, bueno in (("CODUCTOR", "CONDUCTOR"), ("CONDUNTOR", "CONDUCTOR"),
                    ("CONNDUCTOR", "CONDUCTOR"), ("DOCEENTE", "DOCENTE"),
                    ("ELECTRISISTA", "ELECTRICISTA"),
                    ("CONTRUCCION", "CONSTRUCCION"), ("MACANICO", "MECANICO"),
                    ("PSCIOLOGA", "PSICOLOGA"), ("SEPTMO", "SEPTIMO"),
                    ("PROFRESORA", "PROFESORA")):
    ok(f"{malo} -> {bueno}", limpia(malo) == bueno, repr(limpia(malo)))

print("\n== la edad pegada ==")
for v, esperado in (("25 AÑOS, OPERARIO", "OPERARIO"),
                    ("HOGAR 47 AÑOS", "HOGAR"),
                    ("48, ENFERMERA", "ENFERMERA"),
                    ("62 AÑOS, CONDUCTOR", "CONDUCTOR"),
                    ("ONCE 17 AAÑOS", "ONCE"),
                    ("12,AÑOS, EST 7", "ESTUDIANTE")):
    ok(f"{v!r} -> {esperado!r}", limpia(v) == esperado, repr(limpia(v)))

ok("una ocupación que es solo la edad se descarta", limpia("66,AÑOS") == "",
   repr(limpia("66,AÑOS")))

print("\n== las abreviaturas de la casa ==")
for v, esperado in (("EST.", "ESTUDIANTE"), ("EST. 8", "ESTUDIANTE"),
                    ("AUX ENFERMERIA", "AUXILIAR ENFERMERIA"),
                    ("INDEP", "INDEPENDIENTE"),
                    ("IND. COMERCIANTE", "INDEPENDIENTE COMERCIANTE")):
    ok(f"{v!r} -> {esperado!r}", limpia(v) == esperado, repr(limpia(v)))

print("\n== lo que no entra siquiera ==")
ok("una fórmula metida en la dirección se descarta",
   vale_la_pena("LC OD: -10.00-1.25X150 OI: -8.00", True) == "")
ok("pero una dirección de verdad entra",
   vale_la_pena("CLL 7 C #2 A -53", True) == "CLL 7 C #2 A -53")
ok("una cédula en la casilla de ocupación se descarta",
   vale_la_pena("39652595", False) == "")
ok("y un guión suelto también", vale_la_pena("-", True) == "")

print("\n== el vocabulario sale de los datos ==")
muestra = ["CONDUCTOR"] * 6 + ["RARISIMO"] + ["HOGAR"] * 5
v = vocabulario_de(muestra)
ok("las palabras frecuentes entran", {"CONDUCTOR", "HOGAR"} <= v)
ok("las que salen una vez, no", "RARISIMO" not in v, str(sorted(v)))

terminar()
