"""
Usuarios: alta, cambio de rol y quitar el acceso, sin dejar la app sin
administradores.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.usuarios import (como_sesion, filas_semilla,  # noqa: E402
                             problema_al_cambiar, problema_clave,
                             problema_usuario_nuevo)

U = {"111": {"rol": "admin", "activo": True},
     "222": {"rol": "admin", "activo": True},
     "333": {"rol": "asesor_limitado", "activo": True}}

print("== alta ==")
ok("bien", problema_usuario_nuevo("444", "Ana", "admin", "clave-larga", "clave-larga", U) is None)
ok("usuario repetido", "Ya existe" in problema_usuario_nuevo(" 111 ", "Ana", "admin", "x" * 8, "x" * 8, U))
ok("usuario con espacios por dentro", problema_usuario_nuevo("1 2 3", "Ana", "admin", "x" * 8, "x" * 8, U))
ok("sin nombre", "nombre" in problema_usuario_nuevo("444", " ", "admin", "x" * 8, "x" * 8, U))
ok("rol inventado", problema_usuario_nuevo("444", "Ana", "jefe", "x" * 8, "x" * 8, U))
ok("contraseña corta", "8 caracteres" in problema_clave("corta", "corta"))
ok("contraseñas distintas", "no coinciden" in problema_clave("clave-larga", "clave-largA"))

print("\n== quitar el acceso y cambiar el rol ==")
ok("a otro admin, sí (queda uno)", problema_al_cambiar("222", {"activo": False}, "111", U) is None)
ok("a mí mismo, no", "a ti mismo" in problema_al_cambiar("111", {"activo": False}, "111", U))
ok("quitarme el admin a mí mismo, no",
   "a ti mismo" in problema_al_cambiar("111", {"rol": "asesor_limitado"}, "111", U))
solo_uno = {**U, "222": {"rol": "admin", "activo": False}}
ok("dejar la app sin administradores, no",
   "al menos un administrador" in problema_al_cambiar("111", {"rol": "doctor_limitado"}, "333", solo_uno))
ok("al asesor, sí", problema_al_cambiar("333", {"activo": False}, "111", U) is None)

print("\n== semilla desde el código ==")
filas = filas_semilla({"111": {"hash": "h1", "nombre": "Uno", "rol": "admin"},
                       "Asesor": {"hash": "h2", "nombre": "Invitado", "rol": "asesor_limitado"}},
                      consultorio={"111"})
ok("con su hash y si entra a Consultorio",
   filas[0]["hash"] == "h1" and filas[0]["consultorio"] and not filas[1]["consultorio"], str(filas))
ok("el usuario en minúsculas, como al entrar", filas[1]["usuario"] == "asesor")
s = como_sesion({"usuario": "111", "hash": "h", "nombre": "Uno", "rol": "admin",
                 "consultorio": True, "activo": True})
ok("y la sesión con su id y consultorio", s["id"] == "111" and s["consultorio"] is True)

terminar()
