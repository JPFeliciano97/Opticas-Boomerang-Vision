"""
CRM › 👥 Fichas repetidas: la misma persona con dos documentos.

  · Sale el grupo, con sus marcas (cédulas casi iguales, mismo celular)
    y se propone conservar la ficha con más historias y facturas.
  · «Unir» no se puede sin confirmar que es la misma persona.
  · Al unir: historias, facturas, cobros y contactos pasan al documento
    elegido; el titular de una factura que pagó OTRA persona no se toca;
    la ficha que queda recibe lo que solo tenía la otra; la repetida se
    borra y queda entera en el historial de cambios.
  · «Son distintas» no toca nada y el grupo no vuelve a salir.
"""
import asyncio
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

BUENA, REPE, PADRE = "1000000002", "1000000012", "79000000"


def base_de_prueba(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for p in db["pacientes"]:
        if p["documento"] == BUENA:
            p["ocupacion"] = ""          # la repetida sí la tiene: tiene que pasar
    db["pacientes"] += [
        {"documento": REPE, "nombre_completo": "Ana  Torres", "celular": "3001234562",
         "ocupacion": "DOCENTE", "habeas_data": True},
        {"documento": "79111222", "nombre_completo": "CARLOS RUIZ", "celular": "3109998877"},
    ]
    db["historias_clinicas"].append({
        "id_consulta": 9100, "paciente_documento": REPE, "fecha": "2026-12-10T10:00:00-05:00",
        "rx_final_od": "-1.00", "rx_final_oi": "-1.00", "origen": "ACTUAL"})
    base_v = dict(next(v for v in db["ventas_facturacion"] if v["numero_factura"] == "F2702"))
    db["ventas_facturacion"] += [
        dict(base_v, numero_factura="F9100", paciente_documento=REPE, titular_doc=REPE,
             fecha_venta="2026-12-11T10:00:00-05:00"),
        dict(base_v, numero_factura="F9101", paciente_documento=REPE, titular_doc=PADRE,
             titular_nombre="PEDRO TORRES", fecha_venta="2026-12-12T10:00:00-05:00"),
    ]
    db["pagos_saldos"] = db.get("pagos_saldos", []) + [
        {"id_pago": 9100, "numero_factura": "F9100", "paciente_documento": REPE,
         "monto_pagado": 1000, "metodo_pago": "EFECTIVO", "fecha_pago": "2026-12-12T10:00:00-05:00"}]
    db["contactos_crm"] = [{"id": 1, "paciente_documento": REPE, "motivo": "COBRO",
                            "cuando": "2026-12-12T10:00:00-05:00", "quien": "Rosa"}]
    db["historial_cambios"] = []
    ruta = pathlib.Path(carpeta) / "fichas_repetidas.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def tarjeta(pg, nombre):
    return pg.locator('[data-testid="stVerticalBlockBorderWrapper"], [data-testid="stVerticalBlock"]') \
        .filter(has_text=nombre).filter(has=pg.get_by_role("button", name=re.compile("Unir"))).last


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)

        await pg.get_by_role("button", name=re.compile("CRM")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Fichas repetidas")).click()
        await quieta(pg)
        cuerpo = await pg.inner_text('[data-testid="stMain"]')
        ok("sale ANA TORRES con sus dos documentos", "ANA TORRES" in cuerpo and BUENA in cuerpo and REPE in cuerpo)
        ok("marcada como cédulas casi iguales y mismo celular",
           "cédulas casi iguales" in cuerpo and "mismo celular" in cuerpo)
        ok("y CARLOS RUIZ también", "CARLOS RUIZ" in cuerpo)

        ana = await tarjeta(pg, "ANA TORRES")
        sel = ana.get_by_role("combobox").first
        propuesto = await sel.input_value()
        ok("propone la ficha con más historias y facturas (la repetida tiene 3)",
           propuesto == REPE, propuesto)
        unir = ana.get_by_role("button", name=re.compile("Unir"))
        ok("«Unir» no se puede sin confirmar", await unir.is_disabled())

        await sel.click()
        await pg.get_by_role("option", name=BUENA).click()
        await quieta(pg)
        ana = await tarjeta(pg, "ANA TORRES")
        await ana.get_by_text("Confirmo que es la misma persona").click()
        await quieta(pg)
        ana = await tarjeta(pg, "ANA TORRES")
        await ana.get_by_role("button", name=re.compile("Unir")).click()
        await quieta(pg)

        db = datos_actuales()
        docs = {p["documento"] for p in db["pacientes"]}
        ok("la ficha repetida se borró", REPE not in docs and BUENA in docs)
        ok("su historia pasó a la buena",
           any(h.get("id_consulta") == 9100 and h.get("paciente_documento") == BUENA
               for h in db["historias_clinicas"]))
        v = {x["numero_factura"]: x for x in db["ventas_facturacion"]}
        ok("sus facturas también", v["F9100"]["paciente_documento"] == BUENA
           and v["F9101"]["paciente_documento"] == BUENA)
        ok("el titular cambia donde era ella", v["F9100"]["titular_doc"] == BUENA)
        ok("pero no donde pagó otra persona", v["F9101"]["titular_doc"] == PADRE, v["F9101"]["titular_doc"])
        ok("los cobros pasan", db["pagos_saldos"][-1]["paciente_documento"] == BUENA)
        ok("y los contactos del CRM", db["contactos_crm"][0]["paciente_documento"] == BUENA)
        buena = next(p for p in db["pacientes"] if p["documento"] == BUENA)
        ok("la ficha que queda recibe lo que solo tenía la otra", buena.get("ocupacion") == "DOCENTE",
           repr(buena.get("ocupacion")))
        rastro = [h for h in db.get("historial_cambios", [])
                  if h.get("registro") == REPE and h.get("campo") == "ficha"]
        ok("la ficha borrada queda entera en el historial",
           len(rastro) == 1 and "DOCENTE" in rastro[0].get("antes", "")
           and BUENA in rastro[0].get("despues", ""), str(rastro)[:200])

        cuerpo = await pg.inner_text('[data-testid="stMain"]')
        ok("ANA TORRES ya no sale", "ANA TORRES" not in cuerpo)
        carlos = await tarjeta(pg, "CARLOS RUIZ")
        await carlos.get_by_role("button", name=re.compile("Son distintas")).click()
        await quieta(pg)
        cfg = {c["clave"]: c["valor"] for c in datos_actuales()["configuracion"]}
        ok("«Son distintas» queda anotado", "1000000001|79111222" in cfg.get("fichas_distintas", ""),
           cfg.get("fichas_distintas"))
        ok("y no se tocó ninguna ficha", {"1000000001", "79111222"} <= {
            p["documento"] for p in datos_actuales()["pacientes"]})
        ok("no queda nada por revisar",
           "No queda ninguna ficha repetida" in await pg.inner_text('[data-testid="stMain"]'))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base_de_prueba(carpeta)) as app:
            asyncio.run(main(app.url))
    terminar()
