"""Facturas por pagar: un boton por laboratorio que deja ver solo las suyas."""
import asyncio, re, sys
from playwright.async_api import async_playwright



import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import (app_lista, abrir_navegador, app_corriendo, base_actual, carpeta_salida,  # noqa: E402,F401
                   celdas, datos_actuales, entrar, exige_navegador, ok,
                   quieta, terminar)

BASE = "db_lab.json"
CHROME = exige_navegador()
S = str(carpeta_salida())

async def tarjetas(pg):
    """Los laboratorios de las facturas listadas abajo."""
    return await pg.evaluate("""() => {
      const out = [];
      document.querySelectorAll('[data-testid="stMarkdownContainer"] strong')
              .forEach(e => { const t = (e.innerText||'').trim();
                 if (t && t === t.toUpperCase() && t.length > 3 && !t.includes('$')) out.push(t); });
      return out;
    }""")

async def main():
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=CHROME, args=["--no-sandbox","--headless=new"])
        pg = await (await nav.new_context(viewport={"width":1500,"height":1250})).new_page()
        err=[]; pg.on("pageerror", lambda e: err.append(str(e)))
        await pg.goto(URL, wait_until="networkidle"); await app_lista(pg)
        if await pg.get_by_label("Usuario").count():
            await pg.get_by_label("Usuario").fill("admin"); await pg.get_by_label("Contraseña").fill("admin")
            await pg.get_by_role("button", name=re.compile("Ingresar|Entrar")).first.click(); await quieta(pg)
        await pg.get_by_role("button", name=re.compile("Pagos a Laboratorios")).first.click()
        await quieta(pg)
        # Con el CI cargado (tres pruebas a la vez), la página puede seguir
        # dibujándose después de quedar quieta: se espera a la fila de
        # botones, que va justo encima de las facturas.
        try:
            await pg.get_by_role("radio").first.wait_for(state="visible", timeout=30000)
        except Exception:
            pass
        cuerpo = await pg.inner_text("body")

        print("\n== los botones ==")
        ok("hay una fila de botones por laboratorio", "Ver solo un laboratorio" in cuerpo)
        botones = [t.strip() for t in await pg.get_by_role("radio").all_inner_texts()]
        botones = [b for b in botones if b]
        print(f"  botones: {botones}")
        ok("hay un botón «Todos»", any(b == "Todos" for b in botones))
        ok("y uno por cada laboratorio con deuda", len(botones) >= 3, str(botones))
        ok("cada botón trae su saldo", any("$" in b for b in botones), str(botones[:3]))

        antes = await tarjetas(pg)
        labs_antes = set(antes)
        print(f"  laboratorios listados sin filtrar: {sorted(labs_antes)}")
        ok("sin filtrar se ven varios laboratorios", len(labs_antes) >= 2, str(labs_antes))

        print("\n== al pulsar uno, solo salen sus facturas ==")
        objetivo = next(b for b in botones if b != "Todos")
        lab = objetivo.split("·")[0].strip()
        await pg.get_by_role("radio", name=re.compile(re.escape(objetivo))).first.click(force=True)
        await quieta(pg)
        despues = await tarjetas(pg)
        labs_despues = set(despues)
        print(f"  tras pulsar «{lab}»: {sorted(labs_despues)}")
        ok(f"solo quedan facturas de {lab}",
           bool(labs_despues) and labs_despues <= {lab},
           f"{sorted(labs_despues)} — esperado solo {lab}")
        cuerpo2 = await pg.inner_text("body")
        ok("dice cuántas son y cuánto se le debe",
           f"de **{lab}**".replace("**","") in cuerpo2.replace("**","")
           or (lab in cuerpo2 and "debes" in cuerpo2))

        print("\n== volver a todos ==")
        await pg.get_by_role("radio", name=re.compile("^Todos$")).first.click(force=True)
        await quieta(pg)
        ok("vuelven a verse todos", set(await tarjetas(pg)) == labs_antes,
           str(sorted(set(await tarjetas(pg)))))
        await pg.screenshot(path=f"{S}/pendientes_filtro.png", full_page=True)
        ok("sin errores de javascript", not err, str(err[:2]))
        await nav.close()
with app_corriendo(BASE) as app:
    URL = app.url
    asyncio.run(main())
terminar()