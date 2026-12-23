"""
El cierre de caja: si cuadra, sobra o falta, y qué lo puede explicar.

Lo que importa: la diferencia va con su signo (contado − esperado), y las
pistas no inventan nada: solo nombran lo que el cuadre de ese día ya sabe
(gastos mensuales pagados con billetes, que el cuadre diario no resta).
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.caja import (CUADRA, FALTA, SOBRA,  # noqa: E402
                         pistas_de_la_diferencia, resultado_arqueo)

print("== cuadra, sobra o falta ==")
ok("igual: cuadra", resultado_arqueo(150000, 150000) == (CUADRA, 0))
ok("de más: sobra, positivo", resultado_arqueo(150000, 151000) == (SOBRA, 1000))
ok("de menos: falta, negativo", resultado_arqueo(150000, 130000) == (FALTA, -20000))
ok("vacío cuenta como cero", resultado_arqueo(None, 0) == (CUADRA, 0))
ok("los decimales de la base no inventan diferencias",
   resultado_arqueo(150000.0, 150000) == (CUADRA, 0))

print("\n== pistas ==")
ok("si cuadra o sobra, ninguna", pistas_de_la_diferencia(0, 50000) == []
   and pistas_de_la_diferencia(3000, 50000) == [])
p = pistas_de_la_diferencia(-50000, mensuales_efectivo=50000)
ok("faltante igual al gasto mensual en efectivo: lo dice justo",
   len(p) == 1 and "justo" in p[0] and "$50.000" in p[0], str(p))
p = pistas_de_la_diferencia(-80000, mensuales_efectivo=50000)
ok("si no es igual, solo que cuenta en la diferencia",
   len(p) == 1 and "justo" not in p[0] and "$50.000" in p[0], str(p))
p = pistas_de_la_diferencia(-12000, gastos_otro_metodo=12000)
ok("faltante igual a gastos anotados por Nequi u otro medio",
   len(p) == 1 and "Nequi" in p[0], str(p))
ok("sin nada que lo explique, ninguna", pistas_de_la_diferencia(-7000, 0, 5000) == [])

terminar()
