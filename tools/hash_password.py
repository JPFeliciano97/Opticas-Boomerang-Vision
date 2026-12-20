#!/usr/bin/env python3
"""Genera el hash bcrypt de una contraseña.

Lo normal es NO necesitarlo: los usuarios y sus contraseñas se manejan en
la app, en ⚙️ Configuración → Usuarios. Sirve para una emergencia -- por
ejemplo, si nadie puede entrar --: el hash que imprime se pone a mano en
la columna `hash` de la tabla usuarios_app, desde Supabase.

NUNCA lo pegues en app.py ni en ningún archivo del repositorio: es público.

    python3 tools/hash_password.py

La contraseña se pide sin eco y NUNCA se pasa por argumento: lo que se
escribe en la línea de comandos queda en el historial del shell.
"""
import getpass
import sys

try:
    import bcrypt
except ImportError:
    sys.exit("Falta bcrypt. Instálalo con:  pip install bcrypt")


def main():
    clave = getpass.getpass("Contraseña nueva: ")
    if not clave.strip():
        sys.exit("Vacía. No se generó nada.")
    if clave != getpass.getpass("Repítela: "):
        sys.exit("No coinciden. No se generó nada.")
    if len(clave) < 8:
        print("Aviso: menos de 8 caracteres. Se genera igual, pero es corta.\n")

    # La app compara con  bcrypt.checkpw(clave.strip().encode(), hash)
    # así que aquí se aplica el mismo .strip(): si no, una contraseña con
    # un espacio al final generaría un hash que la app nunca validaría.
    hash_bcrypt = bcrypt.hashpw(clave.strip().encode(), bcrypt.gensalt(12)).decode()
    print("\nPon esto en la columna hash del usuario, en la tabla usuarios_app:\n")
    print(f'    "hash": "{hash_bcrypt}",\n')


if __name__ == "__main__":
    main()
