"""
Al facturar, completar la ficha si le falta el celular o la fecha de
nacimiento.

  · Una ficha completa no enseña ningún aviso.
  · A una ficha sin celular ni fecha se le piden las dos, ahí mismo.
  · Un celular con el largo de una cédula no se guarda.
  · Guardar escribe la ficha, deja el rastro en el historial de cambios y
    el aviso desaparece; la venta sigue donde estaba.
  · «Ahora no» lo esconde sin escribir nada.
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

COMPLETA, SIN_DATOS, OTRA, SIN_HABEAS = "1000000000", "1000000001", "1000000002", "1000000003"


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    from datetime import datetime, timedelta, timezone
    hoy = datetime.now(timezone(timedelta(hours=-5))).date()
    for x in db["pacientes"]:
        # Cumple años hoy: Nueva Venta y el Consultorio lo dicen.
        if x["documento"] == COMPLETA:
            x["fecha_nacimiento"] = hoy.replace(year=1980).isoformat() if not (
                hoy.month == 2 and hoy.day == 29) else "1980-02-29"
        if x["documento"] == SIN_DATOS:
            x["celular"], x["fecha_nacimiento"] = "N/A", None
        if x["documento"] == OTRA:
            x["celular"], x["fecha_nacimiento"] = "", None
        # Como casi todas las fichas que vienen del sistema anterior.
        if x["documento"] == SIN_HABEAS:
            x["habeas_data"], x["habeas_data_fecha"] = False, None
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-ficha-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def ficha(doc):
    return next(x for x in datos_actuales()["pacientes"] if x["documento"] == doc)


async def buscar(pg, doc):
    caja = pg.get_by_label("🔍 Buscar paciente (cédula o nombre):")
    await caja.fill(doc)
    await caja.press("Enter")
    await quieta(pg)
    await pg.wait_for_timeout(800)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        aviso = pg.locator(".st-key-completar_ficha_venta")

        print("== ficha completa ==")
        await buscar(pg, COMPLETA)
        ok("se encuentra el paciente", "Paciente Encontrado" in await pg.inner_text("body"))
        ok("y no sale ningún aviso", await aviso.count() == 0)
        _anios = __import__("datetime").date.today().year - 1980
        ok("dice que hoy cumple años", f"¡Hoy cumple {_anios} años!" in await pg.inner_text("body"))
        # Debe dos saldos de facturas de la app (F2710 y 5423); los del
        # cuaderno viejo no cuentan.
        ok("avisa del saldo pendiente de compras anteriores, con las facturas",
           "Tiene un saldo pendiente de $425.000" in await pg.inner_text("body")
           and "Fac #F2710" in await pg.inner_text("body"),
           [l for l in (await pg.inner_text("body")).splitlines() if "saldo pendiente" in l][:1])
        # Su última fórmula es de noviembre de 2023: se dice cuál y que es vieja.
        _cuerpo = await pg.inner_text("body")
        ok("dice qué fórmula sale en la factura (la de 2023)",
           "Se usa la de su última consulta, el 06/11/2023" in _cuerpo and "-2.25 -0.75 x 90°" in _cuerpo)
        ok("y que es vieja: quizá toca examen nuevo",
           "Esa fórmula es de hace 3 años" in _cuerpo and "¿No le toca un examen nuevo" in _cuerpo)

        print("\n== ficha sin celular ni fecha ==")
        await buscar(pg, SIN_DATOS)
        ok("sale el aviso", await aviso.count() == 1)
        txt = await aviso.inner_text() if await aviso.count() else ""
        ok("pide las dos cosas", "el celular y la fecha de nacimiento" in txt, repr(txt[:120]))
        guardar = aviso.get_by_role("button", name=re.compile("Guardar en la ficha"))
        ok("sin escribir nada, no se puede guardar", await guardar.is_disabled())

        await aviso.get_by_label("Celular").fill("52123456")
        await aviso.get_by_label("Celular").press("Tab")
        await quieta(pg)
        await guardar.click()
        await quieta(pg)
        ok("un celular con largo de cédula no se guarda",
           "dígitos" in await pg.inner_text("body") and ficha(SIN_DATOS)["celular"] == "N/A")

        await aviso.get_by_label("Celular").fill("310 555 0101")
        # El campo de fecha se teclea en sus tres trozos (ver poner_fecha).
        trozos = aviso.locator('[data-testid="stDateInputField"] [role="spinbutton"]')
        await trozos.nth(0).click()
        for trozo in ("04", "05", "1990"):
            await pg.keyboard.type(trozo, delay=90)
        await pg.keyboard.press("Escape")
        await quieta(pg)
        await quieta(pg)
        await guardar.click()
        await quieta(pg)
        await quieta(pg)
        f = ficha(SIN_DATOS)
        ok("guarda el celular, solo dígitos", f.get("celular") == "3105550101", repr(f.get("celular")))
        ok("y la fecha", str(f.get("fecha_nacimiento"))[:10] == "1990-05-04", repr(f.get("fecha_nacimiento")))
        ok("con quién lo hizo", bool(f.get("modificado_por")), str(f.get("modificado_por")))
        hist = [h for h in datos_actuales().get("historial_cambios", [])
                if h.get("tabla") == "pacientes" and str(h.get("registro")) == SIN_DATOS]
        ok("y queda en el historial de cambios", len(hist) >= 2, str(len(hist)))
        ok("el aviso desaparece", await aviso.count() == 0)
        ok("y la venta sigue con el paciente",
           "Paciente Encontrado" in await pg.inner_text("body")
           and "3105550101" in await pg.inner_text("body"))

        print("\n== ficha completa pero sin Habeas Data ==")
        await buscar(pg, SIN_HABEAS)
        ok("sale el aviso", await aviso.count() == 1)
        txt = await aviso.inner_text() if await aviso.count() else ""
        ok("pide solo la autorización", "le falta su autorización de Habeas Data" in txt
           and "celular" not in txt.split(".")[0], repr(txt[:140]))
        guardar = aviso.get_by_role("button", name=re.compile("Guardar en la ficha"))
        ok("sin marcarla, no se puede guardar", await guardar.is_disabled())
        await aviso.get_by_text("El paciente autoriza el tratamiento de sus datos").click()
        await quieta(pg)
        await guardar.click()
        await quieta(pg)
        await quieta(pg)
        f = ficha(SIN_HABEAS)
        ok("queda autorizada, con su fecha", f.get("habeas_data") is True and f.get("habeas_data_fecha"),
           str((f.get("habeas_data"), f.get("habeas_data_fecha"))))
        ok("y el aviso desaparece", await aviso.count() == 0)

        print("\n== «Ahora no» ==")
        await buscar(pg, OTRA)
        ok("sale el aviso", await aviso.count() == 1)
        await aviso.get_by_role("button", name="Ahora no").click()
        await quieta(pg)
        ok("se esconde", await aviso.count() == 0)
        ok("sin escribir nada", ficha(OTRA).get("celular") == "" and not ficha(OTRA).get("modificado_por"))

        print("\n== el cumpleaños también en el Consultorio ==")
        await pg.get_by_role("button", name=re.compile("Consultorio")).first.click()
        await quieta(pg)
        cargar = pg.get_by_label("🔍 Cargar paciente existente (cédula o nombre):")
        await cargar.fill(COMPLETA)
        await cargar.press("Enter")
        await quieta(pg)
        await pg.locator('[data-testid="stMain"]').get_by_role("button", name="Buscar").first.click()
        await quieta(pg)
        ok("al cargarlo en Admisión, dice que hoy cumple años",
           f"¡Hoy cumple {_anios} años!" in await pg.inner_text("body"))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
