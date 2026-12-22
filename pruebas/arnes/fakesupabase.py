import re
# Supabase de mentira: guarda en un JSON. Solo para probar la app en un
# navegador de verdad sin tocar la base real.
import json, os, threading

_LOCK = threading.Lock()

def _cargar():
    with open(os.environ["FAKE_DB"], encoding="utf-8") as f:
        return json.load(f)

def _guardar(db):
    with open(os.environ["FAKE_DB"], "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=1)

def _casa_or(fila, cadena):
    """
    Interpreta una cadena .or_() de PostgREST contra una fila.

    Formato: "col.op.valor,col.op.valor". Se parte por comas, pero NO
    por las que van dentro de un parentesis, porque la app genera
    condiciones como numero_factura.in.(1,2,3).
    """
    if not cadena:
        return True
    partes, actual, hondura = [], "", 0
    for ch in str(cadena):
        if ch == "(": hondura += 1
        elif ch == ")": hondura -= 1
        if ch == "," and hondura == 0:
            partes.append(actual); actual = ""
        else:
            actual += ch
    if actual: partes.append(actual)

    for parte in partes:
        parte = parte.strip()
        # Grupo anidado: and(a.op.v,b.op.v) -- TODAS se tienen que
        # cumplir. Lo usa la busqueda por palabras del nombre.
        if parte.startswith("and(") and parte.endswith(")"):
            dentro = parte[4:-1]
            trozos_and, act, hon = [], "", 0
            for ch in dentro:
                if ch == "(": hon += 1
                elif ch == ")": hon -= 1
                if ch == "," and hon == 0:
                    trozos_and.append(act); act = ""
                else:
                    act += ch
            if act: trozos_and.append(act)
            if all(_casa_or(fila, t) for t in trozos_and):
                return True
            continue
        if parte.startswith("or(") and parte.endswith(")"):
            if _casa_or(fila, parte[3:-1]):
                return True
            continue
        trozos = parte.split(".", 2)
        if len(trozos) != 3:
            continue
        col, op, val = trozos
        x = fila.get(col)
        if op in ("imatch", "match"):
            # Expresion regular, como el ~* de Postgres.
            if x is None:
                continue
            banderas = re.IGNORECASE if op == "imatch" else 0
            try:
                if re.search(val, str(x), banderas):
                    return True
            except re.error:
                pass
        elif op in ("like", "ilike"):
            patron = val.strip("%*")
            if x is None: continue
            a, b = str(x), patron
            if op == "ilike": a, b = a.upper(), b.upper()
            if b in a: return True
        elif op == "in":
            crudo = val.strip("()")
            valores = [v.strip().strip('"') for v in crudo.split(",")]
            if x is not None and str(x) in valores: return True
        elif op == "is":
            if val == "null" and x is None: return True
        else:
            if _casa_uno(op, x, val): return True
    return False


class _Res:
    def __init__(self, data): self.data = data
    def __iter__(self): return iter(self.data)

def _casa_uno(tipo, x, v):
    if tipo == "eq":  return x == v
    if tipo == "neq": return x != v
    if tipo == "in":  return x in v
    if tipo == "gt":  return x is not None and x > v
    if tipo == "lt":  return x is not None and x < v
    if tipo == "gte": return x is not None and x >= v
    if tipo == "lte": return x is not None and x <= v
    if tipo in ("like", "ilike"):
        return str(v).replace("%", "").lower() in str(x or "").lower()
    if tipo == "is":  return x is v or x == v
    return True

class _Negado:
    """Lo que devuelve q.not_: cada filtro que reciba se guarda negado."""
    def __init__(self, q): self._q = q
    def _add(self, tipo, c, v):
        self._q.filtros.append(("!" + tipo, c, v)); return self._q
    def eq(self, c, v):    return self._add("eq", c, v)
    def neq(self, c, v):   return self._add("neq", c, v)
    def like(self, c, v):  return self._add("like", c, v)
    def ilike(self, c, v): return self._add("ilike", c, v)
    def in_(self, c, v):   return self._add("in", c, v)
    def is_(self, c, v):   return self._add("is", c, v)

class _Q:
    def __init__(self, tabla):
        self.tabla = tabla; self.op = "select"; self.filtros = []
        self.payload = None; self.orden = None; self.lim = None; self.rango = None
        self.cols = "*"
    def select(self, *a, **k):
        self.op = "select"
        if a: self.cols = a[0]
        return self
    def insert(self, d): self.op = "insert"; self.payload = d; return self
    def update(self, d): self.op = "update"; self.payload = d; return self
    def upsert(self, d): self.op = "upsert"; self.payload = d; return self
    def delete(self):    self.op = "delete"; return self
    def eq(self, c, v):  self.filtros.append(("eq", c, v)); return self
    def neq(self, c, v): self.filtros.append(("neq", c, v)); return self
    def gt(self, c, v):  self.filtros.append(("gt", c, v)); return self
    def gte(self, c, v): self.filtros.append(("gte", c, v)); return self
    def lt(self, c, v):  self.filtros.append(("lt", c, v)); return self
    def lte(self, c, v): self.filtros.append(("lte", c, v)); return self
    def like(self, c, v): self.filtros.append(("like", c, v)); return self
    def ilike(self, c, v): self.filtros.append(("ilike", c, v)); return self
    def in_(self, c, v): self.filtros.append(("in", c, v)); return self
    def or_(self, cadena="", *a, **k):
        # Antes esto era un no-op: devolvia TODAS las filas, y por eso
        # una prueba podia pasar aunque el filtro real no encontrara
        # nada. Ahora se interpreta de verdad la cadena de PostgREST
        # ("col.eq.valor,col.like.%texto%"), que es lo unico que usa
        # esta app, para que lo que se ve en la prueba sea lo que
        # pasaria en produccion.
        self.filtros.append(("or", None, cadena))
        return self
    def is_(self, c, v): self.filtros.append(("is", c, v)); return self
    @property
    def not_(self): return _Negado(self)
    def order(self, c, desc=False, **k): self.orden = (c, desc); return self
    def limit(self, n): self.lim = n; return self
    def range(self, a, b): self.rango = (a, b); return self

    def _casa(self, fila):
        for tipo, c, v in self.filtros:
            if tipo == "or":
                if not _casa_or(fila, v): return False
                continue
            x = fila.get(c)
            if tipo.startswith("!"):
                if _casa_uno(tipo[1:], x, v): return False
                continue
            if not _casa_uno(tipo, x, v): return False
        return True

    def execute(self):
        # Cada viaje a la base, anotado (tabla y operación), para medir
        # cuántos hace la app por clic. Se activa con FAKE_CONTEO=archivo.
        _conteo = os.environ.get("FAKE_CONTEO")
        if _conteo:
            with _LOCK, open(_conteo, "a", encoding="utf-8") as _f:
                _f.write(f"{self.tabla}\t{self.op}\n")
        # Fallos a propósito, para probar que la aplicación los cuenta en
        # vez de tragárselos. Se le pasa por FAKE_FALLA una lista como
        # "movimientos_inventario:insert,configuracion:upsert" (la
        # operación es opcional: sin ella falla cualquiera de la tabla).
        reglas = os.environ.get("FAKE_FALLA", "")
        if reglas:
            for regla in reglas.split(","):
                tabla, _, op = regla.strip().partition(":")
                if tabla == self.tabla and (not op or op == self.op):
                    raise RuntimeError(
                        f"fallo de prueba provocado en {self.tabla}.{self.op}")

        # Contador de consultas: apunta cada ida a la base en un archivo,
        # para poder medir cuantas se disparan en CADA clic. El numero de
        # consultas SI es representativo de produccion aunque los tiempos
        # de aqui no lo sean: cada una, contra Supabase de verdad, cuesta
        # una ida y vuelta por la red.
        destino = os.environ.get("CONTAR_CONSULTAS")
        if destino:
            try:
                with open(destino, "a", encoding="utf-8") as fh:
                    import traceback
                    linea = ""
                    for m in traceback.extract_stack()[::-1]:
                        if m.filename.endswith("app.py"):
                            linea = f"app.py:{m.lineno}"; break
                    fh.write(f"{self.op}\t{self.tabla}\t{linea}\t"
                             f"{len(self.filtros)}\t{self.cols[:40]}\n")
            except Exception:
                pass
        with _LOCK:
            db = _cargar()
            filas = db.setdefault(self.tabla, [])
            if self.op == "select":
                # Una columna que no existe en NINGUNA fila revienta, igual
                # que en Postgres: es lo que usa columna_existe() para saber
                # si hace falta correr la migración.
                if self.cols not in ("*", None) and "," not in self.cols and filas:
                    if not any(self.cols in f for f in filas):
                        raise Exception(f'column "{self.cols}" does not exist')
                out = [f for f in filas if self._casa(f)]
                if self.orden:
                    c, desc = self.orden
                    out.sort(key=lambda f: (f.get(c) is None, f.get(c)), reverse=desc)
                if self.rango:
                    a, b = self.rango; out = out[a:b + 1]
                if self.lim: out = out[:self.lim]
                # Solo las columnas pedidas, como Supabase. Antes devolvía
                # la fila entera, y eso escondía un fallo real: el balance
                # de Gastos Mensuales pedía solo 'monto', así que en
                # producción no le llegaba 'estado' y sumaba los gastos
                # anulados; aquí sí le llegaba y la prueba pasaba.
                # Lo que no es una lista simple de columnas (relaciones,
                # alias) se deja como estaba.
                if (self.cols not in ("*", None)
                        and not any(ch in self.cols for ch in "(*:")):
                    pedidas = [c.strip() for c in self.cols.split(",") if c.strip()]
                    out = [{c: f.get(c) for c in pedidas} for f in out]
                return _Res(out)
            if self.op in ("insert", "upsert"):
                # Para probar qué hace la app cuando la base falla:
                # FALLAR_INSERT=<tabla> hace reventar ese insert, igual
                # que un corte de red o un rechazo de Postgres.
                if os.environ.get("FALLAR_INSERT") == self.tabla:
                    raise Exception("fallo simulado de la base de datos")
                nuevos = self.payload if isinstance(self.payload, list) else [self.payload]
                creados = []
                # upsert de verdad: si ya existe una fila con la misma
                # clave, se REEMPLAZA (que es lo que hace Postgres con
                # ON CONFLICT DO UPDATE). Antes añadía una fila nueva, y
                # eso escondía los casos en que la aplicación pisa datos
                # buenos con campos vacíos.
                CLAVES = {"pacientes": "documento",
                          "ventas_facturacion": "numero_factura",
                          "inventario": "codigo",
                          "configuracion": "clave",
                          "laboratorios": "nombre"}
                if self.op == "upsert" and self.tabla in CLAVES:
                    k = CLAVES[self.tabla]
                    for d in nuevos:
                        for f in filas:
                            if f.get(k) == d.get(k):
                                f.update(d)
                                creados.append(f)
                                break
                        else:
                            nf = dict(d)
                            filas.append(nf)
                            creados.append(nf)
                    _guardar(db)
                    return _Res(creados)
                for d in nuevos:
                    d = dict(d)
                    for clave in ("id_movimiento", "id_gasto", "id_factura_lab",
                                  "id_pago", "id_venta", "id_consulta"):
                        if clave not in d:
                            d[clave] = 1000 + len(filas) + len(creados)
                    # La columna «id» generada por Postgres (identity) de las
                    # tablas nuevas: el siguiente número libre de la tabla.
                    if "id" not in d:
                        d["id"] = max([f["id"] for f in filas if isinstance(f.get("id"), int)] + [0]) + 1
                    filas.append(d); creados.append(d)
                _guardar(db); return _Res(creados)
            if self.op == "update":
                tocadas = []
                for f in filas:
                    if self._casa(f):
                        f.update(self.payload); tocadas.append(f)
                _guardar(db); return _Res(tocadas)
            if self.op == "delete":
                quedan = [f for f in filas if not self._casa(f)]
                borradas = [f for f in filas if self._casa(f)]
                db[self.tabla] = quedan; _guardar(db); return _Res(borradas)
            return _Res([])

class _Cliente:
    def table(self, nombre): return _Q(nombre)

def create_client(url, key):
    return _Cliente()
