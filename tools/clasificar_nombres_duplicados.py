#!/usr/bin/env python3
"""
Clasifica las cédulas bajo las que aparecen varios nombres distintos.

Hay documentos con historia clínica bajo los que figuran dos o más
nombres. Pueden ser dos cosas muy distintas:

  · el mismo nombre escrito de dos maneras (un apellido que en una
    historia está y en otra no, una letra de más), o
  · personas distintas con la cédula arrastrada al importar el Excel
    -- eso ya se vio: tres personas bajo un documento.

La diferencia importa porque el nombre de la FICHA manda sobre el de la
historia en el CRM: si se le pone a la ficha el nombre equivocado,
empieza a tapar el correcto en todas las pantallas.

Este script usa la MISMA función que usa la aplicación para decidir si
dos nombres son la misma persona (`nombres_son_la_misma_persona`, en
nucleo/nombres.py) y escribe su veredicto en la columna `decision` de
`revision_nombres_duplicados`:

    misma_persona       -> la fase 24 le crea la ficha
    por_decidir         -> lo decide una persona, no un script

La regla que aplica esa función perdona letras de MÁS o de MENOS, pero
NO letras cambiadas, justo para no juntar a dos hermanas con el mismo
celular. Es estricta a propósito: cuando dice que son la misma, lo son.

    python3 tools/clasificar_nombres_duplicados.py            # ver
    python3 tools/clasificar_nombres_duplicados.py --escribir  # guardar

Necesita SUPABASE_URL y SUPABASE_KEY (del .env o del entorno).
"""
import itertools
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from nucleo.nombres import nombres_son_la_misma_persona  # noqa: E402

SEPARADOR = " | "


def decidir(nombres):
    """
    'misma_persona' si TODOS los nombres son la misma persona entre sí;
    'por_decidir' en cualquier otro caso.

    Se comparan todas las parejas, no solo las consecutivas: con tres
    nombres, que A y B sean la misma y B y C también no garantiza que A
    y C lo sean.
    """
    limpios = sorted({n.strip().upper() for n in nombres if n and n.strip()})
    if len(limpios) < 2:
        return "misma_persona"
    if all(nombres_son_la_misma_persona(a, b)
           for a, b in itertools.combinations(limpios, 2)):
        return "misma_persona"
    return "por_decidir"


def main():
    escribir = "--escribir" in sys.argv
    try:
        from supabase import create_client
    except ImportError:
        sys.exit("Falta la librería supabase: pip install -r requirements.txt")
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass

    url, clave = os.environ.get("SUPABASE_URL"), os.environ.get("SUPABASE_KEY")
    if not url or not clave:
        sys.exit("Faltan SUPABASE_URL y SUPABASE_KEY (mira el .env).")
    supabase = create_client(url, clave)

    filas = (supabase.table("revision_nombres_duplicados")
             .select("documento,nombres,decision").execute().data or [])
    if not filas:
        sys.exit("La tabla revision_nombres_duplicados está vacía: "
                 "corre primero migraciones/fase24_nombres_duplicados.sql")

    cuenta = {"misma_persona": 0, "por_decidir": 0, "ya_resueltos": 0}
    cambios = []
    for f in filas:
        if f.get("decision") in ("misma_persona", "personas_distintas") and not escribir:
            cuenta["ya_resueltos"] += 1
        veredicto = decidir((f.get("nombres") or "").split(SEPARADOR))
        cuenta[veredicto] += 1
        if f.get("decision") != veredicto:
            cambios.append((f["documento"], veredicto))

    print(f"documentos con varios nombres : {len(filas)}")
    print(f"  la misma persona            : {cuenta['misma_persona']}")
    print(f"  lo decide una persona       : {cuenta['por_decidir']}")
    print(f"  cambios que haría           : {len(cambios)}")

    if not escribir:
        print("\n(no se escribió nada; añade --escribir para guardarlo)")
        return

    for documento, veredicto in cambios:
        (supabase.table("revision_nombres_duplicados")
         .update({"decision": veredicto,
                  "resuelto_por": "nombres_son_la_misma_persona (nucleo/nombres.py)",
                  "resuelto_el": "now()"})
         .eq("documento", documento).execute())
    print(f"\nguardados {len(cambios)} veredictos.")


if __name__ == "__main__":
    main()
