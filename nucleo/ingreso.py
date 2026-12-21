"""
Frenar a quien prueba contraseñas.

La app está publicada en internet con usuario y contraseña, y el ingreso
no limitaba los intentos: se podían probar contraseñas sin parar contra
un usuario. Aquí, sin pantalla: cuántos fallos lleva un usuario en la
ventana de tiempo y si está bloqueado.

El registro es del SERVIDOR (lo guarda app.py con st.cache_resource), no
de la sesión del navegador: abrir otra pestaña no lo reinicia.
"""
MAX_INTENTOS = 5
VENTANA_SEG = 15 * 60
MAX_USUARIOS_ANOTADOS = 2000


def _limpiar(registro, ahora):
    for usuario in list(registro):
        registro[usuario] = [t for t in registro[usuario] if ahora - t < VENTANA_SEG]
        if not registro[usuario]:
            del registro[usuario]


def segundos_de_bloqueo(registro, usuario, ahora):
    """Cuántos segundos le quedan bloqueado a `usuario` (0 si puede entrar)."""
    _limpiar(registro, ahora)
    fallos = registro.get(usuario, [])
    if len(fallos) < MAX_INTENTOS:
        return 0
    return max(0, int(VENTANA_SEG - (ahora - fallos[-MAX_INTENTOS])) + 1)


def anotar_fallo(registro, usuario, ahora):
    _limpiar(registro, ahora)
    # Quien prueba con miles de usuarios inventados no puede llenar la
    # memoria: se olvidan los más viejos.
    if usuario not in registro and len(registro) >= MAX_USUARIOS_ANOTADOS:
        mas_viejo = min(registro, key=lambda u: registro[u][-1])
        del registro[mas_viejo]
    registro.setdefault(usuario, []).append(ahora)


def olvidar_fallos(registro, usuario):
    registro.pop(usuario, None)
