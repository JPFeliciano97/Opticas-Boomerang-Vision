"""
¿El lente medido es el que se pidió? Las tolerancias de un lente
terminado (ANSI Z80.1) entre la lensometría y la fórmula solicitada.
"""
import pathlib
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.calidad import (_partes_formula, formula_solicitada, fuera_de_tolerancia,  # noqa: E402
                            tolerancia_adicion, tolerancia_cilindro, tolerancia_eje,
                            tolerancia_esfera)

F = "OD -1.00 -0.50 x 180° / OI -1.25 / ADD +2.00"

print("== las tolerancias de la norma ==")
ok("esfera baja: ±0,13", tolerancia_esfera(-3.00) == 0.13)
ok("esfera alta: el 2 %", tolerancia_esfera(-8.00) == 0.16)
ok("cilindro hasta 2,00: ±0,13", tolerancia_cilindro(-1.75) == 0.13)
ok("cilindro de 2,00 a 4,50: ±0,15", tolerancia_cilindro(-3.00) == 0.15)
ok("cilindro alto: el 4 %", tolerancia_cilindro(-5.00) == 0.2)
ok("eje: más perdón con poco cilindro",
   [tolerancia_eje(c) for c in (-0.25, -0.50, -0.75, -1.50, -2.00)] == [14, 7, 5, 3, 2])
ok("adición: ±0,12 hasta +4,00 y ±0,18 después",
   (tolerancia_adicion(2.00), tolerancia_adicion(4.50)) == (0.12, 0.18))

print("\n== leer lo escrito ==")
ok("la fórmula de la factura", _partes_formula(F) == {"OD": (-1.0, -0.5, 180), "OI": (-1.25, 0.0, 0),
                                                       "ADD": 2.0})
ok("sin etiquetas: el primero es el derecho",
   _partes_formula("-1.00 -0.50 x 180 / -1.25")["OI"] == (-1.25, 0.0, 0))
ok("con dos puntos y punto y coma",
   _partes_formula("OD: -1,00 -0,50 X 180; OI: -1,25; ADD: +2,00") == _partes_formula(F))
ok("el cilindro positivo se transpone (es el mismo lente)",
   _partes_formula("OD -1.50 +0.50 x 90")["OD"] == (-1.0, -0.5, 180))
ok("lo que no se lee queda en None", _partes_formula("OD ilegible")["OD"] is None)

print("\n== ¿cumple? ==")
ok("la misma fórmula cumple", fuera_de_tolerancia(F, F) == [])
ok("escrita de otra manera, también",
   fuera_de_tolerancia(F, "OD -1.50 +0.50 x 90 / OI -1,25 / ADD +2.00") == [])
ok("el eje a 5° de 180 da la vuelta y cumple (cilindro 0,50: ±7°)",
   fuera_de_tolerancia(F, "OD -1.00 -0.50 x 5 / OI -1.25 / ADD +2.00") == [])
r = fuera_de_tolerancia(F, "OD -1.25 -0.50 x 180 / OI -1.25 / ADD +2.00")
ok("0,25 de más en la esfera ya no cumple", len(r) == 1 and r[0].startswith("OD esfera"), r)
r = fuera_de_tolerancia(F, "OD -1.00 -0.50 x 170 / OI -1.25 / ADD +2.00")
ok("10° en el eje con cilindro de 0,50 no cumple", len(r) == 1 and "eje" in r[0], r)
r = fuera_de_tolerancia(F, "OD -1.00 -0.50 x 180 / OI -1.25 -0.25 x 90 / ADD +2.00")
ok("un cilindro que no se pidió no cumple", r and "sin cilindro" in r[0], r)
r = fuera_de_tolerancia(F, "OD -1.00 -0.50 x 180 / OI -1.25 / ADD +2.25")
ok("la adición de más no cumple", len(r) == 1 and r[0].startswith("adición"), r)
ok("en fórmulas altas se perdona algo más (-8,12 por -8,00)",
   fuera_de_tolerancia("OD -8.00 / OI -8.00", "OD -8.12 / OI -8.00") == [])
ok("pero no 0,25 (-8,25 por -8,00)",
   len(fuera_de_tolerancia("OD -8.00 / OI -8.00", "OD -8.25 / OI -8.00")) == 1)
ok("si no se puede leer, no se adivina", fuera_de_tolerancia(F, "VER ORDEN") == [])
ok("un ojo que no se anotó no se juzga",
   fuera_de_tolerancia(F, "OD -1.00 -0.50 x 180") == [])

print("\n== con la fórmula que arma la factura ==")
venta = {"rx_final_od": "-2.00 -1.75 X 10", "rx_final_oi": "N -0.50 X 170", "adicion": "+1.50"}
fs = formula_solicitada(venta)
ok("la fórmula de la factura se cumple a sí misma", fuera_de_tolerancia(fs, fs) == [], fs)
r = fuera_de_tolerancia(fs, "OD -2.00 -1.75 x 13 / OI NEUTRO -0.50 x 170 / ADD +1.50")
ok("cilindro de 1,75: 3° de eje ya no cumple (±2°)", len(r) == 1 and "OD eje" in r[0], r)

terminar()
