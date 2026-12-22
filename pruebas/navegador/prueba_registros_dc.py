"""
Dirección Científica › los registros a mano (fase 35).

  · Tecnovigilancia: con el número de factura se llenan solos el
    paciente, el laboratorio, el registro sanitario y el lote; uno serio
    avisa del plazo de 72 horas, en su pestaña y en el Tablero; marcarlo
    reportado quita el aviso.
  · Quejas: con la factura se llenan el paciente y el celular; avisa
    cuándo vence; para cerrarla hay que decir qué se respondió.
  · Equipos: se agregan, se les registra la calibración y avisan cuando
    se acerca la siguiente.
  · Capacitación: se registra con sus asistentes.
  · Todo va en el informe del mes.
"""
import asyncio
import io
import json
import pathlib
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import openpyxl
from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()
FAC = "F2702"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] == FAC:
            v.update(laboratorio="FALCON", estado_lab="Entregado")
    for t in ("tecnovigilancia", "quejas", "equipos", "mantenimientos_equipo", "capacitaciones"):
        db[t] = []
    db["control_calidad"] = [{"id": 1, "numero_factura": FAC, "laboratorio": "FALCON",
                              "registro_sanitario": "INVIMA 2019DM-0012345", "lote": "L-77",
                              "resultado": "CUMPLE", "verificado_por": "Dr. Mateo F.",
                              "fecha": f"{HOY.isoformat()}T09:00:00-05:00"}]
    ruta = pathlib.Path(carpeta) / "registros.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def texto(pg):
    return (await pg.inner_text('[data-testid="stMain"]')).replace("**", "")


async def escribir(pg, clave, valor, area=False):
    caja = pg.locator(f".st-key-{clave} {'textarea' if area else 'input'}").first
    await caja.fill(valor)
    await caja.press("Tab")
    await quieta(pg)


async def elegir(pg, clave, opcion):
    await pg.locator(f".st-key-{clave}").get_by_role("combobox").first.click()
    await pg.wait_for_timeout(400)
    await pg.get_by_role("option", name=re.compile(opcion)).first.click()
    await quieta(pg)


async def valor(pg, clave):
    return await pg.locator(f".st-key-{clave} input").first.input_value()


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1500}, accept_downloads=True)
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator('[data-testid="stSidebar"]').get_by_role(
            "button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        ok("sin nada registrado, el Tablero dice que no hay pendientes", "Sin pendientes" in await texto(pg))

        print("== tecnovigilancia ==")
        await pg.get_by_role("tab", name=re.compile("Tecnovigilancia")).click()
        await quieta(pg)
        await escribir(pg, "tv_factura", FAC.lower())
        ok("la factura llena paciente, laboratorio, registro sanitario y lote",
           await valor(pg, "tv_laboratorio") == "FALCON"
           and await valor(pg, "tv_registro_sanitario") == "INVIMA 2019DM-0012345"
           and await valor(pg, "tv_lote") == "L-77" and await valor(pg, "tv_paciente_documento") != "",
           str([await valor(pg, k) for k in ("tv_paciente_documento", "tv_paciente_nombre", "tv_laboratorio")]))
        await pg.locator(".st-key-tv_guardar button").click()
        await quieta(pg)
        ok("sin clasificar no se guarda", "Elige si fue evento" in await texto(pg)
           and not app.tabla("tecnovigilancia"))
        await elegir(pg, "tv_clasificacion", "^EVENTO ADVERSO SERIO")
        await escribir(pg, "tv_descripcion", "ardor y enrojecimiento con el lente", area=True)
        await pg.locator(".st-key-tv_guardar button").click()
        await quieta(pg)
        ev = app.tabla("tecnovigilancia")
        ok("se guarda con todo lo de la factura", len(ev) == 1 and ev[0].get("lote") == "L-77"
           and ev[0].get("numero_factura") == FAC and ev[0].get("registrado_por") == "Dr. Mateo F."
           and ev[0].get("descripcion") == "ARDOR Y ENROJECIMIENTO CON EL LENTE", str(ev))
        plazo = (HOY + timedelta(days=3)).strftime("%d/%m/%Y")
        ok("avisa del plazo de 72 horas", f"a más tardar el {plazo}" in await texto(pg))
        ok("y el formulario queda vacío", await valor(pg, "tv_factura") == "")

        print("\n== quejas ==")
        await pg.get_by_role("tab", name=re.compile("Quejas")).click()
        await quieta(pg)
        await escribir(pg, "qj_factura", FAC)
        ok("la factura llena el paciente y el celular",
           await valor(pg, "qj_paciente_nombre") != "" and await valor(pg, "qj_celular") != "")
        await elegir(pg, "qj_tipo", "GARANTÍA")
        await escribir(pg, "qj_descripcion", "la montura se partió en la bisagra", area=True)
        await pg.locator(".st-key-qj_guardar button").click()
        await quieta(pg)
        qs = app.tabla("quejas")
        ok("se guarda abierta", len(qs) == 1 and qs[0].get("estado", "ABIERTA") == "ABIERTA"
           and qs[0].get("tipo") == "GARANTÍA", str(qs))
        ok("dice hasta cuándo hay que responder", "Responder a más tardar el" in await texto(pg))
        idq = qs[0]["id"]
        await pg.locator(f".st-key-qc_{idq} button").click()
        await quieta(pg)
        ok("sin decir qué se respondió no se cierra", "escribe qué se le respondió" in await texto(pg)
           and app.tabla("quejas")[0].get("estado", "ABIERTA") == "ABIERTA")
        await escribir(pg, f"qr_{idq}", "se cambió la bisagra sin costo", area=True)
        await pg.locator(f".st-key-qc_{idq} button").click()
        await quieta(pg)
        q = app.tabla("quejas")[0]
        ok("con la respuesta, se cierra", q.get("estado") == "CERRADA" and q.get("respuesta")
           == "SE CAMBIÓ LA BISAGRA SIN COSTO" and q.get("fecha_cierre") == HOY.isoformat(), str(q))

        print("\n== equipos y capacitación ==")
        await pg.get_by_role("tab", name=re.compile("Establecimiento")).click()
        await quieta(pg)
        await pg.get_by_role("radio", name=re.compile("Equipos")).click()
        await quieta(pg)
        await elegir(pg, "eq_nombre", "LENSÓMETRO")
        await escribir(pg, "eq_marca", "topcon")
        await pg.locator(".st-key-eq_guardar button").click()
        await quieta(pg)
        eqs = app.tabla("equipos")
        ok("se agrega el equipo", len(eqs) == 1 and eqs[0].get("nombre") == "LENSÓMETRO"
           and eqs[0].get("marca") == "TOPCON" and eqs[0].get("periodicidad_meses") == 12, str(eqs))
        ok("sin calibraciones, lo dice", "Sin calibraciones ni mantenimientos" in await texto(pg))
        ide = eqs[0]["id"]
        await pg.get_by_role("button", name=re.compile("Registrar calibración")).first.click()
        await pg.wait_for_timeout(400)
        # Una calibración de hace 11 meses y medio: la siguiente, en unos 15 días.
        hace = (HOY - timedelta(days=350))
        trozos = pg.locator(f".st-key-eqm_fecha_{ide} [role='spinbutton']")
        await trozos.nth(0).click()
        for t in (hace.strftime("%d"), hace.strftime("%m"), hace.strftime("%Y")):
            await pg.keyboard.type(t, delay=80)
        # Con Tab y no con Escape: Escape cierra la ventanita antes de que
        # la fecha quede puesta.
        await pg.wait_for_timeout(800)
        await pg.keyboard.press("Tab")
        await quieta(pg)
        if not await pg.locator(f".st-key-eqm_guardar_{ide} button").is_visible():
            await pg.get_by_role("button", name=re.compile("Registrar calibración")).first.click()
            await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-eqm_guardar_{ide} button").click()
        await quieta(pg)
        mts = app.tabla("mantenimientos_equipo")
        ok("se registra la calibración", len(mts) == 1 and mts[0].get("tipo") == "CALIBRACIÓN"
           and mts[0].get("fecha") == hace.isoformat(), str(mts))
        ok("y avisa que la siguiente está por vencer", "Por vencer" in await texto(pg))

        await pg.get_by_role("radio", name=re.compile("Capacitación")).click()
        await quieta(pg)
        await escribir(pg, "cap_tema", "tecnovigilancia")
        await pg.locator(".st-key-cap_guardar button").click()
        await quieta(pg)
        ok("sin asistentes no se guarda", "asistieron" in await texto(pg) and not app.tabla("capacitaciones"))
        await pg.locator(".st-key-cap_asistentes input").first.click()
        await pg.keyboard.type("Rosa")
        await pg.wait_for_timeout(400)
        await pg.keyboard.press("Enter")
        await pg.keyboard.press("Escape")
        await quieta(pg)
        await pg.locator(".st-key-cap_guardar button").click()
        await quieta(pg)
        caps = app.tabla("capacitaciones")
        ok("se guarda con sus asistentes", len(caps) == 1 and caps[0].get("tema") == "TECNOVIGILANCIA"
           and "ROSA" in str(caps[0].get("asistentes")).upper(), str(caps))

        print("\n== el Tablero y el informe ==")
        await pg.get_by_role("tab", name=re.compile("Tablero")).click()
        await quieta(pg)
        t = await pg.locator(".st-key-pendientes_dc").inner_text() if await pg.locator(".st-key-pendientes_dc").count() else ""
        ok("el Tablero avisa del evento serio sin reportar", "Tecnovigilancia" in t and "INVIMA" in t, t[:300])
        ok("y del equipo por calibrar", "LENSÓMETRO" in t)
        ok("la queja cerrada ya no está", "Garantía" not in t)

        await pg.get_by_role("tab", name=re.compile("Tecnovigilancia")).click()
        await quieta(pg)
        ide_ev = app.tabla("tecnovigilancia")[0]["id"]
        await pg.locator(f".st-key-tv_ev_{ide_ev}").get_by_role("button", name=re.compile("Actualizar")).click()
        await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-tva_rep_{ide_ev} label").first.click()
        await quieta(pg)
        if not await pg.locator(f".st-key-tva_guardar_{ide_ev} button").is_visible():
            await pg.locator(f".st-key-tv_ev_{ide_ev}").get_by_role("button", name=re.compile("Actualizar")).click()
            await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-tva_guardar_{ide_ev} button").click()
        await quieta(pg)
        ev = app.tabla("tecnovigilancia")[0]
        ok("marcarlo reportado lo guarda con su fecha", ev.get("reportado_invima") is True
           and ev.get("fecha_reporte") == HOY.isoformat(), str(ev))
        ok("y con su rastro en el historial", any(h.get("tabla") == "tecnovigilancia" and h.get("campo") == "reportado_invima"
                                                  for h in app.tabla("historial_cambios")))
        ok("ya no avisa del plazo", "Reportado al INVIMA" in await texto(pg))

        await pg.get_by_role("tab", name=re.compile("Reportes")).click()
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("button", name=re.compile("Descargar informe del mes")).click()
        libro = openpyxl.load_workbook(io.BytesIO(pathlib.Path(await (await espera.value).path()).read_bytes()))
        ok("el informe trae los cuatro registros",
           all(h in libro.sheetnames for h in ("Tecnovigilancia", "Quejas", "Equipos", "Capacitaciones")),
           str(libro.sheetnames))
        fila_eq = [c.value for c in libro["Equipos"][2]]
        ok("con el estado de cada equipo", "LENSÓMETRO" in fila_eq and "por vencer" in fila_eq, str(fila_eq))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
