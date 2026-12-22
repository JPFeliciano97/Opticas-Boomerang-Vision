"""
Los Excel de «Descargar Directorio» e «Exportar lo que estás viendo».

Antes el archivo se armaba en CADA clic de la pantalla, pulsara alguien el
botón o no (el del Directorio, con todos los pacientes, eran ~200 ms por
clic). Ahora se arma solo al pulsar. Lo que se vigila es que siga saliendo
completo:

  · CRM › Directorio: el Excel trae un paciente por fila, todos.
  · Inventario: el Excel trae los productos de la bodega.

Contra la base de demo (pacientes ficticios).
"""
import asyncio
import io
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, carpeta_salida, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

S = carpeta_salida()


async def bajar(pg, nombre_boton):
    # Con varias pruebas a la vez, la app puede seguir cargando: un clic en
    # medio de una recarga se pierde y la descarga nunca llega. Se espera
    # a que quede quieta y a que el botón esté a la vista; después de la
    # descarga (que vuelve a cargar la app), otra vez.
    await quieta(pg)
    boton = pg.get_by_role("button", name=re.compile(nombre_boton)).first
    await boton.wait_for(state="visible", timeout=30000)
    async with pg.expect_download(timeout=60000) as espera:
        await boton.click()
    descarga = await espera.value
    destino = S / descarga.suggested_filename
    await descarga.save_as(str(destino))
    await quieta(pg)
    return destino


async def main(url):
    import pandas as pd
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1440, "height": 1000})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        print("== CRM › Directorio ==")
        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Directorio")).click()
        await quieta(pg)
        archivo = await bajar(pg, "Descargar Directorio completo")
        df = pd.read_excel(archivo)
        ok("se descarga un Excel", archivo.suffix == ".xlsx", archivo.name)
        ok("con un paciente por fila, todos", len(df) == len(db["pacientes"]),
           f"{len(df)} filas, {len(db['pacientes'])} pacientes")
        ok("con sus columnas", {"Documento", "Nombre", "Celular"} <= set(df.columns),
           str(list(df.columns)))

        print("\n== Inventario ==")
        await pg.get_by_role("button", name=re.compile("Inventario")).first.click()
        await quieta(pg)
        archivo = await bajar(pg, "Exportar lo que estás viendo")
        df = pd.read_excel(archivo)
        activos = [p for p in db["inventario"] if p.get("activo", True) is not False]
        ok("se descarga el Excel del inventario", archivo.suffix == ".xlsx", archivo.name)
        ok("con los productos de la bodega", 0 < len(df) <= len(db["inventario"]),
           f"{len(df)} filas; {len(activos)} activos de {len(db['inventario'])}")

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with app_corriendo() as app:
        asyncio.run(main(app.url))
    terminar()
