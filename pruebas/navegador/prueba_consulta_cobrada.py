"""
El cobro de una consulta, por Venta Menor, queda también en la historia.

Las consultas que se pagan se cobraban como venta menor («CONSULTA …»),
pero la historia se quedaba con valor_consulta 0 y el RIPS las reportaba
como gratis (81 de 81 en tres meses). Ahora, eligiendo al paciente de hoy:

  · la descripción se pone sola («CONSULTA ANA TORRES»);
  · la venta menor queda a su nombre (documento);
  · y el valor queda en su historia, con su rastro en el historial.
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
from comun import DATOS, app_corriendo, datos_actuales, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

CO = timezone(timedelta(hours=-5))
DOC, ID = "1000000002", 97001


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    for h in db["historias_clinicas"]:
        h.setdefault("valor_consulta", 0)
    db["historias_clinicas"].append({
        "id_consulta": ID, "paciente_documento": DOC, "valor_consulta": 0,
        "fecha": datetime.now(CO).replace(hour=9, minute=30).isoformat(),
        "rx_final_od": "-1.00", "rx_final_oi": "-1.00", "motivo_consulta": "CONTROL"})
    # Otra, con el valor que ya anotó el doctor (40.000), sin cobrar todavía.
    db["historias_clinicas"].append({
        "id_consulta": ID + 1, "paciente_documento": "1000000004", "valor_consulta": 40000,
        "fecha": datetime.now(CO).replace(hour=10, minute=15).isoformat(),
        "rx_final_od": "-0.50", "rx_final_oi": "-0.50", "motivo_consulta": "CONTROL"})
    # Dos ventas de gafas del mes: una de quien ya había comprado (1000000000)
    # y otra de un cliente nuevo.
    _molde = next(v for v in db["ventas_facturacion"] if v.get("origen") == "ACTUAL"
                  and not str(v["numero_factura"]).startswith("MEN-"))
    for _n, _doc in (("9801", "1000000000"), ("9802", "1099000001")):
        db["ventas_facturacion"].append(dict(
            _molde, numero_factura=_n, paciente_documento=_doc, estado="ACTIVA",
            fecha_venta=datetime.now(CO).replace(hour=8, minute=5).isoformat()))
    db["historial_cambios"] = []
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-cons-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Venta Menor")).click()
        await quieta(pg)

        sel = pg.locator(".st-key-venta_menor_consulta")
        ok("ofrece elegir la consulta de hoy", await sel.count() == 1)
        await sel.get_by_role("combobox").click()
        await pg.wait_for_timeout(500)
        await pg.get_by_role("option", name=re.compile("ANA TORRES")).first.click()
        await quieta(pg)
        desc = pg.get_by_label("Descripción del artículo").locator("visible=true").first
        ok("la descripción se pone sola", await desc.input_value() == "CONSULTA ANA TORRES",
           await desc.input_value())
        valor = pg.get_by_label("Valor unitario ($)").locator("visible=true").first
        await valor.fill("50000")
        await valor.press("Tab")
        await pg.get_by_role("button", name=re.compile("Registrar Venta")).click()
        await quieta(pg)
        await pg.locator(".st-key-confirmar_venta_menor").get_by_role(
            "button", name=re.compile("Sí, registrar")).click()
        await quieta(pg)
        await quieta(pg)

        menor = [v for v in datos_actuales()["ventas_facturacion"]
                 if str(v.get("numero_factura", "")).startswith("MEN-")
                 and v.get("descripcion") == "CONSULTA ANA TORRES"]
        ok("la venta menor queda a nombre de la paciente",
           len(menor) == 1 and menor[0].get("paciente_documento") == DOC and int(menor[0]["total"]) == 50000,
           str([(v.get("paciente_documento"), v.get("total")) for v in menor]))
        h = next(x for x in datos_actuales()["historias_clinicas"] if x.get("id_consulta") == ID)
        ok("y el valor queda en su historia (para el RIPS)", h.get("valor_consulta") == 50000,
           repr(h.get("valor_consulta")))
        ok("con su rastro en el historial", any(
            c.get("tabla") == "historias_clinicas" and str(c.get("registro")) == str(ID)
            and c.get("campo") == "valor_consulta" for c in datos_actuales().get("historial_cambios", [])))
        opciones_txt = ""
        if await sel.count():
            await sel.get_by_role("combobox").click()
            await pg.wait_for_timeout(500)
            opciones_txt = " | ".join(await pg.get_by_role("option").all_inner_texts())
            await pg.keyboard.press("Escape")
        ok("ya pagada, deja de ofrecerse", "ANA TORRES" not in opciones_txt, opciones_txt)
        ok("la que tiene el valor anotado por el doctor sale con su precio",
           "$40.000" in opciones_txt, opciones_txt)
        if "$40.000" in opciones_txt:
            await sel.get_by_role("combobox").click()
            await pg.wait_for_timeout(500)
            await pg.get_by_role("option", name=re.compile(r"\$40\.000")).first.click()
            await quieta(pg)
            ok("y al elegirla pone ese precio",
               await pg.get_by_label("Valor unitario ($)").locator("visible=true").first.input_value() == "40000",
               await pg.get_by_label("Valor unitario ($)").locator("visible=true").first.input_value())

        print("\n== Analítica ==")
        await pg.get_by_role("button", name=re.compile("Analítica")).first.click()
        await quieta(pg)
        # Quedó elegida otra consulta sin guardar: la app pregunta antes de salir.
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.first.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Ventas")).first.click()
        await quieta(pg)
        sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
        from nucleo.crm import vuelven_del_mes
        _vu, _tot = vuelven_del_mes(datos_actuales()["ventas_facturacion"], datetime.now(CO).strftime("%Y-%m"))
        _txt_an = (await pg.inner_text("body")).replace("**", "")
        ok("dice cuántas ventas del mes son de clientes que vuelven",
           _tot >= 2 and f"De las {_tot} ventas de gafas del mes, {_vu} " in _txt_an
           and f"y {_tot - _vu} de clientes nuevos" in _txt_an,
           [l for l in _txt_an.splitlines() if "clientes nuevos" in l][:1] or f"{_vu}/{_tot}")
        from nucleo.crm import compraron_tras_consulta
        _co, _ex = compraron_tras_consulta(datos_actuales()["historias_clinicas"],
                                           datos_actuales()["ventas_facturacion"],
                                           datetime.now(CO).strftime("%Y-%m"))
        ok("dice cuántos examinados del mes compraron",
           _ex >= 2 and f"De los {_ex} pacientes examinados en el mes, {_co} compraron gafas" in _txt_an,
           [l for l in _txt_an.splitlines() if "examinados" in l][:1] or f"{_co}/{_ex}")
        ok("cuenta las consultas cobradas del mes",
           "Consultas cobradas en el mes: 1 cobro por $50.000" in
           (await pg.inner_text("body")).replace("**", ""),
           [l for l in (await pg.inner_text("body")).splitlines() if "Consultas cobradas" in l][:1])

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
