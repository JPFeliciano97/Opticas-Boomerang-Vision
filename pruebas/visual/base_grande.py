"""
Una base de prueba con el volumen de producción, con datos INVENTADOS.

Las pruebas usan una base de 19 ventas y 10 pacientes: ahí cualquier
cálculo parece instantáneo. Para medir de verdad cuánto tarda cada
pantalla hace falta el tamaño real (diciembre de 2026: ~6.500 ventas,
~3.600 historias, ~2.900 pacientes, ~5.200 gastos, ~6.700 filas del
cuaderno viejo y ~2.300 cambios en el historial). Esta base se arma
copiando las filas de la de demo con números, fechas y documentos
nuevos. Ningún nombre, documento ni teléfono es de una persona real.

    python3 pruebas/visual/base_grande.py salida.json
    python3 pruebas/visual/tiempos.py tiempos.json salida.json
"""
import json
import pathlib
import random
import sys
from datetime import datetime, timedelta, timezone

AQUI = pathlib.Path(__file__).resolve().parent
DEMO = AQUI.parent / "arnes" / "datos" / "db_demo.json"

TAMANOS = {"pacientes": 2900, "historias_clinicas": 3600, "ventas_facturacion": 6500,
           "gastos_caja": 5200, "registro_legado": 6700, "historial_cambios": 2300}
CO = timezone(timedelta(hours=-5))
NOMBRES = ("ANA", "LUIS", "CARLOS", "MARTA", "JORGE", "SOFIA", "PEDRO", "LAURA", "DIEGO", "PAULA")
APELLIDOS = ("PRUEBA", "EJEMPLO", "MUESTRA", "DEMO", "FICTICIO", "INVENTADO")


def armar(hoy=None, semilla=7):
    rnd = random.Random(semilla)
    hoy = hoy or datetime.now(CO)
    db = json.loads(DEMO.read_text(encoding="utf-8"))

    def fecha(dias_max):
        return (hoy - timedelta(days=rnd.randint(0, dias_max), hours=rnd.randint(0, 9))).isoformat()

    docs = [str(2_000_000_000 + i) for i in range(TAMANOS["pacientes"])]
    molde = db["pacientes"]
    db["pacientes"] = molde + [
        {**rnd.choice(molde), "documento": d,
         "nombre_completo": f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)} {i:04d}",
         "celular": f"300{i:07d}", "fecha_nacimiento": f"{rnd.randint(1940, 2018)}-0{rnd.randint(1, 9)}-1{rnd.randint(0, 9)}"}
        for i, d in enumerate(docs)]

    molde = db["historias_clinicas"]
    db["historias_clinicas"] = molde + [
        {**rnd.choice(molde), "id_consulta": 100_000 + i, "paciente_documento": rnd.choice(docs),
         "fecha": fecha(365 * 8 if i % 3 else 400), "origen": "LEGADO" if i % 3 else "ACTUAL"}
        for i in range(TAMANOS["historias_clinicas"])]

    molde = [v for v in db["ventas_facturacion"] if v.get("tipo_venta") == "GAFAS"]
    db["ventas_facturacion"] = db["ventas_facturacion"] + [
        # Como en producción: casi todas del cuaderno viejo (LEGADO, con
        # el saldo con que se migraron) y pocas con saldo entre las de la app.
        {**rnd.choice(molde), "id_venta": 100_000 + i, "numero_factura": str(10_000 + i),
         "paciente_documento": (d := rnd.choice(docs)), "titular_doc": d,
         # Las migradas traen solo el día (a las 00:00:00), como en producción.
         "fecha_venta": fecha(365 * 3) if i % 5 == 0 else fecha(365 * 6)[:10] + "T00:00:00-05:00",
         "estado_lab": "Entregado" if i % 20 else "En Laboratorio",
         "origen": "LEGADO" if i % 5 else "ACTUAL",
         **({} if i % 5 == 0 and i % 100 == 0 else {"saldo": 0} if i % 5 == 0 else {})}
        for i in range(TAMANOS["ventas_facturacion"])]

    molde = db["gastos_caja"]
    db["gastos_caja"] = molde + [
        {**rnd.choice(molde), "id_gasto": 100_000 + i, "fecha_gasto": fecha(365 * 3),
         "monto": rnd.randint(1, 60) * 5000}
        for i in range(TAMANOS["gastos_caja"])]

    molde = db["registro_legado"]
    db["registro_legado"] = molde + [
        {**rnd.choice(molde), "id": 100_000 + i, "numero_factura": f"LEG-{50_000 + i}",
         "cedula": rnd.choice(docs), "nombre": f"{rnd.choice(NOMBRES)} {rnd.choice(APELLIDOS)}",
         "fecha": fecha(365 * 8)[:10]}
        for i in range(TAMANOS["registro_legado"])]

    facturas = [v["numero_factura"] for v in db["ventas_facturacion"][-600:]]
    db["historial_cambios"] = db.get("historial_cambios", []) + [
        {"id": 100_000 + i, "tabla": "ventas_facturacion", "registro": rnd.choice(facturas),
         "campo": "estado_lab", "antes": "Pendiente de enviar",
         "despues": rnd.choice(("En Laboratorio", "Recibido en Óptica", "Entregado")),
         "cuando": fecha(120), "quien": "PRUEBA"}
        for i in range(TAMANOS["historial_cambios"])]
    return db


if __name__ == "__main__":
    salida = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "base_grande.json")
    salida.write_text(json.dumps(armar(), ensure_ascii=False), encoding="utf-8")
    print(f"{salida}: " + ", ".join(f"{k} {len(v)}" for k, v in json.loads(
        salida.read_text(encoding="utf-8")).items() if isinstance(v, list) and len(v) > 50))
