"""
El Control Anual ve a TODOS los que ya pasaron el año, por tramos.

El fallo que esto caza: la pantalla solo miraba de 330 a 400 días desde
la última visita. Quien llevaba 401 o más no salía en ninguna lista --
justo el que más falta hace contactar. En la base real son 27 personas
dentro de ese tramo contra 2.315 fuera de él.

Se comprueba también lo que NO se puede decir: 537 pacientes tienen
como fecha más reciente la del volcado del cuaderno (01/01/2019), que
no es una visita sino "no se sabe". Enseñar eso como "última visita"
sería mentir, y la pantalla tiene que decirlo.

La base de la prueba se arma aquí, con fechas contadas desde hoy, para
que la prueba no caduque con el tiempo.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile
import urllib.parse

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, carpeta_salida, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

S = carpeta_salida()
DATOS = pathlib.Path(__file__).resolve().parents[1] / "arnes" / "datos"

# (documento, nombre, días sin venir, tramo donde tiene que salir)
GENTE = (
    ("70000001", "ANA AL DIA",        100, None),
    ("70000002", "BEATRIZ JUSTO ANO", 365, "Justo al año"),
    ("70000003", "CARLOS ANO Y PICO", 500, "Más de un año"),
    ("70000004", "DIANA TRES ANOS",  1000, "Entre 2 y 4 años"),
    ("70000005", "ERNESTO LEJANO",   2000, "Más de 4 años"),
)
PLANTILLA = "Hola [NOMBRE], han pasado [TIEMPO] desde tu ultimo examen."


def armar_base():
    """Una base con un paciente en cada tramo, contando desde hoy."""
    base = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    base["historias_clinicas"] = []
    base["ventas_facturacion"] = []
    base["pacientes"] = []
    hoy = datetime.date.today()
    n = 900
    for doc, nombre, dias, _tramo in GENTE:
        fecha = (hoy - datetime.timedelta(days=dias)).isoformat()
        base["historias_clinicas"].append({
            "id_consulta": n, "paciente_documento": doc, "fecha": fecha,
            "nombre_legado": nombre, "celular_legado": "3001112222",
            "motivo_consulta": "CONTROL", "rx_final_od": "", "rx_final_oi": "",
            "dp": "", "observaciones": "", "adicion": "", "ultimo_control": "",
            "pendiente_revisar": False, "origen": "LEGADO",
            "modificado_por": None, "modificado_fecha": None,
        })
        n += 1
    # El del volcado: su fecha más reciente es la que puso la migración,
    # no una visita. La pantalla no puede presentarla como tal.
    base["historias_clinicas"].append({
        "id_consulta": n, "paciente_documento": "70000006",
        "fecha": "2019-01-01", "nombre_legado": "FABIO SIN FECHA",
        "celular_legado": "3001112222", "motivo_consulta": "CONTROL",
        "rx_final_od": "", "rx_final_oi": "", "dp": "", "observaciones": "",
        "adicion": "", "ultimo_control": "", "pendiente_revisar": False,
        "origen": "LEGADO", "modificado_por": None, "modificado_fecha": None,
    })
    base["configuracion"] = [{"clave": "tpl_anual", "valor": PLANTILLA}]

    tmp = pathlib.Path(tempfile.mkdtemp(prefix="bv-control-")) / "db_control.json"
    tmp.write_text(json.dumps(base, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    return tmp


async def elegir_tramo(pg, etiqueta):
    caja = pg.locator('[aria-label*="contactar"]')
    await caja.first.click()
    await pg.wait_for_timeout(600)
    await pg.get_by_role("option", name=re.compile(re.escape(etiqueta))).click()
    await quieta(pg)
    return await pg.inner_text("body")


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)

        cuerpo = await pg.inner_text("body")

        print("  == el tramo de siempre sigue siendo el de por defecto ==")
        # Lo elegido en un desplegable NO está en el texto de la página:
        # vive en el atributo value del input.
        elegido = await pg.locator('[aria-label*="contactar"]').first \
            .get_attribute("value")
        ok("arranca en 'Justo al año'", "Justo al año" in (elegido or ""),
           repr(elegido))
        ok("y ahí sale quien cumple el año",
           "BEATRIZ JUSTO ANO" in cuerpo.upper())
        for doc, nombre, dias, tramo in GENTE:
            if tramo == "Justo al año" or tramo is None:
                continue
            ok(f"pero todavía no sale {nombre.split()[0].lower()} ({dias} días)",
               nombre not in cuerpo.upper())
        ok("ni quien aún no cumple el año", "ANA AL DIA" not in cuerpo.upper())

        print("\n  == el selector dice cuánta gente hay en cada tramo ==")
        # Lo que antes NO se veía desde ninguna parte de la aplicación:
        # cuánta gente lleva más de 400 días sin aparecer. Las opciones
        # de un desplegable cerrado no están en el texto de la página,
        # hay que abrirlo.
        await pg.locator('[aria-label*="contactar"]').first.click()
        await pg.wait_for_timeout(700)
        opciones = pg.get_by_role("option")
        textos_op = [await opciones.nth(i).inner_text()
                     for i in range(await opciones.count())]
        await pg.keyboard.press("Escape")
        await quieta(pg)
        print("    " + " | ".join(t.strip() for t in textos_op))
        for etiqueta, cuantos in (("Justo al año", 1), ("Más de un año", 1),
                                  ("Entre 2 y 4 años", 1),
                                  ("Más de 4 años", 2),
                                  ("Todos los que ya pasaron el año", 5)):
            linea = next((x for x in textos_op if etiqueta in x), "(no sale)")
            ok(f"'{etiqueta}' dice que hay {cuantos}",
               bool(re.search(r"·\s*" + str(cuantos) + r"\s*$", linea.strip())),
               linea.strip())

        print("\n  == cada tramo enseña a los suyos ==")
        cuerpo = await elegir_tramo(pg, "Más de un año")
        ok("'Más de un año' trae al de 500 días",
           "CARLOS ANO Y PICO" in cuerpo.upper())
        ok("y no al de 365", "BEATRIZ JUSTO ANO" not in cuerpo.upper())
        ok("dice cuánto hace, no solo la fecha",
           bool(re.search(r"hace 1 año y \d+ mes", cuerpo)),
           next((l.strip() for l in cuerpo.split("\n") if "hace " in l), "(nada)"))

        cuerpo = await elegir_tramo(pg, "Más de 4 años")
        ok("'Más de 4 años' trae al de 2000 días",
           "ERNESTO LEJANO" in cuerpo.upper())
        ok("y también al que solo tiene la fecha del volcado",
           "FABIO SIN FECHA" in cuerpo.upper())
        ok("de ese NO se inventa una última visita",
           "no se sabe" in cuerpo,
           "está presentando la fecha del volcado como si fuera una visita")
        ok("y dice de dónde sale esa fecha", "volcado del cuaderno" in cuerpo)

        cuerpo = await elegir_tramo(pg, "Todos los que ya pasaron el año")
        for _doc, nombre, _d, tramo in GENTE:
            if tramo is None:
                continue
            ok(f"'Todos' incluye a {nombre.split()[0].lower()}",
               nombre in cuerpo.upper())
        ok("'Todos' sigue dejando fuera a quien no cumple el año",
           "ANA AL DIA" not in cuerpo.upper())

        print("\n  == el mensaje no le dice 'un año' a quien lleva seis ==")
        enlaces = pg.get_by_role("link", name=re.compile("Enviar WhatsApp"))
        textos = []
        for i in range(await enlaces.count()):
            href = await enlaces.nth(i).get_attribute("href")
            textos.append(urllib.parse.unquote_plus(href or ""))
        juntos = " || ".join(textos)
        ok("el enlace de WhatsApp lleva el tiempo real de cada uno",
           "han pasado 1 año desde" in juntos
           and re.search(r"han pasado 5 años[^|]*desde", juntos) is not None,
           juntos[:300])
        ok("y no queda ningún [TIEMPO] sin cambiar", "[TIEMPO]" not in juntos)
        ok("al que no se sabe cuándo vino se le dice en vago, no una cifra",
           "han pasado bastante tiempo desde" in juntos,
           "se le está dando una cifra de años contada desde la fecha del volcado")

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "prueba_control_anual.png"),
                            full_page=True)
        await nav.close()

    terminar()


if __name__ == "__main__":
    with app_corriendo(armar_base()) as app:
        asyncio.run(main(app.url))
