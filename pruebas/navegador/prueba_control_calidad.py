"""
El formato de control de calidad se llena solo; lo único que se escribe
es el lote.

  · El registro sanitario se anota una vez por laboratorio, en
    Configuración › Laboratorios, junto con su fabricante (con su
    domicilio) y los nombres comerciales más usados de sus lentes.
  · En la ventana del control, el fabricante del laboratorio ya viene
    puesto y sus nombres comerciales salen para escoger.
  · En Control de Trabajos, cada tarjeta dice en una fila el laboratorio,
    el N° de orden y cómo va el control de calidad; el control se llena
    en su propia ventana: nombre comercial, fabricante, material, lote y
    lensometría. «Cumple» pide el lote, no deja si la lensometría se sale
    de la tolerancia, y guarda el registro sanitario, quién y cuándo.
  · El formato en PDF trae la fórmula, el lente, el laboratorio, la orden,
    el registro sanitario, el lote, el paciente y el resultado.
  · «No cumple» pide qué no cumple y devuelve el trabajo al laboratorio.
  · Sin el control aprobado no se entrega (Res. 4396 de 2008, 10.1 f):
    ni con el botón, ni con el estado a mano; aprobado, sí.
  · Un trabajo en el laboratorio o recibido sin decir de cuál no se
    escapa del control: el botón dice que falta el laboratorio, no se
    entrega, no se deja guardar así a mano y Dirección Científica lo avisa.
  · Arriba se avisa de los lentes en la óptica que esperan su control,
    con un botón para ver solo esos; Dirección Científica lo tiene en sus
    pendientes. Al aprobarlo (o devolverlo) sale de la cuenta.
  · Dirección Científica cuenta entregadas con control y devueltas, y da
    los formatos del mes en un PDF.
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
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from nucleo.calidad import esperan_control  # noqa: E402
from comun import (DATOS, app_corriendo, carpeta_salida, entrar, exige_navegador,  # noqa: E402
                   ok, quieta, terminar, texto_de_pdf)

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()
BUENO, MALO = "F2702", "F2706"
SIN_LAB = "F2710"   # en la base de prueba: «Recibido en Óptica» sin laboratorio
REGISTRO = "INVIMA 2019DM-0012345"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for l in db["laboratorios"]:
        l.update(registro_sanitario=None, fabricante=None, nombres_comerciales=[])
    for v in db["ventas_facturacion"]:
        if v["numero_factura"] in (BUENO, MALO):
            v.update(laboratorio="FALCON", numero_orden_lab="ORD-" + v["numero_factura"],
                     estado_lab="Recibido en Óptica", rx_final_od="-2.00 -1.00 x 10°",
                     rx_final_oi="-1.75", adicion="+2.00", dp="31/32", altura_focal="18 MM",
                     fecha_venta=f"{HOY.isoformat()}T09:00:00-05:00",
                     descripcion="PROGRESIVO DIGITAL ANTIRREFLEJO + MONTURA REF. DZM110")
    db["control_calidad"] = []
    ruta = pathlib.Path(carpeta) / "calidad.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def cerrar_ventana(pg):
    """Cierra la ventana (st.dialog) con su «×», como se haría a mano."""
    if await pg.get_by_role("dialog").count():
        await pg.get_by_role("dialog").get_by_role("button", name=re.compile("Close|Cerrar")).first.click()
        await quieta(pg)


async def texto(pg):
    return (await pg.inner_text('[data-testid="stMain"]')).replace("**", "")


async def buscar(pg, num):
    caja = pg.get_by_label(re.compile("Buscar por N° Factura"))
    await caja.fill(num)
    await caja.press("Enter")
    await quieta(pg)


def esperados(app):
    """Los lentes que esperan su control, con la misma regla de la app."""
    from nucleo.calidad import ultimo_por_factura
    ventas = [v for v in app.tabla("ventas_facturacion") if v.get("estado") != "ANULADA"
              and not str(v["numero_factura"]).startswith("MEN-")]
    return esperan_control(ventas, ultimo_por_factura(app.tabla("control_calidad")))


AVISO = re.compile(r"🔍\s*(\d+) lentes? en la óptica esperan? su control de calidad")


async def main(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400}, accept_downloads=True)
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        lateral = pg.locator('[data-testid="stSidebar"]')

        print("== el registro sanitario, una vez por laboratorio ==")
        await lateral.get_by_role("button", name=re.compile("Configuración")).click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Laboratorios")).click()
        await quieta(pg)
        ok("dice qué laboratorio no tiene registro sanitario", "Sin registro sanitario" in await texto(pg))
        falcon = next(l for l in app.tabla("laboratorios") if l["nombre"] == "FALCON")["id"]
        tarjeta = pg.locator(f".st-key-tarjeta_lab_{falcon}")
        await tarjeta.get_by_role("button", name=re.compile("Lentes y registro")).click()
        await pg.wait_for_timeout(400)
        caja = pg.locator(f".st-key-rs_lab_{falcon} input")
        await caja.fill(REGISTRO.lower())
        await caja.press("Tab")
        await quieta(pg)
        # Su fabricante (uno a uno), el domicilio y los nombres comerciales.
        await pg.locator(f".st-key-fab_lab_{falcon}").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="ESSILOR", exact=True).click()
        await quieta(pg)
        dom = pg.locator(f".st-key-dom_lab_{falcon}_ESSILOR input")
        await dom.fill("Calle Falsa 123, Bogotá")
        await dom.press("Tab")
        await quieta(pg)
        for nombre in ("varilux comfort max", "crizal sapphire"):
            caja_nc = pg.locator(f".st-key-nc_lab_{falcon} input")
            await caja_nc.fill(nombre)
            await caja_nc.press("Enter")
            await quieta(pg)
        await pg.locator(f".st-key-btn_rs_{falcon} button").click()
        await quieta(pg)
        lab = next(l for l in app.tabla("laboratorios") if l["nombre"] == "FALCON")
        ok("queda guardado en el laboratorio", lab.get("registro_sanitario") == REGISTRO,
           str(lab.get("registro_sanitario")))
        ok("con su fabricante y sus nombres comerciales", lab.get("fabricante") == "ESSILOR"
           and lab.get("nombres_comerciales") == ["VARILUX COMFORT MAX", "CRIZAL SAPPHIRE"], str(lab))
        conf = next((c for c in app.tabla("configuracion") if c.get("clave") == "fabricantes_lentes"), {})
        ok("y el domicilio del fabricante, una vez para todos sus laboratorios",
           json.loads(conf.get("valor") or "{}").get("ESSILOR") == "Calle Falsa 123, Bogotá", str(conf))
        ok("la tarjeta lo dice", "Fabricante: ESSILOR" in await tarjeta.inner_text()
           and "VARILUX COMFORT MAX" in await tarjeta.inner_text(), await tarjeta.inner_text())
        ok("con rastro en el historial", any(
            h.get("registro") == "FALCON" and h.get("campo") == "nombres_comerciales"
            and h.get("despues") == "VARILUX COMFORT MAX, CRIZAL SAPPHIRE" for h in app.tabla("historial_cambios")))

        print("\n== los lentes que esperan su control ==")
        esperan = esperados(app)
        await lateral.get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        t = await texto(pg)
        ok(f"Dirección Científica lo tiene en sus pendientes ({len(esperan)})",
           f"{len(esperan)} lentes en la óptica esperan el control de calidad" in t
           and f"#{BUENO}" in t and f"#{MALO}" in t, t[:900])
        _linea_sl = next((l for l in t.splitlines() if "sin decir de qué laboratorio" in l), "")
        ok("y los trabajos en el laboratorio o recibidos sin decir de cuál", f"#{SIN_LAB}" in _linea_sl,
           _linea_sl or t[t.find("pendiente"):][:1500])
        await lateral.get_by_role("button", name=re.compile("Control de Trabajos")).click()
        await quieta(pg)
        t = await texto(pg)
        m = AVISO.search(t)
        ok(f"Control de Trabajos avisa cuántos esperan ({len(esperan)}) y cuáles",
           bool(m) and int(m.group(1)) == len(esperan) and f"#{BUENO}" in t and f"#{MALO}" in t
           and "no se entregan hasta aprobarlos" in t, t[:900])
        await pg.locator(".st-key-cc_esperan_btn button").click()
        await quieta(pg)
        tarjetas = await pg.locator('[class*="st-key-cc_abrir_"]').count()
        filtro = await pg.locator(".st-key-filtro_entrega_trab input").input_value()
        ok("«Ver solo esos» deja solo esos, con el filtro puesto",
           tarjetas == min(len(esperan), 15) and "Falta el control de calidad" in filtro,
           f"{tarjetas} tarjetas, filtro «{filtro}»")
        await pg.locator(".st-key-cc_esperan_btn button").click()
        await quieta(pg)
        filtro = await pg.locator(".st-key-filtro_entrega_trab input").input_value()
        ok("y «Ver todos» lo quita", "Todas" in filtro, filtro)

        print("\n== recibido sin decir de qué laboratorio ==")
        await buscar(pg, SIN_LAB)
        b_sl = pg.locator(f".st-key-cc_abrir_{SIN_LAB} button").first
        ok("el botón del control dice que falta el laboratorio",
           "Falta el laboratorio" in await b_sl.inner_text() and await b_sl.is_disabled(), await b_sl.inner_text())
        ok("y no se puede entregar", await pg.locator(f".st-key-avanzar_{SIN_LAB} button").first.is_disabled()
           and "Falta anotar a qué laboratorio se envió" in await texto(pg))
        # A mano, tampoco se puede dejar en el laboratorio sin decir cuál.
        await pg.get_by_role("button", name=re.compile("Más datos")).first.click()
        await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-est_{SIN_LAB}").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="En Laboratorio", exact=True).click()
        await quieta(pg)
        await pg.locator(f".st-key-btn_est_{SIN_LAB} button").click()
        await quieta(pg)
        await buscar(pg, "")
        v_sl = next(v for v in app.tabla("ventas_facturacion") if v["numero_factura"] == SIN_LAB)
        ok("ni a mano: pide elegir el laboratorio y no cambia nada",
           v_sl.get("estado_lab") == "Recibido en Óptica"
           and "elige a qué laboratorio se envió" in (await pg.inner_text("body")).lower(), v_sl.get("estado_lab"))
        await buscar(pg, SIN_LAB)
        # Ni entregar a mano uno que nunca pasó por un laboratorio anotado
        # (todos pasan por uno): F2700 sigue «Pendiente de enviar».
        await buscar(pg, "F2700")
        await pg.get_by_role("button", name=re.compile("Más datos")).first.click()
        await pg.wait_for_timeout(400)
        await pg.locator(".st-key-est_F2700").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="Entregado", exact=True).click()
        await quieta(pg)
        await pg.locator(".st-key-btn_est_F2700 button").click()
        await quieta(pg)
        await buscar(pg, "")
        v_pe = next(v for v in app.tabla("ventas_facturacion") if v["numero_factura"] == "F2700")
        ok("ni entregarlo a mano sin decir por qué laboratorio pasó",
           v_pe.get("estado_lab") == "Pendiente de enviar"
           and "elige a qué laboratorio se envió" in (await pg.inner_text("body")).lower(), v_pe.get("estado_lab"))
        await buscar(pg, SIN_LAB)
        # Elegido el laboratorio (y el estado de vuelta como estaba), ya se
        # puede hacer el control.
        await pg.get_by_role("button", name=re.compile("Más datos")).first.click()
        await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-est_{SIN_LAB}").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="Recibido en Óptica", exact=True).click()
        await quieta(pg)
        await pg.keyboard.press("Escape")
        await pg.locator(f".st-key-lab_{SIN_LAB}").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="FALCON", exact=True).click()
        await quieta(pg)
        await pg.locator(f".st-key-btn_est_{SIN_LAB} button").click()
        await quieta(pg)
        v_sl = next(v for v in app.tabla("ventas_facturacion") if v["numero_factura"] == SIN_LAB)
        await buscar(pg, SIN_LAB)
        b_sl = pg.locator(f".st-key-cc_abrir_{SIN_LAB} button").first
        ok("con el laboratorio elegido, el control ya se puede hacer",
           v_sl.get("laboratorio") == "FALCON" and "Hacer el control de calidad" in await b_sl.inner_text()
           and await b_sl.is_enabled(), str(v_sl.get("laboratorio")))
        await buscar(pg, "")

        print("\n== en Control de Trabajos: la fila y la ventana del control ==")
        await buscar(pg, BUENO)
        t = await texto(pg)
        abrir = pg.locator(f".st-key-cc_abrir_{BUENO} button").first
        ok("la fila dice el laboratorio, el N° de orden y el control por hacer",
           await pg.locator(f".st-key-lab_{BUENO}").count() == 1
           and await pg.locator(f".st-key-orden_lab_{BUENO} input").input_value() == f"ORD-{BUENO}"
           and "Hacer el control de calidad" in await abrir.inner_text() and await abrir.is_enabled(), t[:800])
        entregar = pg.locator(f".st-key-avanzar_{BUENO} button").first
        ok("sin el control aprobado, «Entregar» está apagado y dice por qué",
           await entregar.is_disabled() and "Falta el control de calidad del lente" in t, t[:600])
        # Ni con el estado a mano (⋯ Más datos).
        await pg.get_by_role("button", name=re.compile("Más datos")).first.click()
        await pg.wait_for_timeout(400)
        await pg.locator(f".st-key-est_{BUENO}").get_by_role("combobox").first.click()
        await pg.get_by_role("option", name="Entregado", exact=True).click()
        await quieta(pg)
        await pg.locator(f".st-key-btn_est_{BUENO} button").click()
        await quieta(pg)
        venta = next(v for v in app.tabla("ventas_facturacion") if v["numero_factura"] == BUENO)
        ok("ni a mano: sigue «Recibido en Óptica»", venta.get("estado_lab") == "Recibido en Óptica"
           and "Falta el control de calidad" in await pg.inner_text("body"), venta.get("estado_lab"))
        await buscar(pg, "")
        await buscar(pg, BUENO)

        await pg.locator(f".st-key-cc_abrir_{BUENO} button").first.click()
        await quieta(pg)
        ventana = pg.get_by_role("dialog")
        tv = await ventana.inner_text()
        ok("la ventana dice el trabajo, el laboratorio con su orden y su registro sanitario",
           f"Fac N° {BUENO}" in tv and "FALCON" in tv and f"ORD-{BUENO}" in tv and REGISTRO in tv, tv[:500])
        ok("y lo que se pidió", "OD -2.00 -1.00 x 10° / OI -1.75 / ADD +2.00" in tv and "altura 18 MM" in tv, tv[:700])

        # Lo del sobre, sin decidir todavía: el fabricante del laboratorio
        # ya viene puesto y sus nombres comerciales salen para escoger.
        ok("el fabricante del laboratorio ya viene puesto",
           await ventana.locator(f".st-key-ccd_fab_{BUENO} input").input_value() == "ESSILOR")
        await ventana.locator(f".st-key-ccd_nc_{BUENO}").get_by_role("combobox").first.click()
        opciones = await pg.get_by_role("option").all_inner_texts()
        ok("sus nombres comerciales salen para escoger", opciones[:2] == ["VARILUX COMFORT MAX", "CRIZAL SAPPHIRE"],
           str(opciones))
        await pg.get_by_role("option", name="VARILUX COMFORT MAX", exact=True).click()
        await quieta(pg)
        await pg.get_by_role("dialog").locator(f".st-key-ccd_guardar_{BUENO} button").first.click()
        await quieta(pg)
        cc = app.tabla("control_calidad")
        ok("«Guardar sin decidir» anota el nombre comercial y el fabricante, sin aprobar",
           len(cc) == 1 and cc[0].get("nombre_comercial") == "VARILUX COMFORT MAX"
           and cc[0].get("fabricante") == "ESSILOR" and not cc[0].get("resultado"), str(cc))
        await buscar(pg, BUENO)
        ok("la tarjeta dice el lente", "VARILUX COMFORT MAX · ESSILOR" in await texto(pg))

        await pg.locator(f".st-key-cc_abrir_{BUENO} button").first.click()
        await quieta(pg)
        ventana = pg.get_by_role("dialog")
        ok("al volver a abrirla, lo anotado sigue ahí",
           await ventana.locator(f".st-key-ccd_nc_{BUENO} input").input_value() == "VARILUX COMFORT MAX")
        await ventana.locator(f".st-key-ccd_cumple_{BUENO} button").first.click()
        await quieta(pg)
        ok("sin lote no se aprueba", "Escribe el lote" in await pg.get_by_role("dialog").inner_text()
           and not app.tabla("control_calidad")[0].get("resultado"))
        ventana = pg.get_by_role("dialog")
        await ventana.locator(f".st-key-ccd_lote_{BUENO} input").fill("l-2026-0457")
        await ventana.locator(f".st-key-ccd_lote_{BUENO} input").press("Tab")
        await quieta(pg)
        # Un lente que midió distinto, fuera de tolerancia: no se aprueba.
        lenso = pg.get_by_role("dialog").locator(f".st-key-ccd_lenso_{BUENO} input")
        await lenso.fill("OD -2.25 -1.00 x 10 / OI -1.75 / ADD +2.00")
        await lenso.press("Tab")
        await quieta(pg)
        ventana = pg.get_by_role("dialog")
        ok("si la lensometría se sale de la tolerancia, lo dice y «Cumple» se apaga",
           "El lente no cumple la fórmula" in await ventana.inner_text()
           and "OD esfera" in await ventana.inner_text()
           and await ventana.locator(f".st-key-ccd_cumple_{BUENO} button").first.is_disabled())
        await lenso.fill("OD -2.00 -1.00 x 10 / OI -1.75 / ADD +2.00")
        await lenso.press("Tab")
        await quieta(pg)
        await pg.get_by_role("dialog").locator(f".st-key-ccd_cumple_{BUENO} button").first.click()
        await quieta(pg)
        cc = app.tabla("control_calidad")
        ok("«Cumple» guarda en la misma fila: lote, registro, laboratorio, lente y quién revisó",
           len(cc) == 1 and cc[0].get("lote") == "L-2026-0457" and cc[0].get("registro_sanitario") == REGISTRO
           and cc[0].get("laboratorio") == "FALCON" and cc[0].get("resultado") == "CUMPLE"
           and cc[0].get("nombre_comercial") == "VARILUX COMFORT MAX"
           and cc[0].get("verificado_por") == "Dr. Mateo F.", str(cc))
        await buscar(pg, BUENO)
        t = await texto(pg)
        ok("la tarjeta lo dice: cumple, con el lente y su lote", "Control: cumple" in t
           and "VARILUX COMFORT MAX · ESSILOR · lote L-2026-0457" in t, t[-700:])
        ok("y ya se puede entregar", not await pg.locator(f".st-key-avanzar_{BUENO} button").first.is_disabled())
        m = AVISO.search(t)
        ok("aprobado, sale de los que esperan", bool(m) and int(m.group(1)) == len(esperan) - 1
           and f"#{BUENO}" not in t[m.start():t.find("\n", m.start())], t[:600])

        await pg.locator(f".st-key-cc_abrir_{BUENO} button").first.click()
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("dialog").locator(f".st-key-cc_pdf_{BUENO} button").click()
        papel = texto_de_pdf(pathlib.Path(await (await espera.value).path()).read_bytes())
        (carpeta_salida() / "control_calidad.txt").write_text(papel, encoding="utf-8")
        for que, buscado in (("el título", "FORMATO DE CONTROL DE CALIDAD"), ("el lote", "L-2026-0457"),
                             ("el registro sanitario", REGISTRO), ("el laboratorio y la orden", "ORD-F2702"),
                             ("la fórmula", "-2.00"), ("el cilindro y el eje", "10°"),
                             ("la adición", "+2.00"), ("la DNP", "32"), ("la altura", "18 MM"),
                             ("el lente", "PROGRESIVO DIGITAL"), ("el nombre comercial", "VARILUX COMFORT MAX"),
                             ("el fabricante", "ESSILOR"), ("el resultado", "CUMPLE"),
                             ("quién revisó", "Dr. Mateo F."), ("el director científico", "T.P. 1022396649")):
            ok(f"el formato trae {que}", buscado in papel, papel[:300] if que == "el título" else "")
        await cerrar_ventana(pg)

        print("\n== si no cumple, vuelve al laboratorio ==")
        await buscar(pg, MALO)
        await pg.locator(f".st-key-cc_abrir_{MALO} button").first.click()
        await quieta(pg)
        await pg.get_by_role("dialog").locator(f".st-key-ccd_devolver_{MALO} button").first.click()
        await quieta(pg)
        ok("sin decir qué no cumple no se devuelve", "Escribe qué no cumple" in await pg.inner_text("body")
           and len(app.tabla("control_calidad")) == 1)
        motivo = pg.get_by_role("dialog").locator(f".st-key-ccd_motivo_{MALO} textarea")
        await motivo.fill("eje del OD a 20 grados — rayado 😞")
        await motivo.press("Tab")
        await quieta(pg)
        await pg.get_by_role("dialog").locator(f".st-key-ccd_devolver_{MALO} button").first.click()
        await quieta(pg)
        cc = app.tabla("control_calidad")
        venta = next(v for v in app.tabla("ventas_facturacion") if v["numero_factura"] == MALO)
        ok("queda el rechazo con su motivo", cc[-1].get("resultado") == "NO CUMPLE"
           and cc[-1].get("motivo") == "EJE DEL OD A 20 GRADOS — RAYADO 😞", str(cc[-1]))
        ok("y el trabajo vuelve a «En Laboratorio»", venta.get("estado_lab") == "En Laboratorio")
        ok("con su rastro en el historial", any(
            h.get("registro") == MALO and h.get("campo") == "estado_lab" and h.get("despues") == "En Laboratorio"
            for h in app.tabla("historial_cambios")))
        await buscar(pg, MALO)
        ok("la tarjeta dice por qué volvió", "Devuelto al laboratorio" in await texto(pg)
           and "EJE DEL OD A 20 GRADOS" in await texto(pg))

        print("\n== en Dirección Científica ==")
        await lateral.get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        _quedan = len(esperados(app))
        ok(f"en sus pendientes ya no están los revisados (quedan {_quedan})",
           (f"{_quedan} lente" in await texto(pg)) if _quedan else
           "esperan el control de calidad" not in await texto(pg))
        cifras = await pg.locator('.st-key-cifras_disp [data-testid="stMetricValue"]').all_inner_texts()
        ok("cuenta las devueltas al laboratorio", cifras[-1:] == ["1"], str(cifras))
        # El listado y los formatos de las revisiones están en la pestaña de Calidad.
        await pg.get_by_role("tab", name=re.compile("Calidad")).click()
        await quieta(pg)
        # El clic de descarga vuelve a cargar la app: se espera a que
        # acabe antes del siguiente, o ese clic se pierde (pasó en el CI).
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("button", name=re.compile("Descargar listado")).click()
        lista = texto_de_pdf(pathlib.Path(await (await espera.value).path()).read_bytes())
        (carpeta_salida() / "listado_control_calidad.txt").write_text(lista, encoding="utf-8")
        ok("el listado: varios trabajos en una tabla", "LISTADO DE CONTROL DE CALIDAD" in lista
           and BUENO in lista and MALO in lista and "Hoja 1 de 1" in lista, lista[:400])
        ok("con lote, registro sanitario y resultado de cada uno", "L-2026-0457" in lista
           and REGISTRO in lista and "NO CUMPLE" in lista)
        ok("y el total al pie", "Total: 2 control(es) · 1 cumplen · 1 devuelto(s)" in lista,
           lista[lista.find("Total"):][:80])
        # Hay más de un panel de impresión en Dirección Científica: se busca en todos.
        _marcos = pg.frame_locator("iframe")
        _botones = [await _marcos.nth(i).locator("button", has_text="Imprimir listado").count()
                    for i in range(await pg.locator("iframe").count())]
        ok("el listado también se imprime desde aquí", sum(_botones) == 1, str(_botones))
        # El clic de descarga vuelve a cargar la app: se espera a que
        # acabe antes del siguiente, o ese clic se pierde (pasó en el CI).
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("button", name=re.compile("Formatos de control de calidad del mes")).click()
        papel = texto_de_pdf(pathlib.Path(await (await espera.value).path()).read_bytes())
        ok("los formatos del mes, uno por control (también con una raya y un emoji escritos a mano)",
           papel.count("FORMATO DE CONTROL DE CALIDAD") == 2
           and "NO CUMPLE" in papel, str(papel.count("FORMATO DE CONTROL DE CALIDAD")))
        # El clic de descarga vuelve a cargar la app: se espera a que
        # acabe antes del siguiente, o ese clic se pierde (pasó en el CI).
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Reportes")).click()
        await quieta(pg)
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("button", name=re.compile("Descargar informe del mes")).click()
        libro = openpyxl.load_workbook(io.BytesIO(pathlib.Path(await (await espera.value).path()).read_bytes()))
        ok("y el informe trae su hoja", "Control de calidad" in libro.sheetnames, str(libro.sheetnames))
        traz = libro["Trazabilidad"]
        cab = [c.value for c in traz[1]]
        fila = next((dict(zip(cab, r)) for r in traz.iter_rows(min_row=2, values_only=True) if r[0] == BUENO), {})
        ok("la trazabilidad lleva lote y registro sanitario", fila.get("Lote") == "L-2026-0457"
           and fila.get("Registro sanitario") == REGISTRO and fila.get("Control de calidad") == "CUMPLE", str(fila))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url, app))
    terminar()
