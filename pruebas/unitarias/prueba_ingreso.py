"""
Cuántos intentos de contraseña se dejan, y por cuánto tiempo se bloquea.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.ingreso import (MAX_INTENTOS, MAX_USUARIOS_ANOTADOS, VENTANA_SEG,  # noqa: E402
                            anotar_fallo, olvidar_fallos, segundos_de_bloqueo)

r = {}
for i in range(MAX_INTENTOS - 1):
    anotar_fallo(r, "ana", 1000 + i)
ok("con 4 fallos todavía puede entrar", segundos_de_bloqueo(r, "ana", 1010) == 0)
anotar_fallo(r, "ana", 1010)
ok("con 5, bloqueado", segundos_de_bloqueo(r, "ana", 1011) > 0)
ok("solo ese usuario", segundos_de_bloqueo(r, "otro", 1011) == 0)
ok("pasada la ventana, puede volver a intentar",
   segundos_de_bloqueo(r, "ana", 1000 + VENTANA_SEG + 1) == 0)
r2 = {"ana": [1, 2, 3, 4, 5]}
olvidar_fallos(r2, "ana")
ok("entrar bien borra los fallos", r2 == {})
r3 = {}
for i in range(MAX_USUARIOS_ANOTADOS + 50):
    anotar_fallo(r3, f"u{i}", 5000 + i)
ok("miles de usuarios inventados no llenan la memoria", len(r3) <= MAX_USUARIOS_ANOTADOS)
terminar()
