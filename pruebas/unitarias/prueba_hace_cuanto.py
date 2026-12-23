"""
Cuánto hace que no viene un paciente, dicho como lo diría una persona.

Esto sale impreso en la tarjeta del Control Anual y, si la plantilla
usa [TIEMPO], va dentro del WhatsApp que recibe el paciente. Un "hace 0
meses" o un "hace 1 años" en un mensaje que se le manda a un cliente es
de las cosas que se ven desde fuera.

También se prueban los tramos, que son los que deciden a quién se le
enseña: con el tope viejo de 400 días, quien llevaba más tiempo sin
volver no salía en ninguna lista.
"""
import pathlib
import re
import sys

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.formato import (OPCIONES_ULTIMO_CONTROL, TRAMOS_CONTROL,  # noqa: E402
                            hace_cuanto, tramo_contiene, ultimo_control_desde)

print("== se dice como lo diría una persona ==")
for dias, esperado in ((0, "hoy"), (5, "hace unos días"), (29, "hace unos días"),
                       (30, "hace 1 mes"), (60, "hace 2 meses"),
                       (330, "hace 11 meses"), (365, "hace 1 año"),
                       (400, "hace 1 año y 1 mes"), (730, "hace 2 años"),
                       (1095, "hace 3 años")):
    ok(f"{dias} días -> {esperado}", hace_cuanto(dias) == esperado,
       repr(hace_cuanto(dias)))

print("\n== y nunca sale una frase mal escrita ==")
# Con \b, para que "hace 10 meses" no cuente como un "0 meses": el
# primer intento de esta prueba falló por eso, no por la función.
MAL_ESCRITO = re.compile(r"\b1 (años|meses)\b|\b0 (años|meses)\b")
malas = [(dias, hace_cuanto(dias)) for dias in range(0, 4001)
         if MAL_ESCRITO.search(hace_cuanto(dias))]
ok("ni un '1 años' ni un '0 meses' en once años de días", not malas,
   str(malas[:4]))

sin_texto = [d for d in range(0, 4001) if not hace_cuanto(d)]
ok("siempre dice algo", not sin_texto, f"{len(sin_texto)} días sin texto")
ok("un número raro no revienta nada",
   hace_cuanto(None) == "" and hace_cuanto(-5) == "")

print("\n== los tramos ==")
ok("por debajo de 330 días no se contacta a nadie",
   not any(tramo_contiene(329, d, h) for _e, d, h in TRAMOS_CONTROL))
ok("330 días ya entra en el primer tramo",
   tramo_contiene(330, *TRAMOS_CONTROL[0][1:]))
ok("401 días ya NO está en el primer tramo",
   not tramo_contiene(401, *TRAMOS_CONTROL[0][1:]),
   "ese era el tope viejo: quien pasaba de 400 no salía en ninguna lista")

# Lo importante de los tramos: que entre todos cubran TODO lo que pasa
# de 330 días, sin dejar un hueco por el que se cuele un paciente.
etiquetas = [e for e, _d, _h in TRAMOS_CONTROL]
sin_tramo = [dias for dias in range(330, 6001)
             if not any(tramo_contiene(dias, d, h)
                        for e, d, h in TRAMOS_CONTROL if e != etiquetas[-1])]
ok("no hay ningún hueco entre los tramos", not sin_tramo,
   f"{len(sin_tramo)} días sin tramo, p. ej. {sin_tramo[:5]}")

# Y que no se pisen: un paciente tiene que salir en UN solo tramo (el
# último, "Todos", es a propósito un cajón que los incluye a todos).
pisados = [dias for dias in range(330, 6001)
           if sum(1 for e, d, h in TRAMOS_CONTROL
                  if e != etiquetas[-1] and tramo_contiene(dias, d, h)) != 1]
ok("y ninguno sale en dos tramos a la vez", not pisados,
   f"p. ej. {pisados[:5]}")

ok("el último tramo es el cajón que los recoge a todos",
   all(tramo_contiene(dias, *TRAMOS_CONTROL[-1][1:])
       for dias in (330, 400, 401, 1000, 5000)))

print("\n== el «Último control» de quien ya vino ==")
import datetime as _dt  # noqa: E402
_hoy = _dt.date(2026, 12, 23)
for fecha, esperado in (("2025-10-12T09:00:00-05:00", "1 AÑO Y 2 MESES"),
                        ("2025-12-23", "1 AÑO"), ("2024-12-20", "2 AÑOS"),
                        ("2026-06-20", "6 MESES"), ("2026-12-01", "MENOS DE 1 MES"),
                        ("2026-12-23", "MENOS DE 1 MES")):
    ok(f"{fecha[:10]} → {esperado}", ultimo_control_desde(fecha, _hoy) == esperado,
       repr(ultimo_control_desde(fecha, _hoy)))
ok("una fecha futura o ilegible no pone nada",
   ultimo_control_desde("2027-01-05", _hoy) == "" and ultimo_control_desde("", _hoy) == ""
   and ultimo_control_desde("sin fecha", _hoy) == "")
ok("lo calculado se dice igual que las opciones a un toque",
   all(ultimo_control_desde(f, _hoy) in OPCIONES_ULTIMO_CONTROL
       for f in ("2025-12-23", "2024-12-20", "2026-06-20")))

print("\n== el mes pasado, a la misma altura ==")
from nucleo.formato import cambio_frente_a, mismo_tramo_mes_anterior  # noqa: E402
ok("el 23 de diciembre se compara con el 1–23 de noviembre",
   mismo_tramo_mes_anterior(_dt.date(2026, 12, 23)) == (_dt.date(2026, 11, 1), _dt.date(2026, 11, 23)))
ok("el 31 de marzo, con febrero entero (no tiene 31)",
   mismo_tramo_mes_anterior(_dt.date(2026, 3, 31)) == (_dt.date(2026, 2, 1), _dt.date(2026, 2, 28)))
ok("en enero, con diciembre del año anterior",
   mismo_tramo_mes_anterior(_dt.date(2027, 1, 10)) == (_dt.date(2026, 12, 1), _dt.date(2026, 12, 10)))
ok("sube: con +", cambio_frente_a(15918500, 13779000) == "+16%", cambio_frente_a(15918500, 13779000))
ok("baja: con guion (flecha roja)", cambio_frente_a(80, 100) == "-20%")
ok("sin nada el mes pasado, no compara", cambio_frente_a(500, 0) is None)

terminar()
