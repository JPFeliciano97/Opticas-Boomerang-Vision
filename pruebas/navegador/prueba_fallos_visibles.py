"""
Cuando un guardado falla, la aplicación lo DICE.

Había trece sitios que escribían en la base dentro de un try y, si
fallaba, seguían como si nada. El peor de todos mostraba un mensaje
VERDE de éxito para un guardado que no había ocurrido.

Esta prueba provoca el fallo a propósito (FAKE_FALLA en el arnés) y
comprueba dos cosas que tienen que pasar a la vez:

  1. que lo que sí se podía guardar quedó guardado, y
  2. que lo que no, se ve en pantalla.

Porque el objetivo no es que no falle nunca -- es que nadie se quede
creyendo que guardó algo que no está.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, carpeta_salida, datos_actuales,  # noqa: E402
                   exige_navegador, ok, terminar)

S = carpeta_salida()
DOC = "1000000000"


async def entrar_app(p, url, ancho=1450, alto=1400):
    nav = await p.chromium.launch(executable_path=exige_navegador())
    pg = await nav.new_page(viewport={"width": ancho, "height": alto})
    errores = []
    pg.on("pageerror", lambda e: errores.append(str(e)))
    await pg.goto(url, wait_until="networkidle")
    await pg.wait_for_timeout(9000)
    return nav, pg, errores


async def escribir(pg, etiqueta, valor):
    campo = pg.locator(f'input[aria-label="{etiqueta}"]')
    if await campo.count() == 0:
        return False
    await campo.first.fill(str(valor))
    await campo.first.press("Tab")
    await pg.wait_for_timeout(2200)
    return True


# =====================================================================
# 1. Las plantillas de WhatsApp: el caso del "éxito" que era un fallo
# =====================================================================
async def caso_plantillas(url):
    async with async_playwright() as p:
        nav, pg, errores = await entrar_app(p, url)
        await pg.get_by_role("button", name=re.compile("Configuración")).first.click()
        await pg.wait_for_timeout(7000)
        await pg.get_by_role("tab", name=re.compile("Plantillas")).click()
        await pg.wait_for_timeout(3000)

        areas = pg.locator("textarea")
        ok("se ve el editor de plantillas", await areas.count() > 0)
        if await areas.count():
            await areas.first.fill("Hola [NOMBRE], texto nuevo de prueba.")
            await pg.wait_for_timeout(1500)

        guardar = pg.get_by_role("button", name=re.compile("Guardar Plantillas|Guardar"))
        ok("hay botón de guardar las plantillas", await guardar.count() > 0)
        await guardar.first.click()
        await pg.wait_for_timeout(6000)

        cuerpo = await pg.inner_text("body")
        avisos = await pg.locator('[data-testid="stAlert"]').all_inner_texts()
        print("   avisos en pantalla:",
              [a.replace("\n", " ")[:90] for a in avisos][:4])

        ok("NO dice que se guardó permanentemente",
           "guardadas permanentemente" not in cuerpo,
           "eso sería mentir: el guardado falló")
        ok("avisa de que el cambio es solo para esta sesión",
           "solo para esta sesión" in cuerpo or "solo para esta sesion" in cuerpo)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "fallo_plantillas.png"), full_page=True)
        await nav.close()


# =====================================================================
# 2. El movimiento de inventario: la venta se guarda, el rastro no
# =====================================================================
async def caso_inventario(url):
    antes = {x["codigo"]: x.get("cantidad") for x in datos_actuales()["inventario"]}
    n_ventas_antes = len(datos_actuales()["ventas_facturacion"])
    print(f"   stock de KNM28 antes: {antes.get('KNM28')}")

    async with async_playwright() as p:
        nav, pg, errores = await entrar_app(p, url)
        await pg.get_by_role(
            "button", name=re.compile("Óptica y Facturación")).first.click()
        await pg.wait_for_timeout(5000)
        await escribir(pg, "🔍 Buscar Cédula del Paciente:", DOC)
        await pg.wait_for_timeout(3500)

        # Montura de vitrina: es lo que mueve el inventario.
        selectores = pg.locator('[data-testid="stSelectbox"]')
        elegida = False
        for k in range(await selectores.count()):
            if not await selectores.nth(k).is_visible():
                continue
            if "montura" in (await selectores.nth(k).inner_text()).lower():
                await selectores.nth(k).click()
                await pg.wait_for_timeout(1200)
                opcion = pg.get_by_role("option", name=re.compile("KNM28"))
                if await opcion.count():
                    await opcion.first.click()
                    await pg.wait_for_timeout(3000)
                    elegida = True
                    break
                await pg.keyboard.press("Escape")
        ok("se eligió una montura de la vitrina", elegida)

        await escribir(pg, "Descripción final:", "LENTES + MONTURA KNM28")
        await escribir(pg, "Valor Subtotal ($)", "300000")
        await escribir(pg, "Abono Inicial ($)", "300000")
        await pg.get_by_role(
            "button", name=re.compile("Generar Factura y Órdenes")).first.click()
        await pg.wait_for_timeout(13000)

        cuerpo = await pg.inner_text("body")
        despues = {x["codigo"]: x.get("cantidad")
                   for x in datos_actuales()["inventario"]}
        n_ventas = len(datos_actuales()["ventas_facturacion"])
        movs = [m for m in datos_actuales().get("movimientos_inventario", [])
                if m.get("codigo") == "KNM28"]

        # 1. Lo que sí se podía guardar, se guardó.
        ok("la venta se registró de todas formas", n_ventas == n_ventas_antes + 1,
           f"ventas: {n_ventas_antes} -> {n_ventas}")
        ok("y el stock se descontó", despues.get("KNM28") == (antes.get("KNM28") or 0) - 1,
           f"stock: {antes.get('KNM28')} -> {despues.get('KNM28')}")

        # 2. Lo que no se pudo, se ve.
        print("   lo que dice la pantalla:",
              " | ".join(l.strip() for l in cuerpo.split("\n")
                         if "movimiento de inventario" in l)[:170])
        ok("la pantalla avisa de que el movimiento no se anotó",
           "movimiento de inventario" in cuerpo,
           "el stock cambió y el historial no: eso tiene que decirse")
        ok("y dice que el stock sí quedó bien",
           "stock sí quedó actualizado" in cuerpo or "stock s" in cuerpo)
        ok("el aviso no se lo llevó la recarga de la pantalla",
           "no se pudieron guardar" in cuerpo or "no se pudo guardar" in cuerpo,
           "el panel de fallos vive en la sesión, por eso sigue ahí")

        # 3. Y se puede quitar cuando ya se leyó.
        quitar = pg.get_by_role("button", name=re.compile("Entendido"))
        ok("se puede quitar el aviso una vez leído", await quitar.count() > 0)
        if await quitar.count():
            await quitar.first.click()
            await pg.wait_for_timeout(5000)
            cuerpo2 = await pg.inner_text("body")
            ok("y al quitarlo desaparece",
               "no se pudieron guardar" not in cuerpo2
               and "no se pudo guardar" not in cuerpo2)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "fallo_inventario.png"), full_page=True)
        await nav.close()


# =====================================================================
# 3. El gasto enlazado a un abono de laboratorio
# =====================================================================
# Este es el que toca dinero. Al corregir un abono a un laboratorio, el
# gasto de caja que nació con ese abono se mueve con él. Si ese segundo
# guardado falla, el abono queda corregido y el gasto con el importe
# viejo: la caja deja de cuadrar.
#
# Y lo peor no era el fallo: la función devolvía False tanto cuando no
# había gasto enlazado como cuando el guardado reventaba, así que la
# pantalla decía "Ojo: no tenía gasto enlazado que ajustar" -- una
# frase falsa que daba el problema por resuelto.
async def caso_gasto_del_abono(url):
    async with async_playwright() as p:
        nav, pg, errores = await entrar_app(p, url)
        await pg.get_by_role(
            "button", name=re.compile("Pagos a Laboratorios")).first.click()
        await pg.wait_for_timeout(7000)
        await pg.get_by_role("tab", name=re.compile("Corregir")).first.click()
        await pg.wait_for_timeout(5000)

        await pg.get_by_role("radio", name=re.compile("Un abono")).first.click(force=True)
        await pg.wait_for_timeout(5000)
        # Sin los anulados: el primero de la lista sería uno anulado, que
        # no deja corregir el monto.
        casilla = pg.get_by_role("checkbox", name=re.compile("Ver anulados"))
        if await casilla.count():
            await casilla.first.click(force=True)
            await pg.wait_for_timeout(4000)

        sel = pg.get_by_label("¿Qué abono?", exact=True).locator("visible=true").first
        await sel.click()
        await pg.wait_for_timeout(1200)
        await pg.get_by_role("option").first.click()
        await pg.wait_for_timeout(5000)
        for _ in range(8):
            if not await pg.get_by_role("option").count():
                break
            await pg.keyboard.press("Escape")
            await pg.wait_for_timeout(400)

        antes = datos_actuales()
        pagos_antes = {x["id_pago"]: x for x in antes.get("pagos_laboratorio", [])}
        gastos_antes = {x["id_gasto"]: x for x in antes.get("gastos_caja", [])}

        puesto = await escribir(pg, "Monto corregido ($)", "77000")
        ok("se pudo escribir el monto nuevo del abono", puesto,
           "" if puesto else "no se encontró el campo: la navegación cambió")

        boton = pg.get_by_role("button", name=re.compile("Guardar la corrección"))
        ok("está el botón de guardar", await boton.count() > 0)
        recien = ""
        if await boton.count():
            await boton.first.click()
            # El aviso de la barra se desvanece a los pocos segundos, asi
            # que hay que mirarlo RECIEN pasado el guardado. El panel de
            # fallos, que si se queda, se mira despues.
            await pg.wait_for_timeout(6000)
            recien = await pg.inner_text("body")
            await pg.wait_for_timeout(6000)

        cuerpo = await pg.inner_text("body") + "\n" + recien
        despues = datos_actuales()
        pagos = {x["id_pago"]: x for x in despues.get("pagos_laboratorio", [])}
        gastos = {x["id_gasto"]: x for x in despues.get("gastos_caja", [])}

        # 1. Lo que sí se podía guardar, se guardó.
        corregido = [i for i, pg_ in pagos.items()
                     if pg_.get("monto") == 77000
                     and pagos_antes.get(i, {}).get("monto") != 77000]
        ok("el abono sí quedó corregido", bool(corregido),
           "" if corregido else
           f"ningún abono quedó en 77000; montos: "
           f"{sorted({x.get('monto') for x in pagos.values()})}")

        # 2. El gasto NO se movió -- que es justo lo que hay que avisar.
        if corregido:
            gid = pagos[corregido[0]].get("id_gasto")
            if gid and gid in gastos:
                ok("y el gasto enlazado se quedó como estaba (el fallo provocado)",
                   gastos[gid].get("monto") == gastos_antes.get(gid, {}).get("monto"),
                   f"{gastos_antes.get(gid, {}).get('monto')} -> {gastos[gid].get('monto')}")

        # 3. Y la pantalla lo dice, sin mentir.
        print("   lo que dice la pantalla:",
              " | ".join(l.strip() for l in cuerpo.split("\n")
                         if "gasto" in l.lower())[:220])
        # El aviso tiene que estar en el panel que SE QUEDA, no solo en
        # la barra que se desvanece: esto es dinero que deja de cuadrar
        # y nadie tiene por qué estar mirando la pantalla en ese
        # segundo.
        ok("el aviso de que el gasto NO se ajustó se queda en pantalla",
           "NO se pudo ajustar" in cuerpo,
           "el abono cambió y el gasto no: eso tiene que decirse, y "
           "quedarse dicho")
        ok("y dice que el abono sí quedó guardado",
           "abono SÍ quedó" in cuerpo or "abono sí quedó" in cuerpo)
        ok("y NO dice la mentira de que no había gasto enlazado",
           "no tenía gasto enlazado que ajustar" not in cuerpo,
           "ese era el mensaje que tapaba el fallo")
        ok("dice qué hacer para cuadrar la caja",
           "a mano en Caja" in cuerpo)
        ok("y el fallo queda en el panel de avisos",
           "no se pudieron guardar" in cuerpo or "no se pudo guardar" in cuerpo)

        ok("sin errores de javascript", not errores, str(errores[:2]))
        await pg.screenshot(path=str(S / "fallo_gasto_abono.png"), full_page=True)
        await nav.close()


print("== 1. Guardar las plantillas de WhatsApp falla ==")
with app_corriendo(None, entorno_extra={"FAKE_FALLA": "configuracion:upsert"}) as app:
    asyncio.run(caso_plantillas(app.url))

print("\n== 2. Anotar el movimiento de inventario falla ==")
with app_corriendo(None,
                   entorno_extra={"FAKE_FALLA": "movimientos_inventario:insert"}) as app:
    asyncio.run(caso_inventario(app.url))

print("\n== 3. Mover el gasto enlazado a un abono de laboratorio falla ==")
with app_corriendo("db_lab.json",
                   entorno_extra={"FAKE_FALLA": "gastos_caja:update"}) as app:
    asyncio.run(caso_gasto_del_abono(app.url))

terminar()
