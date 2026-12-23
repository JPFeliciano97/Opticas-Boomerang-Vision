"""
🔎 Historial › buscar a un paciente aunque no se escriba exacto.

Lo exacto (documento o celular completos, todas las palabras del nombre)
sale como siempre, y si es uno solo se abre directo. Además, ahora:
  · un nombre mal escrito, en otro orden o a medias encuentra a la
    persona, en una lista de «parecidos» del más al menos parecido,
    cada uno con su porcentaje y por qué se parece;
  · un trozo del documento o del celular, o el documento con una cifra
    mal tecleada, también;
  · si hay una coincidencia exacta, se abre y los parecidos quedan a
    mano en un desplegable, por si era otra persona;
  · «Ver» abre el historial del que se elija.
  · En Nueva Venta, sin cédula: los atendidos hoy en el consultorio sin
    venta salen a un toque; y con letras se busca por el nombre.
Los nombres y números son inventados.
"""
import asyncio
import datetime
import json
import pathlib
import re
import sys
import tempfile

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import DATOS, app_corriendo, entrar, exige_navegador, ok, quieta, terminar  # noqa: E402

PANEL = ".st-key-bv_flotante_abierto, .st-key-bv_flotante_cerrado"


def base(carpeta):
    db = json.loads((DATOS / "db_demo.json").read_text(encoding="utf-8"))
    db["pacientes"] += [
        {"documento": "1033445566", "nombre_completo": "MARIA ALEJANDRA RODRIGUEZ GOMEZ",
         "celular": "3117654321", "habeas_data": True},
        {"documento": "52998877", "nombre_completo": "KAREN LOPEZ QUINTERO",
         "celular": "3159990000", "habeas_data": True},
    ]
    db["registro_legado"] += [
        {"id": 77001, "hoja": "TRABAJOS 2021", "numero_factura": "LEG-77001", "numero_origen": "77001",
         "fecha": "2021-05-05", "nombre": "JHON JAIRO PEÑA", "nombre_norm": "JHON JAIRO PENA",
         "cedula": None, "celular": "3104445566", "celular_norm": "3104445566",
         "descripcion": "MONTURA Y LENTES", "formula": "OD:-1,00 OI:-1,00", "estado": "ENTREGADO"},
    ]
    # KAREN se atendió hoy y aún no compra.
    ahora = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5)))
    db["historias_clinicas"].append(dict(
        db["historias_clinicas"][0], id_consulta=99001, paciente_documento="52998877",
        fecha=ahora.replace(hour=9, minute=15, second=0, microsecond=0).isoformat(),
        nombre_legado=None, celular_legado=None))
    ruta = pathlib.Path(carpeta) / "buscar.json"
    ruta.write_text(json.dumps(db, ensure_ascii=False), encoding="utf-8")
    return ruta


async def buscar(pg, texto):
    caja = pg.locator(PANEL).get_by_role("textbox").first
    await caja.fill(texto)
    await caja.press("Enter")
    await quieta(pg)
    await pg.locator(PANEL).get_by_role("button", name=re.compile("^Buscar$")).first.click()
    await quieta(pg)
    return await pg.locator(PANEL).inner_text()


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1100})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        await pg.locator(PANEL).get_by_role("button").first.click()
        await quieta(pg)

        print("== nombres mal escritos, desordenados o a medias ==")
        t = await buscar(pg, "rodriges gomes alejandra")
        ok("«rodriges gomes alejandra» no es exacto, pero trae a MARIA ALEJANDRA RODRIGUEZ GOMEZ",
           "No hay coincidencia exacta" in t and "MARIA ALEJANDRA RODRIGUEZ GOMEZ" in t, t[-400:])
        ok("y dice por qué se parece", "se escribió RODRIGES, está como RODRIGUEZ" in t, t[-400:])
        ok("con su porcentaje de parecido", re.search(r"≈ \d+ % parecido", t.replace("**", "")) is not None)
        t = await buscar(pg, "caren lopes")
        ok("«caren lopes» (C por K, S por Z) trae a KAREN LOPEZ QUINTERO",
           "KAREN LOPEZ QUINTERO" in t, t[-300:])
        t = await buscar(pg, "john pena")
        ok("«john pena» trae a JHON JAIRO PEÑA, del cuaderno viejo (sin ficha)",
           "JHON JAIRO PEÑA" in t, t[-300:])
        t = await buscar(pg, "alej rodr")
        ok("«alej rodr» (a medias) trae a MARIA ALEJANDRA", "MARIA ALEJANDRA RODRIGUEZ GOMEZ" in t)

        print("\n== documento y celular en parte o con una cifra mal ==")
        t = await buscar(pg, "7654321")
        ok("los últimos 7 del celular", "MARIA ALEJANDRA RODRIGUEZ GOMEZ" in t
           and "el celular termina en 7654321" in t, t[-300:])
        t = await buscar(pg, "1033445567")
        ok("el documento con la última cifra mal", "MARIA ALEJANDRA RODRIGUEZ GOMEZ" in t
           and "1 cifra distinta" in t, t[-300:])
        t = await buscar(pg, "033445")
        ok("un trozo del medio del documento", "el documento contiene 033445" in t, t[-300:])

        print("\n== lo exacto se abre directo, con los parecidos a mano ==")
        t = await buscar(pg, "52998877")
        ok("el documento exacto abre la ficha directo", "KAREN LOPEZ QUINTERO" in t
           and "Se encontraron" not in t, t[-300:])

        print("\n== elegir un parecido abre su historial ==")
        await buscar(pg, "rodriges gomes alejandra")
        n_resultados = await pg.locator(PANEL).get_by_role("button", name="Ver").count()
        await pg.locator(PANEL).get_by_role("button", name="Ver").first.click()
        await quieta(pg)
        t = await pg.locator(PANEL).inner_text()
        ok("«Ver» muestra a quién se abrió y por qué salió",
           "Mostrando: MARIA ALEJANDRA RODRIGUEZ GOMEZ" in t.replace("**", "") and "parecido:" in t,
           t[:400])
        ok("con su documento en el historial", "1033445566" in t)
        ok("y se puede volver a la lista si había más de uno (con uno solo, no hace falta)",
           await pg.locator(PANEL).get_by_role(
               "button", name=re.compile("Ver los demás resultados")).count() == (1 if n_resultados > 1 else 0),
           f"resultados: {n_resultados}")
        t = await buscar(pg, "quintro")
        n = await pg.locator(PANEL).get_by_role("button", name="Ver").count()
        ok("una sola palabra con una letra de menos («quintro») trae la lista de parecidos",
           n >= 1 and "KAREN LOPEZ QUINTERO" in t and "está como QUINTERO" in t, f"{n} resultados")

        # Con Enter basta, sin pulsar «Buscar».
        caja = pg.locator(PANEL).get_by_role("textbox").first
        await caja.fill("caren lopes")
        await caja.press("Enter")
        await quieta(pg)
        ok("con Enter basta para buscar, sin pulsar «Buscar»",
           "KAREN LOPEZ QUINTERO" in await pg.locator(PANEL).inner_text())

        print("\n== una cédula con una cifra mal, en Nueva Venta y en el Consultorio ==")
        await pg.locator(PANEL).get_by_role("button", name="✕").first.click()
        await quieta(pg)
        lateral = pg.locator('[data-testid="stSidebar"]')
        await lateral.get_by_role("button", name=re.compile("Óptica y Facturación")).click()
        await quieta(pg)
        caja = pg.get_by_label("🔍 Buscar paciente (cédula o nombre):")
        hoy_btn = pg.locator(".st-key-nv_hoy_52998877 button")
        ok("Nueva Venta, sin escribir nada: el atendido hoy en el consultorio, a un toque",
           await hoy_btn.count() == 1 and "KAREN LOPEZ QUINTERO · 09:15" in await hoy_btn.inner_text(),
           await pg.locator(".st-key-nv_atendidos_hoy").inner_text()
           if await pg.locator(".st-key-nv_atendidos_hoy").count() else "sin atendidos")
        await hoy_btn.click()
        await quieta(pg)
        ok("al tocarlo, queda su cédula en el buscador", await caja.input_value() == "52998877")
        await caja.fill("rodriguez maria")
        await caja.press("Enter")
        await quieta(pg)
        por_nombre = pg.locator(".st-key-nv_nom_1033445566 button")
        ok("con letras busca por el nombre, en cualquier orden", await por_nombre.count() == 1
           and "solo debe contener números" not in await pg.inner_text('[data-testid="stMain"]'))
        await por_nombre.click()
        await quieta(pg)
        ok("y al elegirlo queda su cédula", await caja.input_value() == "1033445566")
        await caja.fill("zzzqqq")
        await caja.press("Enter")
        await quieta(pg)
        ok("un nombre que no está lo dice", "No hay ningún paciente con" in await pg.inner_text('[data-testid="stMain"]'))
        await caja.fill("1033445567")
        await caja.press("Enter")
        await quieta(pg)
        sugerida = pg.get_by_role("button", name=re.compile("MARIA ALEJANDRA RODRIGUEZ GOMEZ · 1033445566"))
        ok("Nueva Venta: la cédula no existe, y sugiere la ficha con una cifra distinta",
           "documento casi igual" in await pg.inner_text('[data-testid="stMain"]')
           and await sugerida.count() == 1)
        if await sugerida.count():
            await sugerida.click()
            await quieta(pg)
        ok("al elegirla, queda puesta en el buscador", await caja.input_value() == "1033445566")

        await lateral.get_by_role("button", name=re.compile("Consultorio")).click()
        await quieta(pg)
        cargar = pg.get_by_label("🔍 Cargar paciente existente (cédula o nombre):")
        await cargar.fill("1033445567")
        await cargar.press("Enter")
        await quieta(pg)
        await pg.locator('[data-testid="stMain"]').get_by_role("button", name="Buscar").first.click()
        await quieta(pg)
        sugerida = pg.get_by_role("button", name=re.compile("MARIA ALEJANDRA RODRIGUEZ GOMEZ · 1033445566"))
        ok("Consultorio: no la encuentra, y sugiere la ficha con una cifra distinta",
           await sugerida.count() == 1)
        if await sugerida.count():
            await sugerida.click()
            await quieta(pg)
        ok("al elegirla, carga su ficha en Admisión",
           await pg.get_by_label("Documento *").input_value() == "1033445566"
           and await pg.get_by_label("Nombre Completo *").input_value() == "MARIA ALEJANDRA RODRIGUEZ GOMEZ")
        # Sin la cédula, por el nombre.
        await cargar.fill("quintero karen")
        await cargar.press("Enter")
        await quieta(pg)
        await pg.locator('[data-testid="stMain"]').get_by_role("button", name="Buscar").first.click()
        await quieta(pg)
        por_nombre = pg.locator(".st-key-cons_usar_doc_52998877 button")
        ok("Consultorio: con letras busca por el nombre y la ofrece",
           await por_nombre.count() == 1
           and "en el nombre: elige el que es" in await pg.inner_text('[data-testid="stMain"]'))
        if await por_nombre.count():
            await por_nombre.click()
            await quieta(pg)
        ok("al elegirla, carga su ficha",
           await pg.get_by_label("Documento *").input_value() == "52998877")
        print("\n== CRM › Directorio ==")
        await lateral.get_by_role("button", name=re.compile("CRM")).click()
        await quieta(pg)
        # La ficha cargada en Admisión cuenta como algo sin guardar: la app
        # pregunta antes de salir del Consultorio.
        salir = pg.get_by_role("button", name=re.compile("Salir sin guardar"))
        if await salir.count():
            await salir.click()
            await quieta(pg)
        await pg.get_by_role("tab", name=re.compile("Directorio")).click()
        await quieta(pg)
        filtro = pg.get_by_label("🔍 Filtrar por nombre o cédula:")

        async def filas_directorio():
            return await pg.evaluate("""() => Array.from(document.querySelectorAll('[data-testid="stDataFrame"]'))
                .filter(g => g.getBoundingClientRect().height > 10)
                .flatMap(g => Array.from(g.querySelectorAll('[role="row"]')).map(f =>
                    Array.from(f.querySelectorAll('[role="gridcell"]')).map(x => x.innerText).join(' ¦ ')))
                .filter(x => x)""")

        await filtro.fill("maria gomez")
        await filtro.press("Enter")
        await quieta(pg)
        filas = await filas_directorio()
        ok("«maria gomez» (palabras sueltas, otro orden) halla a MARIA ALEJANDRA RODRIGUEZ GOMEZ",
           any("MARIA ALEJANDRA RODRIGUEZ GOMEZ" in f for f in filas), str(filas[:3]))
        await filtro.fill("rodriges alejandra")
        await filtro.press("Enter")
        await quieta(pg)
        filas = await filas_directorio()
        ok("con el apellido mal escrito, dice que no hay exacto y trae el parecido",
           "Estos se parecen" in await pg.inner_text('[data-testid="stMain"]')
           and any("MARIA ALEJANDRA RODRIGUEZ GOMEZ" in f for f in filas), str(filas[:3]))

        print("\n== Control de Trabajos: por nombre o cédula, no solo por factura ==")
        await lateral.get_by_role("button", name=re.compile("Control de Trabajos")).click()
        await quieta(pg)
        caja_t = pg.get_by_label(re.compile("Buscar por N° Factura"))

        async def trabajos(texto):
            await caja_t.fill(texto)
            await caja_t.press("Enter")
            await quieta(pg)
            return await pg.inner_text('[data-testid="stMain"]')

        t = await trabajos("gomez maria")
        ok("por el nombre, en otro orden, sale el trabajo de MARIA GOMEZ (F2700)",
           "F2700" in t and "MARIA GOMEZ" in t, t[-300:])
        t = await trabajos("1000000003")
        ok("por la cédula, aunque el trabajo ya se entregó (se busca en todos los estados)",
           "F2703" in t and "LUIS MEJIA" in t, t[-300:])
        t = await trabajos("mria gomez")
        ok("con el nombre mal escrito, avisa y trae los trabajos de la paciente parecida",
           "No hay trabajos con" in t and "F2700" in t, t[-400:])
        await caja_t.fill("")
        await caja_t.press("Enter")
        await quieta(pg)

        await pg.locator(PANEL).get_by_role("button").first.click()
        await quieta(pg)

        t = await buscar(pg, "zzqxw")
        ok("algo que no se parece a nadie lo dice claro", "ni nada que se le parezca" in t, t[-200:])
        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as carpeta:
        with app_corriendo(base(carpeta)) as app:
            asyncio.run(main(app.url))
    terminar()
