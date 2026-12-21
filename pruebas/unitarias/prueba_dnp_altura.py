"""
La DP se anota como DNP, la de cada ojo (31/31), y un bifocal o
progresivo necesita la altura focal: se recuerda al facturar con el
formato bifocal/progresivo o con una fórmula escrita a mano que trae
adición.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.graduaciones import (dnp_de, dp_desde_dnp, falta_dnp,  # noqa: E402
                                 necesita_altura_focal, normalizar_altura_focal,
                                 problema_dnp)

print("== leer y guardar la DNP ==")
ok("31/31 son dos ojos", dnp_de("31/31") == ("31", "31"))
ok("«N/A/N/A» es que no hay", dnp_de("N/A/N/A") == ("", ""))
ok("«/30» es solo la del OI", dnp_de("/30") == ("", "30"))
ok("con «mm» y coma", dp_desde_dnp("31 mm", "31,5") == "31/31.5")
ok("sin ninguna, vacío (no «N/A/N/A»)", dp_desde_dnp("", "") == "")
ok("con una sola, cada una en su sitio", dp_desde_dnp("", "30") == "/30")
ok("faltan las dos", falta_dnp("", "N/A") == ["OD", "OI"])
ok("falta la del OI", falta_dnp("31", "") == ["OI"])

print("\n== qué se señala ==")
ok("31 está bien", problema_dnp("31") is None)
ok("vacío no se señala aquí", problema_dnp("") is None)
ok("65 es la de los dos ojos", "dos ojos" in (problema_dnp("65") or ""))
ok("12 no es una DNP", "no parece una DNP" in (problema_dnp("12") or ""))
ok("un texto no es una medida", "no es una medida" in (problema_dnp("abc") or ""))

print("\n== altura focal ==")
ok("formato bifocal/progresivo", necesita_altura_focal("Adición (Bifocal/Progresivo)"))
ok("fórmula escrita a mano con adición", necesita_altura_focal("Cerca", True, "+2.00"))
ok("fórmula a mano sin adición, no", not necesita_altura_focal("Lejos", True, ""))
ok("fórmula del sistema en Lejos, no (aunque traiga adición)",
   not necesita_altura_focal("Lejos", False, "+2.00"))
ok("dos pares del sistema, no", not necesita_altura_focal("Dos Pares", False, "+2.75"))
ok("«18» -> «18 mm»", normalizar_altura_focal("18") == "18 mm")
ok("«18,5» -> «18.5 mm», no 185", normalizar_altura_focal("18,5") == "18.5 mm")
ok("vacío sigue vacío", normalizar_altura_focal("") == "")

terminar()
