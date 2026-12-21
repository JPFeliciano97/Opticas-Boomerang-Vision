"""
El respaldo automático semanal (respaldo/respaldo_automatico.py).

Corre en GitHub, que en un repositorio público deja descargar a cualquiera
lo que produce. Lo que se vigila:

  · sale un .zip que SIN la contraseña no se abre;
  · con ella trae el Excel, con una hoja por tabla y sus filas;
  · el resumen de la corrida dice cuántas filas, nunca datos de nadie;
  · sin un secreto o con una contraseña corta, se niega a seguir;
  · si una tabla no se puede leer, falla (no da por bueno un respaldo
    incompleto).

Corre contra el Supabase de mentira de las pruebas, sobre una copia de la
base de demo (pacientes ficticios).
"""
import io
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile

AQUI = pathlib.Path(__file__).resolve()
RAIZ = AQUI.parents[2]
sys.path.insert(0, str(AQUI.parents[1] / "arnes"))
from comun import DATOS, ok, terminar  # noqa: E402

try:
    import pyzipper
except ImportError:
    pyzipper = None

CLAVE = "una-clave-de-prueba-larga-123"

# Un "supabase" de mentira para el script: el fakesupabase del arnés.
CARPETA = pathlib.Path(tempfile.mkdtemp(prefix="bv-respaldo-auto-"))
(CARPETA / "supabase.py").write_text(
    "import sys, pathlib\n"
    f"sys.path.insert(0, {str(AQUI.parents[1] / 'arnes')!r})\n"
    "from fakesupabase import create_client\n", encoding="utf-8")
BASE = CARPETA / "db.json"
shutil.copy(DATOS / "db_demo.json", BASE)


def correr(**entorno):
    env = {k: v for k, v in os.environ.items()
           if k not in ("SUPABASE_URL", "SUPABASE_KEY", "RESPALDO_CLAVE")}
    env.update({"PYTHONPATH": str(CARPETA), "FAKE_DB": str(BASE),
                "GITHUB_STEP_SUMMARY": str(CARPETA / "resumen.md")})
    env.update(entorno)
    shutil.rmtree(RAIZ / "respaldo" / "salida", ignore_errors=True)
    (CARPETA / "resumen.md").write_text("", encoding="utf-8")
    return subprocess.run([sys.executable, str(RAIZ / "respaldo" / "respaldo_automatico.py")],
                          env=env, capture_output=True, text=True, timeout=180)


SECRETOS = {"SUPABASE_URL": "http://fake", "SUPABASE_KEY": "fake", "RESPALDO_CLAVE": CLAVE}

print("== se niega sin secretos ==")
for falta in SECRETOS:
    r = correr(**{k: v for k, v in SECRETOS.items() if k != falta})
    ok(f"sin {falta} falla y lo dice", r.returncode != 0 and falta in r.stdout, r.stdout[-200:])
r = correr(**dict(SECRETOS, RESPALDO_CLAVE="corta"))
ok("con una contraseña corta falla", r.returncode != 0 and "16" in r.stdout, r.stdout[-200:])

print("\n== el respaldo ==")
if pyzipper is None:
    ok("pyzipper instalado (pip install -r respaldo/requirements.txt)", False)
    terminar()
r = correr(**SECRETOS)
ok("termina bien", r.returncode == 0, (r.stdout + r.stderr)[-400:])
zips = list((RAIZ / "respaldo" / "salida").glob("*.zip"))
ok("deja un .zip", len(zips) == 1, str(zips))
if zips:
    datos = zips[0].read_bytes()
    sin_clave = True
    try:
        with zipfile.ZipFile(io.BytesIO(datos)) as z:
            z.read(z.namelist()[0])
        sin_clave = False
    except Exception:
        pass
    ok("sin la contraseña no se puede leer", sin_clave)
    otra = True
    try:
        with pyzipper.AESZipFile(io.BytesIO(datos)) as z:
            z.setpassword(b"otra-clave-cualquiera-xx")
            z.read(z.namelist()[0])
        otra = False
    except Exception:
        pass
    ok("con otra contraseña tampoco", otra)
    with pyzipper.AESZipFile(io.BytesIO(datos)) as z:
        z.setpassword(CLAVE.encode())
        nombre = z.namelist()[0]
        xlsx = z.read(nombre)
    ok("con la contraseña sale el Excel", nombre.endswith(".xlsx") and xlsx[:2] == b"PK", nombre)
    import pandas as pd
    hojas = pd.read_excel(io.BytesIO(xlsx), sheet_name=None)
    sys.path.insert(0, str(RAIZ))
    from nucleo.respaldo import TABLAS_RESPALDO  # noqa: E402
    ok("una hoja por tabla", len(hojas) == len(TABLAS_RESPALDO), f"{len(hojas)} hojas")
    db = json.loads(BASE.read_text(encoding="utf-8"))
    ok("con los pacientes de la base",
       len(hojas.get("Pacientes", [])) == len(db["pacientes"]),
       f"{len(hojas.get('Pacientes', []))} de {len(db['pacientes'])}")

    resumen = (CARPETA / "resumen.md").read_text(encoding="utf-8") + r.stdout
    nombres = [p["nombre_completo"] for p in db["pacientes"] if p.get("nombre_completo")]
    docs = [p["documento"] for p in db["pacientes"]]
    ok("el resumen dice las filas por tabla", "| pacientes |" in resumen)
    ok("y no lleva ningún nombre ni documento de paciente",
       not any(n in resumen for n in nombres) and not any(d in resumen for d in docs))

print("\n== una tabla que no se puede leer ==")
r = correr(**SECRETOS, FAKE_FALLA="pagos_saldos:select")
ok("el respaldo falla en vez de darse por bueno",
   r.returncode != 0 and "pagos_saldos" in r.stdout, r.stdout[-300:])

shutil.rmtree(RAIZ / "respaldo" / "salida", ignore_errors=True)
terminar()
