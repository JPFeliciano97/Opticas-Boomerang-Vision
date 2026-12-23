"""
Dirección Científica › los registros a mano (fase 35), y el «¿Lista para
la visita?» del Tablero, que cuenta los puntos en orden.

  · Tecnovigilancia: con el número de factura se llenan solos el
    paciente, el laboratorio, el registro sanitario y el lote; uno serio
    avisa del plazo de 72 horas, en su pestaña y en el Tablero; marcarlo
    reportado quita el aviso.
  · Quejas: con la factura se llenan el paciente y el celular; avisa
    cuándo vence; para cerrarla hay que decir qué se respondió.
  · Equipos: se agregan, se les registra la calibración y avisan cuando
    se acerca la siguiente.
  · Los equipos que toda óptica debe tener (Res. 4396 de 2008): avisa
    cuáles faltan y se anotan de un clic; se editan y se dan de baja.
  · Limpieza y desinfección, y control de plagas: se registran y el
    Tablero avisa cuando no hay registro.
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
    for t in ("tecnovigilancia", "quejas", "equipos", "mantenimientos_equipo", "capacitaciones",
              "saneamiento"):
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
        t = await texto(pg)
        ok("sin nada registrado, el Tablero pide los equipos de una óptica, la limpieza y las plagas",
           "Faltan 8 de los 8 equipos que toda óptica debe tener" in t
           and "No hay ninguna limpieza y desinfección registrada" in t
           and "No hay ninguna fumigación registrada" in t, t[:1500])
        visita = pg.locator(".st-key-visita_dc")
        m_v = re.search(r"(\d+) de 11 en orden", await visita.inner_text())
        ok("¿lista para la visita?: once puntos, y con nada registrado faltan la mayoría",
           bool(m_v) and int(m_v.group(1)) <= 5, await visita.inner_text())
        n_antes = int(m_v.group(1)) if m_v else 0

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

        print("\n== los equipos que toda óptica debe tener ==")
        ok("con el lensómetro, faltan siete", "Faltan 7 de los 8 equipos" in await texto(pg))
        await pg.locator(".st-key-eq_minimos").get_by_role("button", name=re.compile("Anotarlos")).click()
        await quieta(pg)
        eqs = app.tabla("equipos")
        ok("«Anotarlos» los agrega de una vez", len(eqs) == 8
           and {"ESFERÓMETRO", "UVEÓMETRO", "LÁMPARA DE LUZ ULTRAVIOLETA"} <= {e["nombre"] for e in eqs}, str(eqs))
        ok("y ya no falta ninguno", "Están los 8 equipos" in await texto(pg))
        esf = next(e for e in eqs if e["nombre"] == "ESFERÓMETRO")["id"]
        caja = pg.locator(f".st-key-eq_item_{esf}")
        await caja.get_by_role("button", name=re.compile("Editar")).click()
        await pg.wait_for_timeout(400)
        await escribir(pg, f"eqe_marca_{esf}", "essilor")
        if not await pg.locator(f".st-key-eqe_guardar_{esf} button").is_visible():
            await caja.get_by_role("button", name=re.compile("Editar")).click()
            await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-eqe_guardar_{esf} button").click()
        await quieta(pg)
        e_esf = next(e for e in app.tabla("equipos") if e["id"] == esf)
        ok("se edita la marca, con su rastro", e_esf.get("marca") == "ESSILOR" and any(
            h.get("tabla") == "equipos" and h.get("campo") == "marca" for h in app.tabla("historial_cambios")),
           str(e_esf))
        uve = next(e for e in eqs if e["nombre"] == "UVEÓMETRO")["id"]
        caja = pg.locator(f".st-key-eq_item_{uve}")
        await caja.get_by_role("button", name=re.compile("Editar")).click()
        await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-eqe_baja_{uve} button").click()
        await quieta(pg)
        ok("uno dañado se da de baja: sale de la lista y vuelve a faltar",
           next(e for e in app.tabla("equipos") if e["id"] == uve).get("activo") is False
           and "Faltan 1 de los 8 equipos" in await texto(pg) and "uveómetro" in await texto(pg))

        print("\n== limpieza y control de plagas ==")
        await pg.get_by_role("radio", name=re.compile("Limpieza y plagas")).click()
        await quieta(pg)
        await escribir(pg, "san_productos", "alcohol al 70 %")
        await pg.locator(".st-key-san_guardar button").click()
        await quieta(pg)
        san = app.tabla("saneamiento")
        ok("la limpieza se registra con todas las áreas y quién la hizo", len(san) == 1
           and san[0].get("tipo") == "LIMPIEZA Y DESINFECCIÓN" and "CONSULTORIO" in str(san[0].get("areas"))
           and san[0].get("productos") == "ALCOHOL AL 70 %" and san[0].get("realizado_por") == "Dr. Mateo F."
           and san[0].get("fecha") == HOY.isoformat(), str(san))
        ok("los productos quedan puestos para la próxima",
           await valor(pg, "san_productos") == "ALCOHOL AL 70 %")
        ok("la fumigación la hace el centro comercial: ya viene puesto",
           await valor(pg, "pla_empresa") == "ADMINISTRACIÓN C.C. UNISUR")
        await escribir(pg, "pla_empresa", "")
        await pg.locator(".st-key-pla_guardar button").click()
        await quieta(pg)
        ok("sin decir quién la hizo, no se guarda",
           "Escribe quién hizo la fumigación" in await texto(pg) and len(app.tabla("saneamiento")) == 1)
        await escribir(pg, "pla_empresa", "fumigax")
        await escribir(pg, "pla_cert", "c-2026-118")
        await pg.locator(".st-key-pla_guardar button").click()
        await quieta(pg)
        pla = [r for r in app.tabla("saneamiento") if r.get("tipo") == "CONTROL DE PLAGAS"]
        ok("y se registra con su certificado", len(pla) == 1 and pla[0].get("realizado_por") == "FUMIGAX"
           and pla[0].get("certificado") == "C-2026-118", str(pla))
        t = await texto(pg)
        ok("y dice cuándo fue la última vez de cada uno",
           f"La última: {HOY:%d/%m/%Y}" in t
           and f"La última fumigación del centro comercial: {HOY:%d/%m/%Y}" in t, t[-800:])
        ok("y la próxima vez viene puesto quien la hizo", await valor(pg, "pla_empresa") == "FUMIGAX")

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
        ok("y del equipo dado de baja que falta", "Faltan 1 de los 8 equipos" in t)
        ok("ya no pide la limpieza ni las plagas", "limpieza" not in t.lower() and "plagas" not in t, t)
        ok("la queja cerrada ya no está", "Garantía" not in t)
        visita = pg.locator(".st-key-visita_dc")
        await visita.get_by_text(re.compile("Lista para la visita")).first.click()
        await quieta(pg)
        tv = await visita.inner_text()
        m_v = re.search(r"(\d+) de 11 en orden", tv)
        # +3 (limpieza, plagas, capacitación) y −1 (el evento serio por reportar).
        ok("con la limpieza, las plagas y la capacitación registradas, hay más puntos en orden",
           bool(m_v) and int(m_v.group(1)) == n_antes + 2, f"antes {n_antes} · " + tv[:900])
        ok("cada punto dice cómo está: la limpieza al día, el evento serio por reportar en plazo",
           "✅ Limpieza y desinfección" in tv and "✅ Capacitación del personal" in tv
           and "⚠️ Tecnovigilancia · 1 por reportar al INVIMA (aún en plazo)" in tv
           and "→ ⚠️ Tecnovigilancia" in tv, tv[:1500])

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
           all(h in libro.sheetnames for h in ("Tecnovigilancia", "Quejas", "Equipos", "Capacitaciones",
                                               "Limpieza y plagas")),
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
