"""
Buscar un paciente por el nombre, escribiendo solo una parte.

El buscador parte el texto en palabras y exige que TODAS aparezcan en
el nombre guardado, en cualquier orden. Antes exigia el texto tal cual
y seguido: medido sobre la base real (14.217 nombres de dos o mas
palabras), asi solo encontraba 5.701 escribiendo nombre + ultimo
apellido. O sea, fallaba en 8.516 de ellos.

Las comprobaciones corren contra `_casa_or`, el mismo interprete de
condiciones de PostgREST que usa el arnes, asi que lo que se mide es
el filtro que de verdad se le manda a la base -- sin tocar la base.
Los nombres son inventados.
"""
import itertools
import pathlib
import re
import sys
import unicodedata

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
import fakesupabase  # noqa: E402
from comun import funciones_de_app, ok, terminar  # noqa: E402

f = funciones_de_app(["filtro_nombre_por_palabras"])
filtro = f["filtro_nombre_por_palabras"]
casa = fakesupabase._casa_or


def encuentra(guardado, escrito):
    """Escribiendo `escrito`, sale el que esta guardado como `guardado`?"""
    cond = filtro("n", escrito)
    return bool(cond) and casa({"n": guardado}, ",".join(cond))


def metodo_viejo(guardado, escrito):
    """Lo de antes: el texto tenia que estar tal cual y seguido."""
    def norm(t):
        t = unicodedata.normalize("NFD", str(t)).encode("ascii", "ignore").decode()
        return re.sub(r"\s+", " ", t.upper()).strip()
    return norm(escrito) in norm(guardado)


# Formas de nombre que de verdad aparecen en la base: dos, tres y
# cuatro palabras, tildes, Ñ, particulas (DEL) y la confusion S/Z.
NOMBRES = [
    "ANA TORRES", "JUAN PABLO SOTO", "MARIA DEL CARMEN VEGA LARA",
    "NICOLAS ANTONIO GONZALES SILVA", "SAUL PEÑA", "JOSÉ GÓMEZ RUIZ",
    "LUZ MARINA OSPINA", "DIEGO ALEJANDRO VILLAMIL ABREU",
    "CARMEN CASTILLO", "YOLANDA BAQUERO MESA",
]

print("== El filtro que se arma ==")
for texto, esperado in [("NICOLAS GONZALES", 2), ("GONZALES", 1),
                        ("JUAN DE LA CRUZ", 2), ("ana", 1), ("  ", 0)]:
    cond = filtro("nombre_completo", texto)
    cuantas = 0 if not cond else (
        cond[0].count("imatch") if cond[0].startswith("and(") else 1)
    print(f"  {texto!r:22} -> {cond}")
    ok(f"{texto!r} exige {esperado} palabra(s)", cuantas == esperado,
       f"exige {cuantas}")

ok("las palabras cortas (DE, LA) no se exigen",
   "DE" not in str(filtro("nombre_completo", "JUAN DE LA CRUZ")).replace("[", ""))
ok("una tilde escrita se normaliza",
   filtro("n", "PEÑA") == filtro("n", "PENA"),
   f'{filtro("n", "PEÑA")} vs {filtro("n", "PENA")}')
# Antes esto era un ok(... or True): no comprobaba nada y siempre
# pasaba. Ahora se mira lo que importa de verdad -- que el punto y el
# guion parten en dos palabras y no se cuelan dentro del patron.
_con_signos = filtro("n", "J. PEREZ-GOMEZ")
_cuerpos = re.findall(r"imatch\.([^,)]*)", str(_con_signos))
print(f"    con puntos y guiones: {_con_signos}")
print(f"    lo que se busca de verdad: {_cuerpos}")
ok("el punto y el guion no se cuelan dentro del patron",
   _cuerpos and not any(c in cuerpo for cuerpo in _cuerpos for c in (".", "-")),
   str(_cuerpos))
ok("y parten el texto en las dos palabras largas",
   str(_con_signos).count("imatch") == 2, str(_con_signos))

print("\n== Cada nombre se encuentra escribiendo SOLO UNA PARTE ==")
total = hallados = viejo_hallaba = 0
perdidos = []
for nombre in NOMBRES:
    palabras = [p for p in re.split(r"[^0-9A-Za-zÁÉÍÓÚÑÜáéíóúñü]+", nombre) if p]
    for a, b in itertools.combinations(palabras, 2):
        if len(a) < 3 or len(b) < 3:
            continue
        for escrito in (f"{a} {b}", f"{b} {a}"):
            total += 1
            if encuentra(nombre, escrito):
                hallados += 1
            else:
                perdidos.append((nombre, escrito))
            if metodo_viejo(nombre, escrito):
                viejo_hallaba += 1
print(f"  combinaciones probadas ........ {total}")
print(f"  las encuentra el metodo NUEVO . {hallados}")
print(f"  las encontraba el VIEJO ....... {viejo_hallaba}")
ok("se probaron bastantes combinaciones", total >= 70, f"{total}")
ok("el nuevo encuentra TODAS", hallados == total, f"se perdieron: {perdidos[:3]}")
ok("y el viejo NO (si no, la prueba no probaria nada)",
   viejo_hallaba < total, f"viejo {viejo_hallaba} de {total}")

print("\n== Da igual la tilde, en los dos sentidos ==")
for guardado, escrito in [("SAUL PEÑA", "SAUL PENA"),
                          ("SAUL PENA", "SAUL PEÑA"),
                          ("JOSÉ GÓMEZ RUIZ", "JOSE GOMEZ"),
                          ("JOSE GOMEZ RUIZ", "JOSÉ GÓMEZ")]:
    ok(f"{escrito!r} encuentra a {guardado!r}", encuentra(guardado, escrito))

print("\n== La S y la Z, que es el caso que lo destapo ==")
for guardado, escrito in [("NICOLAS GONZALEZ", "NICOLAS GONZALES"),
                          ("NICOLAS ANTONIO GONZALES SILVA", "NICOLAS GONZALEZ"),
                          ("YOLANDA BAQUERO MESA", "YOLANDA VAQUERO"),
                          ("ASENCIO LOPEZ", "ASENSIO LOPEZ")]:
    ok(f"{escrito!r} encuentra a {guardado!r}", encuentra(guardado, escrito))

print("\n== Pero NO encuentra a quien no es ==")
for guardado, escrito in [("ANA TORRES", "ANA GOMEZ"),
                          ("JUAN PABLO SOTO", "JUAN PEREZ"),
                          ("CARMEN CASTILLO", "CARMEN VEGA"),
                          ("NICOLAS ANTONIO GONZALES SILVA", "NICOLAS PEREZ")]:
    ok(f"{escrito!r} NO saca a {guardado!r}", not encuentra(guardado, escrito))

print("\n== Detalles que rompian el filtro ==")
ok("un guion no pega las dos palabras",
   encuentra("LUIS PEREZ GOMEZ", "PEREZ-GOMEZ"))
ok("un punto no estorba", encuentra("JUAN PABLO SOTO", "J. SOTO"))
ok("los DE y LA no se exigen",
   encuentra("MARIA DEL CARMEN VEGA LARA", "MARIA VEGA"))
ok("buscar vacio no devuelve filtro", filtro("n", "   ") == [])
ok("una sola palabra sirve", encuentra("CARMEN CASTILLO", "CASTILLO"))

terminar()
