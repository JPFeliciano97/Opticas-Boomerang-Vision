"""
Reimprimir una factura: que es exactamente lo que sale en el papel.

La reimpresion no dibuja la factura como HTML en la pagina: arma un
PDF y lo mete en un visor dentro del componente, con un boton que lo
manda a la impresora. Esta prueba agarra ESE PDF, el mismo que recibe
la impresora, y lo lee:

  · trae las dos copias, cada una en su hoja;
  · no trae nada de la aplicacion (menu, pestañas, botones), que es el
    fallo gordo de imprimir una pantalla en vez de un documento;
  · al pulsar Imprimir se prepara el PDF y NO se manda a imprimir la
    pantalla de la aplicacion.

Un detalle: el boton no llama a window.print(), crea un marco oculto
con el PDF y le manda imprimir a ese marco. Cargar un PDF en un marco
revienta un Chromium sin pantalla (no trae visor de PDF), asi que se
intercepta la creacion del PDF: se comprueba que se creo, de que tipo
y de que tamaño, sin llegar a cargarlo.
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_corriendo, carpeta_salida, exige_navegador,  # noqa: E402
                   fuente_app, marco_de_impresion, ok, pdf_para_imprimir,
                   terminar, texto_de_pdf)

BASE = None
S = carpeta_salida()
PAPEL = S / "papel_reimpresion.pdf"
FACTURA = "F2700"


async def abrir_reimpresion(pg):
    await pg.goto(URL, wait_until="networkidle")
    await pg.wait_for_timeout(9000)
    await pg.get_by_role(
        "button", name=re.compile("Óptica y Facturación")).first.click()
    await pg.wait_for_timeout(5000)
    for t in [t.strip() for t in await pg.get_by_role("tab").all_inner_texts()]:
        if "eimprimir" in t:
            await pg.get_by_role("tab", name=t).click()
            break
    await pg.wait_for_timeout(2500)
    await pg.locator(
        'input[aria-label="N° de Factura o Cédula del paciente:"]'
    ).first.fill(FACTURA)
    await pg.keyboard.press("Enter")
    await pg.wait_for_timeout(8000)


async def main():
    async with async_playwright() as pw:
        nav = await pw.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1400, "height": 1100})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await abrir_reimpresion(pg)

        # --- 1. el visor con el boton de imprimir ---
        marco = await marco_de_impresion(pg)
        ok(f"se encuentra la factura {FACTURA} y sale su visor",
           marco is not None,
           "sin visor no hay nada que imprimir: mira la captura")
        if marco is None:
            await pg.screenshot(path=str(S / "prueba_impresion.png"),
                                full_page=True)
            await nav.close()
            return

        # Aqui NO puede haber un PDF incrustado. Lo hubo, y en Chrome y
        # en Brave salia como un cuadro gris que decia "el navegador
        # bloqueo esta pagina" -- en Firefox se veia bien. El motivo es
        # que este panel vive en el marco de un componente de Streamlit,
        # con origen opaco, y Chromium no deja abrir un PDF desde ahi.
        # Se intento pedirle el enlace a la ventana principal y no
        # basto: Chromium mira el origen de QUIEN CARGA el marco, no el
        # de quien creo el enlace. Asi que no hay vista previa: quedan
        # el boton de descargar y el de imprimir, que son los que se
        # usan.
        ok("no se incrusta ningun PDF dentro del componente",
           await marco.locator("#visor").count() == 0,
           "un PDF aqui dentro sale como un cuadro gris que dice "
           "'bloqueado' en Chrome y en Brave")
        ok("ni ningun otro marco donde pueda salir el cuadro gris",
           await marco.locator("iframe").count() == 0)
        ok("el boton de imprimir sigue ahi, que es lo que se usa",
           await marco.locator("#btnImp").count() > 0)

        # El panel es ahora una barra, no media pantalla: si se queda el
        # alto del visor que ya no existe, abre un hueco en blanco.
        alto = await pg.evaluate(
            """() => {
                 const f = [...document.querySelectorAll('iframe')]
                   .find(x => (x.title || '').indexOf('st.iframe') >= 0
                           || (x.getAttribute('srcdoc') || '').indexOf('btnImp') >= 0);
                 return f ? f.getBoundingClientRect().height : -1;
               }""")
        ok("y no deja un hueco en blanco donde estaba el visor",
           alto < 0 or alto <= 140, f"{alto} px de alto")

        # --- 2. EL PAPEL: el PDF que recibe la impresora ---
        papel = await pdf_para_imprimir(pg, guardar_en=PAPEL)
        ok("el componente lleva dentro el PDF de la factura", bool(papel),
           f"{len(papel or b'')} bytes")
        if papel:
            print(f"  PDF de {len(papel)} bytes -> {PAPEL}")
            ok("el PDF no esta vacio", len(papel) > 5000)

            texto = texto_de_pdf(papel)
            paginas = [h for h in texto.split("\f") if h.strip()]
            print(f"\n  === EN EL PAPEL === {len(paginas)} pagina(s)")
            for i, h in enumerate(paginas, 1):
                cual = ("COPIA CLIENTE" if "COPIA CLIENTE" in h else
                        "COPIA ÓPTICA" if "COPIA ÓPTICA" in h else "¿?")
                print(f"     pagina {i}: {cual}")

            ok("el papel trae la copia del cliente", "COPIA CLIENTE" in texto)
            ok("y la copia de la optica", "COPIA ÓPTICA" in texto)
            ok("sale el numero de la factura",
               FACTURA.lstrip("F") in texto.replace(".", ""),
               f"se busco {FACTURA.lstrip('F')}")
            faltan = [d for d in ("Boomerang Vision", "RX FINAL", "TOTAL")
                      if d not in texto]
            ok("y los apartados de la factura", not faltan, f"faltan: {faltan}")
            colado = [d for d in ("Óptica y Facturación", "Nueva Venta",
                                  "Consultorio", "Descargar", "Cerrar Sesión")
                      if d in texto]
            ok("no se imprime nada de la aplicacion", not colado,
               f"se colo: {colado}")

        # --- 3. el boton manda el PDF, no la pantalla ---
        # Se apunta lo que pasa en la pagina principal y se cambia el
        # PDF por una direccion inofensiva: asi no se carga un PDF en el
        # navegador (lo que lo mataria) pero se ve que se creo.
        await pg.evaluate("""() => {
            window.__print = 0;
            window.print = function () { window.__print++; };
            window.__pdf = null;
            window.URL.createObjectURL = function (b) {
                try { window.__pdf = {tipo: b.type, bytes: b.size}; }
                catch (e) { window.__pdf = {error: String(e)}; }
                return "about:blank"; }; }""")
        await marco.locator("#btnImp").click()
        await pg.wait_for_timeout(3000)

        pdf = await pg.evaluate("window.__pdf")
        veces = await pg.evaluate("window.__print || 0")
        creado = await pg.evaluate(
            '!!document.getElementById("bv-pdf-imprimir")')
        print(f"\n  lo que se manda a imprimir: {pdf}")
        print(f"  mensaje del boton: "
              f"{(await marco.locator('#nota').inner_text())[:70]}")

        ok("al pulsar Imprimir se prepara un PDF",
           isinstance(pdf, dict) and pdf.get("tipo") == "application/pdf",
           str(pdf))
        ok("el marco de impresion se crea en la pagina principal", creado,
           "si se creara dentro del componente, la pagina no podria imprimirlo")
        ok("NO se manda a imprimir la pantalla de la aplicacion", veces == 0,
           f"print() de la pagina: {veces}")

        # --- 4. la aplicacion no se descuadro con el CSS de la factura ---
        pie = await pg.evaluate("""() => {
            const b = document.querySelector('[data-testid="stSidebar"]');
            return { menu: !!b && b.offsetHeight > 100,
                     ancho: document.body.scrollWidth,
                     ventana: window.innerWidth }; }""")
        print(f"  la aplicacion sigue en pie: {pie}")
        ok("el menu lateral sigue en pie", pie["menu"], str(pie))
        ok("la pagina no se desborda a lo ancho",
           pie["ancho"] <= pie["ventana"] + 2, str(pie))
        ok("sin errores de javascript", not errores, str(errores[:2]))

        await pg.screenshot(path=str(S / "prueba_impresion.png"), full_page=True)
        await nav.close()


with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()
