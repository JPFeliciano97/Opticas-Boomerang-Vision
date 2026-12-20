"""
Los usuarios de la app: qué se deja hacer al darlos de alta, al cambiar
su rol y al quitarles el acceso.

Lo que importa no romper: que nunca quede la app sin ningún administrador
activo (nadie podría volver a dar acceso a nadie), y que nadie se quite
el acceso o el rol de administrador a sí mismo sin querer.
"""
import re

ROLES = {
    "admin": "Administrador",
    "asesor_limitado": "Asesor (limitado)",
    "doctor_limitado": "Doctor (limitado)",
}
LARGO_MINIMO_CLAVE = 8


def normalizar_usuario(usuario):
    """Con lo que se entra: sin espacios y en minúsculas, igual que al
    iniciar sesión."""
    return str(usuario or "").strip().lower()


def problema_clave(clave, repetida):
    if len(clave or "") < LARGO_MINIMO_CLAVE:
        return f"La contraseña debe tener al menos {LARGO_MINIMO_CLAVE} caracteres."
    if clave != repetida:
        return "Las dos contraseñas no coinciden."
    return None


def problema_usuario_nuevo(usuario, nombre, rol, clave, repetida, existentes):
    u = normalizar_usuario(usuario)
    if not u:
        return "Falta el usuario (normalmente, la cédula)."
    if not re.fullmatch(r"[a-z0-9._-]{3,40}", u):
        return "El usuario solo puede tener letras, números, punto, guion y guion bajo (3 a 40)."
    if u in {normalizar_usuario(x) for x in existentes}:
        return f"Ya existe un usuario «{u}»."
    if not str(nombre or "").strip():
        return "Falta el nombre."
    if rol not in ROLES:
        return "Elige un rol."
    return problema_clave(clave, repetida)


def _admins_activos(usuarios):
    return {u for u, d in usuarios.items() if d.get("rol") == "admin" and d.get("activo", True)}


def problema_al_cambiar(objetivo, cambios, yo, usuarios):
    """
    ¿Se puede aplicar `cambios` (rol, activo) al usuario `objetivo`?

    usuarios: {usuario: {"rol", "activo", ...}} con TODOS, activos o no.
    """
    actual = usuarios.get(objetivo) or {}
    nuevo = {**actual, **cambios}
    if objetivo == yo:
        if nuevo.get("activo", True) is False:
            return "No puedes quitarte el acceso a ti mismo."
        if actual.get("rol") == "admin" and nuevo.get("rol") != "admin":
            return "No puedes quitarte el rol de administrador a ti mismo."
    quedan = _admins_activos({**usuarios, objetivo: nuevo})
    if not quedan:
        return "Tiene que quedar al menos un administrador activo."
    return None


def filas_semilla(usuarios_codigo, consultorio):
    """Los usuarios del código, como filas de usuarios_app."""
    return [{
        "usuario": normalizar_usuario(u),
        "nombre": d.get("nombre") or u,
        "rol": d.get("rol") or "asesor_limitado",
        "hash": d["hash"],
        "consultorio": u in consultorio,
        "activo": True,
        "creado_por": "migración desde el código",
    } for u, d in usuarios_codigo.items()]


def como_sesion(fila):
    """La fila de la base, en la forma que usa la sesión (user_info)."""
    return {"hash": fila["hash"], "nombre": fila.get("nombre") or fila["usuario"],
            "rol": fila.get("rol") or "asesor_limitado", "id": fila["usuario"],
            "consultorio": bool(fila.get("consultorio")),
            "activo": fila.get("activo", True) is not False}
