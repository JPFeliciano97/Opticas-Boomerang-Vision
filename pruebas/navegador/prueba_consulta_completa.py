"""
La historia guarda lo que pide la norma (fase 33).

  · Admisión: tipo de documento (deducido si no se elige), sexo y estado
    civil, que quedan en la ficha del paciente.
  · Refracción: la agudeza visual, sin valores puestos de antemano.
  · Cierre: el diagnóstico CIE-10 se propone solo con la fórmula y sigue
    a la fórmula mientras no se toque; se puede añadir otro a mano.
  · Quién atendió queda en la historia, sin escribirlo.
  · Dirección Científica cuenta lo anotado (diagnóstico y profesional).
  · El Directorio deja ver y cambiar sexo y estado civil.

La base de prueba trae las columnas nuevas, como la base después de
correr migraciones/fase33_direccion_cientifica.sql.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, entrar, exige_navegador, ok,  # noqa: E402
                   poner_fecha, quieta, terminar)

DOC = "88100001"
COLUMNAS = {"pacientes": ("tipo_documento", "sexo", "estado_civil", "cod_municipio_residencia"),
            "historias_clinicas": ("profesional", "profesional_usuario", "av_sc_od", "av_sc_oi",
                                   "av_od", "av_oi", "av_cerca_od", "av_cerca_oi", "diagnostico",
                                   "valor_consulta"),
            "usuarios_app": ("nombre_profesional", "tarjeta_profesional")}


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for tabla, cols in COLUMNAS.items():
        for c in cols:
            db[tabla][0].setdefault(c, None)
    ruta = pathlib.Path(carpeta) / "fase33.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def escribir(pg, etiqueta, valor):
    campo = pg.locator(f'input[aria-label="{etiqueta}"]').first
    await campo.fill(valor)
    await campo.press("Tab")
    await quieta(pg)


async def elegir(pg, clave, opcion):
    await pg.locator(f".st-key-{clave}").get_by_role("combobox").first.click()
    await pg.wait_for_timeout(400)
    await pg.get_by_role("option", name=re.compile(opcion)).first.click()
    await quieta(pg)


async def chips(pg):
    return [await x.get_attribute("title") for x in await pg.locator(".st-key-dx_sel [data-tag] span[title]").all()]


async def valor(pg, clave, atributo=None):
    """Lo que muestra un desplegable: su valor o, si está vacío, su texto de ayuda."""
    caja = pg.locator(f".st-key-{clave} input").first
    return await caja.get_attribute(atributo) if atributo else await caja.input_value()


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)

        print("== admisión ==")
        await escribir(pg, "Documento *", DOC)
        await escribir(pg, "Nombre Completo *", "PAULA FASE TREINTA")
        await escribir(pg, "Celular *", "3005551234")
        await poner_fecha(pg, "10/03/1985")
        tipo = await valor(pg, "tipo_doc_input", "placeholder")
        ok("sin elegirlo, el tipo de documento se deduce (cédula, por la edad)",
           "CC · Cédula de ciudadanía (deducido)" in tipo, tipo)
        await elegir(pg, "sexo_input", "^Mujer$")
        await elegir(pg, "est_civil_input", "CASADO")
        ok("nueva, el último control empieza vacío", await valor(pg, "ctrl_input") == "")
        await elegir(pg, "ctrl_input", "^2 AÑOS$")
        muni = await valor(pg, "muni_input")
        ok("el municipio viene puesto en Soacha, donde queda la óptica", "SOACHA" in muni and "25754" in muni, muni)

        print("\n== refracción ==")
        await pg.get_by_role("button", name=re.compile("Siguiente: .*Refracción")).click()
        await quieta(pg)
        ok("la agudeza visual empieza vacía, sin un 20/20 que parezca medido",
           all([await pg.locator(f'input[aria-label="{e}"]').first.input_value() == ""
                for e in ("AV sin corrección OD", "AV con corrección OD", "AV de cerca OD")]))
        await escribir(pg, "Esfera OD", "-2.00")
        await escribir(pg, "Cilindro OD", "-1.00")
        await escribir(pg, "Esfera OI", "-1.75")
        await escribir(pg, "D.P. OD (mm)", "31")
        await escribir(pg, "D.P. OI (mm)", "31")
        await escribir(pg, "AV sin corrección OD", "20/200")
        await escribir(pg, "AV sin corrección OI", "20/150")
        await escribir(pg, "AV con corrección OD", "20/20")
        await escribir(pg, "AV con corrección OI", "20/20")

        print("\n== cierre ==")
        await pg.get_by_role("button", name=re.compile("Siguiente: .*Cierre")).click()
        await quieta(pg)
        c = await chips(pg)
        ok("el diagnóstico sale solo de la fórmula: miopía y astigmatismo",
           [x.split(" ·")[0] for x in c] == ["H52.1", "H52.2"], str(c))
        ok("dice quién atiende", "Atiende: Dr. Mateo F." in (await pg.inner_text("body")).replace("**", ""))

        # La fórmula cambia: el diagnóstico la sigue mientras no se toque.
        await pg.get_by_role("tab", name=re.compile("Refracción")).click()
        await quieta(pg)
        await escribir(pg, "Adición", "2.00")
        await pg.get_by_role("tab", name=re.compile("Cierre")).click()
        await quieta(pg)
        c = await chips(pg)
        ok("al poner adición, se suma la presbicia", [x.split(" ·")[0] for x in c] == ["H52.1", "H52.2", "H52.4"],
           str(c))

        await pg.locator(".st-key-dx_sel input").first.click()
        await pg.keyboard.type("H04")
        await pg.wait_for_timeout(400)
        await pg.get_by_role("option", name=re.compile("H04.1")).first.click()
        await pg.keyboard.press("Escape")
        await quieta(pg)
        ok("y se puede añadir uno a mano", any("H04.1" in x for x in await chips(pg)))
        ok("que queda como cambiado a mano", "Cambiado a mano" in await pg.inner_text("body"))

        ok("la consulta empieza en 0 (gratis si compra las gafas)",
           await pg.locator(".st-key-valor_cons_input input").input_value() in ("0", "0.00"))
        caja = pg.locator(".st-key-valor_cons_input input")
        await caja.fill("50000")
        await caja.press("Tab")
        await quieta(pg)
        habeas = pg.locator('[data-testid="stCheckbox"], [data-testid="stToggle"]').filter(has_text="Habeas")
        await habeas.first.locator("label").first.click()
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Guardar Historia Clínica")).click()
        await quieta(pg)
        await quieta(pg)

        h = next((x for x in reversed(app.tabla("historias_clinicas")) if x.get("paciente_documento") == DOC), {})
        ok("la historia guarda quién atendió", h.get("profesional") == "Dr. Mateo F."
           and h.get("profesional_usuario") == "1000000000", str({k: h.get(k) for k in ("profesional", "profesional_usuario")}))
        ok("la agudeza visual", (h.get("av_sc_od"), h.get("av_sc_oi"), h.get("av_od"), h.get("av_oi"))
           == ("20/200", "20/150", "20/20", "20/20") and h.get("av_cerca_od") is None,
           str({k: h.get(k) for k in COLUMNAS["historias_clinicas"]}))
        ok("y el diagnóstico, el principal primero", h.get("diagnostico") == "H52.1, H52.2, H52.4, H04.1",
           str(h.get("diagnostico")))
        ok("y el último control elegido a un toque", h.get("ultimo_control") == "2 AÑOS",
           repr(h.get("ultimo_control")))
        ok("y lo que pagó por la consulta, para el RIPS", h.get("valor_consulta") == 50000, str(h.get("valor_consulta")))
        pac = next((x for x in app.tabla("pacientes") if x.get("documento") == DOC), {})
        ok("la ficha guarda sexo y estado civil, con los códigos del RIPS (F: femenino)", pac.get("sexo") == "F" and pac.get("estado_civil") == "CASADO(A)",
           str({k: pac.get(k) for k in COLUMNAS["pacientes"]}))
        ok("y el tipo de documento deducido no se guarda como si lo hubieran elegido",
           pac.get("tipo_documento") is None)
        ok("sin tocarlo, el municipio queda en Soacha (para el RIPS)",
           pac.get("cod_municipio_residencia") == "25754", str(pac.get("cod_municipio_residencia")))
        ok("el formulario queda limpio para el siguiente",
           await pg.locator('input[aria-label="Documento *"]').first.input_value() == ""
           and await valor(pg, "sexo_input") == "" and "SOACHA" in await valor(pg, "muni_input")
           and await valor(pg, "ctrl_input") == ""
           and await chips(pg) in ([], ["Z01.0 · Examen de ojos y de la visión (sin defecto refractivo)"]))

        print("\n== facturarle ahora ==")
        aviso_f = pg.locator(".st-key-consulta_recien")
        ok("ofrece facturarle sin buscarlo otra vez",
           await aviso_f.count() == 1 and "PAULA FASE TREINTA" in await aviso_f.inner_text())
        await pg.get_by_role("button", name="🛍️ Facturarle ahora").click()
        await quieta(pg)
        await quieta(pg)
        ok("abre Nueva Venta con la paciente ya buscada",
           await pg.locator(".st-key-search_opt input").input_value() == DOC
           and "Paciente Encontrado" in await pg.inner_text("body"))
        await pg.locator('[data-testid="stSidebar"]').get_by_role("button", name=re.compile("Consultorio")).click()
        await quieta(pg)
        ok("y el aviso ya no vuelve", await pg.locator(".st-key-consulta_recien").count() == 0)

        print("\n== editar la historia ==")
        await pg.get_by_role("tab", name=re.compile("Editar Historia")).click()
        await quieta(pg)
        caja = pg.get_by_label("Documento del paciente:")
        await caja.fill(DOC)
        await caja.press("Enter")
        await quieta(pg)
        await pg.locator(".st-key-sel_edit_hist_0 button").click()
        await quieta(pg)
        idc = h.get("id_consulta")
        ok("trae la agudeza visual guardada", await valor(pg, f"eh_av_od_{idc}") == "20/20"
           and await valor(pg, f"eh_av_sc_od_{idc}") == "20/200")
        ok("y el último control, elegido entre las mismas opciones",
           await valor(pg, f"eh_ctrl_{idc}") == "2 AÑOS", await valor(pg, f"eh_ctrl_{idc}"))
        dx_e = [await x.get_attribute("title") for x in
                await pg.locator(f".st-key-eh_dx_{idc} [data-tag] span[title]").all()]
        ok("y el diagnóstico anotado", [x.split(" ·")[0] for x in dx_e] == ["H52.1", "H52.2", "H52.4", "H04.1"],
           str(dx_e))
        ok("y dice quién atendió", "Atendió: Dr. Mateo F." in (await pg.inner_text("body")).replace("**", ""))
        caja = pg.locator(f".st-key-eh_av_od_{idc} input")
        await caja.fill("20/25")
        await caja.press("Tab")
        await pg.get_by_role("button", name=re.compile("Guardar Cambios")).click()
        await quieta(pg)
        await quieta(pg)
        h2 = next((x for x in app.tabla("historias_clinicas") if x.get("id_consulta") == idc), {})
        ok("corrige la agudeza visual sin tocar lo demás", h2.get("av_od") == "20/25"
           and h2.get("av_sc_od") == "20/200" and h2.get("diagnostico") == h.get("diagnostico"),
           str({k: h2.get(k) for k in ("av_od", "av_sc_od", "diagnostico")}))
        cambios = [(c.get("campo"), c.get("antes"), c.get("despues")) for c in app.tabla("historial_cambios")
                   if c.get("tabla") == "historias_clinicas" and str(c.get("registro")) == str(idc)]
        ok("y en el historial queda solo ese cambio de la fase 33, con lo que había antes",
           ("av_od", "20/20", "20/25") in cambios
           and not any(c[0] in COLUMNAS["historias_clinicas"] and c[0] != "av_od" for c in cambios), str(cambios))

        print("\n== dirección científica ==")
        await pg.locator('[data-testid="stSidebar"]').get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        tablas = await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
            .filter(g => g.getBoundingClientRect().height > 10)
            .flatMap(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
                Array.from(f.querySelectorAll('[role="gridcell"]')).map(x => x.getAttribute('aria-label') || x.innerText).join(' ¦ ')))""")
        ok("cuenta el diagnóstico anotado, también el que no sale de la fórmula",
           any(f.startswith("H04.1 ¦ Ojo seco") for f in tablas), str(tablas[:8]))
        ok("y quién atendió", any(f.startswith("Dr. Mateo F. ¦") for f in tablas), str(tablas))
        ok("y el sexo", any(f.startswith("Mujer ¦") for f in tablas))

        print("\n== directorio ==")
        await pg.locator('[data-testid="stSidebar"]').get_by_role("button", name=re.compile("CRM")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Directorio")).click()
        await quieta(pg)
        caja = pg.get_by_label(re.compile("Filtrar por nombre o cédula"))
        await caja.fill(DOC)
        await caja.press("Enter")
        await quieta(pg)
        await pg.locator(".st-key-ficha_a_editar").get_by_role("combobox").first.click()
        await pg.wait_for_timeout(400)
        await pg.get_by_role("option", name=re.compile(DOC)).first.click()
        await quieta(pg)
        ok("la ficha se abre con su sexo y su estado civil",
           await valor(pg, f"ef_sex_{DOC}") == "Mujer" and await valor(pg, f"ef_civ_{DOC}") == "CASADO(A)")
        await elegir(pg, f"ef_tdo_{DOC}", "^CE ·")
        ok("antes de guardar dice qué cambia", "Tipo de documento" in (await pg.inner_text("body")).replace("**", ""))
        await pg.locator(".st-key-ef_guardar button").click()
        await quieta(pg)
        await quieta(pg)
        pac = next((x for x in app.tabla("pacientes") if x.get("documento") == DOC), {})
        ok("y guarda el tipo de documento elegido", pac.get("tipo_documento") == "CE"
           and pac.get("sexo") == "F", str({k: pac.get(k) for k in COLUMNAS["pacientes"]}))

        print("\n== usuarios: quién firma la receta ==")
        await pg.locator('[data-testid="stSidebar"]').get_by_role("button", name=re.compile("Configuración")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Usuarios")).click()
        await quieta(pg)
        await pg.locator(".st-key-usr_editar_1000000000 button").click()
        await quieta(pg)
        await escribir(pg, "Nombre completo (para la receta)", "mateo  felipe feliciano león")
        await escribir(pg, "Tarjeta profesional", "1022396649")
        await pg.locator(".st-key-usr_guardar_1000000000 button").click()
        await quieta(pg)
        u = next((x for x in app.tabla("usuarios_app") if x.get("usuario") == "1000000000"), {})
        ok("guarda el nombre completo y la tarjeta profesional de quien atiende",
           u.get("nombre_profesional") == "MATEO FELIPE FELICIANO LEÓN" and u.get("tarjeta_profesional") == "1022396649",
           str({k: u.get(k) for k in COLUMNAS["usuarios_app"]}))
        ok("sin tocarle el rol ni el acceso", u.get("rol") == "admin" and u.get("activo") is True)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
