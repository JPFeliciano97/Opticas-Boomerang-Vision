#!/usr/bin/env python3
"""
Lanza las pruebas del sistema.

    python3 pruebas/ejecutar.py                 todas
    python3 pruebas/ejecutar.py --unitarias     solo las rapidas (segundos)
    python3 pruebas/ejecutar.py --navegador     solo las del navegador
    python3 pruebas/ejecutar.py -k factura      solo las que tengan "factura"
    python3 pruebas/ejecutar.py --lista         ver que hay, sin ejecutar

Cada prueba es un programa suelto que se puede ejecutar a mano:

    python3 pruebas/unitarias/prueba_nombres.py

Resultado de cada una:
    PASA          todo bien
    FALLA         hay algo roto (y se imprime que)
    NO SE PUDO    no llego a probarse (falta el navegador, falta una
                  libreria...). Cuenta como problema, no como aprobado.
"""
import argparse
import concurrent.futures
import os
import pathlib
import shutil
import subprocess
import sys
import time

PRUEBAS = pathlib.Path(__file__).resolve().parent
RAIZ = PRUEBAS.parent
ARNES = PRUEBAS / "arnes"

PASA, FALLA, NO_SE_PUDO = "PASA", "FALLA", "NO SE PUDO"
VERDE, ROJO, AMBAR, GRIS, FIN = "\033[32m", "\033[31m", "\033[33m", "\033[90m", "\033[0m"


def interprete():
    """
    El primer python que tenga lo que hace falta.

    En esta maquina conviven varios y no todos tienen streamlit, asi
    que no vale con el que lanzo este archivo.
    """
    puesto = os.environ.get("PRUEBAS_PYTHON")
    if puesto:
        return puesto
    prueba = "import streamlit, pandas"
    candidatos = [sys.executable, "python3.13", "python3.12", "python3.11",
                  "python3"]
    for c in candidatos:
        ruta = c if os.path.sep in c else shutil.which(c)
        if not ruta:
            continue
        r = subprocess.run([ruta, "-c", prueba], capture_output=True)
        if r.returncode == 0:
            return ruta
    return sys.executable


def listar(solo=None, patron=None):
    carpetas = []
    if solo in (None, "unitarias"):
        carpetas.append(PRUEBAS / "unitarias")
    if solo in (None, "navegador"):
        carpetas.append(PRUEBAS / "navegador")
    salida = []
    for carpeta in carpetas:
        for f in sorted(carpeta.glob("prueba_*.py")):
            if patron and patron.lower() not in f.stem.lower():
                continue
            salida.append(f)
    return salida


def correr(python, ruta, tiempo_max):
    entorno = dict(os.environ)
    entorno["PYTHONPATH"] = str(ARNES) + os.pathsep + entorno.get("PYTHONPATH", "")
    entorno.setdefault("PYTHONUNBUFFERED", "1")
    t0 = time.time()
    try:
        r = subprocess.run([python, str(ruta)], cwd=str(RAIZ), env=entorno,
                           capture_output=True, text=True, timeout=tiempo_max)
        codigo, salida = r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired as e:
        codigo = 2
        salida = ((e.stdout or "") if isinstance(e.stdout, str)
                  else (e.stdout or b"").decode("utf-8", "replace"))
        salida += f"\nNO SE PUDO PROBAR: paso de {tiempo_max} segundos"
    estado = {0: PASA, 1: FALLA}.get(codigo, NO_SE_PUDO)
    return estado, salida, time.time() - t0


def main():
    p = argparse.ArgumentParser(add_help=True, description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--unitarias", action="store_true", help="solo las rapidas")
    p.add_argument("--navegador", action="store_true", help="solo las del navegador")
    p.add_argument("-k", dest="patron", help="solo las que contengan este texto")
    p.add_argument("--lista", action="store_true", help="listar sin ejecutar")
    p.add_argument("--a-la-vez", type=int, default=3,
                   help="cuantas pruebas de navegador a la vez (por defecto 3)")
    p.add_argument("--tiempo-max", type=int, default=600,
                   help="segundos antes de dar una prueba por colgada")
    p.add_argument("--callado", action="store_true",
                   help="imprimir el detalle solo de las que fallan")
    args = p.parse_args()

    solo = "unitarias" if args.unitarias and not args.navegador else (
        "navegador" if args.navegador and not args.unitarias else None)
    pruebas = listar(solo, args.patron)
    if not pruebas:
        print("No hay pruebas que encajen con eso.")
        return 1

    if args.lista:
        for f in pruebas:
            print(f"  {f.parent.name}/{f.name}")
        print(f"\n{len(pruebas)} pruebas")
        return 0

    python = interprete()
    print(f"{GRIS}python: {python}{FIN}")
    print(f"{GRIS}app:    {RAIZ / 'app.py'}{FIN}")
    print(f"{len(pruebas)} pruebas\n")

    resultados = {}
    detalles = {}

    def anota(f, estado, salida, segundos):
        resultados[f] = (estado, segundos)
        detalles[f] = salida
        color = {PASA: VERDE, FALLA: ROJO, NO_SE_PUDO: AMBAR}[estado]
        print(f"  {color}{estado:<10}{FIN} {f.parent.name}/{f.name:<34} "
              f"{GRIS}{segundos:5.1f}s{FIN}", flush=True)

    unitarias = [f for f in pruebas if f.parent.name == "unitarias"]
    navegador = [f for f in pruebas if f.parent.name == "navegador"]

    for f in unitarias:
        anota(f, *correr(python, f, args.tiempo_max))

    if navegador:
        # Cada una levanta su propia app en un puerto libre, asi que
        # pueden ir en paralelo sin pisarse.
        with concurrent.futures.ThreadPoolExecutor(
                max_workers=max(1, args.a_la_vez)) as pool:
            tareas = {pool.submit(correr, python, f, args.tiempo_max): f
                      for f in navegador}
            for tarea in concurrent.futures.as_completed(tareas):
                anota(tareas[tarea], *tarea.result())

    fallan = [f for f, (e, _) in resultados.items() if e == FALLA]
    saltadas = [f for f, (e, _) in resultados.items() if e == NO_SE_PUDO]

    for f in (fallan + saltadas) if args.callado else pruebas:
        estado, _ = resultados[f]
        if args.callado or estado != PASA:
            print(f"\n{'=' * 72}\n{estado}: {f.parent.name}/{f.name}\n{'=' * 72}")
            print(detalles[f].strip()[-3000:])

    total = len(resultados)
    pasan = total - len(fallan) - len(saltadas)
    print(f"\n{'-' * 72}")
    print(f"  {VERDE}{pasan} pasan{FIN}"
          + (f"   {ROJO}{len(fallan)} fallan{FIN}" if fallan else "")
          + (f"   {AMBAR}{len(saltadas)} sin probar{FIN}" if saltadas else "")
          + f"   de {total}")
    for f in fallan:
        print(f"    {ROJO}FALLA{FIN} {f.parent.name}/{f.name}")
    for f in saltadas:
        print(f"    {AMBAR}NO SE PUDO{FIN} {f.parent.name}/{f.name}")
    return 1 if (fallan or saltadas) else 0


if __name__ == "__main__":
    sys.exit(main())
