"""
El cierre de caja: contar la gaveta al final del día.

La Caja decía cuánto efectivo debería haber, pero no había dónde anotar
cuánto había de verdad al cerrar.

  · No es obligatorio: va plegado y de un día sin cierre no se dice nada.
  · Hoy se escribe lo contado; antes de guardar ya dice si cuadra, sobra
    o falta, y si un gasto mensual pagado en efectivo lo explica.
  · Se guarda una fila del día con lo que debía haber, lo contado, la
    diferencia y quién contó.
  · Volver a contar la reemplaza y deja la de antes en el historial.
  · Los cierres de los últimos 30 días salen juntos, con lo que faltó.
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
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)

CO = timezone(timedelta(hours=-5))
HOY = datetime.now(CO).date()


def fabricar_base():
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["configuracion"] = [c for c in db.get("configuracion", [])
                           if not str(c.get("clave", "")).startswith("base_caja")]
    db["configuracion"] += [
        {"clave": "base_caja_inicial", "valor": "60000"},
        {"clave": "base_caja_confirmada_fecha", "valor": HOY.isoformat()},
        {"clave": "base_caja_confirmada_hora", "valor": f"{HOY.isoformat()}T08:05:00-05:00"},
        {"clave": "base_caja_confirmada_por", "valor": "ADMIN PRUEBA"}]
    db["historial_cambios"] = []
    # Un gasto MENSUAL de hoy pagado con billetes: el cuadre diario no lo
    # resta, así que si salió de la gaveta la gaveta tiene eso de menos.
    db.setdefault("gastos_caja", []).append({
        "id_gasto": 99001, "descripcion": "ARRIENDO PRUEBA", "monto": 5000,
        "metodo_pago": "EFECTIVO", "tipo_gasto": "MENSUAL", "categoria_gasto": "ARRIENDO",
        "fecha_gasto": f"{HOY.isoformat()}T10:00:00-05:00", "estado": "ACTIVO"})
    # Dos ventas de hoy por banco, por medios distintos: el total de bancos
    # se desglosa por medio para cuadrar con cada aplicación.
    for _n, _met, _val in (("Q901", "NEQUI", 20000), ("Q902", "DAVIPLATA", 30000)):
        _v = dict(db["ventas_facturacion"][0])
        _v.update({"numero_factura": _n, "metodo_pago": _met, "abono": _val, "total": _val,
                   "subtotal": _val, "saldo": 0, "estado": "ACTIVA",
                   "fecha_venta": f"{HOY.isoformat()}T11:00:00-05:00"})
        db["ventas_facturacion"].append(_v)
    # Un cierre de hace tres días, con un faltante de 2.000.
    db["cierres_caja"] = [{
        "fecha": (HOY - timedelta(days=3)).isoformat(), "base": 50000,
        "esperado": 120000, "contado": 118000, "diferencia": -2000,
        "nota": "monedas", "cerrado_por": "ROSA PRUEBA",
        "cerrado_en": f"{(HOY - timedelta(days=3)).isoformat()}T19:00:00-05:00"}]
    ruta = pathlib.Path(tempfile.mkdtemp(prefix="bv-cierre-")) / "db.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


def cierre_de_hoy():
    return [c for c in datos_actuales().get("cierres_caja", [])
            if c.get("fecha") == HOY.isoformat()]


async def efectivo_en_pantalla(pg):
    t = await pg.locator('.st-key-cifras_caja [data-testid="stMetricValue"]').first.inner_text()
    return int(re.sub(r"[^\d]", "", t))


async def poner_dia(pg, fecha):
    trozos = pg.get_by_role("group", name="Selecciona la fecha a consultar:").get_by_role("spinbutton")
    await trozos.nth(0).click()
    for t in (f"{fecha.day:02d}", f"{fecha.month:02d}", str(fecha.year)):
        await pg.keyboard.type(t, delay=90)
    await pg.keyboard.press("Escape")
    await quieta(pg)


async def contar(pg, cifra):
    campo = pg.get_by_label("Efectivo contado en la gaveta ($)")
    await campo.fill(str(cifra))
    await campo.press("Tab")
    await quieta(pg)


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1450, "height": 1300})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.get_by_role("button", name="💵 Caja", exact=True).first.click()
        await quieta(pg)

        ok("el total de bancos sale desglosado por medio",
           "Daviplata $30.000 · Nequi $20.000" in await pg.inner_text("body"))

        print("== contar la gaveta ==")
        caja = pg.locator(".st-key-caja_cierre")
        # No es obligatorio: va plegado y dice que es opcional.
        plegado = caja.get_by_text("Contar la gaveta al cerrar (opcional)")
        ok("hoy ofrece contar la gaveta, plegado y como opcional",
           await caja.count() == 1 and await plegado.count() == 1
           and not await pg.get_by_label("Efectivo contado en la gaveta ($)").is_visible())
        await plegado.click()
        await quieta(pg)
        boton = pg.get_by_role("button", name=re.compile("Guardar el cierre de hoy"))
        ok("sin escribir lo contado no se puede guardar", await boton.is_disabled())
        esperado = await efectivo_en_pantalla(pg)
        await contar(pg, esperado - 5000)
        texto = await caja.inner_text()
        ok("antes de guardar ya dice cuánto falta", "Faltan $5.000" in texto, texto[:300])
        ok("y que el gasto mensual en efectivo lo explica justo",
           "justo lo de los gastos mensuales" in texto, texto[:500])
        await pg.get_by_label("Nota (opcional)").fill("el arriendo salió de la gaveta")
        await pg.get_by_label("Nota (opcional)").press("Tab")
        await quieta(pg)
        await boton.click()
        await quieta(pg)
        await quieta(pg)
        c = cierre_de_hoy()
        ok("se guarda la fila del día", len(c) == 1, str(c))
        if c:
            ok("con lo que debía haber, lo contado y la diferencia",
               c[0]["esperado"] == esperado and c[0]["contado"] == esperado - 5000
               and c[0]["diferencia"] == -5000, str(c[0]))
            ok("y la nota y quién contó", c[0].get("nota") == "el arriendo salió de la gaveta"
               and c[0].get("cerrado_por"), str(c[0]))
        texto = await caja.inner_text()
        ok("queda dicho arriba: caja cerrada, faltaron $5.000",
           "Caja cerrada" in texto and "faltaron $5.000" in texto, texto[:300])
        cuerpo = await pg.inner_text("body")
        ok("los cierres del mes salen juntos", "Cierres de los últimos 30 días · 2 días, 2 con diferencia" in cuerpo,
           re.findall(r"Cierres de los últimos.*", cuerpo)[:1])

        print("\n== volver a contar ==")
        await pg.get_by_role("button", name=re.compile("Volver a contar")).click()
        await quieta(pg)
        ok("el campo vuelve vacío", await pg.get_by_label("Efectivo contado en la gaveta ($)").input_value() == "")
        await contar(pg, esperado)
        ok("si cuadra, lo dice", "Cuadra exacto" in await caja.inner_text())
        await pg.get_by_role("button", name=re.compile("Guardar el cierre de hoy")).click()
        await quieta(pg)
        await quieta(pg)
        c = cierre_de_hoy()
        ok("reemplaza la fila del día (no añade otra)", len(c) == 1 and c[0]["diferencia"] == 0, str(c))
        hist = [h for h in datos_actuales().get("historial_cambios", [])
                if h.get("tabla") == "cierres_caja"]
        ok("y lo de antes queda en el historial",
           any(h.get("campo") == "diferencia" and str(h.get("antes")) == "-5000"
               and str(h.get("despues")) == "0" for h in hist),
           str([(h.get("campo"), h.get("antes"), h.get("despues")) for h in hist]))
        ok("arriba: cuadra exacto", "cuadra exacto" in await caja.inner_text())
        cuerpo = await pg.inner_text("body")
        ok("y en los del mes queda uno con diferencia",
           "2 días, 1 con diferencia" in cuerpo, re.findall(r"Cierres de los últimos.*", cuerpo)[:1])

        print("\n== un día pasado ==")
        await poner_dia(pg, HOY - timedelta(days=3))
        texto = await caja.inner_text()
        ok("enseña lo que se contó ese día", "faltaron $2.000" in texto and "ROSA PRUEBA" in texto, texto[:300])
        ok("sin dejar contar otra vez", await pg.get_by_role("button", name=re.compile("Volver a contar")).count() == 0)
        await poner_dia(pg, HOY - timedelta(days=5))
        ok("de un día sin cierre no dice nada (no es obligatorio)", await caja.count() == 0)

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(fabricar_base()) as app:
        asyncio.run(main(app.url))
