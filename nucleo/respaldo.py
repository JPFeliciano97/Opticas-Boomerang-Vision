"""
Respaldo completo de la base: qué tablas lleva y cómo se arma el Excel.

Vive aquí, sin Streamlit, porque lo usan dos sitios: el botón de
⚙️ Configuración (app.py) y el respaldo automático semanal de GitHub
(respaldo/respaldo_automatico.py). Una sola lista: si mañana se añade
una tabla, entra en los dos.
"""
import io
import re

import pandas as pd

# =====================================================================
# RESPALDO COMPLETO DE LA BASE
# =====================================================================
# Supabase en plan gratuito NO hace copias automáticas: el único
# respaldo que existe es el que se baje el dueño. Antes este respaldo
# se llamaba "completo" y llevaba cinco tablas de veintiséis -- se
# habrían perdido los abonos, los pagos a laboratorios, el cuaderno
# viejo entero y nueve años de histórico, y encima sin que nadie se
# enterara, porque el archivo se descargaba igual.
#
# La lista va aquí, en un solo sitio, y hay una prueba que comprueba
# que toda tabla que la aplicación toca está en esta lista. Si algún
# día se añade una tabla nueva y se olvida aquí, la prueba lo dice.
# Las que se dejan FUERA del respaldo a propósito, con el porqué. El
# respaldo es un Excel que se descarga y se guarda en cualquier parte: los
# hashes de las contraseñas no tienen que viajar en él. Si se perdiera
# esa tabla, habría que volver a crear los usuarios: son pocos y se crean
# desde ⚙️ Configuración (con acceso a la base para el primero).
TABLAS_FUERA_DEL_RESPALDO = {
    "usuarios_app": "tiene los hashes de las contraseñas",
}

TABLAS_RESPALDO = (
    # (tabla, hoja del Excel, grupo para el informe)
    ("pacientes",                 "Pacientes",               "Negocio"),
    ("historias_clinicas",        "HistoriasClinicas",       "Negocio"),
    ("ventas_facturacion",        "VentasFacturacion",       "Negocio"),
    ("pagos_saldos",              "PagosSaldos",             "Negocio"),
    ("historial_cambios",         "HistorialCambios",        "Auditoría"),
    ("contactos_crm",             "ContactosCRM",            "Negocio"),
    ("gastos_caja",               "GastosCaja",              "Negocio"),
    ("cierres_caja",              "CierresCaja",             "Negocio"),
    ("inventario",                "Inventario",              "Negocio"),
    ("movimientos_inventario",    "MovimientosInventario",   "Negocio"),
    ("laboratorios",              "Laboratorios",            "Negocio"),
    ("control_calidad",           "ControlCalidad",          "Negocio"),
    ("tecnovigilancia",           "Tecnovigilancia",         "Negocio"),
    ("quejas",                    "Quejas",                  "Negocio"),
    ("equipos",                   "Equipos",                 "Negocio"),
    ("mantenimientos_equipo",     "MantenimientosEquipo",    "Negocio"),
    ("capacitaciones",            "Capacitaciones",          "Negocio"),
    ("saneamiento",               "LimpiezaYPlagas",         "Negocio"),
    ("rips_reportados",           "RipsReportados",          "Negocio"),
    ("facturas_laboratorio",      "FacturasLaboratorio",     "Negocio"),
    ("pagos_laboratorio",         "PagosLaboratorio",        "Negocio"),
    ("registro_legado",           "RegistroLegado",          "Negocio"),
    ("configuracion",             "Configuracion",           "Negocio"),
    ("revision_nombres_duplicados", "RevNombresDuplicados",  "Negocio"),
    ("auditoria_diaria",          "AuditoriaDiaria",         "Histórico"),
    ("excepciones_no_procesadas", "ExcepcionesNoProcesadas", "Histórico"),
    ("historico_ventas",          "HistoricoVentas",         "Histórico"),
    ("historico_gastos",          "HistoricoGastos",         "Histórico"),
    ("historico_control_diario",  "HistoricoControlDiario",  "Histórico"),
    ("historico_monturas",        "HistoricoMonturas",       "Histórico"),
    ("importado_excel_historias", "ImportadoExcelHistorias", "Migraciones"),
    ("respaldo_fase26_rellenados", "RespFase26Rellenados",  "Migraciones"),
    ("respaldo_cedulas_registro", "RespCedulasRegistro",     "Migraciones"),
    ("respaldo_fichas_creadas",   "RespFichasCreadas",       "Migraciones"),
    ("respaldo_documentos_pacientes", "RespDocumentosPacientes", "Migraciones"),
    ("respaldo_facturas_prueba",  "RespFacturasPrueba",      "Migraciones"),
    ("respaldo_fechas_1995",      "RespFechas1995",          "Migraciones"),
    ("respaldo_gastos_corregidos", "RespGastosCorregidos",   "Migraciones"),
    ("respaldo_gastos_repetidos", "RespGastosRepetidos",     "Migraciones"),
    ("respaldo_laboratorios",     "RespLaboratorios",        "Migraciones"),
    ("respaldo_marcas_lente_contacto", "RespMarcasLenteContacto", "Migraciones"),
)

# Excel no admite celdas de más de 32.767 caracteres ni caracteres de
# control; una celda así tumba la generación del archivo entero.
_CONTROL_EXCEL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _celda_para_excel(v):
    if v is None or isinstance(v, (int, float, bool)):
        return v
    texto = v if isinstance(v, str) else str(v)   # dicts y listas, a texto
    texto = _CONTROL_EXCEL.sub("", texto)
    return texto[:32000]


def armar_respaldo(traer):
    """
    Arma el .xlsx con TODAS las tablas y devuelve (bytes, informe).

    `traer(tabla)` devuelve todas las filas de una tabla: en la app es
    traer_todas_las_filas (con el cliente de Supabase de la app); en el
    respaldo automático de GitHub, uno propio sin Streamlit.

    El informe lleva una fila por tabla con cuántas filas salieron, o el
    error si no se pudo leer. Eso se le muestra al usuario: un respaldo
    al que le falta una tabla tiene que verse, no descargarse en
    silencio como si estuviera completo.
    """
    informe = []
    salida = io.BytesIO()
    with pd.ExcelWriter(salida, engine="openpyxl") as writer:
        for tabla, hoja, grupo in TABLAS_RESPALDO:
            try:
                filas = traer(tabla)
            except Exception as e:
                informe.append({"grupo": grupo, "tabla": tabla, "hoja": hoja,
                                "filas": None, "error": f"{type(e).__name__}: {e}"})
                continue
            df = pd.DataFrame(filas) if filas else pd.DataFrame()
            if not df.empty:
                df = df.map(_celda_para_excel)
            # Una tabla vacía también lleva su hoja: así se ve que se
            # miró y que estaba vacía, en vez de dejar la duda.
            df.to_excel(writer, index=False, sheet_name=hoja)
            informe.append({"grupo": grupo, "tabla": tabla, "hoja": hoja,
                            "filas": len(filas), "error": None})
    return salida.getvalue(), informe


def cifrar_zip(datos, clave, nombre_dentro):
    """
    Mete `datos` en un .zip cifrado con AES-256 y devuelve sus bytes.

    El repositorio es público: lo que deja una corrida de GitHub Actions
    lo puede descargar cualquiera con cuenta. Sin cifrar, eso serían los
    datos clínicos de los pacientes. Con AES-256 y una clave larga, el
    archivo no sirve de nada sin la clave. Se abre con 7-Zip.
    """
    import pyzipper
    if not clave or len(clave) < 16:
        raise ValueError("la clave del respaldo tiene que tener al menos 16 caracteres")
    salida = io.BytesIO()
    with pyzipper.AESZipFile(salida, "w", compression=pyzipper.ZIP_DEFLATED,
                             encryption=pyzipper.WZ_AES) as z:
        z.setpassword(clave.encode("utf-8"))
        z.setencryption(pyzipper.WZ_AES, nbits=256)
        z.writestr(nombre_dentro, datos)
    return salida.getvalue()
