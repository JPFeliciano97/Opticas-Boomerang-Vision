"""
Cuánto le cuesta a cada pantalla cada clic: consultas a la base y tiempo.

Streamlit vuelve a correr TODO el código del módulo abierto en cada clic
(y todas sus pestañas a la vez). Lo que pesa en producción es cuántas
veces se va a Supabase en cada una de esas pasadas: cada consulta es una
ida y vuelta por internet. Aquí la base es un archivo local, así que los
milisegundos medidos NO son los de producción, pero el número de
consultas sí lo es.

Por módulo se mide:
  · al entrar (primera vez, con la caché vacía);
  · en un clic cualquiera después (lo que se paga una y otra vez);
y dos acciones de Nueva Venta: escribir la cédula y escribir el subtotal.

    python3 pruebas/visual/tiempos.py [archivo_salida.json] [base.json]

Con la base de prueba (19 ventas) cualquier cálculo parece rápido: para
medir en serio, pásale una base con el volumen de producción (miles de
ventas y gastos, con datos inventados).

Escribe además, por consulta repetida, la línea de app.py que la pide.
"""
import asyncio
import collections
import json
import pathlib
import re
import sys
import tempfile

AQUI = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI.parent / "arnes"))
from comun import app_corriendo, entrar, exige_navegador, quieta  # noqa: E402

from playwright.async_api import async_playwright  # noqa: E402

MODULOS = ["Consultorio", "Óptica y Facturación", "Caja", "Control de Trabajos",
           "Pagos a Laboratorios", "Inventario", "Analítica", "CRM", "Dirección Científica",
           "Configuración"]
# Cuánto tardó el código en el servidor en cada vuelta (lo anota
# arnes/servidor.py): sin la red de por medio, es el cálculo puro.
PERF = pathlib.Path(tempfile.mkdtemp(prefix="bv-perf-")) / "perf.tsv"


def leer(registro):
    if not registro.exists():
        return []
    filas = [l.split("\t") for l in registro.read_text(encoding="utf-8").splitlines() if l]
    registro.write_text("", encoding="utf-8")
    return filas


async def medir(pg, registro, accion):
    leer(registro)
    leer(PERF)
    await accion()
    ms = await quieta(pg)
    filas = leer(registro)
    vueltas = [float(f[1]) for f in leer(PERF) if len(f) > 1]
    lecturas = [f for f in filas if f[0] == "select"]
    return {"ms": ms, "servidor_ms": int(1000 * sum(vueltas)), "vueltas": len(vueltas),
            "consultas": len(filas), "lecturas": len(lecturas),
            "por_linea": collections.Counter(f"{f[1]} ({f[2]})" for f in filas).most_common(8)}


async def main(url, registro, salida):
    res = {}
    async with async_playwright() as p:
        nav = await p.chromium.launch(executable_path=exige_navegador())
        pg = await nav.new_page(viewport={"width": 1440, "height": 900})
        await entrar(pg, url)
        for m in MODULOS:
            boton = pg.get_by_role("button", name=re.compile(re.escape(m))).first
            if not await boton.count():
                continue
            entrada = await medir(pg, registro, boton.click)
            # Un clic que no cambia nada (volver a tocar el mismo módulo):
            # es lo que se paga en cada interacción dentro de la pantalla.
            otra = await medir(pg, registro, boton.click)
            res[m] = {"al_entrar": entrada, "cada_clic": otra}
            print(f"{m:24s} entrar: {entrada['consultas']:3d} consultas {entrada['ms']:5d} ms"
                  f" · cada clic: {otra['consultas']:3d} consultas {otra['ms']:5d} ms"
                  f" (servidor {otra['servidor_ms']:5d} ms)")

        # Dos acciones de Nueva Venta, la pantalla que más se usa.
        await pg.get_by_role("button", name=re.compile("Óptica y Facturación")).first.click()
        await quieta(pg)
        caja = pg.get_by_label("🔍 Buscar paciente (cédula o nombre):")

        async def cedula():
            await caja.fill("1000000000")
            await caja.press("Enter")
        res["Nueva Venta · cédula"] = await medir(pg, registro, cedula)

        sub = pg.get_by_label("Valor Subtotal ($)", exact=True)

        async def subtotal():
            await sub.first.fill("300000")
            await sub.first.press("Tab")
        res["Nueva Venta · subtotal"] = await medir(pg, registro, subtotal)
        for k in ("Nueva Venta · cédula", "Nueva Venta · subtotal"):
            r = res[k]
            print(f"{k:24s} {r['consultas']:3d} consultas {r['ms']:5d} ms")
        await nav.close()

    salida.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nDetalle por línea en {salida}")


if __name__ == "__main__":
    salida = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(
        tempfile.mkdtemp(prefix="bv-tiempos-")) / "tiempos.json"
    registro = pathlib.Path(tempfile.mkdtemp(prefix="bv-consultas-")) / "consultas.tsv"
    base = sys.argv[2] if len(sys.argv) > 2 else None
    with app_corriendo(base, entorno_extra={"CONTAR_CONSULTAS": str(registro),
                                            "PERF_LOG": str(PERF)}) as app:
        asyncio.run(main(app.url, registro, salida))
