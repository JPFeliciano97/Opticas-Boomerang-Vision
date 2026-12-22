"""
Arranca app.py con una base de datos de mentira.

Esto es lo que ejecuta `streamlit run` cuando una prueba de navegador
llama a `comun.app_corriendo(...)`. No toca Supabase: reemplaza el
modulo entero por `fakesupabase`, que guarda en un JSON.

Se entera de todo por variables de entorno (las pone `comun.py`):
    FAKE_DB    el JSON que hace de base de datos
    APP_PATH   el app.py que se quiere probar
"""
import os
import pathlib
import sys
import time
import types

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
# La raiz del repositorio, para que app.py pueda importar sus propios
# modulos (nucleo/...). Al arrancar con `streamlit run servidor.py`, en
# sys.path entra la carpeta de ESTE archivo, no la del proyecto.
sys.path.insert(0, str(AQUI.parents[1]))

# Respeta la base que le pasen. Antes la pisaba siempre con db.json:
# una prueba podia preparar sus datos en otro archivo, ver que la app
# no los encuentra y echarle la culpa al codigo de la app, cuando lo
# que pasaba era que estaba leyendo otra base.
os.environ.setdefault("FAKE_DB", str(AQUI / "datos" / "db_demo.json"))

import fakesupabase  # noqa: E402

falso = types.ModuleType("supabase")
falso.create_client = fakesupabase.create_client
sys.modules["supabase"] = falso

os.environ.setdefault("SUPABASE_URL", "http://fake")
os.environ.setdefault("SUPABASE_KEY", "fake")
os.environ.setdefault("AUTH_SECRET", "prueba")

import streamlit as st  # noqa: E402

APP = pathlib.Path(os.environ.get("APP_PATH")
                   or (AQUI.parents[1] / "app.py")).resolve()
codigo = APP.read_text(encoding="utf-8")


def _id_que_ve_consultorio(fuente):
    """
    El usuario con el que entran las pruebas: el administrador que ve
    Consultorio en la base de prueba (datos/db_demo.json → usuarios_app).

    Antes se sacaba de la lista USUARIOS_CONSULTORIO de app.py, con las
    cédulas reales. Los usuarios viven ahora en la base (fase 30) y en el
    código no queda ninguna cédula, así que las pruebas traen los suyos.
    """
    return "1000000000"


# Sesion ya iniciada, para no gastar media prueba en el login.
st.session_state.setdefault("user_info", {
    "hash": "",
    "nombre": "Dr. Mateo F.",
    "rol": "admin",
    "id": _id_que_ve_consultorio(codigo),
})



@st.cache_resource(show_spinner=False)
def _compilado(fuente, ruta):
    """app.py compilado una sola vez (Streamlit hace lo mismo con el
    script que lanza: aquí el script es este archivo, y app.py se
    compilaba de nuevo en cada clic, ~0,2 s de más por clic)."""
    return compile(fuente, ruta, "exec")


# PERF_LOG: anota cuánto tardó cada vuelta del script y en qué módulo,
# para medir la rapidez de cada pantalla (ver pruebas/visual/).
# PERF_PERFIL=carpeta: además, el perfil (cProfile) de cada vuelta, para
# ver en qué funciones se va el tiempo.
_globales = {"__name__": "__main__", "__file__": str(APP)}
_perfil = None
if os.environ.get("PERF_PERFIL"):
    import cProfile
    _perfil = cProfile.Profile()
    _perfil.enable()
_inicio = time.perf_counter()
try:
    exec(_compilado(codigo, str(APP)), _globales)
finally:
    if _perfil is not None:
        _perfil.disable()
        _perfil.dump_stats(str(pathlib.Path(os.environ["PERF_PERFIL"])
                               / f"{time.time():.3f}_{str(_globales.get('modulo'))[2:12].strip()}.prof"))
    if os.environ.get("PERF_LOG"):
        with open(os.environ["PERF_LOG"], "a", encoding="utf-8") as _f:
            _f.write(f"{_globales.get('modulo')}\t{time.perf_counter() - _inicio:.3f}\n")
