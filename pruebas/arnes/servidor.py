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
    El modulo de Consultorio no se le muestra a cualquier admin: app.py
    tiene una lista de documentos concretos. Se lee de ahi en vez de
    copiarla aqui, por dos razones: no duplicar documentos de personas
    reales en el repositorio, y que si manana cambia esa lista las
    pruebas la sigan sin que haya que acordarse de este archivo.
    """
    import re
    # La lista vive en la constante USUARIOS_CONSULTORIO. La forma vieja
    # (la lista escrita dentro del `if`) se sigue entendiendo: cuando la
    # lista pasó a constante, esta búsqueda dejó de encontrarla, las
    # pruebas entraban con un usuario sin Consultorio y fallaron siete.
    m = (re.search(r"USUARIOS_CONSULTORIO\s*=\s*[\[{(]([^\]})]+)[\]})]", fuente)
         or re.search(r"user_id\s+in\s+\[([^\]]+)\]", fuente))
    if m:
        ids = re.findall(r"[\"']([^\"']+)[\"']", m.group(1))
        if ids:
            return ids[0]
    return "1000000000"


# Sesion ya iniciada, para no gastar media prueba en el login.
st.session_state.setdefault("user_info", {
    "hash": "",
    "nombre": "Dr. Mateo F.",
    "rol": "admin",
    "id": _id_que_ve_consultorio(codigo),
})

exec(compile(codigo, str(APP), "exec"),
     {"__name__": "__main__", "__file__": str(APP)})
