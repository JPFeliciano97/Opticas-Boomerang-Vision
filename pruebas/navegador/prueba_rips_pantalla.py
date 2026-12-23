"""
Dirección Científica › RIPS del mes (Resolución 948 de 2026).

  · Sin los códigos de SISPRO no deja descargar, y dice cuáles faltan.
  · Los códigos se guardan en Establecimiento › Códigos del RIPS.
  · La tabla del mes dice qué le falta a cada consulta; lo que falta en
    la ficha (municipio) o lo que pagó se corrige ahí mismo y se guarda.
  · El JSON descargado lleva solo las consultas completas, con la forma
    del Documento Técnico 1, y queda anotado quién lo generó.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()
# Un código de habilitación de mentira (el de verdad lo anota la óptica).
REPS = "257540000001"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["pacientes"][0].update(tipo_documento=None, sexo=None, estado_civil=None,
                              cod_municipio_residencia=None, zona_residencia=None)
    db["pacientes"] += [
        {"documento": "88200001", "nombre_completo": "RIPS COMPLETA", "fecha_nacimiento": "1990-05-05",
         "sexo": "F", "cod_municipio_residencia": "25754", "habeas_data": True, "celular": "3005550011"},
        {"documento": "88200002", "nombre_completo": "RIPS SIN MUNICIPIO", "fecha_nacimiento": "1960-01-01",
         "sexo": "M", "habeas_data": True, "celular": "3005550012"},
    ]
    h = lambda i, doc, hora, dx: {
        "id_consulta": i, "paciente_documento": doc, "fecha": f"{HOY.isoformat()}T{hora}:00-05:00",
        "motivo_consulta": "CONTROL", "rx_final_od": "-1.00", "rx_final_oi": "-1.00", "adicion": "",
        "dp": "31/31", "origen": "ACTUAL", "diagnostico": dx, "profesional": "Dr. Mateo F.",
        "profesional_usuario": "1000000000", "valor_consulta": None}
    db["historias_clinicas"] = [h(9301, "88200001", "09:00", "H52.1, H52.2"),
                                h(9302, "88200002", "10:00", "H52.4")]
    # Una consulta del mes pasado cuyo RIPS no se ha generado.
    pasado = HOY.replace(day=1) - timedelta(days=3)
    db["historias_clinicas"].append(dict(h(9300, "88200002", "09:00", "H52.4"),
                                         fecha=f"{pasado.isoformat()}T09:00:00-05:00"))
    # Y otra de hace dos meses: su RIPS se sigue debiendo aunque ya pasó otro mes.
    antepasado = pasado.replace(day=1) - timedelta(days=3)
    db["historias_clinicas"].append(dict(h(9299, "88200002", "09:00", "H52.4"),
                                         fecha=f"{antepasado.isoformat()}T09:00:00-05:00"))
    db["historias_clinicas"][0].update(av_sc_od=None)
    db["rips_reportados"] = []
    # El REPS anotado en Establecimiento: el RIPS toma de ahí el código de
    # habilitación, y la inscripción vence en 30 días.
    db["configuracion"].append({"clave": "direccion_cientifica", "valor": json.dumps(
        {"codigo_reps": REPS, "reps_vence": (HOY + timedelta(days=30)).isoformat()})})
    ruta = pathlib.Path(carpeta) / "rips.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


MESES_ES = ("Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
            "Septiembre", "Octubre", "Noviembre", "Diciembre")


async def texto(pg):
    return (await pg.inner_text('[data-testid="stMain"]')).replace("**", "")


async def tabla_visible(pg):
    return await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
        .filter(g => g.getBoundingClientRect().height > 10)
        .flatMap(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
            Array.from(f.querySelectorAll('[role="gridcell"]')).map(x => x.getAttribute('aria-label') || x.innerText).join(' ¦ ')))""")


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1600}, accept_downloads=True)
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator('[data-testid="stSidebar"]').get_by_role(
            "button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Reportes")).click()
        await quieta(pg)
        t = await texto(pg)
        ok("sin los códigos guardados no hay archivo, y lo dice", "Faltan" in t and "códigos" in t
           and await pg.locator(".st-key-dc_desc_rips").count() == 0)
        filas = await tabla_visible(pg)
        sin_mun = next((f for f in filas if "RIPS SIN MUNICIPIO" in f), "")
        ok("la tabla dice qué le falta a cada consulta", "sin municipio de residencia" in sin_mun, sin_mun)
        ok("y la completa está lista", any("RIPS COMPLETA" in f and f.endswith("✅") for f in filas), str(filas))

        print("== los códigos ==")
        await pg.get_by_role("tab", name=re.compile("Establecimiento")).click()
        await quieta(pg)
        ok("el NIT ya viene puesto (el de la factura, sin dígito de verificación)",
           await pg.locator(".st-key-rips_cod_nit input").input_value() == "1022396649")
        ok("la cédula del optómetra que atiende viene puesta: la del Dr. Mateo",
           await pg.locator(".st-key-rips_cod_doc_profesional input").input_value() == "1022396649")
        ok("el código de habilitación sale del REPS anotado",
           await pg.locator(".st-key-rips_cod_cod_prestador input").input_value() == REPS)
        ok("y lo demás viene sugerido de las tablas de SISPRO",
           (await pg.locator(".st-key-rips_cod_tipo_usuario input").input_value()).startswith("12 · Particular")
           and (await pg.locator(".st-key-rips_cod_cod_servicio input").input_value()).startswith("337 · OPTOMETRIA")
           and (await pg.locator(".st-key-rips_cod_zona_urbana input").input_value()).startswith("02 · Urbano"))
        await pg.locator(".st-key-rips_cod_cod_prestador input").fill("2575400000")
        await pg.get_by_role("button", name=re.compile("Guardar códigos")).click()
        await quieta(pg)
        ok("un código de habilitación de 10 dígitos no se guarda", "12 dígitos" in await texto(pg)
           and not any(f.get("clave") == "rips" for f in app.tabla("configuracion")))
        await pg.locator(".st-key-rips_cod_cod_prestador input").fill(REPS)
        await pg.get_by_role("button", name=re.compile("Guardar códigos")).click()
        await quieta(pg)
        cfg = next((json.loads(f["valor"]) for f in app.tabla("configuracion") if f.get("clave") == "rips"), {})
        ok("se guardan en la configuración", cfg.get("cups_primera_vez") == "890207" and cfg.get("nit") == "1022396649"
           and cfg.get("tipo_usuario") == "12" and cfg.get("cod_prestador") == REPS, str(cfg))

        print("\n== corregir en la tabla ==")
        await pg.get_by_role("tab", name=re.compile("Reportes")).click()
        await quieta(pg)
        # La tabla se dibuja en un lienzo: se hace clic en la primera celda
        # de la fila y se llega a «Valor pagado» con las flechas, como una
        # persona. Fila 2 = la consulta sin municipio (va después).
        lienzo = pg.locator(f".st-key-rips_editor_{HOY.strftime('%Y-%m')} canvas").first
        boton = pg.locator(".st-key-rips_guardar button")
        await quieta(pg)
        await lienzo.wait_for(state="visible", timeout=30000)
        # Con varias pruebas a la vez, la tabla puede tardar en aceptar el
        # teclado: si la edición no llegó, se repite una vez, más despacio.
        for pausa in (500, 1500, 3000):
            await lienzo.scroll_into_view_if_needed()
            await pg.wait_for_timeout(pausa)
            caja = await lienzo.bounding_box()
            # Tras cambiar de pestaña, el primer clic solo le da el foco a la
            # tabla; el segundo elige la celda.
            for _ in range(2):
                await pg.mouse.click(caja["x"] + 40, caja["y"] + 35 + 35 + 17)
                await pg.wait_for_timeout(pausa)
            for _ in range(6):
                await pg.keyboard.press("ArrowRight")
            await pg.wait_for_timeout(300)
            # Enter abre el editor de la celda (un campo de verdad, fuera del
            # lienzo): se espera a que aparezca y se escribe en él. Teclear
            # directo sobre el lienzo fallaba con la máquina cargada: las
            # teclas llegaban antes de que la tabla tuviera el foco.
            await pg.keyboard.press("Enter")
            editor = pg.locator("#portal input, #portal textarea, .gdg-input").first
            try:
                await editor.wait_for(state="visible", timeout=5000)
                await editor.fill("50000")
            except Exception:
                print("  (el editor de la celda no se abrió; se escribe sobre la tabla)")
                await pg.keyboard.type("50000", delay=60)
            await pg.wait_for_timeout(pausa)
            await pg.keyboard.press("Enter")
            await quieta(pg)
            if await boton.count():
                break
        ok("al cambiar algo aparece «Guardar lo corregido»", await boton.count() == 1)
        if await boton.count():
            await boton.click()
            await quieta(pg)
        h2 = next(h for h in app.tabla("historias_clinicas") if h.get("id_consulta") == 9302)
        ok("lo que pagó queda en la historia", h2.get("valor_consulta") == 50000, str(h2.get("valor_consulta")))
        ok("con su rastro en el historial", any(c.get("tabla") == "historias_clinicas" and c.get("campo") == "valor_consulta"
                                                and str(c.get("registro")) == "9302" for c in app.tabla("historial_cambios")))

        print("\n== el archivo ==")
        cifras = await pg.locator('.st-key-cifras_rips [data-testid="stMetricValue"]').all_inner_texts()
        ok("2 consultas, 1 lista y 1 pendiente (sin municipio)", cifras == ["2", "1", "1"], str(cifras))
        async with pg.expect_download(timeout=60000) as espera:
            await pg.locator(".st-key-dc_desc_rips button").click()
        descarga = await espera.value
        rips = json.loads(pathlib.Path(await descarga.path()).read_text(encoding="utf-8"))
        ok("el nombre del archivo lleva el NIT y el mes",
           descarga.suggested_filename == f"RIPS_1022396649_{HOY.strftime('%Y-%m')}.json", descarga.suggested_filename)
        ok("sin factura y del obligado", rips["numFactura"] is None and rips["numDocumentoIdObligado"] == "1022396649")
        ok("solo la consulta completa", len(rips["usuarios"]) == 1
           and rips["usuarios"][0]["numDocumentoIdentificacion"] == "88200001")
        u = rips["usuarios"][0]
        c = u["servicios"]["consultas"][0]
        ok("con los códigos de la configuración", u["tipoUsuario"] == "12" and c["codPrestador"] == REPS
           and c["codServicio"] == 337 and c["finalidadTecnologiaSalud"] == "15"
           and c["causaMotivoAtencion"] == "38" and c["tipoDiagnosticoPrincipal"] == "02"
           and u["codZonaTerritorialResidencia"] == "02" and u["incapacidad"] == "NO")
        # En la historia dice otra cédula: en el RIPS va siempre el Dr. Mateo.
        ok("primera vez, diagnóstico sin punto, el Dr. Mateo y lo que pagó (0)",
           c["codConsulta"] == "890207" and c["codDiagnosticoPrincipal"] == "H521"
           and c["codDiagnosticoRelacionado1"] == "H522" and c["numDocumentoIdentificacion"] == "1022396649"
           and c["vrServicio"] == 0, json.dumps(c)[:300])
        ok("la fecha con la hora de Colombia", c["fechaInicioAtencion"] == f"{HOY.isoformat()} 09:00")
        await quieta(pg)
        rr = app.tabla("rips_reportados")
        ok("queda anotado quién lo generó", len(rr) == 1 and rr[0].get("periodo") == HOY.strftime("%Y-%m")
           and rr[0].get("consultas") == 1 and rr[0].get("generado_por") == "Dr. Mateo F.", str(rr))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        print("\n== el CUV ==")
        await pg.get_by_text(re.compile("RIPS generados")).first.click()
        await quieta(pg)
        await pg.locator(".st-key-rips_cuv_txt input").fill("CUV-PRUEBA-0001")
        await pg.locator(".st-key-rips_cuv_txt input").press("Tab")
        await quieta(pg)
        await pg.locator(".st-key-rips_cuv_guardar button").click()
        await quieta(pg)
        rr = app.tabla("rips_reportados")
        ok("el CUV que da el MUV queda anotado en el RIPS del mes", rr and rr[-1].get("cuv") == "CUV-PRUEBA-0001", str(rr))

        await pg.get_by_role("tab", name=re.compile("Tablero")).click()
        await quieta(pg)
        t = await texto(pg)
        ok("el Tablero avisa que la inscripción en el REPS vence pronto", "La inscripción en el REPS vence el" in t)
        pasado = (HOY.replace(day=1) - timedelta(days=3)).strftime("%Y-%m")
        ok("y que falta el RIPS del mes pasado", "Falta generar el RIPS de" in t, t[t.find("pendiente"):][:400])
        antepasado = (HOY.replace(day=1) - timedelta(days=3)).replace(day=1) - timedelta(days=3)
        ok("y el de hace dos meses también: los dos, con sus nombres",
           "Falta generar el RIPS de 2 meses" in t
           and MESES_ES[antepasado.month - 1] in t and MESES_ES[(HOY.replace(day=1) - timedelta(days=3)).month - 1] in t,
           t[t.find("Falta generar"):][:300])
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
