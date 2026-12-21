"""
Pulsar el botón de respaldo baja un Excel con todas las hojas dentro.

La prueba unitaria comprueba que la LISTA de tablas está completa; esta
comprueba que el archivo se genera de verdad, que se puede abrir, y que
trae una hoja por tabla. Es la diferencia entre "el código parece
correcto" y "el dueño se baja un respaldo que sirve".
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (quieta, app_lista, app_corriendo, carpeta_salida, exige_navegador,  # noqa: E402
                   fuente_app, no_se_pudo, ok, terminar)

BASE = None
S = carpeta_salida()


def tablas_esperadas():
    """Las de TABLAS_RESPALDO, leídas de nucleo/respaldo.py (la usan el
    botón de la app y el respaldo automático de GitHub)."""
    src = (pathlib.Path(__file__).resolve().parents[2] / "nucleo" / "respaldo.py").read_text(encoding="utf-8")
    bloque = re.search(r"TABLAS_RESPALDO = \((.*?)\n\)", src, re.S)
    if not bloque:
        no_se_pudo("no se encontró TABLAS_RESPALDO en nucleo/respaldo.py")
    return re.findall(r'\(\s*"([a-z_0-9]+)",\s*"([A-Za-z0-9]+)"', bloque.group(1))


async def main(url):
    esperadas = tablas_esperadas()
    print(f"  la lista dice {len(esperadas)} tablas")

    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await pg.goto(url, wait_until="networkidle")
        await app_lista(pg)

        await pg.get_by_role(
            "button", name=re.compile("Configuración")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Respaldo")).click()
        await quieta(pg)

        cuerpo = await pg.inner_text("body")
        ok("la pestaña dice cuántas tablas lleva",
           f"{len(esperadas)} tablas" in cuerpo,
           f"se buscaba '{len(esperadas)} tablas'")
        ok("avisa de que el archivo lleva datos de pacientes",
           "No lo compartas" in cuerpo)

        await pg.get_by_role(
            "button", name=re.compile("Generar Respaldo Completo")).click()
        await quieta(pg)

        cuerpo = await pg.inner_text("body")
        print("  " + " | ".join(l.strip() for l in cuerpo.split("\n")
                                if "Respaldo listo" in l or "INCOMPLETO" in l)[:200])
        ok("el respaldo se arma sin tablas perdidas",
           "INCOMPLETO" not in cuerpo,
           "alguna tabla no se pudo leer; mira el aviso de la pantalla")
        ok("y la pantalla dice que está listo", "Respaldo listo" in cuerpo)

        # --- la descarga de verdad ---
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role(
                "button", name=re.compile("Descargar Respaldo Completo")).click()
        descarga = await espera.value
        archivo = S / "respaldo_descargado.xlsx"
        await descarga.save_as(str(archivo))
        nombre = descarga.suggested_filename
        print(f"  archivo: {nombre} ({archivo.stat().st_size / 1024:.0f} KB)")

        ok("el nombre lleva la fecha y la hora",
           bool(re.search(r"\d{4}-\d{2}-\d{2}_\d{4}\.xlsx$", nombre)), nombre)
        ok("el archivo no está vacío", archivo.stat().st_size > 5000)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "prueba_respaldo.png"), full_page=True)
        await nav.close()

    # --- se puede abrir, y trae lo que dice traer ---
    try:
        from openpyxl import load_workbook
    except ImportError:
        no_se_pudo("falta openpyxl para abrir el Excel descargado")

    libro = load_workbook(archivo, read_only=True)
    hojas = libro.sheetnames
    print(f"  hojas en el archivo: {len(hojas)}")
    faltan = [h for _t, h in esperadas if h not in hojas]
    ok("hay una hoja por cada tabla de la lista", not faltan,
       f"faltan: {faltan}")

    # Que las hojas no estén vacías de cabecera: una hoja sin ni una
    # fila de títulos significa que la tabla no se escribió.
    sin_cabecera = []
    for hoja in hojas:
        h = libro[hoja]
        primera = next(h.iter_rows(min_row=1, max_row=1, values_only=True), None)
        if not primera or all(c is None for c in primera):
            sin_cabecera.append(hoja)
    print(f"  hojas sin cabecera (tablas vacías en la demo): {len(sin_cabecera)}")
    con_datos = [h for h in hojas if h not in sin_cabecera]
    ok("las tablas con datos traen sus columnas", len(con_datos) >= 8,
       f"{len(con_datos)} hojas con cabecera: {con_datos[:6]}")

    # Las tres que no pueden faltar por nada del mundo.
    for hoja, que_es in (("Pacientes", "los pacientes"),
                         ("HistoriasClinicas", "las historias clínicas"),
                         ("VentasFacturacion", "las facturas")):
        h = libro[hoja]
        filas = sum(1 for _ in h.iter_rows(min_row=2))
        print(f"    {hoja}: {filas} filas")
        ok(f"{que_es} están en el archivo con datos", filas > 0, f"{filas} filas")
    libro.close()

    terminar()


with app_corriendo(BASE) as app:
    asyncio.run(main(app.url))
