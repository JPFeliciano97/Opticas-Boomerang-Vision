"""
La pantalla de nombres por revisar decide bien los dos casos.

Qué se juega aquí: hay cédulas bajo las que las historias traen DOS
nombres distintos. Si es la misma persona escrita de dos maneras, hay
que crear la ficha con el nombre bueno; si son dos personas con la
cédula arrastrada del cuaderno viejo, NO se puede crear ninguna ficha
-- el nombre de la ficha manda sobre el de la historia, así que una
ficha equivocada empieza a tapar el nombre correcto en todas las
pantallas.

La prueba hace las dos cosas en el navegador y luego ABRE LA BASE para
ver qué quedó escrito de verdad: una ficha con el nombre elegido y su
celular en un caso, y ninguna ficha en el otro.
"""
import asyncio
import json
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, base_actual, carpeta_salida,  # noqa: E402
                   datos_actuales, entrar, exige_navegador, ok, quieta,
                   terminar)

BASE = "db_nombres.json"
S = carpeta_salida()


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role(
            "tab", name=re.compile("Nombres por revisar")).click()
        await quieta(pg)

        cuerpo = await pg.inner_text("body")
        ok("la pestaña dice cuántos quedan por revisar",
           bool(re.search(r"Quedan\s+2\s+por revisar", cuerpo)),
           next((l.strip() for l in cuerpo.split("\n") if "Quedan" in l), "(no sale)"))
        ok("muestra los dos nombres del primer caso",
           "JUAN PEREZ GOMEZ" in cuerpo and "JUAN PEREZ" in cuerpo)
        ok("muestra los dos nombres del segundo caso",
           "ANA RUIZ" in cuerpo and "CARLOS SOTO" in cuerpo)
        ok("y para cada nombre dice cuántas visitas tiene",
           bool(re.search(r"\d+ visitas?\b", cuerpo)), cuerpo[:0])
        ok("y enseña el celular, que es lo que delata si son la misma",
           "3001112222" in cuerpo)

        # --- caso 1: la misma persona ---
        # Lo que se propone por defecto es el nombre con MÁS apellidos:
        # un apellido de más es información, una abreviatura es
        # información perdida.
        selector = pg.locator(
            '[aria-label*="nombre correcto"], [aria-label*="cuál es el nombre"]')
        propuesto = await selector.first.get_attribute("value")
        ok("propone el nombre más completo, no el primero del alfabeto",
           propuesto == "JUAN PEREZ GOMEZ", repr(propuesto))

        # Y se elige a propósito el OTRO: si la pantalla se quedara con
        # el propuesto, esta prueba no notaría nada. Eligiendo el que no
        # es el de por defecto, el nombre que acabe en la ficha
        # demuestra que manda el desplegable.
        await selector.first.click()
        await pg.wait_for_timeout(600)
        await pg.get_by_role("option", name="JUAN PEREZ", exact=True).click()
        await quieta(pg)

        await pg.get_by_role(
            "button", name=re.compile("Misma persona")).first.click()
        await quieta(pg)
        await quieta(pg)

        db = datos_actuales()
        fichas = {f["documento"]: f for f in db.get("pacientes", [])}
        ok("se creó la ficha del que era la misma persona",
           "90000001" in fichas,
           f"fichas nuevas: {[d for d in fichas if d.startswith('9000')]}")
        creada = fichas.get("90000001", {})
        ok("y con el nombre que se eligió, no con el propuesto",
           creada.get("nombre_completo") == "JUAN PEREZ",
           repr(creada.get("nombre_completo")))
        ok("se le puso el celular que traían las historias",
           creada.get("celular") == "3001112222", repr(creada.get("celular")))

        # La ocupación y la dirección de esta persona ya estaban sacadas
        # del Excel viejo, esperando a que su ficha existiera. Si la
        # ficha nace sin ellas, ese dato se queda guardado para siempre
        # sin que nadie vuelva a buscarlo.
        ok("la ficha nace con la ocupación que esperaba del Excel",
           creada.get("ocupacion") == "ESTUDIANTE",
           f"{creada.get('ocupacion')!r} (se esperaba la versión limpia, "
           f"no 'EST. 8')")
        ok("y con la dirección",
           creada.get("direccion") == "CLL 1 #2-3", repr(creada.get("direccion")))
        ok("queda apuntada para poder deshacerlo",
           any(r.get("documento") == "90000001"
               for r in db.get("respaldo_fichas_creadas", [])))
        rev = {r["documento"]: r for r in db.get("revision_nombres_duplicados", [])}
        ok("el caso queda marcado como resuelto",
           rev.get("90000001", {}).get("decision") == "misma_persona",
           repr(rev.get("90000001", {}).get("decision")))
        ok("con rastro de quién lo decidió",
           bool(rev.get("90000001", {}).get("resuelto_por")),
           repr(rev.get("90000001", {}).get("resuelto_por")))

        # Solo la pantalla, sin la burbuja de confirmación: esa dice
        # «Ficha creada: JUAN PEREZ» durante unos segundos.
        cuerpo = await pg.locator('[data-testid="stMain"]').inner_text()
        ok("el caso resuelto desaparece de la lista",
           "JUAN PEREZ" not in cuerpo)
        ok("y el otro sigue ahí esperando",
           "ANA RUIZ" in cuerpo and "CARLOS SOTO" in cuerpo)

        # --- caso 2: dos personas distintas -> NINGUNA ficha ---
        await pg.get_by_role(
            "button", name=re.compile("Son distintas")).first.click()
        await quieta(pg)
        await quieta(pg)

        db = datos_actuales()
        docs = {f["documento"] for f in db.get("pacientes", [])}
        ok("NO se creó ficha para la cédula con dos personas",
           "90000002" not in docs,
           "se creó una ficha que taparía el nombre de una de las dos")
        ok("ni aunque tuviera datos del Excel esperando",
           "90000002" not in docs,
           "tener ocupación y dirección guardadas no es motivo para crear "
           "una ficha que no se debe crear")
        rev = {r["documento"]: r for r in db.get("revision_nombres_duplicados", [])}
        ok("pero queda marcado, para no volver a preguntarlo",
           rev.get("90000002", {}).get("decision") == "personas_distintas",
           repr(rev.get("90000002", {}).get("decision")))

        cuerpo = await pg.inner_text("body")
        ok("y la pantalla dice que no queda nada por revisar",
           "No queda ningún nombre por revisar" in cuerpo)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "prueba_nombres_duplicados.png"),
                            full_page=True)
        await nav.close()

    terminar()


if __name__ == "__main__":
    with app_corriendo(BASE) as app:
        asyncio.run(main(app.url))
