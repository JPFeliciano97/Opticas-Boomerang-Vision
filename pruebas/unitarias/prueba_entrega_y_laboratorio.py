"""
Dos agujeros que salieron revisando los datos de verdad.

  · 52 facturas tienen la entrega escrita a mano como «6/11/2026». La
    app no la leía como fecha, así que un trabajo así nunca salía como
    atrasado (uno llevaba 50 días en el laboratorio sin aviso).
  · El desplegable de laboratorio deja escribir uno nuevo, y así entró
    «0» al catálogo. Un laboratorio tiene que tener nombre.
"""
import pathlib
import sys
from datetime import datetime

RAIZ = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
sys.path.insert(0, str(RAIZ))

from comun import ok, terminar  # noqa: E402

from nucleo.formato import (entrega_a_fecha, estado_entrega, formatear_entrega,  # noqa: E402
                            sumar_dias_habiles)
from nucleo.trabajos import problema_nombre_laboratorio  # noqa: E402

print("== fechas de entrega ==")
ok("lo que escribe la app, con hora", entrega_a_fecha("2026-12-22 17:30") == datetime(2026, 12, 22, 17, 30))
ok("solo la fecha", entrega_a_fecha("2026-12-22") == datetime(2026, 12, 22))
ok("día/mes/año a mano: el día va primero", entrega_a_fecha("6/11/2026") == datetime(2026, 11, 6))
ok("con guiones también", entrega_a_fecha("16-10-2026") == datetime(2026, 10, 16))
ok("una fecha imposible no revienta", entrega_a_fecha("31/2/2026") is None)
ok("el texto libre sigue sin fecha", entrega_a_fecha("JUEVES 5 DE NOVIEMBRE") is None)
ok("PENDIENTE sigue sin fecha", entrega_a_fecha("PENDIENTE") is None)
ahora = datetime(2026, 12, 21, 9, 0)
ok("la de noviembre a mano sale atrasada",
   estado_entrega("6/11/2026", ahora) == ("atrasado", "Atrasado 45 días"),
   str(estado_entrega("6/11/2026", ahora)))

print("\n== la fecha que se propone ==")
ok("tres días hábiles desde un miércoles: el sábado cuenta",
   sumar_dias_habiles(datetime(2026, 12, 2, 11, 0), 3) == datetime(2026, 12, 5, 11, 0))
ok("ni el domingo ni el festivo: del viernes 4 de diciembre, tres días son sábado 5, "
   "lunes 7 y miércoles 9 (el martes 8 es festivo)",
   sumar_dias_habiles(datetime(2026, 12, 4, 11, 0), 3) == datetime(2026, 12, 9, 11, 0))

print("\n== cómo se le enseña al cliente ==")
ok("con hora, con hora", formatear_entrega("2026-12-22 17:30") == "22/12/2026 5:30 p. m.")
ok("sin hora no se inventa la medianoche", formatear_entrega("6/11/2026") == "06/11/2026",
   formatear_entrega("6/11/2026"))
ok("el texto libre pasa tal cual", formatear_entrega("MARTES 5:30 PM") == "MARTES 5:30 PM")

print("\n== nombre de laboratorio ==")
ok("«0» no es un laboratorio", problema_nombre_laboratorio("0"))
ok("ni «1.»", problema_nombre_laboratorio("1."))
ok("ni una letra sola", problema_nombre_laboratorio("X"))
ok("FALCON sí", problema_nombre_laboratorio("FALCON") is None)
ok("J+N sí", problema_nombre_laboratorio("J+N") is None)
ok("vacío o sin asignar no es un error", problema_nombre_laboratorio("") is None
   and problema_nombre_laboratorio("NO ASIGNADO") is None)

terminar()
