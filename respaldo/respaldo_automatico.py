"""
Respaldo automático de la base, para GitHub Actions (una vez por semana).

Arma el mismo Excel que el botón «Generar Respaldo Completo» de
⚙️ Configuración (nucleo/respaldo.py), lo mete en un .zip cifrado con
AES-256 y lo deja en respaldo/salida/ para que el flujo lo guarde.

Por qué cifrado: el repositorio es público, y lo que deja una corrida de
Actions lo puede descargar cualquiera con cuenta de GitHub. El Excel lleva
los datos clínicos de los pacientes.

Lee de variables de entorno (en GitHub, de los secretos del repositorio;
nunca se escriben en el código ni salen en el registro):
  SUPABASE_URL     la URL del proyecto
  SUPABASE_KEY     una clave con permiso de lectura de todas las tablas
  RESPALDO_CLAVE   la contraseña del .zip (16 caracteres o más)

Escribe en el resumen de la corrida cuántas filas salieron por tabla
(nunca datos), y FALLA si alguna tabla no se pudo leer: un respaldo
incompleto que pasa por bueno es peor que uno que avisa.

    python3 respaldo/respaldo_automatico.py
"""
import datetime
import os
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from nucleo.respaldo import armar_respaldo, cifrar_zip  # noqa: E402

BLOQUE = 1000


def falta(nombre):
    print(f"::error::Falta el secreto {nombre} en el repositorio "
          f"(Settings → Secrets and variables → Actions).")
    sys.exit(1)


def main():
    url = os.environ.get("SUPABASE_URL") or falta("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY") or falta("SUPABASE_KEY")
    clave = os.environ.get("RESPALDO_CLAVE") or falta("RESPALDO_CLAVE")
    if len(clave) < 16:
        print("::error::RESPALDO_CLAVE tiene que tener al menos 16 caracteres.")
        sys.exit(1)

    from supabase import create_client
    cliente = create_client(url, key)

    def traer(tabla):
        # Paginado: PostgREST no devuelve más de 1.000 filas por petición.
        filas, inicio = [], 0
        while True:
            bloque = (cliente.table(tabla).select("*")
                      .range(inicio, inicio + BLOQUE - 1).execute().data or [])
            filas.extend(bloque)
            if len(bloque) < BLOQUE:
                return filas
            inicio += BLOQUE

    datos, informe = armar_respaldo(traer)
    hoy = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=-5)))
    nombre = f"RespaldoCompleto_BoomerangVision_{hoy:%Y-%m-%d}"
    zip_bytes = cifrar_zip(datos, clave, f"{nombre}.xlsx")

    salida = RAIZ / "respaldo" / "salida"
    salida.mkdir(parents=True, exist_ok=True)
    (salida / f"{nombre}.zip").write_bytes(zip_bytes)

    fallaron = [r for r in informe if r["error"]]
    total = sum(r["filas"] or 0 for r in informe)
    filas_txt = f"{total:,}".replace(",", ".")
    mb_txt = f"{len(zip_bytes) / 1024 / 1024:.1f}".replace(".", ",")
    lineas = [f"## Respaldo del {hoy:%d/%m/%Y}", "",
              f"**{len(informe) - len(fallaron)} de {len(informe)} tablas**, "
              f"{filas_txt} filas en total. Archivo cifrado: {mb_txt} MB.",
              "", "| Tabla | Filas |", "|---|---|"]
    for r in informe:
        lineas.append(f"| {r['tabla']} | "
                      + ("**NO SE PUDO LEER**" if r["error"] else f"{r['filas']:,}".replace(",", "."))
                      + " |")
    resumen = "\n".join(lineas) + "\n"
    print(resumen)
    destino = os.environ.get("GITHUB_STEP_SUMMARY")
    if destino:
        with open(destino, "a", encoding="utf-8") as f:
            f.write(resumen)
    if fallaron:
        for r in fallaron:
            # Solo el tipo de error: el mensaje podría llevar datos.
            print(f"::error::No se pudo leer {r['tabla']}: {r['error'].split(':')[0]}")
        sys.exit(1)


if __name__ == "__main__":
    main()
