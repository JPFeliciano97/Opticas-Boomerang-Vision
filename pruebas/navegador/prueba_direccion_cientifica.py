"""
Dirección Científica: se llena sola con lo que ya está guardado.

  · Tablero del mes: consultas, primera vez o control, fórmulas externas,
    diagnósticos CIE-10 deducidos de la fórmula, edades, gafas vendidas y
    entregadas (a tiempo o no) y los días de cada laboratorio.
  · Historias: qué le falta a cada una.
  · Trazabilidad: cada par de gafas del mes con su fórmula, laboratorio,
    orden y paso a paso.
  · Informe del mes en Excel, con una hoja por cosa.
  · Datos del establecimiento: director científico y tarjeta profesional
    ya puestos, código REPS y vencimiento de la inscripción en el REPS (sin
    certificado de capacidad: no aplica a la óptica).
  · La ven los administradores y los doctores; nadie más.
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
from comun import (DATOS, app_corriendo, carpeta_salida, entrar, exige_navegador,  # noqa: E402
                   ok, quieta, terminar)

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()


def ts(d, hora):
    return f"{d.isoformat()}T{hora}:00-05:00"


def base(carpeta, rol="admin"):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["pacientes"] += [
        {"documento": "88000001", "nombre_completo": "DC PRIMERA VEZ", "fecha_nacimiento": "1990-05-05",
         "habeas_data": True, "celular": "3005550001",
         "ocupacion": "DOCENTE", "direccion": "CALLE 1 # 2-3"},
        {"documento": "88000002", "nombre_completo": "DC DE CONTROL", "fecha_nacimiento": "1950-01-01",
         "habeas_data": True, "celular": "3005550002",
         "ocupacion": "DOCENTE", "direccion": "CALLE 1 # 2-3"},
        {"documento": "88000003", "nombre_completo": "DC SIN DATOS", "habeas_data": False,
         "celular": "3005550003"},
    ]
    h = lambda i, doc, fecha, od, oi, add="", dp="", motivo="CONTROL", origen="ACTUAL": {
        "id_consulta": i, "paciente_documento": doc, "fecha": fecha, "motivo_consulta": motivo,
        "rx_final_od": od, "rx_final_oi": oi, "adicion": add, "dp": dp, "origen": origen}
    db["historias_clinicas"] = [
        h(9101, "88000002", "2024-03-01", "+1.00", "+1.00", origen="LEGADO", motivo=""),
        h(9102, "88000001", ts(HOY, "09:00"), "-2.00 -1.00 x 10°", "-1.75", dp="31/31"),
        h(9103, "88000002", ts(HOY, "10:00"), "+2.00", "+1.50", add="+2.00", dp="32/32"),
        h(9104, "88000003", ts(HOY, "11:00"), "N/A", "", motivo=""),
        h(9105, "88000001", ts(HOY, "12:00"), "-2.25", "-2.00", motivo="FÓRMULA EXTERNA"),
    ]
    v = lambda num, doc, fecha, entrega, lab_estado, estado="ACTIVA": {
        "numero_factura": num, "paciente_documento": doc, "titular_nombre": "DC TITULAR " + num,
        "fecha_venta": fecha, "tipo_venta": "GAFAS", "estado": estado, "estado_lab": lab_estado,
        "rx_final_od": "-2.00 -1.00 x 10°", "rx_final_oi": "-1.75", "adicion": "",
        "origen_rx": "CONSULTA", "laboratorio": "LAB DC", "numero_orden_lab": "ORD-" + num,
        "fecha_entrega": entrega, "total": 300000, "abono": 300000, "saldo": 0}
    hace_dos_meses = HOY - timedelta(days=60)
    db["ventas_facturacion"] = [
        v("F9901", "88000001", ts(HOY, "09:30"), f"{HOY.isoformat()} 17:30", "Entregado"),
        v("F9902", "88000002", ts(HOY, "10:30"), f"{(HOY - timedelta(days=1)).isoformat()} 17:30",
          "En Laboratorio"),
        v("F9903", "88000003", ts(hace_dos_meses, "10:30"),
          f"{(HOY - timedelta(days=5)).isoformat()} 17:30", "Entregado"),
        v("F9904", "88000003", ts(HOY, "08:30"), "PENDIENTE", "Pendiente de enviar", estado="ANULADA"),
    ]
    c = lambda fac, paso, cuando: {"tabla": "ventas_facturacion", "registro": fac, "campo": "estado_lab",
                                   "antes": None, "despues": paso, "quien": "prueba", "cuando": cuando}
    db["historial_cambios"] = [
        c("F9901", "En Laboratorio", ts(HOY - timedelta(days=2), "10:00")),
        c("F9901", "Recibido en Óptica", ts(HOY, "10:00")),
        c("F9901", "Entregado", ts(HOY, "16:00")),
        c("F9902", "En Laboratorio", ts(HOY, "11:00")),
        c("F9903", "Entregado", ts(HOY, "11:00")),
    ]
    for u in db["usuarios_app"]:
        if u["usuario"] == "1000000000":
            u["rol"] = rol
    ruta = pathlib.Path(carpeta) / f"direccion_{rol}.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def texto(pg):
    """El texto de la pantalla y el de las tablas VISIBLES: st.dataframe
    dibuja en un lienzo, y las de las pestañas cerradas siguen en la
    página con tamaño cero."""
    tablas = await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
        .filter(g => g.getBoundingClientRect().height > 10)
        .map(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
            Array.from(f.querySelectorAll('[role="gridcell"],[role="columnheader"]'))
                .map(x => x.getAttribute('aria-label') || x.innerText).join(' ¦ ')).join('\\n'))
        .join('\\n')""")
    return (await pg.inner_text('[data-testid="stMain"]')).replace("**", "") + "\n" + tablas


async def pestana(pg, nombre):
    await pg.get_by_role("tab", name=re.compile(nombre)).click()
    await quieta(pg)
    return await texto(pg)


async def admin(url, app):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300}, accept_downloads=True)
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        lateral = pg.locator('[data-testid="stSidebar"]')
        nombres = [n.strip() for n in await lateral.get_by_role("button").all_inner_texts()]
        i_crm = next((i for i, n in enumerate(nombres) if "CRM" in n), -1)
        ok("el módulo está en el menú, justo debajo de CRM",
           i_crm >= 0 and "Dirección Científica" in nombres[i_crm + 1], str(nombres))
        await lateral.get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        t = await texto(pg)
        metricas = await pg.locator('.st-key-cifras_dc [data-testid="stMetricValue"]').all_inner_texts()
        ok("3 consultas, 3 pacientes, 2 de primera vez y 1 fórmula externa",
           metricas == ["3", "3", "2", "1"], str(metricas))
        ok("diagnósticos deducidos de la fórmula",
           all(x in t for x in ("H52.1", "Miopía", "H52.0", "Hipermetropía", "H52.2", "H52.4", "Presbicia")))
        ok("sin inventar un diagnóstico a la que no tiene fórmula",
           "Z01.0" not in t and "1 consulta sin diagnóstico ni fórmula legible" in t, t[t.find("Diagnóstico"):][:600])
        ok("por grupos de edad, con la que no tiene fecha de nacimiento aparte",
           all(x in t for x in ("18 a 39", "60 y más", "Sin fecha de nacimiento")))
        disp = await pg.locator('[data-testid="stMetricValue"]').all_inner_texts()
        ok("2 gafas vendidas en el mes (la anulada no cuenta), 2 entregadas, la mitad a tiempo",
           disp[4:7] == ["2", "2", "50%"], str(disp))
        ok("los días del laboratorio, de ida y vuelta (solo cuenta el que volvió)",
           re.search(r"^LAB DC ¦ 1 ¦ 2(\.0)?$", t, re.M), t[t.find("Laboratorio ¦"):][:120])

        t = await pestana(pg, "Historias")
        ok("la que tiene todo no aparece entre las pendientes", "DC PRIMERA VEZ" not in t)
        fila = next((f for f in t.splitlines() if "DC SIN DATOS" in f), "")
        ok("a la otra le falta motivo, fórmula, DP, nacimiento, ocupación, dirección y Habeas Data",
           all(x in fila for x in ("Motivo de consulta", "Fórmula legible", "Distancia pupilar",
                                   "Fecha de nacimiento", "Ocupación", "Dirección", "Habeas Data"))
           and "Teléfono" not in fila, fila)
        ok("se dice qué pide la norma y aún no se guarda", "agudeza visual" in t and "estado civil" in t)

        t = await pestana(pg, "Trazabilidad")
        ok("cada par de gafas del mes, con laboratorio y orden",
           "ORD-F9901" in t and "ORD-F9902" in t and "LAB DC" in t)
        ok("la vendida hace dos meses no es de este mes", "ORD-F9903" not in t)
        ok("ni la anulada", "ORD-F9904" not in t)

        await pestana(pg, "Reportes")
        async with pg.expect_download(timeout=60000) as espera:
            await pg.get_by_role("button", name=re.compile("Descargar informe del mes")).click()
        descarga = await espera.value
        destino = carpeta_salida() / descarga.suggested_filename
        await descarga.save_as(str(destino))
        libro = openpyxl.load_workbook(io.BytesIO(destino.read_bytes()))
        ok("el informe trae indicadores, historias por completar, trazabilidad y control de calidad",
           libro.sheetnames[:4] == ["Indicadores", "Historias por completar", "Trazabilidad", "Control de calidad"],
           str(libro.sheetnames))
        ind = {r[0]: r[1] for r in libro["Indicadores"].iter_rows(min_row=2, values_only=True)}
        ok("con las mismas cifras de la pantalla", ind.get("Consultas") == 3 and ind.get("Primera vez") == 2
           and ind.get("H52.1 Miopía") == 1, str(ind))
        ok("el nombre del archivo dice el mes", HOY.strftime("%Y-%m") in descarga.suggested_filename)
        hoja = libro["Trazabilidad"]
        cab = [c.value for c in hoja[1]]
        f1 = next((dict(zip(cab, r)) for r in hoja.iter_rows(min_row=2, values_only=True) if r[0] == "F9901"), {})
        ok("con la fecha y hora de cada paso del trabajo",
           f1.get("Enviado") == (HOY - timedelta(days=2)).strftime("%d/%m/%Y") + " 10:00"
           and f1.get("Recibido") == HOY.strftime("%d/%m/%Y") + " 10:00"
           and f1.get("Entregado") == HOY.strftime("%d/%m/%Y") + " 16:00", str(f1))

        t = await pestana(pg, "Establecimiento")
        valores = [await pg.get_by_label(n).input_value() for n in ("Director científico", "Tarjeta profesional")]
        ok("el director científico y su tarjeta ya vienen puestos",
           valores == ["MATEO FELIPE FELICIANO LEÓN", "1022396649"], str(valores))
        await pg.get_by_label("Código de habilitación (REPS)").fill("257540000001")
        vence = HOY + timedelta(days=30)
        # El campo por su clave: en la página hay otros de fecha (los de
        # tecnovigilancia, en su pestaña).
        ok("sin el campo del certificado, que no aplica a la óptica",
           "Certificado de capacidad" not in t and await pg.locator(".st-key-dc_cert_vence").count() == 0)
        trozos = pg.locator(".st-key-dc_reps_vence [role='spinbutton']")
        await trozos.nth(0).click()
        for trozo in vence.strftime("%d/%m/%Y").split("/"):
            await pg.keyboard.type(trozo, delay=90)
        await pg.wait_for_timeout(800)
        await pg.keyboard.press("Tab")
        await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Guardar")).click()
        await quieta(pg)
        fila = next((f for f in app.tabla("configuracion") if f.get("clave") == "direccion_cientifica"), None)
        datos = json.loads(fila["valor"]) if fila else {}
        ok("se guarda en la configuración", datos.get("codigo_reps") == "257540000001"
           and datos.get("reps_vence") == vence.isoformat() and "certificado" not in datos
           and datos.get("tarjeta_profesional") == "1022396649", str(datos))
        t = await pestana(pg, "Establecimiento")
        ok("avisa cuando la inscripción en el REPS está por vencer",
           "La inscripción en el REPS vence en 30 días" in t)
        ok("y lo guardado se queda", await pg.get_by_label("Código de habilitación (REPS)").input_value()
           == "257540000001")
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


async def doctor(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        await entrar(pg, url)
        lateral = pg.locator('[data-testid="stSidebar"]')
        nombres = " | ".join(await lateral.get_by_role("button").all_inner_texts())
        ok("un doctor también la ve", "Dirección Científica" in nombres, nombres)
        ok("pero no Analítica ni Configuración", "Analítica" not in nombres and "Configuración" not in nombres,
           nombres)
        await lateral.get_by_role("button", name=re.compile("Dirección Científica")).click()
        await quieta(pg)
        ok("y la abre sin errores", await pg.locator('[data-testid="stException"]').count() == 0
           and "Consultas" in await texto(pg))
        await nav.close()


async def asesor(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        await entrar(pg, url)
        nombres = " | ".join(await pg.locator('[data-testid="stSidebar"]').get_by_role("button").all_inner_texts())
        ok("un asesor no la ve", "Dirección Científica" not in nombres, nombres)
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(admin(app.url, app))
        with app_corriendo(base(carpeta, "doctor_limitado")) as app:
            asyncio.run(doctor(app.url))
        with app_corriendo(base(carpeta, "asesor_limitado")) as app:
            asyncio.run(asesor(app.url))
    terminar()
