"""
Los motivos de consulta más usados, para ponerlos de un toque.

Las variantes con erratas cuentan juntas y se propone la bien escrita;
lo que pone la app sola (FÓRMULA EXTERNA) y lo que salió una vez, no.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.frecuentes import motivos_frecuentes, textos_frecuentes  # noqa: E402

AZUL = "DESEA RENOVAR ANTEOJOS PERMANENTES CON PROTECCION DE LUZ AZUL"
MOTIVOS = (
    [AZUL] * 3 + [AZUL.replace("PERMANENTES", "PERMENENTES")] * 2
    + ["desea renovar anteojos  permanentes"] * 3
    + ["DESEA RENOVAR ANTEOJOS PERMNENTES"]
    + ["FÓRMULA EXTERNA"] * 9
    + ["CONTROL", "CONTROL", "CONTRO"]
    + ["MALA VISION LEJANA"]
    + ["", None, "   "]
)
r = motivos_frecuentes(MOTIVOS)
print(r)
ok("los más usados primero, con las variantes sumadas",
   r[:2] == [AZUL, "DESEA RENOVAR ANTEOJOS PERMANENTES"], str(r))
ok("de cada grupo, la forma bien escrita (no «PERMENENTES»)",
   not any("PERMENENTES" in m or "PERMNENTES" in m for m in r), str(r))
ok("«CONTRO» cuenta con «CONTROL»", "CONTROL" in r and "CONTRO" not in r, str(r))
ok("sin FÓRMULA EXTERNA, que la pone la app sola", not any("EXTERNA" in m for m in r), str(r))
ok("sin los que salieron una sola vez", "MALA VISION LEJANA" not in r, str(r))
ok("en mayúsculas y sin espacios de más", all(m == " ".join(m.upper().split()) for m in r), str(r))
ok("como mucho n", len(motivos_frecuentes(MOTIVOS, n=2)) == 2)
ok("sin datos, nada", motivos_frecuentes([]) == [] and motivos_frecuentes(None) == [])

print("== observaciones ==")
OBS = (["USO DE ANTEOJOS PERMANENTES CON PROTECCION DE LUZ AZUL"] * 3
       + ["FÓRMULA EXTERNA, TRAÍDA POR EL PACIENTE. REGISTRADA AL FACTURAR N° 5590"] * 4
       + ["PACIENTE REFIERE " + "MUCHO " * 30] * 2)
r2 = textos_frecuentes(OBS)
ok("las notas automáticas de fórmula externa no salen", not any("EXTERNA" in m for m in r2), str(r2))
ok("ni los textos largos", r2 == ["USO DE ANTEOJOS PERMANENTES CON PROTECCION DE LUZ AZUL"], str(r2))
terminar()
