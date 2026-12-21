"""
Utilidades compartidas por todas las pruebas.

Aqui vive todo lo que depende de la maquina (donde esta app.py, donde
esta el navegador, en que puerto levantar la app) para que ninguna
prueba traiga rutas escritas a mano. Si manana el proyecto se mueve de
carpeta, se arregla en este archivo y no en 34.

Tres resultados posibles para una prueba, y hay que distinguirlos:

    exit 0  -> paso
    exit 1  -> FALLA (hay un error de verdad en la app)
    exit 2  -> NO SE PUDO PROBAR (falta el navegador, falta streamlit...)

El 2 existe porque una prueba que se salta en silencio es peor que
ninguna prueba: da la sensacion de red de seguridad sin serlo. Ya paso
una vez en este proyecto, asi que aqui un salto se ve y cuenta.
"""
import ast
import contextlib
import glob
import json
import re as _re_comun
import os
import pathlib
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

AQUI = pathlib.Path(__file__).resolve().parent          # pruebas/arnes
PRUEBAS = AQUI.parent                                   # pruebas
RAIZ = PRUEBAS.parent                                   # raiz del repositorio
APP = RAIZ / "app.py"
DATOS = AQUI / "datos"
SERVIDOR = AQUI / "servidor.py"


# ---------------------------------------------------------------- informe

_fallos = []


def ok(titulo, condicion, detalle=""):
    """Apunta un caso. Devuelve el booleano para poder encadenar."""
    paso = bool(condicion)
    print(f"  [{'ok ' if paso else 'FALLA'}] {titulo}"
          + (f"\n          {detalle}" if detalle else ""), flush=True)
    if not paso:
        _fallos.append(titulo)
    return paso


def terminar():
    """Cierra la prueba con el codigo de salida que corresponde."""
    print()
    if _fallos:
        print(f"FALLAN {len(_fallos)}: {_fallos}")
        sys.exit(1)
    print("Todos los casos pasan.")
    sys.exit(0)


def no_se_pudo(motivo):
    """La prueba no llego a ejecutarse. NO es un aprobado."""
    print(f"\nNO SE PUDO PROBAR: {motivo}")
    sys.exit(2)


def hay_fallos():
    return bool(_fallos)


# ------------------------------------------------------- leer app.py sola

# El panel flotante lleva su estado en la CLAVE del contenedor, asi que
# no hay UNA clase sino dos: abierto y cerrado. Vive aqui para que un
# cambio de nombre se arregle en un sitio y no en cinco pruebas.
PANEL_FLOTANTE = ".st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado"


def archivos_de_la_app():
    """
    Los ficheros de codigo de la aplicacion.

    app.py primero, y despues los modulos de al lado: los sueltos de la
    raiz y los de nucleo/, que es donde se esta llevando lo que app.py
    sabe hacer sin interfaz ni base de datos. Van apareciendo aqui
    solos conforme se parte el archivo, asi que las pruebas unitarias
    siguen encontrando sus funciones sin que haya que tocarlas.
    """
    otros = [p for p in sorted(RAIZ.glob("*.py")) if p != APP]
    otros += [p for p in sorted((RAIZ / "nucleo").glob("*.py"))
              if p.name != "__init__.py"]
    return [APP] + otros


def fuente_app():
    """El codigo de app.py, para las pruebas que leen el fuente."""
    return APP.read_text(encoding="utf-8")


def funciones_de_app(nombres, extras=None):
    """
    Saca funciones y constantes del nivel superior de app.py sin
    arrancar Streamlit, para poder probar logica pura muy rapido.

    Si alguno de los `nombres` pedidos no aparece, la prueba FALLA en
    vez de seguir con la mitad: el error que se quiere evitar es que
    alguien renombre una funcion, la prueba no la encuentre, se salte
    su unica comprobacion y aun asi diga que todo pasa.
    """
    import datetime
    import difflib
    import math
    import re
    import unicodedata

    import pandas as pd

    espacio = {
        "re": re, "unicodedata": unicodedata, "pd": pd, "math": math,
        "difflib": difflib,
        "datetime": datetime.datetime, "date": datetime.date,
        "timedelta": datetime.timedelta, "timezone": datetime.timezone,
        "json": json, "os": os,
    }
    espacio.update(extras or {})

    for archivo in archivos_de_la_app():
        src = archivo.read_text(encoding="utf-8")
        for nodo in ast.parse(src).body:
            if isinstance(nodo, (ast.FunctionDef, ast.Assign, ast.AnnAssign)):
                trozo = ast.get_source_segment(src, nodo)
                if not trozo:
                    continue
                try:
                    exec(trozo, espacio)
                except Exception:
                    # Muchisimas lineas de app.py necesitan streamlit
                    # vivo; se ignoran a proposito. Lo que no se ignora
                    # es que falte algo que la prueba pidio: eso se
                    # revisa justo abajo.
                    pass

    faltan = [n for n in nombres if n not in espacio]
    if faltan:
        print(f"  [FALLA] no se pudieron extraer de app.py: {faltan}")
        print("          (se renombro o se movio dentro de una funcion)")
        sys.exit(1)
    return {n: espacio[n] for n in nombres}


def cliente_falso(db):
    """
    Un cliente de Supabase de mentira con los datos que se le pasen.

    Sirve para probar las funciones que consultan la base (que filtros
    arman, que filas se traen) sin arrancar la interfaz ni tocar nada
    de verdad. Cada llamada usa su propio fichero temporal.
    """
    carpeta = pathlib.Path(tempfile.mkdtemp(prefix="bv-unitaria-"))
    ruta = carpeta / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    os.environ["FAKE_DB"] = str(ruta)
    if str(AQUI) not in sys.path:
        sys.path.insert(0, str(AQUI))
    import fakesupabase
    return fakesupabase.create_client("http://fake", "fake")


# ------------------------------------------------------------ la maquina

def carpeta_salida():
    """Donde dejar capturas y PDFs de las pruebas."""
    d = pathlib.Path(os.environ.get("PRUEBAS_SALIDA")
                     or (pathlib.Path(tempfile.gettempdir()) / "pruebas-bv"))
    d.mkdir(parents=True, exist_ok=True)
    return d


def chromium():
    """
    Ruta a un Chrome/Chromium usable, o None.

    Orden: lo que diga PRUEBAS_CHROME, el que trae preinstalado el
    entorno, y por ultimo el que haya en el PATH.
    """
    puesto = os.environ.get("PRUEBAS_CHROME")
    if puesto and pathlib.Path(puesto).exists():
        return puesto
    for patron in ("/opt/pw-browsers/chromium*/chrome-linux64/chrome",
                   "/opt/pw-browsers/chromium*/chrome-linux/chrome",
                   "/opt/pw-browsers/chromium"):
        encontrados = sorted(glob.glob(patron))
        if encontrados:
            return encontrados[-1]
    for nombre in ("chromium", "chromium-browser", "google-chrome", "chrome"):
        ruta = shutil.which(nombre)
        if ruta:
            return ruta
    return None


def exige_navegador():
    """Devuelve la ruta del navegador o corta la prueba con exit 2."""
    try:
        import playwright  # noqa: F401
    except ImportError:
        no_se_pudo("falta playwright (pip install playwright)")
    ruta = chromium()
    if not ruta:
        no_se_pudo("no se encontro Chrome/Chromium; "
                   "indicalo en la variable PRUEBAS_CHROME")
    return ruta


def _puerto_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def base_actual():
    """
    Ruta del JSON que la app en marcha esta usando ahora mismo.

    Para las pruebas que, despues de hacer clic, abren la base para
    comprobar que lo guardado es lo que se esperaba.
    """
    ruta = os.environ.get("PRUEBAS_DB")
    if not ruta:
        raise RuntimeError("no hay ninguna app en marcha "
                           "(esto se usa dentro de app_corriendo)")
    return pathlib.Path(ruta)


def datos_actuales():
    """La base en marcha, ya leida."""
    with open(base_actual(), encoding="utf-8") as f:
        return json.load(f)


class AppViva:
    """Una app corriendo de verdad, con su base de datos de mentira."""

    def __init__(self, url, db, registro, proceso):
        self.url = url
        self.db = db                  # ruta al JSON que la app esta usando
        self.registro = registro      # ruta al log de streamlit
        self._proceso = proceso

    def datos(self):
        """Lee la base tal como la dejo la app (para revisar guardados)."""
        with open(self.db, encoding="utf-8") as f:
            return json.load(f)

    def tabla(self, nombre):
        return self.datos().get(nombre, [])


def _con_usuarios(ruta):
    """
    Si la base de prueba no trae usuarios, le pone los de db_demo.json.

    Los usuarios viven en la tabla usuarios_app desde que salieron del
    código (el repositorio es público). Las bases de prueba anteriores no
    la traían, y sin ella la sesión de prueba no encuentra a su usuario y
    la app la manda a la pantalla de entrada.
    """
    db = json.loads(ruta.read_text(encoding="utf-8"))
    if db.get("usuarios_app"):
        return
    demo = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["usuarios_app"] = demo.get("usuarios_app", [])
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")


@contextlib.contextmanager
def app_corriendo(base=None, espera=120, entorno_extra=None):
    """
    Arranca app.py contra una copia de una base de demo y la apaga al
    salir del bloque.

    `entorno_extra` añade variables de entorno a la app. Se usa sobre
    todo con FAKE_FALLA, para provocar un fallo de guardado y comprobar
    que la aplicación lo dice en vez de callárselo.

    Se trabaja sobre una COPIA: las pruebas escriben (facturas, abonos,
    gastos) y no deben ensuciar el fichero de datos del repositorio ni
    pisarse entre ellas. El puerto se pide libre al sistema, asi que
    dos pruebas pueden correr a la vez sin chocar.
    """
    if shutil.which("streamlit") is None:
        try:
            import streamlit  # noqa: F401
        except ImportError:
            no_se_pudo("falta streamlit (pip install -r requirements.txt)")

    origen = pathlib.Path(base) if base else (DATOS / "db_demo.json")
    if not origen.is_absolute():
        origen = DATOS / origen
    if not origen.exists():
        no_se_pudo(f"no existe la base de demo {origen}")

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bv-prueba-"))
    db = tmp / origen.name
    shutil.copy(origen, db)
    _con_usuarios(db)
    registro = tmp / "streamlit.log"
    puerto = _puerto_libre()
    # Para que la prueba pueda abrir la misma base que la app.
    os.environ["PRUEBAS_DB"] = str(db)

    entorno = dict(os.environ)
    entorno.update({
        "FAKE_DB": str(db),
        "APP_PATH": str(APP),
        "SUPABASE_URL": "http://fake",
        "SUPABASE_KEY": "fake",
        "AUTH_SECRET": "prueba",
        "PYTHONPATH": str(AQUI) + os.pathsep + entorno.get("PYTHONPATH", ""),
        "STREAMLIT_SERVER_HEADLESS": "true",
        "STREAMLIT_BROWSER_GATHER_USAGE_STATS": "false",
        "STREAMLIT_GLOBAL_DEVELOPMENT_MODE": "false",
    })
    entorno.update({k: str(v) for k, v in (entorno_extra or {}).items()})

    with open(registro, "w", encoding="utf-8") as salida:
        proceso = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", str(SERVIDOR),
             "--server.port", str(puerto),
             "--server.address", "127.0.0.1",
             "--server.headless", "true",
             "--server.fileWatcherType", "none",
             "--browser.gatherUsageStats", "false"],
            cwd=str(RAIZ), env=entorno, stdout=salida,
            stderr=subprocess.STDOUT)

    url = f"http://127.0.0.1:{puerto}/"
    salud = f"http://127.0.0.1:{puerto}/_stcore/health"
    try:
        limite = time.time() + espera
        while True:
            if proceso.poll() is not None:
                cola = registro.read_text(encoding="utf-8", errors="replace")[-1500:]
                no_se_pudo(f"la app no arranco (codigo {proceso.returncode}):\n{cola}")
            try:
                with urllib.request.urlopen(salud, timeout=2) as r:
                    if r.status == 200:
                        break
            except (urllib.error.URLError, OSError):
                pass
            if time.time() > limite:
                cola = registro.read_text(encoding="utf-8", errors="replace")[-1500:]
                no_se_pudo(f"la app no respondio en {espera}s:\n{cola}")
            time.sleep(0.5)
        print(f"  (app en {url}, base {db.name})", flush=True)
        yield AppViva(url, db, registro, proceso)
    finally:
        proceso.terminate()
        try:
            proceso.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proceso.kill()


# --------------------------------------------------------- el navegador

async def abrir_navegador(p, ancho=1500, alto=1250, movil=False):
    """Navegador + pagina listos, con los errores de javascript apuntados."""
    nav = await p.chromium.launch(
        executable_path=exige_navegador(),
        args=["--no-sandbox", "--headless=new"])
    if movil:
        ctx = await nav.new_context(
            viewport={"width": ancho, "height": alto},
            device_scale_factor=2, is_mobile=True, has_touch=True,
            user_agent="Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) "
                       "AppleWebKit/605.1.15 (KHTML, like Gecko) "
                       "Version/17.0 Mobile/15E148 Safari/604.1")
    else:
        ctx = await nav.new_context(viewport={"width": ancho, "height": alto})
    pg = await ctx.new_page()
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    return nav, pg, errores


async def app_lista(pg):
    """Tras abrir o recargar la página: espera a que la app haya corrido
    por primera vez (sale el login o el menú) y se quede quieta."""
    await pg.wait_for_selector('input[aria-label="Usuario"], [data-testid="stSidebar"]', state="attached",
                               timeout=90000)
    await quieta(pg, quietud=1000)


async def entrar(pg, url, segundos=6000):
    """Carga la app y pasa el login si aparece."""
    import re as _re
    await pg.goto(url, wait_until="networkidle")
    # El primer arranque de la app sí necesita un margen: hasta que llega
    # el primer mensaje del servidor no hay nada que observar.
    # Hasta que el script corre por primera vez no hay nada que observar:
    # se espera a que salga el login o el menú lateral.
    await pg.wait_for_selector('input[aria-label="Usuario"], [data-testid="stSidebar"]', state="attached",
                               timeout=90000)
    await quieta(pg, quietud=1000, limite=max(segundos, 30000))
    if await pg.get_by_label("Usuario").count():
        await pg.get_by_label("Usuario").fill("admin")
        await pg.get_by_label("Contraseña").fill("admin")
        await pg.get_by_role(
            "button", name=_re.compile("Ingresar|Entrar")).first.click()
        await quieta(pg, quietud=1000)


async def abrir_accion_factura(pg, accion):
    """
    Abre en Facturación la pantalla de una acción: "cobrar", "editar",
    "reimprimir" o "anular".

    Eran pestañas propias; desde que Facturación tiene tres pestañas viven
    dentro de «Buscar Factura», con un atajo arriba para cada una.
    """
    await pg.get_by_role("tab", name=_re_comun.compile("Buscar Factura")).click()
    await quieta(pg)
    # Tocar el atajo de la que ya está abierta la CIERRA: si ya se ve, no
    # se toca.
    if await pg.locator(f".st-key-bf_panel_{accion}").is_visible():
        return
    await pg.locator(f".st-key-bf_ir_{accion} button").click()
    await quieta(pg)


async def quieta(pg, quietud=500, limite=45000, arranque=2000):
    """
    Espera a que Streamlit termine de correr y la pantalla deje de cambiar;
    devuelve cuánto tardó (ms).

    Dos señales, las dos necesarias:
      · stApp lleva data-test-script-state = "running" mientras el script
        de Python corre y "notRunning" cuando acaba. Es la señal exacta de
        que lo que se tocó ya se procesó (una espera fija solo adivina).
      · Aun terminado el script, el navegador sigue pintando un momento
        (componentes, gráficas): se espera además `quietud` ms sin cambios
        en la página.
    Tras un clic, el script puede tardar en ARRANCAR (con varias pruebas
    a la vez, más de medio segundo): ese silencio inicial no es «ya
    terminó». Por eso la quietud no empieza a contar hasta haber visto el
    script correr, o hasta que pasen `arranque` ms sin que arranque (una
    acción que no recarga nada, como abrir un desplegable). Se mide con un observador del DOM y no con una espera fija:
    con una espera fija el número que sale es el de la espera, no el de la
    app. (Ese error ya se cometió dos veces aquí.)
    """
    return await pg.evaluate(
        """([quietud, limite, arranque]) => new Promise(listo => {
            const t0 = performance.now();
            const app = () => document.querySelector('[data-testid="stApp"]');
            const corriendo = () => (app() && app().getAttribute('data-test-script-state') === 'running');
            let ultimoCambio = performance.now();
            const obs = new MutationObserver(() => { ultimoCambio = performance.now(); });
            obs.observe(document.body, {childList: true, subtree: true,
                                        attributes: true, characterData: true});
            let vioCorrer = false;
            const mirar = () => {
                const ahora = performance.now();
                if (corriendo()) { ultimoCambio = ahora; vioCorrer = true; }
                const arranco = vioCorrer || ahora - t0 >= arranque;
                if ((arranco && ahora - ultimoCambio >= quietud) || ahora - t0 >= limite) {
                    obs.disconnect();
                    listo(Math.round(ahora - t0 - quietud));
                } else {
                    setTimeout(mirar, 50);
                }
            };
            setTimeout(mirar, 50);
        })""", [quietud, limite, arranque])


async def poner_fecha(pg, fecha, n=0):
    """
    Escribe una fecha (DD/MM/AAAA) en un campo de fecha de Streamlit.

    No se puede hacer de la manera obvia. El <input> de verdad esta
    ESCONDIDO fuera de la pantalla a proposito (su contenedor es
    `hidden-dateinput-container`, con position:fixed en -1,-1), asi que
    ni se puede hacer clic en el ni vale rellenarlo: lo que se ve es un
    campo propio de react-aria partido en tres trozos -- dia, mes y
    año -- y hay que teclear en ellos.

    Esto importa mas de lo que parece: la prueba del cuadre de caja
    rellenaba el input escondido, la pantalla se quedaba en el dia de
    hoy (todo en ceros) y la prueba no se enteraba.
    """
    dia, mes, anio = str(fecha).split("/")
    trozos = pg.locator(
        f'[data-testid="stDateInputField"] >> nth={n} >> [role="spinbutton"]')
    if await trozos.count() < 3:
        trozos = pg.locator('[data-testid="stDateInputField"] [role="spinbutton"]')
    if await trozos.count() < 3:
        return False
    await trozos.nth(0).click()
    for trozo in (dia, mes, anio):
        await pg.keyboard.type(trozo, delay=90)
    await pg.wait_for_timeout(800)
    await pg.keyboard.press("Escape")
    await quieta(pg)
    return True


async def marco_de_impresion(pg):
    """
    El componente del visor de impresion, o None.

    La factura no se dibuja como HTML en la pagina: se arma un PDF y se
    mete en un componente con un boton. Ese componente es un iframe, asi
    que hay que buscarlo entre los marcos de la pagina.
    """
    for f in [f for f in pg.frames if f != pg.main_frame]:
        try:
            if await f.locator("#btnImp").count() > 0:
                return f
        except Exception:
            pass
    return None


async def pdf_para_imprimir(pg, guardar_en=None):
    """
    Los bytes del PDF que el visor manda a la impresora, o None.

    Es EL documento que sale por la impresora, no una aproximacion: se
    lee el mismo base64 que lleva el componente dentro.
    """
    import base64
    marco = await marco_de_impresion(pg)
    if marco is None:
        return None
    b64 = await marco.evaluate("() => (typeof B64 === 'string') ? B64 : ''")
    if not b64:
        return None
    datos = base64.b64decode(b64)
    if guardar_en:
        pathlib.Path(guardar_en).write_bytes(datos)
    return datos


def texto_de_pdf(datos):
    """
    El texto de un PDF, para poder leer lo que sale en el papel.

    Necesita pdftotext (paquete poppler-utils). Si no esta, la prueba
    corta con "NO SE PUDO" en vez de dar por bueno lo que no comprobo.
    """
    if not shutil.which("pdftotext"):
        no_se_pudo("falta pdftotext (poppler-utils) para leer el papel")
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bv-pdf-")) / "papel.pdf"
    tmp.write_bytes(datos)
    return subprocess.run(["pdftotext", "-layout", str(tmp), "-"],
                          capture_output=True, text=True).stdout


async def celdas(tabla):
    """
    Lee un st.dataframe. Se pinta en un canvas, asi que el texto no
    esta en el DOM: hay que sacarlo de las etiquetas de accesibilidad.
    """
    out = []
    for c in await tabla.locator(
            '[role="gridcell"],[data-testid="glide-cell"]').all():
        out.append((await c.get_attribute("aria-label")) or "")
    return out
