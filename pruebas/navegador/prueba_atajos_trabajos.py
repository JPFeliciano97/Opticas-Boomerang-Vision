"""
Barra lateral: lo de los trabajos que pide algo hoy, a un toque.

En db_demo hay tres trabajos recibidos en la óptica sin aviso (F2702,
F2706, F2710). La barra lateral dice «📣 3 listas sin avisar», y al
tocarlo abre Control de Trabajos con ese filtro puesto. Lo que se entrega
hoy y lo atrasado salen solo si hay (se cuentan con la misma regla).
"""
import asyncio
import pathlib
import re
import sys

from playwright.async_api import async_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))
from comun import (DATOS, app_corriendo, datos_actuales, entrar,  # noqa: E402
                   exige_navegador, ok, quieta, terminar)
from nucleo.formato import estado_entrega  # noqa: E402


async def main(url):
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1500, "height": 1400})
        errores = []
        pg.on("pageerror", lambda e: errores.append(str(e)))
        await entrar(pg, url)
        barra = pg.locator('[data-testid="stSidebar"]')
        atajo = barra.get_by_role("button", name=re.compile("listas sin avisar"))
        ok("la barra lateral dice cuántas listas faltan por avisar",
           await atajo.count() == 1 and "3 listas sin avisar" in await atajo.inner_text(),
           await atajo.inner_text() if await atajo.count() else "no está")
        _act = [t for t in datos_actuales()["ventas_facturacion"]
                if not str(t["numero_factura"]).startswith(("MEN-", "LEG-"))
                and t.get("estado") != "ANULADA" and t.get("estado_lab") != "Entregado"]
        _n_atr = sum(1 for t in _act if estado_entrega(t.get("fecha_entrega"))[0] == "atrasado")
        _atr = barra.get_by_role("button", name=re.compile("atrasada"))
        ok("y las atrasadas, si hay", (await _atr.count() == 1) == bool(_n_atr)
           and (not _n_atr or f"{_n_atr} atrasada" in await _atr.inner_text()), f"{_n_atr}")
        await atajo.click()
        await quieta(pg)
        _wa = await pg.eval_on_selector_all(
            "[class*=st-key-wa_listo_]", "els => els.map(e => [...e.classList].find(c => c.startsWith('st-key-wa_listo_')))")
        ok("al tocarlo abre Control de Trabajos con ese filtro",
           sorted(_wa) == ["st-key-wa_listo_F2702", "st-key-wa_listo_F2706", "st-key-wa_listo_F2710"],
           str(_wa))

        ok("ningún error de Streamlit en pantalla",
           await pg.locator('[data-testid="stException"]').count() == 0)
        ok("sin errores de javascript", not errores, str(errores[:2]))
        await nav.close()
    terminar()


if __name__ == "__main__":
    with app_corriendo(DATOS / "db_demo.json") as app:
        asyncio.run(main(app.url))
