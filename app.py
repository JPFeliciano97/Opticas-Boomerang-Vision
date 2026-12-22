import streamlit as st
import streamlit.components.v1 as components
from supabase import create_client
import os
import base64
import io
import urllib.parse
import re
import unicodedata
import difflib
import zlib
import calendar
import html as _html
import json
import pandas as pd
import altair as alt
from dotenv import load_dotenv
from fpdf import FPDF
from fpdf.errors import FPDFUnicodeEncodingException
from datetime import date, datetime, timezone, timedelta, time
import bcrypt
import hmac
import time as time_mod
import hashlib
import logging
import contextlib
import collections
import functools
from types import SimpleNamespace
import sys

# Streamlit Cloud, al recibir un merge, vuelve a ejecutar app.py en el
# mismo proceso; pero los módulos de nucleo/ ya importados se quedan en
# memoria con su versión VIEJA. Si el app.py nuevo importa algo que solo
# existe en la versión nueva, la app entera cae con un ImportError hasta
# que alguien la reinicia a mano (pasó al hacer merge del PR #65). Se
# sueltan antes de importarlos: son unos pocos archivos pequeños de
# Python puro y volver a cargarlos cuesta milisegundos.
for _mod_nucleo in [m for m in sys.modules if m == "nucleo" or m.startswith("nucleo.")]:
    del sys.modules[_mod_nucleo]

# Lo que app.py sabe hacer sin interfaz ni base de datos vive en
# nucleo/. Se movio tal cual, sin cambiar una linea, y lo cubren las
# pruebas de pruebas/unitarias.
from nucleo.nombres import (casilla_nombra_a_varios,
                           filtro_nombre_por_palabras,
                           nombres_en_la_casilla,
                           homonimos,
                           nombres_son_la_misma_persona,
                           normalizar_texto_busqueda,
                           _sanitizar_para_filtro_postgrest)
from nucleo.legado import (filtro_busqueda_factura,
                          HOJAS_NUMERO_NO_ES_FACTURA,
                          legado_cuadra_con_factura,
                          telefonos_de,
                          valor_numerico_factura)
from nucleo.graduaciones import (_rx_a_numeros,
                                 build_rx_string,
                                 dnp_de, dp_desde_dnp, falta_dnp,
                                 necesita_altura_focal, normalizar_altura_focal, problema_dnp,
                                 dnp_por_ojo,
                                 dp_para_imprimir,
                                 format_add,
                                 format_rx_ui,
                                 get_cerca_rx,
                                 interpretar_adicion,
                                 interpretar_rx,
                                 normalizar_cil_eje,
                                 parse_dp_individual,
                                 rx_del_trabajo,
                                 rx_string_a_numeros,
                                 tiene_formula)
from nucleo.respaldo import TABLAS_FUERA_DEL_RESPALDO, TABLAS_RESPALDO, armar_respaldo  # noqa: F401
from nucleo.formato import (ENTREGA_PENDIENTE,
                            ESTADO_LAB_ENTREGADO,
                            FECHA_DEL_VOLCADO,
                            TRAMOS_CONTROL,
                            TZ_CO,
                            clean_numeric_string,
                            dias_abierto,
                            dias_en_vitrina,
                            entrega_a_fecha,
                            fecha_corta,
                            fecha_iso_co,
                            porcentaje,
                            pl,
                            nombre_mes,
                            estado_entrega,
                            format_currency_co,
                            formatear_campo_money,
                            formatear_entrega,
                            formatear_numero_factura_display,
                            hace_cuanto,
                            hora_co,
                            tramo_contiene,
                            now_co,
                            orden_por_entrega,
                            parse_money_co,
                            sumar_dias_habiles)
from nucleo.gastos import (CAMPOS_DEL_PAGO_LAB, CATEGORIA_DEVOLUCION,
                           CATEGORIA_NO_CONTABLE, cambios_de_gasto, fecha_co,
                           fila_devolucion, gastos_que_cuentan,
                           gastos_vigentes, metodo_de_devolucion,
                           mover_a_fecha, problema_al_corregir,
                           problema_devolucion)
from nucleo.ingreso import anotar_fallo, olvidar_fallos, segundos_de_bloqueo
from nucleo.rips import (CODIGOS as CODIGOS_RIPS, MUNICIPIO_DE_LA_OPTICA, MUNICIPIOS,
                         SUGERIDOS as SUGERIDOS_RIPS, con_sugeridos, meses_sin_rips,
                         VERSION_DOCUMENTO, armar_rips, aviso_tipo_documento, codigo_invalido,
                         codigo_municipio, consultas_del_periodo, faltan_codigos,
                         nombre_municipio, opciones as opciones_rips, problemas_consulta)
from nucleo.registros import (AYUDA_CLASIFICACION, CLASIFICACIONES, DIAS_AVISO_EQUIPO,
                              DIAS_HABILES_RESPUESTA, DISPOSITIVOS, EQUIPOS_SUGERIDOS,
                              TIPOS_MANTENIMIENTO, TIPOS_QUEJA, aviso_reporte, es_serio,
                              estado_equipo, estado_queja, problema_capacitacion,
                              problema_cierre, problema_evento, problema_queja, vence_queja)
from nucleo.calidad import (CUMPLE, MATERIALES, NO_CUMPLE, PUNTOS_VERIFICADOS, control_abierto,
                            en_el_periodo, fila_formato, formula_solicitada,
                            indicadores as indicadores_calidad, lensometria_a_guardar,
                            lensometria_de, material_de_descripcion, problema_aprobar,
                            problema_control, ultimo_por_factura)
from nucleo.direccion import (CAMPOS_AUDITADOS, CAMPOS_FASE_33, ESTADOS_CIVILES,
                              GRUPOS_DE_EDAD, SEXOS, TIPOS_DOCUMENTO,
                              TODOS_LOS_DIAGNOSTICOS, completitud, dia,
                              diagnosticos_de_historia, diagnosticos_desde_rx,
                              dias_en_laboratorio, entregado_a_tiempo, es_consulta,
                              grupo_de_edad, leer_diagnostico, pasos_del_trabajo,
                              tipo_de_consulta, tipo_documento_probable,
                              cumplieron_retencion)
from nucleo.fichas import (CAMPOS_PARA_COMPLETAR, cambios_de_ficha,
                            datos_de_la_otra_ficha, grupos_de_fichas_repetidas,
                            lo_que_falta, problema_en_ficha, proponer_documento)
from nucleo.cobros import (abono_desde_inicial, ajuste_de_venta, total_corregido,
                           cobros_vigentes, recargo_de)
from nucleo.historial import filas_de_historial
from nucleo.frecuentes import pagos_frecuentes
from nucleo.usuarios import (ROLES, como_sesion, normalizar_usuario,
                             problema_al_cambiar, problema_clave, problema_usuario_nuevo)
from nucleo.crm import (MOTIVO_COBRO, MOTIVO_CONTROL, MOTIVO_CUMPLE, cuando_cumple,
                        cumpleanos_del_mes, dia_co, por_cobrar, resultado_control,
                        ultimo_contacto, ya_escrito)
from nucleo.trabajos import (EN_LAB as TRAB_EN_LAB, PENDIENTE as TRAB_PENDIENTE,
                             RECIBIDO as TRAB_RECIBIDO, agrupar_por_laboratorio,
                             estado_de, problema_nombre_laboratorio, trabajo_parado, LIMITE_PARADO,
                             problema_para_avanzar, siguiente_estado,
                             texto_avanzar)
# Los dos filtros de Control de Trabajos que no son un estado.
TRAB_POR_ENTREGAR, TRAB_TODOS = "Por entregar", "Todos"
from nucleo.documentos import (documento_parece_valido,
                               es_documento_numerico)






# initial_sidebar_state="auto", no "expanded": en un teléfono el menú
# se abría encima de todo al entrar y tapaba el 77% de la pantalla,
# así que lo primero que había que hacer siempre era cerrarlo. Con
# "auto" Streamlit lo deja abierto en pantalla grande, igual que
# ahora, y recogido en pantalla pequeña.
st.set_page_config(page_title="Boomerang Visión", layout="wide", page_icon="👓", initial_sidebar_state="auto")

# ============ CSS MEJORADO ============
st.markdown("""
    <style>
        /* ==========================================================
           BOOMERANG VISIÓN – ESTILOS GLOBALES (MODO CLARO)
           Paleta: negro #000, blanco #fff, rojo de accion #d50000 --
           vivo (saturacion 100 %) y legible (5,48:1 con letra blanca) --
           y rosa #ffb8b8 para lo secundario. El #e57373 de la marca se
           queda en los adornos que no llevan texto encima.
           ========================================================== */

        /* --- 1. Estructura base --- */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        /* 4.5rem arriba: en Streamlit Cloud la barra de arriba (Share, la
           estrella, el lápiz...) es blanca y mide unos 60 px, y con 2rem
           tapaba la mitad del título de cada módulo. En local esa barra es
           más baja y transparente, por eso no se veía al probar. */
        .block-container {
            padding-top: 4.5rem !important;
            padding-bottom: 2rem;
        }
        .stApp {
            background-color: #ffffff !important;
        }

        /* --- 2. Barra lateral --- */
        [data-testid="stSidebar"] {
            background-color: #f0f0f0 !important;
        }
        /* El selector universal apagaba también el texto de las alertas de
           stock (sin stock / stock bajo), que es justo lo que debe saltar a
           la vista. Se excluyen las alertas para que conserven su color. */
        [data-testid="stSidebar"] *:not([data-testid="stAlertContainer"]):not([data-testid="stAlertContainer"] *) {
            color: #000000 !important;
        }

        /* Un st.markdown que solo trae <style> no se ve, pero su caja
           seguía ocupando un hueco de 16 px en la columna (el espacio entre
           elementos). Se esconde la caja; el <style> se sigue aplicando
           aunque esté dentro de algo escondido. */
        [data-testid="stElementContainer"]:has(> [data-testid="stMarkdown"] [data-testid="stMarkdownContainer"] > style:only-child) {
            display: none !important;
        }

        /* Columnas vacías (las que se dejan para que un campo no ocupe
           todo el ancho): en el teléfono se apilan y cada una dejaba un
           hueco. Ahí no hacen falta. */
        @media (max-width: 640px) {
            [data-testid="stColumn"]:not(:has([data-testid="stElementContainer"], [data-testid="stPopover"])) {
                display: none !important;
            }
        }

        /* El título de cada módulo, en el teléfono: a 1,75rem partía en
           tres renglones nombres como «Pagos a Laboratorios». */
        @media (max-width: 640px) {
            .bv-titulo { font-size: 1.35rem !important; }
            /* Los títulos de sección, por debajo del de módulo y no por
               encima; y el contenido empieza bajo la barra de arriba
               (60 px), que se comía la mitad del título. */
            [data-testid="stMarkdownContainer"] h3:not(.bv-titulo) { font-size: 1.15rem !important; }
            [data-testid="stMarkdownContainer"] h4 { font-size: 1.05rem !important; }
            [data-testid="stMarkdownContainer"] h5 { font-size: 1rem !important; }
            /* La barrita de las tablas (lupa, descarga, pantalla completa)
               en el teléfono se ve siempre y se montaba sobre el texto de
               encima. Un margen y queda en su sitio. */
            [data-testid="stElementContainer"]:has([data-testid="stDataFrame"]) {
                margin-top: 2.25rem !important;
            }
        }

        /* Los títulos de sección, un escalón por debajo del título del
           módulo (antes medían lo mismo y solo los distinguía la raya
           rosada). En el teléfono, la regla de arriba los baja más. */
        [data-testid="stMarkdownContainer"] h3:not(.bv-titulo) {
            font-size: 1.45rem;
        }

        /* Un botón desactivado tiene que verse desactivado: la regla de
           p y label en negro también pintaba de negro su letra, y quien
           lo tocaba no entendía por qué no pasaba nada. */
        button:disabled p, button:disabled div {
            color: #9e9e9e !important;
        }
        button:disabled {
            cursor: not-allowed !important;
        }

        /* Filas de cifras (st.metric) en un contenedor con key «cifras_…»:
           sin el borde de todo contenedor, y en el teléfono de dos en dos
           en vez de una debajo de otra (llenaban la primera pantalla). */
        [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"][class*="st-key-cifras_"] {
            border: none !important; padding: 0 !important; box-shadow: none !important;
        }
        @media (max-width: 640px) {
            [class*="st-key-cifras_"] [data-testid="stHorizontalBlock"] {
                flex-wrap: wrap !important; gap: 0.75rem !important;
            }
            [class*="st-key-cifras_"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                flex: 1 1 calc(50% - 0.75rem) !important;
                min-width: calc(50% - 0.75rem) !important;
                width: calc(50% - 0.75rem) !important;
            }
        }

        /* Números de factura, cédulas y fórmulas entre `comillas`: Streamlit
           los pinta en verde, que en esta paleta parece un aviso de «todo
           bien». Gris oscuro sobre gris claro: se distinguen sin colorear. */
        [data-testid="stMarkdownContainer"] :not(pre) > code {
            color: #222222 !important;
            background: #f0f0f0 !important;
            padding: 1px 5px !important;
            border-radius: 4px !important;
        }

        /* Aviso de confirmación («Gasto guardado», «Factura actualizada»...).
           El toast de Streamlit salía pequeño en la esquina de arriba a la
           derecha y casi nadie lo veía: editando una factura, había que
           subir hasta arriba para saber si se había guardado. Aquí: una
           burbuja verde flotante abajo al centro, cerca del botón que se
           acaba de tocar, en PC y en el teléfono. Se va sola (3 s). Queda
           por debajo de la lupa del Historial (bottom 76-86 px), no encima. */
        [data-testid="stToastContainer"] {
            left: 50% !important;
            right: auto !important;
            top: auto !important;
            bottom: max(20px, env(safe-area-inset-bottom)) !important;
            transform: translateX(-50%) !important;
            width: max-content !important;
            max-width: calc(100vw - 24px) !important;
            margin: 0 !important;
            z-index: 1000002 !important;
        }
        /* Streamlit le pone márgenes propios a la lista de avisos: en el
           teléfono la corrían 16 px a la derecha. */
        [data-testid="stToastContainer"] ol,
        [data-testid="stToastContainer"] li {
            margin: 0 !important;
            padding: 0 !important;
        }
        [data-testid="stToast"] {
            width: auto !important;
            max-width: calc(100vw - 24px) !important;
            margin: 0 !important;
            box-sizing: border-box !important;
            background: #1e8e5a !important;
            border: none !important;
            border-radius: 999px !important;
            box-shadow: 0 8px 24px rgba(0, 0, 0, 0.28) !important;
            padding: 12px 22px !important;
            animation: bv-aviso-entra 0.25s ease-out;
        }
        /* Icono y texto en la misma línea, centrados: Streamlit deja el
           texto con un margen de arriba y en la píldora quedaba más bajo
           que el ✅ y cortado por abajo. */
        [data-testid="stToast"] > div {
            display: flex !important;
            align-items: center !important;
            gap: 10px !important;
        }
        [data-testid="stToast"] > div > div,
        [data-testid="stToastText"],
        [data-testid="stToastText"] [data-testid="stMarkdownContainer"] {
            margin: 0 !important;
            padding: 0 !important;
        }
        [data-testid="stToast"] [data-testid="stToastText"] p {
            font-size: 1rem !important;
            font-weight: 600 !important;
            line-height: 1.35 !important;
            color: #ffffff !important;
            margin: 0 !important;
            padding: 0 !important;
        }
        /* Sin la ✕: se va sola, y en una píldora la equis estorba. */
        [data-testid="stToast"] button { display: none !important; }
        [data-testid="stToastDynamicIcon"] { font-size: 1.25rem !important; }
        @keyframes bv-aviso-entra {
            from { opacity: 0; transform: translateY(14px); }
            to   { opacity: 1; transform: translateY(0); }
        }

        /* --- 3. Tipografía general --- */
        h1, h2, h3, h4, h5, h6 {
            color: #000000 !important;
        }
        /* Etiqueta de riesgo: la regla "div, span" es demasiado amplia
           y puede pintarse encima de colores de alerta; limitamos al texto
           principal evitando sobreescribir componentes específicos. */
        p, label {
            color: #000000 !important;
        }

        /* --- 4. VARIABLES COMPARTIDAS DE CAMPO DE ENTRADA ---
           Todos los inputs (text, number, date, textarea, select)
           comparten un único bloque de reglas para garantizar
           uniformidad y evitar declaraciones duplicadas que
           creen bordes dobles o cortados.
        */

        /* 4a. Limpiar contenedores intermedios de Streamlit.
               Streamlit envuelve cada widget en 1-3 divs antes
               de llegar al elemento nativo; esos divs no deben
               tener borde propio ni fondo de color para no
               interferir con el borde del elemento interior. */
        .stTextInput > div,
        .stTextInput > div > div,
        .stNumberInput > div,
        .stNumberInput > div > div,
        .stTextArea > div,
        .stTextArea > div > div,
        .stDateInput > div,
        .stDateInput > div > div,
        .stSelectbox > div,
        .stSelectbox > div > div {
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            outline: none !important;
        }

        /* 4b. Elemento nativo: input, textarea y el control
               interno de BaseWeb para selectbox.
               Usamos box-sizing: border-box para que el
               border-radius y el padding no rompan el ancho. */
        .stTextInput input,
        .stNumberInput input,
        .stTextArea textarea,
        .stDateInput input {
            background-color: #f2f2f2 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 6px !important;
            color: #000000 !important;
            padding: 8px 12px !important;
            font-size: 0.9375rem !important;
            box-sizing: border-box !important;
            box-shadow: none !important;
            outline: none !important;
            width: 100% !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
        }

        /* 4c. Selectbox — borde solo en el control, no en el label
               El div[data-testid="stSelectbox"] contiene tanto el label como el control.
               Si le ponemos borde al wrapper entero, el label queda dentro del recuadro
               (feo). La solución: wrapper sin borde, y usamos :last-child para apuntar
               solo al div del control de BaseWeb — selector estructural que React no pisa. */

        /* Wrapper externo: sin borde, solo posicionamiento */
        div[data-testid="stSelectbox"] {
            background-color: transparent !important;
            border: none !important;
            padding: 0 !important;
        }

        /* Label del selectbox: estilo limpio, fuera del recuadro */
        div[data-testid="stSelectbox"] > label {
            font-size: 0.875rem !important;
            font-weight: 500 !important;
            color: #000000 !important;
            margin-bottom: 4px !important;
            display: block !important;
        }

        /* El control visible: el div que envuelve al BaseWeb select.
           Usamos > div:last-child que apunta al contenedor del control
           (después del label), estable estructuralmente ante re-renders. */
        div[data-testid="stSelectbox"] > div:last-child {
            background-color: #f2f2f2 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 6px !important;
        }

        /* Todos los divs internos de BaseWeb: transparent */
        div[data-testid="stSelectbox"] [data-baseweb="select"],
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        div[data-testid="stSelectbox"] div[role="combobox"] {
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            outline: none !important;
        }

        /* Control BaseWeb primer div — altura y padding consistentes con inputs */
        div[data-testid="stSelectbox"] [data-baseweb="select"] > div:first-child {
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
            min-height: 38px !important;
            padding: 6px 10px !important;
        }

        /* Texto del valor seleccionado */
        div[data-testid="stSelectbox"] [data-baseweb="select"] span,
        div[data-testid="stSelectbox"] [data-baseweb="select"] p {
            color: #000000 !important;
            background-color: transparent !important;
            font-size: 0.9375rem !important;
        }

        /* Flecha chevron */
        div[data-testid="stSelectbox"] [data-baseweb="select"] svg {
            fill: #555555 !important;
        }

        /* Foco: borde rojo suave en el control */
        div[data-testid="stSelectbox"] > div:last-child:focus-within {
            border-color: #d50000 !important;
            box-shadow: 0 0 0 3px rgba(213,0,0,0.16) !important;
        }

        /* Menú desplegable (popover) */
        [data-baseweb="popover"] {
            border-radius: 8px !important;
            overflow: hidden !important;
        }
        [data-baseweb="popover"] [data-baseweb="menu"] {
            background-color: #f8f8f8 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 8px !important;
            box-shadow: 0 4px 16px rgba(0,0,0,0.10) !important;
        }
        [data-baseweb="popover"] [role="option"] {
            background-color: #f8f8f8 !important;
            color: #000000 !important;
            padding: 9px 14px !important;
            font-size: 0.875rem !important;
        }
        [data-baseweb="popover"] [role="option"]:hover {
            background-color: #ffe0e0 !important;
            color: #000000 !important;
        }
        [data-baseweb="popover"] [aria-selected="true"] {
            background-color: #f5c2c2 !important;
            color: #000000 !important;
            font-weight: 600 !important;
        }

                /* 4d. Multiselect — misma estrategia: borde solo en el control, label afuera */
        div[data-testid="stMultiSelect"] {
            background-color: transparent !important;
            border: none !important;
            padding: 0 !important;
        }
        div[data-testid="stMultiSelect"] > div:last-child {
            background-color: #f2f2f2 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 6px !important;
        }
        div[data-testid="stMultiSelect"] [data-baseweb="select"],
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        div[data-testid="stMultiSelect"] [data-baseweb="select"] > div:first-child {
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
        }
        div[data-testid="stMultiSelect"] > div:last-child:focus-within {
            border-color: #d50000 !important;
            box-shadow: 0 0 0 3px rgba(213,0,0,0.16) !important;
        }
        div[data-testid="stMultiSelect"] [data-baseweb="tag"] {
            background-color: #ffb8b8 !important;
            border-radius: 4px !important;
            color: #000000 !important;
            border: 1px solid #f09090 !important;
        }

                /* 4e. Foco: borde rojo suave + glow discreto.
               Para el selectbox se usa :focus-within porque
               el foco real cae en el <input> hijo oculto. */
        .stTextInput input:focus,
        .stNumberInput input:focus,
        .stTextArea textarea:focus,
        .stDateInput input:focus {
            border-color: #d50000 !important;
            box-shadow: 0 0 0 3px rgba(213, 0, 0, 0.18) !important;
            outline: none !important;
        }
        /* Desde Streamlit 1.67 la fecha no es un <input> visible: se pinta
           en stDateInputField (día / mes / año sueltos) y el <input> queda
           escondido. La regla 4a le quitaba el borde a ese contenedor y la
           fecha salía como texto suelto, sin recuadro. Mismo aspecto que
           los demás campos. */
        .stDateInput [data-testid="stDateInputField"] {
            background-color: #f2f2f2 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 6px !important;
            /* Sin relleno a la izquierda: los trozos de la fecha ya traen
               el suyo, y con los dos la fecha quedaba más adentro que el
               texto de los demás campos. */
            padding: 0 12px 0 0 !important;
            box-sizing: border-box !important;
            transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
        }
        .stDateInput [data-testid="stDateInputField"]:focus-within {
            border-color: #d50000 !important;
            box-shadow: 0 0 0 3px rgba(213, 0, 0, 0.18) !important;
        }
        .stSelectbox [data-baseweb="select"] > div:first-child:focus-within,
        .stMultiSelect [data-baseweb="select"] > div:first-child:focus-within {
            border-color: #d50000 !important;
            box-shadow: 0 0 0 3px rgba(213, 0, 0, 0.18) !important;
        }

        /* --- 5. Botones --- */
        .stButton > button {
            background-color: #ffb8b8 !important;
            color: #000000 !important;
            border: 1px solid #f09090 !important;
            border-radius: 6px !important;
            font-weight: 600 !important;
            padding: 6px 16px !important;
            transition: background-color 0.2s ease, box-shadow 0.2s ease !important;
        }
        .stButton > button:hover {
            background-color: #ff9e9e !important;
            color: #000000 !important;
            box-shadow: 0 2px 6px rgba(0,0,0,0.12) !important;
        }
        .stButton > button:active {
            background-color: #f58888 !important;
        }
        /* Botón primario explícito (type="primary"). También los de
           descarga: sin ellos, «Descargar informe del mes» y los demás
           botones de descarga principales salían con el texto negro sobre
           el rojo, que casi no se lee. */
        .stButton > button[kind="primary"],
        .stDownloadButton > button[kind="primary"],
        .stFormSubmitButton > button[kind="primaryFormSubmit"] {
            background-color: #d50000 !important;
            color: #ffffff !important;
            border-color: #a80000 !important;
        }
        .stButton > button[kind="primary"]:hover,
        .stDownloadButton > button[kind="primary"]:hover,
        .stFormSubmitButton > button[kind="primaryFormSubmit"]:hover {
            background-color: #a80000 !important;
            color: #ffffff !important;
        }
        .stButton > button[kind="primary"]:active,
        .stFormSubmitButton > button[kind="primaryFormSubmit"]:active {
            background-color: #8f0000 !important;
        }
        /* La etiqueta visible del botón es un <p> hijo, y la regla global
           "p, label {color:#000}" le gana por apuntar directo al elemento.
           Sin estos dos selectores el texto blanco del botón primario nunca
           llega a verse: se renderiza negro sobre rojo. */
        .stButton > button[kind="primary"] p,
        .stButton > button[kind="primary"] div,
        .stButton > button[kind="primary"] label,
        .stDownloadButton > button[kind="primary"] p,
        .stDownloadButton > button[kind="primary"] div,
        .stFormSubmitButton > button[kind="primaryFormSubmit"] p,
        .stFormSubmitButton > button[kind="primaryFormSubmit"] div,
        .stFormSubmitButton > button[kind="primaryFormSubmit"] label,
        /* En el sidebar hace falta repetir el selector con el prefijo del
           propio sidebar: la regla que pinta todo de negro allí lleva dos
           :not() y por eso gana en especificidad a la versión corta. */
        [data-testid="stSidebar"] .stButton > button[kind="primary"] p,
        [data-testid="stSidebar"] .stButton > button[kind="primary"] div,
        [data-testid="stSidebar"] .stButton > button[kind="primary"] label {
            color: #ffffff !important;
        }

        /* --- 5a. Botón discreto (type="tertiary") ---
           La regla general de arriba pinta de rosado TODO botón, así que
           los que el código marca como discretos (p. ej. «Ocultar» un
           laboratorio, pensado para no llamar más la atención que
           «Renombrar») salían igual de rosados que los demás. Ahora se
           ven como un enlace gris. */
        .stButton > button[kind="tertiary"] {
            background-color: transparent !important;
            border: 1px solid transparent !important;
            box-shadow: none !important;
        }
        .stButton > button[kind="tertiary"]:hover {
            background-color: #f2f2f2 !important;
            box-shadow: none !important;
        }
        .stButton > button[kind="tertiary"] p {
            color: #5f6368 !important;
            font-weight: 500 !important;
            text-decoration: underline;
            text-underline-offset: 3px;
        }

        /* --- 5b. Menú lateral: blanco lo que no está abierto ---
           Todos los botones del menú eran del rosado general de la app, y
           de un vistazo costaba ver en qué módulo estabas: el activo era
           solo un rosado más fuerte entre rosados. Ahora los que no están
           abiertos son blancos con borde gris, y el abierto, rojo, resalta
           solo. Solo dentro de la barra lateral: el resto de botones de la
           app no cambia. El selector lleva [kind] y el prefijo del
           sidebar para pesar más que la regla general de .stButton. */
        [data-testid="stSidebar"] .stButton > button[kind="secondary"] {
            background-color: #ffffff !important;
            border: 1px solid #d9d9d9 !important;
            box-shadow: none !important;
        }
        [data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
            background-color: #fff0f0 !important;
            border-color: #e57373 !important;
        }
        [data-testid="stSidebar"] .stButton > button[kind="secondary"]:active {
            background-color: #ffe0e0 !important;
        }

        /* --- 6. Tabs --- */
        .stTabs [data-baseweb="tab-list"] {
            background-color: #f0f0f0 !important;
            border-radius: 6px 6px 0 0 !important;
            gap: 2px !important;
        }
        .stTabs [data-baseweb="tab"] {
            color: #555555 !important;
            border-radius: 6px 6px 0 0 !important;
            font-weight: 500 !important;
        }
        .stTabs [aria-selected="true"] {
            background-color: #ffffff !important;
            color: #d50000 !important;
            border-bottom: 2px solid #d50000 !important;
            font-weight: 700 !important;
        }
        .stTabs [data-baseweb="tab"]:hover {
            background-color: #e8e8e8 !important;
            color: #000000 !important;
        }

        /* --- 7. Dataframes / tablas --- */
        .stDataFrame {
            background-color: #ffffff !important;
        }
        .stDataFrame thead th {
            background-color: #f0f0f0 !important;
            color: #000000 !important;
            border: 1px solid #d0d0d0 !important;
            font-weight: 700 !important;
        }
        .stDataFrame tbody td {
            color: #000000 !important;
            border: 1px solid #e0e0e0 !important;
        }

        /* --- 8. Alertas (success, info, warning, error) ---
           El recuadro visible NO es .stAlert (ese es un envoltorio exterior)
           sino [data-testid="stAlertContainer"], al que Streamlit ya aplica
           el tinte semántico. Pintar .stAlert de gris solo ensuciaba el fondo
           por detrás de un tinte translúcido, y forzar el texto a negro
           borraba la señal de color. Aquí se conserva el tinte y se refuerza
           con un borde lateral, para que el tipo de mensaje se lea de reojo. */
        [data-testid="stAlertContainer"] {
            border-radius: 6px !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {
            border-left: 4px solid #22c55e !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]),
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) p,
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) span {
            color: #166534 !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {
            border-left: 4px solid #ef4444 !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]),
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) p,
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) span {
            color: #991b1b !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {
            border-left: 4px solid #eab308 !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]),
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) p,
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) span {
            color: #854d0e !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) {
            border-left: 4px solid #0ea5e9 !important;
        }
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]),
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) p,
        [data-testid="stAlertContainer"]:has([data-testid="stAlertContentInfo"]) span {
            color: #075985 !important;
        }
        /* El código en línea (`texto`) dentro de una alerta hereda el color
           semántico y quedaría ilegible sobre su propio fondo: lo fijamos. */
        [data-testid="stAlertContainer"] code {
            color: #111111 !important;
            background-color: rgba(255,255,255,0.72) !important;
        }

        /* --- 9. Expander --- */
        details > summary {
            background-color: #f0f0f0 !important;
            color: #000000 !important;
            border-radius: 6px !important;
            padding: 8px 12px !important;
        }
        details[open] > summary {
            border-radius: 6px 6px 0 0 !important;
        }
        details > div {
            background-color: #ffffff !important;
            border: 1px solid #e0e0e0 !important;
            border-top: none !important;
            border-radius: 0 0 6px 6px !important;
            padding: 12px !important;
        }

        /* --- 10. Checkbox, radio, toggle --- */
        .stCheckbox label span,
        .stRadio label span {
            color: #000000 !important;
        }

        /* --- 11. Métricas (st.metric) --- */
        [data-testid="stMetricValue"] {
            color: #000000 !important;
        }
        [data-testid="stMetricLabel"] {
            color: #555555 !important;
        }

        /* --- 12. Contenedores con borde (st.container(border=True)) ---
           OJO con el nombre del testid: hasta ~1.4x el contenedor con borde
           era [data-testid="stVerticalBlockBorderWrapper"]; en Streamlit
           reciente (verificado en 1.61) ese testid ya no existe y el borde
           lo dibuja el stVerticalBlock que cuelga de un stLayoutWrapper.
           Se cubren ambos para no depender de la versión que instale el
           servidor -- requirements.txt solo fija "streamlit>=1.40".
           El hijo directo se usa a propósito: el wrapper de st.columns
           contiene un stHorizontalBlock, así que las columnas no coinciden
           con este selector y no se les pinta borde por error. */
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {
            border: 1px solid #d0d0d0 !important;
            border-radius: 10px !important;
            padding-bottom: 6px !important;
        }

        /* --- 12b. Selectbox dentro de tarjetas ---
           Antes existía aquí un bloque que coloreaba las tarjetas de
           laboratorio según [data-estado]. Ese atributo lo escribía un
           <script> incrustado con st.markdown, y Streamlit inyecta ese HTML
           vía innerHTML: por especificación, los <script> insertados así
           NO se ejecutan, así que el atributo nunca existía y el bloque
           entero era código muerto. Ahora el color del estado se dibuja
           como una franja HTML dentro de la tarjeta (módulo 5), que sí se
           renderiza siempre.
           Estas reglas de selectbox estaban duplicadas una vez por cada
           trabajo listado; aquí se declaran una sola vez. */
        [data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stSelectbox"],
        [data-testid="stLayoutWrapper"] div[data-testid="stSelectbox"] {
            background-color: transparent !important;
            border: none !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stSelectbox"] > div:last-child,
        [data-testid="stLayoutWrapper"] div[data-testid="stSelectbox"] > div:last-child {
            background-color: #f2f2f2 !important;
            border: 1.5px solid #b0b0b0 !important;
            border-radius: 6px !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stSelectbox"] [data-baseweb="select"],
        [data-testid="stVerticalBlockBorderWrapper"] div[data-testid="stSelectbox"] [data-baseweb="select"] > div,
        [data-testid="stLayoutWrapper"] div[data-testid="stSelectbox"] [data-baseweb="select"],
        [data-testid="stLayoutWrapper"] div[data-testid="stSelectbox"] [data-baseweb="select"] > div {
            background-color: transparent !important;
            border: none !important;
            box-shadow: none !important;
        }

        /* --- 13. Spinner / Progress --- */
        .stProgress > div > div {
            background-color: #d50000 !important;
        }

        /* --- 14. Foco visible por teclado ---
           Varias reglas de arriba ponen outline:none para limpiar el borde
           de los inputs; sin esto, navegar con Tab no deja rastro visible. */
        button:focus-visible,
        [role="tab"]:focus-visible,
        summary:focus-visible,
        a:focus-visible {
            outline: 2px solid #d50000 !important;
            outline-offset: 2px !important;
        }

        /* --- 15. Hover de tarjetas: indica que la fila es manipulable --- */
        [data-testid="stVerticalBlockBorderWrapper"],
        [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {
            transition: box-shadow 0.18s ease, border-color 0.18s ease !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"]:hover,
        [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]:hover {
            box-shadow: 0 2px 10px rgba(0,0,0,0.08) !important;
            border-color: #b8b8b8 !important;
        }

        /* --- 16. Métricas: cifras largas de moneda en 4 columnas --- */
        [data-testid="stMetricValue"] {
            font-size: 1.55rem !important;
            font-variant-numeric: tabular-nums !important;
        }

        /* --- 17. Accesibilidad: respetar reduced-motion --- */
        @media (prefers-reduced-motion: reduce) {
            *, *::before, *::after {
                animation-duration: 0.01ms !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.01ms !important;
            }
        }

    </style>
""", unsafe_allow_html=True)

# =====================================================================
# 2. CONEXIÓN A SUPABASE
# =====================================================================
# Compatible con Streamlit Cloud (st.secrets) y desarrollo local (.env)
load_dotenv()
try:
    url = st.secrets["SUPABASE_URL"]
    key = st.secrets["SUPABASE_KEY"]
except Exception:
    url = os.getenv("SUPABASE_URL")
    key = os.getenv("SUPABASE_KEY")

@st.cache_resource
def init_connection():
    return create_client(url, key)


class _EscrituraQueLimpia:
    """Una escritura (insert/update/upsert/delete) a medio armar: al
    ejecutarla, vacía las cachés de lectura DE ESA TABLA."""
    def __init__(self, builder, tabla):
        self._b = builder
        self._tabla = tabla

    def __getattr__(self, nombre):
        attr = getattr(self._b, nombre)
        if nombre == "execute":
            def _execute(*a, **k):
                res = attr(*a, **k)
                limpiar_cache_datos(self._tabla)
                return res
            return _execute
        if callable(attr):
            def _encadenar(*a, **k):
                r = attr(*a, **k)
                return _EscrituraQueLimpia(r, self._tabla) if hasattr(r, "execute") else r
            return _encadenar
        return attr


class _TablaQueLimpia:
    def __init__(self, tabla, nombre_tabla):
        self._t = tabla
        self._nombre = nombre_tabla

    def __getattr__(self, nombre):
        attr = getattr(self._t, nombre)
        if nombre in ("insert", "update", "upsert", "delete"):
            def _escribir(*a, **k):
                return _EscrituraQueLimpia(attr(*a, **k), self._nombre)
            return _escribir
        return attr


class _ClienteQueLimpia:
    """
    El cliente de Supabase, igual que siempre, salvo que CUALQUIER
    escritura vacía al terminar las cachés de lectura de su tabla.

    Antes eso dependía de que cada guardado llamara a mano a
    limpiar_cache_datos(), y había ~19 escrituras que no lo hacían
    (dentro de funciones auxiliares, sobre todo). Con las lecturas en
    caché, un guardado que se olvidara de limpiar dejaría ver datos
    viejos hasta un minuto. Así no puede pasar: la limpieza va con la
    escritura misma. Las cachés son de todo el servidor, así que un
    guardado de una persona también refresca lo que ven las demás.
    """
    def __init__(self, cliente):
        self._c = cliente

    def table(self, nombre):
        return _TablaQueLimpia(self._c.table(nombre), nombre)

    def __getattr__(self, nombre):
        return getattr(self._c, nombre)


supabase = _ClienteQueLimpia(init_connection())

# NOTA: aquí vivía un "parche JS global" (styleSelects + MutationObserver)
# que pretendía reforzar el borde de los selectbox tras cada re-render.
# Nunca se ejecutó: Streamlit inyecta el HTML de unsafe_allow_html mediante
# innerHTML, y por especificación del estándar HTML los <script> insertados
# de esa forma NO corren. El HTML y el <style> hermanos sí se renderizan,
# lo que hacía que el fallo pasara desapercibido al leer el código.
# El CSS equivalente (sección 4c/4d del bloque de estilos) sí funciona y es
# quien realmente da el borde a los selectbox.

def _falta_en_la_base(error):
    """¿El error dice que la tabla o la columna NO EXISTE (y no que la base
    no respondió)? Postgres: 42703 columna, 42P01 tabla; PostgREST:
    PGRST204/PGRST205 («Could not find ... in the schema cache»)."""
    t = str(error).lower()
    return any(s in t for s in ("does not exist", "42703", "42p01", "pgrst204", "pgrst205",
                                "could not find"))


@st.cache_resource
def _esquema_conocido():
    """{(tabla, columna o None): (existe, cuándo se supo)}, de todo el servidor."""
    return {}


# Lo que existe se recuerda una hora (una columna no desaparece); lo que
# falta, 5 minutos: después de correr una migración, lo nuevo aparece solo.
_RECORDAR_SI_EXISTE, _RECORDAR_SI_FALTA = 3600, 300


def _existe_en_la_base(tabla, columna=None):
    """
    ¿Existe la tabla (o su columna)? Si la base no responde (un corte de
    red), no se concluye nada: se dice lo último que se supo, o «sí», y NO
    se guarda. Antes un fallo de un segundo se recordaba 5 minutos como
    «no existe», y la app escondía Control de calidad, el RIPS o los
    registros de Dirección Científica diciendo que faltaba la migración.
    «Sí» y no «no» cuando no se sabe nada (el servidor recién arrancado):
    todas las migraciones están corridas, y así la lectura que sigue falla
    y lo dice como lo que es, un problema de conexión, en vez de pedir una
    migración que no hace falta.
    """
    clave = (tabla, columna)
    sabido = _esquema_conocido().get(clave)
    if sabido is not None:
        existe, cuando = sabido
        if time_mod.time() - cuando < (_RECORDAR_SI_EXISTE if existe else _RECORDAR_SI_FALTA):
            return existe
    try:
        supabase.table(tabla).select(columna or "*").limit(1).execute()
        existe = True
    except Exception as e:
        if not _falta_en_la_base(e):
            logging.getLogger("boomerang").warning(
                "no se pudo saber si existe %s%s: %s", tabla, f".{columna}" if columna else "", e)
            return sabido[0] if sabido else True
        existe = False
    _esquema_conocido()[clave] = (existe, time_mod.time())
    return existe


def columna_existe(tabla, columna):
    """¿La tabla tiene esa columna? Permite que el código funcione tanto
    antes como después de correr la migración, sin romperse si todavía
    no se ha añadido la columna en Supabase."""
    return _existe_en_la_base(tabla, columna)


def tabla_existe(tabla):
    """¿Existe la tabla en Supabase? Mismo propósito que columna_existe:
    que la app funcione antes y después de correr la migración, y que si
    falta, lo diga en vez de reventar."""
    return _existe_en_la_base(tabla)


@st.cache_data(ttl=600, show_spinner=False)
def query_cached(tabla, filtros=None):
    """Caché de 10 minutos para el inventario; una escritura en él la vacía."""
    q = supabase.table(tabla).select("*")
    if filtros:
        for col, val in filtros.items():
            q = q.eq(col, val)
    return q.execute().data or []


@st.cache_resource
def _versiones_de_tablas():
    """
    Una versión por tabla, la misma para todo el servidor (todas las
    sesiones). Cada escritura en una tabla sube su versión, y consulta()
    la lleva en su clave de caché: lo que se leyó de ESA tabla se vuelve a
    leer, y lo de las demás sigue en caché.

    Antes cualquier escritura vaciaba TODAS las cachés: registrar un gasto
    en Caja hacía que el siguiente clic en Dirección Científica volviera a
    traer de Supabase las 3.572 historias y los 2.910 pacientes, y en
    Analítica las 6.476 ventas, aunque nada de eso hubiera cambiado.
    """
    return {}


def consulta(tabla, filtros=(), columnas="*", orden=None, todas=False, limite=None):
    """Lectura con caché (ver _consulta_en_cache). La versión de la tabla
    entra en la clave: una escritura en ella la vuelve a leer. (Se llama
    «version» y no «_version»: Streamlit deja fuera de la clave de caché
    los parámetros que empiezan por guion bajo.)"""
    return _consulta_en_cache(tabla, filtros, columnas, orden, todas,
                              _versiones_de_tablas().get(tabla, 0), limite)


@st.cache_data(ttl=900, show_spinner=False, max_entries=400)
def _consulta_en_cache(tabla, filtros=(), columnas="*", orden=None, todas=False, version=0,
                       limite=None):
    """
    Lectura con caché de 15 minutos, para lo que cada pantalla vuelve a pedir en
    CADA clic aunque nada haya cambiado (Streamlit corre el módulo entero,
    con todas sus pestañas, en cada interacción).

    filtros: tupla de (operación, columna, valor), con operación en
             eq, neq, gt, gte, lte, like, in (valor = tupla) u or (columna
             vacía y valor = la cadena de PostgREST, «a.eq.1,b.eq.2»).
    orden:   (columna, descendente) o None.
    todas:   pagina hasta traer todas las filas (más de 1000).

    Una escritura en la tabla cambia su versión (ver _ClienteQueLimpia):
    lo que se guarda se ve al instante, también desde otra sesión. Los 15
    minutos solo cuentan para cambios hechos POR FUERA de la app (el
    panel de Supabase, una migración).
    """
    def _aplicar(q):
        for op, col, val in filtros:
            if op == "or":
                q = q.or_(val)
            elif op == "in":
                q = q.in_(col, list(val))
            else:
                q = getattr(q, op)(col, val)
        return q
    if todas:
        return traer_todas_las_filas(
            tabla, filtros_fn=_aplicar, columnas=columnas,
            orden_col=orden[0] if orden else None,
            orden_desc=orden[1] if orden else True)
    q = _aplicar(supabase.table(tabla).select(columnas))
    if orden:
        q = q.order(orden[0], desc=orden[1])
    if limite:
        q = q.limit(limite)
    return q.execute().data or []


@st.cache_data(ttl=600, show_spinner=False)
def _ventas_activas_cacheadas():
    """Todas las ventas no anuladas, con 10 minutos de caché (una venta nueva la refresca al guardarse).

    Streamlit vuelve a ejecutar el archivo entero en CADA interacción, y
    esta tabla se releía completa cada vez: 6.420 filas son 7 viajes a
    la base por cada clic dentro de Analítica. Con la caché, los clics
    siguientes no tocan la red.

    La caché se vacía con cada escritura en la tabla, venga de la sesión
    que venga (ver limpiar_cache_datos): los 10 minutos solo cuentan para
    un cambio hecho por fuera de la app.
    """
    return traer_todas_las_filas(
        "ventas_facturacion",
        filtros_fn=lambda q: q.neq("estado", "ANULADA"),
        orden_col="fecha_venta", orden_desc=True)


@st.cache_data(ttl=600, show_spinner=False)
def _trabajos_cacheados(filtro_estado, numero_factura):
    """Los trabajos del Control de Trabajos, con 10 minutos de caché. Mismo
    motivo que arriba: se releía la tabla de ventas entera en cada
    interacción de la pantalla (cambiar un filtro, pasar de página)."""
    def _filtros(q):
        q = q.neq("estado", "ANULADA")
        # Las ventas menores (cordones, líquidos, etc.) no tienen
        # seguimiento de laboratorio -- no pertenecen a esta vista.
        q = q.not_.like("numero_factura", "MEN-%")
        if numero_factura:
            # Buscando un número, se busca en TODOS los estados: con el
            # filtro de arranque («Por entregar») una factura ya
            # entregada no saldría, y parecería que no existe.
            return q.eq("numero_factura", numero_factura)
        if filtro_estado == TRAB_POR_ENTREGAR:
            # Sin estado (no debería haber) cuenta como por entregar: es
            # mejor verlo de más que perderlo.
            q = q.or_("estado_lab.is.null,estado_lab.neq.Entregado")
        elif filtro_estado != TRAB_TODOS:
            q = q.eq("estado_lab", filtro_estado)
        return q
    return traer_todas_las_filas("ventas_facturacion", filtros_fn=_filtros)


@st.cache_data(ttl=600, show_spinner=False)
def _indice_historias_cacheado():
    """Índice de historias para el CRM (3.540 filas), con 10 minutos de caché.
    Solo las cuatro columnas que esa pantalla necesita."""
    return traer_todas_las_filas(
        "historias_clinicas",
        columnas="paciente_documento,nombre_legado,celular_legado,fecha")


@st.cache_data(ttl=600, show_spinner=False)
def _gastos_cacheados():
    """Todos los gastos, con 10 minutos de caché. Mismo motivo que arriba:
    5.050 filas, 6 viajes a la base por clic."""
    return traer_todas_las_filas("gastos_caja")


# 5 minutos: cualquier factura nueva vacía la caché al guardarse (ver
# _ClienteQueLimpia), así que el plazo solo cuenta para cambios por fuera.
@st.cache_data(ttl=300, show_spinner=False)
def _max_numero_factura_real():
    """El número de factura más alto que no viene de la migración.

    Se recalculaba en cada interacción del formulario de Nueva Venta
    --1.300 filas, dos viajes a la base por cada tecla--, solo para
    sugerir el número siguiente. La sugerencia no necesita estar al
    segundo: antes de guardar se comprueba en la base, en vivo, que el
    número no exista, y si existe se bloquea el botón.
    """
    # Sin las migradas (origen LEGADO): no pasan de BASE_FACTURACION. Son
    # ~340 filas en vez de ~1.360 (una página en vez de dos).
    filas = traer_todas_las_filas(
        "ventas_facturacion",
        filtros_fn=lambda q: q.not_.like("numero_factura", "LEG-%").neq("origen", "LEGADO"),
        columnas="numero_factura")
    return max((int(c["numero_factura"]) for c in filas
                if str(c.get("numero_factura", "")).strip().isdigit()),
               default=0)




@st.cache_data(ttl=300, show_spinner=False)
def cobros_tienen_estado():
    """¿Ya se corrió la fase 27 (pagos_saldos.estado)? Hasta entonces no
    se puede pedir esa columna: Postgres rechaza la consulta entera. Con
    caché porque recaudos_por_factura se llama en muchas pantallas."""
    return columna_existe("pagos_saldos", "estado")


def recaudos_por_factura(numeros):
    """Cuánto se ha cobrado DESPUÉS de la venta, factura por factura.

    Hace falta porque la columna 'abono' no se queda en lo que entró el
    día de la venta: cada recaudo posterior la sube, hasta igualar el
    total. Para saber qué entró en una fecha concreta hay que descontar
    esos recaudos, que ya se cuentan en su propio día.

    Devuelve {numero_factura: total recaudado}. Si la consulta falla
    devuelve (None), y quien llama debe avisar en pantalla en vez de dar
    una cifra de más por buena.
    """
    numeros = [n for n in (numeros or []) if n]
    if not numeros:
        return {}
    acumulado = {}
    # Sin los cobros anulados: al anular uno, el abono de su venta baja en
    # lo mismo, así que si aquí siguiera contando, el abono inicial de la
    # venta saldría de menos.
    _cols = "numero_factura,monto_pagado" + (",estado" if cobros_tienen_estado() else "")
    for i in range(0, len(numeros), 100):
        for p in cobros_vigentes(consulta(
                "pagos_saldos", (("in", "numero_factura", tuple(numeros[i:i + 100])),),
                columnas=_cols)):
            nf = p.get("numero_factura")
            acumulado[nf] = acumulado.get(nf, 0) + int(float(p.get("monto_pagado") or 0))
    return acumulado


def abono_inicial(venta, recaudos):
    """Lo que entró el día de la venta: el abono de ese momento, sin los
    recaudos posteriores."""
    return max(0, int(float(venta.get("abono") or 0))
               - (recaudos or {}).get(venta.get("numero_factura"), 0))


# Lo que lleva una celda de lista (SelectboxColumn) que aún no tiene
# valor. Vacía, la tabla escribe «None» en gris; con un valor que no está
# en la lista la deja en blanco. Es un espacio de ancho cero: no se ve, y
# lo leído de la tabla se vuelve a dejar vacío antes de comparar o guardar.
CELDA_SIN_ELEGIR = "\u200b"


def celda_elegida(v):
    """Lo que devolvió una celda de lista: '' si quedó sin elegir."""
    try:
        if v is None or bool(pd.isna(v)):
            return ""
    except (TypeError, ValueError):
        pass
    return "" if str(v) == CELDA_SIN_ELEGIR else str(v).strip()


# Las cachés hechas a mano para una tabla: se vacían cuando se escribe
# en ella. (consulta() no está: va por la versión de la tabla.)
_CACHES_DE_TABLA = {
    "ventas_facturacion": ("_ventas_activas_cacheadas", "_max_numero_factura_real",
                           "_trabajos_cacheados"),
    "gastos_caja": ("_gastos_cacheados",),
    "historias_clinicas": ("_indice_historias_cacheado",),
    "laboratorios": ("_catalogo_laboratorios",),
    "inventario": ("query_cached",),
    "usuarios_app": ("_filas_usuarios",),
}


def limpiar_cache_datos(tabla=None):
    """
    Lo leído de `tabla` se vuelve a leer en el siguiente clic. La llama
    sola cada escritura (ver _ClienteQueLimpia), con su tabla.

    Sin tabla (las llamadas a mano que quedan después de guardar) no hace
    nada más: la escritura ya refrescó lo suyo. Antes vaciaba todas las
    cachés del servidor, y cada guardado obligaba a todas las pantallas
    de todos los usuarios a volver a leer la base entera.
    """
    if tabla is None:
        return
    _v = _versiones_de_tablas()
    _v[tabla] = _v.get(tabla, 0) + 1
    for _nombre in _CACHES_DE_TABLA.get(tabla, ()):
        try:
            globals()[_nombre].clear()
        except Exception:
            pass

# =====================================================================
# 3. SISTEMA DE AUTENTICACIÓN Y ROLES LOCALES (PERSISTENCIA DIARIA)
# =====================================================================
# ── Usuarios del sistema ──────────────────────────────────────────────
# Los usuarios y sus contraseñas se manejan en ⚙️ Configuración → Usuarios.
# NUNCA escribas contraseñas ni sus hashes en este archivo: el repositorio
# es público.
# Métodos de pago que un cliente puede usar para pagar (venta o recaudo de
# saldo). ADDI y CODENSA son plataformas de crédito/compra-ahora-paga-después;
# junto con BOLD (pasarela de tarjeta), son los que cobran una comisión al
# negocio -- por eso son los que activan el campo de "% de recargo".
METODOS_PAGO_VENTA = ["EFECTIVO", "BOLD", "ADDI", "CODENSA", "LLAVE", "NEQUI", "DAVIPLATA"]
METODOS_PAGO_CON_RECARGO = {"BOLD", "ADDI", "CODENSA"}
# Métodos de pago para gastos del negocio (no aplican ADDI/CODENSA, que son
# líneas de crédito para clientes, no formas en que el negocio paga lo suyo).
METODOS_PAGO_GASTO = ["EFECTIVO", "BOLD", "NEQUI", "DAVIPLATA"]

# ── Usuarios (fase 30) ───────────────────────────────────────────────
# Quién entra, con qué rol y si ve Consultorio vive en la tabla
# usuarios_app, y se maneja desde ⚙️ Configuración → Usuarios. Antes la
# lista estaba aquí, con los hashes de las contraseñas y las cédulas de
# cada persona -- en un repositorio PÚBLICO. Ya no queda nada de eso en
# el código: si la tabla no se puede leer, no entra nadie, igual que no
# se podría trabajar sin la base.
@st.cache_data(ttl=60, show_spinner=False)
def _filas_usuarios():
    """Las filas de usuarios_app; None si no hay tabla o no se pudo leer."""
    try:
        return supabase.table("usuarios_app").select("*").execute().data or []
    except Exception:
        logging.getLogger("boomerang").exception("leer usuarios_app")
        return None


def usuarios_de_la_app(con_inactivos=False):
    """{usuario: datos de sesión}. Sin los inactivos, salvo que se pidan."""
    todos = {f["usuario"]: como_sesion(f) for f in (_filas_usuarios() or [])}
    return todos if con_inactivos else {u: d for u, d in todos.items() if d["activo"]}


# Quién firma la receta cuando la historia no dice quién atendió, o
# cuando quien atendió no tiene anotados su nombre completo y su tarjeta
# profesional (Configuración › Usuarios). Es lo que la receta decía
# siempre.
PROFESIONAL_POR_DEFECTO = {"nombre": "MATEO FELIPE FELICIANO", "documento": "1022396649",
                           "firma": "Mateo F. Feliciano L.", "titulo": "Optómetra U.L.S.",
                           "tarjeta": "1022396649"}


def profesional_de_la_receta(historia):
    """Nombre, documento, firma y tarjeta profesional de quien atendió."""
    usuario = str((historia or {}).get("profesional_usuario") or "").strip()
    fila = next((f for f in (_filas_usuarios() or []) if usuario and f.get("usuario") == usuario),
                None) or {}
    nombre = " ".join(str(fila.get("nombre_profesional") or "").split())
    tarjeta = str(fila.get("tarjeta_profesional") or "").strip()
    if not nombre or not tarjeta or tarjeta == PROFESIONAL_POR_DEFECTO["tarjeta"]:
        return dict(PROFESIONAL_POR_DEFECTO)
    return {"nombre": nombre.upper(), "documento": usuario if usuario.isdigit() else "",
            "firma": nombre.title(), "titulo": "Optómetra", "tarjeta": tarjeta}


def get_image_base64(path):
    if os.path.exists(path):
        with open(path, "rb") as img_file:
            return base64.b64encode(img_file.read()).decode()
    return None

# ── Token de sesión ───────────────────────────────────────────────────
# El token anterior era base64("usuario||fecha"). Base64 no es cifrado:
# es una forma de escribir, y se revierte sin ninguna clave. Cualquiera
# podía fabricar el de otro usuario y entrar sin contraseña -- y el
# usuario administrador es la cédula que va impresa como NIT en todas las
# facturas, así que la llave estaba en manos de cualquier paciente.
#
# Ahora el token lleva una firma HMAC-SHA256 con una clave que solo
# conoce el servidor. El contenido sigue siendo legible (no hace falta
# esconderlo) pero ya no se puede fabricar uno válido sin la clave.
def _clave_firma():
    """Clave para firmar la sesión. Sin ella no se acepta ningún token."""
    try:
        return st.secrets["AUTH_SECRET"]
    except Exception:
        return os.getenv("AUTH_SECRET", "")


def _firmar_token(user_id):
    cuerpo = f"{user_id}||{now_co().strftime('%Y-%m-%d')}"
    clave = _clave_firma()
    if not clave:
        return ""
    firma = hmac.new(clave.encode(), cuerpo.encode(), hashlib.sha256).hexdigest()
    return base64.urlsafe_b64encode(f"{cuerpo}||{firma}".encode()).decode()


def _verificar_token(token):
    """Devuelve el usuario del token, o None. Ante la duda, None.

    Si no hay clave configurada NO se acepta nada: es preferible que
    alguien tenga que volver a escribir su contraseña a que un token
    falsificado entre porque el servidor está a medio configurar."""
    clave = _clave_firma()
    if not clave or not token:
        return None
    try:
        crudo = base64.urlsafe_b64decode(token.encode()).decode("utf-8")
        user_id, fecha, firma = crudo.split("||")
    except Exception:
        return None
    _usuarios = usuarios_de_la_app()
    if fecha != now_co().strftime("%Y-%m-%d") or user_id not in _usuarios:
        return None
    esperada = hmac.new(clave.encode(), f"{user_id}||{fecha}".encode(),
                        hashlib.sha256).hexdigest()
    # compare_digest y no '==': comparar cadenas normalmente tarda más
    # cuanto más coincidan, y ese tiempo deja adivinar la firma carácter
    # a carácter.
    if not hmac.compare_digest(firma, esperada):
        return None
    return _usuarios[user_id]


@st.cache_resource
def _intentos_de_ingreso():
    """Los fallos de contraseña por usuario, compartidos por TODAS las
    sesiones del servidor (ver nucleo/ingreso.py): abrir otra pestaña no
    reinicia la cuenta."""
    return {}


if "user_info" not in st.session_state: st.session_state.user_info = None

if st.session_state.user_info is None and "auth_token" in st.query_params:
    _usuario_token = _verificar_token(st.query_params.get("auth_token"))
    if _usuario_token:
        st.session_state.user_info = _usuario_token
    else:
        # Token inválido, caducado o firmado con otra clave: se descarta
        # para que no quede pegado en la URL intentándolo en cada recarga.
        del st.query_params["auth_token"]

# Cada pasada se mira que el usuario siga activo, y se toman de la base su
# rol y si entra a Consultorio: quitarle el acceso o cambiarle el rol a
# alguien vale desde su siguiente clic, no desde que vuelva a entrar.
if st.session_state.user_info:
    _yo_ahora = usuarios_de_la_app().get(st.session_state.user_info.get("id"))
    if _yo_ahora is None:
        st.session_state.user_info = None
        if "auth_token" in st.query_params:
            del st.query_params["auth_token"]
    else:
        st.session_state.user_info = _yo_ahora

if not st.session_state.user_info:
    st.markdown("<br><br><br>", unsafe_allow_html=True)
    col_l1, col_l2, col_l3 = st.columns([1, 1.2, 1])
    with col_l2:
        with st.container(border=True):
            # Solo usamos logo.png (modo claro)
            b64_logo = get_image_base64("logo.png")
            if b64_logo:
                st.markdown(f'<div style="text-align: center;"><img src="data:image/png;base64,{b64_logo}" width="80%"></div><br>', unsafe_allow_html=True)
            else:
                st.markdown("<h2 style='text-align: center; color:#000000;'>👓 Boomerang Visión</h2>", unsafe_allow_html=True)
            
            st.markdown("<p style='text-align: center; color: #555;'>Ingreso al Sistema Central</p>", unsafe_allow_html=True)
            user_input = st.text_input("Usuario (Documento)")
            pass_input = st.text_input("Contraseña", type="password")
            
            if st.button("🔐 Iniciar Sesión", type="primary", use_container_width=True):
                user_clean = user_input.strip().lower()
                _usuarios_login = usuarios_de_la_app()
                _intentos = _intentos_de_ingreso()
                _ahora_ing = time_mod.time()
                _espera = segundos_de_bloqueo(_intentos, user_clean, _ahora_ing)
                if _espera:
                    # Ni se mira la contraseña: así, probar más no sirve de nada.
                    st.error(f"⚠️ Demasiados intentos fallidos con este usuario. Espera "
                             f"{max(1, round(_espera / 60))} minuto(s) y vuelve a intentarlo.")
                elif user_clean in _usuarios_login and bcrypt.checkpw(pass_input.strip().encode(), _usuarios_login[user_clean]["hash"].encode()):
                    olvidar_fallos(_intentos, user_clean)
                    st.session_state.user_info = _usuarios_login[user_clean]
                    nuevo_token = _firmar_token(user_clean)
                    if nuevo_token:
                        st.query_params["auth_token"] = nuevo_token
                    st.rerun()
                elif _filas_usuarios() is None:
                    # No es que la contraseña esté mal: no se pudo leer la
                    # lista. Decirlo evita que alguien la cambie sin motivo.
                    _filas_usuarios.clear()
                    st.error("⚠️ No se pudo leer la lista de usuarios (la base no "
                             "responde). Espera un momento y vuelve a intentarlo.")
                else:
                    anotar_fallo(_intentos, user_clean, _ahora_ing)
                    st.error("⚠️ Usuario o contraseña incorrectos.")
            if not _clave_firma():
                st.caption("⚠️ Falta configurar `AUTH_SECRET`. Puedes entrar con "
                           "usuario y contraseña, pero la sesión no se recordará "
                           "al recargar.")
    st.stop()












# =====================================================================
# CUANDO ALGO FALLA, QUE SE SEPA
# =====================================================================
# Había trece sitios que escribían en la base dentro de un try y, si
# fallaba, seguían como si nada: ni un aviso en pantalla ni una línea en
# ningún registro. El peor caso no es que falle -- es que el usuario vea
# "guardado" y no lo esté. Eso no se descubre nunca mirando la pantalla.
#
# Esta función hace dos cosas con un fallo:
#
#   1. Lo escribe en el registro del servidor (en Streamlit Cloud se ve
#      en "Manage app" -> los logs), con la traza completa y quién
#      estaba usando la aplicación. Es lo único que queda después de
#      cerrar el navegador.
#   2. Lo apunta en la sesión para mostrarlo EN PANTALLA y que no se lo
#      lleve el próximo st.rerun(). Un st.warning suelto antes de un
#      rerun no se ve nunca (y un toast se desvanece en segundos): para
#      un fallo eso no sirve.
_REGISTRO = logging.getLogger("boomerang")
if not _REGISTRO.handlers:
    _mano = logging.StreamHandler()
    _mano.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s boomerang | %(message)s"))
    _REGISTRO.addHandler(_mano)
    _REGISTRO.setLevel(logging.INFO)

MAX_FALLOS_EN_PANTALLA = 5


def reportar_fallo(que_no_se_pudo, error, aviso=True):
    """
    Deja constancia de un fallo en vez de tragárselo.

    `que_no_se_pudo` se le muestra al usuario tal cual, así que se
    escribe en claro y diciendo qué quedó sin hacer: no "error en
    update", sino "no se pudo anotar el movimiento de inventario".
    """
    quien = (st.session_state.get("user_info") or {}).get("nombre", "sin sesión")
    _REGISTRO.error("%s | usuario: %s | %s: %s", que_no_se_pudo, quien,
                    type(error).__name__, error, exc_info=True)
    if not aviso:
        return
    fallos = st.session_state.setdefault("fallos_recientes", [])
    detalle = f"{type(error).__name__}: {error}"
    # Sin repetir el mismo fallo cinco veces si la pantalla se recarga.
    if any(f["que"] == que_no_se_pudo and f["detalle"] == detalle for f in fallos):
        return
    fallos.append({"hora": now_co().strftime("%H:%M"),
                   "que": que_no_se_pudo, "detalle": detalle})
    del fallos[:-MAX_FALLOS_EN_PANTALLA]


def leer(que, funcion, *args, **kwargs):
    """
    Una lectura sin la que la pantalla no tiene qué mostrar (las ventas
    del día en Caja, los trabajos en Control de Trabajos...).

    Si la base no responde, antes salía el error genérico de Streamlit en
    rojo («This app has encountered an error»), sin decir qué pasó ni qué
    hacer. Ahora sale un aviso claro, con un botón para volver a
    intentar, y la pantalla se detiene ahí: seguir con una lista vacía
    diría que no hay ventas cuando sí las hay.
    """
    try:
        return funcion(*args, **kwargs)
    except Exception as e:
        reportar_fallo(f"leer {que}", e, aviso=False)
        st.error(f"⚠️ No se pudo leer {que}: la base de datos no respondió. Suele ser el "
                 "internet; lo que ya estaba guardado no se perdió.")
        if st.button("🔄 Volver a intentar", type="primary",
                     key="reintentar_" + re.sub(r"\W+", "_", que)):
            st.rerun()
        st.stop()


def traer_todas_las_filas(tabla, filtros_fn=None, orden_col=None, orden_desc=True, columnas="*"):
    """
    Trae TODAS las filas de una tabla, sin importar el límite de 1000
    filas por request que aplica por defecto la API de Supabase.
    Pagina en bloques de 1000 usando .range() hasta agotar los datos.

    filtros_fn: función opcional que recibe la query y le aplica
    filtros (.eq(), .neq(), etc.) antes de paginar.
    columnas: string de columnas para .select(), por defecto todas.
    """
    BLOQUE = 1000
    todas = []
    inicio = 0
    while True:
        q = supabase.table(tabla).select(columnas)
        if filtros_fn:
            q = filtros_fn(q)
        if orden_col:
            q = q.order(orden_col, desc=orden_desc)
        bloque = q.range(inicio, inicio + BLOQUE - 1).execute().data or []
        todas.extend(bloque)
        if len(bloque) < BLOQUE:
            break
        inicio += BLOQUE
    return todas











def otras_personas_con_celular(celulares, nombre_actual):
    """
    Otras personas que aparecen en el registro antiguo con el mismo
    celular.

    OJO: no se juntan como si fueran la misma persona, y es a propósito.
    En la base hay 515 celulares compartidos por dos o más personas, uno
    de ellos por siete: son familias que dejaron un solo número. Unir
    por celular habría mezclado la fórmula de una mamá con la de su
    hijo, que es un error peor que no encontrar la ficha. Se muestran
    aparte, como una pista, y quien atiende decide.
    """
    if not celulares:
        return []
    nom_actual = normalizar_texto_busqueda(nombre_actual or "")
    try:
        cond = [f"celular_norm.like.%{t}%" for t in celulares[:10]]
        filas = supabase.table("registro_legado") \
            .select("nombre,nombre_norm,celular,cedula") \
            .or_(",".join(cond)).limit(200).execute().data or []
    except Exception:
        return []
    vistos, otras = set(), []
    for f in filas:
        nn = (f.get("nombre_norm") or "").strip()
        if not nn or nn in vistos:
            continue
        # El propio paciente aparece en sus filas del registro, a veces
        # escrito distinto ("CARLOS A. PEREZ" por "CARLOS ANDRES
        # PEREZ"). Listarlo como "otra persona" asusta sin motivo.
        if nombres_son_la_misma_persona(nn, nom_actual):
            continue
        vistos.add(nn)
        otras.append({"nombre": f.get("nombre") or nn, "cedula": f.get("cedula")})
    return otras





















def _buscar_candidatos_historial(query_texto):
    """
    Busca por documento, nombre, celular o N° de factura/trabajo en las
    tablas YA UNIFICADAS: pacientes, historias_clinicas (incluye legado
    vía nombre_legado/celular_legado) y ventas_facturacion (incluye
    legado vía titular_nombre/titular_doc/titular_tel, con numero_factura
    prefijado "LEG-" para los históricos).

    Y en registro_legado, que es el contenido del registro antiguo
    (fórmula, tipo de lente, laboratorio, lentes de contacto). Ahí la
    búsqueda va también por nombre y por celular, no solo por cédula:
    de sus 6.667 filas solo 2.518 tienen cédula resuelta, así que
    exigirla dejaría dos tercios invisibles.

    Devuelve un dict {clave_identidad: {documento, nombre, celular,
    activo, n_legado}}.
    """
    q_upper = _sanitizar_para_filtro_postgrest(normalizar_texto_busqueda(query_texto))
    q_digits = "".join(c for c in query_texto if c.isdigit())

    pac_matches, hc_matches, vf_matches, rl_matches = [], [], [], []
    error_busqueda = None
    try:
        filtros_pac = []
        if q_digits:
            filtros_pac += [f"documento.eq.{q_digits}", f"celular.eq.{q_digits}"]
        if q_upper:
            filtros_pac += filtro_nombre_por_palabras("nombre_completo", q_upper)
        if filtros_pac:
            pac_matches = consulta("pacientes", (("or", "", ",".join(filtros_pac)),), limite=20)

        filtros_hc = []
        if q_digits:
            filtros_hc += [f"paciente_documento.eq.{q_digits}",
                            f"celular_legado.eq.{q_digits}"]
        if q_upper:
            filtros_hc += filtro_nombre_por_palabras("nombre_legado", q_upper)
        if filtros_hc:
            hc_matches = consulta("historias_clinicas", (("or", "", ",".join(filtros_hc)),),
                                  limite=50)

        filtros_vf = []
        if q_digits:
            filtros_vf += [f"paciente_documento.eq.{q_digits}",
                            f"titular_doc.eq.{q_digits}",
                            f"titular_tel.eq.{q_digits}"]
            filtros_vf += filtro_busqueda_factura(q_digits)
        if q_upper:
            filtros_vf += filtro_nombre_por_palabras("titular_nombre", q_upper)
        if filtros_vf:
            vf_matches = consulta("ventas_facturacion", (("or", "", ",".join(filtros_vf)),),
                                  limite=50)

        # registro_legado: el contenido del registro antiguo. Se compara
        # contra las columnas normalizadas (nombre_norm, celular_norm),
        # que la base mantiene con el mismo criterio que
        # normalizar_texto_busqueda() -- sin eso, los 486 nombres con
        # tilde o Ñ ("SAUL PEÑA") nunca coincidirían con lo que escribe
        # quien busca ("SAUL PENA").
        filtros_rl = []
        if q_digits:
            filtros_rl += [f"cedula.eq.{q_digits}",
                            f"numero_origen.eq.{q_digits}"]
            # Contiene, no igual: una misma casilla del Excel trae a
            # veces dos celulares ("3001112233-3004445566") o uno pegado
            # a una nota. Con igualdad exacta, buscar el primero de los
            # dos no encontraba nada.
            if len(q_digits) >= 7:
                filtros_rl.append(f"celular_norm.like.%{q_digits}%")
            else:
                filtros_rl.append(f"celular_norm.eq.{q_digits}")
            filtros_rl += filtro_busqueda_factura(q_digits)
        if q_upper:
            filtros_rl += filtro_nombre_por_palabras("nombre_norm", q_upper)
        if filtros_rl:
            rl_matches = consulta(
                "registro_legado", (("or", "", ",".join(filtros_rl)),),
                columnas="id,cedula,nombre,nombre_norm,celular,hoja,fecha,"
                         "numero_origen,numero_factura,formula,descripcion,"
                         "tipo_lente,laboratorio,total,estado", limite=300)
    except Exception as e:
        error_busqueda = str(e)

    identidades = {}

    def _clave(doc, nombre):
        doc_limpio = "".join(c for c in str(doc or "") if c.isdigit())
        if doc_limpio:
            return f"DOC:{doc_limpio}"
        return f"NOM:{normalizar_texto_busqueda(nombre)}"

    for p in pac_matches:
        k = _clave(p.get("documento"), p.get("nombre_completo"))
        identidades.setdefault(k, {"documento": p.get("documento"),
                                    "nombre": p.get("nombre_completo"),
                                    "celular": p.get("celular"),
                                    "activo": False, "n_legado": 0})
        identidades[k]["activo"] = True
        identidades[k]["documento"] = p.get("documento") or identidades[k]["documento"]
        identidades[k]["nombre"] = p.get("nombre_completo") or identidades[k]["nombre"]

    for h in hc_matches:
        nombre_h = h.get("nombre_legado") or ""
        k = _clave(h.get("paciente_documento"), nombre_h)
        identidades.setdefault(k, {"documento": h.get("paciente_documento"),
                                    "nombre": nombre_h,
                                    "celular": h.get("celular_legado"),
                                    "activo": False, "n_legado": 0})
        if h.get("origen") == "LEGADO":
            identidades[k]["n_legado"] += 1

    for v in vf_matches:
        nombre_v = v.get("titular_nombre") or ""
        k = _clave(v.get("paciente_documento") or v.get("titular_doc"), nombre_v)
        identidades.setdefault(k, {"documento": v.get("paciente_documento") or v.get("titular_doc"),
                                    "nombre": nombre_v,
                                    "celular": v.get("titular_tel"),
                                    "activo": False, "n_legado": 0})
        if v.get("origen") == "LEGADO":
            identidades[k]["n_legado"] += 1

    # Trabajos del cuaderno que no llevan a nadie: ni cédula, ni nombre,
    # ni celular. Son 1.118 filas, y 859 de ellas tienen fórmula y 676
    # un importe, así que no son basura -- simplemente en el Excel nadie
    # anotó de quién eran. Lo único que las identifica es el número que
    # lleva la fila en el cuaderno, y ese número SÍ está guardado
    # (numero_origen, en 1.106 de las 1.118).
    #
    # No pueden ser un candidato de la lista: un candidato es una
    # PERSONA, y estas no lo son; juntarlas bajo una clave vacía las
    # mezclaría todas en un solo renglón falso. Así que se devuelven
    # aparte y se enseñan en su propio apartado, tal cual están.
    trabajos_sueltos = []
    for r in rl_matches:
        nombre_r = r.get("nombre") or ""
        if not (r.get("cedula") or nombre_r.strip()
                or (r.get("celular") or "").strip()):
            trabajos_sueltos.append(r)
            continue
        k = _clave(r.get("cedula"), nombre_r)
        identidades.setdefault(k, {"documento": r.get("cedula"),
                                    "nombre": nombre_r,
                                    "celular": r.get("celular"),
                                    "activo": False, "n_legado": 0})
        identidades[k]["documento"] = identidades[k]["documento"] or r.get("cedula")
        identidades[k]["celular"] = identidades[k]["celular"] or r.get("celular")
        identidades[k]["n_legado"] += 1

    # La misma persona salía DOS veces en la lista de candidatos: una
    # con su cédula (porque alguna fila sí la tenía) y otra solo con su
    # nombre (porque sus facturas viejas no la tienen). Quien busca veía
    # dos renglones iguales y tenía que abrir los dos para saber que
    # entre ambos estaba el historial completo.
    #
    # Se juntan, pero SOLO con prueba directa: que exista una fila que
    # traiga ese mismo nombre Y ese documento a la vez. No se adivina
    # nada. Por eso no se juntan por celular, que es el dato que
    # comparte la familia -- hay celulares con hasta 7 personas.
    nombre_a_doc = {}
    for fila, c_nom, c_doc in (
            [(p, "nombre_completo", "documento") for p in pac_matches]
            + [(h, "nombre_legado", "paciente_documento") for h in hc_matches]
            + [(v, "titular_nombre", "paciente_documento") for v in vf_matches]
            + [(v, "titular_nombre", "titular_doc") for v in vf_matches]
            + [(r, "nombre", "cedula") for r in rl_matches]):
        nom = normalizar_texto_busqueda(fila.get(c_nom) or "")
        doc = "".join(c for c in str(fila.get(c_doc) or "") if c.isdigit())
        if nom and doc:
            nombre_a_doc.setdefault(nom, doc)

    for clave in [k for k in identidades if k.startswith("NOM:")]:
        doc = nombre_a_doc.get(clave[4:])
        destino = f"DOC:{doc}" if doc else None
        if not destino or destino not in identidades or destino == clave:
            continue
        suelta = identidades.pop(clave)
        fusionada = identidades[destino]
        fusionada["n_legado"] += suelta.get("n_legado", 0)
        fusionada["activo"] = fusionada.get("activo") or suelta.get("activo")
        for campo in ("documento", "nombre", "celular"):
            fusionada[campo] = fusionada.get(campo) or suelta.get(campo)

    return identidades, error_busqueda, trabajos_sueltos


def _cargar_detalle_historial(doc_sel, nombre_sel):
    """
    Carga el historial completo (ficha activa + historias + ventas +
    registro antiguo) para una identidad ya resuelta, filtrando por
    documento si existe, o por nombre exacto cuando la identidad no
    tiene documento vinculado.
    """
    # Por la caché de cada tabla: el panel del historial es un fragmento y
    # volvía a leer todo esto en cada clic dentro de él.
    if doc_sel:
        pac_hist = consulta("pacientes", (("eq", "documento", doc_sel),))
        hist_data = consulta("historias_clinicas", (("eq", "paciente_documento", doc_sel),),
                             orden=("fecha", True))
        ventas_data = consulta("ventas_facturacion", (("eq", "paciente_documento", doc_sel),))
    else:
        pac_hist = []
        hist_data = consulta("historias_clinicas", (("eq", "nombre_legado", nombre_sel),),
                             orden=("fecha", True))
        ventas_data = consulta("ventas_facturacion", (("eq", "titular_nombre", nombre_sel),))
    # Orden por número de factura real, no por fecha_venta como texto
    # (mismo criterio que Control de Trabajos, ver valor_numerico_factura).
    if ventas_data:
        ventas_data = sorted(ventas_data, key=lambda v: valor_numerico_factura(v.get("numero_factura")), reverse=True)

    # El registro antiguo se busca por los tres caminos a la vez, no solo
    # por la cédula: la mayoría de esas filas no la tiene resuelta y se
    # perderían. El celular del paciente activo también cuenta, porque
    # es el dato que más veces coincide entre el Excel y la ficha.
    legado_data = []
    try:
        cond_leg = []
        if doc_sel:
            cond_leg.append(f"cedula.eq.{doc_sel}")
        nom_norm = _sanitizar_para_filtro_postgrest(normalizar_texto_busqueda(nombre_sel))
        if nom_norm:
            cond_leg.append(f"nombre_norm.eq.{nom_norm}")

        # El celular, de DONDE SEA. Antes solo se miraba el de la ficha
        # activa, y como la mayoría de la gente del registro antiguo no
        # está dada de alta como paciente, ese camino casi nunca se
        # usaba: se perdían las filas cuyo nombre está escrito distinto
        # ("JOSE LUIS" frente a "JOSE LUIS RODRIGUEZ"). Ahora cuenta el
        # celular de la ficha, el de las historias y el de las facturas.
        celulares = []
        for crudo in ([p.get("celular") for p in pac_hist]
                      + [h.get("celular_legado") for h in hist_data]
                      + [v.get("titular_tel") for v in ventas_data]):
            for tel in telefonos_de(crudo):
                if tel not in celulares:
                    celulares.append(tel)
        for tel in celulares[:10]:
            # Contiene, no es igual: en el Excel el celular viene muchas
            # veces pegado a otro número o a una nota, así que una
            # igualdad exacta no lo encontraría.
            cond_leg.append(f"celular_norm.like.%{tel}%")

        # Y por NÚMERO DE FACTURA. Este camino no existía: el registro
        # antiguo guarda la fórmula, el tipo de lente y el laboratorio
        # de un trabajo, y la factura guarda el número y el importe del
        # MISMO trabajo, pero nadie los juntaba por su número. Medido
        # sobre la base: 1.231 facturas tienen su fórmula guardada en el
        # registro y no la mostraban, y 1.235 su tipo de lente. Lo que
        # se traiga por aquí se comprueba después contra la fecha con
        # legado_cuadra_con_factura(), que descarta 234 coincidencias
        # falsas (el número repetido de otro año).
        facturas_norm = [v.get("factura_norm") for v in ventas_data if v.get("factura_norm")]
        for fnorm in facturas_norm[:60]:
            cond_leg.append(f"factura_norm.eq.{_sanitizar_para_filtro_postgrest(fnorm)}")

        if cond_leg:
            legado_data = consulta("registro_legado", (("or", "", ",".join(cond_leg)),),
                                   limite=500)
            # Las que llegaron SOLO por el número de factura hay que
            # comprobarlas: la numeración del cuaderno de pedidos se
            # repite con la de las facturas de otros años, y sin esta
            # comprobación la ficha mostraría la fórmula de un
            # desconocido. Las que vienen por cédula, nombre o celular
            # ya están identificadas y no se tocan.
            _fnorm_set = set(facturas_norm)
            _por_identidad = []
            for r in legado_data:
                if doc_sel and str(r.get("cedula") or "") == str(doc_sel):
                    _por_identidad.append(r); continue
                if nom_norm and (r.get("nombre_norm") or "") == nom_norm:
                    _por_identidad.append(r); continue
                if any(t in re.sub(r"\D", "", str(r.get("celular_norm") or ""))
                       for t in celulares):
                    _por_identidad.append(r); continue
                # Solo coincidió el número: exigir que la fecha cuadre.
                if r.get("factura_norm") in _fnorm_set:
                    _fv = next((v.get("fecha_venta") for v in ventas_data
                                if v.get("factura_norm") == r.get("factura_norm")), None)
                    if legado_cuadra_con_factura(r, _fv):
                        _por_identidad.append(r)
            legado_data = _por_identidad

            # Y el camino de VUELTA. De las 6.422 facturas, 3.842 no
            # tienen documento de paciente: buscando por cédula no
            # aparecían, aunque su gemela del registro antiguo sí tenga
            # la cédula o el celular de esa persona. Así que con las
            # filas del registro ya identificadas arriba se van a
            # buscar sus facturas por número, y se añaden a las que ya
            # había. Es el cierre del círculo: el registro identifica a
            # la persona, y la factura aporta el número y el importe.
            # En su propio try: si este paso falla, lo que se pierde son
            # las facturas de más, no el registro antiguo que ya se
            # cargó bien. Con un solo try englobando todo, un error
            # aquí habría vaciado la ficha entera.
            try:
                _ya = {v.get("numero_factura") for v in ventas_data}
                # Solo se piden las facturas de las filas que son de ESTA
                # persona. Hay 285 cédulas en el registro que llevan el
                # nombre de dos o más personas (el Excel arrastraba la
                # columna hacia abajo); sin este filtro, la fila de un
                # desconocido traería aquí su factura.
                _pedir = [r.get("factura_norm") for r in legado_data
                          if r.get("factura_norm")
                          and r.get("hoja") not in HOJAS_NUMERO_NO_ES_FACTURA
                          and (not (r.get("nombre") or "").strip()
                               or not nombre_sel
                               or nombres_son_la_misma_persona(r.get("nombre"), nombre_sel))]
                _pedir = list(dict.fromkeys(_pedir))[:60]
                if _pedir:
                    _extra = consulta("ventas_facturacion", (("in", "factura_norm", tuple(_pedir)),),
                                      limite=300)
                    _sumadas = []
                    for v in _extra:
                        if v.get("numero_factura") in _ya:
                            continue
                        # La misma comprobación de fecha, en el otro
                        # sentido: sin ella se colaría la factura de un
                        # desconocido que reusó el número años después.
                        _rs = [r for r in legado_data
                               if r.get("factura_norm") == v.get("factura_norm")]
                        if any(legado_cuadra_con_factura(r, v.get("fecha_venta"))
                               for r in _rs):
                            _ya.add(v.get("numero_factura"))
                            _sumadas.append(v)
                    if _sumadas:
                        ventas_data = sorted(
                            list(ventas_data) + _sumadas,
                            key=lambda v: valor_numerico_factura(v.get("numero_factura")),
                            reverse=True)
            except Exception:
                pass
    except Exception:
        # Si la tabla todavía no existe (fase 14 sin ejecutar), la ficha
        # debe seguir funcionando igual que antes.
        legado_data = []

    # De la más reciente a la más antigua. Las que no tienen fecha van al
    # final, no al principio: no se sabe cuándo fueron.
    legado_data = sorted(
        legado_data,
        key=lambda r: (r.get("fecha") is not None, r.get("fecha") or ""),
        reverse=True)
    return pac_hist, hist_data, ventas_data, legado_data


def mostrar_trabajos_sueltos(filas):
    """
    Enseña los trabajos del cuaderno que no llevan a ninguna persona.

    En el Excel hay 1.118 filas sin cédula, sin nombre y sin celular, y
    no son basura: 859 traen la fórmula y 676 un importe. Simplemente
    nadie anotó de quién eran. Hasta ahora no se podían ver desde
    ninguna parte de la aplicación -- el buscador los descartaba porque
    no son una persona.

    Lo único que los identifica es el número que llevan en el cuaderno,
    y ese número está guardado en 1.106 de las 1.118. Tecleándolo
    aparecen aquí, con lo que se anotó de ellos.

    Se enseñan aparte de los pacientes, y se dice que no tienen nombre:
    un trabajo sin dueño no se puede presentar como si fuera de la
    persona que se está mirando al lado.
    """
    if not filas:
        return
    st.markdown(f"##### 📓 {len(filas)}{pl(len(filas), ' trabajo(s)')} del cuaderno con ese número, "
                f"sin nombre anotado")
    st.caption("En el registro antiguo estas filas no tienen cédula, nombre ni "
               "celular: no se puede saber de quién son. Se muestran tal cual "
               "están anotadas.")
    for r in filas[:25]:
        with st.container(border=True):
            numero = r.get("numero_factura") or r.get("numero_origen") or "—"
            fecha = str(r.get("fecha") or "")[:10]
            st.markdown(f"**N° {numero}**"
                        + (f" · {fecha}" if fecha else "")
                        + (f" · {r['hoja']}" if r.get("hoja") else ""))
            if r.get("formula"):
                st.markdown(f"**Fórmula:** `{r['formula']}`")
            detalles = []
            for etiqueta, clave in (("Lente", "tipo_lente"),
                                    ("Descripción", "descripcion"),
                                    ("Laboratorio", "laboratorio"),
                                    ("Estado", "estado")):
                if r.get(clave):
                    detalles.append(f"{etiqueta}: {r[clave]}")
            if r.get("total"):
                detalles.append(f"Total: {format_currency_co(r['total'])}")
            if detalles:
                st.caption(" · ".join(detalles))
    if len(filas) > 25:
        st.caption(f"…y {len(filas) - 25} más. Afina la búsqueda si hacen falta.")


def mostrar_buscador_historial(key_prefix, ambito="app"):
    """
    Renderiza el buscador de historial completo (búsqueda multi-criterio
    + selector de candidatos + detalle). Reutilizable desde cualquier
    módulo -- key_prefix evita colisiones de session_state entre usos.

    ambito="fragment" cuando esto vive dentro del panel flotante: así
    pulsar "Ver" o "Volver" recarga SOLO el panel. Con el valor por
    defecto recargaría la pantalla entera, y entonces consultar a otro
    paciente volvería a ejecutar el formulario que se está llenando
    detrás -- que es justo lo que el panel existe para evitar.
    """
    st.caption("Busca por cédula, nombre, celular o N° de factura/trabajo. Incluye "
               "historias e información de venta activas, y también registros de "
               "años anteriores migrados desde archivos antiguos, aunque no sean "
               "una historia clínica o factura completa.")
    col_h1, col_h2 = st.columns([3, 1])
    with col_h1:
        query_hist = st.text_input(
            "Cédula, nombre, celular o N° de factura:", key=f"{key_prefix}_query"
        ).strip()
    with col_h2:
        st.write(""); st.write("")
        buscar_hist = st.button("Buscar", key=f"{key_prefix}_btn", use_container_width=True)

    if buscar_hist and query_hist:
        with st.spinner("Buscando..."):
            (identidades, error_busqueda,
             trabajos_sueltos) = _buscar_candidatos_historial(query_hist)
        if error_busqueda:
            st.caption(f"⚠️ Ocurrió un problema al buscar ({error_busqueda}).")
        st.session_state[f"{key_prefix}_candidatos"] = identidades
        st.session_state[f"{key_prefix}_sueltos"] = trabajos_sueltos
        st.session_state[f"{key_prefix}_query_hecha"] = query_hist
        st.session_state[f"{key_prefix}_sel"] = None

    candidatos = st.session_state.get(f"{key_prefix}_candidatos")
    if candidatos is None:
        return

    sueltos = st.session_state.get(f"{key_prefix}_sueltos") or []

    if len(candidatos) == 0 and not sueltos:
        st.error(f"No se encontró ningún registro para "
                 f"“{st.session_state.get(f'{key_prefix}_query_hecha','')}”.")
        return

    if len(candidatos) == 0:
        st.warning("Ese número no lleva a ningún paciente, pero sí a "
                   "trabajos anotados en el cuaderno.")
        mostrar_trabajos_sueltos(sueltos)
        return

    sel_info = None
    if len(candidatos) == 1:
        sel_info = list(candidatos.values())[0]
    else:
        sel_key = st.session_state.get(f"{key_prefix}_sel")
        if sel_key and sel_key in candidatos:
            # Ya hay una selección: se oculta la lista larga para que el
            # detalle aparezca inmediatamente, sin tener que hacer scroll
            # a través de todos los demás candidatos.
            sel_info = candidatos[sel_key]
            if st.button("🔙 Ver los demás resultados", key=f"{key_prefix}_volver"):
                st.session_state[f"{key_prefix}_sel"] = None
                st.rerun(scope=ambito)
            st.caption(f"Mostrando: **{sel_info['nombre'] or '—'}** "
                       f"(de {len(candidatos)} coincidencias para "
                       f"“{st.session_state.get(f'{key_prefix}_query_hecha','')}”)")
        else:
            st.markdown(f"##### Se encontraron **{len(candidatos)}** coincidencias — selecciona una:")
            for k, info in candidatos.items():
                with st.container(border=True):
                    cc1, cc2, cc3 = st.columns([3, 2, 1])
                    etiqueta_activo = " · ✅ Paciente activo" if info["activo"] else ""
                    cc1.markdown(f"**{info['nombre'] or '—'}**{etiqueta_activo}")
                    cc2.markdown(f"Doc: `{info['documento'] or '—'}` · "
                                 f"Tel: `{info['celular'] or '—'}` · "
                                 f"{info['n_legado']}{pl(info['n_legado'], ' registro(s)')} legado")
                    if cc3.button("Ver", key=f"{key_prefix}_ver_{k}", use_container_width=True):
                        st.session_state[f"{key_prefix}_sel"] = k
                        st.rerun(scope=ambito)

    if sueltos:
        mostrar_trabajos_sueltos(sueltos)

    if not sel_info:
        return

    doc_sel = sel_info.get("documento")
    nombre_sel = sel_info.get("nombre")

    with st.spinner("Cargando historial completo..."):
        pac_hist, hist_data, ventas_data, legado_data = _cargar_detalle_historial(doc_sel, nombre_sel)

    st.divider()

    # --- Ficha de cabecera ---
    # Antes, si la persona no estaba dada de alta como paciente activo,
    # aquí solo salía un aviso: se veían sus historias y sus trabajos
    # pero no su documento ni su celular, que sí están en los registros
    # de abajo. Ahora la cabecera se arma con lo mejor que haya, venga
    # de la ficha activa, de las historias o del registro antiguo.
    p = pac_hist[0] if pac_hist else {}

    def _primero(*valores):
        for v in valores:
            if v not in (None, "", "N/A"):
                return v
        return None

    ficha_nombre = _primero(p.get("nombre_completo"), nombre_sel,
                            *[h.get("nombre_legado") for h in hist_data],
                            *[r.get("nombre") for r in legado_data])
    ficha_doc = _primero(p.get("documento"), doc_sel,
                         *[h.get("paciente_documento") for h in hist_data],
                         *[r.get("cedula") for r in legado_data])
    ficha_cel = _primero(p.get("celular"),
                         *[h.get("celular_legado") for h in hist_data],
                         *[r.get("celular") for r in legado_data],
                         *[v.get("titular_tel") for v in ventas_data])
    ficha_nac = _primero(p.get("fecha_nacimiento"))

    with st.container(border=True):
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        c1.markdown(f"**👤 {str(ficha_nombre or '—').upper()}**")
        c2.markdown(f"**🪪** `{ficha_doc or '—'}`")
        c3.markdown(f"**📱** {ficha_cel or '—'}")
        c4.markdown(f"**🎂** {ficha_nac or '—'}")
        if not pac_hist:
            st.caption("⚠️ No está dado de alta como paciente activo. Estos datos "
                       "salen de sus historias y de su registro antiguo.")

    # Celular de familia: se avisa, no se mezcla. Ver el comentario de
    # otras_personas_con_celular() -- hay celulares con hasta 7 personas.
    _cels_ficha = telefonos_de(ficha_cel)
    _otras = otras_personas_con_celular(_cels_ficha, ficha_nombre) if _cels_ficha else []
    if _otras:
        _lista = " · ".join(
            (o["nombre"] + (f" ({o['cedula']})" if o.get("cedula") else ""))
            for o in _otras[:8])
        st.info(f"📱 Con este mismo celular también aparecen **{len(_otras)}** "
                f"{pl(len(_otras), 'persona(s)')} en el registro antiguo: {_lista}"
                + ("…" if len(_otras) > 8 else "")
                + "\n\nPuede ser la familia, que dejó un solo número, o la "
                  "cédula arrastrada hacia abajo en el Excel. **Sus trabajos "
                  "no se mezclan con los de esta ficha**: si los hay, salen "
                  "al final, aparte y con su nombre. Búscalas por su nombre "
                  "para ver su historial.")

    # Antes de juntar nada: apartar las filas que son de OTRA PERSONA.
    #
    # En el registro antiguo hay 285 cédulas que llevan el nombre de dos
    # o más personas distintas (una de ellas de seis), y 854 filas bajo
    # ellas. Casi siempre es el Excel: la columna de la cédula se
    # arrastró hacia abajo sobre los trabajos de los días siguientes, y
    # quedaron con la cédula de quien se atendió antes.
    #
    # La ficha busca por cédula, así que esas filas entran -- y entrar
    # significa enseñar la fórmula de un desconocido en la ficha de un
    # paciente. Eso no puede pasar. No se borran ni se esconden: se
    # sacan de la lista de sus trabajos y se muestran aparte, dichas
    # por su nombre, para que se vea que el dato existe y está mal.
    _nombre_ficha = ficha_nombre or ""
    legado_ajeno = []
    if _nombre_ficha:
        _propias = []
        for r in legado_data:
            _n = (r.get("nombre") or "").strip()
            # Sin nombre no hay con qué juzgar: se queda, porque vino
            # por su cédula, su celular o el número de su factura.
            if _n and not nombres_son_la_misma_persona(_n, _nombre_ficha):
                legado_ajeno.append(r)
            else:
                _propias.append(r)
        legado_data = _propias


    # --- La evolución de la fórmula: TODO lo que sea una graduación ---
    # La tabla se armaba solo con las historias clínicas, y en el archivo
    # viejo la mayoría de la gente no tiene historia: su graduación está
    # anotada en el trabajo. Quedaba a la vista más abajo, dentro de cada
    # trabajo, pero no se podía comparar de un vistazo -- que es justo
    # para lo que sirve esta tabla.
    #
    # Ahora alimentan las dos: la historia y el trabajo, en la misma
    # tabla y en orden de fecha, con la columna Origen diciendo de dónde
    # salió cada línea. De las 5.268 fórmulas del registro antiguo,
    # 4.678 se pueden interpretar y entran a la comparación; las 590
    # restantes traen erratas ("0I" por "OI", "-0-25") o dos
    # graduaciones en la misma casilla, y se siguen leyendo enteras
    # dentro de su trabajo.
    _filas_rx = []

    def _fecha_corta(valor):
        _f = str(valor or "")[:10]
        try:
            return datetime.strptime(_f, "%Y-%m-%d").strftime("%d/%m/%Y")
        except ValueError:
            return _f

    for r in legado_data:
        # La casilla nombra a dos personas ("madre / hijo"): la fórmula
        # es de UNA sola y el Excel no dice de cuál. En la evolución del
        # paciente pasaría por suya sin más; en su trabajo, en cambio,
        # se lee con el aviso al lado. Se queda allí.
        if casilla_nombra_a_varios(r.get("nombre")):
            continue
        _od_t, _oi_t, _add_t, _etq_t, _ok_t = rx_del_trabajo(r.get("formula"))
        if not _ok_t:
            # No se pudo interpretar, o la casilla traía dos
            # graduaciones: se sigue leyendo entera en su trabajo, pero
            # no entra en la tabla, donde quedaría a medias.
            continue
        _origen = "Del trabajo"
        if _etq_t:
            # "CERCA", "SOLO LEJOS", "EPS"... dice que esa graduación no
            # es comparable con las demás sin saberlo.
            _origen += f" ({_etq_t})"
        _filas_rx.append({
            "_orden": str(r.get("fecha") or ""),
            "Fecha": _fecha_corta(r.get("fecha")) or "sin fecha",
            "Rx OD": _od_t or "—",
            "Rx OI": _oi_t or "—",
            "Adición": _add_t or "—",
            "D.P.": "—",
            "Origen": _origen,
        })

    _n_rx_trabajos = len(_filas_rx)

    # --- Y las fórmulas que SOLO están en la factura ---
    #
    # Cuando el paciente llega con una fórmula hecha en otra parte, se
    # teclea al facturar y se guarda en la VENTA. Hasta ahora esta tabla
    # no miraba ahí: se armaba con las historias clínicas y el registro
    # antiguo, nada más. Resultado real: la factura 5576 aparecía abajo
    # en la lista de trabajos, con su fórmula dentro, y arriba no salía.
    #
    # Se añade la venta como tercera fuente, pero SOLO cuando esa
    # graduación no esté ya en la tabla. Si vino de una historia clínica
    # ("Fórmula del Sistema"), ya está arriba y repetirla sería ruido.
    def _solo_rx(txt):
        return (txt or "").replace("⚠️", "").strip()

    _ya_estan = {(_solo_rx(f["Rx OD"]), _solo_rx(f["Rx OI"])) for f in _filas_rx}
    _n_rx_facturas = 0
    _hay_formato_dudoso = False
    for v_ in (ventas_data or []):
        if (v_.get("estado") or "").upper() == "ANULADA":
            continue
        _od_v = (v_.get("rx_final_od") or "").strip()
        _oi_v = (v_.get("rx_final_oi") or "").strip()
        if _od_v.upper() in ("", "N/A") and _oi_v.upper() in ("", "N/A"):
            continue
        _od_n, _ok_od_v = interpretar_rx(_od_v)
        _oi_n, _ok_oi_v = interpretar_rx(_oi_v)
        if (_solo_rx(_od_n), _solo_rx(_oi_n)) in _ya_estan:
            continue
        _ya_estan.add((_solo_rx(_od_n), _solo_rx(_oi_n)))
        _add_v, _ok_add_v = interpretar_adicion(v_.get("adicion") or "")
        _etq_v = ""
        # La venta no guarda en qué formato se imprimió. Cuando la
        # adición viene llena, el formato fue "Adición" o "Dos Pares" y
        # la graduación es la de lejos, sin tocar. Cuando viene vacía,
        # pudo ser "Lejos" (sin tocar) o "Cerca", y en "Cerca" la app le
        # suma la adición a la esfera: esa fila NO es comparable con las
        # de lejos. Como no se puede distinguir, se dice.
        if not (v_.get("adicion") or "").strip():
            _etq_v = " (lejos o cerca)"
            _hay_formato_dudoso = True
        _filas_rx.append({
            "_orden": str(v_.get("fecha_venta") or "")[:10],
            "Fecha": _fecha_corta(str(v_.get("fecha_venta") or "")[:10]) or "sin fecha",
            "Rx OD": (_od_n or "—") + ("" if _ok_od_v else "  ⚠️"),
            "Rx OI": (_oi_n or "—") + ("" if _ok_oi_v else "  ⚠️"),
            "Adición": (_add_v or "—") + ("" if _ok_add_v else "  ⚠️"),
            "D.P.": v_.get("dp") or "—",
            "Origen": f"De la factura {v_.get('numero_factura') or ''}".strip() + _etq_v,
        })
        _n_rx_facturas += 1

    if hist_data or _filas_rx:
        _titulo = []
        if hist_data:
            _titulo.append(f"{len(hist_data)}{pl(len(hist_data), ' historia(s) clínica(s)')}")
        if _n_rx_trabajos:
            _titulo.append(f"{_n_rx_trabajos}{pl(_n_rx_trabajos, ' fórmula(s)')} de sus trabajos")
        if _n_rx_facturas:
            _titulo.append(f"{_n_rx_facturas} de sus facturas")
        st.markdown("##### 📋 " + " · ".join(_titulo))

        # Todas las formulas juntas y por fecha, para ver de un vistazo como
        # ha cambiado la vista del paciente. Antes habia que ir abriendo
        # consulta por consulta y compararlas de memoria.
        for h in hist_data:
            if not (h.get("rx_final_od") or h.get("rx_final_oi")):
                continue
            _f = (h.get("fecha") or "")[:10]
            try:
                _f = datetime.strptime(_f, "%Y-%m-%d").strftime("%d/%m/%Y")
            except ValueError:
                pass
            _od, _ok_od = interpretar_rx(h.get("rx_final_od") or "")
            _oi, _ok_oi = interpretar_rx(h.get("rx_final_oi") or "")
            _add, _ok_add = interpretar_adicion(h.get("adicion") or "")
            _filas_rx.append({
                "_orden": str(h.get("fecha") or "")[:10],
                "Fecha": _f,
                "Rx OD": (_od or "—") + ("" if _ok_od else "  ⚠️"),
                "Rx OI": (_oi or "—") + ("" if _ok_oi else "  ⚠️"),
                "Adición": (_add or "—") + ("" if _ok_add else "  ⚠️"),
                "D.P.": h.get("dp") or "—",
                "Origen": "Migrada" if h.get("origen") == "LEGADO" else "Del sistema",
            })

        # La misma graduación suele estar dos veces: en la consulta y en
        # el trabajo que salió de ella, el mismo día. Se deja la de la
        # consulta, que es la fuente, y se quita la copia.
        _vistas, _unicas = set(), []
        for _fila in sorted(_filas_rx,
                            key=lambda x: (x["_orden"],
                                           x["Origen"].startswith("Del trabajo"))):
            _clave = (_fila["_orden"], _fila["Rx OD"], _fila["Rx OI"])
            if _clave in _vistas:
                continue
            _vistas.add(_clave)
            _unicas.append(_fila)
        _filas_rx = sorted(_unicas, key=lambda x: (bool(x["_orden"]), x["_orden"]),
                           reverse=True)
        for _fila in _filas_rx:
            _fila.pop("_orden", None)

        if _filas_rx:
            _df_rx = pd.DataFrame(_filas_rx)
            _hay_dudosas = any("⚠️" in f["Rx OD"] or "⚠️" in f["Rx OI"] or "⚠️" in f["Adición"]
                               for f in _filas_rx)
            st.caption("**Evolución de la fórmula** — de la más reciente a la más antigua."
                       + ("  ⚠️ = tal como se escribió: no se pudo interpretar."
                          if _hay_dudosas else "")
                       + ("  «lejos o cerca» = esa factura no guardó en qué formato "
                          "se imprimió; si fue de cerca, la esfera lleva sumada la "
                          "adición y no se puede comparar con las demás."
                          if _hay_formato_dudoso else ""))
            st.dataframe(_df_rx, use_container_width=True, hide_index=True)

        # Debajo de la tabla ya NO se repite la fórmula de cada consulta:
        # era la misma información dos veces, en dos formatos. Solo se
        # abre ficha para las consultas que traen algo que la tabla no
        # puede mostrar (motivo, observaciones, último control o lentes
        # de contacto). Las que solo tienen la graduación ya están arriba.
        def _aporta_algo(h):
            if h.get("motivo_consulta") or h.get("observaciones") or h.get("ultimo_control"):
                return True
            if h.get("lc_marca") or h.get("lc_esfera_od") or h.get("lc_esfera_oi"):
                return True
            if h.get("pendiente_revisar") in (True, "true", "True"):
                return True
            return not (h.get("rx_final_od") or h.get("rx_final_oi"))

        _con_detalle = [h for h in hist_data if _aporta_algo(h)]
        if _con_detalle:
            st.caption(f"**Detalle de {len(_con_detalle)}{pl(len(_con_detalle), ' consulta(s)')}** con motivo, "
                       f"observaciones o lentes de contacto.")
        for h in _con_detalle:
            fecha_fmt = (h.get("fecha") or "")[:10]
            try:
                fecha_fmt = datetime.strptime(fecha_fmt, "%Y-%m-%d").strftime("%d/%m/%Y")
            except Exception:
                pass
            es_legado = h.get("origen") == "LEGADO"
            titulo_extra = " · 📜 LEGADO" if es_legado else ""
            if h.get("pendiente_revisar") in (True, "true", "True"):
                titulo_extra += " · ⚠️ PENDIENTE POR REVISAR"
            with st.container(border=True):
                hc1, hc2 = st.columns([1, 3])
                hc1.markdown(f"**📅 {fecha_fmt}**{titulo_extra}")
                hc2.markdown(f"**Motivo:** {h.get('motivo_consulta','—') or '—'}")
                # La graduación NO se repite aquí: ya está, interpretada y
                # comparable, en la tabla de evolución de arriba. Antes
                # salía dos veces, y encima la de aquí sin interpretar
                # ("+125" abajo frente a "+1.25" arriba), que es peor que
                # repetirla. Esta ficha es para lo que la tabla no puede
                # mostrar.
                if h.get("ultimo_control"):
                    st.markdown(f"**Último control:** {h['ultimo_control']}")
                obs = h.get("observaciones", "")
                if obs:
                    st.caption(f"📝 {obs}")
                # Lentes de contacto: solo aparece en las consultas que lo
                # tengan, que son pocas.
                if h.get("lc_marca") or h.get("lc_esfera_od") or h.get("lc_esfera_oi"):
                    def _ojo_lc(esf, cil, eje):
                        if esf in (None, "") and cil in (None, ""):
                            return "—"
                        _t = f"{float(esf or 0):+.2f}"
                        if cil:
                            _t += f" {float(cil):.2f} x {int(eje or 0)}°"
                        else:
                            _t += " esférico"
                        return _t
                    st.caption(
                        f"👁️ **Lentes de contacto** — "
                        f"OD `{_ojo_lc(h.get('lc_esfera_od'), h.get('lc_cilindro_od'), h.get('lc_eje_od'))}` · "
                        f"OI `{_ojo_lc(h.get('lc_esfera_oi'), h.get('lc_cilindro_oi'), h.get('lc_eje_oi'))}`"
                        + (f" · {h.get('lc_marca')}" if h.get("lc_marca") else ""))

    # --- Trabajos y ventas: UNA sola lista ---
    # Antes salían dos listas con los mismos hechos: la factura por un
    # lado y su contenido por otro, solo porque viven en dos tablas.
    # Para el mismo paciente y la misma fecha son el mismo trabajo, así
    # que se juntan: la factura aporta el número y el importe, y el
    # registro antiguo aporta la fórmula, el lente y el laboratorio.
    eventos = []
    legado_libre = list(legado_data)

    def _riqueza(r):
        """Cuánto aporta una fila, para quedarse con la mejor cuando hay
        varias del mismo trabajo (el Excel lo anotaba en dos hojas)."""
        return sum(1 for c in ("formula", "tipo_lente", "laboratorio",
                               "ref_montura", "descripcion", "nota")
                   if (r.get(c) or "").strip())

    # Primero por NÚMERO DE FACTURA, que identifica el trabajo; la fecha
    # solo como último recurso. Antes era al contrario -- de hecho la
    # fecha era el único criterio -- y eso fallaba de dos maneras: no
    # juntaba nada cuando el cuaderno y la factura tenían un día de
    # diferencia, y cuando alguien compró dos cosas el mismo día podía
    # pegarle a una factura la fórmula de la otra.
    for v in ventas_data:
        f = (v.get("fecha_venta") or "")[:10]
        fnorm = v.get("factura_norm")
        candidatas = []
        if fnorm:
            candidatas = [r for r in legado_libre
                          if r.get("factura_norm") == fnorm
                          and legado_cuadra_con_factura(r, v.get("fecha_venta"))]
        if not candidatas and f:
            candidatas = [r for r in legado_libre
                          if r.get("fecha") and str(r["fecha"])[:10] == f]
        pareja = max(candidatas, key=_riqueza) if candidatas else None
        if pareja is not None:
            legado_libre.remove(pareja)
        eventos.append({"fecha": f, "venta": v, "legado": pareja})

    for r in legado_libre:
        eventos.append({"fecha": str(r.get("fecha") or "")[:10], "venta": None, "legado": r})

    # De lo más reciente a lo más antiguo; lo que no tiene fecha, al
    # final: no se sabe cuándo fue y ponerlo primero sería mentir.
    eventos.sort(key=lambda e: (bool(e["fecha"]), e["fecha"]), reverse=True)

    if eventos:
        n_lc = sum(1 for e in eventos if (e["legado"] or {}).get("es_lente_contacto"))
        titulo = f"##### 🛍️ {len(eventos)}{pl(len(eventos), ' trabajo(s) y venta(s)')}"
        if n_lc:
            titulo += f" · 👁️ {n_lc} de lentes de contacto"
        st.markdown(titulo)
        st.caption("De lo más reciente a lo más antiguo. Cada línea junta la "
                   "factura con el detalle de lo que se hizo.")

        for e in eventos:
            v, r = e["venta"], e["legado"] or {}
            fecha_fmt = "sin fecha"
            if e["fecha"]:
                try:
                    fecha_fmt = datetime.strptime(e["fecha"], "%Y-%m-%d").strftime("%d/%m/%Y")
                except Exception:
                    fecha_fmt = e["fecha"]

            icono = "👁️" if r.get("es_lente_contacto") else "🛠️"
            cab = f"{icono} {fecha_fmt}"
            if v is not None:
                cab += f" · Fac. {formatear_numero_factura_display(v.get('numero_factura','—'))}"
            elif r.get("numero_factura"):
                cab += f" · Fac. {formatear_numero_factura_display(r['numero_factura'])}"
            elif r.get("numero_origen"):
                cab += f" · N° {r['numero_origen']} (del Excel)"
            lente = r.get("tipo_lente") or (v or {}).get("descripcion")
            if lente:
                cab += f" · {str(lente)[:46]}"
            if r.get("revisar_fecha"):
                cab += " · ⚠️ fecha por confirmar"

            with st.expander(cab):
                # Si la factura y el registro se juntaron por su número
                # pero vienen con nombres distintos, hay que decirlo. Lo
                # más común es que la factura esté a nombre de quien
                # pagó (la mamá) y el registro al del paciente (el
                # hijo), que es correcto; pero también puede ser que el
                # número se repitiera. No se oculta ni se descarta: se
                # avisa, y quien atiende decide si esa fórmula es de
                # esta persona antes de usarla.
                _n_v = (v or {}).get("titular_nombre") or ""
                _n_r = r.get("nombre") or ""
                if (v is not None and _n_v and _n_r
                        and not nombres_son_la_misma_persona(_n_v, _n_r)):
                    st.warning(
                        f"⚠️ La factura está a nombre de **{(v or {}).get('titular_nombre')}** "
                        f"y el registro antiguo a nombre de **{r.get('nombre')}**. "
                        "Suele ser quien pagó frente a quien se atendió, pero "
                        "confirma que la fórmula es de esta persona antes de usarla.")

                # Dos personas en una misma casilla, la madre y el hijo:
                # la fila es de las dos, pero la fórmula es de UNA sola
                # y el Excel no dice de cuál. Son 37 filas.
                # Aquí no se puede adivinar; se dice y se deja decidir.
                if casilla_nombra_a_varios(_n_r):
                    _quienes = nombres_en_la_casilla(_n_r)
                    st.warning(
                        "⚠️ En el archivo viejo esta línea quedó a nombre de "
                        + " y ".join(f"**{q}**" for q in _quienes)
                        + ". La fórmula es de una sola de las dos y el Excel "
                          "no dice de cuál: confírmalo antes de usarla.")

                if r.get("formula"):
                    _f, _ok = interpretar_rx(r["formula"])
                    st.markdown(f"**Fórmula:** `{_f}`")
                    if not _ok:
                        st.caption("⚠️ Tal como se escribió: no se pudo interpretar.")

                linea = []
                if r.get("tipo_lente"):
                    linea.append(f"**Lente:** {r['tipo_lente']}")
                lab = r.get("laboratorio") or (v or {}).get("laboratorio")
                if lab:
                    linea.append(f"**Laboratorio:** {lab}")
                if r.get("ref_montura"):
                    linea.append(f"**Montura:** {r['ref_montura']}")
                if r.get("proveedor"):
                    linea.append(f"**Proveedor:** {r['proveedor']}")
                estado = (v or {}).get("estado_lab") or r.get("estado")
                if estado:
                    linea.append(f"**Estado:** {estado}")
                if linea:
                    st.markdown(" · ".join(linea))

                detalle = (v or {}).get("descripcion") or r.get("descripcion")
                if detalle and detalle != r.get("tipo_lente"):
                    st.markdown(f"**Detalle:** {detalle}")
                if r.get("nota"):
                    st.caption(f"📝 {r['nota']}")

                # El importe de la factura es el bueno: está verificado y
                # cuadra con la caja. El del registro antiguo solo se
                # enseña cuando no hay factura, y siempre con su aviso.
                if v is not None and v.get("total"):
                    try:
                        st.markdown(f"**Total:** ${format_currency_co(int(float(v['total'])))}")
                    except Exception:
                        pass
                elif r:
                    plata = []
                    for campo, etq in (("total", "Total"), ("abono", "Abono"),
                                       ("saldo", "Saldo"), ("valor_lente", "Valor lente"),
                                       ("valor_montura", "Valor montura")):
                        if r.get(campo) is not None:
                            try:
                                plata.append(f"{etq}: {int(float(r[campo])):,}".replace(",", "."))
                            except Exception:
                                pass
                    if plata:
                        st.caption(" · ".join(plata)
                                   + ("  ⚠️ importes sin verificar: el registro antiguo "
                                      "anotaba unas veces en miles y otras en pesos"
                                      if r.get("revisar_escala") else ""))

                origen = []
                if v is not None and v.get("origen") == "LEGADO":
                    origen.append("factura migrada (se asume saldada, sin desglose de abonos)")
                if r:
                    o = r.get("hoja", "archivo antiguo")
                    if r.get("fila_excel"):
                        o += f", fila {r['fila_excel']} del Excel"
                    origen.append(o)
                if origen:
                    st.caption("Origen: " + " · ".join(origen))

    # Las filas apartadas por venir a nombre de otra persona. Se
    # muestran, pero fuera de la lista de trabajos y con su nombre por
    # delante, para que nadie lea esa fórmula como si fuera la del
    # paciente que tiene en pantalla.
    if legado_ajeno:
        st.markdown(f"##### ⚠️ {len(legado_ajeno)}{pl(len(legado_ajeno), ' registro(s)')} a nombre de otra persona")
        st.caption(
            "Llegaron aquí porque comparten la cédula o el celular de esta "
            "ficha, pero el archivo antiguo los tiene a otro nombre. En el "
            "Excel la columna de la cédula se arrastraba hacia abajo, y "
            "quedaban trabajos de otros días con la cédula de quien se "
            "atendió antes. **No son de esta persona: no uses estas "
            "fórmulas.** Búscala por su nombre para ver su historial.")
        for r in sorted(legado_ajeno,
                        key=lambda x: (x.get("fecha") is not None, x.get("fecha") or ""),
                        reverse=True):
            _f = str(r.get("fecha") or "")[:10]
            try:
                _f = datetime.strptime(_f, "%Y-%m-%d").strftime("%d/%m/%Y")
            except ValueError:
                _f = _f or "sin fecha"
            _cab = f"👤 {r.get('nombre') or '(sin nombre)'} · {_f}"
            if r.get("tipo_lente"):
                _cab += f" · {str(r['tipo_lente'])[:40]}"
            with st.expander(_cab):
                if r.get("formula"):
                    _fx, _okx = interpretar_rx(r["formula"])
                    st.markdown(f"**Fórmula (de {r.get('nombre') or 'otra persona'}):** `{_fx}`")
                _l = []
                if r.get("tipo_lente"):
                    _l.append(f"**Lente:** {r['tipo_lente']}")
                if r.get("laboratorio"):
                    _l.append(f"**Laboratorio:** {r['laboratorio']}")
                if r.get("cedula"):
                    _l.append(f"**Cédula anotada:** `{r['cedula']}`")
                if r.get("celular"):
                    _l.append(f"**Celular:** {r['celular']}")
                if _l:
                    st.markdown(" · ".join(_l))
                _o = r.get("hoja", "archivo antiguo")
                if r.get("fila_excel"):
                    _o += f", fila {r['fila_excel']} del Excel"
                st.caption("Origen: " + _o)

    if not hist_data and not eventos and not pac_hist and not legado_ajeno:
        st.info("No hay historias ni ventas asociadas a este contacto todavía.")


# Paleta semántica de la app. Antes estos valores estaban escritos a mano
# en cada punto de uso, lo que ya había producido tres verdes distintos
# (#4CAF50, #00A650, #2E7D32) y tres ámbares para el mismo significado.
COLOR_MARCA  = "#e57373"   # rojo suave de marca
COLOR_EXITO  = "#4CAF50"   # verde "correcto / entregado"
COLOR_ALERTA = "#ff9800"   # ámbar "en proceso / atención"
COLOR_INFO   = "#2196F3"   # azul "informativo / recibido"
COLOR_URGENTE = "#E61B23"  # rojo "pendiente / urgente"

# Categorías de gasto. Salieron de agrupar los conceptos realmente
# escritos en los tres primeros meses de uso: laboratorio, nómina y
# arriendo concentran el 95% del dinero, así que ocho etiquetas bastan.
# 'tipo_gasto' (DIARIO/MENSUAL) responde a CUÁNDO golpea la caja y es
# un eje distinto: un pago a Falcon puede ser diario o mensual sin
# dejar de ser laboratorio.
CATEGORIAS_GASTO = [
    "LABORATORIO Y PROVEEDORES",
    "BISEL",
    "NOMINA",
    "ARRIENDO Y ADMINISTRACION",
    # El arriendo del apartamento no es el del local: lo paga el negocio
    # pero es parte de lo que cuesta tener a Nelson y a Rosa, y se cuenta
    # mitad y mitad entre los dos en "A quién le pagas". Mezclarlo con
    # ARRIENDO Y ADMINISTRACION haría parecer que el local cuesta el
    # doble de lo que cuesta.
    "ARRIENDO APTO",
    "SERVICIOS PUBLICOS",
    "HONORARIOS POR CONSULTA",
    "HONORARIOS POR TURNO",
    "TRANSPORTE",
    "ALIMENTACION",
    "ASEO E INSUMOS",
    "DEVOLUCIONES A CLIENTES",
    # La anota sola la app al anular una factura. Está en la lista para
    # poder anotarla a mano si ese guardado falla. Ver nucleo/gastos.py.
    "DEVOLUCIÓN POR ANULACIÓN",
    "OBLIGACIONES FINANCIERAS",
    "IMPUESTOS",
    "RETIROS DEL PROPIETARIO",
    "OTROS",
    "NO ES UN GASTO",
]
# Nombre con el que se muestra cada laboratorio, y los prefijos por los
# que se le reconoce. El campo venía siendo texto libre, así que el mismo
# laboratorio aparecía escrito de varias formas -- CERLENTS, CERLENS,
# CERLENTES, con tilde y sin ella -- y salía partido en tres proveedores
# pequeños en vez de uno grande.
#
# El prefijo se corta donde las variantes dejan de coincidir: 'CERLEN' y
# no 'CERLENT', porque en la base están las tres formas y con el prefijo
# largo las dos primeras seguían separadas.
#
# Esta lista es para LEER lo que ya está escrito, así que están todos los
# laboratorios que alguna vez aparecieron, incluidos aquellos con los que
# ya no se trabaja. Quitar uno no borraría su historia: la dejaría sin
# normalizar, y ese proveedor volvería a salir partido en varias
# variantes en la analítica.
ALIAS_LAB = [
    ("CERLEN",        "CERLENTS"),
    ("FALCON",        "FALCON"),
    ("QARZO",         "QARZO"),
    ("GIRBRO",        "GIRBRO"),
    ("GIRALEN",       "GIRALENS"),
    ("ZEISS",         "ZEISS"),
    ("ZAFIR",         "ZAFIRO"),
    ("DANMILU",       "DANMILU"),
    ("DAMILU",        "DANMILU"),
    ("AUSTRALEN",     "AUSTRALENS"),
    ("NEXT VISION",   "NEXT VISION"),
    ("PRECISION LAB", "PRECISION LAB"),
    ("INKOPTICAL",    "INKOPTICAL"),
    ("MF COMPANY",    "MF COMPANY"),
    ("CASA OPTICA",   "CASA OPTICA"),
    ("J N",           "J+N"),
]
# Aquí vivía LABORATORIOS_CONOCIDOS, una lista fija de con quién se
# trabaja hoy. Era la tercera lista de laboratorios del sistema, y esa
# multiplicidad es justo lo que dejó el catálogo diciendo "CERLENS"
# mientras las facturas decían "CERLENTS". Ahora la única lista es el
# catálogo de la base, que se gestiona desde la aplicación y en el que
# entra solo lo que de verdad se usa.


def normalizar_lab(x):
    """Nombre canónico de un laboratorio a partir de como se escribió."""
    # El NaN de pandas es VERDADERO para Python, así que `x or ""` lo
    # deja pasar y str() lo convierte en el texto "nan". Resultado: en
    # la gráfica "A qué laboratorios les mandas trabajo" aparecía un
    # laboratorio llamado NAN, y era el más grande de todos -- eran los
    # trabajos sin laboratorio asignado, disfrazados de proveedor.
    # Peor que un hueco en la gráfica: un dato falso con nombre propio.
    #
    # pd.isna cubre los tres vacíos que llegan de una tabla: None, el
    # NaN de numpy y el NA de pandas. El try está porque pd.isna sobre
    # una lista devuelve un array y el if reventaría; aquí siempre llega
    # un valor suelto, pero la función la llaman siete sitios y no se
    # va a caer la pantalla por un tipo inesperado.
    try:
        if x is None or pd.isna(x):
            x = ""
    except (TypeError, ValueError):
        pass
    t = unicodedata.normalize("NFKD", str(x or ""))
    t = "".join(c for c in t if not unicodedata.combining(c))
    t = re.sub(r"[^A-Z0-9]+", " ", t.upper()).strip()
    for prefijo, nombre in ALIAS_LAB:
        if t.startswith(prefijo):
            return nombre
    return t


# =====================================================================
# El catálogo de laboratorios: UNA sola lista
# =====================================================================
# Había tres listas que no se hablaban: el catálogo (lo que ofrece el
# desplegable al asignarle laboratorio a un trabajo), los que tienen
# factura, y los que aparecen escritos en los trabajos. De ahí salió
# que el catálogo tuviera "CERLENS" mal escrito mientras las facturas
# decían "CERLENTS": el desplegable OFRECÍA el nombre equivocado, así
# que 13 trabajos quedaron mal sin que nadie se equivocara al teclear.
# Y DAMILU, MF COMPANY y ZAFIRO MONTURAS tenían factura pero no se
# podían elegir, porque no estaban en el catálogo.
#
# Ahora el catálogo es la única fuente, y todo lo que se escribe una
# vez entra en él para poder ELEGIRLO la siguiente.

@st.cache_data(ttl=600, show_spinner=False)
def _catalogo_laboratorios():
    """El catálogo completo: [{'nombre', 'activo', 'id'}, ...]."""
    try:
        filas = traer_todas_las_filas("laboratorios")
    except Exception:
        return []
    out = []
    for f in filas:
        n = str(f.get("nombre") or "").strip().upper()
        if n:
            out.append({"nombre": n,
                        # Si la columna todavía no existe (base sin la
                        # migración), todos cuentan como activos.
                        "activo": f.get("activo", True) is not False,
                        "id": f.get("id"),
                        # Fase 34: uno por laboratorio, para el formato de
                        # control de calidad.
                        "registro_sanitario": str(f.get("registro_sanitario") or "").strip()})
    return sorted(out, key=lambda x: x["nombre"])


def opciones_laboratorios(incluir_ocultos=False):
    """Los nombres que se pueden elegir. Los ocultos son laboratorios
    con los que ya no se trabaja: siguen en su historia, pero no
    estorban en el desplegable."""
    return [l["nombre"] for l in _catalogo_laboratorios()
            if incluir_ocultos or l["activo"]]


def registro_sanitario_de(laboratorio):
    """El registro sanitario anotado para ese laboratorio, o ''."""
    lab = str(laboratorio or "").strip().upper()
    return next((l["registro_sanitario"] for l in _catalogo_laboratorios() if l["nombre"] == lab), "")


def configuracion_json(clave):
    """Un ajuste guardado como JSON en la tabla configuracion; {} si no hay."""
    try:
        filas = consulta("configuracion", (("eq", "clave", clave),), columnas="clave,valor")
        return json.loads(filas[0]["valor"]) if filas and filas[0].get("valor") else {}
    except Exception:
        return {}


def datos_direccion_cientifica():
    """Director científico, tarjeta profesional, código REPS y certificado
    (Dirección Científica › Establecimiento). {} si no se han guardado."""
    return configuracion_json("direccion_cientifica")


def datos_de_factura(numero):
    """
    Lo que un evento de tecnovigilancia o una queja toman de la factura:
    el paciente y su celular, el laboratorio, y el registro sanitario y el
    lote del último control de calidad. {} si la factura no existe.
    """
    num = str(numero or "").strip().upper()
    if not num:
        return {}
    ventas = consulta("ventas_facturacion", (("eq", "numero_factura", num),))
    if not ventas:
        return {}
    v = ventas[0]
    doc = str(v.get("paciente_documento") or "").strip()
    p = (consulta("pacientes", (("eq", "documento", doc),)) or [{}])[0] if doc else {}
    c = {}
    if tabla_existe("control_calidad"):
        c = ultimo_por_factura(consulta("control_calidad", (("eq", "numero_factura", num),))).get(num) or {}
    lab = c.get("laboratorio") or v.get("laboratorio")
    return {"paciente_documento": doc,
            "paciente_nombre": str(p.get("nombre_completo") or v.get("titular_nombre") or "").upper(),
            "celular": str(p.get("celular") or v.get("titular_tel") or ""),
            "laboratorio": str(lab or "").upper(),
            "registro_sanitario": c.get("registro_sanitario") or registro_sanitario_de(lab),
            "lote": c.get("lote") or ""}


def registrar_laboratorio(nombre):
    """Mete un laboratorio nuevo en el catálogo, para que la próxima vez
    se pueda ELEGIR en vez de volver a escribirlo. Devuelve True si de
    verdad lo añadió."""
    nombre = str(nombre or "").strip().upper()
    if (not nombre or problema_nombre_laboratorio(nombre)
            or nombre in opciones_laboratorios(incluir_ocultos=True)):
        return False
    try:
        supabase.table("laboratorios").insert({"nombre": nombre}).execute()
        limpiar_cache_datos()
        return True
    except Exception as e:
        # Devolver False a secas confundía dos cosas distintas: "ya
        # estaba en el catálogo" y "no se pudo guardar". Quien llama
        # enseña el mismo mensaje en los dos casos, así que un fallo de
        # guardado pasaba por un duplicado y el laboratorio no volvía a
        # aparecer en el desplegable.
        reportar_fallo(f"guardar el laboratorio '{nombre}' en el catálogo", e)
        return False


def laboratorio_parecido(nombre, existentes=None):
    """Si lo que se escribió se parece demasiado a un laboratorio que ya
    existe, devuelve ese; si no, None.

    Es lo que separa "un laboratorio nuevo" de "el mismo con una letra
    cambiada". Primero por alias conocido --CERLENTES y CERLENTS son el
    mismo-- y después por parecido de letras, que es lo que caza las
    erratas que nadie previó.
    """
    nombre = str(nombre or "").strip().upper()
    if not nombre:
        return None
    if existentes is None:
        existentes = opciones_laboratorios(incluir_ocultos=True)
    existentes = [e for e in existentes if e and e != nombre]
    if not existentes:
        return None
    canon = normalizar_lab(nombre)
    for e in existentes:
        if normalizar_lab(e) == canon:
            return e
    cercanos = difflib.get_close_matches(nombre, existentes, n=1, cutoff=0.80)
    return cercanos[0] if cercanos else None


CATEGORIA_POR_DEFECTO = "SIN CLASIFICAR"
# CATEGORIA_NO_CONTABLE ("NO ES UN GASTO") vive en nucleo/gastos.py, junto
# a gastos_que_cuentan, que es la que la deja fuera de las sumas.
# Estas tres NO son costo de operar: son reparto de utilidad, servicio de
# deuda e impuestos. Salen del negocio, pero mezclarlas con el gasto
# operativo hace creer que tener la óptica abierta cuesta más de lo que
# cuesta.
CATS_NO_OPERATIVAS = ["RETIROS DEL PROPIETARIO", "OBLIGACIONES FINANCIERAS",
                      "IMPUESTOS"]

# El desplegable de categoría arrancaba en la primera de la lista
# (LABORATORIO Y PROVEEDORES), así que quien no lo tocaba grababa eso sin
# enterarse: una categoría equivocada que PARECE un dato. Con una opción
# neutra al frente, no elegir deja de ser una respuesta.
CATEGORIA_SIN_ELEGIR = "— Elige una categoría —"

# Atajos para lo que se repite mes a mes. Salen de contar los gastos
# reales de agosto: la misma nómina estaba escrita de cuatro formas
# ("PAGO NOMINA ROSA", "ROSA NOMINA", "NOMINA ROSA", "ROSA"), y esa
# dispersión es la que rompía el desglose de nómina por persona.
#
# El retiro de Mateo se llama RETIRO, no "nómina": el dueño no está en
# nómina, y llamarlo así es justo lo que hacía parecer que el negocio
# gastaba en personal un dinero que en realidad es reparto de utilidad.
#
# Las facturas de laboratorio tienen su propio módulo (Pagos a
# Laboratorios), que además crea el gasto solo; por eso no están aquí.
# Ninguno empieza por "PAGO": la guía de gastos lo pide así, y tiene
# razón -- todos los gastos son pagos, así que esa palabra no distingue
# nada y solo alarga la búsqueda. Los atajos son lo que más se va a
# escribir de ahora en adelante, así que son el sitio donde esa regla
# se cumple sola.
#
# Tampoco está el abono a COOAPA: ese crédito quedó pago. Si aparece
# otro, se escribe a mano y la categoría OBLIGACIONES FINANCIERAS sigue
# ahí para él.
CONCEPTOS_FRECUENTES = [
    ("NOMINA ROSA",            "NOMINA"),
    ("NOMINA NELSON",          "NOMINA"),
    ("EPS Y COLSANITAS",       "NOMINA"),
    ("RETIRO MATEO",           "RETIROS DEL PROPIETARIO"),
    ("ALMUERZOS MATEO",        "RETIROS DEL PROPIETARIO"),
    ("CONSULTA DRA ASTRID",    "HONORARIOS POR CONSULTA"),
    ("TURNO DOCTOR EXTERNO",   "HONORARIOS POR TURNO"),
    ("ARRIENDO LOCAL",         "ARRIENDO Y ADMINISTRACION"),
    ("ARRIENDO APTO",          "ARRIENDO APTO"),
    ("ADMINISTRACION",         "ARRIENDO Y ADMINISTRACION"),
    ("ENEL",                   "SERVICIOS PUBLICOS"),
    ("CLARO INTERNET",         "SERVICIOS PUBLICOS"),
    ("ALMUERZOS",              "ALIMENTACION"),
    ("PARQUEADERO",            "TRANSPORTE"),
    ("BUSES Y TRANSMILENIO",   "TRANSPORTE"),
    ("BISEL",                  "BISEL"),
]
CAT_POR_CONCEPTO = dict(CONCEPTOS_FRECUENTES)

# Palabras que ocupan el campo sin decir en qué se fue el dinero. Un
# gasto que solo dice "PAGO" es indistinguible de cualquier otro dentro
# de seis meses, cuando haga falta saber qué fue.
PALABRAS_VACIAS_GASTO = {"PAGO", "PAGOS", "GASTO", "GASTOS", "VARIOS",
                         "OTRO", "OTROS", "COMPRA", "COMPRAS", "ABONO",
                         "SALIDA", "DINERO", "EFECTIVO", "CAJA"}


def revisar_descripcion_gasto(desc):
    """
    Devuelve un aviso si la descripción no va a servirle a nadie dentro
    de unos meses, o None si está bien. AVISA, no bloquea: hay gastos
    legítimos de una sola palabra -- "MATEO", "PARQUEADERO" -- y frenar
    a quien está en el mostrador con un cliente delante haría que se
    registren menos gastos, que es peor que registrarlos mal.
    """
    limpio = " ".join(str(desc or "").split()).upper()
    if not limpio:
        return None
    if limpio in PALABRAS_VACIAS_GASTO:
        return ("«%s» no dice en qué se fue el dinero. Añade a quién o "
                "por qué: dentro de seis meses este gasto será "
                "imposible de identificar." % limpio)
    if len(limpio) < 5:
        return ("La descripción es muy corta. Si es un nombre, añade de "
                "qué se trata (por ejemplo «ROSA» → «PAGO NOMINA ROSA»).")
    return None


# Por encima de este monto se pide confirmación explícita. El gasto
# legítimo más alto registrado es el arriendo ($2.100.000), así que el
# umbral deja pasar la operación normal y solo frena lo excepcional --
# que es justo donde aparecían importes como un sándwich de $5.500.000.
UMBRAL_GASTO_ALTO = 2_500_000

# Agudeza visual con la que llegan prellenados los campos. No es un
# invento: es lo que el negocio venía registrando de hecho -- la factura
# imprimía "20/20" fijo en el PDF, sin mirar el dato -- así que un campo
# editable con ese valor por defecto es estrictamente más honesto que un
# texto quemado. Aun así es un valor por defecto, no una medición: si el
# optómetra midió otra cosa, hay que cambiarlo.
# =====================================================================
# INVENTARIO
# =====================================================================
# Una sola lista. Estaba escrita literalmente en dos sitios -- registrar
# y editar producto -- y añadir una categoría en uno solo dejaba
# productos que no se podían editar sin cambiarles la categoría.
CATEGORIAS_INVENTARIO = ["Montura", "Lente de Contacto", "Accesorio",
                         "Estuche", "Líquido", "Otro"]

# El estuche que se descuenta solo al vender unas gafas con montura de
# vitrina. Era una cadena suelta repetida en cuatro sitios.
ESTUCHE_GENERICO = "ESTUCHE-GENERICO"

# Por qué cambió el stock. Un -3 puede ser una rotura, un robo, un
# conteo mal hecho o una venta sin registrar: cuatro problemas distintos
# con cuatro soluciones distintas, y sin el motivo son indistinguibles.
MOTIVOS_AJUSTE = [
    "Conteo físico",
    "Rotura o daño",
    "Pérdida o robo",
    "Devolución a proveedor",
    "Devolución de cliente",
    "Reposición de proveedor",
    "Corrección de un error de digitación",
]
MOTIVO_SIN_ELEGIR = "— Elige un motivo —"

# Estaba escrito dentro del formulario de monturas. Sube aquí porque
# ahora el material es una columna propia y lo usan tres sitios.
MATERIALES_MONTURA = ["METALICA", "TITANIO", "ALUMINIO", "ACERO",
                      "PLASTICO", "ACETATO", "TR 90"]

# Margen = precio de venta dividido por el de compra. En el inventario
# real va de x4,3 a x12 según la montura, así que estos topes solo
# saltan ante algo claramente raro -- casi siempre un cero de más o de
# menos al teclear.
MARGEN_MINIMO_RARO = 1.3
MARGEN_MAXIMO_RARO = 20.0


def revisar_precios(compra, venta):
    """
    Mira si un par de precios tiene sentido. Devuelve (bloquea, aviso).

    Bloquea solo lo imposible: comprar más caro de lo que se vende. En el
    inventario había una montura a compra $250.000 y venta $130.000 --
    sus dos hermanas del mismo modelo costaban $25.000 -- y cada venta
    habría perdido $120.000 sin que nada lo dijera.

    Lo demás avisa y deja pasar: un margen puede ser raro y aun así ser
    verdad, y frenar a quien está registrando mercancía por una sospecha
    haría que se registre menos, que es peor.
    """
    compra, venta = cantidad_inv(compra), cantidad_inv(venta)
    if venta <= 0 or compra <= 0:
        return False, None
    if compra > venta:
        # Los '$' van escapados: dos sin escapar en el mismo texto los
        # toma Streamlit como delimitadores de fórmula LaTeX y se come lo
        # que hay en medio. El aviso salía con el icono y nada más.
        return True, (f"El precio de compra (\\${format_currency_co(compra)}) es "
                      f"mayor que el de venta (\\${format_currency_co(venta)}). "
                      f"Así se perdería dinero en cada venta: revisa si "
                      f"sobra o falta un cero.")
    margen = venta / compra
    if margen < MARGEN_MINIMO_RARO:
        return False, (f"El margen queda en x{str(round(margen, 1)).replace('.', ',')}, muy justo. "
                       f"Comprueba que los dos precios están bien.")
    if margen > MARGEN_MAXIMO_RARO:
        return False, (f"El margen sale x{margen:.0f}, mucho más de lo "
                       f"normal. Suele ser un cero de menos en el precio "
                       f"de compra.")
    return False, None


def opciones_de(filas, campo):
    """
    Los valores que ya existen en un campo, los más usados primero.

    Para ofrecerlos en un desplegable en vez de dejar el campo en texto
    libre. En 38 monturas había cuatro erratas -- MF APLQIUE, MF BLUE
    LIGTH, MF COMPAMY -- que son la misma marca escrita dos veces y
    parten sus cifras en dos.
    """
    cuenta = {}
    for f in filas:
        v = str(f.get(campo) or "").strip().upper()
        if v:
            cuenta[v] = cuenta.get(v, 0) + 1
    return sorted(cuenta, key=lambda x: (-cuenta[x], x))



# Por encima de estas unidades el ajuste pide confirmación. Un ajuste
# normal es de una o dos piezas; diez ya es un recuento, y cien es casi
# siempre un cero de más.
UMBRAL_AJUSTE_ALTO = 10




# A partir de cuántos días un trabajo que sigue abierto deja de ser
# "va lento" y pasa a ser "aquí hay algo mal". Al revisar la base
# aparecieron 21 trabajos de más de dos meses todavía marcados como si
# estuvieran en el laboratorio: casi seguro ya se entregaron y nadie
# tocó el estado. El aviso es para que no se vuelva a acumular.
DIAS_TRABAJO_ESTANCADO = 60





# Los cilindros de lente de contacto no son continuos como los de unas
# gafas: se fabrican en estos pasos. Siempre negativos, y sin cilindro
# significa que la lente es esferica.
CILINDROS_LC = [0.0, -0.75, -1.25, -1.75, -2.25, -2.75]


# gastos_vigentes (sin anulados) y gastos_que_cuentan (tampoco los «NO ES
# UN GASTO») viven en nucleo/gastos.py, para poder probarlas sin la app.


# Cuánto tiempo atrás se busca un gasto idéntico antes de dar por bueno
# uno nuevo. Cinco minutos cubre el doble clic y el "no pasó nada, le
# vuelvo a dar", sin estorbar a las dos nóminas de un mismo día, que se
# registran con horas de diferencia.
MINUTOS_GASTO_REPETIDO = 5


def gasto_igual_reciente(descripcion, monto, minutos=MINUTOS_GASTO_REPETIDO):
    """El gasto idéntico que ya se registró hace un momento, o None.

    El doble clic en «Guardar» creaba dos filas iguales. Pasó de verdad:
    al revisar la base aparecieron 31 grupos de gastos repetidos, y los
    del sistema nuevo que estaban en el MISMO MINUTO eran justo esto.

    Limpiar el formulario después de guardar no bastaba: los dos clics
    llegan antes de que la pantalla se recargue, así que la comprobación
    tiene que hacerse contra la base, que es la que ya tiene la primera
    fila cuando llega el segundo clic.

    Devuelve None si la consulta falla: ante la duda se deja guardar,
    porque frenar un gasto bueno es peor que admitir uno repetido, y el
    repetido se puede anular después.
    """
    try:
        desde = (now_co() - timedelta(minutes=minutos)).isoformat()
        filas = (supabase.table("gastos_caja")
                 .select("descripcion,monto,fecha_gasto,estado")
                 .gte("fecha_gasto", desde).execute().data or [])
    except Exception:
        return None
    objetivo = str(descripcion or "").strip().upper()
    for f in gastos_vigentes(filas):
        try:
            mismo_monto = int(float(f.get("monto") or 0)) == int(float(monto))
        except (TypeError, ValueError):
            mismo_monto = False
        if mismo_monto and str(f.get("descripcion") or "").strip().upper() == objetivo:
            return f
    return None

# Las dos horas a las que se entrega casi siempre.
HORAS_ENTREGA = ["10:00", "17:30"]

# Dias habiles que se prometen segun el trabajo. Un terminado sale en
# tres; un progresivo o un tallado necesita cinco.
DIAS_ENTREGA_NORMAL = 3
DIAS_ENTREGA_TALLADO = 5
FORMATOS_TALLADOS = ("Adición (Bifocal/Progresivo)", "Dos Pares")










def cantidad_inv(valor):
    """
    Un número del inventario, tolerando vacíos.

    `p.get("cantidad", 0)` NO protege de nada cuando la columna existe y
    está vacía: devuelve None, e int(None) revienta. Una sola fila así
    dejaba la pestaña Catálogo entera en un error.
    """
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return 0


AV_LEJOS_DEFECTO = "20/20"
AV_CERCA_DEFECTO = "0.50M"




def pacientes_para_listas():
    """
    Todas las fichas, con las columnas del Directorio. El CRM (Control
    Anual, Cumpleaños, Fichas repetidas, Directorio) y el aviso de
    homónimos pedían la tabla entera tres veces con columnas distintas
    (tres entradas de caché y nueve viajes a la base con ~2.900 fichas);
    con las mismas columnas es una sola lectura para todos.
    """
    columnas = ("documento,nombre_completo,celular,fecha_nacimiento,direccion,ocupacion,"
                "habeas_data,modificado_por,modificado_fecha")
    if columna_existe("pacientes", "sexo"):
        columnas += ",tipo_documento,sexo,estado_civil"
    if columna_existe("pacientes", "cod_municipio_residencia"):
        columnas += ",cod_municipio_residencia,zona_residencia"
    return consulta("pacientes", columnas=columnas, todas=True)


def avisar_homonimos(nombre, documento):
    """
    Al registrar un paciente, avisa si ya hay otra ficha con el mismo
    nombre completo y otro documento. En diciembre de 2026 había 30 así:
    en 14 la cédula solo cambiaba en 1 o 2 cifras (un error al teclearla)
    y el historial de la persona quedó partido en dos fichas.

    No frena nada: dos personas pueden llamarse igual. Si el documento
    ya es de un paciente (se está editando su ficha), no dice nada.
    """
    if not str(nombre or "").strip() or not str(documento or "").strip():
        return
    try:
        _pac = pacientes_para_listas()
    except Exception:
        return
    _doc = str(documento).strip().upper()
    if any(str(p.get("documento") or "").strip().upper() == _doc for p in _pac):
        return
    _hom = homonimos(nombre, _doc, _pac)
    if not _hom:
        return
    _h = _hom[0]
    _cel = f" (cel. {_h['celular']})" if _h["celular"] else ""
    if _h["parecido"]:
        st.warning(f"⚠️ Ya hay una ficha de **{str(nombre).strip().upper()}** con el documento "
                   f"**{_h['documento']}**{_cel}, que se parece mucho a **{_doc}**. ¿No será "
                   f"un error al teclear la cédula? Si es la misma persona, búscala por ese "
                   f"documento.")
    else:
        _otros = ", ".join(x["documento"] for x in _hom[:3])
        st.info(f"ℹ️ Ya hay otra ficha con el nombre **{str(nombre).strip().upper()}** "
                f"(documento {_otros}). Si es la misma persona —por ejemplo, antes tenía "
                f"tarjeta de identidad—, búscala por ese documento; si es otra, sigue sin "
                f"problema.")


def get_whatsapp_link(celular, mensaje):
    digits = clean_numeric_string(celular)
    if not digits: return "#"
    if not digits.startswith("57") and len(digits) == 10: digits = "57" + digits
    encoded_msg = urllib.parse.quote(mensaje)
    return f"https://wa.me/{digits}?text={encoded_msg}"

# Los botones de descarga reciben functools.partial(convert_df_to_excel, ...)
# y no el archivo ya hecho: así el Excel se arma solo cuando alguien pulsa
# el botón. Antes se armaba en CADA clic de la pantalla, pulsara nadie o no
# (el del Directorio, con los 2.909 pacientes, eran ~200 ms por clic).
def convert_df_to_excel(df, sheet_name="Reporte"):
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer: df.to_excel(writer, index=False, sheet_name=sheet_name)
    return output.getvalue()


# =====================================================================
# RESPALDO COMPLETO DE LA BASE
# =====================================================================
# La lista de tablas y el armado del Excel viven en nucleo/respaldo.py:
# los usan este botón y el respaldo automático semanal de GitHub.
def armar_respaldo_completo():
    return armar_respaldo(traer_todas_las_filas)

# Las cifras de las gráficas con los miles en punto, como en el resto de la
# aplicación: sin esto, Vega las pone a la inglesa ("1,500,000") en los ejes
# y en los cuadritos que salen al pasar el ratón.
LOCALE_GRAFICAS = {"number": {"decimal": ",", "thousands": ".", "grouping": [3],
                              "currency": ["$", ""]}}


def grafica(chart):
    """
    st.altair_chart a todo el ancho y con los números a la colombiana.

    La leyenda va arriba y no a la derecha: en el teléfono, a la derecha
    dejaba la gráfica en unos 90 px. Y en el eje de abajo, si los nombres
    no caben, se salta alguno en vez de montarlos uno sobre otro.
    """
    # Sin validar contra el esquema de Vega-Lite: st.altair_chart lo hace en
    # cada clic y cuesta 12-15 ms por gráfica (Analítica tiene 13, todas
    # vuelven a dibujarse en cada interacción). Las gráficas de la app son
    # fijas y ya se comprobaron; la pantalla final es la misma.
    spec = (chart.configure(locale=LOCALE_GRAFICAS)
            .configure_legend(orient="top", columns=1, labelLimit=260)
            .configure_axisX(labelOverlap=True)
            .to_dict(validate=False))
    st.vega_lite_chart(spec, use_container_width=True)


def styled_header(text, icon="", badge_html=""):
    st.markdown(f"""
        <div class="bv-encabezado" style="display:flex; align-items:center; justify-content:space-between;
                    flex-wrap:wrap; gap:6px 12px;
                    border-bottom: 2px solid #f5c2c2; padding-bottom:10px; margin-bottom:20px;">
            <h3 class="bv-titulo" style='font-weight:700; margin:0; color:#000000;'>{icon} {text}</h3>
            {badge_html}
        </div>
    """, unsafe_allow_html=True)



# =====================================================================
# Lectura de las fórmulas del registro antiguo
# =====================================================================
# El registro viejo escribía la misma graduación de muchas formas:
# "+125", "+1,25", "N-1,50X0", "ODI: -800", y a menudo con la adición,
# la DP, la agudeza visual o la altura del bifocal metidas en el mismo
# campo. Esto las lleva al formato que usa hoy la aplicación (el de
# build_rx_string):
#
#     +1.25 -0.50 x 105°        NEUTRO -0.75 x 90°        +2.00
#
# Las reglas salieron de mirar los 11.439 campos de fórmula reales de
# la base y de confirmarlas una por una con quien los escribió:
#
#   - El doble guion es un guion tecleado dos veces ("-1,25--1,75" es
#     -1.25 -1.75), y la barra suelta del final no significa nada.
#   - Las etiquetas se conservan: CERCA, LEJOS, EPS, GAFAS, LC, DRA...
#     Son ~700 campos, y "CERCA" cambia el significado clínico de la
#     graduación, así que descartarlas perdía más que las ilegibles.
#   - Cuando hay varias personas en un mismo campo ("AIDE: OD... /
#     CARLOS OD..."), cada una sale con su nombre. Son 169 campos.
#   - "N-0,5090" es "N -0,50 X 90" con la X perdida (23 campos).
#   - "+3.00X0.75X100" es "+3.00 -0.75 x 100": la primera X ocupa el
#     sitio del menos del cilindro, que siempre es negativo (9 campos).
#   - La AV, la ADD, la DP y la ALT se sacan aparte y se muestran al
#     lado, como datos propios que son.
#
# REGLA QUE MANDA SOBRE TODAS: si algo no se puede leer con certeza se
# devuelve fiable=False y quien llama muestra el texto original. En
# algo clínico, enseñar una fórmula posiblemente equivocada es peor
# que enseñar el texto crudo.
#
# Medido sobre 300 fórmulas reales: se interpretan 281 (93,7 %). Las
# 19 restantes son erratas de verdad y salen tal cual vinieron.
#
# Cuidado al tocar esto: durante el desarrollo, dos veces un .strip()
# se llevó por delante el signo menos de la esfera y "-0,25" acabó
# mostrándose como "+0.25". Hay una prueba de regresión que comprueba
# que ningún signo cambie.

















def formula_anterior_de(documento):
    """
    Busca la última graduación conocida de un documento, para poder
    dejarla puesta al abrir la consulta.

    Antes, al teclear el documento, solo se rellenaban los datos
    personales: nombre, celular, dirección. La graduación anterior no se
    tocaba, ni siquiera de un paciente con diez historias, así que había
    que teclearla de nuevo mirando el historial en otra pantalla. En un
    control eso es casi todo el trabajo: la consulta empieza por la
    fórmula de la vez pasada y se ajusta desde ahí.

    Mira en dos sitios, en este orden:

      1. La historia clínica más reciente que traiga graduación.
      2. Si ninguna la trae, el trabajo más reciente del registro
         antiguo. La mayoría de la gente del archivo viejo no tiene
         historia -- su graduación está anotada en el trabajo.

    De los 1.737 documentos de la base, 1.498 tienen fórmula en alguna
    historia y 195 más solo la tienen en el registro antiguo: por el
    primer camino se cubriría el 86%, por los dos el 97%. A los 44
    restantes no hay nada que cargarles.

    Devuelve None si no hay nada, o un diccionario con la graduación de
    cada ojo en números, la adición, la DP y -- esto es lo importante --
    de dónde y de cuándo salió. Quien atiende tiene que ver que lo que
    hay en los campos es la medida VIEJA y no una medida de hoy; si no
    se dice, se puede guardar tal cual creyendo que es la nueva.
    """
    if not documento:
        return None

    def _armar(od_txt, oi_txt, adicion_txt, dp_txt, fecha, de_donde):
        od = _rx_a_numeros(od_txt)
        oi = _rx_a_numeros(oi_txt)
        if od is None and oi is None:
            return None
        add = 0.0
        m_add = re.search(r"[+-]?\d+[.,]\d+", str(adicion_txt or ""))
        if m_add:
            try:
                add = abs(float(m_add.group(0).replace(",", ".")))
            except ValueError:
                add = 0.0
        dp_od, dp_oi = parse_dp_individual(dp_txt or "")
        return {
            "od": od, "oi": oi, "adicion": add,
            "dp_od": "" if dp_od in ("N/A", "") else dp_od,
            "dp_oi": "" if dp_oi in ("N/A", "") else dp_oi,
            "fecha": str(fecha or "")[:10],
            "de_donde": de_donde,
            # Un ojo que no se pudo leer se avisa: su campo se queda en 0
            # y eso no significa "neutro", significa "no se sabe".
            "od_ilegible": od is None and bool(str(od_txt or "").strip()),
            "oi_ilegible": oi is None and bool(str(oi_txt or "").strip()),
        }

    try:
        historias = supabase.table("historias_clinicas").select(
            "fecha, rx_final_od, rx_final_oi, adicion, dp").eq(
            "paciente_documento", documento).order("fecha", desc=True).execute().data or []
    except Exception:
        historias = []
    for h in historias:
        armada = _armar(h.get("rx_final_od"), h.get("rx_final_oi"),
                        h.get("adicion"), h.get("dp"), h.get("fecha"),
                        "historia clínica")
        if armada:
            return armada

    try:
        trabajos = supabase.table("registro_legado").select(
            "fecha, formula, numero_factura").eq(
            "cedula", documento).order("fecha", desc=True).execute().data or []
    except Exception:
        trabajos = []
    for t in trabajos:
        od, oi, add, etiqueta, fiable = rx_del_trabajo(t.get("formula"))
        if not fiable:
            continue
        # Una fórmula marcada CERCA no es la graduación de lejos: sembrarla
        # en los campos de lejos sería cambiarle el significado.
        if etiqueta and "CERCA" in etiqueta.upper():
            continue
        armada = _armar(od, oi, add, "", t.get("fecha"),
                        "registro antiguo" + (f", trabajo {t.get('numero_factura')}"
                                              if t.get("numero_factura") else ""))
        if armada:
            return armada
    return None


def sembrar_formula_anterior(documento):
    """
    Deja la graduación anterior puesta en los campos de Refracción y
    devuelve de dónde salió, para poder avisarlo.

    Las asignaciones a session_state van ANTES de que se dibujen esos
    campos: esto se llama desde la pestaña de Admisión, que en el
    script va por encima de la de Refracción, así que en la misma
    pasada los campos nacen ya con el valor. Al revés Streamlit
    reventaría (ver la regla de no asignar a la key de un widget ya
    dibujado).

    No se siembra nada cuando no hay graduación que leer: antes que
    poner un cero, que en una fórmula significa "neutro" y no "no se
    sabe", se deja el campo como estaba.
    """
    CLAVES_RX = ("esf_od", "cil_od", "eje_od", "esf_oi", "cil_oi", "eje_oi",
                 "add_input")
    datos = formula_anterior_de(documento)
    if not datos:
        # Sin graduación que cargar hay que VACIAR los campos, no dejarlos
        # como estaban: se está cargando a otra persona, y lo que hubiera
        # ahí es del paciente anterior. Dejarlo era peor que un cero --
        # una fórmula ajena en pantalla sin ningún aviso.
        for k in CLAVES_RX:
            st.session_state[k] = 0 if k.startswith("eje") else 0.0
        st.session_state.dp_od_input = ""
        st.session_state.dp_oi_input = ""
        st.session_state.formula_anterior_cargada = None
        return None
    # Lo mismo antes de sembrar: un ojo que no se pueda leer no se queda
    # con el valor del paciente de antes.
    for k in CLAVES_RX:
        st.session_state[k] = 0 if k.startswith("eje") else 0.0
    st.session_state.dp_od_input = ""
    st.session_state.dp_oi_input = ""
    for ojo, claves in (("od", ("esf_od", "cil_od", "eje_od")),
                        ("oi", ("esf_oi", "cil_oi", "eje_oi"))):
        valores = datos.get(ojo)
        if not valores:
            continue
        esf, cil, eje = valores
        st.session_state[claves[0]] = float(esf)
        st.session_state[claves[1]] = float(cil)
        st.session_state[claves[2]] = int(eje)
    if datos.get("adicion"):
        st.session_state.add_input = float(datos["adicion"])
    if datos.get("dp_od"):
        st.session_state.dp_od_input = str(datos["dp_od"])
    if datos.get("dp_oi"):
        st.session_state.dp_oi_input = str(datos["dp_oi"])
    st.session_state.formula_anterior_cargada = datos
    return datos












def procesar_historia_factura(historia, tipo_gafas):
    h = historia.copy()
    if tipo_gafas == "Lejos": h['adicion'] = ""
    elif tipo_gafas == "Cerca":
        h['rx_final_od'] = get_cerca_rx(h.get('rx_final_od'), h.get('adicion'))
        h['rx_final_oi'] = get_cerca_rx(h.get('rx_final_oi'), h.get('adicion'))
        h['adicion'] = ""
    return h

def parse_for_grid(rx_str):
    if not rx_str or rx_str == "N/A": return "NEUTRO", "", ""
    if "X" not in rx_str.upper(): return rx_str.upper(), "", ""
    parts = rx_str.upper().replace('X', ' ').split()
    if len(parts) < 3:
        # Texto que contiene 'X' pero no sigue el formato "esf cil Xeje"
        # (puede pasar con Fórmula Externa, que es texto libre). Se
        # muestra tal cual en vez de intentar forzarlo a la cuadrícula.
        return rx_str.upper(), "", ""
    esf = "NEUTRO" if parts[0] in ['N', 'NEUTRO'] else parts[0].upper()
    cil = parts[1]; eje = parts[2].upper()
    return esf, cil, eje








def anotar_cambios(tabla, registro, antes, escrito):
    """
    Deja en historial_cambios qué había antes de una corrección.

    sello_auditoria dice quién y cuándo; esto, además, QUÉ había. Una
    fila por campo que cambia de verdad (ver nucleo/historial.py). Se
    llama después de guardar, con la fila tal como estaba y lo que se le
    mandó al UPDATE.

    Si falla, la corrección ya está hecha y no se deshace: solo falta su
    rastro. Se deja en el registro de fallos sin interrumpir a nadie.
    Mientras la tabla no exista (fase 28), no hace nada.
    """
    try:
        if not tabla_existe("historial_cambios"):
            return
        quien = (st.session_state.get("user_info") or {}).get("nombre", "Desconocido")
        filas = filas_de_historial(tabla, registro, antes, escrito, quien,
                                   now_co().isoformat())
        if filas:
            supabase.table("historial_cambios").insert(filas).execute()
    except Exception as e:
        reportar_fallo(f"anotar en el historial el cambio de {tabla} {registro}. "
                       f"El cambio SÍ se guardó; solo falta su rastro", e, aviso=False)


def sello_auditoria():
    """
    Devuelve {"modificado_por": ..., "modificado_fecha": ...} con el
    usuario actualmente logueado y la hora Colombia -- para dejar
    rastro de quién hizo cada cambio sensible (anular, editar una
    venta, corregir un documento), importante en un negocio con
    varios empleados usando el mismo sistema.
    """
    usuario_actual = st.session_state.get("user_info", {}).get("nombre", "Desconocido")
    return {"modificado_por": usuario_actual, "modificado_fecha": now_co().isoformat()}


def mover_inventario(codigo, delta, motivo, factura=None, permitir_negativo=False):
    """
    Cambia el stock de un producto y deja constancia del movimiento. Las
    dos cosas por el mismo camino, siempre.

    Antes cada sitio hacía su propio "leer la cantidad y escribir la
    cantidad menos uno", y no quedaba rastro de nada: si un producto
    decía 3 y se habían comprado 10, no había forma de saber a dónde
    fueron los otros siete. Ahora toda entrada y toda salida pasan por
    aquí, así que la cantidad y su historia no pueden separarse -- salvo
    que alguien escriba en la tabla sin usar esta función.

    delta: positivo entra, negativo sale.
    motivo: uno de MOTIVOS_AJUSTE, o el motivo automático de la venta.
    factura: número de factura, cuando el movimiento viene de una venta.
    permitir_negativo: por defecto el stock se detiene en cero. Un
        inventario en -1 no es un dato, es un error a la vista.

    Devuelve (ok, cantidad_nueva, aviso). ok es False solo cuando el
    movimiento no se pudo hacer; aviso trae el detalle cuando algo no
    salió como se pidió pero tampoco es un fallo.
    """
    codigo = str(codigo or "").strip().upper()
    delta = int(delta or 0)
    if not codigo:
        return False, None, "Falta el código del producto."
    if delta == 0:
        return True, None, None

    try:
        fila = (supabase.table("inventario").select("cantidad")
                .eq("codigo", codigo).limit(1).execute().data)
    except Exception as e:
        return False, None, f"No se pudo leer el inventario: {e}"
    if not fila:
        return False, None, f"'{codigo}' no está en el inventario."

    actual = cantidad_inv(fila[0].get("cantidad"))
    nueva = actual + delta
    aviso = None
    if nueva < 0 and not permitir_negativo:
        nueva = 0
        aviso = (f"'{codigo}' estaba en {actual} y se pedían {abs(delta)}: "
                 f"queda en 0, no en negativo. Revisa el conteo físico.")
    # El movimiento que se registra es el que de verdad ocurrió, no el
    # que se pidió: si el stock se frenó en cero, la historia tiene que
    # decir eso y no otra cosa.
    delta_real = nueva - actual
    if delta_real == 0:
        return True, actual, aviso

    try:
        supabase.table("inventario").update(
            {"cantidad": nueva, **sello_auditoria()}
        ).eq("codigo", codigo).execute()
    except Exception as e:
        return False, None, f"No se pudo actualizar el stock: {e}"

    anotar_movimiento(codigo, delta_real, nueva, motivo, factura)
    # La caché de 60 s alimenta la alerta de la barra lateral y los
    # desplegables de montura y de venta menor. Si no se vacía aquí, una
    # montura recién vendida se seguiría ofreciendo durante un minuto --
    # y se podría vender dos veces.
    try:
        limpiar_cache_datos()
    except Exception:
        pass
    return True, nueva, aviso


def anotar_movimiento(codigo, delta, resultante, motivo, factura=None):
    """
    Escribe una línea en el libro de movimientos. Nada más.

    Va aparte de mover_inventario porque hay un caso que no mueve nada:
    registrar un producto nuevo ya crea la fila con su cantidad, y solo
    falta dejar dicho de dónde salió ese saldo inicial.

    El historial es opcional mientras no se corra la migración: la app
    tiene que funcionar antes y después de ella.
    """
    if not tabla_existe("movimientos_inventario"):
        return
    try:
        supabase.table("movimientos_inventario").insert({
            "codigo": str(codigo or "").strip().upper(),
            "fecha": now_co().isoformat(),
            "delta": int(delta),
            "cantidad_resultante": int(resultante),
            "motivo": motivo,
            "numero_factura": factura,
            "registrado_por": st.session_state.get(
                "user_info", {}).get("nombre", "Desconocido"),
        }).execute()
    except Exception as e:
        # El stock ya cambió y eso es lo que no puede perderse: que falle
        # la anotación no debe deshacer ni frenar una venta. Pero sin
        # anotación el inventario queda con un hueco que nadie puede
        # explicar después, así que se dice.
        reportar_fallo(
            f"No se pudo anotar el movimiento de inventario de {codigo} "
            f"({motivo}). El stock sí quedó actualizado, pero ese cambio "
            "no aparecerá en el historial de movimientos", e)


def _revertir_movimientos_de(numero_factura, montura_codigo=None):
    """
    Devuelve al inventario lo que una factura sacó, y dice qué devolvió.

    Con historial: se lee lo que esa factura descontó de verdad y se
    devuelve exactamente eso. Antes se devolvía siempre montura más
    estuche, aunque el estuche nunca hubiera salido -- si el producto se
    creó después de la venta, anular inventaba uno.

    Sin historial (facturas anteriores a la migración, o si la tabla no
    existe todavía) se recurre a lo de siempre: montura y estuche. Es una
    suposición, pero es la misma que llevaba haciendo el sistema y para
    esas facturas no hay mejor dato.
    """
    devueltos = []
    movs = []
    if numero_factura and tabla_existe("movimientos_inventario"):
        try:
            movs = (supabase.table("movimientos_inventario").select("*")
                    .eq("numero_factura", numero_factura)
                    .lt("delta", 0).execute().data) or []
        except Exception:
            movs = []
        # Si ya se devolvió antes, no se devuelve dos veces.
        try:
            ya = (supabase.table("movimientos_inventario").select("id_movimiento")
                  .eq("numero_factura", numero_factura)
                  .gt("delta", 0).limit(1).execute().data) or []
        except Exception:
            ya = []
        if ya:
            return []

    if movs:
        for m in movs:
            ok, _, _ = mover_inventario(
                m.get("codigo"), -int(m.get("delta") or 0),
                f"Anulación de la factura {numero_factura}",
                factura=numero_factura)
            if ok:
                devueltos.append(str(m.get("codigo")))
        return devueltos

    for _cod in (montura_codigo, ESTUCHE_GENERICO):
        if not _cod:
            continue
        ok, _, _ = mover_inventario(
            _cod, +1, f"Anulación de la factura {numero_factura}",
            factura=numero_factura)
        if ok:
            devueltos.append(str(_cod))
    return devueltos


def corregir_documento_paciente(doc_viejo, doc_nuevo):
    """
    Corrige el documento de un paciente en CASCADA: actualiza la fila
    en pacientes, y todas las historias_clinicas y ventas_facturacion
    que tuvieran ese documento (no solo la factura que se esté
    editando -- si el mismo error de captura se repitió en varias
    visitas, todas quedan vinculadas al documento correcto).
    Antes de tocar nada, valida que doc_nuevo no pertenezca YA a otro
    paciente distinto (evita fusionar accidentalmente dos personas).
    Devuelve (ok: bool, mensaje: str, es_colision: bool) -- es_colision
    le indica al llamador si el fallo fue específicamente porque el
    documento nuevo ya pertenece a alguien más, para poder ofrecer la
    opción de fusionar en vez de solo mostrar el error.
    """
    doc_viejo, doc_nuevo = str(doc_viejo).strip(), str(doc_nuevo).strip()
    if doc_viejo == doc_nuevo:
        return True, "", False
    if not documento_parece_valido(doc_nuevo):
        return False, "El nuevo documento no parece válido (debe contener al menos un número).", False
    ya_existe = supabase.table("pacientes").select("documento").eq("documento", doc_nuevo).execute().data
    if ya_existe:
        return False, (f"Ya existe un paciente registrado con el documento '{doc_nuevo}'. "
                        f"Si es la misma persona duplicada, puedes fusionar los registros."), True
    try:
        sello_aud = sello_auditoria()
        supabase.table("pacientes").update({"documento": doc_nuevo, **sello_aud}).eq("documento", doc_viejo).execute()
        supabase.table("historias_clinicas").update({"paciente_documento": doc_nuevo, **sello_aud}).eq("paciente_documento", doc_viejo).execute()
        _mover_documento_en_ventas_y_demas(doc_viejo, doc_nuevo, sello_aud)
        return True, f"Documento corregido de '{doc_viejo}' a '{doc_nuevo}' en todos los registros vinculados.", False
    except Exception as e:
        return False, f"Error al corregir el documento: {e}", False


def _mover_documento_en_ventas_y_demas(doc_viejo, doc_nuevo, sello_aud):
    """
    Pasa las facturas, los cobros y los contactos del CRM de un documento
    a otro.

    El titular de la factura solo cambia donde ERA esta persona. Antes se
    le ponía el documento nuevo a todas sus facturas, y si una la había
    pagado otra persona (un papá, una empresa), su documento se perdía.
    Los cobros de saldo y los contactos del CRM no se movían: quedaban
    apuntando a una cédula que ya no existe.
    """
    supabase.table("ventas_facturacion").update({"titular_doc": doc_nuevo, **sello_aud}) \
        .eq("titular_doc", doc_viejo).execute()
    supabase.table("ventas_facturacion").update({"paciente_documento": doc_nuevo, **sello_aud}) \
        .eq("paciente_documento", doc_viejo).execute()
    for _tabla in ("pagos_saldos", "contactos_crm"):
        if tabla_existe(_tabla):
            supabase.table(_tabla).update({"paciente_documento": doc_nuevo}) \
                .eq("paciente_documento", doc_viejo).execute()


def fusionar_pacientes(doc_a_eliminar, doc_a_conservar):
    """
    Une dos fichas que resultaron ser la MISMA persona (una cédula mal
    tecleada, una tarjeta de identidad que pasó a cédula, un nombre
    escrito en la casilla del documento). Pasa al documento que se
    conserva las historias, las facturas, los cobros y los contactos del
    CRM; le pasa a su ficha lo que no tenía y la otra sí (celular, fecha
    de nacimiento...); borra la ficha sobrante y deja en el historial de
    cambios cómo era.

    Siempre a mano y confirmado por alguien: unir a dos personas
    DISTINTAS sería mucho peor que tenerlas repetidas. Si falla a mitad,
    se puede repetir: mover de un documento a otro dos veces no hace
    daño.
    """
    doc_e, doc_c = str(doc_a_eliminar).strip(), str(doc_a_conservar).strip()
    if doc_e == doc_c:
        return False, "Es el mismo documento: no hay nada que unir."
    try:
        _fichas = supabase.table("pacientes").select("*").in_("documento", [doc_e, doc_c]).execute().data or []
        f_e = next((f for f in _fichas if str(f.get("documento") or "").strip() == doc_e), None)
        f_c = next((f for f in _fichas if str(f.get("documento") or "").strip() == doc_c), None)
        sello_aud = sello_auditoria()
        supabase.table("historias_clinicas").update({"paciente_documento": doc_c, **sello_aud}) \
            .eq("paciente_documento", doc_e).execute()
        _mover_documento_en_ventas_y_demas(doc_e, doc_c, sello_aud)
        if f_e:
            if f_c:
                _pasar = datos_de_la_otra_ficha(f_c, f_e)
                if _pasar:
                    supabase.table("pacientes").update({**_pasar, **sello_aud}).eq("documento", doc_c).execute()
                    anotar_cambios("pacientes", doc_c, f_c, _pasar)
                supabase.table("pacientes").delete().eq("documento", doc_e).execute()
            else:
                # El documento que se conserva no tenía ficha: esta pasa a él.
                supabase.table("pacientes").update({"documento": doc_c, **sello_aud}) \
                    .eq("documento", doc_e).execute()
            # La ficha que desaparece, entera, en «Qué se cambió»: si la
            # unión fue un error, de ahí se puede rehacer.
            anotar_cambios("pacientes", doc_e,
                           {"ficha": json.dumps({k: v for k, v in f_e.items() if v not in (None, "")},
                                                ensure_ascii=False, default=str)},
                           {"ficha": f"UNIDA A {doc_c}"})
        return True, f"Registros unidos en el documento '{doc_c}'. La ficha repetida se eliminó."
    except Exception as e:
        return False, f"Error al unir las fichas (se puede volver a intentar): {e}"

# =====================================================================
# 5. FUNCIONES DE DIBUJO DE PDF (se mantienen igual, solo usan logo.png)
# =====================================================================
def celda_ajustada(pdf, w, h, texto, border=0, ln=0, align="L", min_tam=6.5, lineas=1):
    """
    Como pdf.cell(), pero el texto no se sale de su casilla.

    cell() no corta nada: una descripción de 105 letras (las hay) pasaba
    por encima de CANT., V.UNIT. y TOTAL y se salía de la hoja, y un
    nombre largo tapaba la etiqueta de al lado en la orden del
    laboratorio. Aquí se busca la letra más grande (sin pasar de la
    puesta ni bajar de `min_tam`) con la que el texto cabe: en un
    renglón o, si la casilla admite `lineas` > 1 y así se lee más
    grande, partido en renglones. Solo si ni con la más chica cabe, se
    recorta con «...».
    """
    texto = str(texto or "")
    familia, estilo, tam = pdf.font_family, pdf.font_style, pdf.font_size_pt
    util = w - 2 * pdf.c_margin
    tamanos = []
    s = tam
    while s >= min_tam:
        tamanos.append(s)
        s -= 0.5

    def renglones_con(s):
        pdf.set_font(familia, estilo, s)
        return pdf.multi_cell(w, h / lineas, texto, dry_run=True, output="LINES")

    en_uno = next((s for s in tamanos
                   if (pdf.set_font(familia, estilo, s) or True)
                   and pdf.get_string_width(texto) <= util), None)
    en_varios = None
    if lineas > 1:
        en_varios = next((s for s in tamanos if len(renglones_con(s)) <= lineas), None)
    x, y = pdf.get_x(), pdf.get_y()
    if en_varios is not None and (en_uno is None or en_varios > en_uno + 0.5):
        renglones = renglones_con(en_varios)
    else:
        pdf.set_font(familia, estilo, en_uno if en_uno is not None else min_tam)
        if en_uno is None and lineas > 1:
            renglones = renglones_con(min_tam)
            ultimo = renglones[lineas - 1]
            while ultimo and pdf.get_string_width(ultimo.rstrip() + "...") > util:
                ultimo = ultimo[:-1]
            renglones = renglones[:lineas - 1] + [ultimo.rstrip() + "..."]
        else:
            if en_uno is None:
                while texto and pdf.get_string_width(texto.rstrip() + "...") > util:
                    texto = texto[:-1]
                texto = texto.rstrip() + "..."
            pdf.cell(w, h, texto, border=border, ln=ln, align=align)
            pdf.set_font(familia, estilo, tam)
            return
    alto = h / lineas
    y0 = y + (h - alto * len(renglones)) / 2
    for k, r in enumerate(renglones):
        pdf.set_xy(x, y0 + k * alto)
        pdf.cell(w, alto, r, border=0, align=align)
    if border:
        pdf.set_xy(x, y)
        pdf.cell(w, h, "", border=border)
    if ln:
        pdf.set_xy(pdf.l_margin, y + h)
    else:
        pdf.set_xy(x + w, y)
    pdf.set_font(familia, estilo, tam)


def dibujar_media_carta(pdf, paciente, historia, venta, tipo_documento, logo_path="logo.png", fecha_impresion=None):
    pdf.set_font("helvetica", "B", 10)
    pdf.text(10, 15, "Boomerang Vision MF")
    pdf.set_font("helvetica", "", 8.5)
    pdf.text(10, 19, "No Responsable de IVA")
    pdf.text(10, 23, "NIT. 1022396649-1")
    pdf.text(10, 27, "C.C. UNISUR Local 1114")
    pdf.text(10, 31, "TEL. 601-9045922")
    pdf.text(10, 35, "CEL: 3118831369")
    if os.path.exists(logo_path): pdf.image(logo_path, x=145, y=10, w=55)
    
    pdf.set_font("helvetica", "", 9); pdf.set_xy(10, 39)
    pdf.cell(20, 6, "FECHA", border=1)
    pdf.set_font("helvetica", "B", 9)
    pdf.cell(65, 6, (fecha_impresion or now_co()).strftime("%d/%m/%Y %H:%M"), border=1)
    
    pdf.set_font("helvetica", "", 9)
    pdf.cell(55, 6, "FACTURA", border=1, align="R")
    pdf.set_font("helvetica", "B", 10)
    pdf.cell(55, 6, f"No. {formatear_numero_factura_display(venta['numero_factura'])}", border=1, ln=1, align="C")
    
    pdf.set_font("helvetica", "", 8.5); pdf.set_xy(10, 46)
    pdf.cell(20, 6, "NOMBRE:", border=1); pdf.set_font("helvetica", "B", 8.5)
    celda_ajustada(pdf, 85, 6, venta['titular_nombre'], border=1); pdf.set_font("helvetica", "", 8.5)
    pdf.cell(15, 6, "TEL:", border=1); pdf.cell(75, 6, str(venta['titular_tel']), border=1, ln=1)
    
    pdf.set_xy(10, 52)
    pdf.cell(20, 6, "DIRECCION:", border=1); celda_ajustada(pdf, 85, 6, paciente.get('direccion', ''), border=1)
    pdf.cell(15, 6, "D.I:", border=1); pdf.cell(75, 6, str(venta['titular_doc']), border=1, ln=1)
    
    pdf.set_font("helvetica", "B", 8.5); pdf.set_xy(10, 60)
    pdf.cell(15, 6, "COD.", border=1, align="C"); pdf.cell(110, 6, "DESCRIPCION", border=1, align="C")
    pdf.cell(15, 6, "CANT.", border=1, align="C"); pdf.cell(27, 6, "V.UNIT.", border=1, align="C"); pdf.cell(28, 6, "TOTAL", border=1, ln=1, align="C")
    
    pdf.set_font("helvetica", "", 8.5); pdf.set_xy(10, 66)
    pdf.cell(15, 8, "1", border=1, align="C"); celda_ajustada(pdf, 110, 8, venta['descripcion'], border=1, lineas=2)
    pdf.cell(15, 8, "1", border=1, align="C"); pdf.cell(27, 8, f"$ {format_currency_co(venta['subtotal'])}", border=1, align="R")
    pdf.cell(28, 8, f"$ {format_currency_co(venta['subtotal'])}", border=1, ln=1, align="R")
    
    pdf.set_xy(10, 74)
    pdf.cell(15, 6, "", border=1); pdf.cell(110, 6, "", border=1); pdf.cell(15, 6, "", border=1); pdf.cell(27, 6, "", border=1); pdf.cell(28, 6, "", border=1, ln=1)

    pdf.set_font("helvetica", "B", 8.5); pdf.set_xy(10, 81)
    pdf.cell(110, 5, f"ENTREGA: {formatear_entrega(venta.get('fecha_entrega'))}", border=1, ln=1)
    
    pdf.set_font("helvetica", "", 8); pdf.set_xy(10, 86)
    celda_ajustada(pdf, 70, 5, f"RX FINAL: {paciente['nombre_completo']}", border="L,T,B")
    pdf.set_font("helvetica", "B", 8); pdf.cell(40, 5, "AV", border="T,B", ln=1, align="C")
    
    # La AV se imprimía quemada como "20/20" en ambos ojos, ignorando lo
    # que se hubiera registrado: una factura decía 20/20 aunque el
    # optómetra hubiera anotado 20/40. Ahora sale el dato real, y solo si
    # no hay ninguno se cae al valor por defecto.
    av_od_fc = str(venta.get('av_od') or historia.get('av_od') or AV_LEJOS_DEFECTO).upper()
    av_oi_fc = str(venta.get('av_oi') or historia.get('av_oi') or AV_LEJOS_DEFECTO).upper()

    pdf.set_font("helvetica", "", 8); pdf.set_xy(10, 91)
    pdf.cell(70, 5, f"OD: {format_rx_ui(historia.get('rx_final_od', 'N/A'))}", border="L,B"); pdf.cell(40, 5, av_od_fc, border="B", ln=1, align="C")
    
    pdf.set_xy(10, 96); pdf.cell(70, 5, f"OI: {format_rx_ui(historia.get('rx_final_oi', 'N/A'))}", border="L,B"); pdf.cell(40, 5, av_oi_fc, border="B", ln=1, align="C")
    
    add_str = format_add(historia.get('adicion'))
    add_text = f" ADD: {add_str}" if add_str else ""
    alt_text = f" | ALTURA: {venta['altura_focal']}" if venta.get('altura_focal') else ""
    _dp_fc = dp_para_imprimir(historia.get('dp'))
    dp_texto_fc = f"DP: {_dp_fc}" if _dp_fc else ""
    pdf.set_xy(10, 101)
    pdf.cell(110, 5, f"{dp_texto_fc}{add_text}{alt_text}", border="L,B,R", ln=1)
    
    totales = [("SUBTOTAL", venta['subtotal']), ("DESCUENTO", venta['descuento']), ("TOTAL", venta['total']), ("ABONO", venta['abono']), ("SALDO", venta['saldo'])]
    for i, (concepto, valor) in enumerate(totales):
        pdf.set_xy(120, 81 + (i * 5))
        pdf.set_font("helvetica", "", 8); pdf.cell(50, 5, concepto, border=1, align="C")
        pdf.set_font("helvetica", "B" if concepto in ["TOTAL", "SALDO"] else "", 8)
        pdf.cell(35, 5, f"$ {format_currency_co(valor)}", border=1, ln=1, align="R")

    pdf.set_font("helvetica", "", 7.5); pdf.set_xy(120, 106)
    # De la venta, no de la historia clinica: son dos cosas distintas y el
    # diagnostico del paciente no tiene por que ir en un documento de cobro.
    obs_texto = f"OBS: {venta.get('observaciones', '') or ''}"
    celda_ajustada(pdf, 85, 5, obs_texto, border=1, min_tam=6)

    pdf.set_font("helvetica", "B", 8); pdf.set_xy(10, 112)
    pdf.cell(195, 4.5, "DESPUES DE 30 DIAS NO RESPONDEMOS POR TRABAJOS", border=1, ln=1, align="C")
    
    pdf.set_xy(10, 117); pdf.set_font("helvetica", "B", 7.5); pdf.cell(25, 10, "GARANTIA:", border=1, align="C")
    pdf.set_xy(35, 117); pdf.set_font("helvetica", "", 6.5)
    pdf.multi_cell(170, 3.3, "* Lentes oftálmicos aplica por defectos de fabricación por un mes.\n** No hay garantía por manipulación indebida o limpieza con productos abrasivos.\n*** No se da garantía por fórmulas de otro sitio.", border=1)
    
    pdf.set_font("helvetica", "I", 7); pdf.set_xy(10, 128)
    pdf.cell(195, 4, f"BOOMERANG VISION  --  {tipo_documento}", align="C", ln=1)


# ── Imprimir la factura ───────────────────────────────────────────────
# Hubo una época en que la factura se dibujaba DOS veces: el PDF, que
# se descargaba, y una copia hecha a mano en HTML, que era la que se
# veía en pantalla y la que mandaba al papel el botón de imprimir.
#
# Mantener las dos iguales resultó imposible. Se desviaron en el
# membrete (una llevaba el logo y la otra el nombre en texto), en los
# márgenes y en el reparto de las hojas. Y la del navegador arrastraba
# problemas que el PDF no tiene: Chrome le escribía encima la
# dirección de la página -- con el token de la sesión dentro -- y,
# según lo que midiera la factura, metía las dos copias en una sola
# hoja y la óptica se quedaba sin la suya.
#
# Ya no. El PDF es el único documento: es lo que se ve en pantalla, lo
# que se descarga y lo que sale por la impresora. Dos cosas no se
# pueden desviar cuando son una sola.


def panel_impresion(pdf_bytes, etiqueta="🖨️ Imprimir"):
    """
    Enseña e imprime EL MISMO PDF que se descarga. Un solo documento.

    Antes había dos versiones de la misma factura: el PDF, que se
    descargaba, y una copia hecha a mano en HTML, que era la que se veía
    en pantalla y la que mandaba al papel el botón. Mantener las dos
    iguales resultó imposible -- se desviaron en el membrete, en los
    márgenes y en el reparto de las hojas -- y encima la del navegador
    arrastraba problemas que el PDF no tiene: Chrome escribía la
    dirección de la página en el margen, y según el ancho de la factura
    metía las dos copias en una sola hoja.

    Así que la copia en HTML desaparece. Lo que se ve aquí es el PDF, y
    lo que sale por la impresora es ese mismo PDF: no hay forma de que
    se desvíen porque ya no son dos cosas.

    Cómo imprime: el PDF se mete en un marco oculto de la página
    principal y se le pide imprimir a ÉL, no a la página. Chrome manda
    entonces el documento tal cual, sin cabeceras ni pies suyos y con
    sus dos hojas. Si el navegador no deja (Firefox lo impide), se abre
    el PDF en una pestaña y allí Ctrl+P hace lo mismo.

    POR QUÉ NO HAY VISTA PREVIA AQUÍ DENTRO
    ---------------------------------------
    La había, y en Chrome y en Brave salía como un cuadro gris que
    decía "el navegador bloqueó esta página"; en Firefox se veía bien.
    El motivo es que este panel vive dentro del marco de un componente
    de Streamlit, cuyo documento tiene ORIGEN OPACO, y Chromium no deja
    que un marco de ese origen abra un PDF. Se intentó pedirle el
    enlace a la ventana principal -- que es lo que hace el botón de
    imprimir, y por eso ese sí funciona -- y no bastó: Chromium mira el
    origen de QUIEN CARGA el marco, no el de quien creó el enlace.

    Así que no hay vista previa: quedan el botón de descargar, que está
    justo encima, y el de imprimir. Son los dos que se usan. Un cuadro
    gris que dice "bloqueado" parece que el sistema está roto aunque no
    lo esté, y eso lo ve el cliente por encima del hombro.
    """
    b64 = base64.b64encode(pdf_bytes).decode()
    visor = f"""<!doctype html><html lang="es"><head><meta charset="utf-8"><style>
 body {{ margin:0; font-family:Helvetica,Arial,sans-serif; }}
 /* De ancho completo, para que quede igual que el boton de descargar
    que va a su lado: los dos son la misma clase de accion. */
 button {{ width:100%; font:600 15px Helvetica,Arial,sans-serif; padding:9px 16px;
          cursor:pointer; border:none; border-radius:8px;
          background:#D50000; color:#fff; }}
 button:hover {{ background:#b00000; }}
 .nota {{ font-size:12px; color:#555; margin:4px 2px 0 2px;
         text-align:center; }}
</style></head><body>
 <button id="btnImp" type="button">{_html.escape(str(etiqueta))}</button>
 <div class="nota" id="nota"></div>
 <script>
   var B64 = "{b64}";

   function aBytes(b64) {{
     var bin = atob(b64), n = bin.length, arr = new Uint8Array(n);
     for (var i = 0; i < n; i++) {{ arr[i] = bin.charCodeAt(i); }}
     return arr;
   }}

   var urlLocal = URL.createObjectURL(
       new Blob([aBytes(B64)], {{ type: "application/pdf" }}));


   function avisar(texto) {{ document.getElementById("nota").textContent = texto; }}

   document.getElementById("btnImp").addEventListener("click", function () {{
     var W, D;
     try {{ W = window.top || window.parent; D = W.document; }}
     catch (e) {{ W = window; D = document; }}
     var url;
     try {{
       // El marco va en la página principal y el Blob se crea con el
       // constructor de ESA ventana: si se crea aquí dentro, el enlace
       // pertenece al marco del componente y la página principal no lo
       // puede abrir.
       url = W.URL.createObjectURL(
           new W.Blob([aBytes(B64)], {{ type: "application/pdf" }}));
     }} catch (e) {{
       W = window; D = document;
       url = urlLocal;
     }}
     var viejo = D.getElementById("bv-pdf-imprimir");
     if (viejo) {{ viejo.parentNode.removeChild(viejo); }}
     var marco = D.createElement("iframe");
     marco.id = "bv-pdf-imprimir";
     marco.setAttribute("aria-hidden", "true");
     // Oculto pero NO con display:none: un marco sin caja no termina de
     // cargar el PDF en Chrome y entonces no hay nada que imprimir.
     marco.style.cssText = "position:fixed;left:-9999px;top:0;"
                         + "width:800px;height:1100px;border:0;";
     marco.src = url;
     var yaFue = false;
     marco.onload = function () {{
       if (yaFue) {{ return; }}
       yaFue = true;
       setTimeout(function () {{
         try {{
           marco.contentWindow.focus();
           marco.contentWindow.print();
           avisar("Se abrió el diálogo de impresión con las dos copias.");
         }} catch (e) {{
           // Firefox no deja imprimir un PDF metido en un marco. Se abre
           // en una pestaña, donde Ctrl+P imprime ese mismo documento.
           W.open(url, "_blank");
           avisar("Tu navegador no deja imprimir desde aquí: se abrió el "
                + "PDF en otra pestaña, pulsa Ctrl+P (⌘+P en Mac).");
         }}
       }}, 250);
     }};
     D.body.appendChild(marco);
   }});
 </script></body></html>"""
    # 78 px: el boton y el renglon donde el propio boton escribe si
    # algo no salio bien. Antes eran 900, que era el sitio del visor
    # incrustado; sin el, ese hueco quedaba en blanco.
    # Alto justo para el botón y una línea de nota: con 78 quedaba un hueco
    # de 40 px debajo del botón (y en el teléfono, entre Imprimir y
    # Descargar).
    components.html(visor, height=60)


def dibujar_orden_laboratorio(pdf, paciente, historia, venta, tipo_orden="", logo_path="logo.png", fecha_impresion=None):
    pdf.rect(10, 10, 80, 18); pdf.set_font("helvetica", "B", 34); pdf.set_xy(10, 10)
    pdf.cell(80, 18, f"{formatear_numero_factura_display(venta['numero_factura'])}", border=0, align="C")
    
    if os.path.exists(logo_path): pdf.image(logo_path, x=95, y=10, w=52)
        
    pdf.set_font("helvetica", "B", 10); pdf.set_xy(150, 10); pdf.cell(55, 4, "Boomerang Vision", ln=1, align="R")
    pdf.set_font("helvetica", "", 8); pdf.set_xy(150, 14); pdf.cell(55, 4, "C.C. UNISUR Local 1114", ln=1, align="R")
    pdf.set_xy(150, 18); pdf.cell(55, 4, "TEL. 601-9045922", ln=1, align="R")
    
    pdf.set_xy(10, 30); pdf.set_font("helvetica", "B", 12)
    pdf.cell(125, 6, "ORDEN DE LABORATORIO", border="T,B")
    
    pdf.set_font("helvetica", "", 8.5)
    pdf.cell(15, 6, "FECHA", border="T,B")
    pdf.set_font("helvetica", "", 9); pdf.cell(55, 6, (fecha_impresion or now_co()).strftime("%d/%m/%Y %H:%M"), border="T,B", ln=1)
    
    # El documento faltaba por completo en esta orden: con dos trabajos del
    # mismo nombre no habia forma de distinguirlos. Se reparte el ancho de
    # la fila (195 mm) para que quepan los tres datos.
    pdf.set_xy(10, 38); pdf.set_font("helvetica", "", 8.5); pdf.cell(18, 6, "NOMBRE:", border="B")
    pdf.set_font("helvetica", "B", 9); celda_ajustada(pdf, 72, 6, venta['titular_nombre'].upper(), border="B")
    pdf.set_font("helvetica", "", 8.5); pdf.cell(13, 6, "D.I:", border="B")
    pdf.set_font("helvetica", "", 9); pdf.cell(40, 6, str(venta.get('titular_doc') or ''), border="B")
    pdf.set_font("helvetica", "", 8.5); pdf.cell(12, 6, "TEL:", border="B")
    pdf.set_font("helvetica", "", 9); pdf.cell(40, 6, str(venta['titular_tel']), border="B", ln=1)
    
    pdf.set_xy(10, 46); pdf.set_font("helvetica", "B", 8); pdf.cell(195, 5, "DETALLE", border="B", ln=1, align="C")
    
    pdf.set_xy(10, 52); pdf.set_font("helvetica", "", 9)
    celda_ajustada(pdf, 150, 7, venta['descripcion'].upper(), border="B", lineas=2)
    pdf.cell(45, 7, f"$  {format_currency_co(venta['total'])}", border="B", ln=1, align="R")
    
    pdf.set_xy(10, 59)
    if tipo_orden:
        pdf.set_font("helvetica", "B", 10)
        pdf.cell(150, 6, f"*** RX {tipo_orden.upper()} ***", border="B")
    else:
        pdf.cell(150, 6, "", border="B")
    pdf.set_font("helvetica", "", 9)
    pdf.cell(45, 6, "$             -", border="B", ln=1, align="R")
    
    pdf.set_xy(10, 67); pdf.set_font("helvetica", "B", 8.5); pdf.cell(195, 5, f"RX FINAL: {paciente['nombre_completo'].upper()}", border=1, ln=1, align="C")
    
    add_str = format_add(historia.get('adicion'))
    texto_add = f"ADD: {add_str}" if add_str else ""
    alt_val = f" {venta['altura_focal']}" if venta.get('altura_focal') else ""
    
    pdf.set_xy(10, 72); pdf.set_font("helvetica", "B", 9)
    pdf.cell(85, 6, f"OD:    {format_rx_ui(historia.get('rx_final_od', 'N/A'))}", border=1)
    pdf.cell(75, 6, texto_add, border=1); pdf.cell(35, 6, f"ALTURA: {alt_val}", border=1, ln=1, align="C")
    
    pdf.set_xy(10, 78); pdf.cell(85, 6, f"OI:     {format_rx_ui(historia.get('rx_final_oi', 'N/A'))}", border=1)
    dp_texto_ol = dp_para_imprimir(historia.get('dp'))
    pdf.cell(75, 6, f"DP: {dp_texto_ol}", border=1); pdf.cell(35, 6, f"ALTURA: {alt_val}", border=1, ln=1, align="C")
    
    pdf.set_xy(10, 87); pdf.set_font("helvetica", "B", 18)
    pdf.multi_cell(110, 8, formatear_entrega(venta.get('fecha_entrega')).upper(), border=0)
    
    totales_orden = [("TOTAL", venta['total']), ("ABONO", venta['abono']), ("SALDO", venta['saldo'])]
    for i, (concepto, valor) in enumerate(totales_orden):
        pdf.set_xy(125, 87 + (i * 5))
        pdf.set_font("helvetica", "", 8); pdf.cell(35, 5, concepto, border="B")
        pdf.set_font("helvetica", "B", 9); pdf.cell(35, 5, f"$  {format_currency_co(valor)}", border="B", ln=1, align="R")
        
    pdf.set_font("helvetica", "I", 7); pdf.set_xy(10, 128)
    pdf.cell(195, 4, f"BOOMERANG VISION -- ORDEN DE LAB / EXCEL", align="C", ln=1)

def dibujar_prescripcion_clinica(pdf, paciente, historia, detalles_rx, logo_path="logo.png", fecha_impresion=None):
    pdf.set_font("helvetica", "B", 10)
    if os.path.exists(logo_path): pdf.image(logo_path, x=10, y=10, w=45)
    pdf.set_xy(60, 10); pdf.set_font("helvetica", "", 9)
    pdf.cell(80, 5, "Boomerang Vision MF", ln=1)
    pdf.set_x(60); pdf.cell(80, 5, "C.C. UNISUR Local 1114 Soacha", ln=1)
    pdf.set_x(60); pdf.cell(80, 5, "Teléfono 6019045922", ln=1)
    
    pdf.set_xy(120, 15); pdf.set_font("helvetica", "B", 16)
    pdf.cell(85, 8, "PRESCRIPCION OPTICA", align="C", ln=1)
    if str(historia.get('observaciones', '')).upper() == "FÓRMULA EXTERNA":
        pdf.set_xy(120, 23); pdf.set_font("helvetica", "BI", 9); pdf.set_text_color(180, 0, 0)
        pdf.cell(85, 5, "*** FÓRMULA EXTERNA ***", align="C", ln=1); pdf.set_text_color(0, 0, 0)
    
    pdf.ln(5); y_start = 28
    pdf.set_xy(10, y_start); pdf.set_font("helvetica", "I", 8)
    pdf.cell(110, 4, "Nombre del paciente:", border="L,T,R"); pdf.cell(25, 4, "Fecha", border=1, align="C")
    pdf.set_font("helvetica", "", 9); pdf.cell(60, 4, (fecha_impresion or now_co()).strftime("%d/%m/%Y %I:%M %p"), border=1, align="C", ln=1)

    pdf.set_x(10); pdf.set_font("helvetica", "", 10)
    pdf.cell(110, 6, paciente['nombre_completo'].upper(), border="L,B,R")
    pdf.set_font("helvetica", "I", 8); pdf.cell(45, 3, "Identificación", border="L,R", align="C"); pdf.cell(40, 3, "Tipo", border="L,R", align="C", ln=1)

    pdf.set_x(10); pdf.cell(110, 4, "", border=0)
    _tipo_doc_rx = (paciente.get("tipo_documento") or tipo_documento_probable(
        paciente.get("documento"), paciente.get("fecha_nacimiento"), now_co().date()))
    _prof_rx = profesional_de_la_receta(historia)
    pdf.set_font("helvetica", "", 9); pdf.cell(10, 4, _tipo_doc_rx, border="L,B", align="C")
    pdf.cell(35, 4, str(paciente['documento']), border="B,R", align="C"); pdf.cell(40, 4, "PARTICULAR", border="L,B,R", align="C", ln=1)

    pdf.set_x(10); pdf.set_font("helvetica", "I", 8)
    pdf.cell(110, 4, "Profesional:", border="L,T,R"); pdf.cell(85, 4, "Identificación", border="L,T,R", align="C", ln=1)

    pdf.set_x(10); pdf.set_font("helvetica", "", 10)
    celda_ajustada(pdf, 110, 6, _prof_rx["nombre"], border="L,B,R")
    pdf.set_font("helvetica", "", 9); pdf.cell(15, 6, "CC" if _prof_rx["documento"] else "", border="L,B", align="C")
    pdf.cell(70, 6, _prof_rx["documento"], border="B,R", align="C", ln=1)

    pdf.set_x(10); pdf.set_font("helvetica", "", 9)
    pdf.cell(20, 6, "", border="L,T"); pdf.cell(25, 6, "OJO", border=1, align="C")
    pdf.cell(30, 6, "ESFERA", border=1, align="C"); pdf.cell(30, 6, "CILINDRO", border=1, align="C")
    pdf.cell(20, 6, "EJE", border=1, align="C"); pdf.cell(30, 6, "DNP", border=1, align="C"); pdf.cell(40, 6, "AV", border=1, align="C", ln=1)
    
    y4 = pdf.get_y(); pdf.set_x(10)
    pdf.cell(20, 12, "LEJOS", border=1, align="C")
    
    pdf.set_xy(30, y4); pdf.cell(25, 6, "DERECHO", border=1, align="C")
    esf_od, cil_od, eje_od = parse_for_grid(historia.get('rx_final_od'))
    pdf.cell(30, 6, esf_od, border=1, align="C"); pdf.cell(30, 6, cil_od, border=1, align="C"); pdf.cell(20, 6, eje_od, border=1, align="C")
    # Las casillas de la cuadrícula son DNP, una por ojo: si lo anotado
    # es la DP binocular, van vacías y el dato sale completo en la línea
    # 'DP TOTAL' de más abajo.
    dp_od, dp_oi = dnp_por_ojo(historia.get('dp'))
    # av_od/av_oi (por ojo) tienen prioridad; av_lejos (compartido) queda
    # como respaldo para llamadas antiguas que no separan por ojo.
    av_od = detalles_rx.get('av_od') or detalles_rx.get('av_lejos', '')
    av_oi = detalles_rx.get('av_oi') or detalles_rx.get('av_lejos', '')
    pdf.cell(30, 6, dp_od, border=1, align="C"); pdf.cell(40, 6, av_od.upper(), border=1, align="C", ln=1)
    
    pdf.set_xy(30, y4+6); pdf.cell(25, 6, "IZQUIERDO", border=1, align="C")
    esf_oi, cil_oi, eje_oi = parse_for_grid(historia.get('rx_final_oi'))
    pdf.cell(30, 6, esf_oi, border=1, align="C"); pdf.cell(30, 6, cil_oi, border=1, align="C"); pdf.cell(20, 6, eje_oi, border=1, align="C")
    pdf.cell(30, 6, dp_oi, border=1, align="C"); pdf.cell(40, 6, av_oi.upper(), border=1, align="C", ln=1)
    
    y5 = pdf.get_y(); pdf.set_x(10)
    pdf.cell(20, 12, "CERCA", border=1, align="C")
    
    pdf.set_xy(30, y5); pdf.cell(25, 6, "DERECHO", border=1, align="C")
    add_str = format_add(historia.get('adicion'))
    cerca_esf = f"{add_str} ADD" if add_str else ""
    av_cerca_od = detalles_rx.get('av_cerca_od') or detalles_rx.get('av_cerca', '')
    av_cerca_oi = detalles_rx.get('av_cerca_oi') or detalles_rx.get('av_cerca', '')
    pdf.cell(30, 6, cerca_esf, border=1, align="C"); pdf.cell(30, 6, "", border=1, align="C")
    pdf.cell(20, 6, "", border=1, align="C"); pdf.cell(30, 6, "", border=1, align="C")
    pdf.cell(40, 6, av_cerca_od.upper() if add_str else "", border=1, align="C", ln=1)
    
    pdf.set_xy(30, y5+6); pdf.cell(25, 6, "IZQUIERDO", border=1, align="C")
    pdf.cell(30, 6, cerca_esf, border=1, align="C"); pdf.cell(30, 6, "", border=1, align="C")
    pdf.cell(20, 6, "", border=1, align="C"); pdf.cell(30, 6, "", border=1, align="C")
    pdf.cell(40, 6, av_cerca_oi.upper() if add_str else "", border=1, align="C", ln=1)

    # DP total calculada (suma OD+OI para lejos, menos 2mm para cerca),
    # además de los valores individuales por ojo de la cuadrícula arriba
    # (que el laboratorio sigue necesitando para centrar cada lente).
    dp_calculada_rx = dp_para_imprimir(historia.get('dp'))
    if dp_calculada_rx:
        pdf.set_x(10); pdf.set_font("helvetica", "B", 9)
        pdf.cell(175, 6, f"DP TOTAL (Cerca/Lejos): {dp_calculada_rx}", border=1, align="C", ln=1)
        pdf.set_font("helvetica", "", 9)

    y6 = pdf.get_y(); pdf.set_x(10)
    pdf.cell(35, 6, "CONTROL:", border=1); celda_ajustada(pdf, 60, 6, detalles_rx.get('prox_control', '').upper(), border=1, lineas=2)
    pdf.cell(25, 6, "VIGENCIA:", border=1); pdf.cell(75, 6, "30 DIAS", border=1, ln=1)
    
    pdf.set_x(10); pdf.cell(35, 6, "TIPO LENTE:", border=1); celda_ajustada(pdf, 60, 6, detalles_rx.get('tipo_lente', '').upper(), border=1)
    pdf.cell(25, 6, "USO:", border=1); celda_ajustada(pdf, 75, 6, detalles_rx.get('uso', '').upper(), border=1, ln=1)
    
    pdf.set_x(10); pdf.cell(35, 6, "FILTRO:", border=1); celda_ajustada(pdf, 60, 6, detalles_rx.get('filtro', '').upper(), border=1)
    pdf.cell(50, 6, "TRATAMIENTO:", border=1); pdf.cell(50, 6, "UN AÑO", border=1, ln=1)
    
    pdf.set_x(10); pdf.set_font("helvetica", "B", 9); pdf.cell(195, 6, "OBSERVACIONES:", border="L,T,R", ln=1)
    pdf.set_font("helvetica", "", 9); pdf.set_x(10)
    # Con borde abajo: sin él, el recuadro de observaciones quedaba abierto.
    pdf.multi_cell(195, 5, historia.get('observaciones', '').upper(), border="L,R,B")
    
    y_firma = pdf.get_y(); pdf.set_xy(120, max(y_firma, y6+35))
    pdf.set_font("helvetica", "", 8); pdf.set_text_color(100, 100, 100)
    celda_ajustada(pdf, 75, 4, _prof_rx["firma"], align="C", ln=1); pdf.set_x(120)
    pdf.cell(75, 4, _prof_rx["titulo"], align="C", ln=1); pdf.set_x(120)
    pdf.cell(75, 4, f"T.P. {_prof_rx['tarjeta']}", align="C", ln=1); pdf.set_text_color(0, 0, 0)
    
    pdf.set_x(10); pdf.cell(195, 1, "", border="T", ln=1)
    pdf.set_font("helvetica", "B", 8); pdf.cell(195, 6, "Nota: NO SE DA GARANTIA POR TRABAJOS EN OTRA OPTICA", ln=1)

def legible_pdf(valor):
    """El texto con solo lo que la letra de los PDF puede escribir: lo que
    no está en Windows-1252 (un emoji, por ejemplo) sale como «?»."""
    return str(valor or "").encode("windows-1252", "replace").decode("windows-1252")


def dibujar_control_calidad(pdf, venta, control, paciente, establecimiento, recibido=None,
                            logo_path="logo.png"):
    """
    El formato de control de calidad de un trabajo, en una hoja. Todo sale
    de lo guardado: la fórmula y el lente de la factura, el laboratorio y
    su orden, el registro sanitario y el lote del control, y quién revisó.
    """
    legible = legible_pdf

    def fila(etiquetas_valores, alto=6):
        pdf.set_x(10)
        for etiqueta, valor, ancho_e, ancho_v in etiquetas_valores:
            pdf.set_font("helvetica", "B", 8); pdf.set_fill_color(242, 242, 242)
            pdf.cell(ancho_e, alto, etiqueta, border=1, fill=True)
            pdf.set_font("helvetica", "", 9)
            celda_ajustada(pdf, ancho_v, alto, legible(valor), border=1)
        pdf.ln(alto)

    def titulo(texto):
        pdf.ln(3); pdf.set_x(10); pdf.set_font("helvetica", "B", 9.5)
        pdf.set_fill_color(225, 225, 225)
        pdf.cell(195, 6, texto, border=1, fill=True, ln=1)

    if os.path.exists(logo_path): pdf.image(logo_path, x=10, y=10, w=42)
    pdf.set_xy(56, 10); pdf.set_font("helvetica", "", 8.5)
    pdf.cell(65, 4.5, "Boomerang Vision MF · NIT. 1022396649-1", ln=1)
    pdf.set_x(56); pdf.cell(65, 4.5, "C.C. UNISUR Local 1114 Soacha", ln=1)
    pdf.set_x(56); pdf.cell(65, 4.5, "Teléfono 6019045922", ln=1)
    if establecimiento.get("codigo_reps"):
        pdf.set_x(56); pdf.cell(65, 4.5, f"Código de habilitación {establecimiento['codigo_reps']}", ln=1)
    pdf.set_xy(122, 11); pdf.set_font("helvetica", "B", 12)
    pdf.multi_cell(83, 5.5, "FORMATO DE CONTROL DE CALIDAD", align="C")
    pdf.set_x(122); pdf.set_font("helvetica", "", 8)
    pdf.multi_cell(83, 4, "Dispositivo médico sobre medida para la salud visual", align="C")
    pdf.set_y(34)

    _fecha_cc = fecha_iso_co(str(control.get("fecha") or ""))
    titulo("1. TRABAJO")
    fila((("Factura N°", formatear_numero_factura_display(venta.get("numero_factura")), 32, 65.5),
          ("Fecha de venta", (dia(venta.get("fecha_venta")) or "") and dia(venta.get("fecha_venta")).strftime("%d/%m/%Y"), 32, 65.5)))
    fila((("Laboratorio", control.get("laboratorio") or venta.get("laboratorio"), 32, 65.5),
          ("Orden del lab.", venta.get("numero_orden_lab"), 32, 65.5)))
    fila((("Registro sanitario", control.get("registro_sanitario") or "SIN ANOTAR", 32, 65.5),
          ("Lote", control.get("lote"), 32, 65.5)))
    fila((("Material", control.get("material") or material_de_descripcion(venta.get("descripcion")) or "",
           32, 163),))
    fila((("Recibido", recibido.strftime("%d/%m/%Y %H:%M") if recibido else "", 32, 65.5),
          ("Entrega acordada", formatear_entrega(venta.get("fecha_entrega")), 32, 65.5)))

    titulo("2. PACIENTE")
    _tipo_cc = (paciente.get("tipo_documento") or tipo_documento_probable(
        paciente.get("documento"), paciente.get("fecha_nacimiento"), now_co().date()))
    fila((("Nombre", str(paciente.get("nombre_completo") or venta.get("titular_nombre") or "").upper(), 32, 98),
          ("Documento", f"{_tipo_cc} {paciente.get('documento') or venta.get('paciente_documento') or ''}", 25, 40)))

    titulo("3. LO QUE SE PIDIÓ")
    pdf.set_x(10); pdf.set_font("helvetica", "B", 8); pdf.set_fill_color(242, 242, 242)
    for encab, ancho in (("OJO", 20), ("ESFERA", 30), ("CILINDRO", 30), ("EJE", 25),
                         ("ADICIÓN", 30), ("DNP", 30), ("ALTURA", 30)):
        pdf.cell(ancho, 6, encab, border=1, align="C", fill=True)
    pdf.ln(6)
    _dnp_od, _dnp_oi = dnp_de(venta.get("dp"))
    _add_cc = format_add(venta.get("adicion"))
    for ojo, rx, dnp in (("OD", venta.get("rx_final_od"), _dnp_od), ("OI", venta.get("rx_final_oi"), _dnp_oi)):
        pdf.set_x(10); pdf.set_font("helvetica", "B", 9); pdf.cell(20, 6, ojo, border=1, align="C")
        pdf.set_font("helvetica", "", 9)
        _n = _rx_a_numeros(rx)
        if _n:
            esf, cil, eje = _n
            pdf.cell(30, 6, "NEUTRO" if esf == 0 else f"{esf:+.2f}", border=1, align="C")
            pdf.cell(30, 6, f"{cil:.2f}" if cil else "", border=1, align="C")
            pdf.cell(25, 6, f"{int(eje)}°" if cil else "", border=1, align="C")
        else:
            celda_ajustada(pdf, 85, 6, legible(format_rx_ui(rx or "")), border=1, align="C")
        pdf.cell(30, 6, _add_cc, border=1, align="C")
        pdf.cell(30, 6, str(dnp or ""), border=1, align="C")
        pdf.cell(30, 6, str(venta.get("altura_focal") or ""), border=1, align="C", ln=1)
    pdf.set_x(10); pdf.set_font("helvetica", "B", 8); pdf.set_fill_color(242, 242, 242)
    pdf.cell(32, 6, "Lensometría", border="L,T,B", fill=True)
    pdf.set_font("helvetica", "", 9)
    celda_ajustada(pdf, 163, 6, legible(lensometria_de(control, formula_solicitada(venta))), border=1, ln=1)
    pdf.set_x(10); pdf.set_font("helvetica", "B", 8); pdf.set_fill_color(242, 242, 242)
    pdf.cell(32, 6, "Lente y montura", border="L,T,B", fill=True)
    pdf.set_font("helvetica", "", 9)
    celda_ajustada(pdf, 163, 6, legible(venta.get("descripcion")).upper(), border=1, ln=1, lineas=2)

    titulo("4. VERIFICACIÓN AL RECIBIR")
    _cumple = control.get("resultado") == CUMPLE
    for punto in PUNTOS_VERIFICADOS:
        pdf.set_x(10); pdf.set_font("helvetica", "", 9)
        pdf.cell(155, 6, punto, border=1)
        pdf.set_font("helvetica", "B", 9)
        # Un guion: ese punto no se marcó como cumplido.
        pdf.cell(40, 6, "CUMPLE" if _cumple else "-", border=1, align="C", ln=1)
    pdf.set_x(10); pdf.set_font("helvetica", "B", 10)
    if not _cumple:
        pdf.set_text_color(180, 0, 0)
    pdf.cell(155, 7, "RESULTADO", border=1)
    pdf.cell(40, 7, str(control.get("resultado") or ""), border=1, align="C", ln=1)
    pdf.set_text_color(0, 0, 0)
    if control.get("motivo"):
        pdf.set_x(10); pdf.set_font("helvetica", "B", 8); pdf.cell(195, 5, "Qué no cumple:", border="L,R", ln=1)
        pdf.set_x(10); pdf.set_font("helvetica", "", 9)
        pdf.multi_cell(195, 5, legible(control["motivo"]).upper(), border="L,R,B")

    pdf.ln(3)
    fila((("Revisó", control.get("verificado_por"), 32, 65.5),
          ("Fecha y hora", _fecha_cc.strftime("%d/%m/%Y %H:%M") if _fecha_cc else "", 32, 65.5)))
    _y_firma = pdf.get_y() + 16
    pdf.line(15, _y_firma, 95, _y_firma); pdf.line(115, _y_firma, 195, _y_firma)
    pdf.set_xy(15, _y_firma + 1); pdf.set_font("helvetica", "", 8)
    pdf.cell(80, 4, "Firma de quien revisó", align="C")
    pdf.set_xy(115, _y_firma + 1)
    _dir_cc = establecimiento.get("director") or "MATEO FELIPE FELICIANO LEÓN"
    _tp_cc = establecimiento.get("tarjeta_profesional") or "1022396649"
    celda_ajustada(pdf, 80, 4, f"Director científico: {_dir_cc}", align="C", ln=1)
    pdf.set_x(115); pdf.cell(80, 4, f"T.P. {_tp_cc}", align="C", ln=1)


def pdf_control_calidad(pares):
    """
    Los formatos de control de calidad de [(venta, control), ...], uno por
    hoja, en un solo PDF. Busca solo al paciente y la fecha en que el
    trabajo volvió del laboratorio.
    """
    est = datos_direccion_cientifica()
    docs = tuple(sorted({str(v.get("paciente_documento") or "") for v, _ in pares if v.get("paciente_documento")}))
    pacientes = {}
    for i in range(0, len(docs), 100):
        for p in consulta("pacientes", (("in", "documento", docs[i:i + 100]),)):
            pacientes[str(p.get("documento"))] = p
    facs = tuple(sorted({str(v.get("numero_factura")) for v, _ in pares}))
    cambios = {}
    if tabla_existe("historial_cambios"):
        for i in range(0, len(facs), 100):
            for c in consulta("historial_cambios",
                              (("eq", "tabla", "ventas_facturacion"), ("eq", "campo", "estado_lab"),
                               ("in", "registro", facs[i:i + 100])),
                              columnas="registro,despues,cuando"):
                cambios.setdefault(str(c.get("registro")), []).append(c)
    pdf = FPDFLegible(orientation="P", unit="mm", format="Letter")
    pdf.set_compression(True)
    for venta, control in pares:
        pdf.add_page()
        recibido = pasos_del_trabajo(cambios.get(str(venta.get("numero_factura")))).get("Recibido en Óptica")
        dibujar_control_calidad(pdf, venta, control,
                                pacientes.get(str(venta.get("paciente_documento") or ""), {}),
                                est, recibido.astimezone(TZ_CO) if recibido else None)
    return bytes(pdf.output())


# El listado: una fila por control, los que quepan en una hoja apaisada.
LISTADO_CC_POR_HOJA = 14
_COLUMNAS_LISTADO_CC = (("FECHA", 17), ("FACTURA", 15), ("PACIENTE", 46), ("FÓRMULA OD", 26),
                        ("FÓRMULA OI", 26), ("ADD", 11), ("LABORATORIO", 24),
                        ("REG. SANITARIO", 31), ("LOTE", 20), ("RESULTADO", 23), ("REVISÓ", 20))


def filas_listado_calidad(controles, ventas_conocidas=None):
    """
    Una fila por control, en orden de fecha, con lo que va en el listado:
    el paciente y la fórmula salen de la factura y de la ficha.
    """
    ventas = dict(ventas_conocidas or {})
    faltan = tuple(sorted({str(c.get("numero_factura")) for c in controles} - set(ventas)))
    for i in range(0, len(faltan), 100):
        for v in consulta("ventas_facturacion", (("in", "numero_factura", faltan[i:i + 100]),)):
            ventas[str(v["numero_factura"])] = v
    docs = tuple(sorted({str(v.get("paciente_documento") or "") for v in ventas.values()} - {""}))
    pacientes = {}
    for i in range(0, len(docs), 100):
        for p in consulta("pacientes", (("in", "documento", docs[i:i + 100]),)):
            pacientes[str(p.get("documento"))] = p
    filas = []
    for c in sorted(controles, key=lambda c: (str(c.get("fecha") or ""), c.get("id") or 0)):
        v = ventas.get(str(c.get("numero_factura"))) or {}
        p = pacientes.get(str(v.get("paciente_documento") or "")) or {}
        doc = str(p.get("documento") or v.get("paciente_documento") or "")
        tipo = p.get("tipo_documento") or tipo_documento_probable(doc, p.get("fecha_nacimiento"), now_co().date())
        fecha = fecha_iso_co(str(c.get("fecha") or ""))
        filas.append((
            fecha.strftime("%d/%m/%Y %H:%M") if fecha else "",
            formatear_numero_factura_display(c.get("numero_factura")),
            str(p.get("nombre_completo") or v.get("titular_nombre") or "").upper(),
            f"{tipo} {doc}".strip() if doc else "",
            format_rx_ui(v.get("rx_final_od") or ""), format_rx_ui(v.get("rx_final_oi") or ""),
            format_add(v.get("adicion")),
            str(c.get("laboratorio") or v.get("laboratorio") or ""),
            str(c.get("registro_sanitario") or ""), str(c.get("lote") or ""),
            str(c.get("resultado") or ""), str(c.get("motivo") or ""),
            str(c.get("verificado_por") or ""),
        ))
    return filas


@st.cache_data(ttl=300, show_spinner=False, max_entries=20)
def pdf_listado_calidad(filas, periodo, establecimiento_json="{}", logo_path="logo.png"):
    """
    El listado de control de calidad: los trabajos revisados en una tabla,
    unos 14 por hoja apaisada, para imprimirlo o archivarlo. Va con su
    caché: se dibuja de nuevo solo si cambia algo.
    """
    est = json.loads(establecimiento_json or "{}")
    pdf = FPDFLegible(orientation="L", unit="mm", format="Letter")
    pdf.set_compression(True)
    pdf.set_auto_page_break(False)
    hojas = max(1, -(-len(filas) // LISTADO_CC_POR_HOJA))
    alto = 10

    def cabecera(n):
        pdf.add_page()
        if os.path.exists(logo_path): pdf.image(logo_path, x=10, y=8, w=40)
        pdf.set_xy(54, 8); pdf.set_font("helvetica", "", 8)
        pdf.cell(70, 4, "Boomerang Vision MF · NIT. 1022396649-1", ln=1)
        pdf.set_x(54); pdf.cell(70, 4, "C.C. UNISUR Local 1114 Soacha", ln=1)
        if est.get("codigo_reps"):
            pdf.set_x(54); pdf.cell(70, 4, f"Código de habilitación {est['codigo_reps']}", ln=1)
        pdf.set_xy(130, 9); pdf.set_font("helvetica", "B", 13)
        pdf.cell(110, 6, "LISTADO DE CONTROL DE CALIDAD", align="C", ln=1)
        pdf.set_x(130); pdf.set_font("helvetica", "", 8.5)
        pdf.cell(110, 4.5, f"Dispositivos médicos sobre medida para la salud visual · {legible_pdf(periodo)}",
                 align="C", ln=1)
        pdf.set_xy(240, 9); pdf.set_font("helvetica", "", 8)
        pdf.cell(29, 5, f"Hoja {n} de {hojas}", align="R")
        pdf.set_xy(10, 27); pdf.set_font("helvetica", "B", 7.5); pdf.set_fill_color(225, 225, 225)
        for nombre, ancho in _COLUMNAS_LISTADO_CC:
            pdf.cell(ancho, 7, nombre, border=1, align="C", fill=True)
        pdf.ln(7)

    def celda_doble(x, y, ancho, arriba, abajo="", negrita=False, color=None):
        pdf.rect(x, y, ancho, alto)
        if color:
            pdf.set_text_color(*color)
        pdf.set_xy(x, y + (0.6 if abajo else 2.5))
        pdf.set_font("helvetica", "B" if negrita else "", 8)
        celda_ajustada(pdf, ancho, 4.5, legible_pdf(arriba), min_tam=5)
        if abajo:
            pdf.set_xy(x, y + 5)
            pdf.set_font("helvetica", "", 6.5)
            celda_ajustada(pdf, ancho, 4.2, legible_pdf(abajo), min_tam=4.5)
        pdf.set_text_color(0, 0, 0)

    for i in range(hojas):
        cabecera(i + 1)
        y = 34
        for f in filas[i * LISTADO_CC_POR_HOJA:(i + 1) * LISTADO_CC_POR_HOJA]:
            (fecha, factura, nombre, documento, od, oi, add, lab, rs, lote,
             resultado, motivo, reviso) = f
            dia_txt, _, hora_txt = fecha.partition(" ")
            valores = ((dia_txt, hora_txt), (factura, ""), (nombre, documento), (od, ""), (oi, ""),
                       (add, ""), (lab, ""), (rs or "SIN ANOTAR", ""), (lote, ""),
                       (resultado, motivo), (reviso, ""))
            x = 10
            for (arriba, abajo), (nombre_col, ancho) in zip(valores, _COLUMNAS_LISTADO_CC):
                es_res = nombre_col == "RESULTADO"
                celda_doble(x, y, ancho, arriba, abajo, negrita=es_res,
                            color=(180, 0, 0) if es_res and resultado != CUMPLE else None)
                x += ancho
            y += alto
        if i == hojas - 1:
            cumplen = sum(1 for f in filas if f[10] == CUMPLE)
            pdf.set_xy(10, y + 2); pdf.set_font("helvetica", "", 8.5)
            pdf.cell(150, 5, f"Total: {len(filas)} control(es) · {cumplen} cumplen · "
                             f"{len(filas) - cumplen} devuelto(s) al laboratorio")
        # La firma del director científico al pie de cada hoja.
        pdf.line(190, 200, 269, 200)
        pdf.set_xy(190, 201); pdf.set_font("helvetica", "", 7.5)
        celda_ajustada(pdf, 79, 4, legible_pdf(
            f"Director científico: {est.get('director') or 'MATEO FELIPE FELICIANO LEÓN'}"), align="C", ln=1)
        pdf.set_x(190); pdf.cell(79, 4, f"T.P. {est.get('tarjeta_profesional') or '1022396649'}", align="C")
    return bytes(pdf.output())


FORMATO_CC_POR_HOJA = 15
# Los anchos (px) de las columnas del formato en pantalla.
ANCHOS_FORMATO_CC = (("Fecha ingreso", 100), ("Fecha de salida", 110), ("Factura", 75),
                     ("Fórmula solicitada", 285), ("Laboratorio", 115), ("Registro sanitario", 180),
                     ("Lote", 110), ("Lensometría", 285), ("Material", 125), ("Aprobado", 90))
# Las columnas del formato de la óptica (Dirección Científica › Control de
# calidad), con su ancho en mm: 259 en una hoja carta apaisada.
_COLUMNAS_FORMATO_CC = (("FECHA\nINGRESO", 20), ("FECHA DE\nSALIDA", 20), ("FACTURA", 16),
                        ("FÓRMULA\nSOLICITADA", 42), ("LABORATORIO", 27),
                        ("REGISTRO\nSANITARIO", 30), ("LOTE", 22), ("LENSOMETRÍA", 42),
                        ("MATERIAL", 22), ("APROBADO", 18))


def filas_formato_pdf(filas):
    """Las filas de fila_formato() como van al PDF (una tupla por trabajo)."""
    return tuple((f["Fecha ingreso"], f["Fecha de salida"], f["Factura"], f["Fórmula solicitada"],
                  f["Laboratorio"], f["Registro sanitario"], f["Lote"], f["Lensometría"],
                  f["Material"], f["Resultado"]) for f in filas)


@st.cache_data(ttl=300, show_spinner=False, max_entries=20)
def pdf_formato_calidad(filas, periodo, establecimiento_json="{}", logo_path="logo.png"):
    """
    El formato de control de calidad del mes: un trabajo por renglón, con
    las columnas de la óptica, 15 por hoja apaisada. La fórmula y la
    lensometría van en dos renglones: OD arriba; OI y la adición abajo.
    """
    est = json.loads(establecimiento_json or "{}")
    pdf = FPDFLegible(orientation="L", unit="mm", format="Letter")
    pdf.set_compression(True)
    pdf.set_auto_page_break(False)
    hojas = max(1, -(-len(filas) // FORMATO_CC_POR_HOJA))
    alto = 10

    def celda(x, y, ancho, alto_c, lineas, negrita=False, tam=7.5, fondo=False, color=None):
        if fondo:
            pdf.set_fill_color(225, 225, 225)
        pdf.rect(x, y, ancho, alto_c, style="DF" if fondo else "D")
        lineas = [l for l in lineas if l] or [""]
        if color:
            pdf.set_text_color(*color)
        pdf.set_font("helvetica", "B" if negrita else "", tam)
        y0 = y + (alto_c - 4 * len(lineas)) / 2
        for k, linea in enumerate(lineas):
            pdf.set_xy(x, y0 + 4 * k)
            celda_ajustada(pdf, ancho, 4, legible_pdf(linea), align="C", min_tam=4.5)
        pdf.set_text_color(0, 0, 0)

    def en_dos(formula):
        partes = [p for p in str(formula or "").split(" / ") if p]
        return [partes[0], " · ".join(partes[1:])] if partes else [""]

    for i in range(hojas):
        pdf.add_page()
        if os.path.exists(logo_path): pdf.image(logo_path, x=10, y=8, w=40)
        pdf.set_xy(54, 8); pdf.set_font("helvetica", "", 8)
        pdf.cell(70, 4, "Boomerang Vision MF · NIT. 1022396649-1", ln=1)
        pdf.set_x(54); pdf.cell(70, 4, "C.C. UNISUR Local 1114 Soacha", ln=1)
        if est.get("codigo_reps"):
            pdf.set_x(54); pdf.cell(70, 4, f"Código de habilitación {est['codigo_reps']}", ln=1)
        pdf.set_xy(130, 9); pdf.set_font("helvetica", "B", 13)
        pdf.cell(110, 6, "FORMATO DE CONTROL DE CALIDAD", align="C", ln=1)
        pdf.set_x(130); pdf.set_font("helvetica", "", 8.5)
        pdf.cell(110, 4.5, f"Dispositivos médicos sobre medida para la salud visual · {legible_pdf(periodo)}",
                 align="C", ln=1)
        pdf.set_xy(240, 9); pdf.set_font("helvetica", "", 8)
        pdf.cell(29, 5, f"Hoja {i + 1} de {hojas}", align="R")
        x = 10
        for nombre, ancho in _COLUMNAS_FORMATO_CC:
            celda(x, 26, ancho, 9, nombre.split("\n"), negrita=True, tam=7, fondo=True)
            x += ancho
        y = 35
        for f in filas[i * FORMATO_CC_POR_HOJA:(i + 1) * FORMATO_CC_POR_HOJA]:
            (ingreso, salida, factura, formula, lab, rs, lote, lenso, material, aprobado) = f
            valores = ([ingreso], [salida], [factura], en_dos(formula), [lab], [rs], [lote],
                       en_dos(lenso), [material], [aprobado])
            x = 10
            for lineas, (nombre, ancho) in zip(valores, _COLUMNAS_FORMATO_CC):
                es_apr = nombre == "APROBADO"
                celda(x, y, ancho, alto, lineas, negrita=es_apr,
                      color=(180, 0, 0) if es_apr and aprobado == "NO" else None)
                x += ancho
            y += alto
        if i == hojas - 1:
            aprobados = sum(1 for f in filas if f[9] == "SÍ")
            pdf.set_xy(10, y + 2); pdf.set_font("helvetica", "", 8.5)
            pdf.cell(170, 5, f"Total: {len(filas)} trabajo(s) · {aprobados} aprobado(s) · "
                             f"{len(filas) - aprobados} sin aprobar")
        pdf.line(190, 200, 269, 200)
        pdf.set_xy(190, 201); pdf.set_font("helvetica", "", 7.5)
        celda_ajustada(pdf, 79, 4, legible_pdf(
            f"Director científico: {est.get('director') or 'MATEO FELIPE FELICIANO LEÓN'}"), align="C", ln=1)
        pdf.set_x(190); pdf.cell(79, 4, f"T.P. {est.get('tarjeta_profesional') or '1022396649'}", align="C")
    return bytes(pdf.output())


class FPDFLegible(FPDF):
    """
    El PDF de todos los papeles de la app: factura, orden del laboratorio,
    receta, control de calidad.

    La letra de los PDF (helvetica) solo trae los caracteres de una tabla;
    con la que usa fpdf por defecto (latin-1), un texto con una raya «—»
    reventaba el PDF entero. Las 1.025 facturas que vienen del cuaderno
    viejo la tienen en la descripción: ninguna se podía reimprimir. Con
    Windows-1252, que es la tabla de esas letras, la raya, las comillas
    “ ” ’ del teléfono, los «…» y el «€» se escriben como son; y lo que ni
    así se puede (un emoji) sale como «?» en vez de dejar sin papel.
    """
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.core_fonts_encoding = "windows-1252"

    def normalize_text(self, text):
        try:
            return super().normalize_text(text)
        except FPDFUnicodeEncodingException:
            return super().normalize_text(legible_pdf(text))


def get_sidebar_logo_html():
    # Solo usamos logo.png
    b64_logo = get_image_base64("logo.png")
    if b64_logo:
        return f'<div style="text-align: center;"><img src="data:image/png;base64,{b64_logo}" width="85%" style="margin-bottom: 20px;"></div>'
    else:
        return "<h3 style='text-align: center;'>Boomerang Visión</h3>"

# =====================================================================
# 6. CALLBACKS DE INTERFAZ
# =====================================================================
def force_negative_cyl(key):
    """
    El cilindro en optometría siempre se expresa en notación negativa
    -- si el operador digita un valor positivo por error de tecleo (o
    porque está acostumbrado a la notación positiva de otro sistema),
    se corrige automáticamente al signo negativo. Genérica por key para
    poder usarse en los distintos campos de cilindro del sistema
    (Consultorio, Nueva Venta, Editar Historia, Editar Factura), que
    tienen nombres de key distintos y a veces dinámicos.
    """
    if st.session_state.get(key, 0) > 0:
        st.session_state[key] = -abs(st.session_state[key])


def wrap_eje(key):
    """
    El eje del cilindro es un ángulo circular: 0° y 180° son el mismo
    eje físico, así que el rango útil real es 0-175° en pasos de 5°.
    Streamlit deshabilita el botón "-" nativo cuando el valor está en
    min_value -- para que ese botón permita "dar la vuelta" de 0 a 175
    (en vez de quedar inutilizable en el extremo), el widget se
    configura con un margen de un paso fuera del rango real
    (min=-5, max=180) y este callback corrige el valor "envolviéndolo"
    al otro extremo apenas se sale del rango 0-175.
    """
    v = st.session_state.get(key, 0)
    if v < 0:
        st.session_state[key] = 175
    elif v > 175:
        st.session_state[key] = 0



def on_subtotal_change(): st.session_state.subtotal_input = formatear_campo_money(st.session_state.subtotal_input)
def on_abono_change(): st.session_state.abono_input = formatear_campo_money(st.session_state.abono_input)
def on_monto_rec_change(): st.session_state.monto_rec_input = formatear_campo_money(st.session_state.monto_rec_input)
def on_concepto_gasto():
    """
    Si lo escrito coincide con un concepto conocido, rellena su
    categoría. La categoría queda editable: esto ahorra un clic en lo
    que se repite, no decide por nadie.
    """
    cat = CAT_POR_CONCEPTO.get(str(st.session_state.get("desc_gasto_input") or "").strip().upper())
    if cat:
        st.session_state.categoria_gasto_input = cat


def on_monto_gasto_change(): st.session_state.monto_gasto_input = formatear_campo_money(st.session_state.monto_gasto_input)
def on_p_compra_change(): st.session_state.p_compra_input = formatear_campo_money(st.session_state.p_compra_input)
def on_p_venta_change(): st.session_state.p_venta_input = formatear_campo_money(st.session_state.p_venta_input)
def on_p_compra_m_change(): st.session_state.p_compra_m = formatear_campo_money(st.session_state.p_compra_m)
def on_p_venta_m_change(): st.session_state.p_venta_m = formatear_campo_money(st.session_state.p_venta_m)

def on_descuento_change():
    raw = st.session_state.descuento_input
    tipo = st.session_state.tipo_descuento_widget
    digits = clean_numeric_string(raw)
    if not digits: st.session_state.descuento_input = ""; return
    st.session_state.descuento_input = f"{digits}%" if tipo == "Porcentaje (%)" else format_currency_co(digits)

def on_tipo_descuento_change():
    raw = st.session_state.descuento_input
    digits = clean_numeric_string(raw)
    if not digits: st.session_state.descuento_input = ""; return
    st.session_state.descuento_input = f"{digits}%" if st.session_state.tipo_descuento_widget == "Porcentaje (%)" else format_currency_co(digits)

def on_altura_focal_change():
    st.session_state.altura_focal_input = normalizar_altura_focal(st.session_state.altura_focal_input)

for k in ["subtotal_input", "abono_input", "descuento_input", "altura_focal_input", "monto_rec_input", "monto_gasto_input", "p_compra_input", "p_venta_input", "p_compra_m", "p_venta_m"]:
    if k not in st.session_state: st.session_state[k] = ""
if "last_fac_search" not in st.session_state: st.session_state.last_fac_search = ""

if "trigger_clear_doc" in st.session_state and st.session_state.trigger_clear_doc:
    for k in ["doc_input", "nom_input", "cel_input", "dir_input", "ocu_input", "edad_input", "mot_input", "ctrl_input", "dp_od_input", "dp_oi_input", "obs_input"]: st.session_state[k] = ""
    for k in ["esf_od", "cil_od", "eje_od", "esf_oi", "cil_oi", "eje_oi", "add_input"]: st.session_state[k] = 0.0 if "eje" not in k else 0
    st.session_state.fecha_nac_input = None
    # Lo de la fase 33: identificación, agudeza visual y diagnóstico.
    for k in ["tipo_doc_input", "sexo_input", "est_civil_input"]: st.session_state[k] = None
    # El municipio viene puesto en el de la óptica (Soacha): ahí vive la mayoría.
    st.session_state.muni_input = MUNICIPIO_DE_LA_OPTICA
    for k in ["av_sc_od_input", "av_sc_oi_input", "av_cc_od_input", "av_cc_oi_input",
              "av_vp_od_input", "av_vp_oi_input"]: st.session_state[k] = ""
    st.session_state.dx_sel = []
    st.session_state.dx_tocado = False
    st.session_state.valor_cons_input = 0
    # Por seguridad: el habeas data NUNCA debe quedar "encendido" para el
    # siguiente paciente sin su confirmación verbal real.
    st.session_state.habeas_check = False
    # El aviso de "esto es la graduación anterior" se va con los campos:
    # si se queda, el siguiente paciente ve el aviso sobre unos campos en
    # cero, que es exactamente lo contrario de lo que dice.
    st.session_state.formula_anterior_cargada = None
    st.session_state.trigger_clear_doc = False

if "trigger_clear_factura" in st.session_state and st.session_state.trigger_clear_factura:
    for k in ["subtotal_input", "abono_input", "descuento_input", "altura_focal_input"]: st.session_state[k] = ""
    for k in ["esf_od_ext", "cil_od_ext", "esf_oi_ext", "cil_oi_ext", "add_ext"]: st.session_state[k] = 0.0
    for k in ["eje_od_ext", "eje_oi_ext"]: st.session_state[k] = 0
    for k in ["dp_od_ext", "dp_oi_ext"]: st.session_state[k] = ""
    # La AV vuelve a su valor por defecto, no a vacío: si volviera vacía,
    # la siguiente factura saldría sin agudeza y nadie lo notaría.
    for k in ["av_od_ext", "av_oi_ext"]: st.session_state[k] = AV_LEJOS_DEFECTO
    for k in ["av_cerca_od_ext", "av_cerca_oi_ext"]: st.session_state[k] = AV_CERCA_DEFECTO
    # La montura elegida de la vitrina: sin esto, la siguiente factura
    # arranca con la montura de la anterior ya seleccionada.
    st.session_state.montura_vitrina_sel = None
    st.session_state.trigger_clear_factura = False

# Los campos de AV usan 'key' y no 'value', así que Streamlit ignora
# cualquier valor inicial que se les pase: la única forma de prellenarlos
# es sembrar el session_state antes de crear el widget.
for _k, _v in (("av_od_ext", AV_LEJOS_DEFECTO), ("av_oi_ext", AV_LEJOS_DEFECTO),
               ("av_cerca_od_ext", AV_CERCA_DEFECTO),
               ("av_cerca_oi_ext", AV_CERCA_DEFECTO),
               # El eje se sembraba solo al limpiar el formulario DESPUÉS de
               # una venta o de una historia, así que en la primera del día
               # el widget arrancaba en su min_value (-5) y, si había
               # cilindro, la fórmula salía como "x -5°" -- un eje que no
               # existe, y así se iba a la receta y a la orden de
               # laboratorio. El -5 es el margen que necesita wrap_eje para
               # poder dar la vuelta de 0 a 175; nunca es un valor válido.
               ("eje_od_ext", 0), ("eje_oi_ext", 0),
               ("eje_od", 0), ("eje_oi", 0)):
    st.session_state.setdefault(_k, _v)

if "trigger_clear_recaudo" in st.session_state and st.session_state.trigger_clear_recaudo:
    st.session_state.monto_rec_input = ""
    st.session_state.last_fac_search = ""
    st.session_state.fac_search_input = ""
    st.session_state.trigger_clear_recaudo = False

if "trigger_clear_gastos" in st.session_state and st.session_state.trigger_clear_gastos:
    st.session_state.desc_gasto_input = None
    st.session_state.monto_gasto_input = ""
    st.session_state.metodo_gasto_input = "EFECTIVO"
    # El atajo y la categoría vuelven a su estado neutro: si se quedaran
    # con lo del gasto anterior, el siguiente heredaría una categoría que
    # nadie eligió, que es el problema que esto viene a resolver.
    st.session_state.categoria_gasto_input = CATEGORIA_SIN_ELEGIR
    # Sin esto la confirmación quedaría marcada para el gasto siguiente,
    # que es justo lo que la haría inútil.
    st.session_state.confirmar_gasto_alto = False
    st.session_state.trigger_clear_gastos = False

if "trigger_clear_venta_busqueda" in st.session_state and st.session_state.trigger_clear_venta_busqueda:
    st.session_state.search_opt = ""
    st.session_state.trigger_clear_venta_busqueda = False

if "trigger_clear_anular" in st.session_state and st.session_state.trigger_clear_anular:
    st.session_state.input_anular = ""
    st.session_state.trigger_clear_anular = False

# Los campos del ajuste llevan el código del producto en la key, porque cada
# producto tiene su propia ficha abierta desde el catálogo. Por eso la
# bandera no es True/False sino el código que hay que limpiar.
#
# Se les asigna su valor por defecto, no se borran: borrar la key no
# devuelve el widget a su valor inicial mientras el widget sigue en
# pantalla. Comprobado en el navegador -- tras guardar, Python leía "Sumar
# 1" mientras la pantalla seguía enseñando "Restar 2 / Rotura o daño", que
# es justo la clase de desajuste que hace que alguien pulse dos veces.
_cod_limpiar_ajuste = st.session_state.get("trigger_clear_ajuste")
if _cod_limpiar_ajuste:
    st.session_state[f"ajuste_accion_{_cod_limpiar_ajuste}"] = "Sumar (+)"
    st.session_state[f"ajuste_cant_{_cod_limpiar_ajuste}"] = 1
    st.session_state[f"ajuste_motivo_{_cod_limpiar_ajuste}"] = MOTIVO_SIN_ELEGIR
    st.session_state[f"conf_ajuste_{_cod_limpiar_ajuste}"] = False
    st.session_state.trigger_clear_ajuste = None

if "trigger_clear_laboratorio" in st.session_state and st.session_state.trigger_clear_laboratorio:
    st.session_state.nuevo_lab_input = ""
    st.session_state.trigger_clear_laboratorio = False

if "trigger_clear_montura" in st.session_state and st.session_state.trigger_clear_montura:
    for k in ["p_compra_m", "p_venta_m", "m_modelo", "m_talla"]:
        if k in st.session_state: st.session_state[k] = ""
    # Marca y proveedor son desplegables: se vacían con None, no con "".
    for k in ["m_marca", "m_prov"]:
        if k in st.session_state: st.session_state[k] = None
    for i in range(st.session_state.get("ultima_cant_monturas", 1)):
        for k in [f"ref_{i}", f"col_{i}"]:
            if k in st.session_state: st.session_state[k] = ""
    st.session_state.m_cant = 1
    st.session_state.trigger_clear_montura = False

if "trigger_clear_producto" in st.session_state and st.session_state.trigger_clear_producto:
    for k in ["inv_codigo", "inv_desc", "p_compra_input", "p_venta_input"]:
        st.session_state[k] = ""
    for k in ["inv_marca", "inv_prov"]:
        st.session_state[k] = None
    st.session_state.trigger_clear_producto = False

if "trigger_clear_paciente_rapido" in st.session_state and st.session_state.trigger_clear_paciente_rapido:
    for k in ["q_nom_nuevo", "q_cel_nuevo", "q_dir_nuevo"]:
        if k in st.session_state: st.session_state[k] = ""
    st.session_state.q_nac_nuevo = None
    st.session_state.trigger_clear_paciente_rapido = False

if "trigger_clear_editar" in st.session_state and st.session_state.trigger_clear_editar:
    st.session_state.trigger_clear_editar = False

if "trigger_clear_venta_menor" in st.session_state and st.session_state.trigger_clear_venta_menor:
    st.session_state.metodo_menor_sel = "EFECTIVO"
    st.session_state.recargo_pct_menor_input = 0.0
    # El form se vacía solo con clear_on_submit; el selector vive fuera de
    # él, así que se quedaría con el producto de la venta anterior.
    st.session_state.venta_menor_prod_sel = None
    # El form ya no se vacía solo (clear_on_submit): antes de guardar hay
    # un paso de confirmación, y «Corregir» tiene que volver con lo escrito.
    # Se vacía aquí, después de guardar de verdad.
    st.session_state.desc_menor_input = ""
    st.session_state.cantidad_menor_input = 1
    st.session_state.valor_menor_input = 0
    st.session_state.pop("venta_menor_pendiente", None)
    st.session_state.trigger_clear_venta_menor = False

if "global_toast" in st.session_state:
    # Tres segundos: lo justo para leerlo sin que estorbe (el «short» de
    # Streamlit son cuatro).
    st.toast(st.session_state.global_toast, icon=st.session_state.get("global_toast_icon", "✅"),
             duration=3)
    del st.session_state.global_toast
    if "global_toast_icon" in st.session_state: del st.session_state.global_toast_icon

# Los fallos que antes se tragaba un `except: pass` se muestran aquí, y
# se quedan hasta que alguien los lea y pulse "Entendido". A diferencia
# de un toast, esto sobrevive a los st.rerun(): si un guardado no se
# hizo, enterarse no puede depender de estar mirando la pantalla en el
# segundo justo.
if st.session_state.get("fallos_recientes"):
    _fallos = st.session_state.fallos_recientes
    with st.container(border=True):
        st.error(f"⚠️ {'Algo no se pudo guardar' if len(_fallos) == 1 else f'{len(_fallos)} cosas no se pudieron guardar'}. "
                 "Lo demás sí quedó guardado.")
        for _f in _fallos:
            st.markdown(f"- **{_f['hora']}** — {_f['que']}")
            st.caption(f"   {_f['detalle']}")
        st.caption("Si vuelve a pasar, pásame este detalle: queda también "
                   "en los registros del servidor.")
        if st.button("Entendido, quitar el aviso", key="btn_limpiar_fallos"):
            st.session_state.fallos_recientes = []
            st.rerun()

# =====================================================================
# 7. BARRA LATERAL (SECCIONADA Y CONDICIONAL)
# =====================================================================
user_rol = st.session_state.user_info["rol"]
user_id = st.session_state.user_info["id"]

# Quién entra en Consultorio, que tiene las historias clínicas: ser admin
# no basta, la ficha del usuario tiene que decirlo (⚙️ Configuración →
# Usuarios).
_entra_consultorio = bool(st.session_state.user_info.get("consultorio"))
clinica_mods = ["👨‍⚕️ Consultorio"] if (user_rol == "admin" and _entra_consultorio) or user_rol == "doctor_limitado" else []
# Las pestañas de Facturación a las que «Buscar Factura» lleva por código.
TAB_NUEVA_VENTA, TAB_BUSCAR = "🛒 Nueva Venta", "🔍 Buscar Factura"
TAB_RECAUDO, TAB_ANULAR = "💵 Recaudar Saldo", "🚫 Anular"
TAB_EDITAR, TAB_REIMPRIMIR = "✏️ Editar Reciente", "🖨️ Reimprimir"
comercial_mods = ["🛍️ Óptica y Facturación", "💵 Caja"] if user_rol in ["admin", "asesor_limitado"] else []
# El orden sigue el trabajo: primero lo que está en el laboratorio, luego
# lo que hay que pagarle por ello, y al final el inventario.
operaciones_mods = ["🔬 Control de Trabajos"] if user_rol in ["admin", "asesor_limitado"] else []
# Registrar facturas de laboratorio y pagarlas es mover dinero del negocio:
# solo administradores.
if user_rol == "admin":
    operaciones_mods.append("🧾 Pagos a Laboratorios")
if user_rol in ["admin", "asesor_limitado"]:
    operaciones_mods.append("📦 Inventario")
# ⚙️ Configuración junta lo que se toca poco y estaba repartido en
# tres módulos: laboratorios, plantillas de WhatsApp y el respaldo.
admin_mods = ["📈 Analítica y Estadísticas", "📅 CRM y Fidelización", "⚕️ Dirección Científica",
              "⚙️ Configuración"] if user_rol == "admin" else []
# La dirección científica la ven también los doctores: es lo clínico de
# la óptica (historias, diagnósticos, trazabilidad de los lentes).
if user_rol == "doctor_limitado":
    admin_mods = ["⚕️ Dirección Científica"]

all_mods = clinica_mods + comercial_mods + operaciones_mods + admin_mods
if "current_module" not in st.session_state or st.session_state.current_module not in all_mods:
    st.session_state.current_module = all_mods[0] if all_mods else ""


def _limpiar_busquedas_historial():
    """
    Limpia lo que no debe quedarse pegado al cambiar de módulo.

    Antes esto borraba las búsquedas de las pestañas 'Historial' de
    Consultorio y Facturación, que ya no existen: ese buscador vive
    ahora en el panel flotante.

    La búsqueda DEL PANEL no se borra, a propósito. El panel es el
    mismo en toda la aplicación, y lo normal es consultar a alguien en
    el consultorio y seguir mirándolo mientras se le factura. Borrarlo
    al cambiar de pantalla obligaría a buscarlo otra vez, que es justo
    lo que el panel vino a quitar. Se cierra con su ✕ cuando estorbe.
    """
    # Lo mismo con el aviso de la graduación anterior: solo tiene sentido
    # junto a los campos que describe.
    st.session_state.formula_anterior_cargada = None
    # Si se estaba revisando una pendiente y se sale sin guardar, se
    # descarta ese estado -- si no, el aviso "Datos de X cargados"
    # quedaría pegado en la próxima visita a Consultorio.
    st.session_state.revisando_pendiente = None
    # Mismo problema con las selecciones de "editar algo": si quedaban
    # pegadas tras salir sin guardar, el aviso de "cambios sin guardar"
    # se disparaba de nuevo en la SIGUIENTE visita, aunque todo estuviera
    # vacío -- porque hay_cambios_sin_guardar() las detecta como
    # "hay algo en curso" sin distinguir si es una sesión nueva.
    st.session_state.editar_factura_sel = None
    st.session_state.editar_historia_sel = None
    st.session_state.expander_pendientes_abierto = False


def hay_cambios_sin_guardar():
    """
    Heurística de "¿hay algo escrito sin guardar en el módulo actual?"
    para el aviso de confirmación al salir. Revisa los campos MÁS
    representativos de cada módulo (no cada campo posible) -- suficiente
    para detectar el caso real que importa: alguien escribió información
    de un paciente/producto/venta y todavía no le dio clic a Guardar.
    """
    m = st.session_state.get("current_module", "")
    ss = st.session_state

    def _txt(k):
        return bool(str(ss.get(k) or "").strip())

    if m == "👨‍⚕️ Consultorio":
        campos_texto = ["doc_input", "nom_input", "cel_input", "dir_input",
                         "ocu_input", "mot_input", "obs_input"]
        campos_rx = ["esf_od", "cil_od", "esf_oi", "cil_oi", "add_input"]
        if any(_txt(k) for k in campos_texto):
            return True
        if any(float(ss.get(k) or 0) != 0.0 for k in campos_rx):
            return True
        # Hay una historia clínica seleccionada para editar (formulario abierto)
        if ss.get("editar_historia_sel") is not None:
            return True
        # Hay una pendiente de revisión en curso (datos ya cargados en Admisión)
        if ss.get("revisando_pendiente"):
            return True
        return False

    if m == "🛍️ Óptica y Facturación":
        # El grupo de "Nueva Venta" solo cuenta si la búsqueda de
        # paciente sigue activa (el asistente realmente está visible en
        # pantalla) -- si search_opt está vacío, cualquier valor que
        # quedara en subtotal_input/abono_input es de una búsqueda
        # anterior ya cerrada, no un cambio real pendiente ahora mismo.
        # desc_producto_input se excluye del chequeo por completo: ese
        # campo siempre trae un texto sugerido por defecto en cuanto se
        # encuentra un paciente, así que su sola presencia no dice nada
        # sobre si la persona escribió algo intencionalmente.
        if _txt("search_opt") and (_txt("subtotal_input") or _txt("abono_input")):
            return True
        if _txt("desc_menor_input"):
            return True
        # Mismo problema que desc_producto_input: monto_rec_input se
        # auto-rellena con el saldo pendiente en cuanto se busca una
        # factura en Recaudar Saldo. Si luego se borra la búsqueda sin
        # guardar, el valor autorellenado queda pegado en session_state
        # aunque el campo visible (fac_search_input) ya esté vacío.
        if _txt("fac_search_input") and _txt("monto_rec_input"):
            return True
        # Hay una factura/venta menor seleccionada para editar
        if ss.get("editar_factura_sel") is not None:
            return True
        return False

    if m == "📦 Inventario":
        campos = ["inv_codigo", "inv_marca", "inv_desc", "m_marca", "m_modelo", "ref_0"]
        if any(_txt(k) for k in campos):
            return True
        # Abrir un producto desde el catálogo ya no cuenta como "cambio
        # sin guardar": es una selección en una tabla, no algo escrito.
        return False

    return False


def _limpiar_campos_modulo_actual():
    """
    Limpia los campos "sucios" del módulo que se está abandonando al
    confirmar "Salir sin guardar" -- sin esto, un valor a medio escribir
    quedaba pegado en session_state, y la próxima vez que se visitara
    ese módulo, el aviso de "cambios sin guardar" saltaba de nuevo con
    la pantalla visualmente en blanco (el valor viejo seguía ahí, solo
    invisible porque el campo que lo mostraba ya no estaba en pantalla).
    """
    m = st.session_state.get("current_module", "")
    ss = st.session_state
    if m == "👨‍⚕️ Consultorio":
        for k in ["doc_input", "nom_input", "cel_input", "dir_input", "ocu_input", "mot_input", "obs_input"]:
            ss[k] = ""
        for k in ["esf_od", "cil_od", "esf_oi", "cil_oi", "add_input"]:
            ss[k] = 0.0
        ss["editar_historia_sel"] = None
    elif m == "🛍️ Óptica y Facturación":
        for k in ["subtotal_input", "abono_input", "desc_menor_input", "monto_rec_input"]:
            ss[k] = ""
        ss["editar_factura_sel"] = None
    elif m == "📦 Inventario":
        for k in ["inv_codigo", "inv_marca", "inv_desc", "m_marca"]:
            ss[k] = ""


@st.dialog("⚠️ Cambios sin guardar")
def _confirmar_salida_sin_guardar():
    # El destino se lee de session_state (no como parámetro de función):
    # el ciclo de vida interno de st.dialog no garantiza que un closure
    # de Python se preserve de forma confiable entre los reruns que
    # ocurren mientras el modal permanece abierto.
    st.warning("Hay información escrita en esta pantalla que todavía no se ha guardado. "
               "Si sales ahora, se perderá.")
    c1, c2 = st.columns(2)
    if c1.button("🚪 Salir sin guardar", use_container_width=True):
        destino = st.session_state.get("modulo_destino_pendiente")
        _limpiar_campos_modulo_actual()
        _limpiar_busquedas_historial()
        st.session_state.current_module = destino
        st.session_state.modulo_destino_pendiente = None
        st.rerun()
    if c2.button("✏️ Seguir editando", type="primary", use_container_width=True):
        st.session_state.modulo_destino_pendiente = None
        st.rerun()


def _cambiar_modulo(nuevo_modulo):
    if nuevo_modulo != st.session_state.current_module:
        if hay_cambios_sin_guardar():
            st.session_state.modulo_destino_pendiente = nuevo_modulo
            _confirmar_salida_sin_guardar()
            return
        _limpiar_busquedas_historial()
    st.session_state.current_module = nuevo_modulo
    st.rerun()


with st.sidebar:
    st.markdown(get_sidebar_logo_html(), unsafe_allow_html=True)
    st.caption(f"👤 Sesión activa: **{st.session_state.user_info['nombre']}**")
    if st.button("🚪 Cerrar Sesión", use_container_width=True):
        st.session_state.user_info = None
        if "auth_token" in st.query_params: del st.query_params["auth_token"]
        st.rerun()
        
    st.markdown("---")
    
    if clinica_mods:
        st.markdown("### 🏥 Área Clínica")
        for m in clinica_mods:
            if st.button(m, use_container_width=True, type="primary" if st.session_state.current_module == m else "secondary"):
                _cambiar_modulo(m)
                
    if comercial_mods:
        st.markdown("### 🏬 Área Comercial")
        for m in comercial_mods:
            if st.button(m, use_container_width=True, type="primary" if st.session_state.current_module == m else "secondary"):
                _cambiar_modulo(m)
                
    if operaciones_mods:
        st.markdown("### ⚙️ Operaciones")
        for m in operaciones_mods:
            if st.button(m, use_container_width=True, type="primary" if st.session_state.current_module == m else "secondary"):
                _cambiar_modulo(m)
                
    if admin_mods:
        st.markdown("### 📈 Administración")
        for m in admin_mods:
            if st.button(m, use_container_width=True, type="primary" if st.session_state.current_module == m else "secondary"):
                _cambiar_modulo(m)
                
    st.markdown("---")
    # Alerta de stock crítico (productos en 0)
    if user_rol in ["admin", "asesor_limitado"]:
        try:
            # Por la caché de 60 s: esta consulta corría entera en CADA
            # interacción con la app, estuvieras en el módulo que
            # estuvieras. Una alerta de stock no necesita ser del segundo.
            inv_sidebar = query_cached("inventario") or []
            # Excluir Monturas del alerta de stock (rotan constantemente)
            inv_no_montura = [p for p in inv_sidebar if str(p.get("categoria", "")).lower() != "montura"]
            sin_stock  = [p for p in inv_no_montura if cantidad_inv(p.get("cantidad")) == 0]
            bajo_stock = [p for p in inv_no_montura if 0 < cantidad_inv(p.get("cantidad")) <= 2]
            if sin_stock:
                st.error(f"🚨 **{len(sin_stock)}{pl(len(sin_stock), ' producto(s)')} sin stock**")
                with st.expander("Ver productos sin stock"):
                    for p in sin_stock:
                        st.caption(f"• {p.get('marca','').upper()} — Ref. {p.get('codigo','')}")
            if bajo_stock:
                st.warning(f"⚠️ **{len(bajo_stock)}{pl(len(bajo_stock), ' producto(s)')} con stock bajo (≤2)**")
                with st.expander("Ver stock bajo"):
                    for p in bajo_stock:
                        cant = cantidad_inv(p.get("cantidad"))
                        st.caption(f"• {p.get('marca','').upper()} — Ref. {p.get('codigo','')} ({cant} ud.)")
        except Exception:
            pass
    st.caption("🚀 Boomerang Visión - V1.0")

# =====================================================================
# CONSULTA FLOTANTE DEL HISTORIAL
# =====================================================================
# Atendiendo a alguien, con la historia clínica a medio escribir, hace
# falta mirar sus fórmulas anteriores. Hasta ahora eso obligaba a irse
# a la pestaña Historial y volver, y los campos a medio llenar se
# quedaban por el camino.
#
# Este panel va fijo en una esquina, por encima de todo, y se abre y se
# cierra sin moverse de donde se esté.
#
# Lo que hace que no se pierda nada escrito es @st.fragment: lo de
# dentro se vuelve a dibujar SOLO a sí mismo. Buscar aquí no reejecuta
# el formulario de la izquierda, así que no hay ni siquiera ocasión de
# que un campo se limpie.
#
# El CSS cuelga de .st-key-<key>, que es el único enganche estable que
# da Streamlit: todo lo demás son clases internas que cambian de
# nombre entre versiones.
CSS_PANEL_FLOTANTE = """
<style>
  /* El contenedor que ENVUELVE al panel. El panel flota (position:
     fixed), así que este queda vacío en la página; pero la regla general
     de tarjetas le pone borde a todo stVerticalBlock que cuelga de un
     stLayoutWrapper, y se veía como una raya gris al final de todas las
     pantallas. Se le quita el borde, el relleno y la sombra solo a él:
     el que tiene como hijo directo el panel. */
  [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > .st-key-bv_flotante_cerrado),
  [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > .st-key-bv_flotante_abierto) {
      border: none !important;
      padding: 0 !important;
      box-shadow: none !important;
  }
  /* El estado va en la CLAVE del contenedor, no en una clase que
     ponga JavaScript después.

     Antes la clase 'bv-abierto' la añadía un <script> que corre cuando
     Streamlit ya ha dibujado el panel. En ese hueco el contenedor ya
     tenía dentro el panel ABIERTO -- título, columnas y buscador --
     pero todavía casaba con la regla de cerrado (width:auto, sin
     recuadro), así que el contenido se desplegaba a lo ancho de la
     pantalla y un instante después saltaba a su sitio. Se veía como un
     parpadeo: una barra horizontal y luego la tarjeta.

     Con la clave no hay hueco: el navegador recibe el elemento ya con
     .st-key-bv_flotante_abierto o .st-key-bv_flotante_cerrado puesta, y
     lo pinta bien a la primera.

     El selector lleva el data-testid delante a propósito. La regla
     general de más arriba usa DOS atributos, así que pesa más que una
     clase sola: con la clase a secas, el !important de abajo perdía
     igual y la tarjeta salía con el borde gris de serie en vez del
     rojo. Se vio midiendo el color en el navegador, no leyendo el
     CSS. */
  [data-testid="stVerticalBlock"].st-key-bv_flotante_abierto,
  [data-testid="stVerticalBlock"].st-key-bv_flotante_cerrado {
      position: fixed !important;
      /* Arriba de los iconos propios de Streamlit Cloud, que viven
         pegados a esta misma esquina y tapaban el botón de abrir.
         Se sube el panel en vez de ponerle más z-index: taparlos a
         ellos dejaría sin acceso al menú de la app. */
      right: 18px; bottom: 86px;
      z-index: 9990;
      width: 430px; max-width: calc(100vw - 36px);
      background: #ffffff;
      /* Los !important no son adorno: hay una regla general más arriba
         que le pinta borde gris y radio 10 a TODO contenedor vertical,
         y lleva !important. Sin repetirlo aquí, esta tarjeta salía con
         el borde gris de serie en vez del rojo de la casa. */
      border: 1px solid #e57373 !important;
      border-radius: 12px !important;
      box-shadow: 0 8px 28px rgba(0,0,0,.20);
      /* Sin relleno arriba: ese hueco es de la cabecera, que va
         pegada. Si lo deja el panel, al bajar se ve una rendija de
         contenido pasando por encima del titulo. */
      padding: 0 14px 10px 14px !important;
  }
  /* Lo que se desplaza es el CUERPO, no el panel entero. Con el panel
     entero desplazandose, el titulo y la ✕ se iban hacia arriba y, con
     una historia larga, para cerrar habia que volver a subir del todo.
     Se probo dejar la cabecera pegada con position:sticky y no sirve:
     Streamlit envuelve cada elemento en su propio div, asi que la
     cabecera no tiene recorrido donde pegarse y se va igual. Acotando
     el cuerpo, la cabecera se queda donde esta sin depender de nada. */
  /* El techo deja libre la barra de arriba de Streamlit. Es fija, mide
     60 px y va con z-index 999990, muy por encima del panel: con el
     techo anterior el panel llegaba hasta los 34 px y su borde de
     arriba quedaba por debajo de esa barra, cortado. Subirle el
     z-index al panel no sirve -- taparia el menu de la propia app --,
     igual que con los iconos de la esquina de abajo: se esquiva la
     barra, no se pisa.
     Las cuentas: 86 px de hueco abajo + 68 px de aire arriba (los 60
     de la barra y 8 de respiro) = 154. */
  .st-key-bv_flotante_abierto {
      max-height: calc(100vh - 154px); overflow: hidden;
  }
  /* Con la clase a secas, el recuadro gris de la regla general ganaba
     igual: usa dos atributos y pesa mas. Hay que igualarle el peso. */
  [data-testid="stVerticalBlock"].st-key-bv_flotante_cabecera {
      border: none !important;
      padding: 8px 0 6px 0 !important;
      margin: 0 !important;
      /* Una linea fina que separa la cabecera de lo que pasa por
         debajo; sin ella el texto parece meterse en el titulo. */
      box-shadow: 0 1px 0 #f1dede;
  }
  [data-testid="stVerticalBlock"].st-key-bv_flotante_cuerpo {
      max-height: calc(100vh - 249px);
      overflow-y: auto; overflow-x: hidden;
      border: none !important;
      border-radius: 0 !important;
      padding: 0 !important;
  }
  /* Cerrado no es una barra: es solo la pastilla del botón, del ancho
     de su texto. Antes ocupaba los 430px enteros y en rojo, y aunque
     se veía, pesaba demasiado en una pantalla donde lo que importa es
     la historia clínica de detrás. El recuadro desaparece y queda el
     botón solo: blanco, con el borde y la letra en el rojo de la casa,
     y la sombra que lo despega de la página. */
  /* El data-testid delante NO es adorno: la regla base de arriba usa
     dos atributos, asi que pesa mas que una clase sola y le ganaba a
     todo esto. El boton cerrado salia con el recuadro blanco de 430px
     detras en vez de ser solo la pastilla. Antes no pasaba porque el
     selector llevaba un :not(), que ya sumaba ese peso. */
  [data-testid="stVerticalBlock"].st-key-bv_flotante_cerrado {
      width: auto;
      background: transparent; box-shadow: none;
      /* Cerrado no debe haber ningún recuadro: solo la pastilla. El
         borde gris y el relleno de abajo venían de esa misma regla
         general, y se veían como un marco de más alrededor del botón. */
      border: none !important;
      padding: 0 !important;
  }
  .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button {
      background: #ffffff;
      border: 1px solid #f0c3c3;
      border-radius: 999px;
      padding: 7px 18px;
      box-shadow: 0 4px 14px rgba(0,0,0,.16);
      transition: border-color .15s ease, box-shadow .15s ease;
  }
  /* Streamlit mete la etiqueta en su propio <p>: el color va ahí, no en
     el botón. Ponerlo solo en el botón dejaba la letra del color por
     defecto. */
  .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button p,
  .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button div {
      color: #D50000 !important; font-weight: 600;
  }
  .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button:hover {
      border-color: #D50000; box-shadow: 0 6px 18px rgba(213,0,0,.22);
  }
  /* Abierto, la ✕ se va a la derecha y se queda cuadrada. En pantalla
     ancha cae en su columna; en el teléfono, donde las columnas se
     apilan, sin esto quedaría pegada a la izquierda debajo del título. */
  .st-key-bv_flotante_abierto .st-key-bv_flotante_toggle,
  .st-key-bv_flotante_abierto .st-key-bv_flotante_toggle .stButton {
      display: flex; justify-content: flex-end; width: 100%;
  }
  .st-key-bv_flotante_abierto .st-key-bv_flotante_toggle button {
      width: 46px; min-width: 46px;
  }
  .st-key-bv_flotante_abierto [data-testid="stDataFrame"],
  .st-key-bv_flotante_cerrado [data-testid="stDataFrame"] { font-size: 12px; }
  @media (max-width: 760px) {
      /* Abierto sí se pega a los dos lados: en un teléfono la tarjeta
         necesita todo el ancho para que la tabla de fórmulas se lea. */
      [data-testid="stVerticalBlock"].st-key-bv_flotante_abierto {
          right: 8px; left: 8px; width: auto; bottom: 76px;
      }
      /* Cerrado NO. Antes esta regla le ponía left y right a la vez
         también cerrado, y la pastilla se estiraba a 354 de los 390 px
         del teléfono: volvía a ser la barra de lado a lado que se quitó
         en el ordenador. Ancho automático y pegada a la derecha.
         Y el peso del selector tiene que igualar al de la regla de
         arriba, o no se aplica ninguna de las dos. */
      [data-testid="stVerticalBlock"].st-key-bv_flotante_cerrado {
          right: 8px; left: auto; width: auto; bottom: 76px;
      }
  }
    /* Cerrado es solo la lupa en un círculo, en el teléfono Y en el
       ordenador (antes solo en el teléfono; en el ordenador la pastilla
       con la palabra tapaba la mitad de botones y gráficas). La
       pastilla con la palabra tapaba a veces la mitad de un botón de
       la pantalla de detrás. 44 px es lo mínimo cómodo para el dedo.
       La palabra no se borra, se hace de tamaño 0: el botón sigue
       llamándose «🔎 Historial» para quien usa lector de pantalla. */
    .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button {
        width: 44px; min-width: 44px; height: 44px; min-height: 44px;
        padding: 0; border-radius: 50%;
        display: flex; align-items: center; justify-content: center;
    }
    .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button p {
        font-size: 0 !important; line-height: 0;
    }
    .st-key-bv_flotante_cerrado .st-key-bv_flotante_toggle button p::before {
        content: "🔎"; font-size: 18px; line-height: 1;
    }
  /* Aire al final de cada pantalla: lo último que hay en ella puede
     subirse por encima de la lupa en vez de quedar debajo. */
  [data-testid="stMainBlockContainer"] {
      padding-bottom: 140px !important;
  }
</style>
"""


@st.fragment
def panel_historial_flotante():
    """La consulta del historial, flotando, sin tocar lo que se esté
    escribiendo. Ver la nota de arriba."""
    abierto = st.session_state.get("bv_flotante_abierto", False)
    # La clave lleva el estado: así el navegador recibe el panel ya con
    # la clase que le toca y no hay parpadeo. Las claves de los widgets
    # de dentro no cambian, así que no se pierde nada de lo escrito.
    with st.container(key="bv_flotante_abierto" if abierto
                      else "bv_flotante_cerrado"):
        # Cerrado es solo la pastilla: ni título ni columnas, que es lo
        # que lo hacía ancho. El título aparece al abrirlo, donde sí
        # hace falta saber qué es ese recuadro.
        # Nada de use_container_width: en el teléfono las dos columnas
        # se apilan, y con el ancho del contenedor la ✕ salía como una
        # caja enorme de lado a lado con una equis diminuta en medio.
        ayuda = ("Mira fórmulas, historias y trabajos de otro paciente "
                 "sin perder lo que llevas escrito")
        if abierto:
            # En su propio contenedor para poder dejarla pegada arriba:
            # con una historia larga, la ✕ se iba con el scroll y había
            # que subir del todo para cerrar.
            with st.container(key="bv_flotante_cabecera"):
                c1, c2 = st.columns([5, 1], vertical_alignment="center")
                c1.markdown("**🔎 Consultar historial**")
                cambiar = c2.button("✕", key="bv_flotante_toggle",
                                    help="Cerrar el historial")
        else:
            cambiar = st.button("🔎 Historial", key="bv_flotante_toggle",
                                help=ayuda)
        if cambiar:
            st.session_state.bv_flotante_abierto = not abierto
            st.rerun(scope="fragment")
        if abierto:
            # El cuerpo en su propio contenedor: es ESTO lo que se
            # desplaza, para que la cabecera con la ✕ no se vaya.
            with st.container(key="bv_flotante_cuerpo"):
                st.caption("Lo que busques aquí no toca lo que tengas a medio "
                           "escribir en la pantalla de atrás.")
                mostrar_buscador_historial("flotante", ambito="fragment")


modulo = st.session_state.current_module

# =====================================================================
# 8. MÓDULOS DE LA APLICACIÓN (solo se modifica la parte de Refracción)
# =====================================================================

# ------------------------------------------
# MÓDULO 1: CONSULTORIO (Pestañas Limpias)
# ------------------------------------------
if modulo == "👨‍⚕️ Consultorio":
    try:
        # Con caché (se leía en cada clic del Consultorio); guardar una
        # historia la refresca.
        pendientes_revisar = consulta(
            "historias_clinicas", (("eq", "pendiente_revisar", True),),
            columnas="paciente_documento,nombre_legado,celular_legado,fecha,motivo_consulta",
            orden=("fecha", True))
    except Exception:
        pendientes_revisar = []

    n_pendientes = len(pendientes_revisar)
    badge = ""
    if n_pendientes > 0:
        badge = (f'<span style="background:#fff3e0; color:#a84300; padding:5px 14px; '
                 f'border-radius:20px; font-weight:700; font-size:0.85em;">'
                 f'⚠️ {n_pendientes}{pl(n_pendientes, " pendiente(s)")} por revisar</span>')
    styled_header("Recepción y Clínica", "👨‍⚕️", badge)

    if n_pendientes > 0:
        with st.expander(f"⚠️ {n_pendientes}{pl(n_pendientes, ' historia(s) clínica(s) pendiente(s)')} por revisar",
                          expanded=st.session_state.get("expander_pendientes_abierto", False)):
            st.caption("Visitas recientes migradas del histórico que no traían fórmula registrada. "
                       "Al hacer clic en 'Revisar' se cargan los datos conocidos del paciente en la "
                       "pestaña de Admisión -- solo falta completar la fórmula y guardar; la pendiente "
                       "se marca como resuelta automáticamente.")
            for i, pend in enumerate(pendientes_revisar):
                with st.container(border=True):
                    pc1, pc2 = st.columns([4, 1])
                    nombre_p = pend.get("nombre_legado") or "(sin nombre)"
                    doc_p = pend.get("paciente_documento") or "sin documento"
                    fecha_p = (pend.get("fecha") or "")[:10]
                    pc1.markdown(f"**{nombre_p}** · Doc: `{doc_p}` · {fecha_p}")
                    pc1.caption(pend.get("motivo_consulta") or "Sin motivo registrado")
                    if pc2.button("📋 Revisar", key=f"revisar_pend_{i}", use_container_width=True):
                        # Se guarda la identidad de la pendiente ORIGINAL (no
                        # solo el documento) porque muchas de estas no traen
                        # documento vinculado -- sin esto, no habría forma de
                        # encontrar y cerrar la fila correcta después de
                        # guardar la historia nueva con un documento recién
                        # asignado.
                        st.session_state.revisando_pendiente = {
                            "documento": pend.get("paciente_documento") or "",
                            "nombre_legado": pend.get("nombre_legado") or "",
                            "fecha": pend.get("fecha"),
                        }
                        st.session_state.doc_input = pend.get("paciente_documento") or ""
                        st.session_state.nom_input = pend.get("nombre_legado") or ""
                        st.session_state.cel_input = pend.get("celular_legado") or ""
                        # Por el mismo camino que al teclear el documento:
                        # si la pendiente trae documento, su graduación
                        # anterior se deja puesta.
                        sembrar_formula_anterior(pend.get("paciente_documento") or "")
                        # Se contrae el desplegable automáticamente: sin esto,
                        # había que bajar manualmente con scroll hasta el
                        # formulario de Admisión, pasando por toda la lista
                        # de pendientes que ya no hace falta seguir viendo.
                        st.session_state.expander_pendientes_abierto = False
                        st.rerun()

        if st.session_state.get("revisando_pendiente"):
            rp = st.session_state.revisando_pendiente
            st.info(f"📋 Datos de **{rp.get('nombre_legado') or rp.get('documento')}** cargados -- "
                    f"ve a la pestaña **'📋 1. Admisión Paciente'** para completar y guardar la "
                    f"fórmula. Se marcará como revisada automáticamente al guardar.")

    # El historial ya no es una pestaña: vive en el panel flotante,
    # que hace exactamente lo mismo (la misma función) pero sin
    # obligar a salir de la consulta a medio llenar.
    # Los tres pasos de la consulta van seguidos, y desde Streamlit 1.5x
    # se puede abrir una pestaña desde el código (key + on_change): un
    # botón al final de cada paso lleva al siguiente, y al guardar la
    # historia se vuelve a Admisión para el próximo paciente. Todas las
    # pestañas se siguen dibujando siempre: lo escrito en cada paso no
    # se pierde al pasar al otro.
    # Lo de la fase 33 (identificación, agudeza visual, diagnóstico y
    # quién atendió) se pide solo cuando la base ya tiene las columnas.
    _hay_f33_pac = columna_existe("pacientes", "sexo")
    _hay_f33_hc = columna_existe("historias_clinicas", "diagnostico")
    _hay_muni = columna_existe("pacientes", "cod_municipio_residencia")
    TAB_ADM, TAB_REF = "📋 1. Admisión Paciente", "👁️ 2. Refracción (Rx)"
    TAB_CIERRE = "📝 3. Diagnóstico y Cierre"
    if st.session_state.pop("consultorio_a_admision", False):
        st.session_state.tabs_consultorio = TAB_ADM

    def _ir_al_paso(etiqueta):
        st.session_state.tabs_consultorio = etiqueta

    tab_adm, tab_ref, tab_cierre, tab_editar_hist = st.tabs(
        [TAB_ADM, TAB_REF, TAB_CIERRE, "✏️ Editar Historia"],
        key="tabs_consultorio", on_change="rerun")
    
    with tab_adm:
        # Alineadas por abajo: el botón queda a la altura del campo sin los
        # st.write("") de relleno, que en el teléfono dejaban un hueco.
        col_doc_search, col_doc_btn = st.columns([3, 1], vertical_alignment="bottom")
        with col_doc_search: doc_autofill = st.text_input("🔍 Cargar paciente existente (Cédula):").upper()
        with col_doc_btn:
            if st.button("Buscar", use_container_width=True) and doc_autofill:
                res_exist = SimpleNamespace(data=leer(
                    "la ficha del paciente", consulta, "pacientes", (("eq", "documento", doc_autofill),)))
                if res_exist.data:
                    p = res_exist.data[0]
                    st.session_state.doc_input = p.get("documento", ""); st.session_state.nom_input = p.get("nombre_completo", "")
                    st.session_state.cel_input = p.get("celular", ""); st.session_state.dir_input = p.get("direccion", "")
                    st.session_state.ocu_input = p.get("ocupacion", ""); st.session_state.edad_input = p.get("edad", "")
                    # Sin esto el campo se quedaba en la fecha por defecto y
                    # al guardar le borraba al paciente su fecha real.
                    _fn_p = str(p.get("fecha_nacimiento") or "")[:10]
                    try:
                        st.session_state.fecha_nac_input = (
                            datetime.strptime(_fn_p, "%Y-%m-%d").date() if _fn_p else None)
                    except ValueError:
                        st.session_state.fecha_nac_input = None
                    # Solo un valor de la lista: otro haría reventar el desplegable.
                    st.session_state.tipo_doc_input = (
                        p.get("tipo_documento") if p.get("tipo_documento") in TIPOS_DOCUMENTO else None)
                    st.session_state.sexo_input = p.get("sexo") if p.get("sexo") in SEXOS else None
                    st.session_state.est_civil_input = (
                        p.get("estado_civil") if p.get("estado_civil") in ESTADOS_CIVILES else None)
                    st.session_state.muni_input = p.get("cod_municipio_residencia") or MUNICIPIO_DE_LA_OPTICA
                    st.toast("Paciente cargado.", icon="✅", duration=3)
                    st.session_state.doc_autofill_preview = None
                    # Y la graduación de la vez pasada, que es por donde
                    # empieza un control. Antes esto no se cargaba ni para
                    # un paciente con diez historias.
                    sembrar_formula_anterior(doc_autofill)
                else:
                    # No está como paciente activo: buscamos en historial
                    # unificado (historias_clinicas y ventas_facturacion,
                    # que ya incluyen los registros migrados del histórico)
                    # por si hay algo que valga la pena mostrar antes de
                    # asumir que es un paciente totalmente nuevo.
                    try:
                        hc_prev = supabase.table("historias_clinicas").select("*") \
                            .eq("paciente_documento", doc_autofill).order("fecha", desc=True).execute().data
                        vf_prev = supabase.table("ventas_facturacion").select("*") \
                            .eq("paciente_documento", doc_autofill).order("fecha_venta", desc=True).execute().data
                    except Exception:
                        hc_prev, vf_prev = [], []

                    if hc_prev or vf_prev:
                        nombre_prev = ""
                        cel_prev = ""
                        if hc_prev and hc_prev[0].get("nombre_legado"):
                            nombre_prev = hc_prev[0]["nombre_legado"]
                            cel_prev = hc_prev[0].get("celular_legado", "")
                        elif vf_prev and vf_prev[0].get("titular_nombre"):
                            nombre_prev = vf_prev[0]["titular_nombre"]
                            cel_prev = vf_prev[0].get("titular_tel", "")
                        if nombre_prev:
                            st.session_state.nom_input = nombre_prev
                        if cel_prev:
                            st.session_state.cel_input = cel_prev
                        st.session_state.doc_input = doc_autofill
                        st.session_state.doc_autofill_preview = {
                            "n_historias": len(hc_prev), "n_ventas": len(vf_prev),
                        }
                        sembrar_formula_anterior(doc_autofill)
                        st.info(f"📜 No está registrado como paciente activo, pero encontramos "
                                f"{len(hc_prev)}{pl(len(hc_prev), ' historia(s)')} y {len(vf_prev)}{pl(len(vf_prev), ' venta(s)')} en el histórico. "
                                f"Nombre y celular sugeridos abajo — verifícalos y completa el registro.")
                    else:
                        st.session_state.doc_autofill_preview = None
                        # Último intento antes de darlo por nuevo: el
                        # registro antiguo. Hay documentos que no tienen
                        # historia ni venta a su nombre y sí un trabajo
                        # anotado en el cuaderno.
                        _fa = sembrar_formula_anterior(doc_autofill)
                        if _fa:
                            st.session_state.doc_input = doc_autofill
                            st.info("📜 No está registrado y no tiene historias ni ventas, "
                                    "pero en el registro antiguo hay un trabajo con su "
                                    "graduación: se cargó en la pestaña de Refracción.")
                        else:
                            st.warning("No encontrado, ni activo ni en el histórico.")

        with st.container(border=True):
            # Una fila de columnas por renglón, no tres columnas con varios
            # campos cada una: en el teléfono Streamlit apila columna por
            # columna, y la ficha salía Documento, Dirección, Edad, Nombre...
            col1, col2, col3 = st.columns(3)
            documento = col1.text_input("Documento *", key="doc_input")
            nombre = col2.text_input("Nombre Completo *", key="nom_input")
            celular = col3.text_input("Celular *", key="cel_input")
            avisar_homonimos(nombre, documento)
            col1, col2, col3 = st.columns(3)
            direccion = col1.text_input("Dirección", key="dir_input")
            ocupacion = col2.text_input("Ocupación", key="ocu_input")
            fecha_nacimiento = col3.date_input(
                "Fecha Nacimiento", value=None,
                min_value=datetime(1900, 1, 1),
                max_value=now_co().replace(tzinfo=None),
                format="DD/MM/YYYY", key="fecha_nac_input")

            # Con la fecha puesta, la edad es un dato que se deduce, no uno
            # que se teclea: se calcula y se deja de solo lectura, para que
            # no se queden las dos cosas diciendo cosas distintas. Sin
            # fecha, se puede escribir a mano como antes.
            col1, _, _ = st.columns(3)
            if fecha_nacimiento:
                _hoy_ed = now_co().replace(tzinfo=None).date()
                edad = str(_hoy_ed.year - fecha_nacimiento.year
                           - ((_hoy_ed.month, _hoy_ed.day)
                              < (fecha_nacimiento.month, fecha_nacimiento.day)))
                # El valor se siembra en session_state ANTES de dibujar el
                # campo. Con 'key' puesto, Streamlit ignora 'value' a partir
                # del primer render: al cargar un paciente de 1970 la edad se
                # quedaba congelada en la del paciente anterior.
                st.session_state["edad_calculada"] = edad
                col1.text_input("Edad", disabled=True, key="edad_calculada")
                col1.caption("Se calcula sola con la fecha de nacimiento.")
            else:
                edad = col1.text_input("Edad", key="edad_input")
                col1.caption("Pon la fecha de nacimiento y la edad se calcula sola.")

            # Lo que piden la historia clínica (Res. 1995 de 1999) y los
            # RIPS. El tipo de documento, si no se elige, se deduce: cédula,
            # tarjeta de identidad o registro civil según la edad.
            tipo_documento = sexo = estado_civil = None
            if _hay_f33_pac:
                col1, col2, col3 = st.columns(3)
                _tipo_prob = tipo_documento_probable(documento, fecha_nacimiento, now_co().date())
                tipo_documento = col1.selectbox(
                    "Tipo de documento", list(TIPOS_DOCUMENTO), index=None, key="tipo_doc_input",
                    format_func=lambda c: f"{c} · {TIPOS_DOCUMENTO[c]}",
                    placeholder=f"{_tipo_prob} · {TIPOS_DOCUMENTO[_tipo_prob]} (deducido)")
                sexo = col2.selectbox("Sexo", list(SEXOS), index=None, format_func=SEXOS.get,
                                      key="sexo_input", placeholder="Elegir")
                estado_civil = col3.selectbox("Estado civil", ESTADOS_CIVILES, index=None,
                                              key="est_civil_input", placeholder="Elegir")
            # El municipio donde vive, con su código DANE: lo pide el RIPS.
            # Viene puesto en Soacha, donde queda la óptica y vive la
            # mayoría; si vive en otro, se cambia.
            municipio = None
            if _hay_muni:
                st.session_state.setdefault("muni_input", MUNICIPIO_DE_LA_OPTICA)
                col1, _, _ = st.columns(3)
                _muni_txt = col1.selectbox(
                    "Municipio donde vive", list(MUNICIPIOS), key="muni_input",
                    format_func=nombre_municipio, accept_new_options=True,
                    placeholder="Elegir o escribir el código DANE")
                municipio = codigo_municipio(_muni_txt)
                if _muni_txt and not municipio:
                    col1.caption("⚠️ Elige el municipio de la lista (se puede buscar escribiendo).")

        col_mot, col_ctrl = st.columns([2, 1])
        motivo = col_mot.text_input("Motivo de Consulta", key="mot_input")
        ultimo_control = col_ctrl.text_input("Último Control", key="ctrl_input")

        st.button("Siguiente: 👁️ Refracción →", key="consultorio_ir_ref",
                  use_container_width=True, on_click=_ir_al_paso, args=(TAB_REF,))

    with tab_ref:
        # Lo que hay en los campos puede ser la graduación de la vez
        # pasada, no una medida de hoy. Sin decirlo se puede guardar tal
        # cual creyendo que es la nueva, así que se dice con la fecha.
        _fa_aviso = st.session_state.get("formula_anterior_cargada")
        if _fa_aviso:
            _de = _fa_aviso.get("de_donde") or "el historial"
            _cuando = _fa_aviso.get("fecha")
            st.warning(
                f"👁️ Los campos traen la **graduación anterior** "
                f"({_de}{', ' + _cuando if _cuando else ''}), no una medida de hoy. "
                f"Ajústala con lo que midas.")
            _ileg = [o for o, k in (("OD", "od_ilegible"), ("OI", "oi_ilegible"))
                     if _fa_aviso.get(k)]
            if _ileg:
                # Un cero sembrado significaría "neutro". Si no se pudo
                # leer, el campo se dejó quieto y hay que avisarlo: es la
                # diferencia entre "no tiene graduación" y "no se sabe".
                st.caption(f"⚠️ De {' y '.join(_ileg)} no se pudo leer la fórmula "
                           f"anotada: ese ojo quedó sin cargar, míralo en el historial.")
        with st.container(border=True):
            st.markdown("**Ojo Derecho (OD)**")
            # Sin columna espaciadora antes de la D.P.: en el teléfono las
            # columnas se apilan y la vacía dejaba un hueco entre Eje y D.P.
            c1, c2, c3, c4 = st.columns(4)
            esfera_od = c1.number_input("Esfera OD", step=0.25, format="%.2f", key="esf_od")
            cilindro_od = c2.number_input("Cilindro OD", step=0.25, format="%.2f", key="cil_od", on_change=force_negative_cyl, args=("cil_od",))
            # Eje OD: paso 5, rango 0-175
            eje_od = c3.number_input("Eje OD", min_value=-5, max_value=180, step=5, key="eje_od", on_change=wrap_eje, args=("eje_od",))
            dp_od = c4.text_input("D.P. OD (mm)", key="dp_od_input", placeholder="DNP, p. ej. 31")

            st.markdown("**Ojo Izquierdo (OI)**")
            c5, c6, c7, c8 = st.columns(4)
            esfera_oi = c5.number_input("Esfera OI", step=0.25, format="%.2f", key="esf_oi")
            cilindro_oi = c6.number_input("Cilindro OI", step=0.25, format="%.2f", key="cil_oi", on_change=force_negative_cyl, args=("cil_oi",))
            # Eje OI: paso 5, rango 0-175
            eje_oi = c7.number_input("Eje OI", min_value=-5, max_value=180, step=5, key="eje_oi", on_change=wrap_eje, args=("eje_oi",))
            dp_oi = c8.text_input("D.P. OI (mm)", key="dp_oi_input", placeholder="DNP, p. ej. 31")
            
            # Adición del mismo ancho que la Esfera, justo debajo de ella.
            col_add1, _, _, _ = st.columns(4)
            with col_add1:
                adicion = st.number_input("Adición", min_value=0.00, step=0.25, format="%.2f", key="add_input")
            # La DP se anota como DNP, la de cada ojo. Una de 65 en un solo
            # ojo es la de los dos juntos, y así llega mal al laboratorio.
            for _ojo_dp, _v_dp in (("OD", dp_od), ("OI", dp_oi)):
                _prob_dp = problema_dnp(_v_dp)
                if _prob_dp:
                    st.caption(f"⚠️ D.P. {_ojo_dp}: {_prob_dp}")

        # La agudeza visual es el examen que la historia debe registrar:
        # sin ella, la fórmula queda sin el dato que la justifica. Va
        # vacía, no con 20/20: un valor puesto de antemano parecería medido.
        av_sc_od = av_sc_oi = av_cc_od = av_cc_oi = av_vp_od = av_vp_oi = ""
        if _hay_f33_hc:
            with st.container(border=True, key="agudeza_visual"):
                st.markdown("**Agudeza visual**")
                a1, a2, a3 = st.columns(3)
                av_sc_od = a1.text_input("AV sin corrección OD", key="av_sc_od_input",
                                         placeholder="De lejos, p. ej. 20/80").strip().upper()
                av_cc_od = a2.text_input("AV con corrección OD", key="av_cc_od_input",
                                         placeholder="Con la fórmula, p. ej. 20/20").strip().upper()
                av_vp_od = a3.text_input("AV de cerca OD", key="av_vp_od_input",
                                         placeholder="P. ej. 0.50M").strip().upper()
                a4, a5, a6 = st.columns(3)
                av_sc_oi = a4.text_input("AV sin corrección OI", key="av_sc_oi_input",
                                         placeholder="De lejos, p. ej. 20/80").strip().upper()
                av_cc_oi = a5.text_input("AV con corrección OI", key="av_cc_oi_input",
                                         placeholder="Con la fórmula, p. ej. 20/20").strip().upper()
                av_vp_oi = a6.text_input("AV de cerca OI", key="av_vp_oi_input",
                                         placeholder="P. ej. 0.50M").strip().upper()

        st.button("Siguiente: 📝 Diagnóstico y Cierre →", key="consultorio_ir_cierre",
                  use_container_width=True, on_click=_ir_al_paso, args=(TAB_CIERRE,))

    with tab_cierre:
        # El diagnóstico se propone solo con la fórmula de la pestaña
        # anterior y se sigue actualizando mientras no se toque; tocarlo
        # (quitar o añadir uno) lo deja como lo dejó el optómetra.
        dx_final = []
        if _hay_f33_hc:
            _dx_auto = diagnosticos_desde_rx(
                build_rx_string(esfera_od, cilindro_od, eje_od),
                build_rx_string(esfera_oi, cilindro_oi, eje_oi),
                f"{adicion:+.2f}" if adicion > 0 else "")
            if not st.session_state.get("dx_tocado") and st.session_state.get("dx_sel") != _dx_auto:
                st.session_state.dx_sel = _dx_auto

            def _marcar_dx_tocado():
                st.session_state.dx_tocado = True

            dx_final = st.multiselect(
                "Diagnóstico (CIE-10)", list(TODOS_LOS_DIAGNOSTICOS), key="dx_sel",
                format_func=lambda c: f"{c} · {TODOS_LOS_DIAGNOSTICOS[c]}",
                on_change=_marcar_dx_tocado, placeholder="Elige el diagnóstico")
            st.caption("Cambiado a mano." if st.session_state.get("dx_tocado") else
                       "Propuesto según la fórmula: cámbialo si encontraste otra cosa. "
                       "El primero es el principal.")
            st.caption(f"🩺 Atiende: **{st.session_state.user_info['nombre']}** "
                       f"(queda en la historia).")
        # Lo que pagó por la consulta: lo pide el RIPS. Casi siempre 0
        # (es gratis si compra las gafas); si no las compra y la paga, se
        # anota aquí, y si no, se puede corregir en el RIPS del mes.
        valor_consulta = 0
        if _hay_f33_hc and columna_existe("historias_clinicas", "valor_consulta"):
            vc1, _ = st.columns([1, 2])
            valor_consulta = int(vc1.number_input(
                "Valor que pagó por la consulta", min_value=0, step=5000, key="valor_cons_input",
                help="0 si es gratis porque compra las gafas.") or 0)
        obs = st.text_area("Observaciones Clínicas", height=100, key="obs_input")

        # Lentes de contacto. Va plegado porque se usa en pocos pacientes,
        # pero con el titulo a la vista para que se sepa que esta. Es solo
        # para consulta interna: no sale impreso en ningun documento.
        _hay_lc = columna_existe("historias_clinicas", "lc_marca")
        lc = {}
        if _hay_lc:
            with st.expander("👁️ Rx de lentes de contacto (opcional)"):
                st.caption("Solo para consultarlo después. No se imprime en la "
                           "receta ni en la factura.")
                # Con caché: esto corría en cada clic de la consulta (el
                # expander se dibuja aunque esté cerrado).
                _marcas_lc = opciones_de(
                    consulta("historias_clinicas", (("neq", "lc_marca", ""),),
                             columnas="lc_marca", todas=True), "lc_marca")

                def _fmt_cil_lc(v):
                    return "Esférico (sin cilindro)" if not v else f"{v:.2f}"

                lc1, lc2, lc3 = st.columns(3)
                lc["lc_esfera_od"] = lc1.number_input(
                    "Esfera OD", step=0.25, format="%.2f", key="lc_esf_od")
                lc["lc_cilindro_od"] = lc2.selectbox(
                    "Cilindro OD", CILINDROS_LC, format_func=_fmt_cil_lc, key="lc_cil_od")
                lc["lc_eje_od"] = lc3.number_input(
                    "Eje OD", min_value=0, max_value=180, step=10, key="lc_eje_od")

                lc4, lc5, lc6 = st.columns(3)
                lc["lc_esfera_oi"] = lc4.number_input(
                    "Esfera OI", step=0.25, format="%.2f", key="lc_esf_oi")
                lc["lc_cilindro_oi"] = lc5.selectbox(
                    "Cilindro OI", CILINDROS_LC, format_func=_fmt_cil_lc, key="lc_cil_oi")
                lc["lc_eje_oi"] = lc6.number_input(
                    "Eje OI", min_value=0, max_value=180, step=10, key="lc_eje_oi")

                lc["lc_marca"] = str(st.selectbox(
                    "Marca", _marcas_lc, index=None, accept_new_options=True,
                    key="lc_marca_sel",
                    placeholder="Elige o escribe la marca") or "").strip().upper()
                st.caption("El eje solo cuenta si hay cilindro. Sin cilindro, la "
                           "lente es esférica.")
        
        st.markdown("<br>", unsafe_allow_html=True)
        habeas_data_autorizado = st.toggle("✅ El paciente autoriza el tratamiento de sus datos personales (Habeas Data)", key="habeas_check")
        st.caption("Activa el interruptor una vez el paciente confirme verbalmente.")
        
        # Una fórmula con graduación y sin DP llega incompleta al
        # laboratorio: una de cada cinco historias desde agosto se guardó
        # así, y la venta la copiaba vacía. Se avisa, no se frena: a veces
        # no se puede medir.
        _con_graduacion = any(v != 0 for v in (esfera_od, cilindro_od, esfera_oi,
                                               cilindro_oi, adicion))
        _dnp_faltan = falta_dnp(dp_od, dp_oi) if _con_graduacion else []
        if _dnp_faltan:
            st.warning(f"⚠️ **Falta la D.P. de {' y '.join(_dnp_faltan)}** (en 🔬 Refracción, "
                       f"la de cada ojo: p. ej. 31/31). Sin ella, la orden del "
                       f"laboratorio sale incompleta.")

        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("💾 Guardar Historia Clínica", type="primary", use_container_width=True):
            if not documento or not nombre or not celular: st.error("⚠️ Documento, Nombre y Celular obligatorios.")
            elif not documento_parece_valido(documento):
                st.error(f"⚠️ '{documento}' no parece un número de documento válido (debe contener al menos un "
                         f"número). Si escribiste un nombre por error en el campo Documento, corrígelo antes de guardar.")
            elif not habeas_data_autorizado: st.error("⚠️ Debes confirmar el Habeas Data.")
            else:
                rx_od_final = build_rx_string(esfera_od, cilindro_od, eje_od); rx_oi_final = build_rx_string(esfera_oi, cilindro_oi, eje_oi)
                dp_combined = dp_desde_dnp(dp_od, dp_oi)
                doc_up = str(documento).upper(); nom_up = str(nombre).upper()
                # Normalizar celular: solo dígitos, sin prefijo 57, exactamente 10 dígitos
                cel_digits = "".join(filter(str.isdigit, str(celular)))
                if cel_digits.startswith("57") and len(cel_digits) == 12:
                    cel_digits = cel_digits[2:]
                cel_up = cel_digits if cel_digits else str(celular).upper()

                # La fecha del Habeas Data debe ser la del consentimiento
                # ORIGINAL, no la de la visita más reciente -- si el
                # paciente ya lo había autorizado antes, se preserva esa
                # fecha real en vez de sobrescribirla cada vez que vuelve
                # (perder esa fecha sería un problema real de cumplimiento:
                # el sistema debe poder demostrar CUÁNDO se dio el
                # consentimiento, no solo que existe).
                fecha_habeas_final = now_co().isoformat()
                pac_existente = []
                try:
                    pac_existente = supabase.table("pacientes").select("*").eq("documento", doc_up).execute().data or []
                    if pac_existente and pac_existente[0].get("habeas_data") and pac_existente[0].get("habeas_data_fecha"):
                        fecha_habeas_final = pac_existente[0]["habeas_data_fecha"]
                except Exception:
                    pac_existente = []

                # Un upsert REEMPLAZA la fila entera. Si el paciente ya
                # existía y se llegó aquí tecleando la cédula a mano (sin
                # pulsar «Buscar», que es lo que precarga la ficha), los
                # campos opcionales venían vacíos y le borraban al
                # paciente su dirección, su ocupación, su edad y su fecha
                # de nacimiento. Probado en el navegador: los cuatro
                # quedaban en blanco sin que nadie lo pidiera, y la fecha
                # de nacimiento es justo el dato que costó recuperar en
                # la fase 13.
                #
                # Por eso un campo vacío ya no borra: se queda lo que
                # había. Para cambiar un dato se escribe el nuevo, que sí
                # manda sobre el anterior.
                _antes_pac = pac_existente[0] if pac_existente else {}

                def _conservar(nuevo, campo):
                    nuevo = (nuevo or "").strip()
                    return nuevo if nuevo else (_antes_pac.get(campo) or "")

                _fecha_nac_txt = (fecha_nacimiento.strftime("%Y-%m-%d")
                                  if fecha_nacimiento else None)
                if not _fecha_nac_txt:
                    _fecha_nac_txt = str(_antes_pac.get("fecha_nacimiento") or "")[:10] or None

                _ficha_paciente = {
                    "documento": doc_up, "nombre_completo": nom_up, "celular": cel_up,
                    "ocupacion": _conservar(str(ocupacion).upper(), "ocupacion"),
                    "direccion": _conservar(str(direccion).upper(), "direccion"),
                    "edad": _conservar(str(edad).upper(), "edad"),
                    "fecha_nacimiento": _fecha_nac_txt,
                    "habeas_data": True, "habeas_data_fecha": fecha_habeas_final,
                }
                # Igual que lo demás: sin elegir, se queda lo que había.
                # El tipo de documento deducido no se guarda: se deduce
                # cada vez, y queda guardado solo el que alguien eligió.
                if _hay_f33_pac:
                    _ficha_paciente.update({
                        "tipo_documento": tipo_documento or _antes_pac.get("tipo_documento"),
                        "sexo": sexo or _antes_pac.get("sexo"),
                        "estado_civil": estado_civil or _antes_pac.get("estado_civil"),
                    })
                if _hay_muni:
                    _ficha_paciente["cod_municipio_residencia"] = (
                        municipio or _antes_pac.get("cod_municipio_residencia"))
                try:
                    supabase.table("pacientes").upsert(_ficha_paciente).execute()
                    if _antes_pac:
                        anotar_cambios("pacientes", doc_up, _antes_pac, _ficha_paciente)
                except Exception:
                    # Reintento sin 'edad', por si la columna no existe
                    # todavía en esta base.
                    try:
                        supabase.table("pacientes").upsert(
                            {k: v for k, v in _ficha_paciente.items()
                             if k != "edad"}).execute()
                    except Exception as e:
                        # Si tampoco pasa el reintento, antes saltaba una
                        # traza cruda en medio de la pantalla. La historia
                        # clínica ya se guardó: lo que falta es la ficha.
                        reportar_fallo(
                            "La historia clínica se guardó, pero la ficha del "
                            f"paciente {doc_up} (nombre, celular, dirección) "
                            "no se pudo actualizar", e)

                # La ficha de lentes de contacto solo se guarda si se
                # lleno algo: una historia sin lentes de contacto no tiene
                # por que llevar seis ceros.
                _lc_guardar = {}
                if _hay_lc and (lc.get("lc_marca") or lc.get("lc_esfera_od")
                                or lc.get("lc_esfera_oi")):
                    _lc_guardar = {k: (v if v != 0 else None) if k != "lc_marca" else (v or None)
                                   for k, v in lc.items()}
                _f33_guardar = {}
                if _hay_f33_hc:
                    _f33_guardar = {
                        "profesional": st.session_state.user_info.get("nombre"),
                        "profesional_usuario": st.session_state.user_info.get("id"),
                        "av_sc_od": av_sc_od or None, "av_sc_oi": av_sc_oi or None,
                        "av_od": av_cc_od or None, "av_oi": av_cc_oi or None,
                        "av_cerca_od": av_vp_od or None, "av_cerca_oi": av_vp_oi or None,
                        "diagnostico": ", ".join(dx_final) or None,
                    }
                    if columna_existe("historias_clinicas", "valor_consulta"):
                        _f33_guardar["valor_consulta"] = valor_consulta
                supabase.table("historias_clinicas").insert({"paciente_documento": doc_up, "motivo_consulta": str(motivo).upper(), "rx_final_od": rx_od_final, "rx_final_oi": rx_oi_final, "dp": dp_combined, "ultimo_control": str(ultimo_control).upper(), "observaciones": str(obs).upper(), "adicion": f"{adicion:+.2f}" if adicion > 0.0 else "", "fecha": now_co().isoformat(), **_lc_guardar, **_f33_guardar}).execute()

                # El paciente acaba de ser reatendido con una historia real:
                # se resuelven sus pendientes de revisión anteriores, si tenía.
                try:
                    supabase.table("historias_clinicas").update({"pendiente_revisar": False}) \
                        .eq("paciente_documento", doc_up).eq("pendiente_revisar", True).execute()
                except Exception as e:
                    reportar_fallo(
                        "La historia se guardó, pero no se pudieron cerrar "
                        "las revisiones pendientes anteriores de este "
                        "paciente: van a seguir apareciendo como pendientes", e)

                # Si se llegó aquí desde el botón "Revisar" de una pendiente
                # específica, se cierra ESA fila puntual por fecha original --
                # muchas pendientes no traían documento vinculado, así que el
                # UPDATE genérico de arriba (que busca por documento) no las
                # encontraría si el documento se acaba de asignar recién ahora.
                rp_activa = st.session_state.get("revisando_pendiente")
                if rp_activa:
                    try:
                        q_cerrar = supabase.table("historias_clinicas").update({"pendiente_revisar": False})
                        if rp_activa.get("documento"):
                            q_cerrar = q_cerrar.eq("paciente_documento", rp_activa["documento"])
                        else:
                            q_cerrar = q_cerrar.eq("nombre_legado", rp_activa.get("nombre_legado", ""))
                        q_cerrar.eq("fecha", rp_activa["fecha"]).execute()
                    except Exception as e:
                        reportar_fallo(
                            "La historia se guardó, pero la pendiente que "
                            "estabas revisando no se pudo cerrar: va a "
                            "volver a aparecer en la lista", e)
                    st.session_state.revisando_pendiente = None
                    st.session_state.expander_pendientes_abierto = False

                st.session_state.global_toast = f"Historia de {nom_up} guardada."
                st.session_state.trigger_clear_doc = True
                # Y de vuelta a Admisión para el siguiente paciente. Por
                # señal y no asignando la pestaña aquí: ya está dibujada
                # en esta pasada y Streamlit no deja tocar su valor.
                st.session_state.consultorio_a_admision = True
                limpiar_cache_datos()
                st.rerun()

    with tab_editar_hist:
        st.markdown("#### ✏️ Editar Historia Clínica")
        st.caption("Sin límite de antigüedad -- busca por documento y elige cuál historia corregir.")
        doc_buscar_hist = st.text_input("Documento del paciente:", key="doc_buscar_editar_hist").strip()

        if doc_buscar_hist and not es_documento_numerico(doc_buscar_hist):
            st.error("⚠️ El documento solo debe contener números.")
        elif doc_buscar_hist:
            # Con caché (se leía en cada clic mientras se edita); guardar
            # la historia la refresca.
            historias_pac = leer("las historias del paciente", consulta, "historias_clinicas",
                                 (("eq", "paciente_documento", doc_buscar_hist),),
                                 orden=("fecha", True)) or []

            # Se identifica por posición en la lista (ya ordenada de forma
            # determinística) en vez de una columna "id" -- no se puede
            # confirmar con certeza que esa columna exista en todas las
            # instalaciones, así que es más seguro no depender de ella.
            sel_hist_idx = st.session_state.get("editar_historia_sel")
            hist_e = historias_pac[sel_hist_idx] if sel_hist_idx is not None and sel_hist_idx < len(historias_pac) else None

            if not hist_e:
                if not historias_pac:
                    st.info("Este documento no tiene historias clínicas registradas.")
                else:
                    st.markdown(f"##### {len(historias_pac)}{pl(len(historias_pac), ' historia(s) encontrada(s)')}:")
                    for idx, h in enumerate(historias_pac):
                        with st.container(border=True):
                            hc1, hc2 = st.columns([4, 1])
                            hc1.markdown(f"**{h.get('fecha','')[:10]}** -- {h.get('motivo_consulta','') or '(sin motivo registrado)'}")
                            if h.get("modificado_por"):
                                hc1.caption(f"✏️ Última edición: {h['modificado_por']} · "
                                            f"{hora_co(h.get('modificado_fecha'), '%d/%m/%Y %H:%M')}")
                            if hc2.button("✏️ Editar", key=f"sel_edit_hist_{idx}", use_container_width=True):
                                st.session_state.editar_historia_sel = idx
                                st.rerun()
            else:
                if st.button("🔙 Ver todas las historias de este paciente"):
                    st.session_state.editar_historia_sel = None
                    st.rerun()

                st.info(f"✏️ Editando historia del {hist_e.get('fecha','')[:10]}")

                with st.form("form_editar_historia"):
                    eh_motivo = st.text_input("Motivo de Consulta", value=(hist_e.get("motivo_consulta") or "")).upper()

                    heh_esf_od, heh_cil_od, heh_eje_od = rx_string_a_numeros(hist_e.get("rx_final_od"))
                    heh_esf_oi, heh_cil_oi, heh_eje_oi = rx_string_a_numeros(hist_e.get("rx_final_oi"))
                    dp_prev_h = str(hist_e.get("dp", "") or "")
                    dp_od_prev_h, dp_oi_prev_h = (dp_prev_h.split("/") + [""])[:2] if "/" in dp_prev_h else (dp_prev_h, dp_prev_h)

                    st.markdown("**OD**")
                    hh1, hh2, hh3, hh4 = st.columns(4)
                    eh_esf_od = hh1.number_input("Esfera OD", step=0.25, format="%.2f", value=heh_esf_od, key=f"eh_esf_od_{hist_e.get('id')}")
                    eh_cil_od = hh2.number_input("Cilindro OD", step=0.25, format="%.2f", value=heh_cil_od, key=f"eh_cil_od_{hist_e.get('id')}")
                    eh_eje_od = hh3.number_input("Eje OD", min_value=-5, max_value=180, step=5, value=heh_eje_od, key=f"eh_eje_od_{hist_e.get('id')}")
                    eh_dp_od = hh4.text_input("DP OD", value=dp_od_prev_h.strip()).upper()

                    st.markdown("**OI**")
                    hh5, hh6, hh7, hh8 = st.columns(4)
                    eh_esf_oi = hh5.number_input("Esfera OI", step=0.25, format="%.2f", value=heh_esf_oi, key=f"eh_esf_oi_{hist_e.get('id')}")
                    eh_cil_oi = hh6.number_input("Cilindro OI", step=0.25, format="%.2f", value=heh_cil_oi, key=f"eh_cil_oi_{hist_e.get('id')}")
                    eh_eje_oi = hh7.number_input("Eje OI", min_value=-5, max_value=180, step=5, value=heh_eje_oi, key=f"eh_eje_oi_{hist_e.get('id')}")
                    eh_dp_oi = hh8.text_input("DP OI", value=dp_oi_prev_h.strip()).upper()

                    eh_add_prev = 0.0
                    try:
                        eh_add_prev = abs(float(str(hist_e.get("adicion", "") or "0").replace("+", "")))
                    except ValueError:
                        pass
                    eh_add = st.number_input("Adición (ADD)", min_value=0.00, step=0.25, format="%.2f", value=eh_add_prev)

                    eh_ultimo_control = st.text_input("Último Control", value=(hist_e.get("ultimo_control") or "")).upper()

                    # Lo de la fase 33. Una historia de antes no tiene
                    # diagnóstico anotado: se propone el de su fórmula.
                    eh_f33 = {}
                    if _hay_f33_hc:
                        _id_e = hist_e.get("id_consulta")
                        st.markdown("**Agudeza visual**")
                        ha1, ha2, ha3 = st.columns(3)
                        ha4, ha5, ha6 = st.columns(3)
                        for _col_av, _campo_av, _etq_av in (
                                (ha1, "av_sc_od", "AV sin corrección OD"), (ha2, "av_od", "AV con corrección OD"),
                                (ha3, "av_cerca_od", "AV de cerca OD"), (ha4, "av_sc_oi", "AV sin corrección OI"),
                                (ha5, "av_oi", "AV con corrección OI"), (ha6, "av_cerca_oi", "AV de cerca OI")):
                            eh_f33[_campo_av] = _col_av.text_input(
                                _etq_av, value=str(hist_e.get(_campo_av) or ""),
                                key=f"eh_{_campo_av}_{_id_e}").strip().upper() or None
                        _dx_e, _dx_deducido = diagnosticos_de_historia(hist_e)
                        _dx_e = [c for c in _dx_e if c in TODOS_LOS_DIAGNOSTICOS]
                        eh_dx = st.multiselect(
                            "Diagnóstico (CIE-10)", list(TODOS_LOS_DIAGNOSTICOS), default=_dx_e,
                            format_func=lambda c: f"{c} · {TODOS_LOS_DIAGNOSTICOS[c]}",
                            key=f"eh_dx_{_id_e}")
                        if _dx_deducido and _dx_e:
                            st.caption("No tenía diagnóstico anotado: se propone el de su "
                                       "fórmula y queda guardado al guardar los cambios.")
                        eh_f33["diagnostico"] = ", ".join(eh_dx) or None
                        if hist_e.get("profesional"):
                            st.caption(f"🩺 Atendió: **{hist_e['profesional']}**")
                    eh_obs = st.text_area("Observaciones", value=(hist_e.get("observaciones") or "")).upper()

                    guardar_hist_edit = st.form_submit_button("💾 Guardar Cambios", type="primary", use_container_width=True)

                if guardar_hist_edit:
                    eh_cil_od, eh_eje_od = normalizar_cil_eje(eh_cil_od, eh_eje_od)
                    eh_cil_oi, eh_eje_oi = normalizar_cil_eje(eh_cil_oi, eh_eje_oi)
                    _cambios_hist = {
                        "motivo_consulta": eh_motivo,
                        "rx_final_od": build_rx_string(eh_esf_od, eh_cil_od, eh_eje_od),
                        "rx_final_oi": build_rx_string(eh_esf_oi, eh_cil_oi, eh_eje_oi),
                        "dp": f"{eh_dp_od}/{eh_dp_oi}",
                        "adicion": f"{eh_add:+.2f}" if eh_add > 0.0 else "",
                        "ultimo_control": eh_ultimo_control,
                        "observaciones": eh_obs,
                        # Solo lo que cambió: un vacío que ya era vacío no es
                        # un cambio para el historial.
                        **{k: v for k, v in eh_f33.items() if v != (hist_e.get(k) or None)},
                        **sello_auditoria(),
                    }
                    # Se apunta por id_consulta, que identifica UNA fila.
                    # Antes se apuntaba por paciente + fecha, y hay 95
                    # pacientes con dos historias en la misma fecha
                    # exacta (192 en total, casi todas de la migración):
                    # editar una de esas reescribía las dos con el mismo
                    # contenido y se perdía la fórmula de un examen.
                    # Para el historial: se anota después de guardar, más abajo.
                    _antes_hist = dict(hist_e)
                    _q_hist = supabase.table("historias_clinicas").update(_cambios_hist)
                    if hist_e.get("id_consulta") is not None:
                        _q_hist = _q_hist.eq("id_consulta", hist_e["id_consulta"])
                    else:
                        # Respaldo para filas sin id: criterio antiguo,
                        # avisando de que puede alcanzar a más de una.
                        _q_hist = (_q_hist.eq("paciente_documento", doc_buscar_hist)
                                          .eq("fecha", hist_e["fecha"]))
                        st.warning("⚠️ Esta historia no tiene identificador propio. Si el "
                                   "paciente tiene otra historia con la misma fecha exacta, "
                                   "las dos quedarán con estos mismos datos.")
                    _q_hist.execute()
                    anotar_cambios("historias_clinicas",
                                   hist_e.get("id_consulta") or f"{doc_buscar_hist} {hist_e.get('fecha')}",
                                   _antes_hist, _cambios_hist)
                    st.session_state.global_toast = "Historia clínica actualizada."
                    st.session_state.editar_historia_sel = None
                    limpiar_cache_datos()
                    st.rerun()

# ------------------------------------------
# MÓDULO 2: FACTURACIÓN Y WIZARD REESTRUCTURADO
# ------------------------------------------
elif modulo == "🛍️ Óptica y Facturación":
    styled_header("Facturación y Ventas", "🛍️")
    # Sin pestaña de Historial: está en el panel flotante, que hace lo
    # mismo y se puede abrir con una venta a medio facturar.
    # «Buscar Factura» encuentra la factura una sola vez y, al elegir qué
    # hacer con ella, lleva a la pestaña que toca con la factura ya
    # cargada. Antes Cobrar, Anular, Editar y Reimprimir empezaban las
    # cuatro buscándola cada una por su lado. Desde Streamlit 1.5x las
    # pestañas con key y on_change se pueden cambiar desde el código
    # (st.session_state.tabs_facturacion = etiqueta), cosa que antes no.
    # Todas las pestañas se siguen dibujando siempre: si se saltara la
    # que no está abierta, Streamlit borraría lo escrito en sus campos.
    # Tres pestañas, y no siete: Cobrar, Anular, Editar y Reimprimir
    # empezaban las cuatro buscando una factura, y en el teléfono la barra
    # de siete no cabía. Ahora viven DENTRO de «Buscar Factura»: arriba,
    # un atajo a cada una tal como era (con su lista de recientes y su
    # propio buscador); y al buscar una factura, cada acción abre la suya
    # debajo con la factura ya cargada.
    tab_venta, tab_buscar, tab_menor = st.tabs(
        [TAB_NUEVA_VENTA, TAB_BUSCAR, "🧦 Venta Menor"],
        key="tabs_facturacion", on_change="rerun",
    )
    _ACCIONES_FAC = {"cobrar": TAB_RECAUDO, "editar": TAB_EDITAR,
                     "reimprimir": TAB_REIMPRIMIR, "anular": TAB_ANULAR}

    def _abrir_accion(accion):
        st.session_state.bf_accion = accion
        st.session_state.tabs_facturacion = TAB_BUSCAR

    def _cerrar_accion():
        st.session_state.pop("bf_accion", None)

    def _tocar_atajo(accion):
        """Un atajo abre su pantalla; tocar el que ya está abierto la
        cierra y vuelve al buscador."""
        if st.session_state.get("bf_accion") == accion:
            _cerrar_accion()
        else:
            _abrir_accion(accion)

    def _ir_a_factura(accion, numero):
        """on_click de las acciones de «Buscar Factura»: carga la factura
        en la pantalla de esa acción y la abre. Va en callback porque los
        campos de esas pantallas se dibujan después en esta misma pasada."""
        ss = st.session_state
        if accion == "cobrar":
            ss.fac_search_input = numero
        elif accion == "anular":
            ss.input_anular = numero
        elif accion == "editar":
            ss.categoria_editar_reciente = ("🧦 Ventas Menores" if numero.startswith("MEN-")
                                            else "🧾 Facturas Normales")
            ss.editar_factura_sel = numero
        elif accion == "reimprimir":
            ss.reimp_search = numero
        _abrir_accion(accion)

    with tab_buscar:
        # Atajos: cada pantalla tal como era, sin buscar antes. En el
        # teléfono, de dos en dos: uno debajo de otro ocupaban media
        # pantalla antes del buscador.
        st.markdown("""<style>
          [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"].st-key-bf_atajos {
              border: none !important; padding: 0 !important; box-shadow: none !important;
          }
          /* Cuatro fichas con un relleno suave del rojo de la casa, para
             que se vea que están ahí sin gritar como los botones rosados.
             La abierta: blanca, con borde y letra en rojo. */
          .st-key-bf_atajos [data-testid="stHorizontalBlock"] {
              gap: 8px !important;
          }
          .st-key-bf_atajos .stButton > button {
              background: #fdf0f0 !important;
              border: 1px solid #f1cfcf !important;
              border-radius: 10px !important;
              /* Una sombra leve en todas: se sienten como algo que se toca. */
              box-shadow: 0 1px 3px rgba(0,0,0,.10) !important; min-height: 40px;
              font-weight: 500 !important;
              transition: background-color .15s ease, border-color .15s ease !important;
          }
          .st-key-bf_atajos .stButton > button:hover {
              background: #fbe2e2 !important; border-color: #e57373 !important;
              box-shadow: 0 2px 6px rgba(0,0,0,.12) !important;
          }
          .st-key-bf_atajos .stButton > button[kind="primary"] {
              background: #ffffff !important;
              border: 1.5px solid #d50000 !important;
              /* La abierta, más levantada que las demás. */
              box-shadow: 0 3px 10px rgba(0,0,0,.16) !important;
          }
          /* «Buscar otra factura»: un enlace, no un botón rosado. */
          .st-key-bf_cerrar .stButton > button {
              background: transparent !important; border: none !important;
              box-shadow: none !important; padding: 2px 0 !important;
          }
          .st-key-bf_cerrar .stButton > button p {
              color: #c00000 !important; font-weight: 500 !important;
              text-decoration: underline; text-underline-offset: 3px;
          }
          .st-key-bf_atajos .stButton > button[kind="primary"] p,
          .st-key-bf_atajos .stButton > button[kind="primary"] div {
              color: #c00000 !important; font-weight: 600 !important;
          }
          @media (max-width: 640px) {
            .st-key-bf_atajos [data-testid="stHorizontalBlock"] {
                flex-wrap: wrap !important; gap: 0.5rem !important;
            }
            .st-key-bf_atajos [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
                flex: 1 1 calc(50% - 0.5rem) !important;
                min-width: calc(50% - 0.5rem) !important;
                width: calc(50% - 0.5rem) !important;
            }
          }
        </style>""", unsafe_allow_html=True)
        with st.container(key="bf_atajos"):
            for _col_a, (_acc_a, _etq_a) in zip(st.columns(4), _ACCIONES_FAC.items()):
                _col_a.button(_etq_a, key=f"bf_ir_{_acc_a}", use_container_width=True,
                              type="primary" if st.session_state.get("bf_accion") == _acc_a else "secondary",
                              on_click=_tocar_atajo, args=(_acc_a,))
        # El buscador va en su contenedor: con una acción abierta se
        # esconde (con CSS, sin dejar de dibujarlo, para no perder lo
        # escrito) y la pantalla elegida sube justo bajo los atajos.
        with st.container(key="bf_buscador"):
            st.markdown("### 🔍 Buscar una Factura")
            st.caption("Por número, cédula o nombre. Al encontrarla, elige qué hacer con ella "
                       "y se abre aquí debajo con la factura ya cargada.")
            _q_bf = _sanitizar_para_filtro_postgrest(
                st.text_input("N° de factura, cédula o nombre", key="bf_q",
                              placeholder="Ej: 5430, 1020304050 o PEREZ")).upper()
            if _q_bf:
                _conds_bf = filtro_busqueda_factura(_q_bf) + [
                    f"paciente_documento.eq.{_q_bf}", f"titular_doc.eq.{_q_bf}"]
                if len(_q_bf) >= 3 and not _q_bf.isdigit():
                    _conds_bf.append(f"titular_nombre.ilike.*{_q_bf}*")
                try:
                    # Con caché: se leía en cada clic mientras la factura
                    # encontrada estaba en pantalla.
                    _hall_bf = consulta("ventas_facturacion", (("or", "", ",".join(_conds_bf)),),
                                        orden=("fecha_venta", True))[:21]
                except Exception as _e_bf:
                    _hall_bf = []
                    reportar_fallo("buscar la factura", _e_bf)
                if not _hall_bf:
                    st.info("No hay ninguna factura con eso.")
                for v in _hall_bf[:20]:
                    _num_bf = v["numero_factura"]
                    _anulada = str(v.get("estado") or "").upper() == "ANULADA"
                    _menor = str(_num_bf).startswith("MEN-")
                    _saldo_bf = int(float(v.get("saldo") or 0))
                    with st.container(border=True, key=f"bf_card_{_num_bf}"):
                        _titulo = ("🧦 Venta menor" if _menor
                                   else f"**Fac N° {formatear_numero_factura_display(_num_bf)}**")
                        st.markdown(
                            f"{_titulo} · {v.get('titular_nombre') or v.get('descripcion') or ''} · "
                            f"{hora_co(v.get('fecha_venta'), '%d/%m/%Y')} · "
                            f"${format_currency_co(int(float(v.get('total') or 0)))}"
                            + (" · **ANULADA**" if _anulada
                               else (f" · saldo **${format_currency_co(_saldo_bf)}**" if _saldo_bf > 0
                                     else " · pagada")))
                        if _anulada:
                            continue
                        # Solo las acciones que se pueden hacer con ESTA factura.
                        _acciones = []
                        if _saldo_bf > 0:
                            _acciones.append(("cobrar", "💵 Cobrar saldo"))
                        if str(v.get("origen") or "ACTUAL").upper() == "ACTUAL":
                            _acciones.append(("editar", "✏️ Editar"))
                        if not _menor:
                            _acciones.append(("reimprimir", "🖨️ Reimprimir"))
                        _acciones.append(("anular", "🚫 Anular"))
                        for _col, (_acc, _etq) in zip(st.columns(4), _acciones):
                            _col.button(_etq, key=f"bf_{_acc}_{_num_bf}", use_container_width=True,
                                        on_click=_ir_a_factura, args=(_acc, _num_bf))
                if len(_hall_bf) > 20:
                    st.caption("Hay más de 20: escribe algo más concreto.")

        # Los cuatro paneles van aquí, en contenedores: el código de cada
        # uno sigue más abajo (with tab_recaudo:, ...) y escribe en el suyo.
        # Se dibujan los cuatro siempre y se esconden con CSS los que no
        # tocan: si se dejaran de dibujar, Streamlit borraría lo escrito
        # en sus campos.
        _accion_bf = st.session_state.get("bf_accion")
        if _accion_bf in _ACCIONES_FAC:
            # Para volver al buscador: un enlace discreto (o tocar otra vez
            # el atajo abierto). Sin título propio: cada pantalla ya trae
            # el suyo justo debajo.
            st.button("🔍 Buscar otra factura", key="bf_cerrar", type="tertiary",
                      on_click=_cerrar_accion)
        # Lo escondido se esconde con su envoltorio (stLayoutWrapper): si
        # solo se escondía el contenedor, el envoltorio seguía en la
        # columna y cada uno sumaba 16 px de hueco sobre la pantalla abierta.
        _escondidos = ([k for k in ("bf_buscador",) if _accion_bf in _ACCIONES_FAC]
                       + [f"bf_panel_{a}" for a in _ACCIONES_FAC if a != _accion_bf])
        st.markdown(
            "<style>"
            + "".join(f"[data-testid=\"stLayoutWrapper\"] > [data-testid=\"stVerticalBlock\"].st-key-{k}"
                      "{border:none !important; padding:0 !important; box-shadow:none !important;}"
                      for k in ["bf_buscador"] + [f"bf_panel_{a}" for a in _ACCIONES_FAC])
            + "".join(f"[data-testid=\"stLayoutWrapper\"]:has(> .st-key-{k}),"
                      f".st-key-{k}{{display:none !important;}}" for k in _escondidos)
            + "</style>", unsafe_allow_html=True)
        tab_recaudo = st.container(key="bf_panel_cobrar")
        tab_editar = st.container(key="bf_panel_editar")
        tab_reimprimir = st.container(key="bf_panel_reimprimir")
        tab_anular = st.container(key="bf_panel_anular")

    with tab_venta:
        # Confirmación de la última venta guardada: se muestra ARRIBA del
        # formulario (ya vacío) en vez de dejar el PDF embebido bloqueando
        # la pantalla indefinidamente. Los bytes viven en session_state
        # porque tras el rerun que limpia el formulario, ya no hay forma
        # de regenerarlos a partir de campos que quedaron en blanco.
        ultima = st.session_state.get("ultima_venta_pdfs")
        if ultima:
            with st.container(border=True):
                # En el teléfono la ✕ quedaba sola en un renglón: las dos
                # columnas no se apilan aquí (CSS de .st-key-ultima_venta_cab).
                st.markdown("""<style>
                  .st-key-ultima_venta_cab [data-testid="stHorizontalBlock"] {
                      flex-wrap: nowrap !important; align-items: center !important; }
                  .st-key-ultima_venta_cab [data-testid="stColumn"] {
                      min-width: 0 !important; width: auto !important; }
                  .st-key-ultima_venta_cab [data-testid="stColumn"]:first-child {
                      flex: 1 1 auto !important; }
                  .st-key-ultima_venta_cab [data-testid="stColumn"]:last-child {
                      flex: 0 0 auto !important; }
                  [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"].st-key-ultima_venta_cab {
                      border: none !important; padding: 0 !important; box-shadow: none !important; }
                </style>""", unsafe_allow_html=True)
                with st.container(key="ultima_venta_cab"):
                    uc1, uc2 = st.columns([5, 1], vertical_alignment="center")
                uc1.success(f"✅ Venta registrada — Factura #{formatear_numero_factura_display(ultima['numero_factura'])}")
                if uc2.button("✕", key="cerrar_ultima_venta", help="Ocultar este aviso"):
                    del st.session_state["ultima_venta_pdfs"]
                    st.rerun()
                if ultima.get("falta_altura"):
                    st.warning("👓 **Recuerda tomar la altura focal**: esta factura lleva "
                               "adición y salió sin ella. Anótala en 🔬 Control de Trabajos "
                               "antes de enviarla al laboratorio.")
                # Las dos únicas cosas que se hacen con una factura recién
                # creada, una al lado de la otra y del mismo tamaño:
                # imprimirla o guardarla. Imprimir va primero porque es lo
                # que se hace casi siempre, con el cliente delante.
                bc1, bc2 = st.columns(2)
                with bc1:
                    panel_impresion(ultima["pdf_bytes"])
                with bc2:
                    st.download_button(
                        "📥 Descargar PDF",
                        data=ultima["pdf_bytes"],
                        file_name=f"Facturacion_{ultima['numero_factura']}.pdf",
                        mime="application/pdf", use_container_width=True,
                        key="dl_ultima_factura")
                st.caption("El mismo documento en los dos casos: las dos copias "
                           "—la del cliente y la de la óptica— y la orden de "
                           "laboratorio, tal cual salen por la impresora.")
            st.divider()

        search_doc = st.text_input("🔍 Buscar Cédula del Paciente:", key="search_opt").upper()
        if search_doc and not es_documento_numerico(search_doc):
            st.error("⚠️ El documento solo debe contener números. Ingresa un número de documento válido.")
        elif search_doc:
            # consulta() y no la base directa: Nueva Venta corre entera con
            # cada número que se escribe, y esto se pedía cada vez.
            res_paciente = SimpleNamespace(data=leer(
                "la ficha del paciente", consulta, "pacientes", (("eq", "documento", search_doc),)))
            
            if len(res_paciente.data) == 0:
                st.warning("⚠️ Paciente no registrado en la base de datos (Fórmula Externa o Nuevo).")

                # Buscar coincidencia en el historial (ya unificado en las
                # tablas operativas: ventas_facturacion e historias_clinicas)
                # por documento, para sugerir nombre/celular y que el
                # asesor no tenga que volver a preguntarlos si ya existían
                # en archivos antiguos.
                nombre_sugerido, cel_sugerido = "", ""
                try:
                    leg_trab = consulta(
                        "ventas_facturacion", (("eq", "paciente_documento", search_doc),),
                        columnas="titular_nombre,titular_tel,fecha_venta",
                        orden=("fecha_venta", True))[:1]
                    leg_hc = consulta(
                        "historias_clinicas", (("eq", "paciente_documento", search_doc),),
                        columnas="nombre_legado,celular_legado,fecha", orden=("fecha", True))[:1]
                    candidatos = []
                    for t in (leg_trab or []):
                        candidatos.append({"nombre": t.get("titular_nombre"),
                                            "celular": t.get("titular_tel"),
                                            "fecha": t.get("fecha_venta")})
                    for h in (leg_hc or []):
                        candidatos.append({"nombre": h.get("nombre_legado"),
                                            "celular": h.get("celular_legado"),
                                            "fecha": h.get("fecha")})
                    if candidatos:
                        candidatos.sort(key=lambda x: x.get("fecha") or "", reverse=True)
                        mejor = candidatos[0]
                        nombre_sugerido = mejor.get("nombre") or ""
                        cel_sugerido = mejor.get("celular") or ""
                        if nombre_sugerido:
                            st.info(f"📜 Encontramos este documento en el historial antiguo: "
                                    f"**{nombre_sugerido}** · Tel: `{cel_sugerido or '—'}`. "
                                    f"Verifica los datos y confírmalos abajo.")
                except Exception as e:
                    st.caption(f"⚠️ No se pudo consultar el historial legado ({e}).")

                with st.expander("➕ Registrar Paciente para Alimentar la Base de Datos", expanded=True):
                    q_nom = st.text_input("Nombre Completo *", value=nombre_sugerido, key="q_nom_nuevo").upper()
                    avisar_homonimos(q_nom, search_doc)
                    q_cel = st.text_input("Celular *", value=cel_sugerido, key="q_cel_nuevo").upper()
                    q_dir = st.text_input("Dirección (Opcional)", key="q_dir_nuevo").upper()
                    # Sin fecha de nacimiento el paciente no sale en
                    # Cumpleaños. En diciembre de 2026, 11 de los 15
                    # pacientes nuevos sin ella entraron por aquí (con
                    # fórmula externa, sin pasar por el Consultorio): se
                    # pedía después, en un recuadro aparte que se saltaba.
                    q_nac = st.date_input("Fecha de nacimiento (Opcional)", value=None,
                                          key="q_nac_nuevo",
                                          min_value=datetime(1900, 1, 1).date(),
                                          max_value=now_co().date(), format="DD/MM/YYYY")
                    if st.button("Guardar y Alimentar Base de Datos") and q_nom and q_cel:
                        if not documento_parece_valido(search_doc):
                            st.error(f"⚠️ '{search_doc}' no parece un documento válido -- revisa lo que "
                                     f"buscaste arriba antes de continuar.")
                        else:
                            _nuevo_pac = {
                                "documento": search_doc, "nombre_completo": q_nom, "celular": q_cel, 
                                "direccion": q_dir, "habeas_data": True, "habeas_data_fecha": now_co().isoformat()
                            }
                            if q_nac:
                                _hoy_q = now_co().replace(tzinfo=None).date()
                                _nuevo_pac["fecha_nacimiento"] = str(q_nac)
                                _nuevo_pac["edad"] = str(_hoy_q.year - q_nac.year
                                                         - ((_hoy_q.month, _hoy_q.day)
                                                            < (q_nac.month, q_nac.day)))
                            supabase.table("pacientes").insert(_nuevo_pac).execute()
                            # st.success aquí no se llegaba a ver: el rerun de
                            # abajo se lo llevaba. El aviso flotante sí sobrevive.
                            st.session_state.global_toast = f"Paciente {q_nom} guardado."
                            st.session_state.trigger_clear_paciente_rapido = True
                            limpiar_cache_datos()
                            st.rerun()
            else:
                paciente = res_paciente.data[0]
                
                st.success(f"✅ Paciente Encontrado: **{paciente['nombre_completo']}** | Cédula: `{paciente['documento']}` | Tel: `{paciente.get('celular', 'N/A')}`")

                # Completar la ficha mientras el paciente está delante. De
                # 2.909 fichas, 208 no tienen celular y casi ninguna tiene
                # fecha de nacimiento -- que es de donde sale la lista de
                # cumpleaños del CRM. Después, nadie vuelve a buscarlas; al
                # facturar, basta con preguntar.
                _falta_f = lo_que_falta(paciente)
                _doc_cf = paciente["documento"]
                if _falta_f and _doc_cf not in st.session_state.get("ficha_ahora_no", set()):
                    _nombres_f = dict(CAMPOS_PARA_COMPLETAR)
                    with st.container(border=True, key="completar_ficha_venta"):
                        st.markdown(
                            "📋 **A esta ficha le falta "
                            + " y ".join(_nombres_f[c] for c in _falta_f)
                            + ".** Pregúntaselo ahora que está aquí: sirve para "
                              "avisarle de su control anual y de su cumpleaños.")
                        _prop_cf = {}
                        _cols_cf = st.columns(len(_falta_f))
                        for _col, _campo in zip(_cols_cf, _falta_f):
                            if _campo == "celular":
                                _prop_cf["celular"] = _col.text_input(
                                    "Celular", key=f"cf_cel_{_doc_cf}",
                                    placeholder="10 dígitos")
                            else:
                                _prop_cf["fecha_nacimiento"] = _col.date_input(
                                    "Fecha de nacimiento", value=None,
                                    key=f"cf_nac_{_doc_cf}",
                                    min_value=datetime(1900, 1, 1).date(),
                                    max_value=now_co().date(), format="DD/MM/YYYY")
                        _cambios_cf = cambios_de_ficha(
                            paciente, {c: v for c, v in _prop_cf.items() if v})
                        _cb1, _cb2 = st.columns(2)
                        if _cb1.button("💾 Guardar en la ficha", type="primary",
                                       use_container_width=True,
                                       key=f"cf_guardar_{_doc_cf}",
                                       disabled=not _cambios_cf):
                            _problema_cf = problema_en_ficha(
                                {**paciente, **_prop_cf}, now_co().date())
                            if _problema_cf:
                                st.error(f"⚠️ {_problema_cf}")
                            else:
                                try:
                                    supabase.table("pacientes").update(
                                        {**_cambios_cf, **sello_auditoria()}
                                    ).eq("documento", _doc_cf).execute()
                                    anotar_cambios("pacientes", _doc_cf, paciente, _cambios_cf)
                                except Exception as _e_cf:
                                    reportar_fallo(
                                        f"completar la ficha del paciente {_doc_cf}. "
                                        f"La ficha sigue como estaba", _e_cf)
                                else:
                                    limpiar_cache_datos()
                                    st.session_state.global_toast = (
                                        "Ficha completada: " + " y ".join(
                                            _nombres_f[c] for c in _cambios_cf) + ".")
                                    st.rerun()
                        # Si no lo sabe o no quiere darlo, no se insiste
                        # mientras dure la sesión: el aviso es para ayudar,
                        # no para frenar la venta.
                        if _cb2.button("Ahora no", use_container_width=True,
                                       key=f"cf_ahora_no_{_doc_cf}"):
                            st.session_state.setdefault("ficha_ahora_no", set()).add(_doc_cf)
                            st.rerun()
                
                res_historias = SimpleNamespace(data=leer(
                    "las historias del paciente", consulta,
                    "historias_clinicas", (("eq", "paciente_documento", search_doc),),
                    orden=("id_consulta", True)))
                # La primera es la que se propone como «Fórmula del
                # Sistema». Por número de registro no siempre era la más
                # reciente: historias del cuaderno viejo importadas tarde
                # tienen números más altos que otras posteriores, y a dos
                # pacientes se les proponía una fórmula de años antes.
                historias_data = sorted(
                    res_historias.data or [],
                    key=lambda h: ((fecha_iso_co(h.get("fecha")).timestamp()
                                    if fecha_iso_co(h.get("fecha")) else float("-inf")),
                                   valor_numerico_factura(h.get("id_consulta"))),
                    reverse=True)
                
                if historias_data:
                    with st.expander("👁️ Ver Fórmulas Registradas en el Sistema para este Paciente", expanded=False):
                        for h in historias_data:
                            st.markdown(f"**Consulta ID #{h.get('id_consulta')} — Fecha:** {str(h.get('fecha', ''))[:10]}")
                            add_val = format_add(h.get('adicion'))
                            add_display = f" | **ADD:** {add_val}" if add_val else ""
                            st.markdown(f"- **OD:** {format_rx_ui(h.get('rx_final_od', 'N/A'))} | **OI:** {format_rx_ui(h.get('rx_final_oi', 'N/A'))}{add_display} | **DP:** {h.get('dp') or 'N/A'}")
                            if h.get('observaciones'):
                                st.markdown(f"- *Observaciones:* {h.get('observaciones')}")
                            st.divider()
                else:
                    st.info("ℹ️ Este paciente no tiene exámenes o historias clínicas guardadas en el sistema (puede usar opción de Fórmula Externa).")

                # Un solo separador, después del titular: con otro antes, la
                # casilla quedaba sola entre dos rayas con mucho aire vacío.
                es_titular_mismo = st.checkbox("¿La factura queda a nombre del paciente registrado?", value=True)
                if es_titular_mismo:
                    titular_nombre = paciente['nombre_completo']
                    titular_doc = paciente['documento']
                    titular_tel = paciente.get('celular', 'N/A')
                else:
                    st.markdown("##### 👤 Datos del Pagador / Titular de la Factura")
                    col_t1, col_t2, col_t3 = st.columns(3)
                    titular_nombre = col_t1.text_input("Nombre Completo Titular *").upper()
                    titular_doc = col_t2.text_input("Cédula / NIT Titular *").upper()
                    titular_tel = col_t3.text_input("Celular Titular *").upper()

                st.divider()

                try:
                    # numero_factura es texto y las 5.097 facturas legado usan
                    # prefijo "LEG-", así que ordenar por texto no sirve para
                    # encontrar el máximo real (alfabéticamente "LEG-..." queda
                    # por encima de cualquier número). Se filtran las legado y
                    # se calcula el máximo numérico en Python. Se pagina
                    # completo (no solo los primeros 1000) para que el número
                    # sugerido siga siendo correcto cuando el negocio acumule
                    # más de 1000 facturas reales.
                    BASE_FACTURACION = 5422  # última factura del sistema anterior a esta migración
                    sugerido = max(_max_numero_factura_real(), BASE_FACTURACION) + 1
                except Exception:
                    sugerido = 5423
                
                num_factura = st.text_input("N° de Factura", value=str(sugerido))
                
                # Si la comprobación de duplicado falla, se BLOQUEA. Antes
                # era 'except: pass', así que un fallo de red la daba por
                # buena y se creaba la factura repetida sin que nadie se
                # enterara -- y dos facturas con el mismo número son un
                # problema contable, no una molestia.
                factura_existe = False
                if num_factura:
                    try:
                        # Con caché: esto corría en CADA clic del formulario
                        # (un viaje a la base por tecla). Una venta guardada
                        # desde la app la refresca al instante, y la base
                        # rechaza igual un número repetido (es la llave).
                        if consulta("ventas_facturacion", (("eq", "numero_factura", num_factura),),
                                    columnas="numero_factura"):
                            st.error(f"⚠️ El número de factura **{num_factura}** ya existe.")
                            factura_existe = True
                    except Exception:
                        st.error("⚠️ No se pudo comprobar si el número de factura ya "
                                 "existe (sin conexión con la base de datos). No se "
                                 "puede facturar a ciegas: revisa la conexión y "
                                 "vuelve a intentarlo.")
                        factura_existe = True

                _hay_obs_factura = columna_existe("ventas_facturacion", "observaciones")

                st.markdown("##### Origen de los Lentes")
                opc_rx = ["Fórmula del Sistema"] if historias_data else []
                opc_rx.extend(["Fórmula Externa", "No aplica"])
                origen_rx = st.pills("Selecciona la fuente de la Rx:", opc_rx, default=opc_rx[0])

                # st.pills se APAGA al volver a pulsar la opción ya
                # marcada, y entonces devuelve None. Sin aviso, la venta
                # se guardaba sin fórmula y sin dejar rastro de por qué:
                # ya pasó con las facturas 5435, 5436 y 5477.
                if origen_rx is None:
                    st.warning("⚠️ Falta elegir de dónde sale la fórmula. Al volver a "
                               "pulsar la opción que ya estaba marcada, se apaga. "
                               "Vuelve a marcar una: si no, la factura y la orden de "
                               "laboratorio saldrían sin Rx.")

                historia = {}
                if origen_rx == "Fórmula del Sistema" and historias_data:
                    historia = historias_data[0]
                    if not tiene_formula(historia):
                        st.warning("⚠️ La última historia clínica de este paciente no "
                                   "tiene fórmula guardada. Tal como está, la factura y "
                                   "la orden de laboratorio saldrían sin Rx. Usa "
                                   "«Fórmula Externa» si la tienes en papel.")
                    elif falta_dnp(*dnp_de(historia.get("dp"))):
                        # La historia se guardó sin DP: se mide aquí y va en
                        # la factura y en la orden. La historia no se toca.
                        _od_h, _oi_h = dnp_de(historia.get("dp"))
                        _id_h = historia.get("id_consulta") or "h"
                        st.markdown("**D.P. de esta venta** — la historia clínica no la trae. "
                                    "Mídela y anótala, la de cada ojo:")
                        _cdp1, _cdp2, _ = st.columns([1, 1, 2])
                        _od_v = _cdp1.text_input("DP OD (mm)", value=_od_h, placeholder="p. ej. 31",
                                                 key=f"dp_od_venta_{_id_h}")
                        _oi_v = _cdp2.text_input("DP OI (mm)", value=_oi_h, placeholder="p. ej. 31",
                                                 key=f"dp_oi_venta_{_id_h}")
                        for _ojo_dp, _v_dp in (("OD", _od_v), ("OI", _oi_v)):
                            _prob_dp = problema_dnp(_v_dp)
                            if _prob_dp:
                                st.caption(f"⚠️ DP {_ojo_dp}: {_prob_dp}")
                        historia = dict(historia, dp=dp_desde_dnp(_od_v, _oi_v))
                elif origen_rx == "Fórmula Externa":
                    st.caption("Ingresa cada valor por separado -- se guardan estructurados "
                               "(no como texto libre), para que la receta y las órdenes de "
                               "laboratorio los lean correctamente.")
                    st.markdown("**Ojo Derecho (OD)**")
                    ext1, ext2, ext3, ext4, ext5, ext6 = st.columns(6)
                    esf_od_ext = ext1.number_input("Esfera OD", step=0.25, format="%.2f", key="esf_od_ext")
                    cil_od_ext = ext2.number_input("Cilindro OD", step=0.25, format="%.2f", key="cil_od_ext", on_change=force_negative_cyl, args=("cil_od_ext",))
                    eje_od_ext = ext3.number_input("Eje OD", min_value=-5, max_value=180, step=5, key="eje_od_ext", on_change=wrap_eje, args=("eje_od_ext",))
                    av_od_ext = ext4.text_input("AV VL OD", key="av_od_ext",
                                                help="Agudeza visual de lejos.").upper()
                    av_cerca_od_ext = ext5.text_input("AV VP OD", key="av_cerca_od_ext",
                                                      help="Agudeza visual de cerca.").upper()
                    dp_od_ext = ext6.text_input("DP OD (mm)", key="dp_od_ext").upper()

                    st.markdown("**Ojo Izquierdo (OI)**")
                    ext7, ext8, ext9, ext10, ext11, ext12 = st.columns(6)
                    esf_oi_ext = ext7.number_input("Esfera OI", step=0.25, format="%.2f", key="esf_oi_ext")
                    cil_oi_ext = ext8.number_input("Cilindro OI", step=0.25, format="%.2f", key="cil_oi_ext", on_change=force_negative_cyl, args=("cil_oi_ext",))
                    eje_oi_ext = ext9.number_input("Eje OI", min_value=-5, max_value=180, step=5, key="eje_oi_ext", on_change=wrap_eje, args=("eje_oi_ext",))
                    av_oi_ext = ext10.text_input("AV VL OI", key="av_oi_ext",
                                                 help="Agudeza visual de lejos.").upper()
                    av_cerca_oi_ext = ext11.text_input("AV VP OI", key="av_cerca_oi_ext",
                                                       help="Agudeza visual de cerca.").upper()
                    dp_oi_ext = ext12.text_input("DP OI (mm)", key="dp_oi_ext").upper()
                    for _ojo_dp, _v_dp in (("OD", dp_od_ext), ("OI", dp_oi_ext)):
                        _prob_dp = problema_dnp(_v_dp)
                        if _prob_dp:
                            st.caption(f"⚠️ DP {_ojo_dp}: {_prob_dp}")

                    add_ext = st.number_input("Adición (ADD)", min_value=0.00, step=0.25, format="%.2f", key="add_ext")

                    rx_od_final_ext = build_rx_string(esf_od_ext, cil_od_ext, eje_od_ext)
                    rx_oi_final_ext = build_rx_string(esf_oi_ext, cil_oi_ext, eje_oi_ext)
                    # Sin DP queda vacía, no «N/A/N/A»: así se guardaban 16.
                    dp_ext_combined = dp_desde_dnp(dp_od_ext, dp_oi_ext)
                    historia = {
                        "rx_final_od": rx_od_final_ext, "rx_final_oi": rx_oi_final_ext,
                        "adicion": f"{add_ext:+.2f}" if add_ext > 0.0 else "",
                        "dp": dp_ext_combined, "observaciones": "FÓRMULA EXTERNA",
                        "av_od": av_od_ext, "av_oi": av_oi_ext,
                        "av_cerca_od": av_cerca_od_ext, "av_cerca_oi": av_cerca_oi_ext,
                    }
                else:
                    historia = {"rx_final_od": "N/A", "rx_final_oi": "N/A", "adicion": "", "dp": "", "observaciones": "NO APLICA RX"}

                tipo_gafas = st.selectbox("Formato de Impresión:", ["Lejos", "Cerca", "Adición (Bifocal/Progresivo)", "Dos Pares"])
                
                st.markdown("##### Montura y Descripción")
                origen_montura = st.pills("Selecciona la montura:", ["Montura de Vitrina", "Montura del Paciente", "No aplica"], default="Montura de Vitrina")
                
                desc_sug = "LENTES EN MONTURA DEL PACIENTE"
                selected_frame_code = None
                
                if origen_montura == "Montura de Vitrina":
                    # Antes había que teclear el código exacto. Con códigos
                    # como 'DZM110-55-18-140', o 'PC-008' y 'PC008' -- que son
                    # dos monturas distintas y solo cambian en el guion --
                    # acertar es una lotería. Y cuando no se encuentra, lo
                    # rápido es marcar "montura del paciente" y seguir: la
                    # venta queda sin enlazar, el stock no baja y la rotación
                    # nunca se puede medir. Por eso se elige de una lista.
                    _monturas_vitrina = [
                        q for q in (leer("el inventario", query_cached, "inventario") or [])
                        if str(q.get("categoria") or "").strip().lower() == "montura"
                        and str(q.get("estado") or "ACTIVO").upper() != "DESCONTINUADO"
                        and cantidad_inv(q.get("cantidad")) > 0]
                    _monturas_vitrina.sort(key=lambda q: (str(q.get("marca") or ""),
                                                          str(q.get("codigo") or "")))
                    def _al_elegir_montura():
                        """
                        Escribe la descripción de la factura al elegir la
                        montura.

                        Hace falta un callback: el campo de descripción
                        tiene `key`, y con `key` Streamlit ignora `value`
                        a partir del primer render. Pasarle el texto
                        calculado no servía de nada -- la descripción se
                        quedaba en "LENTES + MONTURA REF. " aunque se
                        eligiera una montura, y salía así en la factura
                        impresa si nadie la reescribía a mano.

                        Solo pisa lo que la propia app había puesto: si
                        alguien escribió su propia descripción, se
                        respeta.
                        """
                        _i = st.session_state.get("montura_vitrina_sel")
                        if _i is None:
                            return
                        _lista = [q for q in (query_cached("inventario") or [])
                                  if str(q.get("categoria") or "").strip().lower() == "montura"
                                  and str(q.get("estado") or "ACTIVO").upper() != "DESCONTINUADO"
                                  and cantidad_inv(q.get("cantidad")) > 0]
                        _lista.sort(key=lambda q: (str(q.get("marca") or ""),
                                                   str(q.get("codigo") or "")))
                        if _i >= len(_lista):
                            return
                        _m = _lista[_i]
                        _actual = str(st.session_state.get("desc_producto_input") or "").strip()
                        if _actual and not _actual.startswith("LENTES + MONTURA"):
                            return
                        st.session_state.desc_producto_input = (
                            f"LENTES + MONTURA {str(_m.get('marca') or '').upper()} "
                            f"REF. {_m.get('codigo','')}")

                    if not _monturas_vitrina:
                        st.warning("⚠️ No hay monturas con stock en el inventario. "
                                   "Regístralas en Inventario, o marca 'Montura del "
                                   "paciente' si no sale de la vitrina.")
                        desc_sug = "LENTES + MONTURA REF. "
                    else:
                        _idx_mv = st.selectbox(
                            "🔍 Montura de la vitrina",
                            range(len(_monturas_vitrina)), index=None,
                            format_func=lambda i: (
                                f"{_monturas_vitrina[i].get('codigo','')} · "
                                f"{str(_monturas_vitrina[i].get('marca') or '').upper()} · "
                                f"{str(_monturas_vitrina[i].get('descripcion') or '')[:40]} · "
                                f"${format_currency_co(_monturas_vitrina[i].get('precio_venta'))}"),
                            key="montura_vitrina_sel", on_change=_al_elegir_montura,
                            placeholder="Escribe el código, la marca o el color")
                        if _idx_mv is None:
                            desc_sug = "LENTES + MONTURA REF. "
                        else:
                            m_encontrada = _monturas_vitrina[_idx_mv]
                            selected_frame_code = str(m_encontrada.get("codigo") or "")
                            st.success(f"✅ {str(m_encontrada.get('marca') or '').upper()} · "
                                       f"{m_encontrada.get('descripcion','')} · "
                                       f"${format_currency_co(m_encontrada.get('precio_venta'))}")
                            desc_sug = (f"LENTES + MONTURA "
                                        f"{str(m_encontrada.get('marca') or '').upper()} "
                                        f"REF. {selected_frame_code}")
                            # Al facturar se descuenta también un estuche. Si no
                            # quedan, la venta sigue -- lo que no puede es
                            # enterarse nadie: antes el stock se iba a negativo
                            # en silencio.
                            _est_row = [q for q in (query_cached("inventario") or [])
                                        if str(q.get("codigo") or "").upper() == ESTUCHE_GENERICO]
                            if _est_row and cantidad_inv(_est_row[0].get("cantidad")) <= 0:
                                st.warning("📦 No quedan estuches en el inventario. "
                                           "La venta sigue, pero hay que reponerlos.")

                
                elif origen_montura == "No aplica":
                    desc_sug = "SERVICIO / OTRO (TRASPASO / SOLDADURA / PROVEEDOR)"
                
                desc_producto = st.text_input("Descripción final:", value=desc_sug, key="desc_producto_input").upper()
                
                c1, c2, c3 = st.columns(3)
                c1.text_input("Valor Subtotal ($)", key="subtotal_input", on_change=on_subtotal_change)
                c2.selectbox("Tipo Dcto", ["Sin Descuento", "Porcentaje (%)", "Valor Fijo ($)"], key="tipo_descuento_widget", on_change=on_tipo_descuento_change)
                c3.text_input("Dcto Aplicado", key="descuento_input", on_change=on_descuento_change)
                
                sub_val = parse_money_co(st.session_state.subtotal_input)
                abono_val = parse_money_co(st.session_state.abono_input)
                desc_val = parse_money_co(st.session_state.descuento_input)
                desc_calc = int((desc_val/100.0)*sub_val) if st.session_state.get("tipo_descuento_widget") == "Porcentaje (%)" else desc_val
                tot_neto = sub_val - desc_calc
                sal_pend = tot_neto - abono_val

                c4, c5, c6 = st.columns(3)
                c4.text_input("Abono Inicial ($)", key="abono_input", on_change=on_abono_change)
                metodo_pago = c5.selectbox("Método de Pago", METODOS_PAGO_VENTA)

                recargo_pct = 0.0
                recargo_valor = 0
                if metodo_pago in METODOS_PAGO_CON_RECARGO:
                    recargo_pct = c6.number_input(
                        f"% Recargo ({metodo_pago})", min_value=0.0, max_value=100.0,
                        step=0.5, format="%.2f", key="recargo_pct_input",
                        help="Comisión que cobra la plataforma por pagos a crédito/tarjeta. "
                             "Se calcula sobre el abono de hoy, no sobre el total de la factura."
                    )
                    recargo_valor = int(round(abono_val * (recargo_pct / 100.0)))
                    if recargo_valor > 0:
                        c6.caption(f"Comisión: ${format_currency_co(recargo_valor)} · "
                                   f"neto: ${format_currency_co(abono_val - recargo_valor)}")

                # El total a pagar NO se mostraba en ninguna parte. Se
                # calculaba, se guardaba y se imprimía en el PDF, pero en
                # pantalla solo estaba el saldo pendiente: quien cobraba
                # tenía que restar de cabeza, y si el descuento era un
                # porcentaje, calcular el porcentaje de cabeza. En una
                # pantalla cuyo único trabajo es cobrar, el total es lo
                # primero que tiene que verse.
                #
                # Los importes van con &#36; y no con '$': dentro de un
                # st.markdown, dos '$' se toman como delimitadores de
                # fórmula LaTeX y se comen el texto de en medio. La
                # entidad HTML se pinta igual y no la ve el parser.
                def _fila_dinero(etiqueta, valor, destacada=False, roja=False):
                    _peso = "700" if destacada else "400"
                    _tam = "1.25em" if destacada else "0.95em"
                    _fondo = "background:#f0f0f0;" if destacada else ""
                    # Rojo oscuro: el #e57373 de la marca sobre blanco no
                    # llega al contraste mínimo para leer una cifra (2,99).
                    _color = "#c62828" if roja else "#000000"
                    return (f'<div style="display:flex; justify-content:space-between; '
                            f'align-items:baseline; padding:{"10px" if destacada else "5px"} 14px; '
                            f'{_fondo}">'
                            f'<span style="font-size:0.9em; font-weight:{_peso}; color:#000000;">'
                            f'{etiqueta}</span>'
                            f'<span style="font-size:{_tam}; font-weight:{_peso}; color:{_color};">'
                            # El menos va DELANTE del signo de peso: "$-45.000"
                            # se lee mal y se confunde con un importe raro.
                            f'{"− " if valor < 0 else ""}'
                            f'&#36;{format_currency_co(abs(valor))}</span></div>')

                if sub_val <= 0:
                    st.caption("Escribe el subtotal para ver el total a pagar.")
                else:
                    _filas = [_fila_dinero("Subtotal", sub_val)]
                    if desc_calc > 0:
                        _filas.append(_fila_dinero("Descuento", -desc_calc))
                    _filas.append(_fila_dinero("TOTAL A PAGAR", tot_neto, destacada=True))
                    if abono_val > 0:
                        _filas.append(_fila_dinero("Abono de hoy", -abono_val))
                    # El saldo solo se pinta en rojo cuando queda algo por
                    # cobrar: un saldo en cero es una buena noticia, no un
                    # aviso.
                    _filas.append(_fila_dinero("Saldo pendiente", sal_pend,
                                               roja=(sal_pend > 0)))
                    st.markdown(
                        '<div style="border:1px solid #b0b0b0; border-radius:8px; '
                        'overflow:hidden; margin:10px 0 14px 0;">' + "".join(_filas) + "</div>",
                        unsafe_allow_html=True)
                    if sal_pend <= 0 and tot_neto > 0:
                        st.caption("✅ Queda pagada completa.")

                # Antes era texto libre ("3 días", "mañana"), que no se puede
                # ordenar ni comparar: no habia forma de saber que estaba
                # atrasado. Ahora es una fecha de verdad, con la que el
                # Control de Trabajos ya puede avisar.
                _modo_entrega = st.radio(
                    "Entrega", ["Con fecha", "Pendiente"], horizontal=True,
                    key="modo_entrega_sel")

                if _modo_entrega == "Pendiente":
                    fecha_entrega = ENTREGA_PENDIENTE
                    st.caption("Queda sin fecha acordada — para cuando el paciente "
                               "solo deja un abono pequeño. Se le pone fecha después "
                               "desde Control de Trabajos.")
                else:
                    # Un progresivo o un tallado tarda mas que un terminado, y
                    # el sabado cuenta como habil porque la optica abre; los
                    # festivos no, porque el laboratorio no trabaja.
                    _dias_prop = (DIAS_ENTREGA_TALLADO if tipo_gafas in FORMATOS_TALLADOS
                                  else DIAS_ENTREGA_NORMAL)
                    _fecha_prop = sumar_dias_habiles(
                        now_co().replace(tzinfo=None), _dias_prop).date()
                    ce1, ce2, ce3 = st.columns([2, 2, 2])
                    _dia_ent = ce1.date_input("Fecha de entrega", value=_fecha_prop,
                                              format="DD/MM/YYYY", key="dia_entrega_sel")
                    _hora_ent = ce2.selectbox("Hora", ["10:00 a. m.", "5:30 p. m.", "Otra hora"],
                                              key="hora_entrega_sel")
                    if _hora_ent == "Otra hora":
                        _h = ce3.time_input("¿A qué hora?", value=time(10, 0),
                                            step=1800, key="hora_entrega_otra")
                    else:
                        _h = time(10, 0) if _hora_ent.startswith("10") else time(17, 30)
                    fecha_entrega = f"{_dia_ent:%Y-%m-%d} {_h:%H:%M}"
                    st.caption(f"Se proponen **{_dias_prop} días hábiles** "
                               f"({'tallado o progresivo' if _dias_prop == DIAS_ENTREGA_TALLADO else 'trabajo terminado'}), "
                               f"contando el sábado y sin festivos. Cámbiala si hace falta.")

                # La altura focal iba al lado de «Entrega» y en el teléfono
                # quedaba metida entre el modo de entrega y su fecha. Va
                # después, en su propio renglón.
                col_af, _ = st.columns([1, 2])
                altura_focal = col_af.text_input("Alt. Focal (Opcional)", key="altura_focal_input",
                                                 on_change=on_altura_focal_change).upper()

                # Las observaciones de la factura son suyas, no de la historia
                # clinica. Antes el recuadro OBS del papel se llenaba con las
                # observaciones clinicas del paciente -- que son otra cosa, y
                # no tenian por que ir en un documento de cobro -- y no habia
                # ningun sitio donde escribir una nota de la venta.
                obs_factura = st.text_input(
                    "Observaciones de la factura (opcional)",
                    key="obs_factura_input",
                    placeholder="Lo que deba salir impreso en la factura").upper()
                st.caption("Sale en el recuadro OBS del papel. Es distinto de las "
                           "observaciones clínicas, que no se imprimen aquí.")

                with st.expander("Opcional: Detalles para Receta Clínica"):
                    col_rx1, col_rx2 = st.columns(2)
                    tipo_lente = col_rx1.selectbox("Tipo Lente", ["MONOFOCAL", "PROGRESIVO", "BIFOCAL INVISIBLE", "BIFOCAL FLAT TOP", "OCUPACIONAL", "DOS PARES"])
                    filtro = col_rx1.selectbox("Filtro", ["SIN FILTRO", "ANTIRREFLEJO", "FOTOSENSIBLE", "ANTIRREFLEJO + FOTOSENSIBLE"])
                    uso = col_rx2.selectbox("Uso", ["PERMANENTE", "PROLONGADO", "ESFUERZO VISUAL", "PROTECCIÓN"])
                    prox_control = col_rx2.text_input("Próximo Control").upper()
                    # Sin 'key': el valor viene de la fórmula de arriba, y con
                    # key Streamlit ignoraría el value y estos campos nunca se
                    # enterarían de lo que se escribió en la fórmula externa.
                    av_od = col_rx1.text_input(
                        "AV VL OD", value=historia.get("av_od") or AV_LEJOS_DEFECTO).upper()
                    av_oi = col_rx2.text_input(
                        "AV VL OI", value=historia.get("av_oi") or AV_LEJOS_DEFECTO).upper()
                    av_cerca_od = col_rx1.text_input(
                        "AV VP OD", value=historia.get("av_cerca_od") or AV_CERCA_DEFECTO).upper()
                    av_cerca_oi = col_rx2.text_input(
                        "AV VP OI", value=historia.get("av_cerca_oi") or AV_CERCA_DEFECTO).upper()
                    detalles_rx = {"tipo_lente": tipo_lente, "filtro": filtro, "uso": uso, "prox_control": prox_control,
                                    "av_od": av_od, "av_oi": av_oi, "av_cerca_od": av_cerca_od, "av_cerca_oi": av_cerca_oi}
                
                st.divider()

                # Lentes formulados facturados sin fórmula: la orden de
                # laboratorio sale en blanco y toca llamar a preguntar.
                # Pasó con las facturas 5462, 5507, 5526 y 5538, todas
                # con "No aplica" marcado y "LENTES ..." en la
                # descripción. Se avisa pero NO se bloquea: hay trabajos
                # legítimos sin fórmula (traspasos, monturas sueltas,
                # soldaduras), y el aviso es para que se vea, no para
                # frenar la caja.
                _desc_mayus = str(desc_producto or "").upper()
                _menciona_lentes = any(p in _desc_mayus for p in
                                       ("LENTE", "PROGRESIV", "BIFOCAL", "MONOFOCAL"))
                # "No aplica" no deja la fórmula vacía: la deja en el
                # texto "N/A". Comprobar solo que no esté vacía daba esa
                # cadena por fórmula buena.
                if _menciona_lentes and not tiene_formula(historia) \
                        and "TRASPASO" not in _desc_mayus:
                    st.error("⚠️ La descripción habla de lentes, pero esta factura no "
                             "lleva fórmula: la orden de laboratorio saldría en blanco. "
                             "Revisa el **Origen de los Lentes** de arriba. Si de verdad "
                             "no necesita fórmula (un traspaso, una montura suelta), "
                             "puedes seguir igual.")

                # Lo que le falta a la orden del laboratorio, dicho justo
                # encima del botón. No frena la caja.
                _dnp_faltan_v = (falta_dnp(*dnp_de(historia.get("dp")))
                                 if tiene_formula(historia) else [])
                if _dnp_faltan_v:
                    st.warning(f"⚠️ **Falta la DP de {' y '.join(_dnp_faltan_v)}**: la orden "
                               f"del laboratorio saldría sin ella.")
                # La altura focal se puede anotar después (en Control de
                # Trabajos), así que no frena la factura; pero el aviso sale
                # siempre, para que no se despida al paciente sin tomarla.
                _falta_altura = (necesita_altura_focal(tipo_gafas, origen_rx == "Fórmula Externa",
                                                       historia.get("adicion"))
                                 and not altura_focal.strip())
                if _falta_altura:
                    st.warning("👓 **Recuerda tomar la altura focal**: esta fórmula lleva "
                               "adición. Si no la anotas ahora, se puede poner después en "
                               "🔬 Control de Trabajos, antes de enviarla al laboratorio.")

                col_btn1, col_btn2 = st.columns([1, 1])
                # Sin origen de Rx no se factura: ver el aviso de arriba.
                btn_generar_paquete = col_btn1.button(
                    "📄 Generar Factura y Órdenes", type="primary",
                    use_container_width=True,
                    disabled=factura_existe or origen_rx is None)
                btn_generar_rx = col_btn2.button("👁️ Generar Receta Clínica", use_container_width=True)
                
                if btn_generar_paquete:
                    if not desc_producto or sub_val == 0 or not titular_nombre or not titular_doc:
                        st.warning("⚠️ Debes rellenar la descripción, el subtotal y los datos del titular válidos.")
                    elif desc_calc > sub_val:
                        st.warning("⚠️ El descuento no puede ser mayor que el subtotal.")
                    elif abono_val > tot_neto:
                        # El '$' va escapado: dos sin escapar en el mismo
                        # texto los toma Streamlit como delimitadores de
                        # fórmula LaTeX y se come lo que hay en medio.
                        st.warning(f"⚠️ El abono (\\${format_currency_co(abono_val)}) no puede ser mayor que el total "
                                   f"a pagar (\\${format_currency_co(tot_neto)}). Revisa los valores.")
                    else:
                        venta_data = {
                            "numero_factura": num_factura, "titular_nombre": titular_nombre, "titular_doc": titular_doc, "titular_tel": titular_tel,
                            "descripcion": desc_producto, "subtotal": sub_val, "descuento": desc_calc, "total": tot_neto, 
                            "abono": abono_val, "saldo": sal_pend, "fecha_entrega": fecha_entrega, "altura_focal": altura_focal,
                            "metodo_pago": metodo_pago,
                            # La AV va aquí para que el PDF imprima exactamente lo
                            # mismo que se guarda en la base: es el dato que el
                            # usuario acabó de escribir en el expander, no el que
                            # traía la historia clínica.
                            "av_od": detalles_rx.get("av_od", ""), "av_oi": detalles_rx.get("av_oi", ""),
                            "av_cerca_od": detalles_rx.get("av_cerca_od", ""),
                            "av_cerca_oi": detalles_rx.get("av_cerca_oi", ""),
                            # El recuadro OBS del papel sale de AQUÍ.
                            #
                            # Cuando se separó la observación de la factura de
                            # la observación clínica, el PDF pasó a leerla de
                            # la venta y se añadió el campo donde escribirla,
                            # pero este diccionario -- que es lo único que ve
                            # el PDF de una factura recién hecha -- se quedó
                            # sin ella. Se guardaba bien en la base y salía
                            # bien al reimprimir, donde la venta se vuelve a
                            # leer de la base; lo que salía en blanco era
                            # justo el papel que se entrega en el momento.
                            "observaciones": obs_factura,
                        }
                        # Se calcula antes del insert para poder persistir la
                        # fórmula usada en la venta (ya no vive solo en el PDF).
                        hist_factura = procesar_historia_factura(historia, tipo_gafas)
                        # Si el guardado falla NO se puede seguir. Antes el
                        # except solo pintaba un st.error y el código seguía
                        # de largo: armaba el PDF, decía "Venta registrada"
                        # y el st.rerun() de abajo borraba el error antes de
                        # que nadie lo leyera. Resultado medido en una
                        # prueba con la base caída: factura impresa y
                        # entregada al cliente, y ni una fila en la base.
                        venta_guardada = False
                        try:
                            supabase.table("ventas_facturacion").insert({
                                "numero_factura": num_factura, "paciente_documento": paciente['documento'], "titular_nombre": titular_nombre,
                                "titular_doc": titular_doc, "titular_tel": titular_tel, "descripcion": desc_producto, "subtotal": sub_val,
                                "descuento": desc_calc, "total": tot_neto, "abono": abono_val, "saldo": sal_pend,
                                "fecha_entrega": fecha_entrega, "altura_focal": altura_focal, "metodo_pago": metodo_pago,
                                "estado": "ACTIVA", "estado_lab": "Pendiente de enviar", "fecha_venta": now_co().isoformat(),
                                **({"observaciones": obs_factura} if _hay_obs_factura else {}),
                                "rx_final_od": hist_factura.get("rx_final_od", ""), "rx_final_oi": hist_factura.get("rx_final_oi", ""),
                                "adicion": hist_factura.get("adicion", ""), "dp": hist_factura.get("dp", ""),
                                "av_od": detalles_rx.get("av_od", ""), "av_oi": detalles_rx.get("av_oi", ""),
                                "av_cerca_od": detalles_rx.get("av_cerca_od", ""), "av_cerca_oi": detalles_rx.get("av_cerca_oi", ""),
                                "origen_rx": origen_rx,
                                # La migración rellenó 'tipo_venta' en todo el
                                # histórico, pero el insert nunca lo escribía:
                                # cada venta nueva entraba con la columna en
                                # blanco y el relleno se quedaba congelado en
                                # la fecha de la migración.
                                "tipo_venta": "GAFAS",
                                "montura_codigo": selected_frame_code if (origen_montura == "Montura de Vitrina" and selected_frame_code) else None,
                                "recargo_pct": recargo_pct if recargo_pct > 0 else None,
                                "recargo_valor": recargo_valor,
                            }).execute()
                            venta_guardada = True
                            # Sin esto, la siguiente factura nace bloqueada.
                            # El número que se propone sale de
                            # _max_numero_factura_real(), que está en caché 45
                            # segundos, pero el aviso de "ya existe" consulta
                            # la base EN VIVO: durante casi un minuto se
                            # proponía el número que acababa de usarse, salía
                            # el error y el botón de generar quedaba
                            # deshabilitado. Facturar dos veces seguidas
                            # obligaba a esperar o a cambiar el número a mano.
                            limpiar_cache_datos()

                            if origen_montura == "Montura de Vitrina" and selected_frame_code:
                                # El estuche se frenaba en nada: sin control de
                                # cero, un estuche de más en la factura dejaba
                                # el stock en -1 y de ahí para abajo.
                                for _cod_mov in (selected_frame_code, ESTUCHE_GENERICO):
                                    _ok_mov, _, _aviso_mov = mover_inventario(
                                        _cod_mov, -1, "Venta de gafas",
                                        factura=num_factura)
                                    if _aviso_mov:
                                        st.warning(f"📦 {_aviso_mov}")
                        except Exception as e:
                            if venta_guardada:
                                # La factura SÍ quedó guardada; lo que falló
                                # fue el descuento de inventario. No se
                                # frena la venta por eso, pero hay que
                                # avisarlo para cuadrar el stock a mano.
                                st.warning(f"📦 La factura quedó guardada, pero no se pudo "
                                           f"descontar la montura del inventario: {e}")
                            else:
                                st.error(f"❌ **La factura NO se guardó.** No se generó ningún "
                                         f"documento: no se puede entregar una factura impresa "
                                         f"que no existe en la base. Revisa la conexión y vuelve "
                                         f"a pulsar «Generar Factura y Órdenes» — los datos del "
                                         f"formulario siguen aquí.\n\nDetalle técnico: {e}")

                        if venta_guardada and origen_rx == "Fórmula Externa":
                            # La fórmula que trae el paciente de otra parte se
                            # tecleaba aquí, salía impresa y se guardaba en la
                            # VENTA... y ahí se quedaba. El historial clínico
                            # del paciente no se enteraba, así que la próxima
                            # vez no aparecía por ningún lado: ni en su ficha,
                            # ni en la tabla de evolución, ni al teclear su
                            # documento en Consultorio. Es una graduación suya
                            # y cuenta igual que las demás.
                            #
                            # Se guarda la fórmula TAL COMO VINO en el papel,
                            # no la que se imprime. No es lo mismo: cuando la
                            # factura se imprime en formato "Cerca",
                            # procesar_historia_factura() le suma la adición a
                            # la esfera y deja la adición en blanco. Guardar
                            # eso en la historia sería apuntar la fórmula de
                            # cerca como si fuera la del paciente, y perder su
                            # adición por el camino.
                            try:
                                _dp_ext = historia.get("dp") or ""
                                # "N/A/N/A" es lo que sale cuando no se anotó
                                # ninguna DP: en la historia es ruido.
                                if set(_dp_ext.split("/")) <= {"N/A", ""}:
                                    _dp_ext = ""
                                _od_ext = historia.get("rx_final_od") or ""
                                _oi_ext = historia.get("rx_final_oi") or ""
                                if (_od_ext and _od_ext != "N/A") or (_oi_ext and _oi_ext != "N/A"):
                                    supabase.table("historias_clinicas").insert({
                                        "paciente_documento": paciente["documento"],
                                        "fecha": now_co().isoformat(),
                                        "motivo_consulta": "FÓRMULA EXTERNA",
                                        "rx_final_od": _od_ext,
                                        "rx_final_oi": _oi_ext,
                                        "adicion": historia.get("adicion") or "",
                                        "dp": _dp_ext,
                                        # Queda dicho de dónde salió y con qué
                                        # factura, para que nadie la confunda
                                        # con una refracción hecha aquí.
                                        "observaciones": (
                                            f"FÓRMULA EXTERNA, traída por el paciente. "
                                            f"Registrada al facturar N° {num_factura}. "
                                            f"No es una refracción tomada en la óptica."),
                                        "origen": "ACTUAL",
                                        "pendiente_revisar": False,
                                    }).execute()
                                    limpiar_cache_datos()
                                    # Nada de st.info aquí: unas líneas más
                                    # abajo hay un st.rerun() que se lo lleva
                                    # por delante antes de que nadie lo lea.
                                    # Es el mismo tropiezo que ya está
                                    # documentado más arriba con el error de
                                    # guardado. El aviso viaja en el mensaje
                                    # de éxito, que sí sobrevive al rerun.
                                    st.session_state.aviso_rx_externa_guardada = True
                            except Exception as e:
                                # La factura ya está guardada y hay que poder
                                # entregarla. Esto se avisa, no se frena.
                                st.warning(f"⚠️ La factura quedó bien, pero la fórmula externa "
                                           f"NO se pudo guardar en el historial del paciente. "
                                           f"Apúntala a mano en Consultorio.\n\nDetalle: {e}")

                        if venta_guardada:
                            pdf = FPDFLegible(orientation="P", unit="mm", format="Letter")
                            pdf.set_compression(True)
                            pdf.add_page(); dibujar_media_carta(pdf, paciente, hist_factura, venta_data, "COPIA CLIENTE")
                            pdf.add_page(); dibujar_media_carta(pdf, paciente, hist_factura, venta_data, "COPIA ÓPTICA / CAJA")

                            if tipo_gafas == "Dos Pares":
                                h_lejos = historia.copy(); h_lejos['adicion'] = ""
                                pdf.add_page(); dibujar_orden_laboratorio(pdf, paciente, h_lejos, venta_data, "DOS PARES - LEJOS")
                                h_cerca = historia.copy()
                                h_cerca['rx_final_od'] = get_cerca_rx(historia.get('rx_final_od'), historia.get('adicion'))
                                h_cerca['rx_final_oi'] = get_cerca_rx(historia.get('rx_final_oi'), historia.get('adicion')); h_cerca['adicion'] = ""
                                pdf.add_page(); dibujar_orden_laboratorio(pdf, paciente, h_cerca, venta_data, "DOS PARES - CERCA")
                            else:
                                pdf.add_page(); dibujar_orden_laboratorio(pdf, paciente, hist_factura, venta_data, tipo_gafas.upper())

                            pdf_bytes = bytes(pdf.output())
                            _toast = f"Venta registrada. Factura #{num_factura}"
                            if st.session_state.pop("aviso_rx_externa_guardada", False):
                                _toast += (" · La fórmula externa quedó también en el "
                                           "historial del paciente.")
                            st.session_state.global_toast = _toast
                            # Se guarda el PDF y se limpia TODO el formulario (volviendo
                            # a la pantalla inicial de Nueva Venta) en vez de dejarlo
                            # embebido en pantalla indefinidamente. La búsqueda de
                            # cédula es la que controla si se muestra el resto del
                            # formulario -- limpiarla oculta todo lo demás de una vez.
                            # Las mismas dos copias, en HTML, para poder
                            # imprimirlas desde el navegador sin descargar nada.
                            # El PDF se conserva: es el que se archiva y el que
                            # se manda por WhatsApp.
                            st.session_state.ultima_venta_pdfs = {
                                "numero_factura": num_factura, "pdf_bytes": pdf_bytes,
                                "falta_altura": _falta_altura,
                            }
                            st.session_state.trigger_clear_venta_busqueda = True
                            st.session_state.trigger_clear_factura = True
                            st.rerun()

                if btn_generar_rx:
                    pdf_rx = FPDFLegible(orientation="P", unit="mm", format="Letter")
                    pdf_rx.set_compression(True); pdf_rx.add_page()
                    dibujar_prescripcion_clinica(pdf_rx, paciente, historia, detalles_rx)
                    pdf_bytes_rx = bytes(pdf_rx.output())
                    st.toast("¡Receta clínica generada!", icon="🎉", duration=3)
                    st.download_button(
                        label="📥 Descargar Receta Clínica",
                        data=pdf_bytes_rx,
                        file_name=f"Receta_{paciente['documento']}.pdf",
                        mime="application/pdf"
                    )
                    b64_rx = base64.b64encode(pdf_bytes_rx).decode("utf-8")
                    st.markdown(
                        f"""
                        <iframe src="data:application/pdf;base64,{b64_rx}" 
                                width="100%" height="600px" 
                                style="border: none;"
                                sandbox="allow-scripts allow-same-origin allow-modals">
                            <p style="color:#000000;">Tu navegador no puede mostrar el PDF. 
                            <a href="data:application/pdf;base64,{b64_rx}" download="Receta_{paciente['documento']}.pdf">Descárgalo aquí</a>.</p>
                        </iframe>
                        """,
                        unsafe_allow_html=True
                    )

    with tab_menor:
        st.markdown("### 🧦 Registrar Venta Menor")
        st.caption("Para artículos sueltos que no requieren una factura completa: "
                   "cordones, líquidos de limpieza, tornillos, plaquetas, etc. "
                   "Se registra como pagada de inmediato y entra al cuadre de caja del día.")

        # Lo que se vende aquí -- cordones, líquidos, estuches -- SÍ está en
        # el inventario, pero la venta menor nunca lo descontaba: la
        # descripción era texto libre sin ningún vínculo con el catálogo.
        # Y la alerta de stock de la barra lateral excluye las monturas y
        # vigila justo estas categorías, así que estaba vigilando unas
        # existencias que no bajaban solas nunca.
        #
        # El selector va FUERA del form: dentro de un st.form elegir no
        # refresca nada, y la descripción y el precio no podrían rellenarse
        # hasta después de guardar.
        # Las monturas entran aqui tambien: a veces se vende solo la
        # montura y no hace falta una factura numerada. Antes estaban
        # excluidas a proposito y habia que hacer la venta completa.
        _inv_menor = [q for q in (leer("el inventario", query_cached, "inventario") or [])
                      if str(q.get("estado") or "ACTIVO").upper() != "DESCONTINUADO"]
        _inv_menor.sort(key=lambda q: (str(q.get("marca") or ""), str(q.get("codigo") or "")))

        def _al_elegir_producto_menor():
            _i = st.session_state.get("venta_menor_prod_sel")
            if _i is None:
                return
            _q = _inv_menor[_i]
            st.session_state.desc_menor_input = (
                f"{str(_q.get('marca') or '').upper()} "
                f"{str(_q.get('descripcion') or '').upper()}").strip()
            st.session_state.valor_menor_input = cantidad_inv(_q.get("precio_venta"))

        _idx_pm = None
        if _inv_menor:
            _idx_pm = st.selectbox(
                "¿Sale del inventario?", range(len(_inv_menor)), index=None,
                format_func=lambda i: (
                    f"{_inv_menor[i].get('codigo','')} · "
                    f"{str(_inv_menor[i].get('marca') or '').upper()} · "
                    f"{str(_inv_menor[i].get('descripcion') or '')[:32]} · "
                    f"stock {cantidad_inv(_inv_menor[i].get('cantidad'))}"),
                key="venta_menor_prod_sel", on_change=_al_elegir_producto_menor,
                placeholder="Opcional — elígelo y se descuenta solo al guardar")
            # Debajo y no en un «?»: en un campo a todo el ancho el «?»
            # quedaba al otro extremo de la pantalla y nadie lo veía.
            st.caption("Si eliges un producto, se rellenan la descripción y el "
                       "precio, y al guardar baja su stock. Déjalo vacío para "
                       "cobrar algo que no está en el inventario.")
            if _idx_pm is not None:
                _stock_pm = cantidad_inv(_inv_menor[_idx_pm].get("cantidad"))
                if _stock_pm <= 0:
                    st.warning("📦 De este producto no queda ninguno en el "
                               "inventario. La venta se registra igual, pero "
                               "el stock no bajará de cero.")

        # El método de pago vive FUERA del form: dentro de un st.form, los
        # widgets no reaccionan hasta el submit, así que el campo de %
        # recargo no podría aparecer/desaparecer según lo que se elija aquí.
        # Va ANTES del form: después del botón «Registrar Venta», quien
        # llenaba de arriba abajo registraba sin haber elegido el pago.
        metodo_menor = st.selectbox("Método de Pago", METODOS_PAGO_VENTA, key="metodo_menor_sel")
        recargo_pct_menor = 0.0
        if metodo_menor in METODOS_PAGO_CON_RECARGO:
            recargo_pct_menor = st.number_input(
                f"% Recargo ({metodo_menor})", min_value=0.0, max_value=100.0,
                step=0.5, format="%.2f", key="recargo_pct_menor_input"
            )

        with st.form("form_venta_menor"):
            fm1, fm2, fm3 = st.columns([3, 1, 1])
            with fm1:
                desc_menor = st.text_input("Descripción del artículo", placeholder="Ej: Cordón, Líquido limpiador", key="desc_menor_input").upper()
            with fm2:
                cantidad_menor = st.number_input("Cantidad", min_value=1, value=1, step=1, key="cantidad_menor_input")
            with fm3:
                valor_unit_menor = st.number_input("Valor unitario ($)", min_value=0, step=1000, value=0, key="valor_menor_input")
            guardar_menor = st.form_submit_button("💾 Registrar Venta", type="primary", use_container_width=True)

        # Antes de guardar, un resumen para confirmar. La venta menor se
        # corregía mucho y enseguida: 10 de 11 correcciones, en menos de 2
        # horas. Dentro de un st.form nada reacciona hasta guardar, así que
        # no había forma de ver «se guardará $X» antes. Ahora el botón del
        # form solo prepara la venta; registrarla es el «Sí» del resumen.
        if guardar_menor:
            if not desc_menor or valor_unit_menor <= 0:
                st.warning("⚠️ Ingresa una descripción y un valor válidos.")
                st.session_state.pop("venta_menor_pendiente", None)
            else:
                # El producto se guarda por su código, no por su posición
                # en la lista: entre un clic y otro la lista puede cambiar.
                st.session_state.venta_menor_pendiente = {
                    "desc": desc_menor, "cantidad": int(cantidad_menor),
                    "valor": int(valor_unit_menor),
                    "codigo": (str(_inv_menor[_idx_pm].get("codigo") or "")
                               if _idx_pm is not None else None),
                }

        _pend_m = st.session_state.get("venta_menor_pendiente")
        if _pend_m:
            _tot_pm = _pend_m["valor"] * _pend_m["cantidad"]
            _rec_pm = int(round(_tot_pm * (recargo_pct_menor / 100.0)))
            with st.container(border=True, key="confirmar_venta_menor"):
                st.markdown("**¿Registro esta venta?**")
                st.markdown(
                    f"**{_pend_m['desc']}**"
                    + (f" × {_pend_m['cantidad']}" if _pend_m["cantidad"] > 1 else "")
                    + f" · **${format_currency_co(_tot_pm)}**"
                    + (f" ({_pend_m['cantidad']} × ${format_currency_co(_pend_m['valor'])})"
                       if _pend_m["cantidad"] > 1 else "")
                    + f" · {metodo_menor}"
                    + (f" · comisión ${format_currency_co(_rec_pm)}" if _rec_pm else ""))
                if _pend_m.get("codigo"):
                    st.caption(f"📦 Baja {_pend_m['cantidad']} del stock de {_pend_m['codigo']}.")
                _cm1, _cm2 = st.columns(2)
                _si_menor = _cm1.button("✅ Sí, registrar", type="primary",
                                        use_container_width=True, key="venta_menor_si")
                if _cm2.button("✏️ Corregir", use_container_width=True, key="venta_menor_corregir"):
                    st.session_state.pop("venta_menor_pendiente", None)
                    st.rerun()
            if _si_menor:
                desc_menor = _pend_m["desc"]
                cantidad_menor = _pend_m["cantidad"]
                valor_unit_menor = _pend_m["valor"]
                _idx_pm = next((i for i, q in enumerate(_inv_menor)
                                if _pend_m.get("codigo")
                                and str(q.get("codigo") or "") == _pend_m["codigo"]), None)
                total_menor = int(valor_unit_menor) * int(cantidad_menor)
                recargo_valor_menor = int(round(total_menor * (recargo_pct_menor / 100.0)))
                # Prefijo "MEN-" + timestamp con microsegundos: identificador
                # único sin necesitar consultar la BD primero. No es una
                # factura formal, así que no ocupa la numeración real.
                num_menor = f"MEN-{now_co().strftime('%Y%m%d%H%M%S%f')}"
                desc_final = desc_menor if cantidad_menor == 1 else f"{desc_menor} x{int(cantidad_menor)}"
                supabase.table("ventas_facturacion").insert({
                    "numero_factura": num_menor,
                    "paciente_documento": "",
                    "titular_nombre": "VENTA MENOR",
                    "titular_doc": "", "titular_tel": "",
                    "descripcion": desc_final,
                    "subtotal": total_menor, "descuento": 0, "total": total_menor,
                    "abono": total_menor, "saldo": 0,
                    "fecha_entrega": "", "altura_focal": "",
                    "metodo_pago": metodo_menor, "estado": "ACTIVA",
                    "estado_lab": "Entregado",
                    "fecha_venta": now_co().isoformat(),
                    "laboratorio": "", "origen": "ACTUAL",
                    "tipo_venta": "MENOR",
                    "recargo_pct": recargo_pct_menor if recargo_pct_menor > 0 else None,
                    "recargo_valor": recargo_valor_menor,
                }).execute()
                _msg_menor = (f"Venta menor registrada: {desc_final} — "
                              f"${format_currency_co(total_menor)}")
                if _idx_pm is not None:
                    _prod_pm = _inv_menor[_idx_pm]
                    _cod_pm = str(_prod_pm.get("codigo") or "")
                    _ok_pm, _nueva_pm, _aviso_pm = mover_inventario(
                        _cod_pm, -int(cantidad_menor), "Venta menor",
                        factura=num_menor)
                    if _ok_pm and _nueva_pm is not None:
                        _msg_menor += f" · stock de {_cod_pm}: {_nueva_pm}"
                    if _aviso_pm:
                        st.session_state.global_toast_icon = "⚠️"
                        _msg_menor += f" · {_aviso_pm}"

                    # Una montura sale con su estuche, igual que en la venta
                    # completa. Solo si el estuche existe en el inventario y
                    # queda alguno: si no hay, la venta se registra igual y no
                    # se inventa un movimiento.
                    _es_montura_pm = (str(_prod_pm.get("categoria") or "")
                                      .strip().lower() == "montura")
                    if _es_montura_pm:
                        _estuche = next(
                            (q for q in (query_cached("inventario") or [])
                             if str(q.get("codigo") or "").upper() == ESTUCHE_GENERICO
                             and cantidad_inv(q.get("cantidad")) > 0), None)
                        if _estuche:
                            _ok_es, _nueva_es, _ = mover_inventario(
                                ESTUCHE_GENERICO, -int(cantidad_menor),
                                "Venta menor", factura=num_menor)
                            if _ok_es and _nueva_es is not None:
                                _msg_menor += f" · estuches: {_nueva_es}"
                st.session_state.global_toast = _msg_menor
                st.session_state.trigger_clear_venta_menor = True
                st.rerun()

        st.divider()
        st.markdown("#### 🧾 Ventas menores de hoy")
        hoy_str = now_co().strftime("%Y-%m-%d")
        ventas_menores_hoy = leer(
            "las ventas menores de hoy", consulta, "ventas_facturacion",
            (("like", "numero_factura", "MEN-%"),
             ("gte", "fecha_venta", f"{hoy_str}T00:00:00-05:00"),
             ("lte", "fecha_venta", f"{hoy_str}T23:59:59-05:00")),
            orden=("fecha_venta", True))

        if ventas_menores_hoy:
            total_dia_menor = sum(v.get("total", 0) for v in ventas_menores_hoy)
            st.caption(f"**{len(ventas_menores_hoy)}**{pl(len(ventas_menores_hoy), ' venta(s) menor(es)')} hoy · Total: **${format_currency_co(total_dia_menor)}**")
            for vm in ventas_menores_hoy:
                hora = hora_co(vm.get("fecha_venta"))
                with st.container(border=True):
                    vc1, vc2, vc3 = st.columns([1, 3, 1])
                    vc1.markdown(f"**🕐 {hora}**")
                    vc2.markdown(vm.get("descripcion", ""))
                    vc3.markdown(f"**${format_currency_co(vm.get('total', 0))}** · {vm.get('metodo_pago','')}")
        else:
            st.info("Todavía no hay ventas menores registradas hoy.")

    with tab_recaudo:
        st.markdown("### 💵 Recaudar Saldo y Cambiar Estado a Entregado")
        fac_search = st.text_input("Escribe el N° de Factura o Cédula a buscar:", key="fac_search_input").upper()
        if fac_search:
            # Cubre tanto factura corta ("2385") como formato legado completo
            cond_factura = filtro_busqueda_factura(fac_search)
            filtro_or = ",".join(cond_factura + [f"paciente_documento.eq.{fac_search}"])
            # Primero buscamos la factura SIN filtrar por saldo, para detectar si ya está pagada
            # Con caché: se leía en cada clic mientras se registraba el
            # cobro. Guardarlo refresca la tabla.
            res_cualquier = SimpleNamespace(data=consulta(
                "ventas_facturacion", (("or", "", filtro_or), ("neq", "estado", "ANULADA")),
                orden=("fecha_venta", True))[:1])
            # Ordenada: al buscar por cédula un paciente puede tener varias
            # facturas con saldo, y sin orden explícito PostgREST devolvía
            # cualquiera de ellas como "la" factura a recaudar.
            res_saldo = SimpleNamespace(data=consulta(
                "ventas_facturacion",
                (("or", "", filtro_or), ("gt", "saldo", 0), ("neq", "estado", "ANULADA")),
                orden=("fecha_venta", True)))

            if res_cualquier.data and not res_saldo.data:
                # Factura encontrada pero saldo = 0 → ya está pagada
                fac_pagada = res_cualquier.data[0]
                st.success(f"✅ La Factura N° **{formatear_numero_factura_display(fac_pagada['numero_factura'])}** de **{fac_pagada['titular_nombre']}** ya se encuentra **cancelada en su totalidad** (Total: ${format_currency_co(int(fac_pagada.get('total', 0)))}). No tiene saldo pendiente.")
            elif res_saldo.data:
                if len(res_saldo.data) > 1:
                    # Normalmente ocurre al buscar por cédula: el paciente
                    # tiene más de una factura con saldo. Se recauda sobre la
                    # más reciente, pero hay que decirlo en pantalla para que
                    # no se abone sin saberlo a una factura distinta.
                    pendientes_txt = " · ".join(
                        f"N° {formatear_numero_factura_display(c.get('numero_factura'))} "
                        f"(${format_currency_co(int(c.get('saldo', 0)))})"
                        for c in res_saldo.data
                    )
                    st.warning(
                        f"⚠️ Esta búsqueda tiene **{len(res_saldo.data)} facturas con saldo pendiente**: "
                        f"{pendientes_txt}. Abajo se está trabajando sobre la **más reciente**; "
                        "para abonar a otra, busca directamente por su número de factura."
                    )
                fac_pen = res_saldo.data[0]
                saldo_actual_int = int(fac_pen['saldo'])
                st.info(f"📌 Factura N° **{formatear_numero_factura_display(fac_pen['numero_factura'])}** | Paciente: **{fac_pen['titular_nombre']}** | Estado Actual: `{fac_pen.get('estado_lab', 'Pendiente')}`")
                st.warning(f"**Saldo Pendiente Actual:** ${format_currency_co(saldo_actual_int)}")
                
                if st.session_state.last_fac_search != fac_pen['numero_factura']:
                    st.session_state.monto_rec_input = format_currency_co(saldo_actual_int)
                    st.session_state.last_fac_search = fac_pen['numero_factura']

                col_rec1, col_rec2, col_rec3 = st.columns(3)
                with col_rec1:
                    monto_rec = parse_money_co(st.text_input("Monto a Abonar/Liquidar ($)", key="monto_rec_input", on_change=on_monto_rec_change))
                with col_rec2:
                    metodo_rec = st.selectbox("Método del Cobro", METODOS_PAGO_VENTA, key="met_rec")
                with col_rec3:
                    estados_posibles = ["Pendiente de enviar", "En Laboratorio", "Recibido en Óptica", "Entregado"]
                    nuevo_est_recaudo = st.selectbox("Nuevo Estado de la Factura", estados_posibles, index=3)

                recargo_pct_rec = 0.0
                recargo_valor_rec = 0
                if metodo_rec in METODOS_PAGO_CON_RECARGO:
                    col_rg1, col_rg2 = st.columns(2)
                    recargo_pct_rec = col_rg1.number_input(
                        f"% Recargo ({metodo_rec})", min_value=0.0, max_value=100.0,
                        step=0.5, format="%.2f", key="recargo_pct_rec_input"
                    )
                    recargo_valor_rec = int(round(monto_rec * (recargo_pct_rec / 100.0)))
                    if recargo_valor_rec > 0:
                        col_rg2.caption(f"Comisión: ${format_currency_co(recargo_valor_rec)} · "
                                        f"neto: ${format_currency_co(monto_rec - recargo_valor_rec)}")

                st.write("")
                if st.button("✅ Registrar Pago y Actualizar Estado", type="primary", use_container_width=True):
                    if monto_rec <= 0: st.error("⚠️ Debes digitar un monto mayor a cero.")
                    elif monto_rec > saldo_actual_int: st.error(f"⚠️ El monto supera el saldo pendiente de ${format_currency_co(saldo_actual_int)}.")
                    else:
                        nuevo_saldo = saldo_actual_int - monto_rec
                        nuevo_abono = int(fac_pen['abono']) + monto_rec
                        supabase.table("ventas_facturacion").update({
                            "saldo": nuevo_saldo, 
                            "abono": nuevo_abono, 
                            "estado_lab": nuevo_est_recaudo,
                            **sello_auditoria(),
                        }).eq("numero_factura", fac_pen["numero_factura"]).execute()
                        
                        supabase.table("pagos_saldos").insert({
                            "numero_factura": fac_pen['numero_factura'], 
                            "paciente_documento": fac_pen['paciente_documento'], 
                            "monto_pagado": monto_rec, 
                            "metodo_pago": metodo_rec, 
                            "recargo_pct": recargo_pct_rec if recargo_pct_rec > 0 else None,
                            "recargo_valor": recargo_valor_rec,
                            "fecha_pago": now_co().isoformat(),
                            "recibido_por": st.session_state.get("user_info", {}).get("nombre", "Desconocido"),
                        }).execute()
                        
                        st.session_state.global_toast = f"Pago registrado. Nuevo saldo: ${format_currency_co(nuevo_saldo)} | Estado: {nuevo_est_recaudo}"
                        st.session_state.trigger_clear_recaudo = True
                        limpiar_cache_datos()
                        st.rerun()
            else:
                st.warning("⚠️ No se encontraron facturas para ese número de factura o cédula.")

        # -------------------------------------------------------------------
        # Corregir o anular un cobro ya registrado
        # -------------------------------------------------------------------
        # Un cobro solo se podía crear. Si se anotaba con el valor o la
        # forma de pago equivocados, o en la factura que no era, no había
        # arreglo. Cobro y factura van atados: corregir o anular el cobro
        # mueve a la vez el abono y el saldo de la venta, como Pagos a
        # Laboratorios hace con el gasto enlazado a cada abono.
        st.divider()
        st.markdown("#### ✏️ Corregir cobros recientes")
        _hay_estado_cob = cobros_tienen_estado()
        _hay_audit_cob = _hay_estado_cob and columna_existe("pagos_saldos", "modificado_por")
        st.caption("¿Un cobro con el valor o la forma de pago equivocados? Corrígelo aquí: "
                   "la factura se ajusta sola."
                   + (" Si el cobro no debió existir, se puede anular." if _hay_estado_cob else
                      " (Para poder anular un cobro falta correr la migración "
                      "fase27_estado_de_los_cobros.sql.)"))
        _dias_cob = st.slider("Ver cobros de los últimos N días:", 1, 30, 7, key="dias_cobros")
        # A la hora en punto: con segundos, la clave de la caché cambiaba
        # en cada clic y la consulta se repetía siempre.
        _desde_cob = (now_co() - timedelta(days=_dias_cob)).replace(
            minute=0, second=0, microsecond=0).isoformat()
        try:
            _cobros_rec = cobros_vigentes(consulta(
                "pagos_saldos", (("gte", "fecha_pago", _desde_cob),),
                orden=("fecha_pago", True)))
        except Exception as _e_cob:
            _cobros_rec = []
            reportar_fallo("cargar los cobros recientes para corregirlos", _e_cob)

        def _abrir_cobro(c):
            _id = c.get("id_pago")
            ss = st.session_state
            ss.cobro_editando = _id
            ss[f"ec_monto_{_id}"] = format_currency_co(int(float(c.get("monto_pagado") or 0)))
            ss[f"ec_metodo_{_id}"] = str(c.get("metodo_pago") or "EFECTIVO").upper()
            ss[f"ec_pct_{_id}"] = float(c.get("recargo_pct") or 0.0)
            ss.pop(f"ec_anular_{_id}", None)

        def _cerrar_cobro():
            st.session_state.pop("cobro_editando", None)

        def _formatear_monto_cobro(clave):
            st.session_state[clave] = formatear_campo_money(st.session_state[clave])

        def _aplicar_cobro(c, nuevo_monto, cambios_cobro, texto_ok):
            """Guarda el cobro y ajusta su factura. Dos escrituras: si la
            segunda falla, se dice exactamente qué quedó a medias."""
            _num = c.get("numero_factura")
            _ventas = supabase.table("ventas_facturacion").select("*").eq(
                "numero_factura", _num).execute().data or []
            if not _ventas:
                st.error(f"⚠️ No se encontró la factura {_num} de este cobro.")
                return
            _ajuste, _prob = ajuste_de_venta(
                _ventas[0], int(float(c.get("monto_pagado") or 0)), nuevo_monto)
            if _prob:
                st.error(f"⚠️ {_prob}")
                return
            if _hay_audit_cob:
                cambios_cobro = {**cambios_cobro, **sello_auditoria()}
            try:
                supabase.table("pagos_saldos").update(cambios_cobro).eq(
                    "id_pago", c.get("id_pago")).execute()
                anotar_cambios("pagos_saldos", c.get("id_pago"), c, cambios_cobro)
            except Exception as _e1:
                reportar_fallo("guardar la corrección del cobro. No se cambió nada", _e1)
                return
            try:
                supabase.table("ventas_facturacion").update(
                    {**_ajuste, **sello_auditoria()}).eq("numero_factura", _num).execute()
                anotar_cambios("ventas_facturacion", _num, _ventas[0], _ajuste)
            except Exception as _e2:
                reportar_fallo(
                    f"ajustar la factura {formatear_numero_factura_display(_num)} después de "
                    f"corregir su cobro. El cobro SÍ quedó corregido y la factura NO: "
                    f"su abono tiene que quedar en ${format_currency_co(_ajuste['abono'])} "
                    f"y su saldo en ${format_currency_co(_ajuste['saldo'])}. Corrígela en "
                    f"Editar Factura", _e2)
                return
            _cerrar_cobro()
            limpiar_cache_datos()
            st.session_state.global_toast = texto_ok
            st.rerun()

        if not _cobros_rec:
            st.info(f"No hay cobros en los últimos {_dias_cob}{pl(_dias_cob, ' día(s)')}.")
        for _c in _cobros_rec:
            _cid = _c.get("id_pago")
            _num_c = formatear_numero_factura_display(_c.get("numero_factura"))
            with st.container(border=True):
                cc1, cc2 = st.columns([4, 1])
                cc1.markdown(
                    f"**Fac #{_num_c}** — ${format_currency_co(int(float(_c.get('monto_pagado') or 0)))} "
                    f"· {_c.get('metodo_pago') or '—'} · {hora_co(_c.get('fecha_pago'), '%d/%m/%Y %H:%M')}"
                    + (f" · recibió {_c.get('recibido_por')}" if _c.get("recibido_por") else ""))
                if _cid is None or st.session_state.get("cobro_editando") != _cid:
                    cc2.button("✏️ Corregir", key=f"cobro_editar_{_cid}", use_container_width=True,
                               disabled=_cid is None, on_click=_abrir_cobro, args=(_c,))
                    continue
                # Streamlit borra el valor de un campo en cuanto deja de
                # dibujarse; si falta, se vuelve a rellenar desde el cobro.
                if any(f"ec_{k}_{_cid}" not in st.session_state for k in ("monto", "metodo", "pct")):
                    _abrir_cobro(_c)
                _monto_antes = int(float(_c.get("monto_pagado") or 0))
                ce1, ce2, ce3 = st.columns([1, 1, 1])
                _monto_nuevo = parse_money_co(ce1.text_input(
                    "Valor del cobro ($)", key=f"ec_monto_{_cid}",
                    on_change=_formatear_monto_cobro, args=(f"ec_monto_{_cid}",)))
                _met_act = st.session_state[f"ec_metodo_{_cid}"]
                _mets = METODOS_PAGO_VENTA + ([_met_act] if _met_act not in METODOS_PAGO_VENTA else [])
                _met_nuevo = ce2.selectbox("Forma de pago", _mets, key=f"ec_metodo_{_cid}")
                _pct = 0.0
                if _met_nuevo in METODOS_PAGO_CON_RECARGO:
                    _pct = ce3.number_input(f"% Recargo ({_met_nuevo})", min_value=0.0,
                                            max_value=100.0, step=0.5, format="%.2f",
                                            key=f"ec_pct_{_cid}")
                _rec_nuevo = recargo_de(_monto_nuevo, _met_nuevo, _pct, METODOS_PAGO_CON_RECARGO)
                _cambios_c = {}
                if _monto_nuevo != _monto_antes:
                    _cambios_c["monto_pagado"] = _monto_nuevo
                if _met_nuevo != str(_c.get("metodo_pago") or "").upper():
                    _cambios_c["metodo_pago"] = _met_nuevo
                if _rec_nuevo != int(float(_c.get("recargo_valor") or 0)):
                    _cambios_c["recargo_valor"] = _rec_nuevo
                    _cambios_c["recargo_pct"] = _pct if _pct > 0 else None
                if _cambios_c:
                    _partes = []
                    if "monto_pagado" in _cambios_c:
                        _partes.append(f"**Valor** ${format_currency_co(_monto_antes)} → "
                                       f"${format_currency_co(_monto_nuevo)}")
                    if "metodo_pago" in _cambios_c:
                        _partes.append(f"**Forma de pago** {_c.get('metodo_pago')} → {_met_nuevo}")
                    if "recargo_valor" in _cambios_c:
                        _partes.append(f"**Comisión** ${format_currency_co(_rec_nuevo)}")
                    st.caption("Se guardará: " + " · ".join(_partes)
                               + (". La factura se ajusta en lo mismo."
                                  if "monto_pagado" in _cambios_c else "."))
                # La casilla va ANTES de la fila de botones: el botón de
                # anular depende de ella, y debajo quedaba fuera de vista.
                _conf_anul = False
                if _hay_estado_cob:
                    _conf_anul = st.checkbox(
                        f"Anular este cobro: la factura {_num_c} vuelve a deber "
                        f"${format_currency_co(_monto_antes)}",
                        key=f"ec_anular_{_cid}")
                eb1, eb2, eb3 = st.columns(3)
                if eb1.button("💾 Guardar cambios", type="primary", use_container_width=True,
                              key=f"ec_guardar_{_cid}", disabled=not _cambios_c):
                    if _monto_nuevo <= 0:
                        st.error("⚠️ El valor tiene que ser mayor que cero. Si el cobro "
                                 "no debió existir, anúlalo.")
                    else:
                        _aplicar_cobro(_c, _monto_nuevo, _cambios_c,
                                       f"Cobro de la factura {_num_c} corregido.")
                if _hay_estado_cob:
                    if eb2.button("🚫 Anular cobro", use_container_width=True,
                                  key=f"ec_anular_btn_{_cid}", disabled=not _conf_anul):
                        _aplicar_cobro(_c, 0, {"estado": "ANULADO"},
                                       f"Cobro de la factura {_num_c} anulado.")
                eb3.button("Cancelar", use_container_width=True, key=f"ec_cancelar_{_cid}",
                           on_click=_cerrar_cobro)

    with tab_anular:
        st.markdown("### 🚫 Anulación de Facturas")
        num_anular = st.text_input("Escribe el N° de Factura a Anular:", key="input_anular").upper()
        if num_anular:
            cond_anular = filtro_busqueda_factura(num_anular)
            res_anular = SimpleNamespace(data=consulta(
                "ventas_facturacion", (("or", "", ",".join(cond_anular)),),
                orden=("fecha_venta", True))[:5])
            if res_anular.data:
                coincidencias = res_anular.data
                if len(coincidencias) > 1:
                    # Quedan 4 números que existen a la vez como factura
                    # nueva del sistema y como legada 'LEG-{n}'. Anular es
                    # irreversible, así que aquí no se adivina con
                    # .limit(1): se elige explícitamente cuál.
                    st.warning(
                        f"⚠️ Hay {len(coincidencias)} facturas registradas con ese número. "
                        "Revisa el paciente y la fecha, y elige cuál vas a anular."
                    )
                    opciones = {}
                    for c in coincidencias:
                        etiqueta = (
                            f"N° {formatear_numero_factura_display(c.get('numero_factura'))} · "
                            f"{c.get('titular_nombre', '—')} · "
                            f"{hora_co(c.get('fecha_venta'), '%d/%m/%Y')} · "
                            f"${format_currency_co(c.get('total', 0))}"
                        )
                        opciones[etiqueta] = c
                    elegida = st.radio("Factura a anular:", list(opciones.keys()), key="radio_anular_dup")
                    fac_a = opciones[elegida]
                else:
                    fac_a = coincidencias[0]
                if fac_a.get("estado") == "ANULADA": st.error("⚠️ Esta factura ya se encuentra ANULADA.")
                else:
                    st.warning(f"⚠️ ¿Confirmas la anulación de la Factura N° **{formatear_numero_factura_display(fac_a['numero_factura'])}** de **{fac_a['titular_nombre']}** por valor de **${format_currency_co(fac_a['total'])}**?")

                    # Anular es devolverle el dinero al paciente (decidido con
                    # el dueño). Antes solo se cambiaba el estado: el cuadre
                    # dejaba de contar la venta, así que el día en que se
                    # vendió perdía una entrada que sí ocurrió, y la salida de
                    # la devolución no quedaba en ningún día. Ahora la venta
                    # sigue contando el día en que entró y la devolución sale
                    # hoy, como un gasto de categoría propia.
                    _abonado = int(float(fac_a.get("abono") or 0))
                    _num_vis = formatear_numero_factura_display(fac_a["numero_factura"])
                    devolver, metodo_dev, _prob_dev = 0, "EFECTIVO", None
                    if _abonado > 0:
                        st.markdown("##### 💵 Devolución al paciente")
                        st.caption(
                            f"El paciente pagó **${format_currency_co(_abonado)}** por esta "
                            f"factura, contando el abono y los cobros posteriores. Lo que se "
                            f"le devuelva sale hoy de la caja y queda como salida en el "
                            f"cuadre de hoy; el día de la venta conserva su entrada.")
                        dv1, dv2 = st.columns(2)
                        devolver = parse_money_co(dv1.text_input(
                            "Valor que se le devuelve ($)",
                            value=format_currency_co(_abonado),
                            key=f"dev_monto_{fac_a['numero_factura']}"))
                        _met_def = metodo_de_devolucion(fac_a, METODOS_PAGO_GASTO)
                        metodo_dev = dv2.selectbox(
                            "Forma de devolución", METODOS_PAGO_GASTO,
                            index=METODOS_PAGO_GASTO.index(_met_def),
                            key=f"dev_metodo_{fac_a['numero_factura']}")
                        _prob_dev = problema_devolucion(devolver, _abonado)
                        if _prob_dev:
                            st.error(f"⚠️ {_prob_dev}")
                        elif devolver < _abonado:
                            st.caption(
                                f"Se devuelven ${format_currency_co(devolver)} de "
                                f"${format_currency_co(_abonado)}: la diferencia se queda "
                                f"en la caja.")
                    else:
                        st.caption("Esta factura no tiene nada pagado: no hay nada que devolver.")

                    confirmar_anulacion = st.checkbox(
                        "Entiendo que esta acción es **irreversible** y deseo anular la factura.",
                        key=f"chk_anular_{fac_a['numero_factura']}"
                    )
                    if confirmar_anulacion:
                        if st.button("🚨 CONFIRMAR ANULACIÓN DE FACTURA", type="primary",
                                     disabled=bool(_prob_dev)):
                            # saldo=0 al anular (por robustez: una factura anulada
                            # nunca debe poder aparecer como "pendiente de cobro"
                            # en ningún reporte, incluso si alguno olvidara filtrar
                            # por estado). abono se preserva como registro
                            # histórico de lo que sí se alcanzó a pagar.
                            supabase.table("ventas_facturacion").update({"estado": "ANULADA", "saldo": 0, **sello_auditoria()}).eq("numero_factura", fac_a["numero_factura"]).execute()
                            anotar_cambios("ventas_facturacion", fac_a["numero_factura"], fac_a,
                                           {"estado": "ANULADA", "saldo": 0})
                            # Si la factura tenía una montura de vitrina, se
                            # restaura el stock descontado en la venta -- si no,
                            # el inventario del sistema queda desincronizado de
                            # la realidad física (la montura nunca salió de la
                            # tienda, pero el sistema la seguía contando como
                            # vendida).
                            # Se devuelve lo que esta factura sacó de verdad,
                            # leído del historial de movimientos. Antes se
                            # devolvía siempre montura + estuche, aunque el
                            # estuche nunca hubiera salido -- si el producto se
                            # creó después de la venta, anular lo inventaba.
                            _devueltos = _revertir_movimientos_de(
                                fac_a["numero_factura"], fac_a.get("montura_codigo"))
                            _txt_dev = ""
                            if devolver > 0:
                                try:
                                    supabase.table("gastos_caja").insert(fila_devolucion(
                                        fac_a, devolver, metodo_dev, now_co().isoformat(),
                                        _num_vis)).execute()
                                    _txt_dev = (f" Devolución de ${format_currency_co(devolver)} "
                                                f"({metodo_dev}) anotada en la caja de hoy.")
                                except Exception as _e_dev:
                                    # La factura YA está anulada: no se deshace. Lo
                                    # que falta es la salida de caja, y eso se dice
                                    # con todas las letras, porque si no el cuadre
                                    # de hoy tendrá dinero de más.
                                    reportar_fallo(
                                        f"anotar en la caja la devolución de "
                                        f"${format_currency_co(devolver)} de la factura "
                                        f"{_num_vis}. La factura SÍ quedó anulada. Anota la "
                                        f"devolución a mano en Caja → Registrar "
                                        f"Gasto, con la categoría «{CATEGORIA_DEVOLUCION}»",
                                        _e_dev)
                            if _devueltos:
                                st.session_state.global_toast = (
                                    "Factura ANULADA. Stock devuelto: "
                                    + ", ".join(_devueltos) + "." + _txt_dev)
                            else:
                                st.session_state.global_toast = "Factura ANULADA exitosamente." + _txt_dev
                            st.session_state.global_toast_icon = "🚨"
                            st.session_state.trigger_clear_anular = True
                            limpiar_cache_datos()
                            st.rerun()
                    else:
                        st.info("Marca la casilla de confirmación para habilitar el botón de anulación.")
            else:
                st.error("No existe ninguna factura con ese número.")

    with tab_editar:
        st.markdown("### ✏️ Editar Factura Reciente")
        st.caption("De las **últimas 10 facturas** y **últimas 10 ventas menores** se puede "
                   "corregir todo. De una factura más antigua (búscala abajo) se corrige lo que no "
                   "es dinero (entrega, fórmula, descripción, datos del titular). El total, el "
                   "abono y la forma de pago quedan como están, para no mover cuadres ya cerrados.")

        # Categorías separadas: las ventas menores usan un identificador tipo
        # timestamp (p.ej. "MEN-20260805175510638939") que, como número, es
        # miles de millones de veces más grande que cualquier factura real
        # -- mezclarlas en una sola lista de "últimas 10" hacía que las
        # ventas menores desplazaran por completo a las facturas normales
        # en cuanto hubiera alguna reciente.
        categoria_editar = st.radio(
            "¿Qué quieres editar?", ["🧾 Facturas Normales", "🧦 Ventas Menores"],
            horizontal=True, key="categoria_editar_reciente",
        )
        es_categoria_menor = categoria_editar == "🧦 Ventas Menores"

        todas_actual = consulta(
            "ventas_facturacion",
            (("neq", "estado", "ANULADA"), ("eq", "origen", "ACTUAL")), todas=True)
        if es_categoria_menor:
            candidatas = [v for v in todas_actual if str(v.get("numero_factura", "")).startswith("MEN-")]
            candidatas.sort(key=lambda v: v.get("fecha_venta") or "", reverse=True)
        else:
            candidatas = [v for v in todas_actual if not str(v.get("numero_factura", "")).startswith("MEN-")]
            candidatas.sort(key=lambda v: valor_numerico_factura(v.get("numero_factura")), reverse=True)
        ultimas_10 = candidatas[:10]

        sel_key = st.session_state.get("editar_factura_sel")
        # Se busca entre TODAS, no solo entre las 10 últimas: con unas 40
        # ventas al mes, 10 facturas eran poco más de una semana, y pasado
        # eso no se podía cambiar ni la fecha de entrega. El tope sigue,
        # pero solo para el dinero (_dinero_e, más abajo).
        venta_e = next((v for v in candidatas if v["numero_factura"] == sel_key), None) if sel_key else None
        _dinero_e = bool(venta_e) and any(v["numero_factura"] == sel_key for v in ultimas_10)

        if not venta_e:
            if not ultimas_10:
                st.info(f"Todavía no hay {'ventas menores' if es_categoria_menor else 'facturas normales'} recientes para editar.")
            else:
                st.markdown(f"##### Elige una de las últimas {len(ultimas_10)}:")
                for v in ultimas_10:
                    with st.container(border=True):
                        vc1, vc2 = st.columns([4, 1])
                        if es_categoria_menor:
                            vc1.markdown(f"**{v.get('descripcion','')}** -- ${format_currency_co(v.get('total', 0))} "
                                         f"· {hora_co(v.get('fecha_venta'), '%d/%m/%Y %H:%M')}")
                        else:
                            vc1.markdown(f"**Fac N° {formatear_numero_factura_display(v['numero_factura'])}** -- "
                                         f"{v.get('titular_nombre','')} -- ${format_currency_co(v.get('total', 0))}")
                        if v.get("modificado_por"):
                            vc1.caption(f"✏️ Última edición: {v['modificado_por']} · "
                                        f"{hora_co(v.get('modificado_fecha'), '%d/%m/%Y %H:%M')}")
                        if vc2.button("✏️ Editar", key=f"sel_editar_{v['numero_factura']}", use_container_width=True):
                            st.session_state.editar_factura_sel = v["numero_factura"]
                            st.rerun()

            if not es_categoria_menor:
                st.markdown("##### ¿Es una más antigua?")
                _q_ed = st.text_input(
                    "Buscar por N° de factura, cédula o nombre",
                    key="editar_buscar_antigua",
                    placeholder="Ej: 5430, 1020304050 o PEREZ").strip().upper()
                if _q_ed:
                    _recientes_ed = {v["numero_factura"] for v in ultimas_10}
                    _hall_ed = [
                        v for v in candidatas
                        if v["numero_factura"] not in _recientes_ed
                        and (_q_ed == str(formatear_numero_factura_display(v["numero_factura"])).upper()
                             or _q_ed in (str(v.get("titular_doc") or ""),
                                          str(v.get("paciente_documento") or ""))
                             or (len(_q_ed) >= 3 and _q_ed in str(v.get("titular_nombre") or "").upper()))]
                    if not _hall_ed:
                        st.caption("No hay ninguna factura más antigua con eso. (Las anuladas "
                                   "y las del cuaderno viejo no se editan aquí.)")
                    for v in _hall_ed[:10]:
                        with st.container(border=True):
                            vc1, vc2 = st.columns([4, 1])
                            vc1.markdown(f"**Fac N° {formatear_numero_factura_display(v['numero_factura'])}** -- "
                                         f"{v.get('titular_nombre','')} -- ${format_currency_co(v.get('total', 0))}"
                                         f" · {hora_co(v.get('fecha_venta'), '%d/%m/%Y')}")
                            if vc2.button("✏️ Editar", key=f"sel_editar_ant_{v['numero_factura']}",
                                          use_container_width=True):
                                st.session_state.editar_factura_sel = v["numero_factura"]
                                st.rerun()
                    if len(_hall_ed) > 10:
                        st.caption(f"Y {len(_hall_ed) - 10} más: escribe algo más concreto.")
        else:
            if st.button("🔙 Ver la lista"):
                st.session_state.editar_factura_sel = None
                st.rerun()

            if es_categoria_menor:
                # Formulario simplificado: una venta menor no tiene fórmula
                # ni paciente vinculado, mostrar todo eso sería ruido inútil.
                st.info(f"✏️ Editando venta menor: **{venta_e.get('descripcion','')}**")
                if not _dinero_e:
                    st.caption("🔒 Es anterior a las 10 últimas: el valor y la forma de pago "
                               "no se cambian aquí, porque moverían cuadres ya cerrados.")
                with st.form("form_editar_venta_menor"):
                    fm1, fm2 = st.columns(2)
                    em_desc = fm1.text_input("Descripción", value=(venta_e.get("descripcion") or "")).upper()
                    em_metodo = fm2.selectbox("Método de Pago", METODOS_PAGO_VENTA,
                                               index=METODOS_PAGO_VENTA.index(venta_e.get("metodo_pago", "EFECTIVO")) if venta_e.get("metodo_pago") in METODOS_PAGO_VENTA else 0,
                                               disabled=not _dinero_e)
                    em_total = st.number_input("Valor total ($)", min_value=0, step=1000, value=int(venta_e.get("total") or 0),
                                               disabled=not _dinero_e)
                    guardar_menor_edit = st.form_submit_button("💾 Guardar Cambios", type="primary", use_container_width=True)

                if guardar_menor_edit:
                    _upd_menor = {
                        "descripcion": em_desc, "metodo_pago": em_metodo,
                        "total": int(em_total), "subtotal": int(em_total),
                        "abono": int(em_total), "saldo": 0,
                    } if _dinero_e else {"descripcion": em_desc}
                    supabase.table("ventas_facturacion").update({
                        **_upd_menor, **sello_auditoria(),
                    }).eq("numero_factura", venta_e["numero_factura"]).execute()
                    anotar_cambios("ventas_facturacion", venta_e["numero_factura"],
                                   venta_e, _upd_menor)
                    st.session_state.global_toast = f"Venta menor actualizada: {em_desc}"
                    st.session_state.editar_factura_sel = None
                    st.session_state.trigger_clear_editar = True
                    limpiar_cache_datos()
                    st.rerun()

            else:
                st.info(f"✏️ Editando Factura N° **{formatear_numero_factura_display(venta_e['numero_factura'])}**")
                if not _dinero_e:
                    st.caption("🔒 Es anterior a las 10 últimas: el total, el abono y la forma "
                               "de pago no se cambian aquí, porque moverían cuadres ya "
                               "cerrados. Si el dinero está mal, anúlala y haz una nueva.")

                # El abono guardado es el ACUMULADO: lo del día de la venta
                # más cada cobro de saldo posterior. Se edita solo el
                # inicial; los cobros se corrigen en Recaudar, donde mueven
                # también su día en el cuadre.
                _num_e = venta_e["numero_factura"]
                try:
                    _cobrado_e = (recaudos_por_factura([_num_e]) or {}).get(_num_e, 0)
                except Exception as _e_rec:
                    _cobrado_e = None
                    reportar_fallo(f"leer los cobros de la factura {_num_e}", _e_rec, aviso=False)
                _abono_ed = _dinero_e and _cobrado_e is not None
                _inicial_e = max(0, int(venta_e.get("abono") or 0) - (_cobrado_e or 0))

                with st.form("form_editar_factura"):
                    st.markdown("##### Datos generales")
                    fe1, fe2 = st.columns(2)
                    e_desc = fe1.text_input("Descripción", value=(venta_e.get("descripcion") or "")).upper()
                    e_metodo = fe2.selectbox("Método de Pago", METODOS_PAGO_VENTA,
                                              index=METODOS_PAGO_VENTA.index(venta_e.get("metodo_pago", "EFECTIVO")) if venta_e.get("metodo_pago") in METODOS_PAGO_VENTA else 0,
                                              disabled=not _dinero_e)

                    fe3, fe4, fe5 = st.columns(3)
                    e_total = fe3.number_input("Total ($)", min_value=0, step=1000, value=int(venta_e.get("total") or 0),
                                               disabled=not _dinero_e)
                    e_inicial = fe4.number_input("Abono inicial ($)", min_value=0, step=1000,
                                                 value=_inicial_e, disabled=not _abono_ed,
                                                 help="Lo que dejó el día de la venta. Los cobros "
                                                      "de saldo de después van aparte.")
                    # Dentro de un st.form esto no se actualiza mientras se
                    # escribe: enseña el saldo guardado, y el nuevo sale en
                    # el aviso al guardar.
                    fe5.metric("Saldo", f"${format_currency_co(int(venta_e.get('saldo') or 0))}")
                    if _cobrado_e:
                        st.caption(f"Después de la venta se cobraron **${format_currency_co(_cobrado_e)}** "
                                   f"más; se suman solos al abono. Si un cobro está mal, se corrige "
                                   f"en Recaudar Saldo → Corregir cobros recientes.")
                    elif _cobrado_e is None and _dinero_e:
                        st.caption("⚠️ No se pudieron leer los cobros de esta factura, así que el "
                                   "abono no se puede cambiar ahora.")

                    # El valor que ya tiene puede ser una fecha nueva, un
                    # PENDIENTE, o el texto libre de antes. Lo que no se
                    # puede leer como fecha se ofrece dejarlo intacto, para
                    # no borrar lo que alguien escribio al corregir otra cosa.
                    _ent_actual = str(venta_e.get("fecha_entrega") or "")
                    _ent_fecha = entrega_a_fecha(_ent_actual)
                    _opc_ent = ["Con fecha", "Pendiente"]
                    if _ent_actual and not _ent_fecha and _ent_actual.upper() != ENTREGA_PENDIENTE:
                        _opc_ent.append(f"Dejar como está ({_ent_actual})")
                    _ent_defecto = 0
                    if _ent_actual.upper() == ENTREGA_PENDIENTE:
                        _ent_defecto = 1
                    elif len(_opc_ent) == 3:
                        _ent_defecto = 2
                    # Todo se dibuja siempre, sin esconder nada segun lo
                    # elegido: esto vive dentro de un st.form y ahi los
                    # campos no reaccionan hasta pulsar Guardar, asi que un
                    # bloque que aparece y desaparece se quedaria a medias.
                    # La eleccion se resuelve despues del submit.
                    _modo_ent_e = st.radio("Entrega", _opc_ent, index=_ent_defecto,
                                           horizontal=True,
                                           key=f"modo_ent_e_{venta_e['numero_factura']}")
                    ee1, ee2 = st.columns(2)
                    _dia_e = ee1.date_input(
                        "Fecha de entrega",
                        value=(_ent_fecha.date() if _ent_fecha else now_co().replace(tzinfo=None).date()),
                        format="DD/MM/YYYY", key=f"dia_ent_e_{venta_e['numero_factura']}")
                    _hora_e = ee2.time_input(
                        "Hora", value=(_ent_fecha.time() if _ent_fecha else time(10, 0)),
                        step=1800, key=f"hora_ent_e_{venta_e['numero_factura']}")
                    if len(_opc_ent) == 3:
                        st.caption("Si eliges «Pendiente» o «Dejar como está», "
                                   "la fecha de arriba no se usa.")
                    else:
                        st.caption("Si eliges «Pendiente», la fecha de arriba no se usa.")

                    st.markdown("##### Fórmula (Rx)")
                    esf_od_prev, cil_od_prev, eje_od_prev = rx_string_a_numeros(venta_e.get("rx_final_od"))
                    esf_oi_prev, cil_oi_prev, eje_oi_prev = rx_string_a_numeros(venta_e.get("rx_final_oi"))
                    dp_prev = str(venta_e.get("dp", "") or "")
                    dp_od_prev, dp_oi_prev = (dp_prev.split("/") + [""])[:2] if "/" in dp_prev else (dp_prev, dp_prev)

                    st.markdown("**OD**")
                    eo1, eo2, eo3, eo4, eo5, eo6 = st.columns(6)
                    e_esf_od = eo1.number_input("Esfera OD", step=0.25, format="%.2f", value=esf_od_prev, key=f"e_esf_od_{venta_e['numero_factura']}")
                    e_cil_od = eo2.number_input("Cilindro OD", step=0.25, format="%.2f", value=cil_od_prev, key=f"e_cil_od_{venta_e['numero_factura']}")
                    e_eje_od = eo3.number_input("Eje OD", min_value=-5, max_value=180, step=5, value=eje_od_prev, key=f"e_eje_od_{venta_e['numero_factura']}")
                    # Las facturas viejas no guardaron AV: se muestra el valor por
                    # defecto para poder corregirlo, no para dar por medido algo
                    # que nadie midió.
                    e_av_od = eo4.text_input("AV VL OD", value=(venta_e.get("av_od") or AV_LEJOS_DEFECTO)).upper()
                    e_av_cerca_od = eo5.text_input("AV VP OD", value=(venta_e.get("av_cerca_od") or AV_CERCA_DEFECTO)).upper()
                    e_dp_od = eo6.text_input("DP OD", value=dp_od_prev.strip()).upper()

                    st.markdown("**OI**")
                    ei1, ei2, ei3, ei4, ei5, ei6 = st.columns(6)
                    e_esf_oi = ei1.number_input("Esfera OI", step=0.25, format="%.2f", value=esf_oi_prev, key=f"e_esf_oi_{venta_e['numero_factura']}")
                    e_cil_oi = ei2.number_input("Cilindro OI", step=0.25, format="%.2f", value=cil_oi_prev, key=f"e_cil_oi_{venta_e['numero_factura']}")
                    e_eje_oi = ei3.number_input("Eje OI", min_value=-5, max_value=180, step=5, value=eje_oi_prev, key=f"e_eje_oi_{venta_e['numero_factura']}")
                    e_av_oi = ei4.text_input("AV VL OI", value=(venta_e.get("av_oi") or AV_LEJOS_DEFECTO)).upper()
                    e_av_cerca_oi = ei5.text_input("AV VP OI", value=(venta_e.get("av_cerca_oi") or AV_CERCA_DEFECTO)).upper()
                    e_dp_oi = ei6.text_input("DP OI", value=dp_oi_prev.strip()).upper()

                    add_prev = 0.0
                    try:
                        add_prev = abs(float(str(venta_e.get("adicion", "") or "0").replace("+", "")))
                    except ValueError:
                        pass
                    e_add = st.number_input("Adición (ADD)", min_value=0.00, step=0.25, format="%.2f", value=add_prev)

                    st.markdown("##### 📋 Datos del paciente")
                    st.caption("Corrige aquí si algo quedó mal capturado -- por ejemplo, si por error se "
                               "escribió un nombre en el campo de documento.")
                    e_obs_fac = st.text_input(
                        "Observaciones de la factura",
                        value=(venta_e.get("observaciones") or ""),
                        placeholder="Lo que sale impreso en el recuadro OBS").upper()

                    pe1, pe2 = st.columns(2)
                    e_pac_nombre = pe1.text_input("Nombre del titular", value=(venta_e.get("titular_nombre") or "")).upper()
                    e_pac_doc = pe2.text_input("Documento del titular", value=(venta_e.get("titular_doc") or "")).upper()
                    e_pac_tel = st.text_input("Celular del titular", value=(venta_e.get("titular_tel") or "")).upper()

                    # La Rx de una factura sale de un examen, y ese examen
                    # es el del mismo día de la venta o uno anterior. Si se
                    # corrige la fórmula aquí, lo normal es que también
                    # estuviera mal en la historia: se ofrece arreglarla a
                    # la vez, diciendo exactamente cuál se va a tocar.
                    # Marcado por defecto, pero visible y desmarcable:
                    # cambiar un dato clínico desde una pantalla de cobro
                    # no debe pasar a escondidas.
                    _doc_hc = (venta_e.get("paciente_documento")
                               or venta_e.get("titular_doc") or "")
                    _hc_destino = None
                    if _doc_hc:
                        try:
                            _f_venta = str(venta_e.get("fecha_venta") or "")[:10]
                            _tope_hc = (datetime.strptime(_f_venta, "%Y-%m-%d")
                                        + timedelta(days=1)).strftime("%Y-%m-%d")
                            _hc_destino = next(iter(
                                supabase.table("historias_clinicas").select("*")
                                .eq("paciente_documento", _doc_hc)
                                .lt("fecha", _tope_hc)
                                .order("fecha", desc=True).limit(1)
                                .execute().data or []), None)
                        except Exception:
                            _hc_destino = None

                    if _hc_destino:
                        e_sync_hc = st.checkbox(
                            "🩺 Aplicar también esta fórmula a la historia clínica del "
                            + hora_co(_hc_destino.get("fecha"), "%d/%m/%Y"),
                            value=True,
                            key=f"sync_hc_{venta_e['numero_factura']}",
                            help="Es la consulta del día de la venta o la más "
                                 "reciente anterior. Solo se cambian los campos "
                                 "de fórmula que de verdad sean distintos.")
                    else:
                        e_sync_hc = False
                        st.caption("ℹ️ Este paciente no tiene una consulta de la fecha "
                                   "de la venta ni anterior, así que la fórmula se "
                                   "guarda solo en la factura.")

                    guardar_edicion = st.form_submit_button("💾 Guardar Cambios", type="primary", use_container_width=True)

                if guardar_edicion:
                    if _modo_ent_e == "Pendiente":
                        e_entrega = ENTREGA_PENDIENTE
                    elif _modo_ent_e.startswith("Dejar como está"):
                        e_entrega = _ent_actual
                    else:
                        e_entrega = f"{_dia_e:%Y-%m-%d} {_hora_e:%H:%M}"

                    # Lo que es dinero, solo si se puede tocar. De una
                    # factura antigua no se escribe nada de esto, aunque el
                    # formulario lo enseñe.
                    _dinero_upd, _problema_dinero = {}, None
                    if _dinero_e:
                        # El descuento que se dio se conserva: el subtotal
                        # es el total más el descuento (y si el total no
                        # cambia, no se escriben).
                        _dinero_upd = {"metodo_pago": e_metodo, **total_corregido(venta_e, e_total)}
                        if _abono_ed:
                            _ab_cambios, _problema_dinero = abono_desde_inicial(
                                e_total, e_inicial, _cobrado_e)
                        else:
                            # Sin poder leer los cobros, el abono se queda;
                            # solo se recalcula el saldo contra el total.
                            _ab_cambios, _problema_dinero = abono_desde_inicial(
                                e_total, int(venta_e.get("abono") or 0), 0)
                        if _ab_cambios:
                            _dinero_upd.update(_ab_cambios)

                    if _problema_dinero:
                        st.error(f"⚠️ {_problema_dinero.replace('$', chr(92) + '$')} "
                                 f"Corrige los valores y guarda de nuevo.")
                    elif e_pac_doc and not es_documento_numerico(e_pac_doc):
                        st.error(f"⚠️ El documento solo debe contener números. '{e_pac_doc}' no es válido.")
                    else:
                        e_cil_od, e_eje_od = normalizar_cil_eje(e_cil_od, e_eje_od)
                        e_cil_oi, e_eje_oi = normalizar_cil_eje(e_cil_oi, e_eje_oi)
                        doc_original = venta_e.get("paciente_documento") or venta_e.get("titular_doc") or ""
                        ok_doc, msg_doc = True, ""
                        if doc_original and e_pac_doc and doc_original != e_pac_doc:
                            ok_doc, msg_doc, _ = corregir_documento_paciente(doc_original, e_pac_doc)

                        if not ok_doc:
                            st.error(f"⚠️ {msg_doc}")
                        else:
                            _upd_fac = {
                                **({"observaciones": e_obs_fac}
                                   if columna_existe("ventas_facturacion", "observaciones") else {}),
                                "descripcion": e_desc, **_dinero_upd,
                                "fecha_entrega": e_entrega,
                                "rx_final_od": build_rx_string(e_esf_od, e_cil_od, e_eje_od),
                                "rx_final_oi": build_rx_string(e_esf_oi, e_cil_oi, e_eje_oi),
                                "adicion": f"{e_add:+.2f}" if e_add > 0.0 else "",
                                "dp": f"{e_dp_od}/{e_dp_oi}",
                                "av_od": e_av_od, "av_oi": e_av_oi,
                                "av_cerca_od": e_av_cerca_od, "av_cerca_oi": e_av_cerca_oi,
                                "titular_nombre": e_pac_nombre, "titular_doc": e_pac_doc, "titular_tel": e_pac_tel,
                                "paciente_documento": e_pac_doc if e_pac_doc else venta_e.get("paciente_documento"),
                            }
                            supabase.table("ventas_facturacion").update({
                                **_upd_fac, **sello_auditoria(),
                            }).eq("numero_factura", venta_e["numero_factura"]).execute()
                            anotar_cambios("ventas_facturacion", venta_e["numero_factura"],
                                           venta_e, _upd_fac)
                            # Se intenta vincular/actualizar la ficha del paciente
                            # correspondiente al documento FINAL (sea el original sin
                            # cambios, o uno recién asignado a una venta que antes no
                            # tenía documento) -- .update().eq() simplemente no hace
                            # nada si ese documento no corresponde a ningún paciente
                            # existente, así que es seguro intentarlo siempre. Antes
                            # esto solo se intentaba si la venta YA tenía un documento
                            # (dejaba sin actualizar al paciente cuando se le agregaba
                            # el documento por primera vez a una venta walk-in).
                            doc_final = e_pac_doc or doc_original
                            if doc_final:
                                try:
                                    # La ficha de antes, para el historial.
                                    _ficha_antes = (supabase.table("pacientes").select("*")
                                                    .eq("documento", doc_final).execute().data
                                                    or [{}])[0]
                                    supabase.table("pacientes").update({
                                        "nombre_completo": e_pac_nombre, "celular": e_pac_tel,
                                        **sello_auditoria(),
                                    }).eq("documento", doc_final).execute()
                                    if _ficha_antes:
                                        anotar_cambios("pacientes", doc_final, _ficha_antes,
                                                       {"nombre_completo": e_pac_nombre,
                                                        "celular": e_pac_tel})
                                except Exception as e:
                                    reportar_fallo(
                                        "La factura se guardó, pero el nombre "
                                        "y el celular NO se actualizaron en la "
                                        f"ficha del paciente {doc_final}: ahí "
                                        "siguen los datos anteriores", e)

                            # La misma fórmula, a la consulta que la originó.
                            # Solo se escriben los campos que de verdad
                            # cambiaron: si alguien entra a corregir el
                            # importe, la historia clínica no se toca.
                            _msg_hc = ""
                            if e_sync_hc and _hc_destino:
                                _nuevos_hc = {
                                    "rx_final_od": build_rx_string(e_esf_od, e_cil_od, e_eje_od),
                                    "rx_final_oi": build_rx_string(e_esf_oi, e_cil_oi, e_eje_oi),
                                    "adicion": f"{e_add:+.2f}" if e_add > 0.0 else "",
                                    "dp": f"{e_dp_od}/{e_dp_oi}",
                                }
                                # Solo se propaga lo que se CAMBIÓ en la
                                # factura. Comparar contra la historia en vez
                                # de contra la factura anterior vaciaba datos:
                                # una factura sin adición le borraba a la
                                # historia su "+2.75", que nadie había tocado.
                                _antes_fac = {
                                    "rx_final_od": venta_e.get("rx_final_od") or "",
                                    "rx_final_oi": venta_e.get("rx_final_oi") or "",
                                    "adicion": venta_e.get("adicion") or "",
                                    "dp": venta_e.get("dp") or "",
                                }
                                _cambios_hc = {
                                    k: v for k, v in _nuevos_hc.items()
                                    # cambió en la factura...
                                    if str(_antes_fac.get(k) or "") != str(v or "")
                                    # ...y la historia no lo tenía ya así
                                    and str(_hc_destino.get(k) or "") != str(v or "")
                                }
                                if _cambios_hc:
                                    try:
                                        supabase.table("historias_clinicas").update({
                                            **_cambios_hc, **sello_auditoria(),
                                        }).eq("id_consulta", _hc_destino["id_consulta"]).execute()
                                        anotar_cambios("historias_clinicas",
                                                       _hc_destino["id_consulta"], _hc_destino,
                                                       _cambios_hc)
                                        _msg_hc = (" Historia clínica del "
                                                   + hora_co(_hc_destino.get("fecha"), "%d/%m/%Y")
                                                   + " actualizada ("
                                                   + ", ".join(sorted(_cambios_hc)) + ").")
                                    except Exception as _e_hc:
                                        _msg_hc = (" ⚠️ La factura se guardó, pero la historia "
                                                   f"clínica no se pudo actualizar: {_e_hc}")

                            st.session_state.global_toast = (
                                f"Factura #{formatear_numero_factura_display(venta_e['numero_factura'])} actualizada."
                                + _msg_hc
                                + (f" {msg_doc}" if msg_doc else "")
                            )
                            st.session_state.editar_factura_sel = None
                            st.session_state.trigger_clear_editar = True
                            limpiar_cache_datos()
                            st.rerun()

    with tab_reimprimir:
        st.markdown("### 🖨️ Reimprimir Documentos de una Factura")
        st.caption("Busca una factura anterior y descarga sus documentos con la fecha original de emisión.")

        reimp_search = st.text_input("N° de Factura o Cédula del paciente:", key="reimp_search").strip().upper()

        if reimp_search:
            with st.spinner("Buscando factura..."):
                cond_reimp = filtro_busqueda_factura(reimp_search)
                filtro_or_reimp = ",".join(cond_reimp + [f"paciente_documento.eq.{reimp_search}"])
                res_reimp = SimpleNamespace(data=consulta(
                    "ventas_facturacion", (("or", "", filtro_or_reimp), ("neq", "estado", "ANULADA")),
                    orden=("fecha_venta", True))[:1])

            if not res_reimp.data:
                st.error("No se encontró ninguna factura activa para ese criterio.")
            else:
                venta_r = res_reimp.data[0]

                # Parsear fecha_venta original (incluye hora y timezone Colombia)
                fv_raw = venta_r.get("fecha_venta", "")
                try:
                    if "T" in fv_raw:
                        fecha_original = datetime.fromisoformat(fv_raw.replace("Z", "+00:00"))
                        # Convertir a hora Colombia si viene en UTC
                        fecha_original = fecha_original.astimezone(timezone(timedelta(hours=-5)))
                        # Quitar timezone para strftime (naive datetime)
                        fecha_original = fecha_original.replace(tzinfo=None)
                    else:
                        fecha_original = datetime.strptime(fv_raw[:10], "%Y-%m-%d")
                except Exception:
                    fecha_original = None

                fecha_display = fecha_original.strftime("%d/%m/%Y %H:%M") if fecha_original else "—"

                # Resumen de la factura encontrada
                with st.container(border=True):
                    rc1, rc2, rc3 = st.columns(3)
                    rc1.markdown(f"**Fac N°:** {formatear_numero_factura_display(venta_r['numero_factura'])}")
                    rc2.markdown(f"**Fecha original:** {fecha_display}")
                    rc3.markdown(f"**Estado:** `{venta_r.get('estado_lab', '—')}`")
                    rc1.markdown(f"**Titular:** {venta_r['titular_nombre']}")
                    rc2.markdown(f"**Total:** ${format_currency_co(int(venta_r.get('total', 0)))}")
                    rc3.markdown(f"**Saldo:** ${format_currency_co(int(venta_r.get('saldo', 0)))}")
                    st.markdown(f"**Detalle:** {venta_r.get('descripcion', '—')}")

                # Cargar datos del paciente
                pac_doc = venta_r.get("paciente_documento", "")
                pac_data_r = consulta("pacientes", (("eq", "documento", pac_doc),))
                paciente_r = pac_data_r[0] if pac_data_r else {
                    "nombre_completo": venta_r.get("titular_nombre", ""),
                    "documento": pac_doc or venta_r.get("titular_doc", ""),
                    "direccion": "", "celular": ""
                }

                # QUE FORMULA SE REIMPRIME
                #
                # Hay dos sitios donde vive la formula de una venta: la copia
                # que la factura guardo el dia que se hizo, y la historia
                # clinica de la que salio, que sigue viva y se puede corregir.
                # Las dos se pueden tocar despues -- la factura desde "Editar
                # Reciente", la historia desde "Editar Historia".
                #
                # Se reimprime LA ULTIMA CORREGIDA, comparando literalmente la
                # fecha en que se toco cada una. Asi una correccion aparece en
                # el papel sin importar donde se hizo.
                #
                # La historia que se mira es la que corresponde a ESA venta --
                # la mas reciente anterior o igual a su fecha -- y no la ultima
                # del paciente: si vuelve meses despues con una formula nueva,
                # la factura de marzo tiene que seguir diciendo lo de marzo.
                def _a_fecha(valor):
                    """Una fecha comparable, o None si no se puede leer."""
                    t = str(valor or "")
                    if not t:
                        return None
                    try:
                        if "T" in t:
                            return datetime.fromisoformat(t.replace("Z", "+00:00")).replace(tzinfo=None)
                        return datetime.strptime(t[:10], "%Y-%m-%d")
                    except ValueError:
                        return None

                historias_r = consulta(
                    "historias_clinicas", (("eq", "paciente_documento", pac_doc),),
                    orden=("fecha", True)) if pac_doc else []

                hist_de_la_venta = None
                for h in historias_r:
                    h_dt = _a_fecha(h.get("fecha"))
                    if h_dt and fecha_original and h_dt <= fecha_original:
                        hist_de_la_venta = h
                        break
                if not hist_de_la_venta and historias_r:
                    hist_de_la_venta = historias_r[-1]

                copia_venta = (venta_r.get("rx_final_od") or venta_r.get("rx_final_oi"))
                _origen_formula = ""

                if hist_de_la_venta and copia_venta:
                    # Las dos existen: gana la que se corrigio mas tarde. Si no
                    # se ha corregido ninguna son iguales, y da lo mismo cual.
                    _tocada_hist = _a_fecha(hist_de_la_venta.get("modificado_fecha"))
                    _tocada_venta = _a_fecha(venta_r.get("modificado_fecha"))
                    _lejos = datetime(1900, 1, 1)
                    if (_tocada_venta or _lejos) > (_tocada_hist or _lejos):
                        usar_historia = False
                        _origen_formula = "de la factura, corregida el " + \
                            hora_co(venta_r.get("modificado_fecha"), "%d/%m/%Y")
                    else:
                        usar_historia = True
                        _origen_formula = "de la historia clínica del " + \
                            hora_co(hist_de_la_venta.get("fecha"), "%d/%m/%Y")
                        if _tocada_hist:
                            _origen_formula += ", corregida el " + \
                                hora_co(hist_de_la_venta.get("modificado_fecha"), "%d/%m/%Y")
                elif hist_de_la_venta:
                    # Facturas viejas, de antes de que la venta guardara copia.
                    usar_historia = True
                    _origen_formula = "de la historia clínica del " + \
                        hora_co(hist_de_la_venta.get("fecha"), "%d/%m/%Y")
                else:
                    # Formula externa o venta sin paciente: solo esta la copia.
                    usar_historia = False
                    _origen_formula = "de la propia factura"

                if usar_historia:
                    _f = hist_de_la_venta
                else:
                    _f = venta_r
                hist_r = {
                    "rx_final_od": _f.get("rx_final_od", "") or "",
                    "rx_final_oi": _f.get("rx_final_oi", "") or "",
                    "adicion": _f.get("adicion", "") or "",
                    "dp": _f.get("dp", "") or "",
                    # El OBS del papel sale de la propia venta, no de aqui.
                    "observaciones": "",
                }
                # La agudeza visual solo se captura al facturar, asi que sale
                # de la venta en los dos casos.
                detalles_rx_venta = {
                    "av_od": venta_r.get("av_od", ""), "av_oi": venta_r.get("av_oi", ""),
                    "av_cerca_od": venta_r.get("av_cerca_od", ""),
                    "av_cerca_oi": venta_r.get("av_cerca_oi", ""),
                }
                if hist_r["rx_final_od"] or hist_r["rx_final_oi"]:
                    st.caption(f"📐 Fórmula {_origen_formula}: "
                               f"OD `{format_rx_ui(hist_r['rx_final_od'])}` · "
                               f"OI `{format_rx_ui(hist_r['rx_final_oi'])}`")
                else:
                    st.caption("📐 Esta venta no tiene fórmula registrada.")

                st.markdown("---")
                st.markdown("**Selecciona los documentos a descargar:**")
                d1, d2, d3 = st.columns(3)

                # ── Documento 1: Factura (2 copias) ──────────────────────────────
                with d1:
                    with st.container(border=True):
                        st.markdown("**📄 Factura**")
                        st.caption("2 copias: cliente + óptica/caja")
                        try:
                            pdf_f = FPDFLegible(orientation="P", unit="mm", format="Letter")
                            pdf_f.set_compression(True)
                            pdf_f.add_page()
                            dibujar_media_carta(pdf_f, paciente_r, hist_r, venta_r, "COPIA CLIENTE", fecha_impresion=fecha_original)
                            pdf_f.add_page()
                            dibujar_media_carta(pdf_f, paciente_r, hist_r, venta_r, "COPIA ÓPTICA / CAJA", fecha_impresion=fecha_original)
                            pdf_bytes_f = bytes(pdf_f.output())
                            st.download_button(
                                "⬇️ Descargar Factura",
                                data=pdf_bytes_f,
                                file_name=f"Factura_{venta_r['numero_factura']}.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                                key=f"dl_fac_{venta_r['numero_factura']}"
                            )
                            # El MISMO pdf que se descarga arriba es el
                            # que se va a imprimir: un solo documento.
                            st.session_state[f"reimp_pdf_{venta_r['numero_factura']}"] = pdf_bytes_f
                        except Exception as e:
                            st.error(f"Error generando factura: {e}")

                # ── Documento 2: Orden de laboratorio ────────────────────────────
                with d2:
                    with st.container(border=True):
                        st.markdown("**🔬 Orden de Laboratorio**")
                        st.caption("Con Rx y datos del trabajo")
                        try:
                            pdf_o = FPDFLegible(orientation="P", unit="mm", format="Letter")
                            pdf_o.set_compression(True)
                            pdf_o.add_page()
                            dibujar_orden_laboratorio(pdf_o, paciente_r, hist_r, venta_r, fecha_impresion=fecha_original)
                            pdf_bytes_o = bytes(pdf_o.output())
                            st.download_button(
                                "⬇️ Descargar Orden de Lab",
                                data=pdf_bytes_o,
                                file_name=f"OrdenLab_{venta_r['numero_factura']}.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                                key=f"dl_ord_{venta_r['numero_factura']}"
                            )
                        except Exception as e:
                            st.error(f"Error generando orden: {e}")

                # ── Documento 3: Prescripción clínica ────────────────────────────
                with d3:
                    with st.container(border=True):
                        st.markdown("**📋 Prescripción Clínica**")
                        st.caption("Receta del optómetra")
                        if str(hist_r.get('observaciones', '')).upper() == "FÓRMULA EXTERNA":
                            st.info("📄 Esta venta usó una **fórmula externa** (traída por el paciente). "
                                    "La prescripción lo indica claramente en observaciones.")
                        try:
                            # Reconstruir detalles_rx desde la historia clínica
                            rx_od_r = hist_r.get("rx_final_od", "") or ""
                            rx_oi_r = hist_r.get("rx_final_oi", "") or ""
                            def _parse_rx(rx_str):
                                parts = str(rx_str).replace("(", "").replace(")", "").split()
                                sph = parts[0] if len(parts) > 0 else ""
                                cyl = parts[1] if len(parts) > 1 else ""
                                axis = parts[2] if len(parts) > 2 else ""
                                return sph, cyl, axis
                            esf_od_r, cil_od_r, eje_od_r = _parse_rx(rx_od_r)
                            esf_oi_r, cil_oi_r, eje_oi_r = _parse_rx(rx_oi_r)
                            dp_r = hist_r.get("dp", "") or ""
                            dp_parts = str(dp_r).split("/")
                            dp_od_r = dp_parts[0].strip() if dp_parts else ""
                            dp_oi_r = dp_parts[1].strip() if len(dp_parts) > 1 else dp_od_r
                            add_r = hist_r.get("adicion", "") or ""
                            # Si la venta trae AV real guardado, se usa; si no
                            # (ventas anteriores a este cambio), se asume 20/20
                            # como valor razonable por defecto.
                            detalles_rx_r = {
                                "esf_od": esf_od_r, "cil_od": cil_od_r, "eje_od": eje_od_r,
                                "esf_oi": esf_oi_r, "cil_oi": cil_oi_r, "eje_oi": eje_oi_r,
                                "dp_od": dp_od_r, "dp_oi": dp_oi_r,
                                "adicion": add_r,
                                "av_od": detalles_rx_venta.get("av_od") or "20/20",
                                "av_oi": detalles_rx_venta.get("av_oi") or "20/20",
                                "av_cerca_od": detalles_rx_venta.get("av_cerca_od", ""),
                                "av_cerca_oi": detalles_rx_venta.get("av_cerca_oi", ""),
                                "tipo_lente": "", "uso": "", "filtro": "", "prox_control": ""
                            }
                            pdf_p = FPDFLegible(orientation="P", unit="mm", format="Letter")
                            pdf_p.set_compression(True)
                            pdf_p.add_page()
                            dibujar_prescripcion_clinica(pdf_p, paciente_r, hist_r, detalles_rx_r, fecha_impresion=fecha_original)
                            pdf_bytes_p = bytes(pdf_p.output())
                            st.download_button(
                                "⬇️ Descargar Prescripción",
                                data=pdf_bytes_p,
                                file_name=f"Prescripcion_{venta_r['numero_factura']}.pdf",
                                mime="application/pdf",
                                use_container_width=True,
                                key=f"dl_presc_{venta_r['numero_factura']}"
                            )
                        except Exception as e:
                            st.error(f"Error generando prescripción: {e}")

                if not hist_r.get("rx_final_od") and not hist_r.get("rx_final_oi"):
                    st.warning("⚠️ No se encontró historia clínica con Rx para este paciente. La orden de laboratorio y prescripción irán sin datos de fórmula.")

                # Imprimir sin descargar: las dos copias de la factura,
                # con la fecha original de emisión.
                _pdf_reimp = st.session_state.get(
                    f"reimp_pdf_{venta_r['numero_factura']}")
                if _pdf_reimp:
                    st.divider()
                    st.markdown("**🖨️ Imprimir la factura directamente**")
                    st.caption("Sin descargar nada. Se imprime este mismo PDF, "
                               "con las dos copias.")
                    # Del mismo ancho que las tarjetas de descarga de
                    # arriba, para que no quede un boton rojo cruzando la
                    # pantalla entera.
                    _ci1, _ci2, _ci3 = st.columns(3)
                    with _ci1:
                        panel_impresion(_pdf_reimp)



# ------------------------------------------
# MÓDULO 3: CUADRE DE CAJA (DD/MM/YYYY)
# ------------------------------------------
elif modulo == "💵 Caja":
    styled_header("Caja: cuadre del día e historial", "💵")

    # ---------------------------------------------------------------
    # BASE INICIAL EN GAVETA — se registra UNA SOLA VEZ al día
    # ---------------------------------------------------------------
    # El registro vive en la tabla 'configuracion', que es global al
    # negocio y no por usuario: por eso, una vez que alguien confirma la
    # base del día, ningún otro usuario que abra sesión después vuelve a
    # verla pedida, y nadie puede modificarla hasta el día siguiente.
    # Junto con el valor se guarda la HORA exacta y QUIÉN la registró.
    #
    # La lectura se hace en cada ejecución y NO se cachea en session_state:
    # cachearla haría que (a) una sesión abierta desde ayer siguiera
    # creyendo que la base de hoy ya está confirmada al pasar la medianoche,
    # y (b) un usuario con la sesión abierta no viera la base que acaba de
    # registrar un compañero desde otro equipo.
    hoy_str_caja = now_co().strftime("%Y-%m-%d")
    CLAVES_BASE = ("base_caja_inicial", "base_caja_confirmada_fecha",
                   "base_caja_confirmada_hora", "base_caja_confirmada_por")

    def _leer_config_base():
        """Devuelve {clave: valor} de las claves de base de caja. Ante fallo
        de red devuelve None, para poder distinguir 'no hay registro' de
        'no se pudo consultar' y no bloquear el módulo por un error de red."""
        try:
            filas = consulta("configuracion", (("in", "clave", tuple(CLAVES_BASE)),),
                             columnas="clave,valor")
            return {f["clave"]: f["valor"] for f in filas}
        except Exception:
            return None

    cfg_base = _leer_config_base()
    lectura_fallida = cfg_base is None
    cfg_base = cfg_base or {}

    try:
        base_guardada = int(cfg_base.get("base_caja_inicial") or 50000)
    except (TypeError, ValueError):
        base_guardada = 50000

    base_confirmada_hoy = cfg_base.get("base_caja_confirmada_fecha") == hoy_str_caja
    # Si la consulta falló, se respeta lo que ya se había confirmado en esta
    # sesión para no volver a pedir la base por un corte momentáneo de red.
    if lectura_fallida and st.session_state.get("base_confirmada_sesion") == hoy_str_caja:
        base_confirmada_hoy = True

    # Pedir la base YA NO BLOQUEA el módulo. Antes, para mirar el cuadre de
    # ayer o corregir un gasto, había que confirmar primero la base de hoy
    # (y de paso fijarla, quizá sin haber contado la gaveta). Ahora se pide
    # arriba, sin cerrar el paso; mientras no se confirme, el efectivo de
    # HOY se calcula con la última base guardada y lo dice.
    if not base_confirmada_hoy:
        with st.container(border=True, key="caja_base_pendiente"):
            st.warning("🔒 Falta confirmar la **Base Inicial en Gaveta** de hoy. Puedes "
                       "consultar y registrar gastos mientras tanto; el efectivo de hoy se "
                       f"calcula con la última base guardada "
                       f"(**${format_currency_co(base_guardada)}**) hasta que la confirmes.")
            st.caption("Se registra una sola vez al día. Queda guardada la hora y el "
                       "usuario que la ingresó, y no vuelve a pedirse aunque entre otra persona.")
            # VACÍO a propósito. Antes venía con la última base guardada y
            # bastaba pulsar «Confirmar» sin contar la gaveta: la base se
            # repetía sola días seguidos (46.100 varios días en diciembre de
            # 2026). La cifra la tiene que escribir quien abre la caja.
            base_dia_nueva = st.number_input(
                "Base Inicial en Gaveta ($)", min_value=0,
                value=None, step=10000, key="base_caja_dia_input",
                placeholder="Cuenta la gaveta y escribe la cifra",
            )
            st.caption(f"La última confirmada: ${format_currency_co(base_guardada)}"
                       + (f" (el {fecha_corta(cfg_base.get('base_caja_confirmada_fecha'))})"
                          if cfg_base.get("base_caja_confirmada_fecha") else "")
                       + ". Solo de referencia: escribe la de hoy.")
            if st.button("✅ Confirmar base de hoy", type="primary", use_container_width=True,
                         disabled=base_dia_nueva is None):
                momento = now_co()
                try:
                    supabase.table("configuracion").upsert([
                        {"clave": "base_caja_inicial",           "valor": str(int(base_dia_nueva))},
                        {"clave": "base_caja_confirmada_fecha",  "valor": hoy_str_caja},
                        {"clave": "base_caja_confirmada_hora",   "valor": momento.isoformat()},
                        {"clave": "base_caja_confirmada_por",    "valor": st.session_state.get("user_info", {}).get("nombre", "Desconocido")},
                    ]).execute()
                    # Un renglón por día en el historial (⚙️ Configuración ›
                    # «Qué se cambió»): configuracion solo guarda la última,
                    # y sin esto no hay forma de ver qué base se puso cada día.
                    anotar_cambios(
                        "configuracion", "base_caja",
                        {"base_caja": f"{cfg_base.get('base_caja_confirmada_fecha') or '—'} · "
                                      f"${format_currency_co(base_guardada)}"},
                        {"base_caja": f"{hoy_str_caja} · "
                                      f"${format_currency_co(int(base_dia_nueva))}"})
                    st.session_state.base_confirmada_sesion = hoy_str_caja
                    st.session_state.global_toast = (
                        f"Base inicial registrada: ${format_currency_co(int(base_dia_nueva))} "
                        f"a las {momento.strftime('%H:%M')}"
                    )
                    limpiar_cache_datos()
                    st.rerun()
                except Exception:
                    st.error("No se pudo guardar la base inicial. Revisa la conexión "
                             "e inténtalo de nuevo.")

    # Ya confirmada: el valor queda BLOQUEADO hasta mañana. Se muestra como
    # dato de solo lectura -- antes era un number_input que reescribía la
    # base en cada cambio, lo que permitía alterarla a media jornada y
    # descuadraba el cierre respecto a lo que realmente había en la gaveta.
    base_caja_inicial = base_guardada
    hora_base = hora_co(cfg_base.get("base_caja_confirmada_hora"))
    quien_base = cfg_base.get("base_caja_confirmada_por") or "—"

    col_fc1, col_fc2 = st.columns([2, 1])
    with col_fc1:
        fecha_consulta = st.date_input("Selecciona la fecha a consultar:", now_co().date(), format="DD/MM/YYYY")
    with col_fc2:
        # Sin confirmar, aquí no va nada: el recuadro de arriba ya pide la
        # base y dice cuál se está usando. Repetir el rótulo «Base Inicial
        # en Gaveta» dos veces seguidas confundía cuál era cuál.
        if base_confirmada_hoy:
            st.markdown(
                '<div style="font-size:0.875rem; font-weight:500; color:#000; margin-bottom:4px;">'
                'Base Inicial en Gaveta ($)</div>'
                '<div style="background-color:#f2f2f2; border:1.5px solid #b0b0b0; border-radius:6px;'
                ' padding:8px 12px; font-size:0.9375rem; display:flex; align-items:center;'
                ' justify-content:space-between; gap:8px;">'
                f'<span style="font-weight:700;">${format_currency_co(base_caja_inicial)}</span>'
                '<span style="font-size:0.78em; color:#555;">🔒 bloqueada</span>'
                '</div>',
                unsafe_allow_html=True
            )
            st.caption(f"Registrada hoy a las **{hora_base}** por **{quien_base}**.")

    fecha_str = fecha_consulta.strftime("%Y-%m-%d")
    
    tab_resumen, tab_gastos, tab_gastos_mensuales = st.tabs(
        ["💰 Resumen y Movimientos", "💸 Registrar Gasto de Caja", "📅 Gastos Mensuales"]
    )

    # Las ANULADAS también: el dinero de esa venta sí entró ese día. Antes
    # se quitaban, y anular hoy una factura de la semana pasada le borraba
    # a aquel cuadre una entrada que había ocurrido. La devolución sale
    # aparte, como gasto del día en que se devuelve.
    _dia_desde, _dia_hasta = f"{fecha_str}T00:00:00-05:00", f"{fecha_str}T23:59:59-05:00"
    ventas = leer("las ventas del día", consulta, "ventas_facturacion",
                  (("gte", "fecha_venta", _dia_desde), ("lte", "fecha_venta", _dia_hasta)))
    # Sin los cobros anulados: un cobro deshecho no es dinero que entró.
    recaudos = cobros_vigentes(leer(
        "los cobros del día", consulta,
        "pagos_saldos", (("gte", "fecha_pago", _dia_desde), ("lte", "fecha_pago", _dia_hasta))))
    # gastos_que_cuentan y no gastos_vigentes: un gasto marcado «NO ES UN
    # GASTO» no es dinero que salió de la gaveta. Antes se restaba igual.
    gastos_todos_dia = gastos_que_cuentan(leer(
        "los gastos del día", consulta,
        "gastos_caja", (("gte", "fecha_gasto", _dia_desde), ("lte", "fecha_gasto", _dia_hasta))))
    # El cuadre diario solo se cierra con gastos DIARIOS (operativos).
    # Los MENSUALES (nómina, arriendo, facturas de proveedores) no
    # distorsionan el cierre de caja del día -- se reflejan aparte, en
    # el balance mensual.
    gastos = [g for g in gastos_todos_dia if str(g.get('tipo_gasto') or 'DIARIO').upper() == 'DIARIO']
    gastos_mensuales_dia = [g for g in gastos_todos_dia if str(g.get('tipo_gasto') or 'DIARIO').upper() == 'MENSUAL']

    with tab_resumen:
        if gastos_mensuales_dia:
            total_men_dia = sum(g.get('monto', 0) for g in gastos_mensuales_dia)
            st.caption(f"📅 Hoy también hay **{len(gastos_mensuales_dia)}**{pl(len(gastos_mensuales_dia), ' gasto(s) mensual(es)')} "
                       f"por ${format_currency_co(total_men_dia)}{pl(len(gastos_mensuales_dia), ', no incluido(s)')} en este cuadre diario: "
                       f"ver pestaña 'Gastos Mensuales'.")

        # La columna 'abono' NO se queda en lo que entró el día de la
        # venta: cada recaudo posterior la sube, hasta igualar el total.
        # Por eso, al reabrir el cuadre de un día pasado, las ventas de
        # ese día arrastraban también la plata que entró días después --
        # y esa misma plata ya se contaba otra vez en el día en que de
        # verdad se recaudó. Medido sobre los datos reales: 81 recaudos
        # por $18.137.000, repartidos en 55 días de venta; el día peor
        # quedaba inflado en $1.210.000. Además 27 de esos recaudos
        # ($6.640.000) cambiaron de efectivo a banco o al revés, así que
        # también caían en la casilla equivocada.
        #
        # El abono inicial se reconstruye sin necesidad de migrar nada:
        #     abono_inicial = abono - (todos los recaudos de esa factura)
        # Comprobado contra la base: nunca da negativo ni supera el total.
        try:
            _recaudos_dia = recaudos_por_factura(
                [v.get("numero_factura") for v in ventas])
        except Exception as _e_rec:
            _recaudos_dia = {}
            st.warning(f"⚠️ No se pudieron consultar los recaudos posteriores "
                       f"({_e_rec}). Si alguna venta de este día tenía saldo y "
                       f"ya se cobró, la cifra de abonos de abajo puede estar "
                       f"de más. Vuelve a cargar la página.")

        def _abono_inicial(v):
            return abono_inicial(v, _recaudos_dia)

        abono_efectivo = sum(_abono_inicial(v) for v in ventas if str(v.get('metodo_pago') or '').upper() == 'EFECTIVO')
        abono_bancos = sum(_abono_inicial(v) for v in ventas if str(v.get('metodo_pago') or '').upper() != 'EFECTIVO')

        recaudo_efectivo = sum(r.get('monto_pagado', 0) for r in recaudos if str(r.get('metodo_pago') or '').upper() == 'EFECTIVO')
        recaudo_bancos = sum(r.get('monto_pagado', 0) for r in recaudos if str(r.get('metodo_pago') or '').upper() != 'EFECTIVO')
        
        gastos_efectivo = sum(g.get('monto', 0) for g in gastos if str(g.get('metodo_pago') or '').upper() == 'EFECTIVO')

        efectivo_caja = base_caja_inicial + (abono_efectivo + recaudo_efectivo) - gastos_efectivo
        total_bancos = abono_bancos + recaudo_bancos

        st.markdown("### 💵 Resumen de Caja")
        with st.container(key="cifras_caja"):
            col_m1, col_m2, col_m3 = st.columns(3)
        col_m1.metric("💵 Efectivo Físico (En Gaveta)", f"${format_currency_co(efectivo_caja)}")
        if not base_confirmada_hoy and fecha_consulta == now_co().date():
            col_m1.caption("⚠️ Con la última base guardada: confirma la de hoy arriba.")
        col_m2.metric("🏦 Total Bancos (Digital)", f"${format_currency_co(total_bancos)}")
        col_m3.metric("✅ Flujo Total Diario", f"${format_currency_co(efectivo_caja + total_bancos + gastos_efectivo - base_caja_inicial)}")

        st.divider()
        st.markdown(f"#### 📜 Movimientos de Caja del Día ({fecha_consulta.strftime('%d/%m/%Y')})")
        
        # La hora de apertura ya no se inventa: es la que quedó registrada al
        # confirmar la base del día. Al consultar una fecha pasada no hay
        # registro de aquella jornada, así que se marca con "--:--".
        hora_apertura = hora_base if fecha_consulta == now_co().date() else "--:--"
        # Sin confirmar hoy, la fila decía «Apertura de Caja Inicial» con la
        # hora de la última confirmación (de otro día): parecía que la base
        # de hoy se había abierto sola. La cifra sigue contando para el
        # efectivo, como dice el aviso de arriba, pero dicha como es.
        if fecha_consulta == now_co().date() and not base_confirmada_hoy:
            _fecha_ult_base = fecha_corta(cfg_base.get("base_caja_confirmada_fecha"))
            _detalle_base = ("Base sin confirmar hoy (se usa la última"
                             + (f", del {_fecha_ult_base}" if _fecha_ult_base else "") + ")")
            hora_apertura = "—"
        elif fecha_consulta == now_co().date():
            _detalle_base = "Apertura de Caja Inicial"
        else:
            _detalle_base = "Base (la última guardada: la de ese día no quedó registrada)"
        movimientos = [{"Hora": hora_apertura, "Tipo": "BASE", "Detalle": _detalle_base, "Monto": base_caja_inicial, "Método": "EFECTIVO"}]
        for v in ventas:
            # Mismo criterio que el resumen de arriba: lo que entró ese
            # día, no el abono acumulado a día de hoy. Si no, la lista de
            # movimientos no sumaba lo que decía el total.
            _mto_venta = _abono_inicial(v)
            if _mto_venta > 0:
                # Las ventas menores (cordones, líquidos, etc.) no tienen un
                # titular real -- mostrar la descripción del producto es más
                # útil que "Fac #MEN-... - VENTA MENOR".
                es_venta_menor = str(v.get('numero_factura', '')).startswith('MEN-')
                detalle_venta = v.get('descripcion', '') if es_venta_menor else f"Fac #{formatear_numero_factura_display(v['numero_factura'])} - {v['titular_nombre']}"
                if str(v.get("estado") or "").upper() == "ANULADA":
                    detalle_venta += " (anulada después)"
                movimientos.append({"Hora": hora_co(v['fecha_venta']), "Tipo": "VENTA", "Detalle": detalle_venta, "Monto": _mto_venta, "Método": v['metodo_pago']})
        for r in recaudos:
            movimientos.append({"Hora": hora_co(r['fecha_pago']), "Tipo": "RECAUDO", "Detalle": f"Saldo Fac #{formatear_numero_factura_display(r['numero_factura'])}", "Monto": r['monto_pagado'], "Método": r['metodo_pago']})
        for g in gastos:
            movimientos.append({"Hora": hora_co(g['fecha_gasto']), "Tipo": "GASTO", "Detalle": str(g['descripcion']).upper(), "Monto": -g['monto'], "Método": g['metodo_pago']})
        
        if movimientos:
            df_mov = pd.DataFrame(movimientos).sort_values(by="Hora", ascending=False)
            
            def color_mov(val):
                if isinstance(val, (int, float)): return f"color: {'#E61B23' if val < 0 else '#00A650'}; font-weight: bold;"
                return ""
                
            st.dataframe(df_mov.style.map(color_mov, subset=['Monto']).format({"Monto": lambda x: f"${format_currency_co(abs(x))}"}), use_container_width=True, hide_index=True)
            st.download_button(label="📊 Descargar Historial a Excel (.xlsx)", data=functools.partial(convert_df_to_excel, df_mov, "Caja"), file_name=f"Movimientos_{fecha_str}.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st.info("No hay movimientos financieros en la fecha seleccionada.")

    with tab_gastos:
        st.markdown("### 💸 Registrar Salida de Dinero (Gasto)")
        _OPC_TIPO_GASTO = ["🗓️ Diario (operativo)",
                           "📅 Mensual (nómina, arriendo, facturas de proveedores...)"]

        # -------------------------------------------------------------
        # Pagos frecuentes: un toque rellena el formulario
        # -------------------------------------------------------------
        # La nómina es el 40 % de los gastos y casi siempre del mismo
        # valor; los buses, la consulta de la doctora, igual. Se escribían
        # a mano cada vez, y el mismo concepto acababa escrito de tres
        # maneras. Las fichas salen de los gastos de los últimos 90 días
        # (ver nucleo/frecuentes.py) y proponen un solo nombre.
        # Solo RELLENAN: guardar sigue siendo un toque aparte, con el
        # freno al doble clic y la confirmación de los valores altos.
        # Fichas y no una rejilla de botones: un bloque de atajos aparte
        # ya se probó y se quitó porque ocupaba media pantalla.
        try:
            # Solo los gastos de esos 90 días (desde el comienzo de aquel
            # día, para que la clave de la caché no cambie en cada clic).
            # Antes se traían los ~5.200 gastos enteros, y como cada gasto
            # guardado refresca la caché, registrar uno costaba seis viajes
            # a la base en la vuelta siguiente.
            _desde_frec = (now_co() - timedelta(days=91)).replace(
                hour=0, minute=0, second=0, microsecond=0)
            _frec = pagos_frecuentes(
                consulta("gastos_caja", (("gte", "fecha_gasto", _desde_frec.isoformat()),),
                         columnas="descripcion,monto,categoria_gasto,tipo_gasto,metodo_pago,"
                                  "fecha_gasto,estado", todas=True),
                now_co(), conocidos=CAT_POR_CONCEPTO, metodos=METODOS_PAGO_GASTO)
        except Exception as _e_frec:
            _frec = []
            reportar_fallo("calcular los pagos frecuentes", _e_frec, aviso=False)
        _frec_por_etiqueta = {f"{f['concepto']} · ${format_currency_co(f['monto'] or 0)}": f
                              for f in _frec}

        def _rellenar_frecuente():
            _sel = st.session_state.get("pago_frecuente")
            # Se desmarca enseguida: así cada toque es un botón, y volver
            # a tocar la misma ficha la aplica otra vez en vez de apagarla.
            st.session_state.pago_frecuente = None
            f = _frec_por_etiqueta.get(_sel)
            if not f:
                return
            ss = st.session_state
            ss.tipo_gasto_radio = _OPC_TIPO_GASTO[1] if f["tipo"] == "MENSUAL" else _OPC_TIPO_GASTO[0]
            ss.desc_gasto_input = f["concepto"]
            ss.monto_gasto_input = format_currency_co(f["monto"] or 0)
            if f.get("metodo") in METODOS_PAGO_GASTO:
                ss.metodo_gasto_input = f["metodo"]
            if f.get("categoria") in CATEGORIAS_GASTO:
                ss.categoria_gasto_input = f["categoria"]
            ss.pop("gasto_repetido", None)
            ss.pop("confirmar_gasto_alto", None)

        if _frec_por_etiqueta:
            st.pills("⚡ Pagos frecuentes", list(_frec_por_etiqueta), key="pago_frecuente",
                     on_change=_rellenar_frecuente,
                     help="Los gastos que más se repiten en los últimos 90 días, con su "
                          "valor habitual. Un toque rellena el formulario de abajo; revisa "
                          "y pulsa Guardar.")

        tipo_gasto_sel = st.radio(
            "Tipo de gasto:",
            _OPC_TIPO_GASTO,
            key="tipo_gasto_radio", horizontal=True,
        )
        es_mensual = tipo_gasto_sel.startswith("📅")
        if es_mensual:
            st.caption("Este gasto no se restará del cuadre de caja de hoy -- se reflejará en el "
                       "balance del mes, en la pestaña 'Gastos Mensuales'.")
        hay_categoria = columna_existe("gastos_caja", "categoria_gasto")

        col_g1, col_g2, col_g3 = st.columns([2, 1, 1])
        with col_g1:
            # Un solo campo, no dos: se escribe como siempre y, mientras
            # se escribe, se ofrecen los conceptos que ya se repiten. Un
            # desplegable de "atajos" aparte ocupaba media pantalla para
            # algo opcional y obligaba a decidir por dónde empezar.
            _concepto = st.selectbox(
                "Concepto / Descripción del Gasto",
                # Con los de las fichas: si no estuvieran en la lista, la
                # ficha no podría dejar el concepto puesto.
                list(dict.fromkeys([c for c, _ in CONCEPTOS_FRECUENTES]
                                   + [f["concepto"] for f in _frec])),
                index=None, accept_new_options=True,
                key="desc_gasto_input", on_change=on_concepto_gasto,
                placeholder="Escribe o elige el concepto",
            )
            desc_gasto = str(_concepto or "").strip().upper()
        with col_g2: monto_gasto = parse_money_co(st.text_input("Valor ($)", key="monto_gasto_input", on_change=on_monto_gasto_change))
        with col_g3: metodo_gasto = st.selectbox("Forma de Salida", METODOS_PAGO_GASTO, key="metodo_gasto_input")

        col_cat, _col_hueco = st.columns([2, 2])
        if hay_categoria:
            categoria_gasto = col_cat.selectbox(
                "Categoría del gasto",
                [CATEGORIA_SIN_ELEGIR] + CATEGORIAS_GASTO,
                key="categoria_gasto_input")
            with st.expander("¿Qué significa cada categoría?"):
                st.markdown(
                    "Qué CLASE de gasto es. Es independiente de si es diario "
                    "o mensual: un pago al laboratorio puede ser cualquiera "
                    "de los dos.\n\n"
                    "- **NOMINA** — personal de planta (asesores).\n"
                    "- **HONORARIOS POR CONSULTA** — la optómetra, que cobra "
                    "por paciente atendido.\n"
                    "- **HONORARIOS POR TURNO** — el doctor que cubre un día "
                    "completo.\n"
                    "- **OBLIGACIONES FINANCIERAS** — cuotas y abonos de "
                    "créditos (cooperativa, préstamos familiares). Amortizan "
                    "deuda, no son costo de operar.\n"
                    "- **RETIROS DEL PROPIETARIO** — dinero que toma el "
                    "dueño. No es costo de operar, es reparto de utilidad: "
                    "mezclarlo hace que el negocio parezca menos rentable de "
                    "lo que es.\n"
                    "- **DEVOLUCIONES A CLIENTES** — devolver parte de una "
                    "venta que sigue en pie (un descuento después, un "
                    "reembolso parcial). Cuenta como gasto.\n"
                    "- **DEVOLUCIÓN POR ANULACIÓN** — la anota sola la app al "
                    "anular una factura. Sale de la caja, pero no cuenta como "
                    "gasto: la venta ya se quitó de lo facturado.\n"
                    "- **NO ES UN GASTO** — lo que se anotó aquí por error. "
                    "La analítica lo ignora, pero la fila no se pierde.")
        else:
            categoria_gasto = None
            st.caption("ℹ️ Para clasificar por categoría (nómina, laboratorio, arriendo…) "
                       "falta añadir la columna `categoria_gasto` en Supabase.")

        # Eco del importe interpretado: la persona ve exactamente lo que se
        # va a guardar ANTES de guardarlo. Es la defensa más simple contra
        # un cero de más, que en un campo de texto pasa desapercibido.
        if monto_gasto > 0:
            if monto_gasto >= UMBRAL_GASTO_ALTO:
                st.warning(f"🔎 Vas a registrar **${format_currency_co(monto_gasto)}**. "
                           f"Es un importe alto: confirma que está bien escrito.")
                confirmado = st.checkbox(
                    f"Sí, el gasto es de ${format_currency_co(monto_gasto)}",
                    key="confirmar_gasto_alto")
            else:
                st.caption(f"Se guardará: **${format_currency_co(monto_gasto)}**")
                confirmado = True
        else:
            confirmado = True

        _aviso_desc = revisar_descripcion_gasto(desc_gasto)
        if _aviso_desc:
            st.info(f"✏️ {_aviso_desc}")

        def _guardar_gasto():
            fila_gasto = {
                "descripcion": desc_gasto, "monto": monto_gasto, "metodo_pago": metodo_gasto,
                "fecha_gasto": now_co().isoformat(),
                "tipo_gasto": "MENSUAL" if es_mensual else "DIARIO",
            }
            if hay_categoria:
                fila_gasto["categoria_gasto"] = categoria_gasto
            supabase.table("gastos_caja").insert(fila_gasto).execute()
            st.session_state.pop("gasto_repetido", None)
            st.session_state.global_toast = "Gasto registrado correctamente."
            st.session_state.trigger_clear_gastos = True
            limpiar_cache_datos()
            st.rerun()

        if st.button("💾 Guardar Gasto de Caja", type="primary", use_container_width=True):
            if not desc_gasto or monto_gasto <= 0:
                st.warning("⚠️ Ingresa una descripción y valor válidos.")
            elif hay_categoria and categoria_gasto == CATEGORIA_SIN_ELEGIR:
                st.warning("⚠️ Elige la categoría del gasto. Sin ella el gasto "
                           "no aparece en el desglose mensual.")
            elif not confirmado:
                st.error(f"Marca la casilla de confirmación para registrar "
                         f"${format_currency_co(monto_gasto)}.")
            else:
                # Freno al doble clic: si ya hay un gasto idéntico de hace
                # un momento, no se guarda a ciegas. Se pregunta, porque
                # dos gastos iguales el mismo día existen de verdad.
                _ya = gasto_igual_reciente(desc_gasto, monto_gasto)
                if _ya:
                    st.session_state.gasto_repetido = {
                        "hora": hora_co(_ya.get("fecha_gasto"), "%H:%M"),
                        "desc": desc_gasto, "monto": monto_gasto}
                    st.rerun()
                _guardar_gasto()

        _rep = st.session_state.get("gasto_repetido")
        if _rep:
            st.error(
                f"🛑 **Esto ya se registró a las {_rep['hora']}:** "
                f"«{_rep['desc']}» por ${format_currency_co(_rep['monto'])}.\n\n"
                f"Si le diste dos veces al botón, **no lo guardes otra vez**: "
                f"el gasto ya está. Si de verdad son dos gastos distintos del "
                f"mismo valor, dilo abajo.")
            _rc1, _rc2 = st.columns(2)
            if _rc1.button("Fue un doble clic, no lo guardes",
                           use_container_width=True, key="dup_no"):
                st.session_state.pop("gasto_repetido", None)
                st.session_state.trigger_clear_gastos = True
                st.session_state.global_toast = "Listo: el gasto no se guardó otra vez."
                st.session_state.global_toast_icon = "👍"
                st.rerun()
            if _rc2.button("Sí, son dos gastos distintos", type="primary",
                           use_container_width=True, key="dup_si"):
                _guardar_gasto()

        st.divider()
        st.markdown("#### ✏️ Corregir Gastos Recientes")
        st.caption("¿Te equivocaste en un gasto? Con **✏️ Corregir** cambias el concepto, "
                   "el valor, la forma de salida, el día, el tipo o la categoría, sin "
                   "borrarlo y volver a crearlo, o lo anulas si se anotó por error. El tipo "
                   "y la categoría también se cambian directamente en cada fila.")
        dias_reclasificar = st.slider("Ver gastos de los últimos N días:", 1, 30, 7, key="dias_reclasificar")
        limite_reclasificar = (now_co() - timedelta(days=dias_reclasificar)).replace(
            minute=0, second=0, microsecond=0).isoformat()
        _gastos_periodo = consulta("gastos_caja", (("gte", "fecha_gasto", limite_reclasificar),),
                                   orden=("fecha_gasto", True))
        gastos_recientes = gastos_vigentes(_gastos_periodo)
        _gastos_anulados = [g for g in _gastos_periodo if g not in gastos_recientes]

        # La actualización se hace por id_gasto, la clave real de la fila.
        # Antes se identificaba por la terna fecha+descripción+monto: dos
        # gastos idénticos el mismo día -- por ejemplo dos "ROSA NOMINA" de
        # $40.000, que ocurren de verdad -- se modificaban AMBOS a la vez.
        _hay_auditoria_gasto = columna_existe("gastos_caja", "modificado_por")

        def _actualizar_gasto(gasto, cambios):
            id_g = gasto.get("id_gasto")
            # Reclasificar cambia en qué casilla cae el dinero, y de ahí
            # salen las gráficas del mes: conviene saber quién lo movió.
            if _hay_auditoria_gasto:
                cambios = {**cambios, **sello_auditoria()}
            q = supabase.table("gastos_caja").update(cambios)
            if id_g is not None:
                q = q.eq("id_gasto", id_g)
            else:
                # Respaldo para filas sin id: se conserva el criterio antiguo
                # avisando de que puede alcanzar a más de una.
                q = (q.eq("fecha_gasto", gasto["fecha_gasto"])
                      .eq("descripcion", gasto["descripcion"])
                      .eq("monto", gasto["monto"]))
            q.execute()
            anotar_cambios("gastos_caja", id_g, gasto, cambios)
            # La analítica lee los gastos de una caché: el update de arriba
            # la vacía solo (ver _ClienteQueLimpia).

        # Qué gastos nacieron de un pago a laboratorio. El pago guarda el
        # id de su gasto, y su valor, forma de pago y día se corrigen desde
        # «Pagos a Laboratorios», que mueve los dos a la vez. Si se
        # cambiaran aquí, el pago diría una cosa y la caja otra. Son 107 de
        # 5.148 gastos. La tabla de pagos es pequeña: se lee entera y se
        # compara como texto, porque el id llega como número en una tabla
        # y como texto en la otra.
        _ids_pago_lab = set()
        _enlace_desconocido = False
        if _gastos_periodo:
            try:
                # todas=True: sin paginar, pasadas las 1.000 filas de
                # pagos a laboratorio los demás no llegaban.
                _ids_pago_lab = {
                    str(p.get("id_gasto")) for p in consulta(
                        "pagos_laboratorio", columnas="id_gasto", todas=True)
                    if p.get("id_gasto") not in (None, "", "ERROR")}
            except Exception as _e_enl:
                # Sin saber cuáles están atados a un pago, se bloquea el
                # dinero en TODOS: es preferible no dejar corregir un rato a
                # dejar que la caja y los pagos se descuadren.
                _enlace_desconocido = True
                reportar_fallo(
                    "comprobar qué gastos vienen de un pago a laboratorio. Mientras "
                    "tanto no se deja cambiar el valor, la forma de salida ni el día "
                    "de ningún gasto desde aquí", _e_enl)

        def _abrir_edicion_gasto(g):
            """Rellena el editor con lo que tiene el gasto. Va en el on_click
            del botón: así se escribe en session_state ANTES de que existan
            los campos en esta pasada, que es lo único que Streamlit
            permite."""
            gid = g.get("id_gasto")
            ss = st.session_state
            ss.gasto_editando = gid
            ss[f"eg_desc_{gid}"] = str(g.get("descripcion") or "")
            ss[f"eg_monto_{gid}"] = format_currency_co(int(float(g.get("monto") or 0)))
            ss[f"eg_metodo_{gid}"] = str(g.get("metodo_pago") or "DESCONOCIDO").upper()
            _dt = fecha_co(g.get("fecha_gasto"))
            ss[f"eg_fecha_{gid}"] = _dt.date() if _dt else now_co().date()
            ss[f"eg_tipo_{gid}"] = str(g.get("tipo_gasto") or "DIARIO").upper()
            ss[f"eg_cat_{gid}"] = str(g.get("categoria_gasto") or CATEGORIA_POR_DEFECTO)
            ss.pop(f"eg_alto_{gid}", None)

        def _cerrar_edicion_gasto():
            st.session_state.pop("gasto_editando", None)

        def _formatear_monto_edicion(clave):
            st.session_state[clave] = formatear_campo_money(st.session_state[clave])

        def _editor_de_gasto(g, enlazado):
            gid = g.get("id_gasto")
            # Streamlit borra el valor de un campo en cuanto deja de
            # dibujarse. Con el editor abierto, irse a otro módulo y volver
            # dejaba «gasto_editando» puesto pero los campos vacíos, y leerlos
            # reventaba. Si falta alguno, se vuelve a rellenar desde el gasto.
            if any(f"eg_{c}_{gid}" not in st.session_state
                   for c in ("desc", "monto", "metodo", "fecha", "tipo", "cat")):
                _abrir_edicion_gasto(g)
            bloqueados = CAMPOS_DEL_PAGO_LAB if enlazado else ()
            if enlazado:
                st.info(
                    "🔗 Este gasto nació de un **pago a laboratorio**. El valor, la "
                    "forma de salida y el día se corrigen desde **🧾 Pagos a "
                    "Laboratorios**, que cambia el pago y el gasto a la vez: si se "
                    "cambiaran aquí, el pago y la caja dejarían de cuadrar. El "
                    "concepto, el tipo y la categoría sí se cambian aquí.")
            e1, e2, e3 = st.columns([2, 1, 1])
            nuevo_desc = e1.text_input("Concepto", key=f"eg_desc_{gid}")
            nuevo_monto = parse_money_co(e2.text_input(
                "Valor ($)", key=f"eg_monto_{gid}",
                on_change=_formatear_monto_edicion, args=(f"eg_monto_{gid}",),
                disabled="monto" in bloqueados))
            # 4.702 gastos migrados traen la forma de pago DESCONOCIDO. Si
            # no estuviera en la lista, abrir y guardar sin tocar ese campo
            # la cambiaría sin que nadie lo pidiera.
            _met_actual = st.session_state[f"eg_metodo_{gid}"]
            _metodos = METODOS_PAGO_GASTO + (
                [_met_actual] if _met_actual not in METODOS_PAGO_GASTO else [])
            nuevo_metodo = e3.selectbox(
                "Forma de salida", _metodos, key=f"eg_metodo_{gid}",
                disabled="metodo_pago" in bloqueados)
            e4, e5, e6 = st.columns([1, 1, 2])
            nueva_fecha = e4.date_input(
                "Día", key=f"eg_fecha_{gid}", max_value=now_co().date(),
                format="DD/MM/YYYY", disabled="fecha_gasto" in bloqueados)
            nuevo_tipo = e5.selectbox(
                "Tipo", ["DIARIO", "MENSUAL"], key=f"eg_tipo_{gid}",
                format_func=lambda t: "🗓️ Diario" if t == "DIARIO" else "📅 Mensual")
            propuesto = {
                "descripcion": nuevo_desc, "monto": nuevo_monto,
                "metodo_pago": nuevo_metodo,
                "fecha_gasto": mover_a_fecha(g.get("fecha_gasto"), nueva_fecha),
                "tipo_gasto": nuevo_tipo,
            }
            if hay_categoria:
                _cat_actual = st.session_state[f"eg_cat_{gid}"]
                _cats = CATEGORIAS_GASTO + (
                    [_cat_actual] if _cat_actual not in CATEGORIAS_GASTO else [])
                propuesto["categoria_gasto"] = e6.selectbox(
                    "Categoría", _cats, key=f"eg_cat_{gid}")

            cambios = cambios_de_gasto(g, propuesto, bloqueados)

            # Lo que se va a guardar, antes de guardarlo: la misma defensa
            # que al registrar, contra un cero de más que en un campo de
            # texto no se ve.
            _nombres = {"descripcion": "Concepto", "monto": "Valor",
                        "metodo_pago": "Forma de salida", "fecha_gasto": "Día",
                        "tipo_gasto": "Tipo", "categoria_gasto": "Categoría"}

            def _mostrar(campo, valor):
                if campo == "monto":
                    return f"${format_currency_co(int(float(valor or 0)))}"
                if campo == "fecha_gasto":
                    return hora_co(valor, "%d/%m/%Y")
                return str(valor or "—")

            confirmado = True
            if cambios:
                st.caption("Se guardará: " + " · ".join(
                    f"**{_nombres[c]}** {_mostrar(c, g.get(c))} → {_mostrar(c, v)}"
                    for c, v in cambios.items()))
                if cambios.get("monto", 0) >= UMBRAL_GASTO_ALTO:
                    st.warning(f"🔎 El valor nuevo es **${format_currency_co(cambios['monto'])}**. "
                               f"Es un importe alto: confirma que está bien escrito.")
                    confirmado = st.checkbox(
                        f"Sí, el gasto es de ${format_currency_co(cambios['monto'])}",
                        key=f"eg_alto_{gid}")
                # Cambiar el dinero o el día de un gasto diario cambia el
                # cuadre de ese día, y si es de otro día, ese cuadre ya se
                # hizo. No se bloquea -- corregir es justo para eso --, pero
                # se dice.
                _dias = {hora_co(g.get("fecha_gasto"), "%d/%m/%Y"),
                         hora_co(propuesto["fecha_gasto"], "%d/%m/%Y")}
                _hoy_txt = now_co().strftime("%d/%m/%Y")
                _toca_caja = ({"monto", "metodo_pago", "fecha_gasto", "tipo_gasto"} & set(cambios)
                              and "DIARIO" in (str(g.get("tipo_gasto") or "DIARIO").upper(), nuevo_tipo))
                if _toca_caja and _dias - {_hoy_txt}:
                    st.caption("⚠️ Esto cambia el cuadre de caja del "
                               + " y del ".join(sorted(_dias - {_hoy_txt})) + ".")

            b1, b2 = st.columns(2)
            if b1.button("💾 Guardar cambios", type="primary", use_container_width=True,
                         key=f"eg_guardar_{gid}", disabled=not cambios):
                _problema = problema_al_corregir({**g, **cambios}, now_co().date())
                if _problema:
                    st.error(f"⚠️ {_problema}")
                elif not confirmado:
                    st.error(f"Marca la casilla de confirmación para guardar "
                             f"${format_currency_co(cambios['monto'])}.")
                else:
                    try:
                        _actualizar_gasto(g, cambios)
                    except Exception as _e_corr:
                        reportar_fallo(
                            f"guardar la corrección del gasto «{g.get('descripcion', '')}». "
                            f"El gasto sigue como estaba", _e_corr)
                    else:
                        _cerrar_edicion_gasto()
                        st.session_state.global_toast = (
                            f"Gasto corregido: {', '.join(_nombres[c].lower() for c in cambios)}.")
                        st.rerun()
            b2.button("Cancelar", use_container_width=True, key=f"eg_cancelar_{gid}",
                      on_click=_cerrar_edicion_gasto)

            # Anular. Hasta ahora, para quitar un gasto anotado por error
            # había que ponerle la categoría «NO ES UN GASTO», un truco que
            # había que saber. El estado ANULADO ya existía (lo usan los
            # pagos a laboratorio) y todas las sumas lo respetan: la fila se
            # queda, para saber que existió y quién la quitó, y deja de
            # contar. Se puede recuperar justo debajo de la lista.
            if enlazado:
                st.caption("🗑️ Para quitarlo, anula el abono en 🧾 Pagos a Laboratorios: "
                           "se lleva el gasto con él.")
            else:
                _a1, _a2 = st.columns([3, 1])
                _seguro = _a1.checkbox(
                    f"Anular este gasto: se anotó por error y no salió dinero "
                    f"(${format_currency_co(int(float(g.get('monto') or 0)))})",
                    key=f"eg_anular_ok_{gid}")
                if _a2.button("🗑️ Anular", use_container_width=True,
                              key=f"eg_anular_{gid}", disabled=not _seguro):
                    try:
                        _actualizar_gasto(g, {"estado": "ANULADO"})
                    except Exception as _e_anu:
                        reportar_fallo(
                            f"anular el gasto «{g.get('descripcion', '')}». "
                            f"Sigue contando en la caja", _e_anu)
                    else:
                        _cerrar_edicion_gasto()
                        st.session_state.global_toast = (
                            f"Gasto anulado: {g.get('descripcion', '')} -- "
                            f"${format_currency_co(int(float(g.get('monto') or 0)))}. "
                            f"Si fue un error, se recupera debajo de la lista.")
                        st.rerun()

        if gastos_recientes:
            for idx, g in enumerate(gastos_recientes):
                tipo_actual = str(g.get("tipo_gasto") or "DIARIO").upper()
                cat_actual = str(g.get("categoria_gasto") or CATEGORIA_POR_DEFECTO)
                _gid = g.get("id_gasto")
                _enlazado = _enlace_desconocido or str(_gid) in _ids_pago_lab
                with st.container(border=True):
                    gc1, gc2, gc3, gc4 = st.columns([3, 1, 1, 1])
                    fecha_g = hora_co(g.get("fecha_gasto"), "%d/%m/%Y %H:%M")
                    gc1.markdown(f"**{g.get('descripcion','')}** -- ${format_currency_co(g.get('monto',0))} "
                                 f"· {fecha_g} · {'📅 Mensual' if tipo_actual == 'MENSUAL' else '🗓️ Diario'}"
                                 + (f" · 🏷️ {cat_actual}" if hay_categoria else "")
                                 + (" · 🔗 pago a laboratorio"
                                    if str(_gid) in _ids_pago_lab else ""))

                    if _gid is not None and st.session_state.get("gasto_editando") == _gid:
                        _editor_de_gasto(g, _enlazado)
                        continue

                    gc4.button("✏️ Corregir", key=f"editar_gasto_{_gid}",
                               use_container_width=True, disabled=_gid is None,
                               on_click=_abrir_edicion_gasto, args=(g,),
                               help=None if _gid is not None else
                               "Este gasto no tiene identificador y no se puede corregir aquí.")

                    if tipo_actual == "DIARIO":
                        if gc3.button("➡️ Pasar a Mensual", key=f"a_mensual_{idx}", use_container_width=True):
                            _actualizar_gasto(g, {"tipo_gasto": "MENSUAL"})
                            st.session_state.global_toast = f"'{g.get('descripcion','')}' ahora es un gasto mensual."
                            limpiar_cache_datos()
                            st.rerun()
                    else:
                        if gc3.button("⬅️ Pasar a Diario", key=f"a_diario_{idx}", use_container_width=True):
                            _actualizar_gasto(g, {"tipo_gasto": "DIARIO"})
                            st.session_state.global_toast = f"'{g.get('descripcion','')}' ahora es un gasto diario."
                            st.rerun()

                    if hay_categoria:
                        opciones_cat = CATEGORIAS_GASTO + ([CATEGORIA_POR_DEFECTO]
                                                           if cat_actual not in CATEGORIAS_GASTO else [])
                        nueva_cat = gc2.selectbox(
                            "Categoría", opciones_cat,
                            index=opciones_cat.index(cat_actual) if cat_actual in opciones_cat else 0,
                            key=f"cat_gasto_{idx}", label_visibility="collapsed")
                        if nueva_cat != cat_actual:
                            if gc2.button("💾", key=f"guardar_cat_{idx}", use_container_width=True,
                                          help=f"Clasificar como {nueva_cat}"):
                                _actualizar_gasto(g, {"categoria_gasto": nueva_cat})
                                st.session_state.global_toast = f"'{g.get('descripcion','')}' → {nueva_cat}"
                                st.rerun()
        else:
            st.info(f"No hay gastos registrados en los últimos {dias_reclasificar}{pl(dias_reclasificar, ' día(s)')}.")

        if _gastos_anulados:
            with st.expander(f"🗑️ Gastos anulados en estos días ({len(_gastos_anulados)})"):
                st.caption("No cuentan en la caja ni en la analítica. Si alguno se anuló "
                           "por error, recupéralo.")
                for g in _gastos_anulados:
                    _gid = g.get("id_gasto")
                    ga1, ga2 = st.columns([4, 1])
                    ga1.markdown(
                        f"~~{g.get('descripcion', '')}~~ -- ${format_currency_co(g.get('monto', 0))} "
                        f"· {hora_co(g.get('fecha_gasto'), '%d/%m/%Y %H:%M')}"
                        + (f" · anulado por {g['modificado_por']}" if g.get("modificado_por") else ""))
                    # Los de un pago a laboratorio vuelven desde allí, con
                    # su abono; aquí quedaría un gasto sin su pago.
                    if str(_gid) in _ids_pago_lab or _enlace_desconocido or _gid is None:
                        continue
                    if ga2.button("↩️ Recuperar", key=f"recuperar_gasto_{_gid}",
                                  use_container_width=True):
                        try:
                            _actualizar_gasto(g, {"estado": "ACTIVO"})
                        except Exception as _e_rec_g:
                            reportar_fallo(f"recuperar el gasto «{g.get('descripcion', '')}»",
                                           _e_rec_g)
                        else:
                            st.session_state.global_toast = (
                                f"Gasto recuperado: {g.get('descripcion', '')}. "
                                f"Vuelve a contar en la caja.")
                            st.rerun()

    with tab_gastos_mensuales:
        st.markdown("### 📅 Balance de Gastos Mensuales")
        st.caption("Gastos grandes recurrentes (nómina, arriendo, pagos a proveedores) que no forman "
                   "parte del cuadre de caja del día a día, comparados contra el ingreso del mes.")

        hoy_gm = now_co()
        meses_atras = st.slider("Meses hacia atrás a mostrar:", 1, 12, 6, key="meses_gastos_mensuales")
        mes_opciones = [(hoy_gm - pd.DateOffset(months=i)).strftime("%Y-%m") for i in range(meses_atras)]
        mes_sel_gm = st.selectbox("Mes a consultar:", mes_opciones, format_func=nombre_mes,
                                  key="mes_gastos_mensuales")

        inicio_mes = f"{mes_sel_gm}-01T00:00:00-05:00"
        anio_gm, mes_num_gm = int(mes_sel_gm[:4]), int(mes_sel_gm[5:7])
        ultimo_dia = calendar.monthrange(anio_gm, mes_num_gm)[1]
        fin_mes = f"{mes_sel_gm}-{ultimo_dia:02d}T23:59:59-05:00"

        gastos_mes = gastos_que_cuentan(consulta(
            "gastos_caja", (("eq", "tipo_gasto", "MENSUAL"),
                            ("gte", "fecha_gasto", inicio_mes), ("lte", "fecha_gasto", fin_mes))))
        ventas_mes_gm = consulta(
            "ventas_facturacion",
            # Con las anuladas: para lo que ENTRÓ en caja cuentan (su
            # devolución sale aparte, como gasto); para lo facturado, no.
            (("gte", "fecha_venta", inicio_mes), ("lte", "fecha_venta", fin_mes)), todas=True)
        # Antes se pedía solo 'monto': sin 'estado', los anulados parecían
        # activos y se sumaban. En diciembre de 2026 inflaba esta cifra en
        # 197.000 (dos anulados y uno «NO ES UN GASTO»).
        gastos_diarios_mes = gastos_que_cuentan(consulta(
            "gastos_caja", (("eq", "tipo_gasto", "DIARIO"),
                            ("gte", "fecha_gasto", inicio_mes), ("lte", "fecha_gasto", fin_mes)),
            columnas="monto,estado,categoria_gasto"))

        # "Ingresos del Mes" sumaba v["total"]: lo FACTURADO, incluida la
        # plata que todavía no se ha cobrado. Y abajo se le restaban
        # gastos realmente pagados, así que el Balance Neto comparaba lo
        # vendido contra lo gastado -- dos cosas distintas. Un mes con
        # mucha venta a crédito salía en verde sin que hubiera entrado
        # esa plata.
        #
        # Ahora cuenta lo que de verdad entró dentro del mes:
        #   · el abono inicial de las ventas del mes, y
        #   · los saldos cobrados dentro del mes, sean de la venta que
        #     sean, incluidas ventas de meses anteriores.
        total_facturado_mes = sum(v.get("total", 0) for v in ventas_mes_gm
                                  if str(v.get("estado") or "").upper() != "ANULADA")
        _fallo_ingresos = False
        try:
            _rec_mes = recaudos_por_factura(
                [v.get("numero_factura") for v in ventas_mes_gm])
            total_abonos_mes = sum(abono_inicial(v, _rec_mes) for v in ventas_mes_gm)
            # Para «por cobrar», solo las que siguen en pie: lo de una anulada
            # ya no se va a cobrar, se devolvió.
            _abonos_vivas_mes = sum(abono_inicial(v, _rec_mes) for v in ventas_mes_gm
                                    if str(v.get("estado") or "").upper() != "ANULADA")
            total_recaudos_mes = sum(
                int(float(p.get("monto_pagado") or 0))
                for p in cobros_vigentes(consulta(
                    "pagos_saldos",
                    (("gte", "fecha_pago", inicio_mes), ("lte", "fecha_pago", fin_mes)),
                    columnas="monto_pagado" + (",estado" if cobros_tienen_estado() else ""))))
            total_ingresos_mes = total_abonos_mes + total_recaudos_mes
        except Exception as _e_ing:
            _fallo_ingresos = True
            total_ingresos_mes = 0
            st.error(f"⚠️ No se pudieron consultar los recaudos del mes ({_e_ing}), "
                     f"así que no se puede calcular lo que entró en caja. Vuelve a "
                     f"cargar la página antes de fiarte del balance.")

        total_gastos_mensuales = sum(g.get("monto", 0) for g in gastos_mes)
        total_gastos_diarios_mes = sum(g.get("monto", 0) for g in gastos_diarios_mes)
        balance_neto = total_ingresos_mes - total_gastos_mensuales - total_gastos_diarios_mes

        with st.container(key="cifras_gastos_mes"):
            bm1, bm2, bm3, bm4 = st.columns(4)
        bm1.metric("💰 Ingresos del Mes", f"${format_currency_co(total_ingresos_mes)}")
        bm2.metric("📅 Gastos Mensuales", f"${format_currency_co(total_gastos_mensuales)}")
        bm3.metric("🗓️ Gastos diarios del mes", f"${format_currency_co(total_gastos_diarios_mes)}")
        bm4.metric("✅ Balance Neto del Mes", f"${format_currency_co(balance_neto)}")
        if not _fallo_ingresos:
            _pend_mes = total_facturado_mes - _abonos_vivas_mes
            st.caption(
                f"«Ingresos» es la plata que **entró en caja** este mes: "
                f"${format_currency_co(total_abonos_mes)} de abonos de las ventas del mes "
                f"+ ${format_currency_co(total_recaudos_mes)} de saldos cobrados dentro del mes "
                f"(de cualquier venta, también de meses anteriores). "
                f"Facturado en el mes: **${format_currency_co(total_facturado_mes)}**"
                + (f", de los cuales quedan **${format_currency_co(_pend_mes)}** por cobrar."
                   if _pend_mes > 0 else "."))

        st.divider()
        if gastos_mes:
            df_gm = pd.DataFrame(gastos_mes)[["fecha_gasto", "descripcion", "monto", "metodo_pago"]]
            df_gm["fecha_gasto"] = df_gm["fecha_gasto"].str[:10]
            df_gm = df_gm.sort_values("fecha_gasto", ascending=False)
            st.dataframe(
                df_gm.style.format({"monto": lambda x: f"${format_currency_co(x)}"}),
                use_container_width=True, hide_index=True,
                column_config={"fecha_gasto": "Fecha", "descripcion": "Concepto",
                               "monto": "Valor", "metodo_pago": "Método"}
            )
        else:
            st.info(f"No hay gastos mensuales registrados en {nombre_mes(mes_sel_gm).lower()}.")

# ------------------------------------------
# MÓDULO 4: INVENTARIO BODEGA
# ------------------------------------------
elif modulo == "📦 Inventario":
    styled_header("Gestión de Bodega y Vitrinas", "📦")

    _hay_estado_inv = columna_existe("inventario", "estado")
    _hay_ficha_montura = columna_existe("inventario", "modelo")
    _hay_movimientos = tabla_existe("movimientos_inventario")

    inventario = leer("el inventario", consulta, "inventario", orden=("marca", False), todas=True)
    _movs_todos = (leer("los movimientos del inventario", consulta, "movimientos_inventario",
                        orden=("fecha", True), todas=True)
                   if _hay_movimientos else [])

    def _esta_activo(p):
        """Un producto descontinuado sigue existiendo, pero no cuenta."""
        return str(p.get("estado") or "ACTIVO").upper() != "DESCONTINUADO"

    _inv_activo = [p for p in inventario if _esta_activo(p)]

    def _etiqueta_prod(p):
        _d = str(p.get("descripcion") or "")
        return (f"{p.get('codigo','')} · {str(p.get('marca') or '').upper()} · "
                f"{_d[:38]}{'…' if len(_d) > 38 else ''} · "
                f"stock {cantidad_inv(p.get('cantidad'))}"
                + ("" if _esta_activo(p) else "  (descontinuado)"))

    # Marca y proveedor salen de lo que ya está registrado, y se usan tanto
    # al registrar como al editar. Viven aquí arriba porque el catálogo
    # ahora también edita, y se dibuja antes que la pestaña de registro.
    _marcas_inv = opciones_de(inventario, "marca")
    _provs_inv = opciones_de(inventario, "proveedor")

    def _indice(lista, valor):
        v = str(valor or "").strip().upper()
        return lista.index(v) if v in lista else None

    def _esc(t):
        """Para meter texto de la base de datos dentro de HTML sin romperlo."""
        return (str(t or "").replace("&", "&amp;")
                .replace("<", "&lt;").replace(">", "&gt;"))

    # -----------------------------------------------------------------
    # LAS SEÑALES DE CADA PRODUCTO
    # -----------------------------------------------------------------
    # El catálogo era una tabla que solo se podía leer: para saber qué
    # necesitaba atención había que mirar fila por fila y acordarse de qué
    # se estaba buscando. Estas cuatro señales son las cosas que de verdad
    # hay que mirar en una óptica, y ahora se calculan una vez y se usan
    # en el aviso de arriba, en los filtros y en la propia tabla.
    def _senales(p):
        cant = cantidad_inv(p.get("cantidad"))
        compra = cantidad_inv(p.get("precio_compra"))
        venta = cantidad_inv(p.get("precio_venta"))
        dias = dias_en_vitrina(p.get("fecha_ingreso"))
        _, aviso = revisar_precios(compra, venta)
        _es_mont = str(p.get("categoria") or "").strip().lower() == "montura"
        return {
            "cant": cant, "compra": compra, "venta": venta,
            "dias": dias, "aviso": aviso,
            "margen": (venta / compra) if compra > 0 and venta > 0 else None,
            "sin_stock": cant <= 0,
            "quieta": bool(cant > 0 and (dias or 0) >= 180),
            "precio": bool(aviso) or venta <= 0,
            "ficha": bool(_hay_ficha_montura and _es_mont
                          and not (str(p.get("modelo") or "").strip()
                                   and str(p.get("color") or "").strip())),
        }

    _sen = {id(p): _senales(p) for p in inventario}

    def _emojis(s):
        """Lo que hay que mirar de un vistazo, en orden de urgencia."""
        return ("🔴" if s["sin_stock"] else "") + ("🟠" if s["quieta"] else "") \
               + ("💲" if s["precio"] else "") + ("📝" if s["ficha"] else "")

    def _color_delta(v):
        """Verde lo que entra, rojo lo que sale."""
        if v > 0:
            return "color: #2c7a5b; font-weight: 600;"
        if v < 0:
            return "color: #b0413c; font-weight: 600;"
        return ""

    tab_catalogo, tab_ingreso, tab_movs = st.tabs(
        ["📋 Catálogo y Stock", "➕ Registrar Producto", "📜 Movimientos"])

    # -----------------------------------------------------------------
    # LA FICHA DEL PRODUCTO
    # -----------------------------------------------------------------
    # Antes había tres pestañas para un mismo producto: el catálogo lo
    # enseñaba, 'Ajuste Rápido' le cambiaba el stock y 'Editar Producto'
    # le corregía los datos -- y en cada una había que volver a buscarlo
    # en un desplegable. Ahora se hace clic en la fila y todo lo que se
    # puede hacer con ese producto está aquí, en el mismo sitio.
    def _ficha_producto(p):
        codigo = str(p.get("codigo") or "")
        s = _sen.get(id(p)) or _senales(p)
        activo = _esta_activo(p)
        es_montura = str(p.get("categoria") or "").strip().lower() == "montura"

        with st.container(border=True):
            _sub = " · ".join(x for x in [
                str(p.get("marca") or "").upper(),
                str(p.get("descripcion") or "").upper(),
                str(p.get("categoria") or "")] if x)
            st.markdown(
                f'<div style="border-left:4px solid #e57373;padding-left:12px;'
                f'margin-bottom:10px;">'
                f'<div style="font-size:1.25rem;font-weight:700;line-height:1.2;">'
                f'{_esc(codigo)} <span style="font-size:1rem;">{_emojis(s)}</span></div>'
                f'<div style="color:#5f6368;font-size:0.88rem;">{_esc(_sub)}</div>'
                f'</div>', unsafe_allow_html=True)

            if not activo:
                st.warning("Este producto está **descontinuado**: no aparece en "
                           "el catálogo ni cuenta en los totales. Puedes "
                           "reactivarlo desde «Editar datos».")

            with st.container(key=f"cifras_prod_{id(p)}"):
                f1, f2, f3, f4, f5 = st.columns(5)
            f1.metric("En stock", s["cant"])
            f2.metric("Costo", f"${format_currency_co(s['compra'])}")
            f3.metric("Precio venta", f"${format_currency_co(s['venta'])}")
            f4.metric("Margen", f"x{s['margen']:.1f}".replace(".", ",") if s["margen"] else "—")
            f5.metric("En vitrina",
                      f"{s['dias']} días" if s["dias"] is not None else "—")

            if s["aviso"]:
                st.warning(f"💲 {s['aviso']}")
            elif s["venta"] <= 0:
                st.warning("💲 Este producto no tiene precio de venta.")
            if s["quieta"]:
                st.caption(f"⏳ Lleva {s['dias']} días en la vitrina. "
                           f"Son ${format_currency_co(s['compra'] * s['cant'])} "
                           f"parados desde que entró.")
            if s["ficha"]:
                st.caption("📝 A esta montura le falta el modelo o el color. "
                           "Sin ellos no se puede agrupar ni reponer por modelo.")

            _ACCIONES = ["🔄 Ajustar stock", "✏️ Editar datos", "📜 Movimientos"]
            _acc = st.segmented_control(
                "Qué quieres hacer", _ACCIONES, default=_ACCIONES[0],
                key=f"inv_accion_{codigo}", label_visibility="collapsed")
            _acc = _acc or _ACCIONES[0]

            # ---------------------------------------------------------
            if _acc == _ACCIONES[0]:
                if not activo:
                    st.info("Reactiva el producto para poder mover su stock.")
                else:
                    st.caption("Las ventas ya descuentan solas. Esto es para "
                               "cuadrar el stock con lo que hay de verdad en "
                               "la vitrina.")
                    ca1, ca2 = st.columns([2, 3])
                    accion = ca1.radio("Acción", ["Sumar (+)", "Restar (-)"],
                                       key=f"ajuste_accion_{codigo}",
                                       horizontal=True)
                    cant_ajustar = ca2.number_input(
                        "¿Cuántas unidades?", min_value=1, step=1, value=1,
                        key=f"ajuste_cant_{codigo}")
                    motivo_ajuste = st.selectbox(
                        "¿Por qué cambia?", [MOTIVO_SIN_ELEGIR] + MOTIVOS_AJUSTE,
                        key=f"ajuste_motivo_{codigo}")
                    st.caption("Un −3 puede ser una rotura, una pérdida, un "
                               "conteo mal hecho o una venta sin registrar. Son "
                               "cuatro problemas distintos, y sin el motivo no "
                               "se distinguen dentro de un mes.")

                    _delta = (int(cant_ajustar) if accion == "Sumar (+)"
                              else -int(cant_ajustar))
                    _resultante = s["cant"] + _delta

                    # El resultado, antes de tocar nada y con el color de lo
                    # que va a pasar: subir es verde, bajar es rojo, y quedar
                    # en cero se ve en rojo fuerte. Antes esto era un
                    # st.caption gris que se leía después del susto.
                    _col_res = ("#b0413c" if _resultante <= 0
                                else ("#2c7a5b" if _delta > 0 else "#9a6a12"))
                    st.markdown(
                        f'<div style="background:#f6f6f7;border-radius:8px;'
                        f'padding:10px 14px;margin:6px 0 12px 0;font-size:1.05rem;">'
                        f'Stock <b>{s["cant"]}</b> '
                        f'<span style="color:#5f6368;">→</span> '
                        f'<b style="color:{_col_res};">{max(_resultante, 0)}</b>'
                        f'<span style="color:#5f6368;font-size:0.85rem;">'
                        f'&nbsp;&nbsp;({_delta:+d})</span></div>',
                        unsafe_allow_html=True)

                    # Un ajuste normal es de una o dos piezas. Diez ya es un
                    # recuento, y cien es casi siempre un cero de más.
                    _ok_grande = True
                    if cant_ajustar >= UMBRAL_AJUSTE_ALTO:
                        st.warning(f"🔎 Vas a {'sumar' if _delta > 0 else 'restar'} "
                                   f"**{cant_ajustar} unidades**. Es un movimiento "
                                   f"grande: confirma que está bien.")
                        _ok_grande = st.checkbox(
                            f"Sí, son {cant_ajustar} unidades",
                            key=f"conf_ajuste_{codigo}")

                    if st.button("Actualizar stock", type="primary",
                                 use_container_width=True,
                                 key=f"btn_ajuste_{codigo}"):
                        if motivo_ajuste == MOTIVO_SIN_ELEGIR:
                            st.warning("⚠️ Elige el motivo del ajuste.")
                        elif not _ok_grande:
                            st.error("Marca la casilla de confirmación para un "
                                     "ajuste de este tamaño.")
                        elif _resultante < 0:
                            st.error(f"⚠️ No se puede restar {cant_ajustar}: solo "
                                     f"hay {s['cant']}.")
                        else:
                            _ok_mv, _nueva_mv, _aviso_mv = mover_inventario(
                                codigo, _delta, motivo_ajuste)
                            if not _ok_mv:
                                st.error(f"⚠️ {_aviso_mv}")
                            else:
                                st.session_state.global_toast = (
                                    f"Stock de {codigo} actualizado a {_nueva_mv}.")
                                st.session_state.trigger_clear_ajuste = codigo
                                st.rerun()

            # ---------------------------------------------------------
            elif _acc == _ACCIONES[1]:
                with st.form(f"form_editar_producto_{codigo}"):
                    ep1, ep2 = st.columns(2)
                    ep_marca = str(ep1.selectbox(
                        "Marca", _marcas_inv,
                        index=_indice(_marcas_inv, p.get("marca")),
                        accept_new_options=True,
                        placeholder="Elige o escribe la marca") or "").strip().upper()
                    ep_categoria = ep2.selectbox(
                        "Categoría", CATEGORIAS_INVENTARIO,
                        index=CATEGORIAS_INVENTARIO.index(p.get("categoria"))
                        if p.get("categoria") in CATEGORIAS_INVENTARIO else 0)
                    ep_desc = st.text_input(
                        "Descripción", value=(p.get("descripcion") or "")).strip().upper()
                    ep_prov = str(st.selectbox(
                        "Proveedor", _provs_inv,
                        index=_indice(_provs_inv, p.get("proveedor")),
                        accept_new_options=True,
                        placeholder="Elige o escribe el proveedor") or "").strip().upper()

                    # La ficha de la montura: modelo, color, material y talla
                    # dejaron de vivir dentro del código y de la descripción.
                    ep_modelo = ep_color = ep_material = ep_talla = None
                    if es_montura and _hay_ficha_montura:
                        em1, em2, em3, em4 = st.columns(4)
                        ep_modelo = em1.text_input(
                            "Modelo", value=(p.get("modelo") or "")).strip().upper()
                        ep_color = em2.text_input(
                            "Color", value=(p.get("color") or "")).strip().upper()
                        ep_material = em3.selectbox(
                            "Material", MATERIALES_MONTURA,
                            index=_indice(MATERIALES_MONTURA, p.get("material")) or 0)
                        ep_talla = em4.text_input(
                            "Talla", value=(p.get("talla") or ""),
                            placeholder="55-18-140").strip().upper()

                    ep3, ep4 = st.columns(2)
                    ep_p_compra = ep3.number_input(
                        "Precio compra ($)", min_value=0, step=1000,
                        value=cantidad_inv(p.get("precio_compra")))
                    ep_p_venta = ep4.number_input(
                        "Precio venta ($)", min_value=0, step=1000,
                        value=cantidad_inv(p.get("precio_venta")))
                    st.caption("Para cambiar la cantidad en stock usa "
                               "«Ajustar stock»: así queda el motivo apuntado.")

                    guardar_prod_edit = st.form_submit_button(
                        "💾 Guardar cambios", type="primary",
                        use_container_width=True)

                if guardar_prod_edit:
                    _bloquea_e, _aviso_e = revisar_precios(ep_p_compra, ep_p_venta)
                    if not ep_marca or not ep_desc:
                        st.error("⚠️ Marca y Descripción son obligatorios.")
                    elif _bloquea_e:
                        st.error(f"⚠️ {_aviso_e}")
                    else:
                        if _aviso_e:
                            st.warning(f"💲 {_aviso_e}")
                        _cambios_prod = {
                            "marca": ep_marca, "categoria": ep_categoria,
                            "descripcion": ep_desc, "proveedor": ep_prov,
                            "precio_compra": int(ep_p_compra),
                            "precio_venta": int(ep_p_venta), **sello_auditoria(),
                        }
                        if es_montura and _hay_ficha_montura:
                            _cambios_prod.update({
                                "modelo": ep_modelo or None,
                                "color": ep_color or None,
                                "material": ep_material,
                                "talla": ep_talla or None})
                        supabase.table("inventario").update(
                            _cambios_prod).eq("codigo", codigo).execute()
                        limpiar_cache_datos()
                        st.session_state.global_toast = f"Producto '{codigo}' actualizado."
                        st.rerun()

                if not _hay_estado_inv:
                    st.caption("ℹ️ Para poder descontinuar productos falta "
                               "añadir la columna `estado` en Supabase "
                               "(`migraciones/fase10_movimientos_inventario.sql`).")
                elif not activo:
                    if st.button("♻️ Reactivar este producto",
                                 key=f"react_prod_{codigo}",
                                 use_container_width=True):
                        supabase.table("inventario").update({
                            "estado": "ACTIVO", **sello_auditoria(),
                        }).eq("codigo", codigo).execute()
                        limpiar_cache_datos()
                        st.session_state.global_toast = "Producto reactivado."
                        st.rerun()
                else:
                    with st.expander("🚫 Descontinuar este producto"):
                        st.caption("Para un producto creado por error o que ya "
                                   "no se vende. No se borra: deja de aparecer "
                                   "en el catálogo y en los ajustes, no cuenta "
                                   "en los totales, y se puede reactivar. Su "
                                   "historial de movimientos se conserva.")
                        _ok_desc = st.checkbox(
                            "Sí, este producto ya no va en el inventario",
                            key=f"conf_desc_{codigo}")
                        if st.button("Descontinuar", key=f"btn_desc_{codigo}",
                                     disabled=not _ok_desc):
                            supabase.table("inventario").update({
                                "estado": "DESCONTINUADO", **sello_auditoria(),
                            }).eq("codigo", codigo).execute()
                            limpiar_cache_datos()
                            st.session_state.global_toast = "Producto descontinuado."
                            st.rerun()

                if p.get("modificado_por"):
                    st.caption(f"✏️ Última corrección: {p['modificado_por']} · "
                               f"{hora_co(p.get('modificado_fecha'), '%d/%m/%Y %H:%M')}")

            # ---------------------------------------------------------
            else:
                if not _hay_movimientos:
                    st.info("Falta la tabla `movimientos_inventario` en "
                            "Supabase. Mira la pestaña «Movimientos».")
                else:
                    _suyos = [m for m in _movs_todos
                              if str(m.get("codigo") or "").upper() == codigo.upper()]
                    if not _suyos:
                        st.info("Este producto todavía no tiene movimientos: "
                                "su historia empieza en el próximo cambio.")
                    else:
                        st.dataframe(
                            pd.DataFrame([{
                                "Fecha": hora_co(m.get("fecha"), "%d/%m/%Y %H:%M"),
                                "Entra / Sale": int(m.get("delta") or 0),
                                "Queda en": cantidad_inv(m.get("cantidad_resultante")),
                                "Motivo": m.get("motivo") or "—",
                                "Factura": m.get("numero_factura") or "—",
                                "Registró": m.get("registrado_por") or "—",
                            } for m in _suyos]).style
                            .format({"Entra / Sale": lambda x: f"{x:+d}"})
                            .map(_color_delta, subset=["Entra / Sale"]),
                            use_container_width=True, hide_index=True)
                        _suma = sum(int(m.get("delta") or 0) for m in _suyos)
                        if _suma != s["cant"]:
                            st.error(f"⚠️ Los movimientos suman **{_suma}** pero "
                                     f"el inventario dice **{s['cant']}**. "
                                     f"Un ajuste con motivo «Corrección de un "
                                     f"error de digitación» los deja iguales.")
                        else:
                            st.caption(f"{len(_suyos)}{pl(len(_suyos), ' movimiento(s)')}. Cuadran con "
                                       f"el stock actual.")

    # -----------------------------------------------------------------
    # CATÁLOGO
    # -----------------------------------------------------------------
    with tab_catalogo:
        if not inventario:
            st.info("La bodega está vacía. Empieza por «➕ Registrar Producto».")
        else:
            _act = [p for p in inventario if _esta_activo(p)]
            _n_sin_stock = sum(1 for p in _act if _sen[id(p)]["sin_stock"])
            _n_quietas = sum(1 for p in _act if _sen[id(p)]["quieta"])
            _n_precio = sum(1 for p in _act if _sen[id(p)]["precio"])
            _n_ficha = sum(1 for p in _act if _sen[id(p)]["ficha"])

            # El aviso de arriba: lo que hay que mirar hoy, antes de que
            # nadie tenga que buscarlo. Solo aparece si hay algo.
            _urgente = []
            if _n_sin_stock:
                _urgente.append(f"<b>{_n_sin_stock}</b> sin stock")
            if _n_quietas:
                _urgente.append(f"<b>{_n_quietas}</b> llevan más de seis meses "
                                f"en vitrina")
            if _n_precio:
                _urgente.append(f"<b>{_n_precio}</b> con el precio por revisar")
            if _n_ficha:
                _urgente.append(f"<b>{_n_ficha}</b> sin modelo o color")
            if _urgente:
                st.markdown(
                    f'<div style="background:#fdecea;border-left:4px solid #e57373;'
                    f'border-radius:6px;padding:10px 14px;margin-bottom:12px;'
                    f'font-size:0.92rem;color:#3c3c3c;">'
                    f'<b>Para mirar hoy:</b> {" · ".join(_urgente)}.'
                    f'</div>', unsafe_allow_html=True)

            # Un solo sitio para decidir qué se está mirando. Antes eran un
            # desplegable de antigüedad y dos interruptores repartidos en
            # dos filas, y ninguno decía cuántos había: el filtro se elegía
            # a ciegas y casi siempre salía vacío.
            _FOCOS = ["con_stock", "sin_stock", "quietas", "precio", "ficha",
                      "todo"]
            _ETIQ_FOCO = {
                "con_stock": "🟢 Con stock",
                "sin_stock": f"🔴 Sin stock ({_n_sin_stock})",
                "quietas": f"🟠 Más de 6 meses ({_n_quietas})",
                "precio": f"💲 Precio por revisar ({_n_precio})",
                "ficha": f"📝 Sin modelo o color ({_n_ficha})",
                "todo": "Todo",
            }
            _foco = st.pills("Ver", _FOCOS, default="con_stock",
                             format_func=lambda k: _ETIQ_FOCO[k],
                             key="inv_foco") or "con_stock"

            _busca = st.text_input("Buscar", key="inv_filtro_texto",
                                   placeholder="Código, marca, color…").strip().upper()
            fc2, fc3 = st.columns(2)
            _cats = sorted({str(p.get("categoria") or "").strip()
                            for p in inventario if p.get("categoria")})
            _cat_f = fc2.selectbox("Categoría", ["Todas"] + _cats,
                                   key="inv_filtro_categoria")
            _marcas = sorted({str(p.get("marca") or "").strip().upper()
                              for p in inventario if p.get("marca")})
            _marca_f = fc3.selectbox("Marca", ["Todas"] + _marcas,
                                     key="inv_filtro_marca")
            # A lo ancho de la fila y no en una columna: en tablet la
            # columna dejaba 87 px y "Descontinuados" se partia por la
            # mitad. Aqui no se parte a ningun ancho.
            _ver_desc = st.toggle("Ver también los descontinuados", value=False,
                                  key="inv_filtro_ver_desc")

            def _casa_busqueda(p):
                if not _busca:
                    return True
                return _busca in " ".join(str(p.get(c) or "") for c in
                                          ("codigo", "marca", "descripcion",
                                           "modelo", "color", "material",
                                           "talla", "proveedor")).upper()

            def _casa_foco(p):
                s = _sen[id(p)]
                if _foco == "con_stock":
                    return not s["sin_stock"]
                if _foco == "sin_stock":
                    return s["sin_stock"]
                if _foco == "quietas":
                    return s["quieta"]
                if _foco == "precio":
                    return s["precio"]
                if _foco == "ficha":
                    return s["ficha"]
                return True

            _filtrado = [
                p for p in inventario
                if (_ver_desc or _esta_activo(p))
                and (_cat_f == "Todas" or str(p.get("categoria") or "").strip() == _cat_f)
                and (_marca_f == "Todas" or str(p.get("marca") or "").strip().upper() == _marca_f)
                and _casa_foco(p) and _casa_busqueda(p)
            ]

            if not _filtrado:
                st.info("Ningún producto coincide con eso. Prueba con «Todo» "
                        "arriba, o borra la búsqueda.")
            else:
                tabla_inv = []
                inv_total = 0
                potencial = 0
                for p in _filtrado:
                    s = _sen[id(p)]
                    inv_total += s["cant"] * s["compra"]
                    potencial += s["cant"] * s["venta"]
                    # Sin la columna 'Ingreso': decía lo mismo que 'Días' --
                    # '01/07/2026' y '74' son el mismo dato, y la fecha
                    # ocupaba más y se leía peor. La fecha exacta sigue en
                    # el detalle del producto.
                    tabla_inv.append({
                        " ": _emojis(s),
                        "Código": str(p.get("codigo", "")),
                        "Marca": str(p.get("marca", "")).upper(),
                        "Descripción": str(p.get("descripcion", "")).upper(),
                        "Cant.": s["cant"],
                        "Costo": s["compra"],
                        "P. Venta": s["venta"],
                        "Margen": (round(s["margen"], 1) if s["margen"] else 0.0),
                        "Días": (s["dias"] if s["dias"] is not None else 0),
                        "Estado": ("ACTIVO" if _esta_activo(p) else "DESCONTINUADO"),
                    })

                df_inv = pd.DataFrame(tabla_inv)
                if not _ver_desc:
                    df_inv = df_inv.drop(columns=["Estado"])

                def color_stock(val):
                    return "color: #b0413c; font-weight: bold;" if val == 0 else ""

                def color_dias(val):
                    # Medio año quieto ya es mucho para una montura; un año
                    # es plata que lleva doce meses sin trabajar.
                    if val >= 365:
                        return "color: #b0413c; font-weight: bold;"
                    if val >= 180:
                        return "color: #9a6a12; font-weight: 600;"
                    return ""

                def color_margen(val):
                    if not val:
                        return "color: #b0413c;"
                    if val < MARGEN_MINIMO_RARO or val > MARGEN_MAXIMO_RARO:
                        return "color: #9a6a12; font-weight: 600;"
                    return ""

                st.caption("Marca la casilla ☑ de la izquierda para abrir un "
                           "producto: ahí se ajusta el stock, se corrigen los "
                           "datos y se ve su historial.")
                _sel = st.dataframe(
                    df_inv.style.format({
                        "Costo": lambda x: f"${format_currency_co(x)}",
                        "P. Venta": lambda x: f"${format_currency_co(x)}",
                        "Margen": lambda x: (f"x{x:.1f}".replace(".", ",") if x else "—"),
                    }).map(color_stock, subset=["Cant."])
                    .map(color_dias, subset=["Días"])
                    .map(color_margen, subset=["Margen"]),
                    use_container_width=True, hide_index=True,
                    height=min(430, 44 + 35 * len(df_inv)),
                    on_select="rerun", selection_mode="single-row",
                    key="inv_tabla_catalogo",
                    column_config={
                        " ": st.column_config.TextColumn(" ", width="small"),
                        "Descripción": st.column_config.TextColumn(
                            "Descripción", width="medium"),
                    })

                _filas_sel = list(getattr(_sel, "selection", {}).get("rows", []))
                if _filas_sel and _filas_sel[0] < len(_filtrado):
                    st.divider()
                    _ficha_producto(_filtrado[_filas_sel[0]])

                # Los totales responden al filtro: antes se calculaban sobre
                # todo el inventario aunque estuvieras mirando una categoría,
                # y no había forma de saber cuánto valía lo que veías.
                # st.metric en vez de info/warning/success: aquellos pintan
                # azul, amarillo y verde, colores que no son de la paleta
                # del proyecto -- y el amarillo hacía que "Inversión"
                # pareciera una advertencia cuando es un dato neutro.
                #
                # Y el nombre honesto: no es la ganancia, es la que habría
                # si todo se vendiera a precio de lista, sin un descuento.
                st.divider()
                with st.container(key="cifras_inventario"):
                    c1, c2, c3, c4 = st.columns(4)
                c1.metric("Productos", f"{len(_filtrado)}")
                c2.metric("Unidades en stock", f"{sum(i['Cant.'] for i in tabla_inv)}")
                c3.metric("Invertido", f"${format_currency_co(inv_total)}")
                c4.metric("Ganancia si se vende todo",
                          f"${format_currency_co(potencial - inv_total)}")
                st.caption("La ganancia es a precio de lista y sin descuentos: "
                           "es un techo, no una previsión.")
                _quieta = sum(i["Costo"] * i["Cant."] for i in tabla_inv
                              if i["Días"] >= 180 and i["Cant."] > 0)
                if _quieta:
                    st.caption(f"⏳ De esa inversión, "
                               f"**${format_currency_co(_quieta)}** llevan más de "
                               f"seis meses sin venderse.")
                if len(_filtrado) != len(inventario):
                    st.caption(f"Mostrando {len(_filtrado)} de {len(inventario)} "
                               f"productos. Las cifras son de lo filtrado.")

                st.download_button(
                    label="📊 Exportar lo que estás viendo",
                    data=functools.partial(convert_df_to_excel, df_inv, "Bodega"),
                    file_name="Inventario.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    # -----------------------------------------------------------------
    # REGISTRAR PRODUCTO
    # -----------------------------------------------------------------
    with tab_ingreso:
        st.caption(f"💡 Sugerencia: Crea '{ESTUCHE_GENERICO}' para que se "
                   f"descuente automáticamente al vender monturas.")
        with st.container(border=True):
            inv_categoria = st.selectbox("Categoría", CATEGORIAS_INVENTARIO)

            # Marca y proveedor dejan de ser texto libre. En 38 monturas
            # había cuatro erratas -- MF APLQIUE, MF BLUE LIGTH, MF COMPAMY
            # -- que son la misma marca escrita dos veces y le parten sus
            # cifras. Elegir de la lista es lo que evita la quinta.
            _marcas_inv = opciones_de(inventario, "marca")
            _provs_inv = opciones_de(inventario, "proveedor")

            if inv_categoria == "Montura":
                col_m1, col_m2 = st.columns(2)
                inv_marca = str(col_m1.selectbox(
                    "Marca *", _marcas_inv, index=None, accept_new_options=True,
                    key="m_marca", placeholder="Elige o escribe la marca") or "").strip().upper()
                inv_prov = str(col_m2.selectbox(
                    "Proveedor", _provs_inv, index=None, accept_new_options=True,
                    key="m_prov", placeholder="Elige o escribe el proveedor") or "").strip().upper()

                col_m3, col_m4, col_m5 = st.columns([2, 2, 2])
                # Sin help= en los campos: Streamlit alinea el icono '?' a
                # la derecha de SU columna, no junto a su etiqueta, y acaba
                # a trescientos píxeles de ella o pegado al campo de al
                # lado. Lo que decían va al pie de la fila.
                inv_modelo = str(col_m3.text_input(
                    "Modelo *", key="m_modelo").strip().upper())
                inv_mat = col_m4.selectbox("Material", MATERIALES_MONTURA, key="m_mat")
                inv_talla = str(col_m5.text_input(
                    "Talla", key="m_talla", placeholder="55-18-140").strip().upper())
                st.caption("El modelo va sin el color — los colores se ponen "
                           "abajo, uno por montura. La talla es "
                           "calibre-puente-varilla y es opcional, pero es lo "
                           "primero que se mira al reponer.")

                col_m6, c_pc, c_pv = st.columns([1, 2, 2])
                inv_cant = col_m6.number_input("Cantidad", min_value=1, step=1, value=1, key="m_cant")
                val_compra = parse_money_co(c_pc.text_input("Precio Compra Unitario $", key="p_compra_m", on_change=on_p_compra_m_change))
                val_venta = parse_money_co(c_pv.text_input("Precio Venta Unitario $", key="p_venta_m", on_change=on_p_venta_m_change))
                _bloquea_m, _aviso_m = revisar_precios(val_compra, val_venta)
                if _aviso_m:
                    (st.error if _bloquea_m else st.warning)(f"💲 {_aviso_m}")

                st.markdown("---")
                st.markdown("**Un código y un color por montura**")
                st.caption("Al escribir el color se propone el código, "
                           "siguiendo la forma que ya se venía usando: la "
                           "primera del modelo lleva el código a secas y las "
                           "demás llevan el color detrás (KNM28, KNM28 "
                           "BLANCA, KNM28 LILA). Cámbialo si hace falta.")

                def _sugerir_codigo_montura(i):
                    """
                    Propone el código al escribir el color, y solo si el
                    campo está vacío -- para no pisar lo que alguien haya
                    escrito a mano al corregir una errata del color.

                    No se puede hacer con el parámetro `value` del widget:
                    teniendo `key`, Streamlit lo ignora a partir del primer
                    render y la sugerencia nunca se actualizaría.
                    """
                    _mod = str(st.session_state.get("m_modelo") or "").strip().upper()
                    _col = str(st.session_state.get(f"col_{i}") or "").strip().upper()
                    if not _mod or str(st.session_state.get(f"ref_{i}") or "").strip():
                        return
                    st.session_state[f"ref_{i}"] = _mod if i == 0 else f"{_mod} {_col}".strip()

                monturas_data = []
                for i in range(int(inv_cant)):
                    cm1, cm2 = st.columns(2)
                    m_color = str(cm2.text_input(
                        f"Color {i+1} *", key=f"col_{i}",
                        on_change=_sugerir_codigo_montura, args=(i,)).strip().upper())
                    m_ref = str(cm1.text_input(
                        f"Código {i+1} *", key=f"ref_{i}").strip().upper())
                    monturas_data.append((m_ref, m_color))

                if st.button("💾 Guardar monturas", type="primary", use_container_width=True):
                    codigos_lote = [r for r, c in monturas_data]
                    codigos_repetidos = {r for r in codigos_lote if codigos_lote.count(r) > 1}
                    if not inv_marca or not inv_modelo or any(not r or not c for r, c in monturas_data):
                        st.error("⚠️ Marca, Modelo, Código y Color son obligatorios "
                                 "para todas las monturas listadas.")
                    elif _bloquea_m:
                        st.error(f"⚠️ {_aviso_m}")
                    elif codigos_repetidos:
                        st.error(f"⚠️ Hay referencias repetidas en esta lista: {', '.join(codigos_repetidos)}. "
                                 f"Cada montura necesita un código único.")
                    else:
                        # Se verifica ANTES de insertar cuáles códigos ya existen
                        # en el inventario -- de lo contrario, si una montura a
                        # mitad de la lista fallaba por código duplicado, el
                        # insert se detenía ahí dejando un estado parcial (unas
                        # sí guardadas, otras no) sin explicar claramente por qué.
                        existentes = supabase.table("inventario").select("codigo").in_("codigo", codigos_lote).execute().data or []
                        codigos_existentes = {e["codigo"] for e in existentes}
                        if codigos_existentes:
                            st.error(f"⚠️ Ya existe(n) en el inventario: {', '.join(codigos_existentes)}. "
                                     f"Usa una referencia distinta o edita el producto existente.")
                        else:
                            try:
                                for r, c in monturas_data:
                                    # La descripción se sigue componiendo igual
                                    # para no romper lo que ya la lee, pero el
                                    # material y el color viven ahora en su
                                    # propia columna: dentro de una frase no se
                                    # pueden contar ni comparar.
                                    desc_final = f"MONTURA {inv_mat} - COLOR {c}"
                                    _fila_inv = {
                                        "codigo": r, "categoria": "Montura", "marca": inv_marca,
                                        "descripcion": desc_final, "proveedor": inv_prov,
                                        "cantidad": 1, "precio_compra": val_compra, "precio_venta": val_venta,
                                        "fecha_ingreso": now_co().isoformat()
                                    }
                                    if _hay_ficha_montura:
                                        _fila_inv.update({"modelo": inv_modelo, "color": c,
                                                          "material": inv_mat,
                                                          "talla": inv_talla or None})
                                    supabase.table("inventario").insert(_fila_inv).execute()
                                    anotar_movimiento(r, 1, 1, "Ingreso de producto nuevo")
                                st.session_state.global_toast = f"{inv_cant}{pl(inv_cant, ' montura(s) registrada(s)')} correctamente."
                                st.session_state.ultima_cant_monturas = int(inv_cant)
                                st.session_state.trigger_clear_montura = True
                                limpiar_cache_datos()
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error al guardar en base de datos: {e}")
            else:
                col_i1, col_i2 = st.columns(2)
                with col_i1:
                    # .strip() en el código: sin él, "H1905 " con un espacio
                    # al final pasa por un código distinto de "H1905", se
                    # salta la comprobación de duplicados y en pantalla se
                    # ve idéntico. Así entró el duplicado que había.
                    inv_codigo = st.text_input("Código *", key="inv_codigo").strip().upper()
                    inv_marca = str(st.selectbox(
                        "Marca *", _marcas_inv, index=None, accept_new_options=True,
                        key="inv_marca", placeholder="Elige o escribe la marca") or "").strip().upper()
                with col_i2:
                    inv_desc = st.text_input("Descripción *", key="inv_desc").strip().upper()
                    inv_prov = str(st.selectbox(
                        "Proveedor", _provs_inv, index=None, accept_new_options=True,
                        key="inv_prov", placeholder="Elige o escribe el proveedor") or "").strip().upper()

                c1, c2, c3 = st.columns(3)
                inv_cant = c1.number_input("Cantidad Inicial", min_value=0, step=1, value=1)
                val_compra = parse_money_co(c2.text_input("Precio Compra $", key="p_compra_input", on_change=on_p_compra_change))
                val_venta = parse_money_co(c3.text_input("Precio Venta $", key="p_venta_input", on_change=on_p_venta_change))
                _bloquea_g, _aviso_g = revisar_precios(val_compra, val_venta)
                if _aviso_g:
                    (st.error if _bloquea_g else st.warning)(f"💲 {_aviso_g}")

                if st.button("💾 Guardar Producto", type="primary", use_container_width=True):
                    if not inv_codigo or not inv_marca or not inv_desc:
                        st.error("⚠️ Código, Marca y Descripción son obligatorios.")
                    elif _bloquea_g:
                        st.error(f"⚠️ {_aviso_g}")
                    else:
                        # Se verifica ANTES de insertar si el código ya existe,
                        # para dar un mensaje claro en vez del error técnico de
                        # la base de datos ("duplicate key value...").
                        ya_existe = supabase.table("inventario").select("codigo").eq("codigo", inv_codigo).execute().data
                        if ya_existe:
                            st.error(f"⚠️ Ya existe un producto con el código '{inv_codigo}'. "
                                     f"Usa otro código, o ajusta el stock existente desde 'Ajuste Rápido'.")
                        else:
                            try:
                                supabase.table("inventario").insert({
                                    "codigo": inv_codigo, "categoria": inv_categoria, "marca": inv_marca,
                                    "descripcion": inv_desc, "proveedor": inv_prov, "cantidad": int(inv_cant),
                                    "precio_compra": val_compra, "precio_venta": val_venta,
                                    "fecha_ingreso": now_co().isoformat()
                                }).execute()
                                anotar_movimiento(inv_codigo, int(inv_cant), int(inv_cant),
                                                  "Ingreso de producto nuevo")
                                st.session_state.global_toast = f"Producto '{inv_codigo}' registrado."
                                st.session_state.trigger_clear_producto = True
                                limpiar_cache_datos()
                                st.rerun()
                            except Exception as e:
                                st.error(f"Error: {e}")

    # -----------------------------------------------------------------
    # MOVIMIENTOS
    # -----------------------------------------------------------------
    with tab_movs:
        if not _hay_movimientos:
            st.warning("⚠️ Falta la tabla `movimientos_inventario` en Supabase. "
                       "Corre `migraciones/fase10_movimientos_inventario.sql` "
                       "y vuelve a entrar.")
            st.caption("Sin ella el inventario guarda una cantidad, no una "
                       "historia: si un producto dice 3 y compraste 10, no hay "
                       "forma de saber a dónde fueron los otros siete. Todo lo "
                       "demás funciona igual mientras tanto.")
        else:
            if not _movs_todos:
                st.info("Todavía no hay movimientos registrados.")
            else:
                st.caption("Todo lo que ha entrado y salido de la bodega. Para "
                           "la historia de un producto concreto, ábrelo desde "
                           "el catálogo.")
                _vista = _movs_todos[:300]
                df_mv = pd.DataFrame([{
                    "Fecha": hora_co(m.get("fecha"), "%d/%m/%Y %H:%M"),
                    "Código": m.get("codigo"),
                    "Entra / Sale": int(m.get("delta") or 0),
                    "Queda en": cantidad_inv(m.get("cantidad_resultante")),
                    "Motivo": m.get("motivo") or "—",
                    "Factura": m.get("numero_factura") or "—",
                    "Registró": m.get("registrado_por") or "—",
                } for m in _vista])

                st.dataframe(
                    df_mv.style.format({"Entra / Sale": lambda x: f"{x:+d}"})
                    .map(_color_delta, subset=["Entra / Sale"]),
                    use_container_width=True, hide_index=True)
                st.caption(f"Últimos {len(_vista)} movimientos de "
                           f"{len(_movs_todos)} en total.")

            st.divider()
            # La cantidad del producto y la suma de sus movimientos tienen
            # que coincidir. Si no, alguien escribió en la tabla sin pasar
            # por la app, o un apunte se perdió: cualquiera de las dos es
            # algo que conviene saber antes de fiarse de las cifras.
            with st.expander("🔍 Comprobar que el stock cuadra con su historia"):
                _suma = {}
                for m in _movs_todos:
                    _k = str(m.get("codigo") or "").upper()
                    _suma[_k] = _suma.get(_k, 0) + int(m.get("delta") or 0)
                _descuadres = []
                for p in inventario:
                    _k = str(p.get("codigo") or "").upper()
                    if _k not in _suma:
                        continue
                    _real = cantidad_inv(p.get("cantidad"))
                    if _real != _suma[_k]:
                        _descuadres.append({
                            "Código": _k,
                            "Dice el inventario": _real,
                            "Suman los movimientos": _suma[_k],
                            "Diferencia": _real - _suma[_k],
                        })
                _sin_historia = [p for p in inventario
                                 if str(p.get("codigo") or "").upper() not in _suma]
                if _descuadres:
                    st.error(f"⚠️ {len(_descuadres)}{pl(len(_descuadres), ' producto(s) no cuadra(n)')}.")
                    st.dataframe(pd.DataFrame(_descuadres),
                                 use_container_width=True, hide_index=True)
                    st.caption("Un ajuste con motivo «Corrección de un error "
                               "de digitación» los deja iguales y explica "
                               "por qué.")
                else:
                    st.success("✅ Todos los productos con historial cuadran.")
                if _sin_historia:
                    st.caption(f"{len(_sin_historia)}{pl(len(_sin_historia), ' producto(s)')} todavía sin "
                               f"ningún movimiento: su historia empieza en el "
                               f"próximo cambio.")

# ------------------------------------------
# MÓDULO 5: CONTROL DE TRABAJOS
# ------------------------------------------
elif modulo == "🔬 Control de Trabajos":
    styled_header("Control de Trabajos", "🔬")
    
    # «Gestionar Laboratorios» se mudó a ⚙️ Configuración: es algo que se
    # toca poco, no trabajo del día. Con una sola pestaña, ya no hacen falta.
    # Y NO un st.container(): el CSS de la app le pone borde a todos los
    # contenedores, y la pantalla entera quedaba metida en un recuadro.
    tab_trabajos = contextlib.nullcontext()
    
    with tab_trabajos:
        # Buscar, filtrar y ordenar en una sola fila; lo que explica cada
        # filtro va en su ayuda (ⓘ), no debajo ocupando espacio.
        col_b1, col_b2, col_b3, col_b4 = st.columns([1.1, 1, 1, 1])
        # Sin ayudas (ⓘ): en un desplegable la ayuda lo baja y la fila queda
        # desalineada. Lo que hay que saber va en el texto de ejemplo.
        search_fac_lab = col_b1.text_input(
            "🔍 Buscar por N° Factura:", placeholder="Busca en todos los estados").upper()
        # Arranca en «Por entregar»: lo que hay que mover hoy. Antes
        # arrancaba en «Todos los Activos», que no filtraba nada -- 6.322
        # trabajos en 422 páginas, de los que solo 22 estaban por entregar
        # (el resto, entregados; 6.141 del cuaderno viejo).
        filtro_estado = col_b2.selectbox(
            "Filtrar trabajos por estado:",
            [TRAB_POR_ENTREGAR, "Pendiente de enviar", "En Laboratorio",
             "Recibido en Óptica", "Entregado", TRAB_TODOS])

        # Ahora que la entrega es una fecha de verdad, se puede ordenar y
        # filtrar por ella.
        #
        # El orden de ARRANQUE es por N° de factura, que es como se
        # trabaja a diario: se busca un trabajo por su número, no por su
        # urgencia. Ordenar por entrega sigue estando, un clic más allá,
        # para cuando lo que se quiere ver es lo atrasado. El orden va
        # primero en la lista porque Streamlit toma la primera opción
        # como la de arranque.
        FILTROS_ENTREGA = ["Todas", "🔴 Atrasadas", "📅 Se entregan hoy",
                           "Próximos 7 días", "Sin fecha acordada", "⏳ Parados"]
        filtro_entrega = col_b3.selectbox("Filtrar por entrega:", FILTROS_ENTREGA,
                                          key="filtro_entrega_trab")
        orden_trab = col_b4.selectbox(
            "Ordenar por:", ["N° de factura", "Entrega (lo urgente primero)"],
            key="orden_trab_sel")
        
        trabajos_todos = list(leer("los trabajos", _trabajos_cacheados, filtro_estado, search_fac_lab))
        # Lo parado se cuenta antes de filtrar por entrega: el aviso de
        # arriba no debe cambiar según qué filtro se tenga puesto.
        _parados = [(t, trabajo_parado(t, dias_abierto(t))) for t in trabajos_todos]
        _parados = [(t, p) for t, p in _parados if p]
        _ids_parados = {t.get("numero_factura") for t, _ in _parados}
        # Se ordena en Python por el valor numérico real de la factura
        # (no por fecha_venta como texto, que puede tener inconsistencias
        # de formato entre facturas nuevas y migradas). Como TRABAJOS.xlsx
        # y REGISTRO_DIARIO.xlsx comparten la misma numeración secuencial
        # del negocio, esto da un orden cronológico confiable.
        if orden_trab.startswith("Entrega"):
            trabajos_todos.sort(key=orden_por_entrega)
        else:
            trabajos_todos.sort(key=lambda t: valor_numerico_factura(t.get("numero_factura")), reverse=True)

        # El filtro por entrega mira solo lo que sigue pendiente de
        # entregar: una gafa que se llevaron hace un mes no esta atrasada.
        if filtro_entrega != "Todas":
            def _casa_entrega(t):
                if str(t.get("estado_lab") or "") == ESTADO_LAB_ENTREGADO:
                    return False
                if filtro_entrega.endswith("Parados"):
                    return t.get("numero_factura") in _ids_parados
                _e, _ = estado_entrega(t.get("fecha_entrega"))
                if filtro_entrega.endswith("Atrasadas"):
                    return _e == "atrasado"
                if filtro_entrega.endswith("Se entregan hoy"):
                    return _e == "hoy"
                if filtro_entrega == "Próximos 7 días":
                    _d = entrega_a_fecha(t.get("fecha_entrega"))
                    if not _d:
                        return False
                    _dias = (_d.date() - now_co().replace(tzinfo=None).date()).days
                    return 0 <= _dias <= 7
                return _e in ("pendiente", "sin_fecha")
            trabajos_todos = [t for t in trabajos_todos if _casa_entrega(t)]
        # Del catálogo compartido, que es la misma lista que se ofrece al
        # registrar una factura. Antes esta pantalla leía la tabla por su
        # cuenta y acababa ofreciendo nombres distintos de los que usaban
        # las facturas.
        opciones_labs = ["NO ASIGNADO"] + opciones_laboratorios()

        # Paginación: 15 por página para no colapsar la carga con miles
        # de trabajos históricos migrados.
        POR_PAGINA_TRAB = 15
        total_trab = len(trabajos_todos)
        total_pags_trab = max(1, (total_trab + POR_PAGINA_TRAB - 1) // POR_PAGINA_TRAB)
        st.session_state.setdefault("trab_pagina", 1)
        if search_fac_lab or filtro_estado:
            # Si cambian los filtros de búsqueda, reiniciar a la página 1
            filtros_actuales = (search_fac_lab, filtro_estado)
            if st.session_state.get("trab_filtros_prev") != filtros_actuales:
                st.session_state.trab_pagina = 1
                st.session_state.trab_filtros_prev = filtros_actuales
        pag_trab = min(st.session_state.trab_pagina, total_pags_trab)
        inicio_trab = (pag_trab - 1) * POR_PAGINA_TRAB
        trabajos = trabajos_todos[inicio_trab:inicio_trab + POR_PAGINA_TRAB]

        # Trabajos que llevan demasiado tiempo abiertos. Casi siempre es
        # que ya se entregaron y nadie cambió el estado; el aviso está
        # para que no se acumulen otra vez sin que nadie los mire.
        #
        # Solo cuentan los registrados EN la aplicación. Los que vienen
        # de la migración entraron con el estado que tuvieran el día del
        # volcado y nadie los va a cerrar uno por uno: contándolos, el
        # aviso decía 98 trabajos y el más antiguo llevaba 2.789 días --
        # siete años y medio. Un número así no es una alerta, es ruido:
        # nadie va a ir a buscar un trabajo de 2019, y mezclarlos tapaba
        # los que de verdad hay que mirar.
        def _es_migrado(t):
            return str((t or {}).get("origen") or "").upper() == "LEGADO"

        _estancados_migrados = [t for t in trabajos_todos
                                if (dias_abierto(t) or 0) > DIAS_TRABAJO_ESTANCADO
                                and _es_migrado(t)]
        # Lo parado, por paso y con lo que hay que hacer en cada uno. Un
        # solo «más de 60 días sin entregar» no distinguía un trabajo que
        # nadie mandó al laboratorio de uno que el cliente no ha recogido,
        # y con ese límite, de 10 trabajos parados avisaba de uno.
        # Lo parado y el avance en lote, cada uno en una línea (lado a lado
        # si están los dos; si no, a todo lo ancho): el detalle se abre al
        # tocarlos. La tanda que llega o sale junta de un laboratorio:
        _activos_lote = list(_trabajos_cacheados(TRAB_POR_ENTREGAR, ""))
        _lote = {
            "📥 Llegaron del laboratorio": (agrupar_por_laboratorio(_activos_lote, TRAB_EN_LAB),
                                            TRAB_RECIBIDO, "recibidos en la óptica"),
            "📤 Salen para el laboratorio": (agrupar_por_laboratorio(_activos_lote, TRAB_PENDIENTE),
                                             TRAB_EN_LAB, "enviados al laboratorio"),
        }
        _n_lab = sum(len(v) for v in _lote["📥 Llegaron del laboratorio"][0].values())
        _n_env = sum(len(v) for v in _lote["📤 Salen para el laboratorio"][0].values())
        if _parados and (_n_lab or _n_env):
            _av_par, _av_lote = st.columns(2)
        else:
            _av_par = _av_lote = st.columns(1)[0]
        if _parados:
            _por_paso = {}
            for _t, (_paso, _) in _parados:
                _por_paso.setdefault(_paso, []).append(_t)
            _que_hacer = {
                TRAB_PENDIENTE: (f"sin enviar al laboratorio (más de "
                                 f"{LIMITE_PARADO[TRAB_PENDIENTE]} días)"),
                TRAB_EN_LAB: (f"en el laboratorio hace más de "
                              f"{LIMITE_PARADO[TRAB_EN_LAB]} días: pregunta cómo van"),
                TRAB_RECIBIDO: (f"en la óptica hace más de "
                                f"{LIMITE_PARADO[TRAB_RECIBIDO]} días sin recoger: "
                                f"llama al cliente"),
            }
            _corto = {TRAB_PENDIENTE: "sin enviar", TRAB_EN_LAB: "en el laboratorio",
                      TRAB_RECIBIDO: "sin recoger"}
            _lineas, _resumen = [], []
            for _paso in (TRAB_PENDIENTE, TRAB_EN_LAB, TRAB_RECIBIDO):
                _ts = sorted(_por_paso.get(_paso, []),
                             key=lambda x: -(dias_abierto(x) or 0))
                if not _ts:
                    continue
                _nums = ", ".join(
                    f"#{formatear_numero_factura_display(x.get('numero_factura'))}"
                    for x in _ts[:8]) + (f" y {len(_ts) - 8} más" if len(_ts) > 8 else "")
                _lineas.append(f"- **{len(_ts)}** {_que_hacer[_paso]}: {_nums}")
                _resumen.append(f"{len(_ts)} {_corto[_paso]}")
            with _av_par.expander(
                    f":orange[**⏳ {len(_parados)}{pl(len(_parados), ' trabajo(s)')} "
                    f"{pl(len(_parados), 'parado(s)')}**] · " + " · ".join(_resumen)):
                st.markdown("Contando desde la venta:\n" + "\n".join(_lineas))
                st.caption("Si ya se entregó y quedó el estado sin cambiar, avánzalo. "
                           "Para verlos solos: «Filtrar por entrega» › ⏳ Parados.")
        if _estancados_migrados:
            # No se esconden, se dicen aparte: el dato existe y alguien
            # puede querer mirarlo, pero no es una tarea pendiente.
            _av_par.caption(
                f"No se cuentan aquí {len(_estancados_migrados)}{pl(len(_estancados_migrados), ' trabajo(s)')} "
                f"que vienen del registro antiguo y quedaron sin cerrar en la "
                f"migración. Siguen en la lista, pero no son algo por hacer.")

        # -------------------------------------------------------------
        # Avanzar de un toque
        # -------------------------------------------------------------
        # Cambiar de estado pedía abrir un desplegable, elegir y guardar,
        # tarjeta por tarjeta: con hasta tres cambios por trabajo, era lo
        # que más pulsaciones se llevaba de la app. Ahora cada tarjeta tiene
        # un botón con el paso siguiente, y la tanda que llega o sale junta
        # de un laboratorio se mueve aquí de una vez.
        # Cada cambio se anota en el historial con su hora: de ahí saldrá
        # cuánto tarda cada laboratorio.
        def _avanzar_trabajo(trab, nuevo, lab=None):
            """El paso siguiente; con `lab`, además el laboratorio recién
            elegido en la tarjeta (se envía y se anota en el mismo toque)."""
            _cambio = {"estado_lab": nuevo}
            if lab and lab != (trab.get("laboratorio") or ""):
                _cambio["laboratorio"] = lab
            supabase.table("ventas_facturacion").update({
                **_cambio, **sello_auditoria(),
            }).eq("numero_factura", trab["numero_factura"]).execute()
            anotar_cambios("ventas_facturacion", trab["numero_factura"], trab, _cambio)

        if _n_lab or _n_env:
            with _av_lote.expander(f"⚡ Avanzar varios a la vez · {_n_lab} en el laboratorio, "
                                   f"{_n_env} por enviar"):
                _modo = st.radio("¿Qué pasó?", list(_lote), horizontal=True, key="lote_modo")
                _grupos, _destino, _texto_dest = _lote[_modo]
                if not _grupos:
                    st.info("No hay trabajos en ese paso con laboratorio asignado.")
                else:
                    _lab_l = st.selectbox(
                        "Laboratorio", list(_grupos), key=f"lote_lab_{_modo}",
                        format_func=lambda l: f"{l} · {len(_grupos[l])}{pl(len(_grupos[l]), ' trabajo(s)')}")
                    _por_num = {x["numero_factura"]: x for x in _grupos[_lab_l]}
                    # La clave lleva qué trabajos hay en la tanda. Streamlit
                    # dibuja esto aunque el desplegable esté cerrado, y con
                    # una clave fija conservaba la selección de antes: un
                    # trabajo que acababa de entrar en el laboratorio salía
                    # contado ("3 trabajos") pero sin marcar (2 en la lista).
                    _firma_lote = zlib.crc32("|".join(sorted(map(str, _por_num))).encode())
                    _elegidos = st.multiselect(
                        "Trabajos", list(_por_num), default=list(_por_num),
                        key=f"lote_sel_{_modo}_{_lab_l}_{_firma_lote}",
                        format_func=lambda n: (f"#{formatear_numero_factura_display(n)} · "
                                               f"{str(_por_num[n].get('titular_nombre') or '').upper()}"))
                    st.caption("Quita de la lista los que no llegaron (o no salen) todavía.")
                    if st.button(f"✅ Marcar {len(_elegidos)} como {_texto_dest}",
                                 type="primary", disabled=not _elegidos,
                                 key=f"lote_btn_{_modo}_{_lab_l}"):
                        _fallidos = []
                        for _n in _elegidos:
                            try:
                                _avanzar_trabajo(_por_num[_n], _destino)
                            except Exception as _e_lote:
                                _fallidos.append(formatear_numero_factura_display(_n))
                                reportar_fallo(f"pasar el trabajo {_n} a «{_destino}»",
                                               _e_lote, aviso=False)
                        if _fallidos:
                            reportar_fallo(
                                f"cambiar el estado de {len(_fallidos)}{pl(len(_fallidos), ' trabajo(s)')}: "
                                f"{', '.join(_fallidos)}. Los demás SÍ quedaron "
                                f"como {_texto_dest}", Exception("ver el registro"))
                        else:
                            st.session_state.global_toast = (
                                f"{len(_elegidos)}{pl(len(_elegidos), ' trabajo(s)')} de {_lab_l} {_texto_dest}.")
                        limpiar_cache_datos()
                        st.rerun()

        if trabajos_todos:
            st.caption(f"**{total_trab}**{pl(total_trab, ' trabajo(s)')} · Página **{pag_trab}** de **{total_pags_trab}**")

        # Los controles de calidad de los trabajos de esta página (fase 34).
        _hay_cc = tabla_existe("control_calidad")
        _cc_por_fac = {}
        if _hay_cc and trabajos:
            try:
                _cc_por_fac = ultimo_por_factura(consulta(
                    "control_calidad",
                    (("in", "numero_factura", tuple(str(t["numero_factura"]) for t in trabajos)),)))
            except Exception as _e_cc:
                reportar_fallo("leer los controles de calidad de esta página", _e_cc)

        if trabajos:
            for t in trabajos:
                # .get(clave, defecto) devuelve el defecto solo si la clave
                # NO esta. Postgres devuelve la columna presente y en nulo,
                # asi que aqui llegaba None y el .upper() de mas abajo se
                # llevaba por delante la pantalla entera. Con 'or' también
                # queda cubierto el nulo. Las facturas nuevas siempre traen
                # el estado; el riesgo esta en las filas que se migraron.
                est_act = t.get("estado_lab") or "Pendiente de enviar"
                fac_id = t['numero_factura']
                fac_id_display = formatear_numero_factura_display(fac_id)

                if est_act == "Pendiente de enviar":
                    border_color = COLOR_URGENTE; badge_bg = "#ffebee"; badge_fg = "#c62828"
                elif est_act == "En Laboratorio":
                    border_color = COLOR_ALERTA; badge_bg = "#fff3e0"; badge_fg = "#a84300"
                elif est_act == "Recibido en Óptica":
                    border_color = COLOR_INFO; badge_bg = "#e3f2fd"; badge_fg = "#1565c0"
                else:
                    border_color = COLOR_EXITO; badge_bg = "#e8f5e9"; badge_fg = "#2e7d32"

                with st.container(border=True):
                    # El color de estado se dibuja como una franja HTML dentro
                    # de la tarjeta. Antes se intentaba con un <script> que
                    # escribía data-estado en el contenedor para que lo pintara
                    # el CSS; ese script nunca se ejecutaba (innerHTML no corre
                    # <script>), así que todas las tarjetas salían grises y se
                    # perdía el semáforo del flujo de laboratorio. Una franja
                    # en HTML plano se renderiza siempre.
                    _dias_ab = dias_abierto(t)
                    _sello_viejo = ""
                    # La altura focal se puede anotar después de facturar,
                    # mientras el trabajo no se haya entregado. No se mira
                    # la adición guardada: una fórmula externa con adición
                    # impresa en «Cerca» se guarda sin ella, y al facturar
                    # se dijo que la altura se anotaba aquí.
                    _alt_act = str(t.get("altura_focal") or "").strip()
                    _pide_altura = est_act != ESTADO_LAB_ENTREGADO
                    # El sello sigue al recuento: si el migrado no cuenta
                    # arriba, tampoco se marca abajo. Marcarlo sin contarlo
                    # haría ver 98 sellos bajo un aviso que dice 21.
                    _parado_t = trabajo_parado(t, _dias_ab)
                    if _parado_t:
                        _sello_viejo = (
                            f'<span style="background-color:#fff3e0; color:#a84300;'
                            f' padding:4px 12px; border-radius:20px; font-weight:700;'
                            f' font-size:0.8em; letter-spacing:0.6px; margin-left:8px;">'
                            f'⏳ {_dias_ab} DÍAS · {_parado_t[1]}</span>')
                    st.markdown(
                        f'<div style="height:4px; background:{border_color}; border-radius:2px;'
                        f' margin:0 0 10px 0;"></div>'
                        f'<div style="margin-bottom:6px;">'
                        f'<span style="background-color:{badge_bg}; color:{badge_fg}; padding:4px 12px;'
                        f' border-radius:20px; font-weight:700; font-size:0.8em; letter-spacing:0.6px;">'
                        f'{est_act.upper()}</span>{_sello_viejo}</div>',
                        unsafe_allow_html=True
                    )

                    # La tarjeta, de arriba abajo: qué trabajo es y el paso
                    # siguiente; los datos del trabajo en una sola fila
                    # (laboratorio, orden, altura, lote y material del
                    # lente); y, cuando llega, el control de calidad. El
                    # lote y el material son los del formato de Dirección
                    # Científica › Control de calidad: lo que se anota aquí
                    # sale allá, y al revés.
                    _cc_t = _cc_por_fac.get(str(fac_id)) or {}
                    _abierto_t = control_abierto(_cc_t)
                    _lote_ini = str((_abierto_t or {}).get("lote") or "").strip().upper()
                    _mat_ini = ((_abierto_t or {}).get("material")
                                or material_de_descripcion(t.get("descripcion")))
                    if f"cc_lote_{fac_id}" not in st.session_state:
                        st.session_state[f"cc_lote_{fac_id}"] = _lote_ini
                    if f"cc_material_{fac_id}" not in st.session_state:
                        st.session_state[f"cc_material_{fac_id}"] = _mat_ini
                    _mat_ops_t = list(MATERIALES)
                    for _m_t in (_mat_ini, st.session_state[f"cc_material_{fac_id}"]):
                        if _m_t and _m_t not in _mat_ops_t:
                            _mat_ops_t.append(_m_t)

                    c1, c2, c3 = st.columns([2.2, 1.5, 1.6])
                    with c1:
                        st.markdown(f"<span style='font-size:1.3em; font-weight:900; color:#000;'>Fac N° {fac_id_display}</span>  \n"
                                    f"**Titular:** {t['titular_nombre']}  \n**Detalle:** {t['descripcion']}",
                                    unsafe_allow_html=True)
                    with c2:
                        entrega_val = t.get('fecha_entrega', '') or ''
                        entrega_txt = formatear_entrega(entrega_val) or "—"
                        # Con la fecha guardada como fecha de verdad ya se
                        # puede decir que esta atrasado sin que nadie lo
                        # calcule de cabeza. De las de texto libre de antes
                        # no se puede deducir nada, y no se dice nada.
                        # Un trabajo entregado no esta atrasado: decirle
                        # "Atrasado 30 dias" a algo que el paciente ya se
                        # llevo es ruido que resta credibilidad al aviso.
                        _est_ent, _txt_ent = estado_entrega(entrega_val)
                        if est_act == ESTADO_LAB_ENTREGADO:
                            _est_ent = "sin_fecha"
                        _lineas_c2 = [f"**Entrega:** {entrega_txt}"]
                        if _est_ent != "sin_fecha":
                            _col_ent = {"atrasado": "#b0413c", "hoy": "#b0413c",
                                        "manana": "#9a6a12", "pendiente": "#5f6368",
                                        "proximo": "#2c7a5b"}[_est_ent]
                            _peso = "700" if _est_ent in ("atrasado", "hoy") else "600"
                            _lineas_c2.append(f"<span style='color:{_col_ent};font-weight:{_peso};"
                                              f"font-size:0.85em;'>{_txt_ent}</span>")
                        if int(t.get('saldo', 0)) > 0:
                            _lineas_c2.append(f"**Saldo:** ${format_currency_co(int(t['saldo']))}")
                        else:
                            _lineas_c2.append("**Pagado 100%** ✅")
                        st.markdown("  \n".join(_lineas_c2), unsafe_allow_html=True)

                    # ---- Los datos del trabajo, en una fila ----
                    # A la vista, lo del día a día: laboratorio, lote y
                    # material. Lo que casi no se toca (el estado a mano,
                    # el N° de orden, la altura focal) va en «⋯ Más datos».
                    lab_act = t.get("laboratorio") or "NO ASIGNADO"
                    orden_lab_act = t.get("numero_orden_lab") or ""
                    _alt_act_n = normalizar_altura_focal(_alt_act)
                    if _hay_cc:
                        f_lab, f_lote, f_mat, f_mas = st.columns([1.3, 1, 1.15, 0.85],
                                                                 vertical_alignment="bottom")
                    else:
                        f_lab, f_mas = st.columns([1.3, 0.85], vertical_alignment="bottom")
                    with f_mas.popover("⋯ Más datos", use_container_width=True):
                        # El estado a mano, para lo que no es el paso
                        # siguiente (volver atrás, por ejemplo).
                        posibles = ["Pendiente de enviar", "En Laboratorio", "Recibido en Óptica", "Entregado"]
                        idx_est = posibles.index(est_act) if est_act in posibles else 0
                        nuevo_est = st.selectbox("Estado", posibles, index=idx_est, key=f"est_{fac_id}")
                        st.caption("El paso siguiente va con el botón de arriba; esto es para "
                                   "volver atrás o corregir.")
                        # La referencia que asigna el laboratorio, para
                        # hacerle seguimiento con ellos.
                        nuevo_orden_lab = st.text_input(
                            "N° de orden del laboratorio", value=orden_lab_act,
                            key=f"orden_lab_{fac_id}", placeholder="La que da el laboratorio").strip()
                        # La altura focal se puede tomar después de facturar.
                        # Se compara ya normalizada: '18' y '18 MM' son la
                        # misma altura, y sin esto cada tarjeta con una altura
                        # escrita de otra forma sacaba un «Guardar» sin que
                        # nadie hubiera tocado nada.
                        nueva_altura = normalizar_altura_focal(st.text_input(
                            "Altura focal", value=_alt_act, key=f"altura_{fac_id}",
                            placeholder="p. ej. 18 mm"))
                    with f_lab:
                        # El laboratorio que ya tenía el trabajo se añade a
                        # la lista aunque esté oculto o venga escrito de otra
                        # forma: si no, abrir la tarjeta se lo cambiaría solo.
                        _opc_lab_t = list(opciones_labs)
                        if lab_act not in _opc_lab_t:
                            _opc_lab_t.insert(1, lab_act)
                        nuevo_lab_sel = st.selectbox(
                            "Laboratorio", _opc_lab_t,
                            index=_opc_lab_t.index(lab_act),
                            accept_new_options=True, key=f"lab_{fac_id}")
                        nuevo_lab_sel = str(nuevo_lab_sel or "NO ASIGNADO").strip().upper()
                    # Si se escribió uno nuevo, se avisa del parecido ANTES
                    # de guardar: es donde se cuelan las erratas.
                    _lab_malo_t = (problema_nombre_laboratorio(nuevo_lab_sel)
                                   if nuevo_lab_sel not in _opc_lab_t else None)
                    _lote_cc, _mat_cc_t = _lote_ini, _mat_ini
                    if _hay_cc:
                        # El que trae el sobre del lente: con el registro
                        # sanitario del laboratorio, permite rastrearlo.
                        _lote_cc = f_lote.text_input(
                            "Lote del lente", key=f"cc_lote_{fac_id}",
                            placeholder="El del sobre").strip().upper()
                        # Viene sugerido de la descripción de la factura
                        # cuando la dice («POLY», «CR», «1,60»).
                        _mat_cc_t = f_mat.selectbox(
                            "Material del lente", _mat_ops_t, key=f"cc_material_{fac_id}",
                            accept_new_options=True, placeholder="Elige o escribe")
                    if _lab_malo_t:
                        st.warning(f"⚠️ {_lab_malo_t}")
                    elif nuevo_lab_sel not in _opc_lab_t:
                        _parecido_t = laboratorio_parecido(nuevo_lab_sel)
                        if _parecido_t:
                            st.warning(f"⚠️ «{nuevo_lab_sel}» se parece mucho a "
                                       f"**{_parecido_t}**, que ya existe. Si es el "
                                       f"mismo, elígelo de la lista; si de verdad es "
                                       f"otro, guarda y queda registrado.")
                        else:
                            st.caption(f"✨ «{nuevo_lab_sel}» es nuevo: al guardar "
                                       f"queda en la lista para la próxima vez.")

                    with c3:
                        # Un toque para el paso siguiente. El laboratorio que
                        # se acaba de elegir abajo cuenta para el botón.
                        _lab_av = None if nuevo_lab_sel == "NO ASIGNADO" else nuevo_lab_sel
                        _t_av = dict(t, laboratorio=_lab_av)
                        _txt_av = texto_avanzar(_t_av)
                        if _txt_av:
                            _prob_av = _lab_malo_t or problema_para_avanzar(_t_av)
                            if st.button(_txt_av, key=f"avanzar_{fac_id}",
                                         use_container_width=True, disabled=bool(_prob_av),
                                         help=_prob_av):
                                _sig = siguiente_estado(estado_de(t))
                                try:
                                    _avanzar_trabajo(t, _sig, lab=_lab_av)
                                except Exception as _e_av:
                                    reportar_fallo(f"pasar el trabajo {fac_id_display} a «{_sig}». "
                                                   f"Sigue como estaba", _e_av)
                                else:
                                    st.session_state.global_toast = (
                                        f"#{fac_id_display}: {_sig}.")
                                    limpiar_cache_datos()
                                    st.rerun()
                            if _prob_av:
                                # El laboratorio se elige justo debajo.
                                st.caption(("↓ " if "laboratorio" in _prob_av.lower() else "") + _prob_av)
                        # El control de calidad que falta lo dice su propio
                        # recuadro, justo debajo (no se frena la entrega: es
                        # cosa de quien atiende).

                    # ---- Guardar lo que se cambió ----
                    _venta_cambio = (nuevo_est != est_act or nuevo_lab_sel != lab_act
                                     or nuevo_orden_lab != orden_lab_act or nueva_altura != _alt_act_n)
                    _cc_cambio = _hay_cc and (_lote_cc != _lote_ini
                                              or (_mat_cc_t or None) != (_mat_ini or None))
                    if _venta_cambio or _cc_cambio:
                        if st.button(f"💾 Guardar #{fac_id_display}", key=f"btn_est_{fac_id}", type="primary",
                                     disabled=bool(_lab_malo_t)):
                            _hecho_g = []
                            try:
                                if (_cc_cambio and _abierto_t and _abierto_t.get("resultado") == CUMPLE
                                        and not _lote_cc):
                                    raise ValueError("un trabajo con el control de calidad aprobado "
                                                     "tiene que tener su lote")
                                if _venta_cambio:
                                    _upd_trab = {
                                        "estado_lab": nuevo_est,
                                        "laboratorio": nuevo_lab_sel if nuevo_lab_sel != "NO ASIGNADO" else None,
                                        "numero_orden_lab": nuevo_orden_lab or None,
                                    }
                                    if nueva_altura != _alt_act_n:
                                        _upd_trab["altura_focal"] = nueva_altura or None
                                    supabase.table("ventas_facturacion").update({
                                        **_upd_trab, **sello_auditoria(),
                                    }).eq("numero_factura", fac_id).execute()
                                    anotar_cambios("ventas_facturacion", fac_id, t, _upd_trab)
                                    # Lo que se escribió una vez queda para elegirlo
                                    # después, aquí y al registrar su factura.
                                    if nuevo_lab_sel != "NO ASIGNADO":
                                        registrar_laboratorio(nuevo_lab_sel)
                                    if (nuevo_est != est_act or nuevo_lab_sel != lab_act
                                            or nuevo_orden_lab != orden_lab_act):
                                        _hecho_g.append(f"Trabajo actualizado a: {nuevo_est}")
                                    else:
                                        _hecho_g.append(f"#{fac_id_display}: altura focal "
                                                        f"{nueva_altura or 'borrada'}")
                                if _cc_cambio:
                                    # Lote y material: en la fila que sigue abierta
                                    # del control (la anotada antes o la aprobada);
                                    # si no hay, o el lente anterior se devolvió,
                                    # en una nueva, todavía sin revisar.
                                    _fila_lm = {"lote": _lote_cc or None, "material": _mat_cc_t or None}
                                    if _abierto_t:
                                        supabase.table("control_calidad").update(_fila_lm).eq(
                                            "id", _abierto_t["id"]).execute()
                                        anotar_cambios("control_calidad", _abierto_t["id"], _abierto_t, _fila_lm)
                                    else:
                                        _lab_lm = None if nuevo_lab_sel == "NO ASIGNADO" else nuevo_lab_sel
                                        supabase.table("control_calidad").insert({
                                            "numero_factura": str(fac_id), "laboratorio": _lab_lm,
                                            "resultado": None, "fecha": now_co().isoformat(),
                                            **_fila_lm}).execute()
                                    _hecho_g.append(f"#{fac_id_display}: lote y material anotados")
                            except Exception as _e_g:
                                reportar_fallo(f"guardar #{fac_id_display}", _e_g)
                            else:
                                st.session_state.global_toast = " · ".join(_hecho_g) + "."
                                limpiar_cache_datos()
                                st.rerun()

                    # ---- Control de calidad (fase 34) ----
                    # Lote y material están arriba; aquí solo se decide si
                    # el lente cumple. El registro sanitario es el del
                    # laboratorio (Configuración › Laboratorios).
                    if _hay_cc:
                        _fecha_cc_t = fecha_iso_co(str(_cc_t.get("fecha") or ""))
                        if _cc_t.get("resultado") == CUMPLE:
                            qa, qb = st.columns([3, 1], vertical_alignment="center")
                            qa.caption(
                                f"✅ **Control de calidad:** cumple · lote **{_cc_t.get('lote')}** · "
                                + (f"{_cc_t['material']} · " if _cc_t.get("material") else "")
                                + f"registro sanitario {_cc_t.get('registro_sanitario') or 'sin anotar'} · "
                                f"{_cc_t.get('verificado_por') or ''}"
                                + (f", {_fecha_cc_t:%d/%m/%Y}" if _fecha_cc_t else ""))
                            qb.download_button(
                                "📄 Formato", key=f"cc_pdf_{fac_id}", type="tertiary",
                                data=functools.partial(pdf_control_calidad, [(t, _cc_t)]),
                                file_name=f"control_calidad_{fac_id_display}.pdf",
                                mime="application/pdf", use_container_width=True)
                        elif est_act == "En Laboratorio" and _cc_t.get("resultado") == NO_CUMPLE:
                            st.caption(f"↩️ Devuelto al laboratorio"
                                       + (f" el {_fecha_cc_t:%d/%m/%Y}" if _fecha_cc_t else "")
                                       + f": {_cc_t.get('motivo')}")
                        elif est_act == "Recibido en Óptica":
                            _lab_cc = str(t.get("laboratorio") or "").strip().upper()
                            _rs_cc = registro_sanitario_de(_lab_cc)
                            _error_cc = None
                            with st.container(border=True, key=f"cc_{fac_id}"):
                                q1, q2, q3 = st.columns([3, 1.1, 1.1], vertical_alignment="center")
                                # Qué se revisa, en la ayuda (ⓘ): a la vista
                                # solo el registro sanitario.
                                _revisa_cc = ("Se revisa: " + "; ".join(p.lower() for p in PUNTOS_VERIFICADOS)
                                              + ". La fórmula, la DP y la altura son las de la factura.")
                                if _rs_cc:
                                    q1.markdown(f"**🔍 Control de calidad** · Registro sanitario de "
                                                f"{_lab_cc}: **{_rs_cc}**", help=_revisa_cc)
                                else:
                                    q1.markdown("**🔍 Control de calidad**", help=_revisa_cc)
                                    q1.caption(f"⚠️ {_lab_cc or 'Sin laboratorio'} sin registro sanitario "
                                               f"· se anota en ⚙️ Configuración › Laboratorios")

                                def _guardar_cc(resultado, motivo=None):
                                    _fila_cc = {
                                        "numero_factura": str(fac_id), "laboratorio": _lab_cc or None,
                                        "registro_sanitario": _rs_cc or None,
                                        "lote": _lote_cc or None, "material": _mat_cc_t or None,
                                        "resultado": resultado,
                                        "motivo": (motivo or "").strip().upper() or None,
                                        "verificado_por": st.session_state.user_info.get("nombre"),
                                        "fecha": now_co().isoformat()}
                                    # Si ya se había anotado el lote o el material, se
                                    # completa esa misma fila; si no, una nueva.
                                    if _abierto_t:
                                        supabase.table("control_calidad").update(_fila_cc).eq(
                                            "id", _abierto_t["id"]).execute()
                                    else:
                                        supabase.table("control_calidad").insert(_fila_cc).execute()

                                if q2.button("✅ Cumple", key=f"cc_cumple_{fac_id}", type="primary",
                                             use_container_width=True):
                                    _error_cc = problema_control(CUMPLE, _lote_cc, None)
                                    if not _error_cc:
                                        try:
                                            _guardar_cc(CUMPLE)
                                        except Exception as _e_cc:
                                            reportar_fallo(f"guardar el control de calidad de "
                                                           f"#{fac_id_display}", _e_cc)
                                        else:
                                            st.session_state.global_toast = (
                                                f"#{fac_id_display}: control de calidad guardado.")
                                            limpiar_cache_datos()
                                            st.rerun()
                                with q3.popover("❌ No cumple", use_container_width=True):
                                    _motivo_cc = st.text_area(
                                        "¿Qué no cumple?", key=f"cc_motivo_{fac_id}",
                                        placeholder="P. ej. el eje del OD está a 20° y se pidió a 10°")
                                    st.caption("El trabajo vuelve a «En Laboratorio» y el rechazo "
                                               "queda anotado para el laboratorio.")
                                    if st.button("↩️ Devolver al laboratorio", key=f"cc_devolver_{fac_id}",
                                                 use_container_width=True):
                                        _prob_cc = problema_control(NO_CUMPLE, _lote_cc, _motivo_cc)
                                        if _prob_cc:
                                            st.error(f"⚠️ {_prob_cc}")
                                        else:
                                            try:
                                                _guardar_cc(NO_CUMPLE, _motivo_cc)
                                                _upd_dev = {"estado_lab": "En Laboratorio"}
                                                supabase.table("ventas_facturacion").update({
                                                    **_upd_dev, **sello_auditoria(),
                                                }).eq("numero_factura", fac_id).execute()
                                                anotar_cambios("ventas_facturacion", fac_id, t, _upd_dev)
                                            except Exception as _e_cc:
                                                reportar_fallo(f"devolver #{fac_id_display} al "
                                                               f"laboratorio", _e_cc)
                                            else:
                                                st.session_state.global_toast = (
                                                    f"#{fac_id_display} devuelto a {_lab_cc or 'el laboratorio'}.")
                                                limpiar_cache_datos()
                                                st.rerun()
                                if _error_cc:
                                    st.error(f"⚠️ {_error_cc}")

                    with c3:
                        # Botón WhatsApp — aparece solo cuando el estado es "Recibido en Óptica"
                        if est_act == "Recibido en Óptica":
                            nombre_pac = str(t.get("titular_nombre", "")).split()[0].capitalize()
                            celular_pac = str(t.get("titular_tel", t.get("celular", ""))).strip()
                            if not celular_pac or celular_pac in ("None", ""):
                                # Con caché: era una consulta por tarjeta en cada clic.
                                pac_data = consulta("pacientes",
                                                    (("eq", "documento", str(t.get("paciente_documento", ""))),),
                                                    columnas="celular")
                                celular_pac = str(pac_data[0].get("celular", "")) if pac_data else ""
                            cel_digits = "".join(filter(str.isdigit, celular_pac))
                            if cel_digits.startswith("57") and len(cel_digits) == 12:
                                cel_wa = cel_digits
                            elif len(cel_digits) == 10:
                                cel_wa = "57" + cel_digits
                            else:
                                cel_wa = cel_digits
                            # Mensaje sin emojis para evitar problemas de codificación
                            msg_wa = (
                                f"Hola {nombre_pac}, te saludamos de Boomerang Vision. "
                                f"Te informamos que tus gafas ya se encuentran listas para retirar "
                                f"en nuestra optica. Te esperamos!"
                            )
                            import urllib.parse as _up
                            sin_cel = not cel_wa or len(cel_wa) < 10
                            wa_url  = f"https://wa.me/{cel_wa}?text={_up.quote(msg_wa)}" if not sin_cel else "#"
                            btn_opacity = "opacity:0.5;cursor:not-allowed;pointer-events:none;" if sin_cel else ""
                            aviso_p = (
                                "<p style='margin:6px 0 0 0;font-size:0.78em;"
                                "color:#b45309;text-align:center;'>"
                                "Sin numero de celular registrado para este paciente.</p>"
                            ) if sin_cel else ""
                            # SVG fuera del f-string para evitar que las llaves de los path
                            # sean interpretadas como variables de Python
                            svg_icon = (
                                '<svg xmlns="http://www.w3.org/2000/svg" width="15" height="15" '
                                'viewBox="0 0 24 24" fill="white" style="flex-shrink:0;">'
                                '<path d="M17.472 14.382c-.297-.149-1.758-.867-2.03-.967'
                                '-.273-.099-.471-.148-.67.15-.197.297-.767.966-.94 1.164'
                                '-.173.199-.347.223-.644.075-.297-.15-1.255-.463-2.39-1.475'
                                '-.883-.788-1.48-1.761-1.653-2.059-.173-.297-.018-.458.13-.606'
                                '.134-.133.298-.347.446-.52.149-.174.198-.298.298-.497'
                                '.099-.198.05-.371-.025-.52-.075-.149-.669-1.612-.916-2.207'
                                '-.242-.579-.487-.5-.669-.51-.173-.008-.371-.01-.57-.01'
                                '-.198 0-.52.074-.792.372-.272.297-1.04 1.016-1.04 2.479'
                                ' 0 1.462 1.065 2.875 1.213 3.074.149.198 2.096 3.2 5.077 4.487'
                                '.709.306 1.262.489 1.694.625.712.227 1.36.195 1.871.118'
                                '.571-.085 1.758-.719 2.006-1.413.248-.694.248-1.289'
                                '.173-1.413-.074-.124-.272-.198-.57-.347z"/>'
                                '<path d="M12 0C5.373 0 0 5.373 0 12c0 2.123.554 4.116'
                                ' 1.524 5.845L0 24l6.318-1.508A11.95 11.95 0 0012 24'
                                'c6.627 0 12-5.373 12-12S18.627 0 12 0zm0 21.818'
                                'a9.808 9.808 0 01-5.032-1.388l-.36-.214-3.733.891'
                                '.939-3.618-.236-.374A9.808 9.808 0 012.182 12'
                                'C2.182 6.575 6.575 2.182 12 2.182S21.818 6.575'
                                ' 21.818 12 17.425 21.818 12 21.818z"/>'
                                '</svg>'
                            )
                            wa_html = (
                                '<div style="margin-top:12px;margin-bottom:16px;width:100%;box-sizing:border-box;">'
                                f'<a href="{wa_url}" target="_blank" style="'
                                'display:flex;align-items:center;justify-content:center;'
                                'gap:8px;width:100%;box-sizing:border-box;'
                                'background-color:#1a7f37;color:#ffffff;'
                                'padding:9px 12px;border-radius:6px;'
                                'font-weight:700;font-size:0.85em;'
                                'text-decoration:none;letter-spacing:0.2px;'
                                f'box-shadow:0 2px 6px rgba(37,211,102,0.30);{btn_opacity}">'
                                + svg_icon +
                                'Avisar al paciente por WhatsApp'
                                '</a>'
                                + aviso_p +
                                '</div>'
                            )
                            st.markdown(wa_html, unsafe_allow_html=True)

            if total_pags_trab > 1:
                nt1, nt2, nt3, nt4, nt5 = st.columns([1, 1, 2, 1, 1])
                if nt1.button("⏮ Primera", key="trab_first", disabled=(pag_trab == 1), use_container_width=True):
                    st.session_state.trab_pagina = 1; st.rerun()
                if nt2.button("◀ Anterior", key="trab_prev", disabled=(pag_trab == 1), use_container_width=True):
                    st.session_state.trab_pagina = pag_trab - 1; st.rerun()
                nt3.markdown(f"<div style='text-align:center;padding-top:8px;'>{pag_trab} / {total_pags_trab}</div>", unsafe_allow_html=True)
                if nt4.button("Siguiente ▶", key="trab_next", disabled=(pag_trab == total_pags_trab), use_container_width=True):
                    st.session_state.trab_pagina = pag_trab + 1; st.rerun()
                if nt5.button("Última ⏭", key="trab_last", disabled=(pag_trab == total_pags_trab), use_container_width=True):
                    st.session_state.trab_pagina = total_pags_trab; st.rerun()
        else:
            st.info("No hay trabajos registrados con esos filtros.")

# ------------------------------------------
# MÓDULO 5b: PAGOS A LABORATORIOS
# ------------------------------------------
# El laboratorio recibe varios trabajos y luego pasa UNA factura por
# todos. Esa factura se paga de una vez o en abonos. Hasta ahora un pago
# a laboratorio era solo un gasto en caja: se veía cuánto se había
# pagado, nunca cuánto quedaba debiendo.
#
# La unidad de la deuda es la factura del laboratorio y no el trabajo,
# porque el sistema no sabe cuánto cobra el laboratorio por cada trabajo
# -- eso solo aparece en su factura.
elif modulo == "🧾 Pagos a Laboratorios":
    styled_header("Pagos a Laboratorios", "🧾")

    if not tabla_existe("facturas_laboratorio"):
        st.warning("⚠️ Faltan las tablas en Supabase. Corre "
                   "`migraciones/fase6_pagos_laboratorio.sql` y vuelve a entrar.")
    else:
        _facturas_lab = leer("las facturas de laboratorio", consulta, "facturas_laboratorio",
                             orden=("fecha_factura", True), todas=True)
        # Un abono anulado se queda guardado pero deja de contar: como el
        # saldo se calcula sumando los abonos, filtrarlo aqui devuelve la
        # deuda a su sitio en todo el modulo de una vez.
        _pagos_todos = leer("los pagos a laboratorios", consulta, "pagos_laboratorio", todas=True)
        _pagos_lab = [p for p in _pagos_todos
                      if str(p.get("estado") or "ACTIVO").upper() != "ANULADO"]

        # Lo abonado NO se guarda en la factura: se suma de sus pagos. Un
        # dato que se puede calcular y además se guarda acaba
        # desincronizándose, y entonces hay dos verdades.
        _abonado_por = {}
        for _p in _pagos_lab:
            _k = _p.get("id_factura_lab")
            _abonado_por[_k] = _abonado_por.get(_k, 0) + float(_p.get("monto") or 0)

        def _saldo_de(f):
            return float(f.get("total") or 0) - _abonado_por.get(f.get("id_factura_lab"), 0)

        _activas = [f for f in _facturas_lab if str(f.get("estado") or "ACTIVA") != "ANULADA"]
        _pendientes = [f for f in _activas if _saldo_de(f) > 0.5]
        _deuda_total = sum(_saldo_de(f) for f in _pendientes)

        _hoy_lab = now_co().date()

        # Los campos se vacían SOLO cuando la factura se guardó de verdad.
        # Si se limpiaran también al fallar una validación, quien escribió
        # mal el total perdería todo lo demás y volvería a teclearlo.
        if st.session_state.get("trigger_clear_factura_lab"):
            for _k, _v in (("lab_nueva_factura_sel", None),
                           ("num_factura_lab_input", ""),
                           ("total_factura_lab_input", ""),
                           ("obs_factura_lab_input", ""),
                           ("fecha_factura_lab_input", _hoy_lab),
                           ("fecha_venc_lab_input", _hoy_lab + timedelta(days=15))):
                st.session_state[_k] = _v
            st.session_state.trigger_clear_factura_lab = False

        # Al corregir una factura se borran los campos de ESA factura, no
        # los de todas: cada una tiene sus propias claves, y dejarlas con
        # lo tecleado haría que al volver a abrirla se viera lo viejo.
        _fac_editada = st.session_state.pop("trigger_clear_editar_fac_lab", None)
        if _fac_editada is not None:
            for _pref in ("ed_lab", "ed_num", "ed_ffac", "ed_fven", "ed_total", "ed_obs"):
                st.session_state.pop(f"{_pref}_{_fac_editada}", None)
            st.session_state.pop("editar_fac_lab_sel", None)

        # La lista sale ordenada por número de facturas: el laboratorio al
        # que más le compras es el que más veces vas a registrar, así que es
        # el que debe estar arriba. Los del catálogo que todavía no tienen
        # ninguna factura van al final, en orden alfabético, para que su
        # nombre bien escrito esté disponible desde el principio -- que es
        # donde se cuelan los errores de digitación.
        #
        # Se calcula aquí, fuera de las pestañas, porque la usan dos: la de
        # registrar y la de corregir.
        _cuenta_lab = {}
        for _f in _facturas_lab:
            _n = normalizar_lab(_f.get("laboratorio"))
            if _n:
                _cuenta_lab[_n] = _cuenta_lab.get(_n, 0) + 1
        # La lista sale del catálogo compartido --la misma que ofrece
        # Control de Trabajos-- ordenada por uso: arriba los que más
        # facturas tienen, que son los que más se van a elegir.
        _del_catalogo = opciones_laboratorios()
        _con_facturas = sorted(_cuenta_lab, key=lambda n: (-_cuenta_lab[n], n))
        _opciones_lab = ([n for n in _con_facturas if n in _del_catalogo]
                         + sorted(set(_del_catalogo) - set(_con_facturas)))

        def _fecha_o_none(v):
            """La fecha guardada como texto, lista para un date_input."""
            try:
                return datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
            except Exception:
                return None

        def _dias_vencida(f):
            v = f.get("fecha_vencimiento")
            if not v:
                return None
            try:
                return (_hoy_lab - datetime.strptime(str(v)[:10], "%Y-%m-%d").date()).days
            except Exception:
                return None

        _vencidas = [f for f in _pendientes
                     if (_dias_vencida(f) or -1) > 0]

        with st.container(key="cifras_pagos_lab"):
            kl1, kl2, kl3 = st.columns(3)
        kl1.metric("💰 Debes en total", f"${format_currency_co(_deuda_total)}")
        kl2.metric("🧾 Facturas pendientes", f"{len(_pendientes)}")
        kl3.metric("🔴 Vencidas", f"{len(_vencidas)}",
                   help="Pasaron de su fecha de vencimiento y aún tienen saldo.")

        (tab_lab_pend, tab_lab_nueva, tab_lab_edit,
         tab_lab_mes, tab_lab_hist) = st.tabs(
            ["📌 Pendientes", "➕ Registrar factura",
             "✏️ Corregir", "📅 Por laboratorio y mes", "📜 Historial"])

        # -------------------------------------------------------------
        # PENDIENTES
        # -------------------------------------------------------------
        with tab_lab_pend:
            if not _pendientes:
                st.success("✅ No le debes nada a ningún laboratorio.")
            else:
                # Por laboratorio primero: cuando llaman a cobrar, llaman
                # por el total que se les debe, no por una factura suelta.
                _por_lab = {}
                for f in _pendientes:
                    _l = str(f.get("laboratorio") or "SIN NOMBRE").strip().upper()
                    _por_lab[_l] = _por_lab.get(_l, 0) + _saldo_de(f)
                df_deuda_lab = (pd.DataFrame(
                    [{"Laboratorio": k, "Saldo": v} for k, v in _por_lab.items()])
                    .sort_values("Saldo", ascending=False))
                chart_deuda = alt.Chart(df_deuda_lab).mark_bar(
                    size=22, cornerRadiusTopRight=4, cornerRadiusBottomRight=4,
                    color="#2a78d6"
                ).encode(
                    y=alt.Y("Laboratorio:N", sort=list(df_deuda_lab["Laboratorio"]),
                            title=None, scale=alt.Scale(paddingInner=0.3)),
                    # tickCount acotado: sin él, un saldo de $1,2 millones
                    # pinta veinticinco etiquetas de eje.
                    x=alt.X("Saldo:Q", title="Saldo pendiente ($)",
                            axis=alt.Axis(format=",.0f", tickCount=6)),
                    tooltip=[alt.Tooltip("Laboratorio:N"),
                             alt.Tooltip("Saldo:Q", format=",.0f")],
                    # 45px por banda: medido en el navegador, por debajo de
                    # eso la barra ocupa la banda entera y las barras se
                    # leen como un bloque continuo.
                ).properties(height=max(170, 45 * len(df_deuda_lab)))
                grafica(chart_deuda)

                st.divider()
                st.markdown("#### Facturas por pagar")

                # Un botón por laboratorio al que se le debe algo. La
                # gráfica de arriba dice a quién le debes más; esto deja
                # ver SOLO sus facturas, que es lo que hace falta cuando
                # ese laboratorio llama a cobrar. Cada botón trae su
                # saldo, para no tener que ir a buscarlo a la gráfica.
                #
                # Van ordenados por lo que se les debe, de mayor a menor:
                # el mismo orden de las barras de arriba, para que las dos
                # cosas se lean juntas.
                _labs_pend = sorted(_por_lab.items(), key=lambda kv: -kv[1])
                _OPC_TODOS = "Todos"
                _etq_lab = {f"{_l} · ${format_currency_co(_s)}": _l
                            for _l, _s in _labs_pend}
                _elegido = st.pills(
                    "Ver solo un laboratorio",
                    [_OPC_TODOS] + list(_etq_lab.keys()),
                    default=_OPC_TODOS, key="pend_lab_filtro")
                # st.pills se APAGA al volver a pulsar la opción marcada y
                # devuelve None. Aquí eso no es un problema que avisar
                # sino el gesto natural de "quitar el filtro": sin ninguno
                # puesto, se ven todas.
                _lab_sel = _etq_lab.get(_elegido) if _elegido else None

                _lista_pend = [f for f in _pendientes
                               if _lab_sel is None
                               or str(f.get("laboratorio") or "").strip().upper() == _lab_sel]

                if _lab_sel:
                    _suma_sel = sum(_saldo_de(f) for f in _lista_pend)
                    st.caption(f"**{len(_lista_pend)}**{pl(len(_lista_pend), ' factura(s)')} de **{_lab_sel}** · "
                               f"debes **${format_currency_co(_suma_sel)}**. "
                               f"De la más antigua a la más reciente.")
                else:
                    st.caption("De la más antigua a la más reciente: primero lo que "
                               "lleva más tiempo esperando.")

                for f in sorted(_lista_pend, key=lambda x: str(x.get("fecha_factura") or "")):
                    _id = f.get("id_factura_lab")
                    _saldo = _saldo_de(f)
                    _ab = _abonado_por.get(_id, 0)
                    _venc = _dias_vencida(f)
                    with st.container(border=True):
                        c1, c2, c3 = st.columns([3, 2, 2])
                        _num = f.get("numero_factura_lab") or "sin número"
                        c1.markdown(f"**{str(f.get('laboratorio') or '').upper()}** · "
                                    f"factura `{_num}`")
                        c1.caption(f"Del {fecha_corta(f.get('fecha_factura'))}"
                                   + (f" · vence el {fecha_corta(f.get('fecha_vencimiento'))}"
                                      if f.get("fecha_vencimiento") else ""))
                        if _venc is not None and _venc > 0:
                            c1.markdown(f"🔴 **Vencida hace {_venc}{pl(_venc, ' día(s)')}**")
                        c2.metric("Saldo", f"${format_currency_co(_saldo)}")
                        c3.caption(f"Total ${format_currency_co(f.get('total'))}")
                        if _ab:
                            c3.caption(f"Abonado ${format_currency_co(_ab)}")
                        if f.get("observaciones"):
                            st.caption(f"📝 {f['observaciones']}")

                        with st.expander("💵 Abonar a esta factura"):
                            with st.form(f"form_pago_lab_{_id}"):
                                pc1, pc2 = st.columns(2)
                                _monto_txt = pc1.text_input(
                                    "Monto a pagar ($)",
                                    value=str(int(_saldo)),
                                    key=f"monto_pago_lab_{_id}")
                                pc1.caption("Viene el saldo completo. "
                                            "Cámbialo si es un abono parcial.")
                                _metodo = pc2.selectbox("Método de pago",
                                                        METODOS_PAGO_GASTO,
                                                        key=f"metodo_pago_lab_{_id}")
                                _confirmar = st.form_submit_button(
                                    "💾 Registrar pago", type="primary",
                                    use_container_width=True)

                            if _confirmar:
                                _monto = parse_money_co(_monto_txt)
                                if _monto <= 0:
                                    st.error("⚠️ El monto tiene que ser mayor que cero.")
                                elif _monto > _saldo + 0.5:
                                    st.error(f"⚠️ El abono (${format_currency_co(_monto)}) "
                                             f"es mayor que el saldo "
                                             f"(${format_currency_co(_saldo)}). "
                                             f"Corrige el monto.")
                                elif gasto_igual_reciente(
                                        f"LABORATORIO {str(f.get('laboratorio') or '').upper()}"
                                        + (f" FACT {f.get('numero_factura_lab')}"
                                           if f.get("numero_factura_lab") else ""),
                                        _monto) and not st.session_state.get(
                                            f"dup_pago_ok_{_id}"):
                                    # Mismo freno que en los gastos: el doble
                                    # clic aquí crea DOS abonos y DOS gastos, y
                                    # la deuda con el laboratorio baja el doble
                                    # de lo que se pagó. Ya hay un caso así en
                                    # la base (QARZO, 25/09, dos abonos de
                                    # 78.400 en el mismo minuto).
                                    st.error(
                                        f"🛑 **Acabas de registrar este mismo abono** de "
                                        f"${format_currency_co(_monto)} a esta factura, hace "
                                        f"menos de {MINUTOS_GASTO_REPETIDO} minutos. Si le "
                                        f"diste dos veces al botón, el abono ya está: no lo "
                                        f"repitas o la deuda bajará el doble.")
                                    st.checkbox(
                                        "Sí, son dos abonos distintos del mismo valor",
                                        key=f"dup_pago_ok_{_id}")
                                else:
                                    # El gasto se crea aquí y no se deja para
                                    # después: si el abono queda registrado y
                                    # el gasto no, el dinero desaparece de la
                                    # analítica sin que nadie lo note.
                                    #
                                    # DIARIO cuando es efectivo, MENSUAL en lo
                                    # demás: el cuadre de caja solo descuenta
                                    # los gastos DIARIOS pagados en efectivo,
                                    # así que un pago en efectivo marcado
                                    # MENSUAL dejaría la gaveta descuadrada por
                                    # ese importe.
                                    _desc = (f"LABORATORIO {str(f.get('laboratorio') or '').upper()}"
                                             + (f" FACT {f.get('numero_factura_lab')}"
                                                if f.get("numero_factura_lab") else ""))
                                    _id_gasto = None
                                    try:
                                        _res_g = supabase.table("gastos_caja").insert({
                                            "descripcion": _desc,
                                            "monto": _monto,
                                            "metodo_pago": _metodo,
                                            "fecha_gasto": now_co().isoformat(),
                                            "tipo_gasto": "DIARIO" if _metodo == "EFECTIVO" else "MENSUAL",
                                            "categoria_gasto": "LABORATORIO Y PROVEEDORES",
                                        }).execute()
                                        if _res_g.data:
                                            _id_gasto = _res_g.data[0].get("id_gasto")
                                    except Exception as err_g:
                                        st.error(f"⚠️ No se pudo registrar el gasto en caja "
                                                 f"({err_g}). El abono NO se guardó, para que "
                                                 f"las dos cosas no se separen.")
                                        _id_gasto = "ERROR"

                                    if _id_gasto != "ERROR":
                                        supabase.table("pagos_laboratorio").insert({
                                            "id_factura_lab": _id,
                                            "monto": _monto,
                                            "metodo_pago": _metodo,
                                            "fecha_pago": now_co().isoformat(),
                                            "id_gasto": _id_gasto,
                                            "registrado_por": st.session_state.get(
                                                "user_info", {}).get("nombre", "Desconocido"),
                                        }).execute()
                                        _resta = _saldo - _monto
                                        st.session_state.global_toast = (
                                            f"Pago de ${format_currency_co(_monto)} a "
                                            f"{str(f.get('laboratorio') or '').upper()}. "
                                            + ("Factura saldada." if _resta < 0.5 else
                                               f"Queda ${format_currency_co(_resta)}."))
                                        limpiar_cache_datos()
                                        st.rerun()

        # -------------------------------------------------------------
        # REGISTRAR FACTURA
        # -------------------------------------------------------------
        with tab_lab_nueva:
            st.caption("La factura que te pasa el laboratorio por los trabajos "
                       "que le mandaste. Los abonos van luego contra ella. "
                       "En la lista de laboratorios salen primero los que más "
                       "facturas tienen; elegirlo de ahí en vez de escribirlo "
                       "evita que el mismo entre dos veces con una letra "
                       "distinta y su deuda salga partida en dos.")
            # El laboratorio va FUERA del formulario a propósito. Dentro de
            # un st.form los widgets no provocan rerun, así que el aviso de
            # "se parece a uno que ya existe" no llegaría a aparecer nunca
            # -- y es justo mientras se escribe cuando sirve, que es el
            # único momento en que todavía se puede elegir el de la lista
            # en vez de crear un duplicado. Por esa misma regla ya había
            # muerto antes la opción "➕ Otro (escribir)": el campo que
            # debía destapar no aparecía, así que tres facturas de tres
            # laboratorios distintos acabaron las tres a nombre del primero.
            _lab_sel = st.selectbox(
                "Laboratorio", _opciones_lab,
                index=None, accept_new_options=True,
                key="lab_nueva_factura_sel",
                placeholder="Elige el laboratorio, o escribe uno nuevo")
            _lab_final = str(_lab_sel or "").strip().upper()
            _lab_malo_f = (problema_nombre_laboratorio(_lab_final)
                           if _lab_final not in _opciones_lab else None)
            if _lab_malo_f:
                st.warning(f"⚠️ {_lab_malo_f}")
            elif _lab_final and _lab_final not in _opciones_lab:
                _parecido_f = laboratorio_parecido(_lab_final)
                if _parecido_f:
                    st.warning(f"⚠️ «{_lab_final}» se parece mucho a **{_parecido_f}**, "
                               f"que ya existe. Si es el mismo, elígelo de la lista; "
                               f"si de verdad es otro, sigue y queda registrado.")
                else:
                    st.caption(f"✨ «{_lab_final}» es nuevo: al registrar la factura "
                               f"queda en la lista para la próxima vez.")

            with st.form("form_nueva_factura_lab"):
                _num_lab = st.text_input("N° de factura del laboratorio",
                                         key="num_factura_lab_input").strip().upper()

                fd1, fd2, fd3 = st.columns([2, 2, 3])
                _fecha_f = fd1.date_input("Fecha de la factura", value=_hoy_lab,
                                          key="fecha_factura_lab_input", format="DD/MM/YYYY")
                # Quince días desde hoy por defecto: es el plazo habitual, y
                # dejarlo vacío hacía que casi ninguna factura tuviera
                # vencimiento -- con lo que el aviso de "vencida" no avisaba
                # de nada. Se puede cambiar factura por factura.
                _fecha_v = fd2.date_input("Vence el",
                                          value=_hoy_lab + timedelta(days=15),
                                          key="fecha_venc_lab_input", format="DD/MM/YYYY")
                _total_txt = fd3.text_input("Total de la factura ($)",
                                            key="total_factura_lab_input")
                st.caption("El vencimiento viene a 15 días, que es el plazo "
                           "habitual. Cámbialo si el laboratorio te da otro.")
                _obs_lab = st.text_input("Observaciones (opcional)",
                                         key="obs_factura_lab_input",
                                         placeholder="Ej: cubre los trabajos del 5 al 18 de agosto")
                _guardar_f = st.form_submit_button("💾 Registrar factura",
                                                   type="primary",
                                                   use_container_width=True)

            if _guardar_f:
                _total_f = parse_money_co(_total_txt)
                _dup = [f for f in _activas
                        if str(f.get("laboratorio") or "").strip().upper() == _lab_final
                        and str(f.get("numero_factura_lab") or "").strip().upper() == _num_lab
                        and _num_lab]
                if not _lab_final:
                    st.warning("⚠️ Falta el laboratorio.")
                elif _lab_malo_f:
                    st.warning(f"⚠️ {_lab_malo_f}")
                elif _total_f <= 0:
                    st.warning("⚠️ El total tiene que ser mayor que cero.")
                elif _dup:
                    # Sin esto, la misma factura entra dos veces y la deuda
                    # con ese laboratorio sale al doble.
                    st.error(f"⚠️ Ya hay una factura `{_num_lab}` de {_lab_final} "
                             f"registrada. Búscala en Pendientes o en el Historial.")
                else:
                    # No se registra todavía: primero un resumen para
                    # confirmar. Es lo que más se corrige de la app (11 %), y
                    # 6 de cada 10 correcciones llegan en menos de media hora:
                    # errores al teclearla desde el papel, que dentro de un
                    # st.form no se ven hasta después de guardar.
                    st.session_state.factura_lab_pendiente = {
                        "laboratorio": _lab_final, "numero": _num_lab,
                        "fecha": str(_fecha_f),
                        "vence": str(_fecha_v) if _fecha_v else None,
                        "total": _total_f, "obs": _obs_lab,
                    }

            _pend_fl = st.session_state.get("factura_lab_pendiente")
            if _pend_fl:
                def _ddmm(iso):
                    try:
                        return datetime.strptime(iso, "%Y-%m-%d").strftime("%d/%m/%Y")
                    except (TypeError, ValueError):
                        return "—"
                with st.container(border=True, key="confirmar_factura_lab"):
                    st.markdown("**¿Registro esta factura?**")
                    st.markdown(
                        f"**{_pend_fl['laboratorio']}** · Factura N° "
                        f"`{_pend_fl['numero'] or 'sin número'}` · "
                        f"**${format_currency_co(_pend_fl['total'])}**  \n"
                        f"Del {_ddmm(_pend_fl['fecha'])} · vence {_ddmm(_pend_fl['vence'])}"
                        + (f" · {_pend_fl['obs']}" if _pend_fl.get("obs") else ""))
                    if not _pend_fl["numero"]:
                        st.caption("⚠️ Sin número de factura: después cuesta encontrarla "
                                   "y no se puede comprobar si ya estaba registrada.")
                    _cf1, _cf2 = st.columns(2)
                    _si_fl = _cf1.button("✅ Sí, registrar", type="primary",
                                         use_container_width=True, key="factura_lab_si")
                    if _cf2.button("✏️ Corregir", use_container_width=True,
                                   key="factura_lab_corregir"):
                        st.session_state.pop("factura_lab_pendiente", None)
                        st.rerun()
                if _si_fl:
                    # Se vuelve a mirar el duplicado: entre el primer clic y
                    # este, otra persona pudo registrar la misma factura.
                    # EN VIVO, no con la lista en caché de la pantalla: es
                    # justo la comprobación que tiene que ver lo último.
                    _dup2 = []
                    if _pend_fl["numero"]:
                        _vivas = (supabase.table("facturas_laboratorio")
                                  .select("laboratorio,numero_factura_lab,estado")
                                  .eq("numero_factura_lab", _pend_fl["numero"])
                                  .execute().data or [])
                        _dup2 = [f for f in _vivas
                                 if str(f.get("estado") or "").upper() != "ANULADA"
                                 and str(f.get("laboratorio") or "").strip().upper() == _pend_fl["laboratorio"]]
                    if _dup2:
                        st.session_state.pop("factura_lab_pendiente", None)
                        st.session_state.global_toast_icon = "⚠️"
                        st.session_state.global_toast = (
                            f"No se registró: ya hay una factura {_pend_fl['numero']} de "
                            f"{_pend_fl['laboratorio']}. Búscala en Pendientes.")
                        st.rerun()
                    _lab_final, _total_f = _pend_fl["laboratorio"], _pend_fl["total"]
                    supabase.table("facturas_laboratorio").insert({
                        "laboratorio": _lab_final,
                        "numero_factura_lab": _pend_fl["numero"] or None,
                        "fecha_factura": _pend_fl["fecha"],
                        "fecha_vencimiento": _pend_fl["vence"],
                        "total": _total_f,
                        "estado": "ACTIVA",
                        "observaciones": _pend_fl["obs"] or None,
                        "creado_por": st.session_state.get(
                            "user_info", {}).get("nombre", "Desconocido"),
                    }).execute()
                    st.session_state.pop("factura_lab_pendiente", None)
                    # Lo que se escribió una vez queda en el catálogo para
                    # poder ELEGIRLO después, aquí y en Control de Trabajos.
                    _era_nuevo = registrar_laboratorio(_lab_final)
                    st.session_state.global_toast = (
                        f"Factura de {_lab_final} por "
                        f"${format_currency_co(_total_f)} registrada."
                        + (f" {_lab_final} queda en la lista de laboratorios."
                           if _era_nuevo else ""))
                    st.session_state.trigger_clear_factura_lab = True
                    limpiar_cache_datos()
                    st.rerun()

        # -------------------------------------------------------------
        # HISTORIAL
        # -------------------------------------------------------------
        # -------------------------------------------------------------
        # CORREGIR UNA FACTURA YA REGISTRADA
        # -------------------------------------------------------------
        with tab_lab_edit:
            # -------------------------------------------------------
            # CORREGIR: UNA FACTURA O UN ABONO
            # -------------------------------------------------------
            # Antes esta pestaña escondía la mitad de lo que hace. Al
            # entrar solo se veía una barra gris plegada ("Corregir o
            # anular un abono ya registrado") y, debajo, un desplegable
            # con TODAS las facturas en una sola lista: 30 hoy, y
            # subiendo. Sin filtro, sin orden y sin saber de un vistazo
            # cuál debe dinero. Para arreglar un abono había que
            # adivinar que estaba detrás de esa barra.
            #
            # Ahora se elige primero QUÉ se va a arreglar -- las dos
            # opciones a la vista, ninguna escondida -- y la lista se
            # puede filtrar y ordenar antes de buscar en ella.
            #
            # La lógica de guardado, las validaciones y el enlace con el
            # gasto no cambian: es la misma de antes, movida de sitio.

            def _dmy(v):
                """Una fecha guardada como texto, en dd/mm/aaaa."""
                try:
                    return datetime.strptime(str(v)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                except Exception:
                    return str(v or "")[:10] or "sin fecha"

            def _estado_fac(f):
                if str(f.get("estado")) == "ANULADA":
                    return "Anuladas"
                return "Pagadas" if _saldo_de(f) <= 0.5 else "Por pagar"

            _que_corregir = st.radio(
                "¿Qué hay que arreglar?",
                ["🧾 Una factura del laboratorio", "💵 Un abono que le hiciste"],
                horizontal=True, key="lab_que_corregir")

            st.divider()

            # ===========================================================
            # CORREGIR UNA FACTURA
            # ===========================================================
            if _que_corregir.startswith("🧾"):
                if not _facturas_lab:
                    st.info("Todavía no hay facturas que corregir.")
                else:
                    _labs_con_fac = sorted({str(f.get("laboratorio") or "").upper()
                                            for f in _facturas_lab if f.get("laboratorio")})
                    fc1, fc2, fc3 = st.columns([2, 2, 3])
                    _lab_fil = fc1.selectbox(
                        "Laboratorio", ["Todos"] + _labs_con_fac, key="corr_fac_lab")
                    # Por pagar primero, a propósito: es el estado en el
                    # que casi siempre se entra a corregir algo.
                    _est_fil = fc2.selectbox(
                        "Estado", ["Por pagar", "Pagadas", "Anuladas", "Todas"],
                        key="corr_fac_estado")
                    _orden_fil = fc3.selectbox(
                        "Ordenar por",
                        ["Lo que falta por pagar (de mayor a menor)",
                         "Vencimiento más próximo",
                         "Más recientes primero",
                         "Laboratorio (A-Z)"],
                        key="corr_fac_orden")

                    _lista = [f for f in _facturas_lab
                              if (_lab_fil == "Todos"
                                  or str(f.get("laboratorio") or "").upper() == _lab_fil)
                              and (_est_fil == "Todas" or _estado_fac(f) == _est_fil)]

                    if _orden_fil.startswith("Lo que falta"):
                        _lista.sort(key=_saldo_de, reverse=True)
                    elif _orden_fil.startswith("Vencimiento"):
                        # Las que no tienen vencimiento van al final: no
                        # tienen plazo, no corre prisa por ellas.
                        _lista.sort(key=lambda f: (not f.get("fecha_vencimiento"),
                                                   str(f.get("fecha_vencimiento") or "")))
                    elif _orden_fil.startswith("Más recientes"):
                        _lista.sort(key=lambda f: str(f.get("fecha_factura") or ""),
                                    reverse=True)
                    else:
                        _lista.sort(key=lambda f: (str(f.get("laboratorio") or "").upper(),
                                                   str(f.get("fecha_factura") or "")))

                    _falta = sum(_saldo_de(f) for f in _lista if _estado_fac(f) == "Por pagar")
                    st.caption(
                        f"**{len(_lista)}**{pl(len(_lista), ' factura(s)')} con ese filtro"
                        + (f" · falta por pagar **${format_currency_co(_falta)}**"
                           if _falta > 0.5 else "")
                        + " — aquí se corrige el laboratorio, el número, las fechas "
                          "o el total. Los abonos ya hechos no se tocan.")

                    if not _lista:
                        st.info("Ninguna factura cumple ese filtro. Prueba con "
                                "**Estado: Todas**.")
                    else:
                        def _etiqueta_fac(f):
                            _s = _saldo_de(f)
                            _d = _dias_vencida(f)
                            if str(f.get("estado")) == "ANULADA":
                                _ico, _est = "⚪", "anulada"
                            elif _s <= 0.5:
                                _ico, _est = "✅", "pagada"
                            elif (_d or -1) > 0:
                                _ico = "🔴"
                                _est = (f"debe ${format_currency_co(_s)} · "
                                        f"vencida hace {_d}{pl(_d, ' día(s)')}")
                            else:
                                _ico, _est = "🟡", f"debe ${format_currency_co(_s)}"
                            return (f"{_ico} {str(f.get('laboratorio') or '').upper()} · "
                                    f"{f.get('numero_factura_lab') or 'sin número'} · "
                                    f"{_dmy(f.get('fecha_factura'))} · {_est}")

                        # Se elige por posición y no por texto: dos facturas del
                        # mismo laboratorio, mismo día y mismo importe darían la
                        # misma etiqueta, y una de las dos sería inalcanzable.
                        _idx_fac = st.selectbox(
                            "¿Cuál factura?", range(len(_lista)), index=None,
                            format_func=lambda i: _etiqueta_fac(_lista[i]),
                            key="editar_fac_lab_sel",
                            placeholder="Elige la factura que quieres corregir")

                        if _idx_fac is not None:
                            _f = _lista[_idx_fac]
                            _fid = _f.get("id_factura_lab")
                            _ab_f = _abonado_por.get(_fid, 0)
                            _anulada = str(_f.get("estado")) == "ANULADA"
                            _n_abonos = len([p for p in _pagos_lab
                                             if p.get("id_factura_lab") == _fid])

                            # Las tres cifras que hay que tener delante al
                            # corregir un total: sin ellas no se sabe hasta
                            # dónde se puede bajar.
                            with st.container(border=True):
                                with st.container(key=f"cifras_corr_{_fid}"):
                                    mc1, mc2, mc3 = st.columns(3)
                                mc1.metric("Total de la factura",
                                           f"${format_currency_co(_f.get('total'))}")
                                mc2.metric("Ya abonado",
                                           f"${format_currency_co(_ab_f)}",
                                           help=f"{_n_abonos}{pl(_n_abonos, ' abono(s)')}")
                                mc3.metric("Falta por pagar",
                                           f"${format_currency_co(max(_saldo_de(_f), 0))}")
                                _dv = _dias_vencida(_f)
                                if _anulada:
                                    st.warning("Esta factura está **anulada**: no cuenta "
                                               "como deuda. Puedes reactivarla más abajo.")
                                elif _saldo_de(_f) > 0.5 and (_dv or -1) > 0:
                                    st.error(f"🔴 Vencida hace **{_dv}{pl(_dv, ' día(s)')}** "
                                             f"(vencía el {_dmy(_f.get('fecha_vencimiento'))}).")
                                if _ab_f > 0.5:
                                    st.caption(f"El total no puede quedar por debajo de los "
                                               f"${format_currency_co(_ab_f)} ya abonados.")

                            _lab_act = str(_f.get("laboratorio") or "").strip().upper()

                            with st.form(f"form_editar_fac_lab_{_fid}"):
                                ec1, ec2 = st.columns([3, 2])
                                _e_lab = ec1.selectbox(
                                    "Laboratorio", _opciones_lab,
                                    index=(_opciones_lab.index(_lab_act)
                                           if _lab_act in _opciones_lab else None),
                                    accept_new_options=True, key=f"ed_lab_{_fid}",
                                    placeholder="Elige el laboratorio")
                                _e_num = ec2.text_input(
                                    "N° de factura del laboratorio",
                                    value=_f.get("numero_factura_lab") or "",
                                    key=f"ed_num_{_fid}")

                                ee1, ee2, ee3 = st.columns([2, 2, 3])
                                _e_ff = ee1.date_input(
                                    "Fecha de la factura",
                                    value=_fecha_o_none(_f.get("fecha_factura")),
                                    key=f"ed_ffac_{_fid}", format="DD/MM/YYYY")
                                _e_fv = ee2.date_input(
                                    "Vence el",
                                    value=_fecha_o_none(_f.get("fecha_vencimiento")),
                                    key=f"ed_fven_{_fid}", format="DD/MM/YYYY")
                                _e_tot = ee3.text_input(
                                    "Total de la factura ($)",
                                    value=str(int(float(_f.get("total") or 0))),
                                    key=f"ed_total_{_fid}")
                                st.caption("Deja el vencimiento vacío si el "
                                           "laboratorio no dio plazo.")
                                _e_obs = st.text_input(
                                    "Observaciones (opcional)",
                                    value=_f.get("observaciones") or "",
                                    key=f"ed_obs_{_fid}")
                                _guardar_e = st.form_submit_button(
                                    "💾 Guardar cambios", type="primary",
                                    use_container_width=True)

                            if _guardar_e:
                                _lab_f = str(_e_lab or "").strip().upper()
                                _num_f = str(_e_num or "").strip().upper()
                                _tot_f = parse_money_co(_e_tot)
                                # El duplicado se busca contra las DEMÁS: sin
                                # excluirse a sí misma, guardar sin cambiar nada
                                # daría "ya existe".
                                _dup_e = [g for g in _facturas_lab
                                          if g.get("id_factura_lab") != _fid
                                          and str(g.get("estado") or "ACTIVA") != "ANULADA"
                                          and str(g.get("laboratorio") or "").strip().upper() == _lab_f
                                          and str(g.get("numero_factura_lab") or "").strip().upper() == _num_f
                                          and _num_f]
                                if not _lab_f:
                                    st.warning("⚠️ Falta el laboratorio.")
                                elif not _e_ff:
                                    st.warning("⚠️ La factura necesita una fecha. "
                                               "El vencimiento sí puede ir vacío.")
                                elif _tot_f <= 0:
                                    st.warning("⚠️ El total tiene que ser mayor que cero.")
                                elif _tot_f < _ab_f - 0.5:
                                    # Si el total baja de lo abonado, el saldo queda
                                    # negativo: la factura pasaría a decir que el
                                    # laboratorio te debe a ti.
                                    st.error(f"⚠️ El total no puede quedar por debajo de "
                                             f"lo ya abonado "
                                             f"(${format_currency_co(_ab_f)}). "
                                             f"Si el importe correcto es menor, primero "
                                             f"hay que revisar los abonos.")
                                elif _dup_e:
                                    st.error(f"⚠️ Ya hay otra factura `{_num_f}` de "
                                             f"{_lab_f}. Revisa el número.")
                                else:
                                    _upd_flab = {
                                        "laboratorio": _lab_f,
                                        "numero_factura_lab": _num_f or None,
                                        "fecha_factura": str(_e_ff),
                                        "fecha_vencimiento": str(_e_fv) if _e_fv else None,
                                        "total": _tot_f,
                                        "observaciones": _e_obs or None,
                                    }
                                    supabase.table("facturas_laboratorio").update({
                                        **_upd_flab, **sello_auditoria(),
                                    }).eq("id_factura_lab", _fid).execute()
                                    anotar_cambios("facturas_laboratorio", _fid, _f, _upd_flab)
                                    st.session_state.global_toast = (
                                        f"Factura de {_lab_f} actualizada.")
                                    st.session_state.trigger_clear_editar_fac_lab = _fid
                                    limpiar_cache_datos()
                                    st.rerun()

                            if _f.get("modificado_por"):
                                st.caption(f"✏️ Última corrección: {_f['modificado_por']} · "
                                           f"{hora_co(_f.get('modificado_fecha'), '%d/%m/%Y %H:%M')}")

                            # --- Lo que no se puede deshacer, al final y aparte ---
                            if _anulada:
                                if st.button("♻️ Reactivar esta factura",
                                             key=f"react_fac_lab_{_fid}",
                                             use_container_width=True):
                                    supabase.table("facturas_laboratorio").update({
                                        "estado": "ACTIVA", **sello_auditoria(),
                                    }).eq("id_factura_lab", _fid).execute()
                                    anotar_cambios("facturas_laboratorio", _fid, _f, {"estado": "ACTIVA"})
                                    st.session_state.global_toast = "Factura reactivada."
                                    st.session_state.trigger_clear_editar_fac_lab = _fid
                                    limpiar_cache_datos()
                                    st.rerun()
                            elif _ab_f > 0.5:
                                st.caption("🚫 Esta factura no se puede anular: ya tiene "
                                           "abonos, y ese dinero salió de la caja de "
                                           "verdad. Si el problema es el importe, "
                                           "corrige el total arriba.")
                            else:
                                with st.expander("🚫 Anular esta factura"):
                                    st.caption("Anular no borra nada: la factura deja de "
                                               "contar como deuda pero sigue en el "
                                               "historial, y se puede reactivar. Es para "
                                               "una factura que se registró por error o "
                                               "que el laboratorio dio de baja.")
                                    _ok_anular = st.checkbox(
                                        "Sí, esta factura no se debe pagar",
                                        key=f"conf_anular_fac_lab_{_fid}")
                                    if st.button("Anular", key=f"btn_anular_fac_lab_{_fid}",
                                                 disabled=not _ok_anular):
                                        supabase.table("facturas_laboratorio").update({
                                            "estado": "ANULADA", **sello_auditoria(),
                                        }).eq("id_factura_lab", _fid).execute()
                                        anotar_cambios("facturas_laboratorio", _fid, _f, {"estado": "ANULADA"})
                                        st.session_state.global_toast = "Factura anulada."
                                        st.session_state.trigger_clear_editar_fac_lab = _fid
                                        limpiar_cache_datos()
                                        st.rerun()

            # ===========================================================
            # CORREGIR O ANULAR UN ABONO
            # ===========================================================
            else:
                # Cada abono creó además un gasto: si se corrige uno y no
                # el otro, la analítica y el abono dejan de contar lo
                # mismo. Por eso los dos se mueven juntos, siempre.
                _fac_por_id = {f.get("id_factura_lab"): f for f in _facturas_lab}

                if not _pagos_todos:
                    st.info("Todavía no hay abonos registrados.")
                else:
                    _labs_con_pago = sorted({
                        str((_fac_por_id.get(p.get("id_factura_lab")) or {}).get("laboratorio") or "").upper()
                        for p in _pagos_todos
                        if (_fac_por_id.get(p.get("id_factura_lab")) or {}).get("laboratorio")})
                    ac1, ac2, ac3 = st.columns([2, 3, 2])
                    _lab_pag = ac1.selectbox(
                        "Laboratorio", ["Todos"] + _labs_con_pago, key="corr_pago_lab")
                    _orden_pag = ac2.selectbox(
                        "Ordenar por",
                        ["Más recientes primero", "Monto (de mayor a menor)",
                         "Más antiguos primero"],
                        key="corr_pago_orden")
                    with ac3:
                        st.write("")
                        _ver_anulados = st.checkbox("Ver anulados", value=True,
                                                    key="corr_pago_anulados")

                    def _lab_del_pago(p):
                        return str((_fac_por_id.get(p.get("id_factura_lab")) or {})
                                   .get("laboratorio") or "").upper()

                    _pagos_ord = [
                        p for p in _pagos_todos
                        if (_lab_pag == "Todos" or _lab_del_pago(p) == _lab_pag)
                        and (_ver_anulados
                             or str(p.get("estado") or "ACTIVO").upper() != "ANULADO")]

                    if _orden_pag.startswith("Monto"):
                        _pagos_ord.sort(key=lambda p: float(p.get("monto") or 0), reverse=True)
                    elif _orden_pag.startswith("Más antiguos"):
                        _pagos_ord.sort(key=lambda p: str(p.get("fecha_pago") or ""))
                    else:
                        _pagos_ord.sort(key=lambda p: str(p.get("fecha_pago") or ""),
                                        reverse=True)

                    st.caption(f"**{len(_pagos_ord)}**{pl(len(_pagos_ord), ' abono(s)')} con ese filtro — aquí se "
                               f"corrige el monto o la forma de pago de un abono ya "
                               f"hecho, o se anula si no debió existir. El gasto que "
                               f"nació con él se mueve igual.")

                    if not _pagos_ord:
                        st.info("Ningún abono cumple ese filtro.")
                    else:
                        def _etiqueta_pago(p):
                            _f = _fac_por_id.get(p.get("id_factura_lab")) or {}
                            _anu = str(p.get("estado") or "ACTIVO").upper() == "ANULADO"
                            return (("⚪ " if _anu else "💵 ")
                                    + f"{hora_co(p.get('fecha_pago'), '%d/%m/%Y')} · "
                                    f"{str(_f.get('laboratorio') or '?').upper()} · "
                                    f"{_f.get('numero_factura_lab') or 'sin número'} · "
                                    f"${format_currency_co(p.get('monto'))} · "
                                    f"{p.get('metodo_pago') or ''}"
                                    + ("  (ANULADO)" if _anu else ""))

                        _idx_pago = st.selectbox(
                            "¿Qué abono?", range(len(_pagos_ord)), index=None,
                            format_func=lambda i: _etiqueta_pago(_pagos_ord[i]),
                            key="pago_lab_corregir",
                            placeholder="Elige el abono que hay que arreglar")

                        if _idx_pago is not None:
                            _pg = _pagos_ord[_idx_pago]
                            _pg_id = _pg.get("id_pago")
                            _pg_anulado = str(_pg.get("estado") or "ACTIVO").upper() == "ANULADO"
                            _fac_pg = _fac_por_id.get(_pg.get("id_factura_lab")) or {}
                            _hay_estado_pago = columna_existe("pagos_laboratorio", "estado")

                            # La factura a la que pertenece, con sus cifras: sin
                            # esto no se sabe hasta cuánto se puede subir el abono.
                            with st.container(border=True):
                                st.markdown(
                                    f"**Factura {_fac_pg.get('numero_factura_lab') or 'sin número'}** "
                                    f"· {str(_fac_pg.get('laboratorio') or '?').upper()} "
                                    f"· {_dmy(_fac_pg.get('fecha_factura'))}")
                                with st.container(key=f"cifras_pago_{_idx_pago}"):
                                    pm1, pm2, pm3 = st.columns(3)
                                pm1.metric("Total de la factura",
                                           f"${format_currency_co(_fac_pg.get('total'))}")
                                pm2.metric("Abonado en total",
                                           f"${format_currency_co(_abonado_por.get(_pg.get('id_factura_lab'), 0))}")
                                pm3.metric("Este abono",
                                           f"${format_currency_co(_pg.get('monto'))}")
                                st.caption(
                                    f"Registrado por **{_pg.get('registrado_por') or '—'}** "
                                    f"el {hora_co(_pg.get('fecha_pago'), '%d/%m/%Y a las %H:%M')}"
                                    + (f" · gasto enlazado nº {_pg.get('id_gasto')}"
                                       if _pg.get("id_gasto") else
                                       " · sin gasto enlazado"))
                                if _pg_anulado:
                                    st.warning("Este abono está **anulado**: no cuenta para "
                                               "el saldo de la factura ni para los gastos.")
                                elif not _hay_estado_pago:
                                    st.caption("ℹ️ Para poder anular abonos falta añadir la "
                                               "columna `estado` en Supabase "
                                               "(`migraciones/fase12_correcciones_noviembre.sql`).")

                            _max_pg = float(_fac_pg.get("total") or 0)
                            pc1, pc2 = st.columns(2)
                            _nuevo_monto = pc1.number_input(
                                "Monto corregido ($)", min_value=0, step=1000,
                                value=int(float(_pg.get("monto") or 0)),
                                key=f"monto_corr_{_pg_id}", disabled=_pg_anulado)
                            _nuevo_metodo = pc2.selectbox(
                                "Forma de pago", METODOS_PAGO_GASTO,
                                index=(METODOS_PAGO_GASTO.index(_pg.get("metodo_pago"))
                                       if _pg.get("metodo_pago") in METODOS_PAGO_GASTO else 0),
                                key=f"metodo_corr_{_pg_id}", disabled=_pg_anulado)

                            # Lo ya abonado sin contar este, para no dejar la
                            # factura pagada de más al corregir.
                            _otros = sum(float(p.get("monto") or 0) for p in _pagos_lab
                                         if p.get("id_factura_lab") == _pg.get("id_factura_lab")
                                         and p.get("id_pago") != _pg_id)
                            if not _pg_anulado and (_otros + _nuevo_monto) > _max_pg + 0.5:
                                st.error(f"⚠️ Con ese monto la factura quedaría pagada de más: "
                                         f"su total es ${format_currency_co(_max_pg)} y entre "
                                         f"todos los abonos sumarían "
                                         f"${format_currency_co(_otros + _nuevo_monto)}.")
                                _monto_ok = False
                            else:
                                _monto_ok = True
                                if not _pg_anulado:
                                    st.caption(
                                        f"Con este monto la factura quedaría "
                                        f"{'saldada' if (_otros + _nuevo_monto) >= _max_pg - 0.5 else 'debiendo $' + format_currency_co(_max_pg - _otros - _nuevo_monto)}.")

                            def _mover_gasto_del_pago(pago, cambios):
                                """
                                El gasto que nació con el abono se mueve con él.

                                Devuelve "movido", "sin_gasto" o "fallo", que
                                son TRES cosas distintas. Antes devolvía solo
                                True/False y un fallo de guardado se enseñaba
                                como "no tenía gasto enlazado": el abono
                                quedaba corregido, el gasto con el importe
                                viejo, y la pantalla decía que todo estaba
                                bien. La caja dejaba de cuadrar sin que nadie
                                se enterara.
                                """
                                _gid = pago.get("id_gasto")
                                if not _gid or _gid == "ERROR":
                                    return "sin_gasto"
                                try:
                                    supabase.table("gastos_caja").update(
                                        {**cambios, **sello_auditoria()}
                                    ).eq("id_gasto", _gid).execute()
                                    return "movido"
                                except Exception as e:
                                    # El aviso va aquí y no solo en la barra
                                    # de arriba: la barra se desvanece a los
                                    # pocos segundos y esto es dinero que
                                    # deja de cuadrar. El panel de fallos se
                                    # queda hasta que alguien lo lee y lo
                                    # quita.
                                    reportar_fallo(
                                        f"ajustar el gasto de caja enlazado a este "
                                        f"abono (gasto {_gid}). El abono SÍ quedó "
                                        f"guardado y el gasto NO se pudo ajustar, "
                                        f"así que la caja no cuadra hasta que lo "
                                        f"corrijas a mano en Caja", e)
                                    return "fallo"

                            if st.button("💾 Guardar la corrección", type="primary",
                                         use_container_width=True, key=f"btn_corr_{_pg_id}",
                                         disabled=_pg_anulado or not _monto_ok):
                                if _nuevo_monto <= 0:
                                    st.error("⚠️ El monto tiene que ser mayor que cero. Si el "
                                             "abono no debió existir, anúlalo.")
                                else:
                                    supabase.table("pagos_laboratorio").update({
                                        "monto": int(_nuevo_monto),
                                        "metodo_pago": _nuevo_metodo,
                                        **(sello_auditoria()
                                           if columna_existe("pagos_laboratorio", "modificado_por")
                                           else {}),
                                    }).eq("id_pago", _pg_id).execute()
                                    anotar_cambios("pagos_laboratorio", _pg_id, _pg,
                                                   {"monto": int(_nuevo_monto),
                                                    "metodo_pago": _nuevo_metodo})
                                    _con_gasto = _mover_gasto_del_pago(_pg, {
                                        "monto": int(_nuevo_monto),
                                        "metodo_pago": _nuevo_metodo,
                                        "tipo_gasto": "DIARIO" if _nuevo_metodo == "EFECTIVO" else "MENSUAL",
                                    })
                                    st.session_state.global_toast = (
                                        f"Abono corregido a ${format_currency_co(_nuevo_monto)}."
                                        + {"movido": " El gasto se ajustó igual.",
                                           "sin_gasto": " Ojo: no tenía gasto enlazado que ajustar.",
                                           "fallo": " ⚠️ PERO el gasto enlazado NO se pudo ajustar: "
                                                    "sigue con el importe viejo y la caja no cuadra. "
                                                    "Corrígelo a mano en Caja."}[_con_gasto])
                                    limpiar_cache_datos()
                                    st.rerun()

                            # --- Lo que no se puede deshacer, al final y aparte.
                            # Mismo patrón que al anular una factura: plegado,
                            # con casilla de confirmación. Antes uno iba en un
                            # desplegable y el otro suelto en una columna.
                            if not _pg_anulado and _hay_estado_pago:
                                with st.expander("🚫 Anular este abono"):
                                    st.caption("Anular no borra nada: el abono deja de "
                                               "contar y la deuda con el laboratorio vuelve "
                                               "a subir. El gasto enlazado se anula con él, "
                                               "y se puede reactivar.")
                                    _ok_anular_p = st.checkbox(
                                        "Sí, este abono no debió existir",
                                        key=f"conf_anular_pago_{_pg_id}")
                                    if st.button("Anular el abono",
                                                 key=f"btn_anular_pago_{_pg_id}",
                                                 disabled=not _ok_anular_p):
                                        supabase.table("pagos_laboratorio").update({
                                            "estado": "ANULADO", **sello_auditoria(),
                                        }).eq("id_pago", _pg_id).execute()
                                        anotar_cambios("pagos_laboratorio", _pg_id, _pg, {"estado": "ANULADO"})
                                        _con_gasto = _mover_gasto_del_pago(_pg, {"estado": "ANULADO"})
                                        st.session_state.global_toast = (
                                            f"Abono de ${format_currency_co(_pg.get('monto'))} anulado. "
                                            f"La deuda con "
                                            f"{str(_fac_pg.get('laboratorio') or '').upper()} vuelve a subir."
                                            + {"movido": "",
                                               "sin_gasto": " Ojo: no tenía gasto enlazado que anular.",
                                               "fallo": " ⚠️ PERO el gasto enlazado NO se pudo anular: "
                                                        "sigue contando en la caja. Anúlalo a mano en "
                                                        "Caja."}[_con_gasto])
                                        limpiar_cache_datos()
                                        st.rerun()
                            elif _pg_anulado and _hay_estado_pago:
                                if st.button("♻️ Reactivar el abono", use_container_width=True,
                                             key=f"btn_react_pago_{_pg_id}"):
                                    supabase.table("pagos_laboratorio").update({
                                        "estado": "ACTIVO", **sello_auditoria(),
                                    }).eq("id_pago", _pg_id).execute()
                                    anotar_cambios("pagos_laboratorio", _pg_id, _pg, {"estado": "ACTIVO"})
                                    _react = _mover_gasto_del_pago(_pg, {"estado": "ACTIVO"})
                                    st.session_state.global_toast = (
                                        "Abono reactivado."
                                        + (" ⚠️ PERO el gasto enlazado NO se pudo reactivar: "
                                           "falta en la caja. Reactívalo a mano en Cuadre de "
                                           "Caja." if _react == "fallo" else ""))
                                    limpiar_cache_datos()
                                    st.rerun()

        # -------------------------------------------------------------
        # UN LABORATORIO, UN MES
        # -------------------------------------------------------------
        with tab_lab_mes:
            st.caption("Elige un laboratorio y un mes: primero, lo que te "
                       "cobró; debajo, los trabajos que le mandaste. "
                       "La factura cuenta por su fecha de emisión y el trabajo "
                       "por la fecha de la venta.")

            # El laboratorio se compara por su nombre canónico: en las
            # ventas el campo es texto libre de la migración y el mismo
            # laboratorio aparece escrito de varias formas (CERLENS y
            # CERLENTS son el mismo, y hay trabajos anotados como
            # "FALCON / J+N"). normalizar_lab() ya resuelve eso, y
            # además se acepta que el nombre aparezca en cualquier
            # parte del texto para que un trabajo mandado a dos
            # laboratorios salga en los dos.
            _ventas_con_lab = [
                v for v in leer("las ventas", _ventas_activas_cacheadas)
                if str(v.get("laboratorio") or "").strip()]

            def _es_de_lab(texto, canonico):
                """¿Este trabajo o esta factura son de ese laboratorio?

                Primero por el nombre canónico de normalizar_lab(), que
                es como lo lee el resto del módulo: así "CERLENS" cuenta
                como CERLENTS, igual que en el resto de la pantalla.

                Y si eso no basta, buscando el nombre dentro del texto
                por palabras completas, para que un trabajo anotado como
                "AUSTRALENS / QARZO" salga en los dos laboratorios y no
                solo en el primero. Las palabras completas evitan que
                este segundo intento invente parecidos donde no los hay.
                """
                texto = str(texto or "")
                if normalizar_lab(texto) == canonico:
                    return True
                limpio = re.sub(r"[^A-Z0-9]+", " ", texto.upper())
                return re.search(rf"\b{re.escape(canonico)}\b", limpio) is not None

            def _mes_de_factura(f):
                return str(f.get("fecha_factura") or "")[:7]

            def _mes_de_venta(v):
                return hora_co(v.get("fecha_venta"), "%Y-%m")

            # Las opciones salen de los dos lados, para que un
            # laboratorio al que se le mandó trabajo pero que todavía no
            # ha pasado factura también se pueda consultar.
            _labs_disponibles = {}
            for _f in _facturas_lab:
                _n = normalizar_lab(_f.get("laboratorio"))
                if _n:
                    _labs_disponibles[_n] = _labs_disponibles.get(_n, 0) + 1
            for _v in _ventas_con_lab:
                _n = normalizar_lab(_v.get("laboratorio"))
                if _n:
                    _labs_disponibles[_n] = _labs_disponibles.get(_n, 0) + 1

            if not _labs_disponibles:
                st.info("Todavía no hay nada registrado a nombre de un laboratorio.")
            else:
                # fecha_corta y nombre_mes viven en nucleo/formato.py: Pagos y
                # Analítica también los usan.
                _fecha_corta = fecha_corta
                _nombre_mes = nombre_mes

                cl1, cl2 = st.columns([2, 2])
                _lab_elegido = cl1.selectbox(
                    "Laboratorio:",
                    sorted(_labs_disponibles, key=lambda n: (-_labs_disponibles[n], n)),
                    key="lab_mes_sel")

                # Solo se ofrecen los meses en que ESE laboratorio tiene
                # algo: un desplegable con meses vacíos hace perder el
                # tiempo abriéndolos uno por uno.
                _meses = {_mes_de_factura(f) for f in _facturas_lab
                          if _es_de_lab(f.get("laboratorio"), _lab_elegido)
                          and _mes_de_factura(f)}
                _meses |= {_mes_de_venta(v) for v in _ventas_con_lab
                           if _es_de_lab(v.get("laboratorio"), _lab_elegido)
                           and _mes_de_venta(v)}
                _meses = sorted(_meses, reverse=True)

                if not _meses:
                    st.info(f"No hay nada registrado de **{_lab_elegido}**.")
                else:
                    _mes_elegido = cl2.selectbox(
                        "Mes:", _meses, format_func=_nombre_mes, key="lab_mes_mes")

                    _fac_mes = [f for f in _facturas_lab
                                if _es_de_lab(f.get("laboratorio"), _lab_elegido)
                                and _mes_de_factura(f) == _mes_elegido
                                and str(f.get("estado") or "") != "ANULADA"]
                    _trab_mes = [v for v in _ventas_con_lab
                                 if _es_de_lab(v.get("laboratorio"), _lab_elegido)
                                 and _mes_de_venta(v) == _mes_elegido]

                    _tot_fac = sum(float(f.get("total") or 0) for f in _fac_mes)
                    _tot_ab = sum(_abonado_por.get(f.get("id_factura_lab"), 0)
                                  for f in _fac_mes)
                    _tot_sal = sum(_saldo_de(f) for f in _fac_mes)

                    st.markdown(f"### {_lab_elegido} · {_nombre_mes(_mes_elegido)}")
                    # Una sección debajo de la otra, a todo el ancho: en dos
                    # columnas las tablas quedaban cortadas y había que
                    # desplazarlas de lado para ver el saldo o el estado.
                    st.markdown("#### 🧾 Lo que te cobró")
                    with st.container(key="cifras_lab_mes_fac"):
                        m1, m2, m3 = st.columns(3)
                    m1.metric("Facturado", f"${format_currency_co(_tot_fac)}")
                    m2.metric("Abonado", f"${format_currency_co(_tot_ab)}")
                    m3.metric("Queda debiendo", f"${format_currency_co(_tot_sal)}")
                    if not _fac_mes:
                        st.info("Este laboratorio no pasó facturas en este mes.")
                    else:
                        _fac_mes_ord = sorted(_fac_mes, key=lambda f: str(f.get("fecha_factura") or ""))
                        _df_fm = pd.DataFrame([{
                            "N° factura": f.get("numero_factura_lab") or "—",
                            "Fecha": _fecha_corta(f.get("fecha_factura")),
                            "Vence": _fecha_corta(f.get("fecha_vencimiento")),
                            "Total": float(f.get("total") or 0),
                            "Abonado": _abonado_por.get(f.get("id_factura_lab"), 0),
                            "Saldo": _saldo_de(f),
                            "Estado": ("PAGADA" if _saldo_de(f) <= 0.5 else "PENDIENTE"),
                        } for f in _fac_mes_ord])
                        st.dataframe(
                            _df_fm.style.format({c: (lambda x: f"${format_currency_co(x)}")
                                                 for c in ("Total", "Abonado", "Saldo")}),
                            use_container_width=True, hide_index=True)
                        st.caption(f"{len(_fac_mes)}{pl(len(_fac_mes), ' factura(s)')} de {_lab_elegido} "
                                   f"en {_nombre_mes(_mes_elegido).lower()}.")

                    st.markdown("#### 🔬 Los trabajos que le mandaste")
                    _tot_trab = sum(float(v.get("total") or 0) for v in _trab_mes)
                    _entregados = sum(1 for v in _trab_mes
                                      if str(v.get("estado_lab") or "") == ESTADO_LAB_ENTREGADO)
                    with st.container(key="cifras_lab_mes_trab"):
                        t1, t2, t3 = st.columns(3)
                    t1.metric("Trabajos", f"{len(_trab_mes)}")
                    t2.metric("Entregados", f"{_entregados}")
                    t3.metric("Vendidos por", f"${format_currency_co(_tot_trab)}")
                    if not _trab_mes:
                        st.info("No se le mandó ningún trabajo este mes.")
                    else:
                        _trab_mes_ord = sorted(_trab_mes, key=lambda v: str(v.get("fecha_venta") or ""))
                        _df_tm = pd.DataFrame([{
                            "Factura": formatear_numero_factura_display(v.get("numero_factura")),
                            "Fecha": hora_co(v.get("fecha_venta"), "%d/%m/%Y"),
                            "Paciente": str(v.get("titular_nombre") or "—")[:28],
                            "Trabajo": str(v.get("descripcion") or "—")[:32],
                            "Estado": v.get("estado_lab") or "Pendiente de enviar",
                        } for v in _trab_mes_ord])
                        st.dataframe(_df_tm, use_container_width=True, hide_index=True)
                        st.caption(f"{len(_trab_mes)}{pl(len(_trab_mes), ' trabajo(s)')} con **{_lab_elegido}** "
                                   f"anotado como laboratorio.")

                    # Las dos cifras NO son comparables y conviene decirlo:
                    # el laboratorio factura el lente, y la venta incluye
                    # además la montura y el margen de la óptica. Quien
                    # las vea una al lado de la otra va a restarlas.
                    if _fac_mes and _trab_mes:
                        st.caption(
                            "⚠️ Las dos columnas **no se restan entre sí**: el laboratorio "
                            "te cobra el lente, y lo que vendiste incluye además la montura "
                            "y tu margen. Sirven para contrastar volúmenes y fechas, no para "
                            "sacar una diferencia."
                        )

        with tab_lab_hist:
            if not _facturas_lab:
                st.info("Todavía no hay facturas de laboratorio registradas.")
            else:
                # El historial se leía entero, con todos los laboratorios
                # mezclados y en el orden en que estaban guardadas las
                # facturas. Para revisar la cuenta de UN laboratorio había
                # que ir buscando sus filas a ojo.
                #
                # Ahora se elige el laboratorio y la lista sale de la
                # factura con el abono más reciente a la del más antiguo,
                # que es el orden en el que se revisa una cuenta: lo último
                # que se movió, primero.
                _labs_hist = sorted({str(f.get("laboratorio") or "").upper()
                                     for f in _facturas_lab if f.get("laboratorio")})
                hc1, hc2 = st.columns([3, 2], vertical_alignment="bottom")
                _lab_hist = hc1.selectbox("Laboratorio", ["Todos"] + _labs_hist,
                                          key="hist_lab_filtro")
                with hc2:
                    _solo_pend = st.toggle("Solo las que tienen saldo", value=False,
                                           key="hist_lab_solo_pend")

                def _ultimo_abono_de(fid):
                    """La fecha del abono más reciente de esa factura, o None."""
                    _fechas = [str(p.get("fecha_pago") or "")
                               for p in _pagos_lab
                               if p.get("id_factura_lab") == fid and p.get("fecha_pago")]
                    return max(_fechas) if _fechas else None

                filas_h = []
                for f in _facturas_lab:
                    _s = _saldo_de(f)
                    if _solo_pend and _s <= 0.5:
                        continue
                    if (_lab_hist != "Todos"
                            and str(f.get("laboratorio") or "").upper() != _lab_hist):
                        continue
                    _ult = _ultimo_abono_de(f.get("id_factura_lab"))
                    filas_h.append({
                        "_orden": _ult or "",
                        "_iso": str(f.get("fecha_factura") or "")[:10],
                        "Laboratorio": str(f.get("laboratorio") or "").upper(),
                        "N° factura": f.get("numero_factura_lab") or "—",
                        "Fecha": fecha_corta(f.get("fecha_factura")),
                        "Último abono": (fecha_corta(_ult) if _ult else "sin abonos"),
                        "Total": float(f.get("total") or 0),
                        "Abonado": _abonado_por.get(f.get("id_factura_lab"), 0),
                        "Saldo": _s,
                        "Estado": ("ANULADA" if str(f.get("estado")) == "ANULADA"
                                   else "PAGADA" if _s <= 0.5 else "PENDIENTE"),
                    })
                # Primero las que tienen abono, de la más reciente a la más
                # antigua. Las que nunca han recibido uno van al final, por
                # fecha de factura: no tienen con qué ordenarse arriba.
                filas_h.sort(key=lambda r: (r["_orden"] != "", r["_orden"] or r["_iso"]),
                             reverse=True)
                for _r in filas_h:
                    _r.pop("_orden", None)
                    _r.pop("_iso", None)
                if not filas_h:
                    st.success("✅ No hay facturas con saldo.")
                else:
                    df_h = pd.DataFrame(filas_h)
                    st.dataframe(
                        df_h.style.format({c: (lambda x: f"${format_currency_co(x)}")
                                           for c in ("Total", "Abonado", "Saldo")}),
                        use_container_width=True, hide_index=True)
                    st.caption(f"{len(df_h)}{pl(len(df_h), ' factura(s)')} · "
                               f"total ${format_currency_co(df_h['Total'].sum())} · "
                               f"abonado ${format_currency_co(df_h['Abonado'].sum())} · "
                               f"pendiente ${format_currency_co(df_h['Saldo'].sum())}")

                _fac_por_id = {f.get("id_factura_lab"): f for f in _facturas_lab}
                # Los pagos siguen el mismo filtro: si se está mirando un
                # laboratorio, enseñar los abonos de todos los demás
                # debajo no tiene sentido.
                _pagos_hist = [
                    p for p in _pagos_lab
                    if _lab_hist == "Todos"
                    or str((_fac_por_id.get(p.get("id_factura_lab")) or {})
                           .get("laboratorio") or "").upper() == _lab_hist]
                if _pagos_hist:
                    _rotulo = ((f"Ver los {len(_pagos_hist)} pagos registrados"
                                if len(_pagos_hist) != 1 else "Ver el pago registrado")
                               + ("" if _lab_hist == "Todos" else f" de {_lab_hist}"))
                    with st.expander(_rotulo):
                        _pagos_hist = sorted(_pagos_hist, reverse=True,
                                             key=lambda p: str(p.get("fecha_pago") or ""))
                        df_p = pd.DataFrame([{
                            "Fecha": fecha_corta(p.get("fecha_pago")),
                            "Laboratorio": str(_fac_por_id.get(
                                p.get("id_factura_lab"), {}).get("laboratorio") or "—").upper(),
                            "N° factura": _fac_por_id.get(
                                p.get("id_factura_lab"), {}).get("numero_factura_lab") or "—",
                            "Monto": float(p.get("monto") or 0),
                            "Método": p.get("metodo_pago") or "—",
                            "Registró": p.get("registrado_por") or "—",
                        } for p in _pagos_hist])
                        st.dataframe(
                            df_p.style.format({"Monto": lambda x: f"${format_currency_co(x)}"}),
                            use_container_width=True, hide_index=True)

# ------------------------------------------
# MÓDULO 6: CRM Y FIDELIZACIÓN (DD/MM/YYYY)
# ------------------------------------------
elif modulo == "📅 CRM y Fidelización":
    styled_header("CRM y Retención de Pacientes", "📅")
    
    hoy = now_co()
    if hoy.day == 1:
        st.success(f"🔔 **¡Hoy inicia un nuevo mes!** Es el momento perfecto para revisar la lista de cumpleaños y enviar recordatorios de control anual a tus pacientes.")
    
    # Las plantillas de WhatsApp se editan en ⚙️ Configuración; aquí se usan.
    try:
        _hay_nombres_rev = bool(consulta(
            "revision_nombres_duplicados", (("eq", "decision", "por_decidir"),),
            columnas="documento"))
    except Exception:
        # Si no se puede saber, se enseña: dentro dirá qué falló.
        _hay_nombres_rev = True
    # Quien está resolviendo el último caso tiene que ver el «no queda
    # ninguno»: si ya salió en esta sesión, sigue saliendo hasta recargar.
    if _hay_nombres_rev:
        st.session_state.crm_nombres_visto = True
    _hay_nombres_rev = _hay_nombres_rev or st.session_state.get("crm_nombres_visto", False)

    # La misma persona con dos documentos (ver «👥 Fichas repetidas»). Los
    # grupos que alguien ya marcó como personas distintas no vuelven.
    try:
        _cfg_fd = consulta("configuracion", (("eq", "clave", "fichas_distintas"),),
                           columnas="clave,valor")
        _fichas_distintas = (set(json.loads(_cfg_fd[0]["valor"]))
                             if _cfg_fd and _cfg_fd[0].get("valor") else set())
    except Exception:
        _fichas_distintas = set()
    try:
        _grupos_rep = grupos_de_fichas_repetidas(pacientes_para_listas(), _fichas_distintas)
    except Exception as _e_gr:
        _grupos_rep = []
        reportar_fallo("buscar fichas repetidas", _e_gr, aviso=False)
    if _grupos_rep:
        st.session_state.crm_fichas_visto = True
    _hay_fichas_rep = bool(_grupos_rep) or st.session_state.get("crm_fichas_visto", False)

    _nombres_tabs_crm = ["🔄 Control Anual", "🎂 Cumpleaños", "💰 Por cobrar", "📞 Directorio"]
    if _hay_nombres_rev:
        _nombres_tabs_crm.append("🔍 Nombres por revisar")
    if _hay_fichas_rep:
        _nombres_tabs_crm.append("👥 Fichas repetidas")
    _tabs_crm = st.tabs(_nombres_tabs_crm)
    tab_anual, tab_cumple, tab_cobrar, tab_directorio = _tabs_crm[:4]
    tab_nombres = (_tabs_crm[_nombres_tabs_crm.index("🔍 Nombres por revisar")]
                   if _hay_nombres_rev else None)
    tab_fichas_rep = (_tabs_crm[_nombres_tabs_crm.index("👥 Fichas repetidas")]
                      if _hay_fichas_rep else None)

    # «Ya le escribí». El botón de WhatsApp abre WhatsApp y la app no se
    # entera de nada: dos personas podían escribirle al mismo paciente, y
    # no había forma de saber si el control anual traía a alguien. Cada
    # marca deja una fila en contactos_crm (fase 29). Sin la tabla, el
    # botón no sale y el CRM funciona como antes.
    _hay_contactos = tabla_existe("contactos_crm")
    _contactos = []
    if _hay_contactos:
        try:
            # A la hora en punto, para que la clave de la caché no cambie
            # en cada clic; todas=True en vez del tope de 5.000.
            _contactos = consulta(
                "contactos_crm",
                (("gte", "cuando", (hoy - timedelta(days=400)).replace(
                    minute=0, second=0, microsecond=0).isoformat()),),
                orden=("cuando", True), todas=True)
        except Exception as _e_ct:
            reportar_fallo("leer a quién se le escribió desde el CRM", _e_ct, aviso=False)
    _ult_control = ultimo_contacto(_contactos, MOTIVO_CONTROL)
    _ult_cumple = ultimo_contacto(_contactos, MOTIVO_CUMPLE)

    def _marcar_escrito(doc, motivo, nombre):
        """on_click: anota el mensaje. Va en callback para que el rerun ya
        pinte la tarjeta marcada."""
        try:
            supabase.table("contactos_crm").insert({
                "paciente_documento": str(doc), "motivo": motivo,
                "cuando": now_co().isoformat(),
                "quien": st.session_state.get("user_info", {}).get("nombre", "Desconocido"),
            }).execute()
        except Exception as _e_m:
            reportar_fallo(f"anotar que se le escribió a {nombre}", _e_m)
        else:
            st.session_state.global_toast = f"Anotado: ya se le escribió a {nombre}."

    def _quien_escribio(fila):
        return (f"✅ Le escribió {str(fila.get('quien') or 'alguien').split()[0]} "
                f"el {dia_co(fila.get('cuando')):%d/%m}")
    
    if "tpl_anual" not in st.session_state or "tpl_cobro" not in st.session_state:
        try:
            tpl_db = supabase.table("configuracion").select("clave,valor").in_("clave", ["tpl_anual","tpl_cumple","tpl_cobro"]).execute().data or []
            tpl_map = {r["clave"]: r["valor"] for r in tpl_db}
        except Exception:
            tpl_map = {}
        st.session_state.tpl_anual = tpl_map.get("tpl_anual", "¡Hola [NOMBRE]! Te saludamos de Boomerang Visión 👓. Ha pasado un año desde tu último examen visual y queremos invitarte a tu control anual para cuidar de tu salud visual. ¿Te gustaría agendar una cita?")
        st.session_state.tpl_cumple = tpl_map.get("tpl_cumple", "¡Feliz cumpleaños, [NOMBRE]! 🥳 Te deseamos un día maravilloso de parte de todo el equipo de Boomerang Visión. Queremos regalarte un descuento especial del 20% en tu próximo par de lentes o montura en este mes. ¡Te esperamos!")
        st.session_state.tpl_cobro = tpl_map.get("tpl_cobro", "¡Hola [NOMBRE]! Te saludamos de Boomerang Visión 👓. Te recordamos que tu factura N° [FACTURA] tiene un saldo pendiente de [SALDO]. Puedes pasar por la óptica cuando quieras. ¡Muchas gracias!")

    with tab_anual:
        with st.spinner("Cargando historial de pacientes..."):
            historias_todas = leer("las historias", _indice_historias_cacheado)
            # Se trae UNA sola vez, como índice, en vez de consultar pacientes
            # individualmente por cada historia (evita el patrón N+1: con
            # miles de historias migradas, eso podía disparar cientos de
            # consultas innecesarias y, además, siempre fallaba mientras
            # pacientes esté vacía).
            pacientes_idx = {p["documento"]: p for p in leer("los pacientes", pacientes_para_listas)}

        # Última visita por documento (una historia puede repetirse por paciente)
        ultima_visita = {}
        for h in historias_todas:
            doc = h.get("paciente_documento")
            if not doc:
                continue
            f_str = h.get("fecha")
            if not f_str:
                continue
            try:
                f_dt = datetime.fromisoformat(f_str.replace("Z", "+00:00")).date() if "T" in f_str else datetime.strptime(f_str[:10], "%Y-%m-%d").date()
            except Exception:
                continue
            actual = ultima_visita.get(doc)
            if not actual or f_dt > actual["fecha"]:
                ultima_visita[doc] = {
                    "fecha": f_dt,
                    "nombre_legado": h.get("nombre_legado"),
                    "celular_legado": h.get("celular_legado"),
                }

        # TODOS los que ya pasaron el año, no solo los de 330 a 400 días.
        # Con el tope de 400 días, quien llevaba más tiempo sin volver no
        # salía en ninguna lista -- justo el que más falta hace contactar.
        # Son 27 personas en el tramo de siempre contra 2.315 fuera de él,
        # así que no caben en una sola lista: se eligen por tramo.
        candidatos_control = []
        for doc, info in ultima_visita.items():
            dias_sin_venir = (hoy.date() - info["fecha"]).days
            if dias_sin_venir < TRAMOS_CONTROL[0][1]:
                continue
            p_activo = pacientes_idx.get(doc)
            # Se prioriza el dato del paciente activo (más probable que esté
            # actualizado); si no existe, se usa el nombre/celular legado
            # de la propia historia migrada.
            nombre = (p_activo or {}).get("nombre_completo") or info.get("nombre_legado") or ""
            celular = (p_activo or {}).get("celular") or info.get("celular_legado") or ""
            if not nombre:
                continue
            candidatos_control.append({
                "Documento": doc, "Nombre": nombre, "Celular": celular,
                "Dias": dias_sin_venir,
                "Ultima_Consulta": info["fecha"].strftime("%d/%m/%Y"),
                # 537 pacientes tienen como fecha más reciente la del
                # volcado del cuaderno: eso no es una visita, es "no se
                # sabe". Enseñarla como última visita sería mentir.
                "FechaDesconocida": info["fecha"].isoformat() == FECHA_DEL_VOLCADO,
                "Activo": p_activo is not None,
            })
        # Primero el que MENOS lleva sin venir: es el más fácil de
        # recuperar. Antes se ordenaba por el texto "dd/mm/aaaa", o sea
        # por el día del mes, que no es ningún orden.
        candidatos_control.sort(key=lambda x: x["Dias"])

        etiquetas_tramo = [
            f"{etiqueta}  ·  {sum(1 for c in candidatos_control if tramo_contiene(c['Dias'], desde, hasta))}"
            for etiqueta, desde, hasta in TRAMOS_CONTROL
        ]
        tramo_elegido = st.selectbox("¿A quién quieres contactar?",
                                     etiquetas_tramo, index=0,
                                     key="crm_tramo_control")
        _etq, desde_sel, hasta_sel = TRAMOS_CONTROL[etiquetas_tramo.index(tramo_elegido)]
        pacientes_para_llamar = [c for c in candidatos_control
                                 if tramo_contiene(c["Dias"], desde_sel, hasta_sel)]
        if _hay_contactos:
            _desde_res = hoy.date() - timedelta(days=90)
            _escritos, _volvieron = resultado_control(
                _contactos, {d: i["fecha"] for d, i in ultima_visita.items()}, _desde_res)
            if _escritos:
                st.caption(f"📊 En los últimos 3 meses se le escribió a **{_escritos}** "
                           f"{pl(_escritos, 'paciente(s)')} por su control; **{_volvieron}** "
                           f"{'ya volvió' if _volvieron == 1 else 'ya volvieron'} a consulta.")
            _esconder = st.checkbox(
                "Esconder a los que ya se les escribió este mes", value=True,
                key="crm_esconder_escritos",
                help="Un mes después, si no han vuelto, aparecen otra vez.")
            if _esconder:
                pacientes_para_llamar = [
                    c for c in pacientes_para_llamar
                    if not ya_escrito(_ult_control.get(str(c["Documento"])), MOTIVO_CONTROL, hoy.date())]

        compras_por_doc = {}
        if pacientes_para_llamar:
            st.info(f"Se encontraron **{len(pacientes_para_llamar)}** pacientes para control anual.")

            POR_PAGINA_ANUAL = 10
            total_anual = len(pacientes_para_llamar)
            total_pags_anual = max(1, (total_anual + POR_PAGINA_ANUAL - 1) // POR_PAGINA_ANUAL)
            if "anual_pagina" not in st.session_state: st.session_state.anual_pagina = 1
            pag_anual = min(st.session_state.anual_pagina, total_pags_anual)
            inicio_anual = (pag_anual - 1) * POR_PAGINA_ANUAL
            pagina_anual_actual = pacientes_para_llamar[inicio_anual:inicio_anual + POR_PAGINA_ANUAL]

            # Las compras de los pacientes de ESTA página, en una consulta.
            # Antes se pedían las de todo el tramo: más de 2.000 cédulas en
            # una sola dirección de consulta para enseñar diez tarjetas.
            try:
                for v in consulta(
                        "ventas_facturacion",
                        (("in", "paciente_documento", tuple(p["Documento"] for p in pagina_anual_actual)),
                         ("neq", "estado", "ANULADA")),
                        columnas="paciente_documento,total", todas=True):
                    doc_v = v.get("paciente_documento")
                    if not doc_v:
                        continue
                    reg = compras_por_doc.setdefault(doc_v, {"cantidad": 0, "total": 0})
                    reg["cantidad"] += 1
                    reg["total"] += v.get("total", 0) or 0
            except Exception as _e_cp:
                reportar_fallo("leer las compras de los pacientes del control anual", _e_cp)

            st.caption(f"Página **{pag_anual}** de **{total_pags_anual}**")

            for item in pagina_anual_actual:
                nombre_corto = item['Nombre'].split()[0]
                # [TIEMPO] es opcional en la plantilla: sirve para no
                # decirle "ha pasado un año" a quien lleva seis sin
                # aparecer. Si la fecha es la del volcado no se sabe
                # cuánto hace, y se dice de forma vaga a propósito.
                cuanto_hace = ("bastante tiempo" if item["FechaDesconocida"]
                               else hace_cuanto(item["Dias"]).replace("hace ", ""))
                msg_final = (st.session_state.tpl_anual
                             .replace("[NOMBRE]", nombre_corto)
                             .replace("[TIEMPO]", cuanto_hace))
                compras = compras_por_doc.get(item["Documento"])
                with st.container(border=True):
                    c1, c2, c3 = st.columns([3, 2, 2])
                    etiqueta_legado = "" if item["Activo"] else "  ·  📜 solo en histórico"
                    if item["FechaDesconocida"]:
                        cuando = ("Última visita: **no se sabe** -- la fecha que "
                                  "trae es la del volcado del cuaderno")
                    else:
                        cuando = (f"Última visita: {item['Ultima_Consulta']} "
                                  f"({hace_cuanto(item['Dias'])})")
                    c1.markdown(f"**👤 {str(item['Nombre']).upper()}**{etiqueta_legado}\n\nCédula: {item['Documento']} | {cuando}")
                    if compras:
                        c1.caption(f"🛍️ {compras['cantidad']}{pl(compras['cantidad'], ' compra(s)')} -- ${format_currency_co(compras['total'])} en total")
                    else:
                        c1.caption("🛍️ Sin registro de compras en el sistema")
                    c2.markdown(f"📱 Cel: `{item['Celular'] or '—'}`")
                    if normalizar_texto_busqueda(item['Celular']) and item['Celular']:
                        c3.link_button("💬 Enviar WhatsApp", get_whatsapp_link(item['Celular'], msg_final), use_container_width=True)
                        _fila_ct = _ult_control.get(str(item["Documento"]))
                        if _hay_contactos:
                            if ya_escrito(_fila_ct, MOTIVO_CONTROL, hoy.date()):
                                c3.caption(_quien_escribio(_fila_ct))
                            else:
                                if _fila_ct:
                                    c3.caption(f"Se le escribió el {dia_co(_fila_ct.get('cuando')):%d/%m/%Y}")
                                c3.button("✅ Ya le escribí", use_container_width=True,
                                          key=f"escrito_anual_{item['Documento']}",
                                          on_click=_marcar_escrito,
                                          args=(item["Documento"], MOTIVO_CONTROL, nombre_corto))
                    else:
                        c3.button("💬 Enviar WhatsApp", disabled=True, use_container_width=True,
                                  key=f"wa_off_anual_{item['Documento']}", help="Sin celular registrado")

            if total_pags_anual > 1:
                nva1, nva2, nva3, nva4, nva5 = st.columns([1, 1, 2, 1, 1])
                if nva1.button("⏮ Primera", key="anual_first", disabled=(pag_anual == 1)):
                    st.session_state.anual_pagina = 1; st.rerun()
                if nva2.button("◀ Anterior", key="anual_prev", disabled=(pag_anual == 1)):
                    st.session_state.anual_pagina = pag_anual - 1; st.rerun()
                nva3.markdown(f"<div style='text-align:center; padding-top:8px;'>{pag_anual} / {total_pags_anual}</div>", unsafe_allow_html=True)
                if nva4.button("Siguiente ▶", key="anual_next", disabled=(pag_anual == total_pags_anual)):
                    st.session_state.anual_pagina = pag_anual + 1; st.rerun()
                if nva5.button("Última ⏭", key="anual_last", disabled=(pag_anual == total_pags_anual)):
                    st.session_state.anual_pagina = total_pags_anual; st.rerun()
        elif candidatos_control:
            st.info("No hay pacientes en este tramo. Prueba con otro.")
        else:
            st.info("No hay pacientes cumpliendo un año de su última consulta.")

    with tab_cumple:
        todos_pacientes = pacientes_para_listas()
        _cumples = cumpleanos_del_mes(todos_pacientes, hoy.date())
        if not _cumples:
            st.info("No hay pacientes registrados con fecha de nacimiento en el mes actual.")
        else:
            _de_hoy = sum(1 for c in _cumples if c["dias"] == 0)
            st.info(f"Este mes cumplen años **{len(_cumples)}** {pl(len(_cumples), 'paciente(s)')}"
                    + (f", **{_de_hoy}** hoy 🎉" if _de_hoy else "")
                    + ". Primero el de hoy, luego los que vienen y al final los que ya pasaron.")
            # Antes se dibujaban todos a la vez, en cada clic de cualquier
            # pestaña del CRM. Con la fecha de nacimiento en cada ficha
            # serían unos 240 al mes.
            POR_PAGINA_CUMPLE = 10
            _pags_c = max(1, (len(_cumples) + POR_PAGINA_CUMPLE - 1) // POR_PAGINA_CUMPLE)
            _pag_c = min(max(1, st.session_state.get("cumple_pagina", 1)), _pags_c)
            for c in _cumples[(_pag_c - 1) * POR_PAGINA_CUMPLE:_pag_c * POR_PAGINA_CUMPLE]:
                nombre_corto = (c["nombre"].split() or ["cliente"])[0]
                msg_cumple = st.session_state.tpl_cumple.replace("[NOMBRE]", nombre_corto)
                with st.container(border=True):
                    c1, c2, c3 = st.columns([3, 2, 2])
                    c1.markdown(f"🎂 **{c['nombre']}** · cumple {c['cumple']} años")
                    c1.caption(f"{cuando_cumple(c['dias'])} ({c['nacimiento']:%d/%m}) · "
                               f"Cédula: {c['documento']}")
                    c2.markdown(f"📱 Cel: `{c['celular'] or '—'}`")
                    if c["celular"]:
                        c3.link_button("🎁 Enviar Felicitación",
                                       get_whatsapp_link(c["celular"], msg_cumple),
                                       use_container_width=True)
                    else:
                        c3.button("🎁 Enviar Felicitación", disabled=True, use_container_width=True,
                                  key=f"wa_off_cumple_{c['documento']}", help="Sin celular registrado")
                    if _hay_contactos and c["celular"]:
                        _fila_cu = _ult_cumple.get(str(c["documento"]))
                        if ya_escrito(_fila_cu, MOTIVO_CUMPLE, hoy.date()):
                            c3.caption(_quien_escribio(_fila_cu))
                        else:
                            c3.button("✅ Ya le escribí", use_container_width=True,
                                      key=f"escrito_cumple_{c['documento']}",
                                      on_click=_marcar_escrito,
                                      args=(c["documento"], MOTIVO_CUMPLE, nombre_corto))
            if _pags_c > 1:
                pcu1, pcu2, pcu3 = st.columns([1, 2, 1])
                if pcu1.button("← Anteriores", key="cumple_ant", disabled=_pag_c == 1,
                               use_container_width=True):
                    st.session_state.cumple_pagina = _pag_c - 1
                    st.rerun()
                pcu2.caption(f"Página **{_pag_c}** de **{_pags_c}**")
                if pcu3.button("Siguientes →", key="cumple_sig", disabled=_pag_c == _pags_c,
                               use_container_width=True):
                    st.session_state.cumple_pagina = _pag_c + 1
                    st.rerun()

    # ---------------------------------------------------------------
    # 💰 Por cobrar
    # ---------------------------------------------------------------
    # La cartera solo se veía en Analítica, como una cifra. En diciembre
    # de 2026 había 3 gafas YA ENTREGADAS debiendo $1.520.000 (de 32 a 106
    # días) y 5 trabajos sin enviar esperando abono, y desde el mostrador
    # no había una lista de a quién escribirle.
    with tab_cobrar:
        try:
            # Sin las del cuaderno viejo desde la base: por_cobrar() las
            # descarta igual, y eran ~2.000 de ~2.020 filas traídas.
            _con_saldo = consulta(
                "ventas_facturacion", (("gte", "saldo", 1), ("neq", "estado", "ANULADA"),
                                       ("neq", "origen", "LEGADO")),
                columnas=("numero_factura,paciente_documento,titular_nombre,titular_tel,"
                          "saldo,total,fecha_venta,estado_lab,estado,origen"),
                todas=True)
        except Exception as _e_pc:
            _con_saldo = []
            reportar_fallo("leer las facturas con saldo pendiente", _e_pc)
        _cobros = por_cobrar(_con_saldo, hoy.date())
        if not _cobros:
            st.success("✅ No hay facturas con saldo pendiente.")
        else:
            _ult_cobro = ultimo_contacto(_contactos, MOTIVO_COBRO)
            _entregadas_c = [c for c in _cobros if c["paso"] == "Entregado"]
            with st.container(key="cifras_cobro"):
                kc1, kc2, kc3 = st.columns(3)
            kc1.metric("💰 Por cobrar", f"${format_currency_co(sum(c['saldo'] for c in _cobros))}")
            kc2.metric("🧾 Facturas con saldo", len(_cobros))
            kc3.metric("👓 De gafas ya entregadas",
                       f"${format_currency_co(sum(c['saldo'] for c in _entregadas_c))}",
                       help="Lo que deben quienes ya se llevaron sus gafas: es lo que "
                            "más cuesta recuperar.")
            st.caption("Primero lo que más urge: gafas ya entregadas, luego las que "
                       "esperan en la óptica, y dentro de cada grupo la deuda más vieja. "
                       "El pago se registra en 🛍️ Óptica y Facturación › 🔍 Buscar "
                       "Factura › 💵 Recaudar Saldo. Solo facturas hechas en la app: las "
                       "del cuaderno viejo no traen sus pagos.")
            for c in _cobros:
                _num_c = formatear_numero_factura_display(c["numero_factura"])
                _cel_c = c["celular"] or (pacientes_idx.get(c["documento"]) or {}).get("celular") or ""
                _nom_c = c["nombre"] or (pacientes_idx.get(c["documento"]) or {}).get("nombre_completo") or ""
                _corto_c = (_nom_c.split() or ["cliente"])[0]
                _msg_c = (st.session_state.tpl_cobro
                          .replace("[NOMBRE]", _corto_c)
                          .replace("[FACTURA]", _num_c)
                          .replace("[SALDO]", f"${format_currency_co(c['saldo'])}"))
                with st.container(border=True):
                    pc1, pc2, pc3 = st.columns([3, 2, 2])
                    pc1.markdown(f"**🧾 Fac N° {_num_c} · {_nom_c.upper() or '—'}**")
                    _hace_c = ("" if c["dias"] is None else
                               f" · facturada hace {c['dias']} {'día' if c['dias'] == 1 else 'días'}")
                    pc1.caption(f"{c['paso_texto']}{_hace_c}")
                    pc2.markdown(f"Debe **${format_currency_co(c['saldo'])}**")
                    pc2.caption(f"de ${format_currency_co(c['total'])} · 📱 {_cel_c or '—'}")
                    if _cel_c:
                        pc3.link_button("💬 Recordarle por WhatsApp",
                                        get_whatsapp_link(_cel_c, _msg_c),
                                        use_container_width=True)
                        if _hay_contactos and c["documento"]:
                            _fila_c = _ult_cobro.get(c["documento"])
                            if ya_escrito(_fila_c, MOTIVO_COBRO, hoy.date()):
                                pc3.caption(_quien_escribio(_fila_c))
                            else:
                                if _fila_c:
                                    pc3.caption(f"Se le escribió el {dia_co(_fila_c.get('cuando')):%d/%m/%Y}")
                                pc3.button("✅ Ya le escribí", use_container_width=True,
                                           key=f"escrito_cobro_{c['numero_factura']}",
                                           on_click=_marcar_escrito,
                                           args=(c["documento"], MOTIVO_COBRO, _corto_c))
                    else:
                        pc3.button("💬 Recordarle por WhatsApp", disabled=True,
                                   use_container_width=True,
                                   key=f"wa_off_cobro_{c['numero_factura']}",
                                   help="Sin celular registrado")

    with tab_directorio:
        # La ficha entera (Habeas Data, dirección, ocupación...): con solo
        # cuatro columnas el directorio decía «No» al Habeas Data de todos
        # y la ficha se abría sin dirección ni ocupación.
        _hay_f33_dir = columna_existe("pacientes", "sexo")
        _hay_muni_dir = columna_existe("pacientes", "cod_municipio_residencia")
        todos_pacientes = pacientes_para_listas()
        # Se detectan pacientes con documento inválido (el mismo tipo de
        # error que se encontró: un nombre tecleado por accidente en el
        # campo Documento) para poder corregirlos aquí mismo, sin depender
        # de que tengan una factura reciente para usar "Editar Reciente".
        pacientes_doc_invalido = [p for p in todos_pacientes if not documento_parece_valido(p.get("documento"))]
        if pacientes_doc_invalido:
            with st.expander(f"⚠️ {len(pacientes_doc_invalido)}{pl(len(pacientes_doc_invalido), ' paciente(s)')} con documento inválido -- revisar", expanded=True):
                st.caption("El campo Documento no parece un número de identificación válido "
                           "(probablemente se escribió un nombre por error). Corrígelo aquí.")
                for p in pacientes_doc_invalido:
                    with st.container(border=True):
                        st.markdown(f"**{p.get('nombre_completo','')}** -- documento actual: `{p.get('documento','')}`")
                        cc1, cc2 = st.columns([3, 1])
                        doc_nuevo_dir = cc1.text_input(
                            "Documento correcto", key=f"fix_doc_{p['documento']}"
                        ).strip().upper()
                        if cc2.button("💾 Corregir", key=f"fix_btn_{p['documento']}", use_container_width=True):
                            if not doc_nuevo_dir:
                                st.warning("⚠️ Escribe el documento correcto antes de guardar.")
                            else:
                                ok_fix, msg_fix, es_colision = corregir_documento_paciente(p["documento"], doc_nuevo_dir)
                                if ok_fix:
                                    st.session_state.global_toast = msg_fix
                                    st.session_state[f"colision_pend_{p['documento']}"] = None
                                    st.rerun()
                                elif es_colision:
                                    # El documento correcto ya existe como OTRO
                                    # registro -- probablemente es la misma
                                    # persona duplicada. Se guarda para ofrecer
                                    # fusionar en el próximo render (no se puede
                                    # mostrar el botón en esta misma pasada
                                    # porque el layout de columnas ya se cerró).
                                    st.session_state[f"colision_pend_{p['documento']}"] = doc_nuevo_dir
                                    st.rerun()
                                else:
                                    st.error(f"⚠️ {msg_fix}")

                        doc_en_colision = st.session_state.get(f"colision_pend_{p['documento']}")
                        if doc_en_colision:
                            st.warning(f"⚠️ Ya existe un paciente registrado con el documento "
                                       f"'{doc_en_colision}'. Si es la misma persona duplicada, "
                                       f"puedes fusionar los dos registros -- esto traslada todo el "
                                       f"historial y las ventas hacia ese documento, y elimina esta "
                                       f"ficha duplicada. Esta acción no se puede deshacer.")
                            if st.button("🔀 Fusionar con el registro existente",
                                         key=f"fusionar_btn_{p['documento']}"):
                                ok_merge, msg_merge = fusionar_pacientes(p["documento"], doc_en_colision)
                                st.session_state[f"colision_pend_{p['documento']}"] = None
                                if ok_merge:
                                    st.session_state.global_toast = msg_merge
                                    st.rerun()
                                else:
                                    st.error(f"⚠️ {msg_merge}")

        POR_PAGINA = 50
        d_col1, _ = st.columns([3, 1])
        busqueda_dir = d_col1.text_input("🔍 Filtrar por nombre o cédula:").upper()

        # Construir lista filtrada
        tabla_dir = []
        for p in todos_pacientes:
            fnac_raw = p.get("fecha_nacimiento", "N/A")
            fnac_fmt = "N/A"
            if fnac_raw and fnac_raw != "N/A":
                try: fnac_fmt = datetime.strptime(str(fnac_raw)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                except: pass
            if not busqueda_dir or busqueda_dir in str(p.get("nombre_completo", "")).upper() or busqueda_dir in str(p.get("documento", "")):
                tabla_dir.append({"Documento": str(p.get("documento", "")), "Nombre": str(p.get("nombre_completo", "")).upper(), "Celular": p.get("celular", "N/A"), "F. Nacimiento": fnac_fmt, "Habeas Data": "Sí" if p.get("habeas_data") else "No"})

        # ---------------------------------------------------------------
        # Editar la ficha desde aquí
        # ---------------------------------------------------------------
        # La ficha solo se podía editar en Consultorio, y ahí entran los
        # doctores: desde el mostrador no se podía cambiar un celular sin
        # editar de rebote una de las 10 últimas facturas. Y hay mucho que
        # completar: de 2.909 fichas, 208 sin celular y solo 99 con fecha
        # de nacimiento, que es de donde sale la lista de cumpleaños.
        # El documento no se cambia aquí: arrastra historias y facturas, y
        # tiene su propia herramienta (la de arriba, para los inválidos).
        _por_doc = {str(p.get("documento")): p for p in todos_pacientes}

        def _abrir_ficha():
            """Rellena el editor con lo que tiene la ficha. Va en el
            on_change del desplegable: escribe en session_state antes de
            que existan los campos en esta pasada."""
            _doc = st.session_state.get("ficha_a_editar")
            st.session_state.ficha_editando = _doc
            if not _doc or _doc not in _por_doc:
                return
            _p = _por_doc[_doc]
            ss = st.session_state
            ss[f"ef_nom_{_doc}"] = str(_p.get("nombre_completo") or "")
            ss[f"ef_cel_{_doc}"] = str(_p.get("celular") or "")
            ss[f"ef_dir_{_doc}"] = str(_p.get("direccion") or "")
            ss[f"ef_ocu_{_doc}"] = str(_p.get("ocupacion") or "")
            if _hay_f33_dir:
                ss[f"ef_tdo_{_doc}"] = _p.get("tipo_documento") if _p.get("tipo_documento") in TIPOS_DOCUMENTO else None
                ss[f"ef_sex_{_doc}"] = _p.get("sexo") if _p.get("sexo") in SEXOS else None
                ss[f"ef_civ_{_doc}"] = _p.get("estado_civil") if _p.get("estado_civil") in ESTADOS_CIVILES else None
            if _hay_muni_dir:
                ss[f"ef_mun_{_doc}"] = _p.get("cod_municipio_residencia") or None
            try:
                ss[f"ef_nac_{_doc}"] = (datetime.strptime(
                    str(_p.get("fecha_nacimiento"))[:10], "%Y-%m-%d").date()
                    if _p.get("fecha_nacimiento") else None)
            except ValueError:
                ss[f"ef_nac_{_doc}"] = None

        def _cerrar_ficha():
            st.session_state.ficha_editando = None
            st.session_state.ficha_a_editar = None

        # Tras guardar no se puede vaciar el desplegable en esa misma
        # pasada (ya está dibujado): se deja una señal y se vacía aquí,
        # antes de dibujarlo, en la pasada siguiente.
        if st.session_state.pop("limpiar_ficha_a_editar", False):
            st.session_state.ficha_a_editar = None

        if busqueda_dir and tabla_dir:
            _opciones_ficha = [f["Documento"] for f in tabla_dir[:50]]
            st.selectbox(
                "✏️ Editar la ficha de:", _opciones_ficha, index=None,
                key="ficha_a_editar", on_change=_abrir_ficha,
                placeholder="Elige un paciente de la búsqueda",
                format_func=lambda d: f"{str(_por_doc.get(d, {}).get('nombre_completo') or '').upper()} · {d}")
            if len(tabla_dir) > 50:
                st.caption(f"La búsqueda trae {len(tabla_dir)}: para editar, afínala "
                           f"hasta que salga en las 50 primeras.")
        elif not busqueda_dir:
            st.caption("✏️ Para corregir la ficha de un paciente, búscalo arriba "
                       "por nombre o cédula.")

        _doc_ed = st.session_state.get("ficha_editando")
        if _doc_ed and _doc_ed in _por_doc:
            _p_ed = _por_doc[_doc_ed]
            # Streamlit borra el valor de un campo en cuanto deja de
            # dibujarse: si falta alguno (se volvió de otro módulo), se
            # rellena otra vez desde la ficha en vez de reventar.
            if any(f"ef_{c}_{_doc_ed}" not in st.session_state
                   for c in ("nom", "cel", "dir", "ocu", "nac")
                   + (("tdo", "sex", "civ") if _hay_f33_dir else ())
                   + (("mun",) if _hay_muni_dir else ())):
                st.session_state.ficha_a_editar = _doc_ed
                _abrir_ficha()
            with st.container(border=True, key="editor_ficha"):
                st.markdown(f"**✏️ Ficha de {str(_p_ed.get('nombre_completo') or '').upper()}**"
                            f" · documento `{_doc_ed}`")
                if _p_ed.get("modificado_por"):
                    st.caption(f"Última edición: {_p_ed['modificado_por']} · "
                               f"{hora_co(_p_ed.get('modificado_fecha'), '%d/%m/%Y %H:%M')}")
                ef1, ef2 = st.columns([2, 1])
                _nom = ef1.text_input("Nombre completo", key=f"ef_nom_{_doc_ed}")
                _cel = ef2.text_input("Celular", key=f"ef_cel_{_doc_ed}")
                ef3, ef4, ef5 = st.columns([2, 1, 1])
                _dir = ef3.text_input("Dirección", key=f"ef_dir_{_doc_ed}")
                _ocu = ef4.text_input("Ocupación", key=f"ef_ocu_{_doc_ed}")
                _nac = ef5.date_input(
                    "Fecha de nacimiento", key=f"ef_nac_{_doc_ed}",
                    min_value=datetime(1900, 1, 1).date(), max_value=now_co().date(),
                    format="DD/MM/YYYY")
                _propuesta = {"nombre_completo": _nom, "celular": _cel,
                              "direccion": _dir, "ocupacion": _ocu,
                              "fecha_nacimiento": _nac}
                if _hay_f33_dir:
                    ef6, ef7, ef8 = st.columns(3)
                    _tipo_prob_f = tipo_documento_probable(_doc_ed, _nac, now_co().date())
                    _propuesta["tipo_documento"] = ef6.selectbox(
                        "Tipo de documento", list(TIPOS_DOCUMENTO), index=None,
                        key=f"ef_tdo_{_doc_ed}", format_func=lambda c: f"{c} · {TIPOS_DOCUMENTO[c]}",
                        placeholder=f"{_tipo_prob_f} · {TIPOS_DOCUMENTO[_tipo_prob_f]} (deducido)")
                    _propuesta["sexo"] = ef7.selectbox(
                        "Sexo", list(SEXOS), index=None, format_func=SEXOS.get,
                        key=f"ef_sex_{_doc_ed}", placeholder="Sin anotar")
                    _propuesta["estado_civil"] = ef8.selectbox(
                        "Estado civil", ESTADOS_CIVILES, index=None,
                        key=f"ef_civ_{_doc_ed}", placeholder="Sin anotar")
                if _hay_muni_dir:
                    ef9, _, _ = st.columns(3)
                    _mun_txt = ef9.selectbox(
                        "Municipio donde vive", list(MUNICIPIOS), index=None, key=f"ef_mun_{_doc_ed}",
                        format_func=nombre_municipio, accept_new_options=True,
                        placeholder="Sin anotar")
                    if _mun_txt and not codigo_municipio(_mun_txt):
                        ef9.caption("⚠️ Elige el municipio de la lista (se puede buscar escribiendo).")
                    else:
                        _propuesta["cod_municipio_residencia"] = codigo_municipio(_mun_txt)
                _cambios_f = cambios_de_ficha(_p_ed, _propuesta)
                _etiq = {"nombre_completo": "Nombre", "celular": "Celular",
                         "direccion": "Dirección", "ocupacion": "Ocupación",
                         "fecha_nacimiento": "Nacimiento", "tipo_documento": "Tipo de documento",
                         "sexo": "Sexo", "estado_civil": "Estado civil",
                         "cod_municipio_residencia": "Municipio"}

                def _ver(campo, valor):
                    if campo == "fecha_nacimiento" and valor:
                        return datetime.strptime(str(valor)[:10], "%Y-%m-%d").strftime("%d/%m/%Y")
                    if campo == "sexo" and valor in SEXOS:
                        return SEXOS[valor]
                    if campo == "cod_municipio_residencia" and valor:
                        return nombre_municipio(valor)
                    return str(valor) if valor not in (None, "") else "(vacío)"

                if _cambios_f:
                    st.caption("Se guardará: " + " · ".join(
                        f"**{_etiq[c]}** {_ver(c, _p_ed.get(c))} → {_ver(c, v)}"
                        for c, v in _cambios_f.items()))
                    if "nombre_completo" in _cambios_f:
                        st.caption("El nombre de la ficha es el que sale en todas las "
                                   "pantallas, también en sus historias y facturas.")
                fb1, fb2 = st.columns(2)
                if fb1.button("💾 Guardar ficha", type="primary", use_container_width=True,
                              key="ef_guardar", disabled=not _cambios_f):
                    _problema_f = problema_en_ficha({**_p_ed, **_propuesta}, now_co().date())
                    if _problema_f:
                        st.error(f"⚠️ {_problema_f}")
                    else:
                        try:
                            supabase.table("pacientes").update(
                                {**_cambios_f, **sello_auditoria()}
                            ).eq("documento", _doc_ed).execute()
                            anotar_cambios("pacientes", _doc_ed, _p_ed, _cambios_f)
                        except Exception as _e_ficha:
                            reportar_fallo(
                                f"guardar la ficha del paciente {_doc_ed}. La ficha "
                                f"sigue como estaba", _e_ficha)
                        else:
                            st.session_state.ficha_editando = None
                            st.session_state.limpiar_ficha_a_editar = True
                            limpiar_cache_datos()
                            st.session_state.global_toast = (
                                "Ficha actualizada: "
                                + ", ".join(_etiq[c].lower() for c in _cambios_f) + ".")
                            st.rerun()
                fb2.button("Cancelar", use_container_width=True, key="ef_cancelar",
                           on_click=_cerrar_ficha)

        total = len(tabla_dir)
        total_pags = max(1, (total + POR_PAGINA - 1) // POR_PAGINA)
        if "dir_pagina" not in st.session_state: st.session_state.dir_pagina = 1
        if busqueda_dir: st.session_state.dir_pagina = 1  # reset al buscar

        pag = st.session_state.dir_pagina
        inicio = (pag - 1) * POR_PAGINA
        fin    = inicio + POR_PAGINA
        pagina_actual = tabla_dir[inicio:fin]

        if tabla_dir:
            st.caption(f"**{total}** pacientes registrados  •  Página **{pag}** de **{total_pags}**")
            df_dir = pd.DataFrame(pagina_actual)
            st.dataframe(
                df_dir, use_container_width=True, hide_index=True,
                column_config={
                    "documento": "Documento",
                    "nombre_completo": "Nombre completo",
                    "celular": "Celular",
                    "direccion": "Dirección",
                    "fecha_nacimiento": "Fecha de nacimiento",
                },
            )

            # Controles de paginación
            if total_pags > 1:
                nav1, nav2, nav3, nav4, nav5 = st.columns([1, 1, 2, 1, 1])
                if nav1.button("⏮ Primera", key="dir_first", disabled=(pag==1)):
                    st.session_state.dir_pagina = 1; st.rerun()
                if nav2.button("◀ Anterior", key="dir_prev", disabled=(pag==1)):
                    st.session_state.dir_pagina = pag - 1; st.rerun()
                nav3.markdown(f"<div style='text-align:center; padding-top:8px;'>{pag} / {total_pags}</div>", unsafe_allow_html=True)
                if nav4.button("Siguiente ▶", key="dir_next", disabled=(pag==total_pags)):
                    st.session_state.dir_pagina = pag + 1; st.rerun()
                if nav5.button("Última ⏭", key="dir_last", disabled=(pag==total_pags)):
                    st.session_state.dir_pagina = total_pags; st.rerun()

            df_full = pd.DataFrame(tabla_dir)
            st.download_button("📊 Descargar Directorio completo (.xlsx)", functools.partial(convert_df_to_excel, df_full, "Pacientes"), "Directorio.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st.info("No hay registros que coincidan.")
    # Se esconde cuando no queda nada por decidir (hoy 0 de 76): una
    # pestaña que solo dice «no hay nada» es un clic que no sirve. Si
    # mañana aparece algún caso, vuelve a salir sola.
    # ---------------------------------------------------------------
    # 👥 Fichas repetidas
    # ---------------------------------------------------------------
    # El mismo nombre completo con dos documentos: en diciembre de 2026
    # había 30, 14 con la cédula cambiada en 1 o 2 cifras. El historial de
    # esas personas quedó partido. Aquí alguien decide, caso por caso, si
    # es la misma persona (y con qué documento se queda) o si son dos.
    if tab_fichas_rep is not None:
        with tab_fichas_rep:
            st.caption("Fichas con el mismo nombre completo y distinto documento. Si es la "
                       "misma persona, «Unir» pasa sus historias, facturas, cobros y contactos "
                       "al documento que elijas, completa esa ficha con lo que solo tenía la "
                       "otra y borra la repetida (queda anotada en ⚙️ Configuración › Qué se "
                       "cambió). Si son dos personas que se llaman igual, «Son distintas» y no "
                       "vuelven a salir.")
            if not _grupos_rep:
                st.success("✅ No queda ninguna ficha repetida por revisar.")
            else:
                st.info(f"Quedan **{len(_grupos_rep)}** por revisar. Primero las más claras: "
                        f"cédulas casi iguales y mismo celular.")
                _docs_rep = tuple(d for g in _grupos_rep[:10] for d in g["documentos"])
                _act_rep = {d: {"historias": 0, "facturas": 0, "ultima": ""} for d in _docs_rep}
                for h in _indice_historias_cacheado():
                    _d = str(h.get("paciente_documento") or "").strip().upper()
                    if _d in _act_rep:
                        _act_rep[_d]["historias"] += 1
                        _act_rep[_d]["ultima"] = max(_act_rep[_d]["ultima"], str(h.get("fecha") or "")[:10])
                try:
                    _v_rep = consulta("ventas_facturacion",
                                      (("in", "paciente_documento", _docs_rep),
                                       ("neq", "estado", "ANULADA")),
                                      columnas="paciente_documento,fecha_venta", todas=True)
                except Exception:
                    _v_rep = []
                for v in _v_rep:
                    _d = str(v.get("paciente_documento") or "").strip().upper()
                    if _d in _act_rep:
                        _act_rep[_d]["facturas"] += 1
                        _act_rep[_d]["ultima"] = max(_act_rep[_d]["ultima"], str(v.get("fecha_venta") or "")[:10])

                for g in _grupos_rep[:10]:
                    _k = g["clave"]
                    with st.container(border=True):
                        _marcas = ((["🔢 cédulas casi iguales"] if g["parecido"] else [])
                                   + (["📱 mismo celular"] if g["mismo_celular"] else []))
                        st.markdown(f"**{g['nombre']}**" + (f"  ·  {' · '.join(_marcas)}" if _marcas else ""))
                        for f in g["fichas"]:
                            _d = str(f.get("documento") or "").strip().upper()
                            _a = _act_rep.get(_d, {"historias": 0, "facturas": 0, "ultima": ""})
                            _nac = fecha_corta(f.get("fecha_nacimiento")) if f.get("fecha_nacimiento") else ""
                            st.markdown(
                                f"- `{_d}` · 📱 {f.get('celular') or 'sin celular'}"
                                + (f" · 🎂 {_nac}" if _nac else "")
                                + f" · {_a['historias']}{pl(_a['historias'], ' historia(s)')}, "
                                  f"{_a['facturas']}{pl(_a['facturas'], ' factura(s)')}"
                                + (f" · última visita {fecha_corta(_a['ultima'])}" if _a["ultima"] else ""))
                        _prop = proponer_documento(
                            g["documentos"],
                            {d: (_act_rep.get(d, {}).get("historias", 0) + _act_rep.get(d, {}).get("facturas", 0),
                                 _act_rep.get(d, {}).get("ultima", "")) for d in g["documentos"]})
                        fr1, fr2 = st.columns([3, 2])
                        _conservar = fr1.selectbox(
                            "Si es la misma persona, ¿con qué documento se queda?",
                            g["documentos"], index=g["documentos"].index(_prop),
                            key=f"fr_doc_{_k}",
                            help="Se propone el que tiene más historias y facturas.")
                        _seguro = fr1.checkbox("Confirmo que es la misma persona",
                                               key=f"fr_ok_{_k}")
                        fb1, fb2 = fr2.columns(2)
                        if fb1.button("🔗 Unir", key=f"fr_unir_{_k}", disabled=not _seguro,
                                      use_container_width=True,
                                      help="Primero marca «Confirmo que es la misma persona»."):
                            _fallos = []
                            for _d in g["documentos"]:
                                if _d != _conservar:
                                    _ok_u, _msg_u = fusionar_pacientes(_d, _conservar)
                                    if not _ok_u:
                                        _fallos.append(_msg_u)
                            limpiar_cache_datos()
                            if _fallos:
                                st.error("⚠️ " + " ".join(_fallos))
                            else:
                                st.session_state.global_toast = f"Fichas unidas en el documento {_conservar}."
                                st.rerun()
                        if fb2.button("👥 Son distintas", key=f"fr_dist_{_k}",
                                      use_container_width=True,
                                      help="No se toca nada y este grupo no vuelve a salir."):
                            try:
                                supabase.table("configuracion").upsert({
                                    "clave": "fichas_distintas",
                                    "valor": json.dumps(sorted(_fichas_distintas | {_k})),
                                }).execute()
                            except Exception as _e_fd:
                                reportar_fallo("guardar que son personas distintas", _e_fd)
                            else:
                                st.session_state.global_toast = "Anotado: son personas distintas."
                                st.rerun()
                if len(_grupos_rep) > 10:
                    st.caption(f"Se muestran los 10 primeros de {len(_grupos_rep)}: al "
                               f"decidir uno, sale el siguiente.")

    if tab_nombres is not None:
        with tab_nombres:
            # Hay cédulas bajo las que las historias traen DOS O MÁS nombres
            # distintos. Pueden ser dos cosas: el mismo nombre escrito de dos
            # maneras, o dos personas con la cédula arrastrada al importar el
            # cuaderno viejo (ya se vio un documento con tres personas).
            #
            # Mientras no se sepa cuál es, esos documentos se quedan SIN ficha
            # a propósito: el nombre de la ficha manda sobre el de la historia,
            # así que una ficha con el nombre equivocado empieza a tapar el
            # correcto en todas las pantallas. Sin ficha, cada historia se
            # muestra con el nombre que trae, que es lo correcto.
            #
            # Los casos que la aplicación pudo decidir sola (mismo nombre con
            # una letra de más, un apellido que falta) ya tienen su ficha. Aquí
            # quedan los que necesitan ojo humano.
            st.caption("Cédulas con varios nombres en sus historias. Decide si es "
                       "la misma persona escrita de dos maneras, o si son dos "
                       "personas distintas con la misma cédula.")

            try:
                pendientes_rev = supabase.table("revision_nombres_duplicados") \
                    .select("documento,nombres,cuantos") \
                    .eq("decision", "por_decidir") \
                    .order("documento").execute().data or []
            except Exception as e:
                pendientes_rev = None
                reportar_fallo("cargar la lista de nombres por revisar", e, aviso=False)
                st.error("⚠️ No se pudo cargar la lista de nombres por revisar. "
                         "Revisa el aviso de arriba y vuelve a intentarlo.")

            if pendientes_rev is not None and not pendientes_rev:
                st.success("✅ No queda ningún nombre por revisar.")
            elif pendientes_rev:
                st.info(f"Quedan **{len(pendientes_rev)}** por revisar.")

                # Las historias ya vienen en caché (el Control Anual las usa),
                # así que mostrar fechas y celulares de cada nombre no cuesta
                # un viaje más a la base.
                historias_rev = _indice_historias_cacheado()
                por_documento = {}
                for h in historias_rev:
                    doc_h = str(h.get("paciente_documento") or "").strip()
                    if doc_h:
                        por_documento.setdefault(doc_h, []).append(h)

                POR_PAGINA_REV = 10
                total_rev = len(pendientes_rev)
                pags_rev = max(1, (total_rev + POR_PAGINA_REV - 1) // POR_PAGINA_REV)
                if "rev_nom_pagina" not in st.session_state:
                    st.session_state.rev_nom_pagina = 1
                pag_rev = min(st.session_state.rev_nom_pagina, pags_rev)
                desde_rev = (pag_rev - 1) * POR_PAGINA_REV

                for caso in pendientes_rev[desde_rev:desde_rev + POR_PAGINA_REV]:
                    doc_rev = str(caso.get("documento") or "")
                    with st.container(border=True):
                        st.markdown(f"**Documento:** `{doc_rev}`")

                        # Cada nombre con sus visitas, sus fechas y su celular:
                        # es lo que permite decidir. Dos nombres que comparten
                        # celular suelen ser la misma persona; fechas el mismo
                        # día con nombres muy distintos suelen ser dos.
                        resumen_nombres = {}
                        for h in por_documento.get(doc_rev, []):
                            nom_h = str(h.get("nombre_legado") or "").strip().upper()
                            if not nom_h:
                                continue
                            datos_n = resumen_nombres.setdefault(
                                nom_h, {"visitas": 0, "fechas": [], "celulares": set()})
                            datos_n["visitas"] += 1
                            if h.get("fecha"):
                                datos_n["fechas"].append(str(h["fecha"])[:10])
                            cel_h = str(h.get("celular_legado") or "").strip()
                            if cel_h:
                                datos_n["celulares"].add(cel_h)

                        if not resumen_nombres:
                            # La historia pudo cambiar desde que se llenó la
                            # tabla de revisión. Se muestra lo que quedó
                            # apuntado y se deja descartar el caso.
                            st.caption("Ya no hay historias con nombre bajo este "
                                       "documento. Quedó apuntado: "
                                       f"{caso.get('nombres', '')}")

                        # Se propone primero el nombre con MÁS APELLIDOS: un
                        # apellido de más es información, una abreviatura es
                        # información perdida. A igualdad, el de la historia más
                        # reciente, que es la última vez que alguien lo escribió
                        # mirando al paciente. Es la misma regla con la que se
                        # crearon las 85 fichas de la migración, para que la
                        # pantalla no contradiga a lo ya hecho.
                        # Tres ordenaciones estables encadenadas: la última
                        # manda y las anteriores deshacen los empates.
                        opciones_nom = sorted(resumen_nombres)          # alfabético
                        opciones_nom.sort(                              # más reciente
                            key=lambda n: max(resumen_nombres[n]["fechas"] or [""]),
                            reverse=True)
                        opciones_nom.sort(                              # más apellidos
                            key=lambda n: len(n.split()), reverse=True)
                        for nom_r in opciones_nom:
                            d_n = resumen_nombres[nom_r]
                            fechas_n = sorted(d_n["fechas"])
                            rango = ""
                            if fechas_n:
                                rango = (fechas_n[0] if fechas_n[0] == fechas_n[-1]
                                         else f"{fechas_n[0]} → {fechas_n[-1]}")
                            cels = ", ".join(sorted(d_n["celulares"])) or "sin celular"
                            st.markdown(
                                f"- **{nom_r}** — {d_n['visitas']}{pl(d_n['visitas'], ' visita(s)')}"
                                + (f" · {rango}" if rango else "")
                                + f" · {cels}")

                        c_r1, c_r2 = st.columns([3, 2])
                        nombre_elegido = c_r1.selectbox(
                            "Si es la misma persona, ¿cuál es el nombre correcto?",
                            options=opciones_nom or ["(sin nombres)"],
                            key=f"rev_nom_sel_{doc_rev}",
                            disabled=not opciones_nom)

                        b_r1, b_r2 = c_r2.columns(2)
                        es_misma = b_r1.button(
                            "✅ Misma persona", key=f"rev_nom_misma_{doc_rev}",
                            use_container_width=True, disabled=not opciones_nom,
                            help="Crea la ficha con el nombre elegido.")
                        son_dos = b_r2.button(
                            "👥 Son distintas", key=f"rev_nom_dos_{doc_rev}",
                            use_container_width=True,
                            help="No crea ninguna ficha: cada historia sigue "
                                 "mostrándose con su propio nombre.")

                        if es_misma and opciones_nom:
                            # El celular solo si tiene forma de celular
                            # colombiano: un número equivocado es peor que
                            # ninguno, porque el CRM manda WhatsApp a ese
                            # número.
                            cel_bueno = None
                            for h in sorted(por_documento.get(doc_rev, []),
                                            key=lambda x: str(x.get("fecha") or ""),
                                            reverse=True):
                                cand_cel = str(h.get("celular_legado") or "").strip()
                                if re.fullmatch(r"3\d{9}", cand_cel):
                                    cel_bueno = cand_cel
                                    break
                            # La ocupación y la dirección de esta persona ya
                            # están sacadas del Excel viejo (fase 26), esperando
                            # a que su ficha exista. Si se crea sin ellas, la
                            # ficha nace vacía y el dato se queda ahí sin que
                            # nadie vuelva a buscarlo: 66 de los 76 casos tienen
                            # algo guardado.
                            del_excel = {}
                            try:
                                guardado = (supabase.table("importado_excel_historias")
                                            .select("ocupacion_limpia,direccion")
                                            .eq("documento", doc_rev).execute().data or [])
                                if guardado:
                                    if guardado[0].get("ocupacion_limpia"):
                                        del_excel["ocupacion"] = guardado[0]["ocupacion_limpia"]
                                    if guardado[0].get("direccion"):
                                        del_excel["direccion"] = guardado[0]["direccion"]
                            except Exception as e:
                                # Que no haya datos del Excel no impide crear la
                                # ficha, pero sí hay que decirlo: si no, el dato
                                # se pierde en silencio.
                                reportar_fallo(
                                    f"buscar la ocupación y la dirección guardadas "
                                    f"del documento {doc_rev}", e, aviso=False)

                            try:
                                supabase.table("pacientes").insert({
                                    "documento": doc_rev,
                                    "nombre_completo": nombre_elegido,
                                    "celular": cel_bueno,
                                    "habeas_data": False,
                                    **del_excel,
                                    **sello_auditoria(),
                                }).execute()
                                supabase.table("respaldo_fichas_creadas").upsert({
                                    "documento": doc_rev,
                                    "nombre": nombre_elegido,
                                    "celular": cel_bueno,
                                }).execute()
                                supabase.table("revision_nombres_duplicados").update({
                                    "decision": "misma_persona",
                                    "resuelto_por": st.session_state.get(
                                        "user_info", {}).get("nombre", "Desconocido"),
                                    "resuelto_el": now_co().isoformat(),
                                }).eq("documento", doc_rev).execute()
                                limpiar_cache_datos()
                                st.session_state.global_toast = (
                                    f"✅ Ficha creada: {nombre_elegido}"
                                    + (" (con la ocupación y la dirección del "
                                       "registro viejo)" if del_excel else ""))
                                st.rerun()
                            except Exception as e:
                                reportar_fallo(
                                    f"crear la ficha del documento {doc_rev}", e)

                        if son_dos:
                            try:
                                supabase.table("revision_nombres_duplicados").update({
                                    "decision": "personas_distintas",
                                    "resuelto_por": st.session_state.get(
                                        "user_info", {}).get("nombre", "Desconocido"),
                                    "resuelto_el": now_co().isoformat(),
                                }).eq("documento", doc_rev).execute()
                                limpiar_cache_datos()
                                st.session_state.global_toast = (
                                    "👥 Marcado como personas distintas: no se creó "
                                    "ninguna ficha.")
                                st.rerun()
                            except Exception as e:
                                reportar_fallo(
                                    f"marcar el documento {doc_rev} como dos personas", e)

                if pags_rev > 1:
                    rv1, rv2, rv3 = st.columns([1, 2, 1])
                    if rv1.button("◀ Anterior", key="rev_nom_prev",
                                  disabled=(pag_rev == 1)):
                        st.session_state.rev_nom_pagina = pag_rev - 1
                        st.rerun()
                    rv2.markdown(
                        f"<div style='text-align:center; padding-top:8px;'>"
                        f"{pag_rev} / {pags_rev}</div>", unsafe_allow_html=True)
                    if rv3.button("Siguiente ▶", key="rev_nom_next",
                                  disabled=(pag_rev == pags_rev)):
                        st.session_state.rev_nom_pagina = pag_rev + 1
                        st.rerun()

elif modulo == "📈 Analítica y Estadísticas":
    styled_header("Dashboard Analítico", "📈")
    
    with st.spinner("Cargando datos de ventas..."):
        ventas_db = leer("las ventas", _ventas_activas_cacheadas)
    hoy_an = now_co()
    mes_actual = hoy_an.strftime("%Y-%m")
    # Se compara el mes en hora Colombia real (no el string crudo que
    # devuelve Postgres, normalizado a UTC) -- una venta de las 8pm del
    # 31 de julio en Colombia podía aparecer como "agosto" al comparar
    # el string tal cual llega de la base de datos.
    ventas_mes = [v for v in ventas_db if hora_co(v.get("fecha_venta"), "%Y-%m") == mes_actual]
    total_mes = sum(int(v.get("total",0)) for v in ventas_mes)
    recaudado_mes = sum(int(v.get("abono",0)) for v in ventas_mes)
    pendiente_mes = total_mes - recaudado_mes
    
    gastos_db = gastos_vigentes(leer("los gastos", _gastos_cacheados))
    # Las filas marcadas como 'NO ES UN GASTO' se quedan en la base pero
    # no entran en ningún análisis: no son dinero que salió. Se filtran
    # aquí, en el origen, y no en cada suma -- olvidarlo en una sola de
    # las diez sumas de este módulo daría cifras que no cuadran entre sí.
    _no_contables = [g for g in gastos_db
                     if str(g.get("categoria_gasto") or "") == CATEGORIA_NO_CONTABLE]
    # Las devoluciones por anulación tampoco: la factura anulada ya no
    # cuenta como facturada, así que restar además lo devuelto como gasto
    # restaría dos veces la misma venta. (Las «DEVOLUCIONES A CLIENTES»
    # de siempre sí cuentan: ahí la venta sigue en pie.)
    _devoluciones_anul = [g for g in gastos_db
                          if str(g.get("categoria_gasto") or "") == CATEGORIA_DEVOLUCION]
    if _no_contables or _devoluciones_anul:
        gastos_db = [g for g in gastos_db
                     if str(g.get("categoria_gasto") or "")
                     not in (CATEGORIA_NO_CONTABLE, CATEGORIA_DEVOLUCION)]

    # Las cuatro cifras de arriba eran todas de ventas: se podía abrir el
    # módulo, leer "facturado $21 millones" y no tener ni idea de si el mes
    # dio ganancia. Ahora la primera línea trae los dos lados.
    _gastos_mes_cab = [g for g in gastos_db
                       if hora_co(g.get("fecha_gasto"), "%Y-%m") == mes_actual]
    gasto_oper_mes = sum(g.get("monto", 0) for g in _gastos_mes_cab
                         if str(g.get("categoria_gasto") or "") not in CATS_NO_OPERATIVAS)
    resultado_mes = total_mes - gasto_oper_mes

    # En el teléfono Streamlit apila las columnas: las cuatro cifras, una
    # debajo de otra, llenaban la primera pantalla antes de llegar a nada
    # útil. Aquí, en pantalla chica, van de dos en dos. El contenedor va
    # sin el borde que la regla general le pone a todo contenedor.
    st.markdown("""<style>
      [data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"].st-key-analitica_cifras {
          border: none !important; padding: 0 !important; box-shadow: none !important;
      }
      @media (max-width: 640px) {
        .st-key-analitica_cifras [data-testid="stHorizontalBlock"] {
            flex-wrap: wrap !important; gap: 0.75rem !important;
        }
        .st-key-analitica_cifras [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
            flex: 1 1 calc(50% - 0.75rem) !important;
            min-width: calc(50% - 0.75rem) !important;
            width: calc(50% - 0.75rem) !important;
        }
      }
    </style>""", unsafe_allow_html=True)
    with st.container(key="analitica_cifras"):
        km1, km2, km3, km4 = st.columns(4)
    km1.metric("💰 Facturado del mes", f"${format_currency_co(total_mes)}")
    km2.metric("💸 Gasto de operar",   f"${format_currency_co(gasto_oper_mes)}",
               help="Todo lo que costó tener la óptica abierta este mes. No "
                    "incluye retiros del propietario, cuotas de crédito ni "
                    "impuestos: eso no es costo de operar.")
    km3.metric("⚖️ Resultado del mes", f"${format_currency_co(resultado_mes)}",
               delta=f"{porcentaje(resultado_mes / total_mes * 100, 0)} de lo facturado" if total_mes else None,
               delta_color="off",
               help="Facturado menos el costo de operar.")
    km4.metric("⏳ Por cobrar",        f"${format_currency_co(pendiente_mes)}")
    # Debajo de la cifra, las facturas que la forman. Se calcula con la
    # MISMA cuenta que la cifra (total - abono de las ventas del mes), no
    # con la columna 'saldo': asi la lista suma exactamente lo que dice
    # arriba. Hoy las dos coinciden, pero si alguna vez se desfasan, lo
    # que no puede pasar es que la tabla no cuadre con su propio titulo.
    # Va dentro de la misma columna para que en el telefono, donde las
    # cuatro cifras se apilan, se despliegue pegada a "Por cobrar".
    _por_cobrar = [
        {"Factura": str(v.get("numero_factura") or "—"),
         "Fecha": hora_co(v.get("fecha_venta"), "%d/%m/%Y"),
         "Saldo": int(v.get("total", 0)) - int(v.get("abono", 0))}
        for v in ventas_mes
        if int(v.get("total", 0)) - int(v.get("abono", 0)) > 0]
    if _por_cobrar:
        _por_cobrar.sort(key=lambda f: f["Saldo"], reverse=True)
        with km4.expander(f"Ver las {len(_por_cobrar)} facturas"):
            st.dataframe(
                pd.DataFrame(_por_cobrar).style.format(
                    {"Saldo": lambda x: f"${format_currency_co(x)}"}),
                use_container_width=True, hide_index=True)
    st.caption(f"De lo facturado este mes ya entraron "
               f"**${format_currency_co(recaudado_mes)}**"
               + (f" — el {porcentaje(recaudado_mes / total_mes * 100, 0)}." if total_mes else "."))
    st.markdown("---")

    # -----------------------------------------------------------------
    # FASE 1 -- clasificación sin tocar la base de datos
    # -----------------------------------------------------------------
    # El dato ya existía pero este módulo lo ignoraba: 'tipo_gasto' solo
    # se usaba en Cuadre de Caja, así que aquí el arriendo se sumaba junto
    # con la mensajería del martes y todo se rotulaba "Gastos Operativos".
    def _es_gasto_mensual(g):
        """Las filas migradas del histórico pueden no traer tipo_gasto;
        se asumen DIARIAS, que es como las trata el resto de la app."""
        return str(g.get("tipo_gasto") or "DIARIO").upper() == "MENSUAL"

    def _partir_gastos(lista):
        """Devuelve (diarios, mensuales, total) a partir de una lista de gastos."""
        diarios = sum(g.get("monto", 0) for g in lista if not _es_gasto_mensual(g))
        mensuales = sum(g.get("monto", 0) for g in lista if _es_gasto_mensual(g))
        return diarios, mensuales, diarios + mensuales

    # Las ventas menores llevan el prefijo MEN- en el número de factura.
    # Mientras no exista una columna 'tipo_venta' (fase 2), el prefijo es
    # el único discriminador disponible -- pero basta para no promediar
    # un estuche de $8.000 con unas progresivas de $900.000.
    def _es_venta_menor(num_factura):
        return str(num_factura or "").upper().startswith("MEN-")

    # -----------------------------------------------------------------
    # Periodos, granularidad y series para los gráficos de gasto
    # -----------------------------------------------------------------
    # El orden de estas seis categorías es FIJO, no por tamaño. Si el
    # color se asignara por ranking, filtrar o cambiar de mes repintaría
    # las series y la lectura se rompería: laboratorio debe seguir siendo
    # azul aunque un mes deje de ser la mayor. Todo lo demás cae en OTROS,
    # porque a partir de la séptima serie el color deja de identificar.
    CATS_GRAFICO = ["LABORATORIO Y PROVEEDORES", "NOMINA", "ARRIENDO Y ADMINISTRACION",
                    "HONORARIOS POR CONSULTA", "HONORARIOS POR TURNO", "SERVICIOS PUBLICOS"]
    CAT_OTROS = "OTROS"
    # Paleta validada para daltonismo protán, deután y tritán, y para
    # fondo claro y oscuro. El orden corresponde 1:1 con CATS_GRAFICO.
    COLORES_SERIE = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100",
                     "#e87ba4", "#008300", "#4a3aa7"]

    def _cat_serie(cat):
        """Categoría -> serie del gráfico. None si no es gasto operativo."""
        c = str(cat or CATEGORIA_POR_DEFECTO)
        if c in CATS_NO_OPERATIVAS:
            return None
        return c if c in CATS_GRAFICO else CAT_OTROS

    def _fecha_gasto_dt(g):
        """Fecha del gasto como datetime en hora Colombia, o None.
        fecha_iso_co recuerda las ya convertidas: esto se llama sobre los
        miles de gastos varias veces en cada clic."""
        return fecha_iso_co(str(g.get("fecha_gasto")))

    def _fecha_venta_dt(v):
        """Fecha de una venta como datetime en hora Colombia, o None.
        Gemela de _fecha_gasto_dt: la cascada resta gastos de ventas y las
        dos fechas tienen que interpretarse igual o el corte por periodo
        dejaría fuera cosas de un lado y no del otro."""
        try:
            return fecha_iso_co(str(v.get("fecha_venta")))
        except Exception:
            return None

    def _granularidad(fechas):
        """Semanas mientras haya poca historia, meses cuando ya la hay.
        El corte en 62 días son dos meses: por debajo, un gráfico mensual
        tendría dos barras y no diría nada."""
        fs = [f for f in fechas if f]
        if len(fs) < 2:
            return "semana"
        return "mes" if (max(fs) - min(fs)).days >= 62 else "semana"

    def _etiqueta_periodo(dt, gran):
        """Clave del periodo («2026-S47», «2026-11»): ordena bien como
        texto. Para enseñarla, _nombre_periodo."""
        if gran == "semana":
            iso = dt.isocalendar()
            return f"{iso[0]}-S{iso[1]:02d}"
        return dt.strftime("%Y-%m")

    _MES_CORTO = ["ene", "feb", "mar", "abr", "may", "jun",
                  "jul", "ago", "sep", "oct", "nov", "dic"]

    def _nombre_periodo(clave):
        """«2026-S47» → «16–22 nov»; «2026-11» → «nov 2026». La clave se
        sigue usando para agrupar y ordenar; esto es solo lo que se lee."""
        clave = str(clave)
        try:
            if "-S" in clave:
                _a, _s = clave.split("-S")
                lun = datetime.fromisocalendar(int(_a), int(_s), 1).date()
                dom = lun + timedelta(days=6)
                if lun.month == dom.month:
                    return f"{lun.day}–{dom.day} {_MES_CORTO[dom.month - 1]}"
                return (f"{lun.day} {_MES_CORTO[lun.month - 1]}–"
                        f"{dom.day} {_MES_CORTO[dom.month - 1]}")
            _a, _m = clave.split("-")[:2]
            return f"{_MES_CORTO[int(_m) - 1]} {_a}"
        except (ValueError, IndexError):
            return clave

    def _inicio_periodo(dt, gran):
        d = dt.replace(hour=0, minute=0, second=0, microsecond=0)
        return d - timedelta(days=d.weekday()) if gran == "semana" else d.replace(day=1)

    def _comparar_con_anterior(gastos, gran, ahora):
        """Periodo en curso contra el anterior.

        Si el periodo actual está a medias -- y casi siempre lo está --
        recorta el anterior a los MISMOS días transcurridos. Sin esto,
        comparar 4 días contra 7 hace que todas las categorías salgan
        desplomadas y el gráfico no sirva para nada.
        """
        ini_act = _inicio_periodo(ahora, gran)
        if gran == "semana":
            ini_ant = ini_act - timedelta(days=7)
            largo = 7
        else:
            ini_ant = (ini_act - timedelta(days=1)).replace(day=1)
            largo = (ini_act - ini_ant).days
        dias_corridos = (ahora - ini_act).days + 1
        fin_ant = ini_ant + timedelta(days=dias_corridos)
        parcial = dias_corridos < largo
        act, ant = {}, {}
        for g in gastos:
            f = _fecha_gasto_dt(g)
            if not f:
                continue
            cat = str(g.get("categoria_gasto") or CATEGORIA_POR_DEFECTO)
            monto = g.get("monto", 0)
            if f >= ini_act:
                act[cat] = act.get(cat, 0) + monto
            elif ini_ant <= f < fin_ant:
                ant[cat] = ant.get(cat, 0) + monto
        return act, ant, ini_act, ini_ant, dias_corridos, parcial

    # -----------------------------------------------------------------
    # Personas detrás del gasto de personal
    # -----------------------------------------------------------------
    # El orden es el que manda: lo más específico primero. Los patrones
    # salieron de leer las descripciones REALES de 18 meses, no de
    # suponer cómo se escriben los nombres -- por eso 'nelson' no lleva
    # \b de cierre: en la base hay 'rosa30 nelson30' y con el límite de
    # palabra esa fila se perdía.
    #
    # La seguridad social va primero a propósito: 'colsanitas nelson rosa'
    # es un pago de EPS, no el sueldo de dos personas, y contarlo como
    # sueldo inflaría lo que cuesta cada uno.
    PERSONAS_GASTO = [
        ("SEGURIDAD SOCIAL",   r"(\beps\b|colsanitas|\bsanitas\b)"),
        ("DRA. ASTRID",        r"astrid"),
        ("DRA. NORMA",         r"\bnorma\b"),
        ("ALEJANDRA",          r"alejandra"),
        ("ALCIRA",             r"alcira"),
        # Rosa y "Ana Leon" son la MISMA persona: se llama Ana Rosa León.
        # Estaban contadas como dos, así que su nómina aparecía partida en
        # dos filas y ninguna de las dos decía lo que cobra de verdad.
        ("NELSON Y ROSA",      r"(?=.*\bnelson)(?=.*(\brosa|ana\s+le[oó]n))"),
        ("NELSON",             r"\bnelson"),
        ("ROSA",               r"(\brosa|ana\s+le[oó]n)"),
        ("EXTERNO SIN NOMBRE", r"(optometra|\bdra\b|consulta|doctor|\bturno\b)"),
    ]
    PERSONA_COMPARTIDA = "NELSON Y ROSA"
    PERSONA_SIN_ID = "SIN IDENTIFICAR"
    # Las categorías cuyo gasto es, en el fondo, pagarle a alguien.
    CATS_PERSONAL = ["NOMINA", "HONORARIOS POR CONSULTA", "HONORARIOS POR TURNO"]

    # El arriendo del apartamento se parte por la mitad entre los dos.
    #
    # Aquí abajo hay un aviso que dice justo lo contrario para los pagos
    # que nombran a los dos ("nelson y rosa"): esos NO se reparten,
    # porque la descripción no dice cuánto fue de cada uno e inventar un
    # 50/50 daría dos cifras falsas. No es una contradicción: allí el
    # 50/50 sería una suposición y aquí es la regla del gasto -- el
    # apartamento se paga a medias, y por eso se puede repartir sin
    # inventar nada. Si algún mes no fuera a medias, ese mes se registra
    # como dos gastos aparte.
    CAT_ARRIENDO_APTO = "ARRIENDO APTO"
    REPARTO_ARRIENDO_APTO = ("NELSON", "ROSA")

    def _persona_gasto(descripcion):
        """Quién hay detrás de un gasto de personal. None si no aplica."""
        d = str(descripcion or "")
        for nombre, patron in PERSONAS_GASTO:
            if re.search(patron, d, re.I):
                return nombre
        return PERSONA_SIN_ID

    def _registrado_en_sistema(g):
        """True si el gasto se registró EN la app, no en la migración.

        Las filas migradas entraron con la fecha a secas, así que quedaron
        todas a las 00:00:00 hora Colombia; las que registra la app llevan
        la hora real del momento. Un gasto registrado justo a medianoche
        se contaría como migrado, que es un caso que no ocurre en la
        práctica y cuyo peor efecto es dejar una fila fuera."""
        f = _fecha_gasto_dt(g)
        if not f:
            return False
        return not (f.hour == 0 and f.minute == 0 and f.second == 0)

    def _money_md(v):
        """_money para texto markdown. Streamlit lee $...$ como LaTeX, así
        que dos importes en una misma frase hacen pareja y se comen lo que
        va en medio -- incluidas las negritas. Escapado no pasa."""
        return _money(v).replace("$", "\\$")

    def _money(v):
        """Formatea con el signo DELANTE del símbolo: '-$250.000' y no
        '$-250.000', que es donde queda si se antepone el '$' a secas.
        Importa en el resultado del mes, que es la cifra que puede salir
        en rojo y debe leerse como pérdida de un vistazo."""
        v = int(v or 0)
        return f"-${format_currency_co(abs(v))}" if v < 0 else f"${format_currency_co(v)}"
    
    # Nombres propios: 'tab_gastos' ya existe en Cuadre de Caja. No hay
    # conflicto real -- son ramas excluyentes del if de módulos -- pero en
    # un archivo de 5.000 líneas conviene que no se llamen igual.
    # De lo general a lo particular. Antes se abría por ventas, que es solo
    # la mitad de la historia: se veía cuánto se facturó sin saber si el
    # mes dio ganancia. Ahora lo primero es el resultado.
    # «Respaldo» (y «Qué se cambió») se mudó a ⚙️ Configuración.
    (tab_an_resumen, tab_an_ventas, tab_an_gastos, tab_an_mensual,
     tab_an_nomina) = st.tabs(
        ["📊 Resumen", "📈 Ventas", "💸 Gastos", "📆 Las cuentas",
         "👥 Nómina"])

    # =================================================================
    # PESTAÑA: RESUMEN
    # =================================================================
    # La cascada estaba enterrada en tercera posición dentro de Gastos,
    # siendo la única vista que responde "¿gano o pierdo?". Aquí es lo
    # primero que se ve.
    with tab_an_resumen:
        _hoy_res = now_co()
        if not ventas_db and not gastos_db:
            st.info("Todavía no hay datos suficientes.")
        else:
            st.markdown("### 🪜 De lo facturado al flujo final")
            # Antes esto restaba TODOS los gastos de TODAS las ventas, y esa
            # resta solo vale si los dos lados cubren el mismo periodo. No lo
            # cubren: de la migración salieron casi todas las ventas pero no
            # todos los gastos -- el propio negocio lo dijo, "antes del
            # sistema es probable que se hayan omitido gastos". Un lado
            # completo menos un lado incompleto da una utilidad que no
            # existe, y encima en el gráfico más visible de la app.
            #
            # Doce meses por defecto. No arregla el dato viejo, pero acota la
            # resta a un tramo donde los dos lados se registraron igual.
            _periodo_c = st.radio(
                "Periodo:", ["Últimos 12 meses", "Este mes", "Todo el histórico"],
                horizontal=True, key="periodo_cascada")
            if _periodo_c == "Este mes":
                _desde_c = _hoy_res.replace(day=1, hour=0, minute=0, second=0,
                                            microsecond=0)
            elif _periodo_c == "Últimos 12 meses":
                _desde_c = (_hoy_res - pd.DateOffset(months=11)).replace(
                    day=1, hour=0, minute=0, second=0, microsecond=0)
            else:
                _desde_c = None

            def _en_periodo_g(g):
                if _desde_c is None:
                    return True
                f = _fecha_gasto_dt(g)
                return bool(f and f >= _desde_c and f <= _hoy_res)

            def _en_periodo_v(v):
                if _desde_c is None:
                    return True
                f = _fecha_venta_dt(v)
                return bool(f and f >= _desde_c and f <= _hoy_res)

            _gastos_c = [g for g in gastos_db if _en_periodo_g(g)]
            _ventas_c = [v for v in ventas_db if _en_periodo_v(v)]

            if _desde_c is None:
                st.caption("⚠️ Con todo el histórico los dos lados de la resta no "
                           "cuadran: de la migración salieron casi todas las ventas "
                           "pero no todos los gastos, así que la utilidad sale más "
                           "alta de lo que fue. Sirve para ver la forma, no la cifra.")
            else:
                st.caption(f"Desde el {_desde_c.strftime('%d/%m/%Y')}. Cada barra baja "
                           f"desde donde quedó la anterior: así se ve en qué punto del "
                           f"camino se queda cada peso.")

            _lab_c = sum(g.get("monto", 0) for g in _gastos_c
                         if str(g.get("categoria_gasto") or "").startswith("LABORATORIO"))
            _oper_c = sum(g.get("monto", 0) for g in _gastos_c
                          if _cat_serie(g.get("categoria_gasto")) is not None
                          and not str(g.get("categoria_gasto") or "").startswith("LABORATORIO"))
            _noop_c = sum(g.get("monto", 0) for g in _gastos_c
                          if str(g.get("categoria_gasto") or "") in CATS_NO_OPERATIVAS)
            _fact_c = sum(int(v.get("total", 0)) for v in _ventas_c)
            pasos = [("Facturado", _fact_c, "total"),
                     ("− Laboratorio", -_lab_c, "resta"),
                     ("Margen bruto", None, "subtotal"),
                     ("− Gastos de operar", -_oper_c, "resta"),
                     ("Utilidad operativa", None, "subtotal"),
                     ("− Retiros, deuda e impuestos", -_noop_c, "resta"),
                     ("Flujo final", None, "subtotal")]
            filas_c, acum = [], 0
            for et, val, tipo in pasos:
                if tipo == "subtotal":
                    filas_c.append({"Paso": et, "Desde": 0, "Hasta": acum,
                                    "Valor": acum, "Tipo": "Subtotal"})
                else:
                    ini = acum; acum += val
                    filas_c.append({"Paso": et, "Desde": min(ini, acum), "Hasta": max(ini, acum),
                                    "Valor": val, "Tipo": "Entrada" if val > 0 else "Salida"})
            df_c = pd.DataFrame(filas_c)
            # Barras horizontales: con los pasos en el eje de abajo, en el
            # teléfono no cabían los nombres y solo quedaban «Facturado» y
            # «Flujo final»; las cinco barras del medio salían sin nombre.
            chart_c = alt.Chart(df_c).mark_bar(size=22).encode(
                # Cada paso con su nombre: sin labelOverlap=False, Vega
                # escondía los que no cabían y las restas salían sin rótulo.
                y=alt.Y("Paso:N", sort=None, title=None,
                        axis=alt.Axis(labelLimit=220, labelOverlap=False)),
                x=alt.X("Desde:Q", title="Pesos", axis=alt.Axis(format=",.0f", tickCount=4)),
                x2=alt.X2("Hasta:Q"),
                color=alt.Color("Tipo:N", title=None,
                                scale=alt.Scale(domain=["Entrada", "Salida", "Subtotal"],
                                                range=["#1baf7a", "#d03b3b", "#2a78d6"]),
                                legend=alt.Legend(orient="top", columns=2)),
                tooltip=[alt.Tooltip("Paso:N"), alt.Tooltip("Valor:Q", format="+,.0f")],
            ).properties(height=alt.Step(36))
            grafica(chart_c)
            with st.container(key="cifras_cascada"):
                c_w1, c_w2, c_w3 = st.columns(3)
            c_w1.metric("📐 Margen bruto", _money(_fact_c - _lab_c),
                        help="Lo facturado menos lo que costó el laboratorio.")
            c_w2.metric("⚙️ Utilidad operativa", _money(_fact_c - _lab_c - _oper_c),
                        help="Lo que deja el negocio después de todo lo que cuesta operarlo.")
            c_w3.metric("💵 Flujo final", _money(_fact_c - _lab_c - _oper_c - _noop_c),
                        help="Después de retiros, deuda e impuestos.")
            if _noop_c:
                st.caption(f"**{_money_md(_noop_c)}** salieron del negocio sin ser costo "
                           f"de operar: retiros del propietario, cuotas de crédito e "
                           f"impuestos. Es la diferencia entre la utilidad operativa y "
                           f"el flujo final.")

    # =================================================================
    # PESTAÑA: GASTOS
    # =================================================================
    with tab_an_gastos:
        if not gastos_db:
            st.info("Todavía no hay gastos registrados.")
        elif not columna_existe("gastos_caja", "categoria_gasto"):
            st.warning("⚠️ Falta la columna `categoria_gasto` en Supabase. "
                       "Corre `migraciones/fase2_categorias.sql` para activar "
                       "el análisis de gastos por categoría.")
        else:
            if _no_contables:
                _sum_nc = sum(g.get("monto", 0) for g in _no_contables)
                st.caption(f"Se excluyen {len(_no_contables)}{pl(len(_no_contables), ' registro(s) marcado(s)')} "
                           f"como «{CATEGORIA_NO_CONTABLE}» por "
                           f"${format_currency_co(_sum_nc)}. Siguen en la base de "
                           f"datos; simplemente no son dinero que salió.")
            if _devoluciones_anul:
                _sum_dv = sum(g.get("monto", 0) for g in _devoluciones_anul)
                st.caption(f"Tampoco cuentan {len(_devoluciones_anul)}{pl(len(_devoluciones_anul), ' devolución(es)')} por "
                           f"facturas anuladas (${format_currency_co(_sum_dv)}): esas "
                           f"ventas ya no están en lo facturado.")
            _fechas = [_fecha_gasto_dt(g) for g in gastos_db]
            _gran = _granularidad(_fechas)
            _ahora = now_co()

            # ---------- B2: qué cambió (va primero: es la pregunta) ----
            act, ant, ini_a, ini_b, dias_c, parcial = _comparar_con_anterior(
                gastos_db, _gran, _ahora)
            _label = "semana" if _gran == "semana" else "mes"
            st.markdown(f"### 🔀 Qué cambió esta {_label}")
            if parcial:
                st.caption(
                    f"La {_label} en curso lleva **{dias_c}{pl(dias_c, ' día(s)')}**, así que se compara "
                    f"contra los **mismos {dias_c}{pl(dias_c, ' día(s)')}** de la anterior "
                    f"(desde el {ini_b.strftime('%d/%m')}). Compararla contra "
                    f"{'una semana completa' if _gran == 'semana' else 'un mes completo'} "
                    f"mostraría una caída que no existe.")
            else:
                st.caption(f"{_label.capitalize()} completa, desde el {ini_a.strftime('%d/%m')}, "
                           f"contra la anterior desde el {ini_b.strftime('%d/%m')}.")

            _cats = sorted(set(act) | set(ant))
            if _cats:
                df_cmp = pd.DataFrame([{
                    "Categoría": c,
                    "Anterior": ant.get(c, 0),
                    "Actual": act.get(c, 0),
                    "Cambio": act.get(c, 0) - ant.get(c, 0),
                } for c in _cats])
                df_cmp = df_cmp[df_cmp[["Anterior", "Actual"]].abs().sum(axis=1) > 0]

            if _cats and len(df_cmp):
                df_cmp = df_cmp.reindex(df_cmp["Cambio"].abs().sort_values(ascending=False).index)
                # Barras divergentes: a la derecha lo que subió, a la
                # izquierda lo que bajó. Azul/rojo son los polos, no
                # series -- por eso no salen de la paleta categórica.
                # height=16 sobre banda de 34 deja el hueco de 2px que pide
                # la guía; pegadas se leen como un bloque continuo. Y
                # labelLimit generoso: los nombres de categoría son largos
                # y Vega prefiere descartarlos antes que truncarlos.
                chart_cmp = alt.Chart(df_cmp).mark_bar(size=16).encode(
                    x=alt.X("Cambio:Q", title=f"Diferencia contra la {_label} anterior ($)"),
                    y=alt.Y("Categoría:N", sort=None, title=None,
                            scale=alt.Scale(paddingInner=0.3),
                            axis=alt.Axis(labelLimit=220, labelFontSize=11)),
                    color=alt.condition(alt.datum.Cambio > 0,
                                        alt.value("#d03b3b"), alt.value("#2a78d6")),
                    tooltip=[alt.Tooltip("Categoría:N"),
                             alt.Tooltip("Anterior:Q", format=",.0f"),
                             alt.Tooltip("Actual:Q", format=",.0f"),
                             alt.Tooltip("Cambio:Q", format="+,.0f")],
                ).properties(height=max(140, 34 * len(df_cmp)))
                grafica(chart_cmp)
                st.caption("🔴 subió · 🔵 bajó — respecto al mismo tramo del periodo anterior.")
                # La tabla acompaña siempre al gráfico: con siete series
                # hay colores por debajo de contraste 3:1, así que la
                # cifra exacta tiene que estar disponible en texto.
                with st.expander("Ver cifras exactas"):
                    st.dataframe(
                        df_cmp.style.format({c: lambda x: f"${format_currency_co(x)}"
                                             for c in ("Anterior", "Actual", "Cambio")}),
                        use_container_width=True, hide_index=True)
            else:
                st.info(f"Todavía no hay gastos en esta {_label} ni en la anterior.")

            st.divider()

            # ---------- B1: evolución por categoría ----------
            st.markdown(f"### 📊 Evolución del gasto operativo por {_label}")
            st.caption("Excluye retiros del propietario, cuotas de crédito e impuestos: "
                       "no son costo de operar y distorsionarían la tendencia.")
            filas_ev = []
            for g in gastos_db:
                f = _fecha_gasto_dt(g)
                serie = _cat_serie(g.get("categoria_gasto"))
                if f and serie:
                    filas_ev.append({"Periodo": _etiqueta_periodo(f, _gran),
                                     "Categoría": serie, "Monto": g.get("monto", 0)})
            if filas_ev:
                df_ev = (pd.DataFrame(filas_ev).groupby(["Periodo", "Categoría"], as_index=False)
                         .sum().sort_values("Periodo"))
                # La tabla se arma con la clave (ordena bien) y se traduce
                # al final; la gráfica, ya traducida y en el orden de la clave.
                _tabla_ev = (df_ev.pivot(index="Periodo", columns="Categoría", values="Monto")
                             .rename(index=_nombre_periodo))
                df_ev = df_ev.assign(Periodo=df_ev["Periodo"].map(_nombre_periodo))
                orden = [c for c in CATS_GRAFICO + [CAT_OTROS]
                         if c in set(df_ev["Categoría"])]
                # El borde blanco separa los segmentos apilados: sin él,
                # dos categorías de tono parecido se leen como una sola.
                chart_ev = alt.Chart(df_ev).mark_bar(
                    size=26, stroke="white", strokeWidth=1).encode(
                    x=alt.X("Periodo:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Monto:Q", title="Gasto operativo ($)", stack=True),
                    color=alt.Color("Categoría:N", sort=orden, title="Categoría",
                                    scale=alt.Scale(domain=orden,
                                                    range=COLORES_SERIE[:len(orden)])),
                    order=alt.Order("Categoría:N", sort="ascending"),
                    tooltip=[alt.Tooltip("Periodo:N"), alt.Tooltip("Categoría:N"),
                             alt.Tooltip("Monto:Q", format=",.0f")],
                ).properties(height=340)
                grafica(chart_ev)
                with st.expander("Ver cifras exactas"):
                    st.dataframe(
                        _tabla_ev
                             .fillna(0).reindex(columns=orden)
                             .style.format(lambda x: f"${format_currency_co(x)}"),
                        use_container_width=True)
            else:
                st.info("No hay gastos operativos clasificados todavía.")

            st.divider()

            # ---------- B4: proveedores ----------
            st.markdown("### 🏭 A qué proveedores les pagas más")
            _prov = {}
            for g in gastos_db:
                if str(g.get("categoria_gasto") or "").startswith("LABORATORIO"):
                    d = str(g.get("descripcion", "")).upper()
                    d = re.sub(r"^(PAGO|ABONO A?|COMPRA)\s+", "", d).strip()
                    d = re.sub(r"\s+", " ", d)[:28] or "(sin descripción)"
                    _prov[d] = _prov.get(d, 0) + g.get("monto", 0)
            if _prov:
                df_p = (pd.DataFrame([{"Proveedor": k, "Monto": v} for k, v in _prov.items()])
                        .nlargest(10, "Monto"))
                chart_p = alt.Chart(df_p).mark_bar(size=20, color="#2a78d6").encode(
                    x=alt.X("Monto:Q", title="Pagado ($)"),
                    y=alt.Y("Proveedor:N", sort="-x", title=None,
                            scale=alt.Scale(paddingInner=0.3)),
                    tooltip=[alt.Tooltip("Proveedor:N"), alt.Tooltip("Monto:Q", format=",.0f")],
                ).properties(height=max(160, 38 * len(df_p)))
                grafica(chart_p)
                st.caption("Agrupado por descripción, quitando los prefijos «PAGO», «ABONO» "
                           "y «COMPRA». Laboratorio es tu mayor categoría de gasto.")
            else:
                st.info("No hay gastos clasificados como laboratorio o proveedores.")

            st.divider()

            # ---------- B5: diario vs mensual ----------
            st.markdown(f"### ⚖️ Carga fija contra operación, por {_label}")
            filas_dm = []
            for g in gastos_db:
                f = _fecha_gasto_dt(g)
                if f:
                    filas_dm.append({"Periodo": _etiqueta_periodo(f, _gran),
                                     "Tipo": "Mensual (carga fija)" if _es_gasto_mensual(g)
                                             else "Diario (operación)",
                                     "Monto": g.get("monto", 0)})
            if filas_dm:
                df_dm = (pd.DataFrame(filas_dm).groupby(["Periodo", "Tipo"], as_index=False)
                         .sum().sort_values("Periodo"))
                df_dm = df_dm.assign(Periodo=df_dm["Periodo"].map(_nombre_periodo))
                chart_dm = alt.Chart(df_dm).mark_line(point=True, strokeWidth=2).encode(
                    x=alt.X("Periodo:N", title=None, sort=None, axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Monto:Q", title="Gasto ($)"),
                    color=alt.Color("Tipo:N", title=None,
                                    scale=alt.Scale(domain=["Diario (operación)", "Mensual (carga fija)"],
                                                    range=["#2a78d6", "#eb6834"])),
                    tooltip=[alt.Tooltip("Periodo:N"), alt.Tooltip("Tipo:N"),
                             alt.Tooltip("Monto:Q", format=",.0f")],
                ).properties(height=300)
                grafica(chart_dm)
                st.caption("Si la carga fija crece más rápido que la operación, el punto de "
                           "equilibrio sube aunque las ventas no cambien.")

    # =================================================================
    # PESTAÑA: LAS CUENTAS (gasto mensual clasificado y personal)
    # =================================================================
    # La pestaña de Gastos responde "cómo va la cosa": qué cambió, si la
    # tendencia sube, a quién le pagas más. Esta responde otra pregunta,
    # la de sentarse a mirar las cuentas: cuánto fue exactamente la nómina
    # en julio. Eso es una tabla, no un gráfico -- de un apilado no se lee
    # una cifra. Y a diferencia del gráfico de evolución, aquí NO se
    # agrupa nada en OTROS ni se esconden los retiros: la pregunta es en
    # qué se va la plata, y responderla escondiendo cuatro categorías
    # sería no responderla.
    with tab_an_mensual:
        if not gastos_db:
            st.info("Todavía no hay gastos registrados.")
        elif not columna_existe("gastos_caja", "categoria_gasto"):
            st.warning("⚠️ Falta la columna `categoria_gasto` en Supabase. "
                       "Corre `migraciones/fase2_categorias.sql`.")
        else:
            _hoy_m = now_co()
            n_meses = st.slider("Meses a mostrar", min_value=3, max_value=24, value=12,
                                key="meses_gasto_mensual")
            _desde_m = (_hoy_m - pd.DateOffset(months=n_meses - 1)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0)

            filas_m = []
            for g in gastos_db:
                f = _fecha_gasto_dt(g)
                if not f or f < _desde_m or f > _hoy_m:
                    continue
                filas_m.append({"Mes": f.strftime("%Y-%m"),
                                "Categoría": str(g.get("categoria_gasto")
                                                 or CATEGORIA_POR_DEFECTO),
                                "Monto": g.get("monto", 0)})

            if not filas_m:
                st.info(f"No hay gastos en los últimos {n_meses} meses.")
            else:
                df_m = pd.DataFrame(filas_m)
                meses_orden = sorted(df_m["Mes"].unique())
                total_periodo = df_m["Monto"].sum()
                _oper_m = df_m[~df_m["Categoría"].isin(CATS_NO_OPERATIVAS)]["Monto"].sum()
                _noop_m = total_periodo - _oper_m

                with st.container(key="cifras_cuentas"):
                    mm1, mm2, mm3 = st.columns(3)
                mm1.metric("💸 Costo de operar", _money(_oper_m),
                           help="Todo lo que cuesta tener la óptica abierta.")
                mm2.metric("🏦 Retiros y deudas", _money(_noop_m),
                           help="Sale del negocio, pero no es costo de operar.")
                # Con un solo mes el promedio es el mismo número repetido:
                # ocupa un hueco sin decir nada. Ahí sirve más saber cuántos
                # movimientos hubo.
                if len(meses_orden) > 1:
                    mm3.metric("📊 Promedio mensual", _money(_oper_m / len(meses_orden)),
                               help=f"Costo de operar repartido entre los "
                                    f"{len(meses_orden)} meses con datos.")
                else:
                    mm3.metric("🧾 Movimientos", f"{len(df_m)}",
                               help="Gastos registrados en el periodo.")

                def _tabla_mes(categorias, titulo, nota):
                    """Categorías en filas, meses en columnas, con total y peso."""
                    sub = df_m[df_m["Categoría"].isin(categorias)]
                    if sub.empty:
                        return 0
                    piv = (sub.pivot_table(index="Categoría", columns="Mes",
                                           values="Monto", aggfunc="sum")
                              .reindex(columns=meses_orden).fillna(0))
                    piv["TOTAL"] = piv.sum(axis=1)
                    piv = piv.sort_values("TOTAL", ascending=False)
                    # El peso se calcula sobre el gasto TOTAL del periodo, no
                    # sobre el de la tabla: si cada bloque sumara 100% por su
                    # cuenta, los dos porcentajes no se podrían comparar.
                    piv["% del gasto"] = piv["TOTAL"] / total_periodo * 100
                    fila_total = piv.sum(numeric_only=True)
                    fila_total["% del gasto"] = piv["TOTAL"].sum() / total_periodo * 100
                    piv.loc["TOTAL"] = fila_total
                    st.markdown(f"#### {titulo}")
                    st.caption(nota)
                    # Un mes sin gasto en una categoría se deja en blanco y
                    # no como "$0": con catorce columnas, una rejilla llena
                    # de ceros esconde las cifras que sí importan.
                    def _celda(x):
                        return "" if not x else f"${format_currency_co(x)}"
                    # Las columnas, con el nombre del mes («nov 2026») y no
                    # «2026-11»; el orden ya viene de la clave.
                    _vista = piv.rename(columns={m: _nombre_periodo(m) for m in meses_orden})
                    fmt = {_nombre_periodo(c): _celda for c in meses_orden}
                    fmt["TOTAL"] = _celda
                    fmt["% del gasto"] = porcentaje
                    st.dataframe(_vista.style.format(fmt), use_container_width=True)
                    return piv.loc["TOTAL", "TOTAL"]

                _cats_oper = [c for c in df_m["Categoría"].unique()
                              if c not in CATS_NO_OPERATIVAS]
                _tabla_mes(_cats_oper, "🏪 Lo que cuesta operar",
                           "Ordenado de mayor a menor. La columna del final dice "
                           "cuánto pesa cada categoría sobre TODO lo que salió, "
                           "operativo y no operativo, para que los dos bloques "
                           "se puedan comparar entre sí.")

                if _noop_m:
                    st.markdown("")
                    _tabla_mes(CATS_NO_OPERATIVAS, "🏦 Sale del negocio, pero no es costo de operar",
                               "Repartir utilidad, pagar deuda y pagar impuestos no es "
                               "el precio de tener la óptica abierta. Mezclarlo con lo "
                               "de arriba haría creer que operar cuesta más de lo que "
                               "cuesta.")

                st.divider()

                # ---------- ranking de un mes ----------
                mes_sel = st.selectbox("Ver el detalle de un mes", meses_orden[::-1],
                                       format_func=nombre_mes, key="mes_detalle_gasto")
                df_mes = (df_m[df_m["Mes"] == mes_sel]
                          .groupby("Categoría", as_index=False)["Monto"].sum()
                          .sort_values("Monto", ascending=False))
                if not df_mes.empty:
                    st.markdown(f"### 🔎 En qué se fue la plata en {nombre_mes(mes_sel).lower()}")
                    # Barras horizontales y de un solo color: aquí la pregunta
                    # es el tamaño y el orden, no de quién es cada barra --
                    # el nombre va escrito al lado. Pintar catorce colores
                    # distintos añadiría ruido sin añadir información.
                    orden_mes = list(df_mes["Categoría"])
                    chart_mes = alt.Chart(df_mes).mark_bar(
                        size=20, cornerRadiusTopRight=4, cornerRadiusBottomRight=4,
                        color="#2a78d6"
                    ).encode(
                        y=alt.Y("Categoría:N", sort=orden_mes, title=None,
                                scale=alt.Scale(paddingInner=0.3)),
                        x=alt.X("Monto:Q", title="Gasto del mes ($)",
                                axis=alt.Axis(format=",.0f", tickCount=5)),
                        tooltip=[alt.Tooltip("Categoría:N"),
                                 alt.Tooltip("Monto:Q", format=",.0f")],
                    ).properties(height=max(160, 38 * len(df_mes)))
                    grafica(chart_mes)
                    _top = df_mes.iloc[0]
                    _tot_mes = df_mes["Monto"].sum()
                    st.caption(f"El mayor gasto de {nombre_mes(mes_sel).lower()} fue **{_top['Categoría']}** "
                               f"con {_money_md(_top['Monto'])}, el "
                               f"**{porcentaje(_top['Monto'] / _tot_mes * 100)}** de "
                               f"{_money_md(_tot_mes)}.")

                    _sin_clas = df_mes[df_mes["Categoría"] == CATEGORIA_POR_DEFECTO]
                    if not _sin_clas.empty:
                        st.caption(f"⚠️ {_money_md(_sin_clas.iloc[0]['Monto'])} de ese mes "
                                   f"están sin clasificar. Puedes corregirlos en "
                                   f"Caja → Corregir Gastos Recientes.")



    # =================================================================
    # PESTAÑA: NÓMINA
    # =================================================================
    # Estaba dentro de "Las cuentas", debajo de las tablas de categorías.
    # Es una pregunta propia -- cuánto le pago a cada uno -- y merece su
    # sitio en vez de estar al final de otra pantalla.
    with tab_an_nomina:
        if not gastos_db:
            st.info("Todavía no hay gastos registrados.")
        elif not columna_existe("gastos_caja", "categoria_gasto"):
            st.warning("⚠️ Falta la columna `categoria_gasto` en Supabase. "
                       "Corre `migraciones/fase2_categorias.sql`.")
        else:
            _hoy_m = now_co()
            n_meses = st.slider("Meses a mostrar", min_value=3, max_value=24, value=12,
                                key="meses_nomina")
            _desde_m = (_hoy_m - pd.DateOffset(months=n_meses - 1)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0)
            # ---------- costo de personal, por persona ----------
            # La tabla de arriba dice que NOMINA fueron X pesos. Esto
            # dice de quién. Incluye honorarios porque un optómetra
            # externo también es costo de personal aunque no sea
            # nómina; lo que NO incluye son los retiros del dueño, que
            # siguen siendo reparto de utilidad y no sueldo.
            st.markdown("### 👥 A quién le pagas")
            solo_sistema = st.toggle(
                "Solo lo registrado en el sistema", value=True,
                key="personal_solo_sistema",
                help="Lo anterior a la app viene de una migración donde "
                     "es probable que falten gastos. Actívalo para no "
                     "sacar conclusiones de datos incompletos.")

            # Respeta el mismo "Meses a mostrar" de arriba: un solo
            # control para toda la pestaña. Si esta tabla ignorara el
            # selector, dos tablas de la misma pantalla estarían
            # hablando de periodos distintos sin decirlo.
            base_p = [g for g in gastos_db
                      if str(g.get("categoria_gasto") or "")
                      in CATS_PERSONAL + [CAT_ARRIENDO_APTO]]
            if solo_sistema:
                base_p = [g for g in base_p if _registrado_en_sistema(g)]

            filas_p = []
            _hubo_arriendo_apto = False
            for g in base_p:
                f = _fecha_gasto_dt(g)
                if not f or f < _desde_m or f > _hoy_m:
                    continue
                _cat_g = str(g.get("categoria_gasto") or "")
                _base = {"Mes": f.strftime("%Y-%m"),
                         "Categoría": _cat_g,
                         "Concepto": str(g.get("descripcion") or ""),
                         "Fecha": f.strftime("%d/%m/%Y")}
                if _cat_g == CAT_ARRIENDO_APTO:
                    # Un solo gasto, dos filas de media: el dinero sale
                    # una vez (y así está registrado), pero el costo es
                    # de los dos. La mitad se calcula sobre el monto
                    # guardado, no se teclea, para que no haya dos
                    # cifras que puedan dejar de cuadrar.
                    _hubo_arriendo_apto = True
                    _mitad = float(g.get("monto") or 0) / 2
                    for _quien in REPARTO_ARRIENDO_APTO:
                        filas_p.append({**_base, "Persona": _quien,
                                        "Monto": _mitad,
                                        "Concepto": _base["Concepto"] + " (mitad)"})
                    continue
                filas_p.append({**_base,
                                "Persona": _persona_gasto(g.get("descripcion")),
                                "Monto": g.get("monto", 0)})

            if not filas_p:
                st.info("No hay gastos de personal registrados en la app "
                        "todavía. Quita el filtro para ver el histórico.")
            else:
                df_p = pd.DataFrame(filas_p)
                meses_p = sorted(df_p["Mes"].unique())
                total_p = df_p["Monto"].sum()
                st.caption(f"{len(df_p)} {'pago' if len(df_p) == 1 else 'pagos'} entre "
                           f"{nombre_mes(meses_p[0]).lower()} y {nombre_mes(meses_p[-1]).lower()}, "
                           f"por {_money_md(total_p)} en total.")

                piv_p = (df_p.pivot_table(index="Persona", columns="Mes",
                                          values="Monto", aggfunc="sum")
                             .reindex(columns=meses_p).fillna(0))
                piv_p["TOTAL"] = piv_p.sum(axis=1)
                piv_p = piv_p.sort_values("TOTAL", ascending=False)
                piv_p["% del personal"] = piv_p["TOTAL"] / total_p * 100
                # Nómina y honorarios no son lo mismo: la primera se paga
                # esté como esté el mes, los segundos solo si hubo
                # consultas. Meterlos en la misma cifra hace creer que el
                # costo fijo de personal es mayor de lo que es.
                def _vinculo(persona):
                    # La seguridad social va en la tabla porque es costo
                    # de tener personal, pero no es una persona: dejarla
                    # como "Nómina" la haría parecer un empleado más.
                    if persona == "SEGURIDAD SOCIAL":
                        return "Aporte de ley"
                    cats = set(df_p[df_p["Persona"] == persona]["Categoría"])
                    tiene_nom = "NOMINA" in cats
                    tiene_hon = any(c.startswith("HONORARIOS") for c in cats)
                    if tiene_nom and tiene_hon:
                        return "Mixto"
                    if tiene_hon:
                        return "Por consulta o turno"
                    return "Nómina"
                piv_p.insert(0, "Vínculo",
                             [_vinculo(i) for i in piv_p.index])
                _ft = piv_p.sum(numeric_only=True)
                _ft["% del personal"] = 100.0
                _ft["Vínculo"] = ""
                piv_p.loc["TOTAL"] = _ft
                def _celda_p(x):
                    return "" if not x else f"${format_currency_co(x)}"
                _fmt_p = {_nombre_periodo(c): _celda_p for c in meses_p}
                _fmt_p["TOTAL"] = _celda_p
                _fmt_p["% del personal"] = porcentaje
                st.dataframe(piv_p.rename(columns={m: _nombre_periodo(m) for m in meses_p})
                             .style.format(_fmt_p), use_container_width=True)

                _fijo = df_p[df_p["Categoría"] == "NOMINA"]["Monto"].sum()
                _var = total_p - _fijo
                if _fijo and _var:
                    st.caption(f"De ese total, {_money_md(_fijo)} son nómina "
                               f"-- se paga vaya como vaya el mes -- y "
                               f"{_money_md(_var)} son honorarios por consulta "
                               f"o turno, que solo se pagan si hubo trabajo.")

                if PERSONA_COMPARTIDA in piv_p.index:
                    _comp = piv_p.loc[PERSONA_COMPARTIDA, "TOTAL"]
                    st.caption(f"⚠️ {_money_md(_comp)} están en registros que "
                               f"nombran a los dos («nelson y rosa», «rosa30 "
                               f"nelson30»). No los reparto entre ellos porque "
                               f"la descripción no dice cuánto fue de cada uno: "
                               f"inventar un 50/50 daría dos cifras falsas en "
                               f"vez de una verdadera. Si separas esos pagos al "
                               f"registrarlos, esta fila desaparece sola.")
                if _hubo_arriendo_apto:
                    st.caption(
                        f"🏠 El **arriendo del apartamento** va repartido mitad y "
                        f"mitad entre {' y '.join(REPARTO_ARRIENDO_APTO).title()}: "
                        f"es un solo gasto, registrado una sola vez, pero el costo "
                        f"es de los dos. No es dinero que se les entregue a ellos.")
                if PERSONA_SIN_ID in piv_p.index:
                    st.caption(f"{_money_md(piv_p.loc[PERSONA_SIN_ID, 'TOTAL'])} "
                               f"en pagos cuya descripción no nombra a nadie.")

                # ---------- todo el equipo a la vez ----------
                # La tabla de arriba da las cifras exactas; esto da la
                # forma: quién sube, quién baja, quién es estable. Son
                # dos preguntas distintas y ninguna sustituye a la otra.
                _rank = [i for i in piv_p.index if i != "TOTAL"]
                # Máximo seis series con color propio: a partir de ahí
                # el color deja de identificar y estorba. El resto se
                # junta en OTROS, que no es una persona -- es el resto.
                _top6 = _rank[:6]
                _hay_otros = len(_rank) > 6
                df_eq = df_p.copy()
                df_eq["Serie"] = df_eq["Persona"].apply(
                    lambda x: x if x in _top6 else "OTROS")
                df_eq = (df_eq.groupby(["Mes", "Serie"], as_index=False)["Monto"].sum()
                         .rename(columns={"Monto": "Pagado"}).sort_values("Mes"))
                df_eq["Mes"] = df_eq["Mes"].map(_nombre_periodo)
                _dom = _top6 + (["OTROS"] if _hay_otros else [])
                _rango = COLORES_SERIE[:len(_dom)]
                if len(meses_p) > 1:
                    st.markdown("#### 📈 Cómo evoluciona cada uno")
                    chart_eq = alt.Chart(df_eq).mark_line(
                        point=alt.OverlayMarkDef(size=60, filled=True), strokeWidth=2
                    ).encode(
                        x=alt.X("Mes:N", title=None, sort=None,
                                axis=alt.Axis(labelAngle=-45)),
                        y=alt.Y("Pagado:Q", title="Pagado ($)",
                                axis=alt.Axis(format=",.0f", tickCount=5)),
                        color=alt.Color("Serie:N", title=None,
                                        scale=alt.Scale(domain=_dom, range=_rango),
                                        legend=alt.Legend(orient="top", columns=3)),
                        tooltip=[alt.Tooltip("Mes:N"), alt.Tooltip("Serie:N", title="Persona"),
                                 alt.Tooltip("Pagado:Q", format=",.0f")],
                    ).properties(height=300)
                    grafica(chart_eq)
                    st.caption("El color va con la persona, no con su puesto en el "
                               "ranking: si un mes cambia el orden, las líneas no "
                               "se repintan.")
                else:
                    st.markdown("#### 📊 Lo pagado a cada uno")
                    chart_eq = alt.Chart(df_eq).mark_bar(
                        size=30, cornerRadiusTopLeft=4, cornerRadiusTopRight=4
                    ).encode(
                        x=alt.X("Serie:N", sort=_dom, title=None,
                                axis=alt.Axis(labelAngle=-30)),
                        y=alt.Y("Pagado:Q", title="Pagado ($)",
                                axis=alt.Axis(format=",.0f", tickCount=5)),
                        color=alt.Color("Serie:N", sort=_dom, legend=None,
                                        scale=alt.Scale(domain=_dom, range=_rango)),
                        tooltip=[alt.Tooltip("Serie:N", title="Persona"),
                                 alt.Tooltip("Pagado:Q", format=",.0f")],
                    ).properties(height=280)
                    grafica(chart_eq)
                    st.caption("Con un solo mes de datos no hay evolución que mostrar. "
                               "Cuando haya dos o más, esto pasa a ser un gráfico de "
                               "líneas con la trayectoria de cada uno.")

                st.divider()

                # ---------- una persona ----------
                _personas = [i for i in piv_p.index if i != "TOTAL"]
                persona_sel = st.selectbox("Ver el detalle de una persona",
                                           _personas, key="persona_detalle")
                df_uno = df_p[df_p["Persona"] == persona_sel]
                _tot_uno = df_uno["Monto"].sum()

                with st.container(key="cifras_persona"):
                    pu1, pu2, pu3 = st.columns(3)
                pu1.metric("💰 Total", _money(_tot_uno))
                pu2.metric("🧾 Pagos", f"{len(df_uno)}")
                pu3.metric("📅 Promedio por mes",
                           _money(_tot_uno / max(1, df_uno['Mes'].nunique())))

                df_uno_mes = (df_uno.groupby("Mes", as_index=False)["Monto"].sum()
                                    .sort_values("Mes"))
                df_uno_mes["Mes"] = df_uno_mes["Mes"].map(_nombre_periodo)
                if len(df_uno_mes) > 1:
                    # Una sola serie: un color, sin leyenda. El título ya
                    # dice de quién es.
                    chart_uno = alt.Chart(df_uno_mes).mark_bar(
                        size=30, cornerRadiusTopLeft=4, cornerRadiusTopRight=4,
                        color="#2a78d6"
                    ).encode(
                        x=alt.X("Mes:N", title=None, sort=None,
                                axis=alt.Axis(labelAngle=0)),
                        y=alt.Y("Monto:Q", title="Pagado ($)",
                                axis=alt.Axis(format=",.0f", tickCount=5)),
                        tooltip=[alt.Tooltip("Mes:N"),
                                 alt.Tooltip("Monto:Q", format=",.0f")],
                    ).properties(height=240)
                    grafica(chart_uno)

                with st.expander(f"Ver los {len(df_uno)} pagos de {persona_sel}" if len(df_uno) != 1
                                 else f"Ver el pago de {persona_sel}"):
                    st.dataframe(
                        df_uno.sort_values("Mes", ascending=False)[
                            ["Fecha", "Concepto", "Monto"]]
                            .style.format({"Monto": _celda_p}),
                        use_container_width=True, hide_index=True)

    # =================================================================
    # PESTAÑA: VENTAS
    # =================================================================
    with tab_an_ventas:
      if ventas_db:
        df_dash = pd.DataFrame(ventas_db)
        # format='ISO8601' + errors='coerce': la tabla mezcla fechas de
        # facturas nuevas (con microsegundos, ej. "...T10:23:45.123456-05:00")
        # con fechas migradas del histórico (sin microsegundos, ej.
        # "...T00:00:00-05:00"). Sin 'ISO8601', pandas infiere un formato
        # fijo del primer valor y revienta al toparse con el otro formato,
        # aunque ambos sean ISO8601 perfectamente válidos. 'coerce' además
        # evita que una fecha vacía/corrupta tumbe todo el módulo.
        df_dash['fecha_venta'] = pd.to_datetime(
            df_dash['fecha_venta'], format='ISO8601', errors='coerce', utc=True)
        filas_antes = len(df_dash)
        df_dash = df_dash.dropna(subset=['fecha_venta'])
        if len(df_dash) < filas_antes:
            st.caption(f"⚠️ Se omitieron {filas_antes - len(df_dash)}{pl(filas_antes - len(df_dash), ' registro(s)')} "
                       f"con fecha inválida en el análisis.")
        # Se convierte explícitamente a hora Colombia antes de extraer
        # mes/día: Postgres normaliza timestamptz a UTC al devolverlo, así
        # que sin esta conversión, ventas de la noche cerca de fin de mes
        # o fin de día podían agruparse en el mes/día siguiente por error
        # (el mismo problema que ya se corrigió en Cuadre de Caja).
        df_dash['fecha_venta'] = df_dash['fecha_venta'].dt.tz_convert(timezone(timedelta(hours=-5)))
        df_dash['mes_anio'] = df_dash['fecha_venta'].dt.strftime('%Y-%m')

        # Las filas migradas del histórico pueden no traer todas las
        # columnas. Sin esto, un solo registro antiguo sin 'abono' tumba
        # el módulo entero con un KeyError al calcular lo recaudado.
        for _col, _defecto in (("abono", 0), ("total", 0), ("saldo", 0), ("numero_factura", "")):
            if _col not in df_dash.columns:
                df_dash[_col] = _defecto
            else:
                df_dash[_col] = df_dash[_col].fillna(_defecto)

        # Fechas futuras: el histórico migrado trae facturas fechadas
        # DESPUÉS de hoy (errores de tecleo del Excel original). Antes solo
        # se excluían del selector de meses, así que seguían sumando en el
        # total global, en el ticket promedio y en la cartera. Se descartan
        # aquí, una sola vez, y así quedan fuera de todos los cálculos.
        _ahora = now_co()
        _futuras = df_dash[df_dash['fecha_venta'] > _ahora]
        if len(_futuras):
            df_dash = df_dash[df_dash['fecha_venta'] <= _ahora]
            _ejemplos = ", ".join(
                f"{r['numero_factura']} ({r['fecha_venta'].strftime('%d/%m/%Y')})"
                for _, r in _futuras.head(3).iterrows())
            st.warning(
                f"⚠️ **{len(_futuras)}{pl(len(_futuras), ' factura(s)')} con fecha futura** {'quedó' if len(_futuras) == 1 else 'quedaron'} fuera del análisis "
                f"por valor de ${format_currency_co(int(_futuras['total'].sum()))}. "
                f"Una venta no puede ser de un día que no ha llegado: son datos corruptos "
                f"heredados de la migración y conviene corregirlos en la base. "
                f"Ejemplos: {_ejemplos}.")
        
        # La cartera contaba TODO el histórico y daba $300 millones, con el
        # 98% en el tramo de más de 90 días. No es que no cobres: es que las
        # facturas migradas entraron con su saldo original y sin los pagos
        # que se hicieron después, así que figuran eternamente pendientes.
        # En agosto, facturando por la app, solo 7 de 70 quedan con saldo.
        # Sumar las dos cosas convierte una cifra de gestión en un número
        # que no significa nada.
        #
        # Se distinguen por la hora: las migradas entraron con la fecha a
        # secas y quedaron a medianoche; las de la app llevan la hora real.
        _hora_v = df_dash['fecha_venta'].dt
        df_dash['_del_sistema'] = ~((_hora_v.hour == 0) & (_hora_v.minute == 0)
                                    & (_hora_v.second == 0))
        df_sistema = df_dash[df_dash['_del_sistema']]
        total_cartera_pendiente = df_sistema['saldo'].sum()
        _cartera_migrada = df_dash.loc[~df_dash['_del_sistema'], 'saldo'].sum()
        
        mes_actual_str = hoy_an.strftime("%Y-%m")
        # Salvaguarda: las filas con fecha futura ya se descartan más
        # arriba, pero el dato migrado ha demostrado traer fechas
        # imposibles -- facturas de noviembre de 2026 vistas en agosto --
        # pese a que se dieran por corregidas.
        meses_disponibles = sorted(
            (m for m in df_dash['mes_anio'].unique() if m <= mes_actual_str),
            reverse=True)

        # El mes en curso arriba y visible, no escondido en un desplegable:
        # es lo que se viene a mirar. El selector queda encima por si se
        # quiere otro mes.
        if meses_disponibles:
            _idx_actual = (meses_disponibles.index(mes_actual_str)
                           if mes_actual_str in meses_disponibles else 0)
            mes_sel = st.selectbox("Mes a ver:", meses_disponibles,
                                   index=_idx_actual, format_func=nombre_mes,
                                   key="mes_ventas_sel")
            df_filtered = df_dash[df_dash['mes_anio'] == mes_sel]
            total_facturado_m = df_filtered['total'].sum()
            total_cobrado_m = df_filtered['abono'].sum()

            st.markdown(f"### 🎯 Ventas de {nombre_mes(mes_sel)}")
            with st.container(key="cifras_ventas_mes"):
                m1, m2, m3 = st.columns(3)
            m1.metric("🧾 Facturado", f"${format_currency_co(total_facturado_m)}")
            m2.metric("✅ Recaudado", f"${format_currency_co(total_cobrado_m)}")
            m3.metric("⏳ Por cobrar del mes",
                      _money(total_facturado_m - total_cobrado_m))

            # Ticket promedio separado: un estuche de $8.000 y unas
            # progresivas de $900.000 promediados no informan de nada.
            df_gafas = df_filtered[~df_filtered['numero_factura'].apply(_es_venta_menor)]
            df_menor = df_filtered[df_filtered['numero_factura'].apply(_es_venta_menor)]
            with st.container(key="cifras_ventas_mes2"):
                t1, t2, t3 = st.columns(3)
            t1.metric("👓 Ticket promedio gafas",
                      f"${format_currency_co(df_gafas['total'].mean() if len(df_gafas) else 0)}",
                      help=f"{len(df_gafas)}{pl(len(df_gafas), ' factura(s)')} de gafas en el mes.")
            t2.metric("🧦 Ticket venta menor",
                      f"${format_currency_co(df_menor['total'].mean() if len(df_menor) else 0)}",
                      help=f"{len(df_menor)}{pl(len(df_menor), ' venta(s) menor(es)')} en el mes.")
            t3.metric("🧮 N° de facturas", f"{len(df_filtered)}")

            st.divider()

        if True:
            # Doce meses y no todo el histórico: el total de seis años no
            # es una cifra de gestión, es un dato de archivo, y mezclado con
            # el resto hacía parecer que la óptica factura mil seiscientos
            # millones al año.
            _desde_anual = (hoy_an - pd.DateOffset(months=11)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0)
            df_anual = df_dash[(df_dash['fecha_venta'] >= _desde_anual)
                               & (df_dash['fecha_venta'] <= hoy_an)]
            total_facturado = df_anual['total'].sum()
            total_cobrado = df_anual['abono'].sum()
            total_facturas = len(df_anual)
            st.markdown("### 📆 Los últimos 12 meses")
            with st.container(key="cifras_ventas_tot"):
                m1, m2, m3, m4 = st.columns(4)
            m1.metric("🧾 Facturado", f"${format_currency_co(total_facturado)}")
            m2.metric("✅ Recaudado", f"${format_currency_co(total_cobrado)}")
            m3.metric("⏳ Cartera", _money(total_cartera_pendiente),
                      help="Solo de facturas emitidas por la app. Las migradas "
                           "figuran pendientes para siempre porque entraron sin "
                           "los pagos posteriores.")
            m4.metric("🧮 N° de facturas", f"{total_facturas}")
            if total_facturado:
                st.caption(f"Recaudas el **{porcentaje(total_cobrado / total_facturado * 100)}** de lo "
                           f"que facturas. El resto financia al cliente con tu propio flujo.")
            if _cartera_migrada:
                st.caption(f"Aparte hay {_money_md(_cartera_migrada)} de saldo en facturas "
                           f"migradas. No se cuentan como cartera: entraron sin los "
                           f"pagos que se hicieron después, así que figuran pendientes "
                           f"aunque se hayan cobrado.")

            st.divider()
            # =============================================================
            # FASE C -- cartera y mezcla de venta
            # =============================================================
            # Se mira solo el ultimo ano: la historia migrada llega a 2019
            # y con 60 periodos las lineas se vuelven ilegibles. La cartera
            # (mas abajo) si usa todo el historico, porque una factura de
            # hace dos anos sigue siendo plata por cobrar.
            # Se ancla al primer día del mes, no a "hoy menos 11 meses":
            # si no, el periodo más viejo sale a medias y el gráfico
            # arranca con una caída falsa.
            _desde_12 = (hoy_an - pd.DateOffset(months=11)).replace(
                day=1, hour=0, minute=0, second=0, microsecond=0)
            df_12 = df_dash[
                (df_dash['fecha_venta'] >= _desde_12) &
                (df_dash['fecha_venta'] <= hoy_an)
            ].copy()
            _gran_v = _granularidad(list(df_12['fecha_venta']))
            _lab_v = "semana" if _gran_v == "semana" else "mes"
            df_12['_periodo'] = df_12['fecha_venta'].apply(
                lambda d: _etiqueta_periodo(d, _gran_v))

            st.markdown(f"### 💰 Facturado y recaudado por {_lab_v}")
            st.caption("La distancia entre las dos líneas **es** la cartera del periodo: "
                       "lo que vendiste pero todavía no entró en caja.")
            _fr = (df_12.groupby('_periodo')[['total', 'abono']].sum()
                   .reset_index().sort_values('_periodo'))
            _fr['_periodo'] = _fr['_periodo'].map(_nombre_periodo)
            df_fr = (_fr.rename(columns={'_periodo': 'Periodo', 'total': 'Facturado',
                                         'abono': 'Recaudado'})
                     .melt(id_vars='Periodo', var_name='Concepto', value_name='Monto'))
            chart_fr = alt.Chart(df_fr).mark_line(
                point=alt.OverlayMarkDef(size=70, filled=True), strokeWidth=2
            ).encode(
                x=alt.X("Periodo:N", title=None, sort=None,
                        axis=alt.Axis(labelAngle=-45)),
                y=alt.Y("Monto:Q", title="Pesos",
                        axis=alt.Axis(format=",.0f", tickCount=5)),
                color=alt.Color("Concepto:N", title=None,
                                scale=alt.Scale(domain=["Facturado", "Recaudado"],
                                                range=["#2a78d6", "#1baf7a"]),
                                legend=alt.Legend(orient="top")),
                tooltip=[alt.Tooltip("Periodo:N", title="Periodo"),
                         alt.Tooltip("Concepto:N", title="Concepto"),
                         alt.Tooltip("Monto:Q", title="Monto", format=",.0f")],
            ).properties(height=300)
            grafica(chart_fr)
            with st.expander("Ver las cifras en tabla"):
                _tab_fr = _fr.copy()
                _tab_fr['pendiente'] = _tab_fr['total'] - _tab_fr['abono']
                st.dataframe(
                    _tab_fr.style.format({c: lambda x: f"${format_currency_co(x)}"
                                          for c in ('total', 'abono', 'pendiente')}),
                    use_container_width=True, hide_index=True,
                    column_config={"_periodo": "Periodo", "total": "Facturado",
                                   "abono": "Recaudado", "pendiente": "Por cobrar"})

            st.divider()

            # ---------- antigüedad de la cartera ----------
            st.markdown("### ⏳ Antigüedad de la cartera")
            st.caption("Solo facturas emitidas por la app. Las migradas entraron "
                       "con su saldo original y sin los pagos posteriores, así "
                       "que figuran pendientes para siempre: mezclarlas convertía "
                       "esta gráfica en una sola barra de «más de 90 días».")
            df_deuda = df_sistema[df_sistema['saldo'] > 0].copy()
            if len(df_deuda):
                _hoy_c = now_co()
                df_deuda['dias'] = df_deuda['fecha_venta'].apply(
                    lambda d: (_hoy_c - d).days)
                # Los tramos son los del cobro habitual en el comercio:
                # hasta 30 días es corriente, de 31 a 60 empieza a
                # preocupar, y pasados los 90 el cobro se vuelve difícil.
                def _tramo(d):
                    if d <= 30:
                        return "0–30 días"
                    if d <= 60:
                        return "31–60 días"
                    if d <= 90:
                        return "61–90 días"
                    return "Más de 90 días"
                _ORDEN_TRAMO = ["0–30 días", "31–60 días", "61–90 días", "Más de 90 días"]
                df_deuda['Antiguedad'] = df_deuda['dias'].apply(_tramo)
                df_ag = (df_deuda.groupby('Antiguedad')
                         .agg(Saldo=('saldo', 'sum'), Facturas=('saldo', 'size'))
                         .reindex(_ORDEN_TRAMO).fillna(0).reset_index()
                         .rename(columns={'index': 'Antiguedad'}))
                # Rampa de un solo tono: la antigüedad es magnitud, no
                # identidad -- a más viejo, más oscuro. Un color por tramo
                # sugeriría que son cuatro cosas distintas y no lo son.
                chart_ag = alt.Chart(df_ag).mark_bar(
                    size=44, cornerRadiusTopLeft=4, cornerRadiusTopRight=4
                ).encode(
                    x=alt.X("Antiguedad:N", sort=_ORDEN_TRAMO, title=None,
                            axis=alt.Axis(labelAngle=0)),
                    y=alt.Y("Saldo:Q", title="Saldo pendiente ($)",
                            axis=alt.Axis(format=",.0f", tickCount=5)),
                    color=alt.Color("Antiguedad:N", sort=_ORDEN_TRAMO, legend=None,
                                    scale=alt.Scale(domain=_ORDEN_TRAMO,
                                                    range=["#bcd9f5", "#7fb3e8",
                                                           "#3d84d1", "#14538f"])),
                    tooltip=[alt.Tooltip("Antiguedad:N", title="Antigüedad"),
                             alt.Tooltip("Saldo:Q", title="Saldo", format=",.0f"),
                             alt.Tooltip("Facturas:Q", title="Facturas")],
                ).properties(height=280)
                etiq_ag = alt.Chart(df_ag).mark_text(
                    dy=-8, fontSize=12, color="#31333f"
                ).encode(
                    x=alt.X("Antiguedad:N", sort=_ORDEN_TRAMO),
                    y=alt.Y("Saldo:Q"),
                    text=alt.Text("Saldo:Q", format="$,.0f"),
                )
                grafica(chart_ag + etiq_ag)
                _viejo = df_ag[df_ag['Antiguedad'].isin(
                    ["61–90 días", "Más de 90 días"])]['Saldo'].sum()
                with st.container(key="cifras_cartera"):
                    ac1, ac2, ac3 = st.columns(3)
                ac1.metric("💵 Cartera total",
                           f"${format_currency_co(df_deuda['saldo'].sum())}")
                ac2.metric("🧾 Facturas con saldo", f"{len(df_deuda)}")
                ac3.metric("🔴 Con más de 60 días", f"${format_currency_co(_viejo)}",
                           help="Cuanto más vieja es la deuda, más difícil de cobrar.")
                with st.expander("Ver facturas pendientes, de la más antigua a la más reciente"):
                    _cols = [c for c in ('numero_factura', 'titular_nombre', 'total',
                                         'abono', 'saldo', 'dias')
                             if c in df_deuda.columns]
                    _fmt = {c: (lambda x: f"${format_currency_co(x)}")
                            for c in ('total', 'abono', 'saldo') if c in _cols}
                    st.dataframe(
                        df_deuda.sort_values('dias', ascending=False)[_cols]
                                .style.format(_fmt),
                        use_container_width=True, hide_index=True,
                        column_config={"numero_factura": "N° Factura",
                                       "titular_nombre": "Titular", "total": "Total",
                                       "abono": "Abonado", "saldo": "Saldo",
                                       "dias": "Días"})
            else:
                st.success("✅ No hay facturas con saldo pendiente.")

            st.divider()

            # ---------- mezcla de venta ----------
            st.markdown(f"### 👓 Gafas y ventas menores por {_lab_v}")
            df_12['_tipo'] = df_12['numero_factura'].apply(
                lambda n: "Venta menor" if _es_venta_menor(n) else "Gafas")
            df_mix = (df_12.groupby(['_periodo', '_tipo'], as_index=False)
                      .agg(Facturado=('total', 'sum'), Facturas=('total', 'size'))
                      .rename(columns={'_periodo': 'Periodo', '_tipo': 'Tipo'})
                      .sort_values('Periodo'))
            df_mix['Periodo'] = df_mix['Periodo'].map(_nombre_periodo)
            chart_mix = alt.Chart(df_mix).mark_bar(
                size=26, stroke="#ffffff", strokeWidth=1
            ).encode(
                x=alt.X("Periodo:N", title=None, sort=None,
                        axis=alt.Axis(labelAngle=-45)),
                y=alt.Y("Facturado:Q", title="Facturado ($)", stack=True,
                        axis=alt.Axis(format=",.0f", tickCount=5)),
                color=alt.Color("Tipo:N", title=None,
                                scale=alt.Scale(domain=["Gafas", "Venta menor"],
                                                range=["#2a78d6", "#eb6834"]),
                                legend=alt.Legend(orient="top")),
                tooltip=[alt.Tooltip("Periodo:N", title="Periodo"),
                         alt.Tooltip("Tipo:N", title="Tipo"),
                         alt.Tooltip("Facturado:Q", title="Facturado", format=",.0f"),
                         alt.Tooltip("Facturas:Q", title="N° de facturas")],
            ).properties(height=300)
            grafica(chart_mix)
            _n_men = int(df_12['_tipo'].eq("Venta menor").sum())
            _p_men = df_12.loc[df_12['_tipo'].eq("Venta menor"), 'total'].sum()
            _tot12 = df_12['total'].sum()
            if _tot12:
                st.caption(f"Las ventas menores son **{_n_men} de {len(df_12)}** facturas "
                           f"pero solo el **{porcentaje(_p_men / _tot12 * 100)}** del dinero. "
                           "Son dos negocios distintos y conviene leerlos por separado.")

            st.divider()

            # ---------- por dónde entra el dinero ----------
            # Antes esto contaba FACTURAS, no pesos, y decía justo lo
            # contrario de lo que importa: BOLD sale como una barrita
            # mínima porque son pocas facturas, cuando en dinero pesa casi
            # un tercio del efectivo -- y es de los que cobran comisión.
            st.markdown("### 💳 Por dónde entra el dinero")
            if 'metodo_pago' in df_dash.columns:
                # Las facturas sin método son el 99% del histórico y todas
                # vienen de la migración: dejarlas dentro aplastaba el
                # gráfico contra el eje y hacía que el porcentaje de lo que
                # entra con comisión saliera 0%. Se excluyen del gráfico y
                # se cuentan aparte, en una línea de texto.
                df_mp = df_dash.copy()
                df_mp['Método'] = (df_mp['metodo_pago'].fillna("")
                                   .astype(str).str.strip().str.upper())
                _sin_metodo = df_mp[df_mp['Método'] == ""]
                df_mp = df_mp[df_mp['Método'] != ""]
                df_mp = (df_mp.groupby('Método', as_index=False)
                         .agg(Monto=('total', 'sum'), Facturas=('total', 'size'))
                         .sort_values('Monto', ascending=False))
                if not len(df_mp):
                    st.info("Ninguna factura tiene método de pago registrado "
                            "todavía. Las que se facturan por la app sí lo llevan.")
                _orden_mp = list(df_mp['Método'])
                chart_pagos = alt.Chart(df_mp).mark_bar(
                    size=22, cornerRadiusTopRight=4, cornerRadiusBottomRight=4,
                    color="#2a78d6"
                ).encode(
                    y=alt.Y('Método:N', sort=_orden_mp, title=None,
                            scale=alt.Scale(paddingInner=0.3)),
                    x=alt.X('Monto:Q', title='Facturado ($)',
                            axis=alt.Axis(format=",.0f", tickCount=5)),
                    tooltip=[alt.Tooltip('Método:N'),
                             alt.Tooltip('Monto:Q', format=",.0f"),
                             alt.Tooltip('Facturas:Q', title='N° de facturas')],
                ).properties(height=max(160, 40 * len(df_mp)))
                grafica(chart_pagos)

                _con_recargo = df_mp[df_mp['Método'].isin(METODOS_PAGO_CON_RECARGO)]
                _tot_mp = df_mp['Monto'].sum()
                if len(_con_recargo) and _tot_mp:
                    _mr = _con_recargo['Monto'].sum()
                    st.caption(f"{_money_md(_mr)} — el **{porcentaje(_mr / _tot_mp * 100, 0)}** de lo "
                               f"facturado — entró por medios que te cobran comisión "
                               f"({', '.join(_con_recargo['Método'])}). Ese porcentaje no "
                               f"lo ves en el precio, pero sale de tu margen.")
                if len(_sin_metodo):
                    st.caption(f"Quedan fuera {_money_md(_sin_metodo['total'].sum())} en "
                               f"{len(_sin_metodo)}{pl(len(_sin_metodo), ' factura(s)')} sin método de pago: son "
                               f"de la migración. Las que se facturan por la app "
                               f"siempre lo llevan.")

            st.divider()

            # ---------- laboratorios ----------
            st.markdown("### 🏭 A qué laboratorios les mandas trabajo")
            if 'laboratorio' in df_dash.columns:
                _gafas_lab = df_dash[~df_dash['numero_factura'].apply(_es_venta_menor)].copy()
                # El campo venía siendo texto libre y el mismo laboratorio
                # aparece escrito de varias formas. Se normaliza con el
                # catálogo compartido (ALIAS_LAB), el mismo que se ofrece al
                # registrar una factura: si aquí y allí se llamaran distinto,
                # el mismo proveedor saldría con dos nombres según la pestaña.
                _gafas_lab['_lab'] = _gafas_lab['laboratorio'].apply(normalizar_lab)
                _asignadas = _gafas_lab[_gafas_lab['_lab'] != ""]
                if len(_asignadas):
                    labs_count = _asignadas['_lab'].value_counts().reset_index()
                    labs_count.columns = ['laboratorio', 'count']
                    _variantes = (_asignadas.groupby('_lab')['laboratorio']
                                  .apply(lambda x: sorted(set(str(v).strip() for v in x))))
                    chart_labs = alt.Chart(labs_count).mark_bar(
                        size=22, cornerRadiusTopRight=4, cornerRadiusBottomRight=4,
                        color="#2a78d6"
                    ).encode(
                        y=alt.Y('laboratorio:N', sort=list(labs_count['laboratorio']),
                                title=None, scale=alt.Scale(paddingInner=0.3)),
                        # Son trabajos contados, no pesos: el eje no puede
                        # ofrecer "2,5 trabajos".
                        # tickMinStep=1 a secas pinta una marca por trabajo:
                        # con cuarenta trabajos son cuarenta etiquetas. Se
                        # limita el número de marcas y siguen siendo enteras.
                        x=alt.X('count:Q', title='Trabajos asignados',
                                axis=alt.Axis(format='d', tickMinStep=1,
                                              tickCount=min(8, int(labs_count['count'].max())))),
                        tooltip=[alt.Tooltip('laboratorio:N', title='Laboratorio'),
                                 alt.Tooltip('count:Q', title='Trabajos')],
                    ).properties(height=max(160, 40 * len(labs_count)))
                    grafica(chart_labs)
                    _cob = len(_asignadas) / len(_gafas_lab) * 100 if len(_gafas_lab) else 0
                    _top_lab = labs_count.iloc[0]
                    st.caption(f"**{_top_lab['laboratorio']}** se lleva "
                               f"{int(_top_lab['count'])} de los {int(labs_count['count'].sum())} "
                               f"trabajos asignados — el "
                               f"{porcentaje(_top_lab['count'] / labs_count['count'].sum() * 100, 0)}. "
                               f"Cuenta trabajos, no dinero: lo que le pagas a cada uno "
                               f"está en **Gastos → A qué proveedores les pagas más**.")
                    st.caption(f"Solo mira las **{len(_asignadas)} de {len(_gafas_lab)}** "
                               f"facturas de gafas que tienen laboratorio asignado "
                               f"(**{porcentaje(_cob, 0)}**): el resto no aparece aquí.")
                    _multi = {k: v for k, v in _variantes.items() if len(v) > 1}
                    if _multi:
                        with st.expander(f"Se agruparon {len(_multi)}{pl(len(_multi), ' nombre(s) escrito(s)')} de varias formas"):
                            st.caption("El campo es texto libre, así que el mismo "
                                       "laboratorio entra escrito de maneras distintas. "
                                       "Aquí se cuentan como uno solo.")
                            st.dataframe(
                                pd.DataFrame({"Se cuenta como": list(_multi.keys()),
                                              "Escrito como": [" · ".join(v) for v in _multi.values()]}),
                                use_container_width=True, hide_index=True)
                else:
                    st.info("Aún no has asignado facturas a laboratorios externos.")
            else:
                # Sin la columna, el título quedaba solo, sin nada debajo.
                st.info("Todavía no hay trabajos con laboratorio asignado.")

            # El "Top 5 de ventas más altas" se retira: iba sobre todo el
            # histórico, así que mostraba las mismas cinco facturas para
            # siempre. Es una curiosidad, no una decisión.

      else:
        st.info("No hay suficientes registros en la base de datos.")

    # =================================================================
    # PESTAÑA: RESPALDO
    # =================================================================
# ------------------------------------------
# MÓDULO: DIRECCIÓN CIENTÍFICA
# ------------------------------------------
# Lo que responde el director científico ante la Secretaría de Salud
# (Decreto 1030/2007, Res. 4396/2008, Res. 1995/1999 y 839/2017, Res.
# 4816/2008, Res. 948/2026), armado solo con lo que la app ya guarda: no
# hay que llenar nada. Lo que la norma pide y aún no se guarda (sexo,
# estado civil, agudeza visual y autor en la historia) se dice tal cual.
elif modulo == "⚕️ Dirección Científica":
    styled_header("Dirección Científica", "⚕️")
    _hoy_dc = now_co().date()

    # Lo que se guarda desde la fase 33 (quién atendió, agudeza visual,
    # diagnóstico anotado, sexo y estado civil) se mira solo si la base ya
    # tiene las columnas.
    _hay_f33_dc = (columna_existe("historias_clinicas", "diagnostico")
                   and columna_existe("pacientes", "sexo"))
    # Fase 36: lo que pide el RIPS (municipio, valor de la consulta).
    _hay_rips_dc = _hay_f33_dc and columna_existe("historias_clinicas", "valor_consulta")
    _hist_dc = leer(
        "las historias clínicas", consulta, "historias_clinicas",
        columnas="id_consulta,paciente_documento,fecha,motivo_consulta,rx_final_od,"
                 "rx_final_oi,adicion,dp,origen"
                 + (",diagnostico,profesional,av_sc_od,av_sc_oi,av_od,av_oi" if _hay_f33_dc else "")
                 + (",profesional_usuario,valor_consulta" if _hay_rips_dc else ""),
        todas=True)
    # La misma lectura de pacientes que el CRM (una sola en la caché).
    _pac_dc = {str(p.get("documento") or "").strip().upper(): p
               for p in leer("los pacientes", pacientes_para_listas)}
    _campos_aud_dc = CAMPOS_AUDITADOS + (CAMPOS_FASE_33 if _hay_f33_dc else ())

    # ---- Registros a mano (fase 35): tecnovigilancia, quejas, equipos,
    # capacitación. Son pocos: se traen enteros.
    # Lo que traen los formularios al abrirse. Tras guardar se vuelven a
    # poner aquí, antes de dibujar los campos (borrar la clave no basta:
    # Streamlit se queda con lo que mandó el navegador en ese clic).
    _vacios_dc = {
        "tv": {"tv_factura": "", "tv_fecha_evento": _hoy_dc, "tv_fecha_deteccion": _hoy_dc,
               "tv_dispositivo": DISPOSITIVOS[0], "tv_clasificacion": None,
               "tv_paciente_documento": "", "tv_paciente_nombre": "", "tv_laboratorio": "",
               "tv_registro_sanitario": "", "tv_lote": "", "tv_descripcion": "", "tv_acciones": ""},
        "qj": {"qj_factura": "", "qj_fecha": _hoy_dc, "qj_tipo": None, "qj_paciente_documento": "",
               "qj_paciente_nombre": "", "qj_celular": "", "qj_descripcion": ""},
        "eq": {"eq_nombre": None, "eq_marca": "", "eq_modelo": "", "eq_serie": "", "eq_registro": "",
               "eq_meses": 12},
        "cap": {"cap_fecha": _hoy_dc, "cap_tema": "", "cap_capacitador": "", "cap_horas": 1.0,
                "cap_asistentes": [], "cap_observaciones": ""},
    }
    for _pref_dc, _vac_dc in _vacios_dc.items():
        _limpiar_dc = st.session_state.pop(f"limpiar_{_pref_dc}", False)
        for _k_dc, _v_dc in _vac_dc.items():
            if _limpiar_dc or _k_dc not in st.session_state:
                st.session_state[_k_dc] = _v_dc
        if _limpiar_dc:
            st.session_state.pop(f"{_pref_dc}_factura_ok", None)
    _hay_reg_dc = tabla_existe("tecnovigilancia")

    def _registros_dc(tabla):
        if not _hay_reg_dc:
            return []
        try:
            return consulta(tabla, todas=True)
        except Exception as _e_reg:
            reportar_fallo(f"leer {tabla}", _e_reg)
            return []

    _tv_dc = _registros_dc("tecnovigilancia")
    _quejas_dc = _registros_dc("quejas")
    _equipos_dc = [e for e in _registros_dc("equipos") if e.get("activo", True) is not False]
    _mant_dc = _registros_dc("mantenimientos_equipo")
    _cap_dc = _registros_dc("capacitaciones")
    _quien_dc = st.session_state.user_info.get("nombre")

    def _cargar_factura(prefijo):
        """on_change del campo de factura: llena lo que la factura sabe."""
        d = datos_de_factura(st.session_state.get(f"{prefijo}_factura"))
        st.session_state[f"{prefijo}_factura_ok"] = bool(d) or not st.session_state.get(f"{prefijo}_factura")
        for _campo_f in ("paciente_documento", "paciente_nombre", "celular", "laboratorio",
                         "registro_sanitario", "lote"):
            if d.get(_campo_f):
                st.session_state[f"{prefijo}_{_campo_f}"] = d[_campo_f]
    _tipo_dc = tipo_de_consulta(_hist_dc)
    _consultas_dc = [h for h in _hist_dc if es_consulta(h) and dia(h.get("fecha"))]

    # El periodo: un mes, desde el primero con consultas hechas en la app.
    _meses_dc = sorted({dia(h["fecha"]).strftime("%Y-%m") for h in _consultas_dc}
                       | {_hoy_dc.strftime("%Y-%m")}, reverse=True)
    _col_mes_dc, _ = st.columns([1, 3])
    _mes_dc = _col_mes_dc.selectbox("Mes", _meses_dc, format_func=nombre_mes, key="dc_mes")
    _ini_dc = date(int(_mes_dc[:4]), int(_mes_dc[5:7]), 1)
    _fin_dc = (_ini_dc + timedelta(days=32)).replace(day=1)
    _en_mes = lambda d: d is not None and _ini_dc <= d < _fin_dc

    _del_mes = [h for h in _consultas_dc if _en_mes(dia(h.get("fecha")))]
    _externas_mes = [h for h in _hist_dc
                     if str(h.get("motivo_consulta") or "").upper() == "FÓRMULA EXTERNA"
                     and _en_mes(dia(h.get("fecha")))]

    # Trabajos (gafas) y su paso a paso. Se traen también los de los
    # cuatro meses anteriores: un trabajo vendido antes puede entregarse
    # (o volver del laboratorio) en el mes que se mira.
    _ventas_dc = leer(
        "las ventas de gafas", consulta, "ventas_facturacion",
        (("eq", "tipo_venta", "GAFAS"), ("neq", "estado", "ANULADA"),
         ("gte", "fecha_venta", (_ini_dc - timedelta(days=120)).isoformat())),
        columnas="numero_factura,paciente_documento,titular_nombre,fecha_venta,rx_final_od,"
                 "rx_final_oi,adicion,dp,origen_rx,laboratorio,numero_orden_lab,estado_lab,"
                 "fecha_entrega,altura_focal,origen,descripcion",
        todas=True)
    _ventas_mes = [v for v in _ventas_dc if _en_mes(dia(v.get("fecha_venta")))]
    try:
        # Solo los cambios desde la venta más vieja que se mira: un paso
        # no puede ser anterior a su venta. Antes se traía el historial
        # entero de estados, que crece con cada trabajo para siempre.
        _cambios_dc = consulta(
            "historial_cambios",
            (("eq", "tabla", "ventas_facturacion"), ("eq", "campo", "estado_lab"),
             ("gte", "cuando", (_ini_dc - timedelta(days=120)).isoformat())),
            columnas="registro,despues,cuando", todas=True) if tabla_existe("historial_cambios") else []
    except Exception:
        _cambios_dc = []
    _cambios_por_fac = {}
    for c in _cambios_dc:
        _cambios_por_fac.setdefault(str(c.get("registro")), []).append(c)
    _venta_por_fac = {str(v["numero_factura"]): v for v in _ventas_dc}
    _pasos_dc = {fac: pasos_del_trabajo(cs) for fac, cs in _cambios_por_fac.items()
                 if fac in _venta_por_fac}

    # Los controles de calidad (fase 34): pocos, se traen todos.
    _hay_cc_dc = tabla_existe("control_calidad")
    _controles_dc = []
    if _hay_cc_dc:
        try:
            _controles_dc = consulta("control_calidad", todas=True)
        except Exception as _e_ccd:
            reportar_fallo("leer los controles de calidad", _e_ccd)
    _cc_ultimo_dc = ultimo_por_factura(_controles_dc)
    # Las revisiones hechas en el mes. Un control sin resultado es solo el
    # lote o el material anotados antes de revisar: no es una revisión.
    _controles_mes = [c for c in en_el_periodo(_controles_dc, _ini_dc, _fin_dc) if c.get("resultado")]

    (tab_dc_tab, tab_dc_hist, tab_dc_traz, tab_dc_cc, tab_dc_tv, tab_dc_q, tab_dc_rep,
     tab_dc_est) = st.tabs(
        # Nombres cortos: con los largos («Historias clínicas», «Control de
        # calidad», «Quejas y garantías») la última pestaña quedaba fuera
        # de la pantalla en un portátil de 1366 px.
        ["📊 Tablero", "🗂️ Historias", "👓 Trazabilidad", "🔬 Calidad",
         "⚠️ Tecnovigilancia", "🗣️ Quejas", "📤 Reportes", "🏥 Establecimiento"])

    # ---------------- Tablero ----------------
    with tab_dc_tab:
        # Lo que está pendiente, arriba de todo: un reporte al INVIMA, una
        # queja sin responder, un equipo por calibrar, el certificado.
        _pend_dc = []
        for _ev in sorted(_tv_dc, key=lambda e: str(e.get("fecha_evento")), reverse=True):
            _av = aviso_reporte(_ev, _hoy_dc)
            if _av and str(_ev.get("estado") or "").upper() != "CERRADO":
                _pend_dc.append(("error" if "sin reportar" in _av or es_serio(_ev.get("clasificacion"))
                                 else "warning",
                                 f"⚠️ Tecnovigilancia ({dia(_ev.get('fecha_evento')):%d/%m/%Y}, "
                                 f"{str(_ev.get('dispositivo') or '').lower()}): {_av}"))
        for _qj in _quejas_dc:
            _eq_q = estado_queja(_qj, _hoy_dc)
            if _eq_q in ("vencida", "por vencer"):
                _pend_dc.append(("error" if _eq_q == "vencida" else "warning",
                                 f"🗣️ {str(_qj.get('tipo') or '').capitalize()} de "
                                 f"{_qj.get('paciente_nombre') or 'un paciente'} "
                                 f"{'sin responder: venció' if _eq_q == 'vencida' else 'vence'} el "
                                 f"{vence_queja(_qj):%d/%m/%Y}."))
        _sin_registro_e = []
        for _eqp in _equipos_dc:
            _est_e, _prox_e = estado_equipo(_eqp, _mant_dc, _hoy_dc)
            if _est_e in ("vencido", "por vencer"):
                _pend_dc.append(("error" if _est_e == "vencido" else "warning",
                                 f"🔧 {_eqp.get('nombre')}: la calibración o el mantenimiento "
                                 f"{'venció' if _est_e == 'vencido' else 'vence'} el {_prox_e:%d/%m/%Y}."))
            elif _est_e == "sin registro":
                _sin_registro_e.append(str(_eqp.get("nombre") or "").lower())
        # Un equipo sin ninguna calibración anotada no avisaba nunca: no se
        # sabe cuándo le toca, y es lo primero que se pide en una visita.
        if _sin_registro_e:
            _pend_dc.append(("warning",
                             f"🔧 Sin calibración ni mantenimiento anotados: {', '.join(_sin_registro_e)}. "
                             "Se anotan en 🏥 Establecimiento › Equipos."))
        # El RIPS de un mes se carga en el MUV en los 5 primeros días del
        # siguiente. Se avisa de TODOS los meses con consultas y sin RIPS
        # generado: antes solo se miraba el mes anterior, y los que se
        # quedaron atrás dejaban de aparecer aunque se siguieran debiendo.
        if _hay_rips_dc and tabla_existe("rips_reportados"):
            _sin_rips = meses_sin_rips(
                {dia(h["fecha"]).strftime("%Y-%m") for h in _consultas_dc if dia(h.get("fecha"))},
                {r.get("periodo") for r in _registros_dc("rips_reportados")}, _hoy_dc)
            if _sin_rips:
                _per_ant = (_hoy_dc.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
                _limite_ant = nombre_mes(_hoy_dc.strftime('%Y-%m')).split()[0].lower()
                _vencidos = [m for m in _sin_rips if m != _per_ant or _hoy_dc.day > 5]
                if len(_sin_rips) == 1:
                    _txt_rips = (f"📨 Falta generar el RIPS de {nombre_mes(_sin_rips[0])} y cargarlo en el MUV"
                                 + (f" (a más tardar el 5 de {_limite_ant})" if _sin_rips[0] == _per_ant else
                                    " (ya venció)") + ".")
                else:
                    _txt_rips = (f"📨 Falta generar el RIPS de {len(_sin_rips)} meses: "
                                 + ", ".join(nombre_mes(m) for m in _sin_rips)
                                 + (f". El de {nombre_mes(_per_ant)} vence el 5 de {_limite_ant}; los "
                                    f"anteriores ya vencieron" if _per_ant in _sin_rips and _hoy_dc.day <= 5
                                    else ". Ya vencieron") + ".")
                _pend_dc.append(("error" if _vencidos else "warning",
                                 _txt_rips + " Se generan en 📤 Reportes, eligiendo cada mes arriba."))
        for _clave_v, _que_v in (("certificado_vence", "El certificado de dispensación"),
                                 ("reps_vence", "La inscripción en el REPS")):
            _vence_v = datos_direccion_cientifica().get(_clave_v)
            if _vence_v and (date.fromisoformat(_vence_v) - _hoy_dc).days <= 60:
                _pend_dc.append(("error" if date.fromisoformat(_vence_v) < _hoy_dc else "warning",
                                 f"🏥 {_que_v} vence el {date.fromisoformat(_vence_v):%d/%m/%Y}."))
        if _pend_dc:
            with st.container(key="pendientes_dc"):
                st.markdown(f"**📌 {len(_pend_dc)}{pl(len(_pend_dc), ' pendiente(s)')}**")
                for _tipo_p, _txt_p in _pend_dc:
                    (st.error if _tipo_p == "error" else st.warning)(_txt_p)
        elif _hay_reg_dc:
            st.caption("📌 Sin pendientes: ni reportes al INVIMA, ni quejas por responder, ni "
                       "equipos por calibrar.")
        _primeras = sum(1 for h in _del_mes if _tipo_dc.get(h.get("id_consulta")) == "Primera vez")
        with st.container(key="cifras_dc"):
            k1, k2, k3, k4 = st.columns(4)
        k1.metric("🩺 Consultas", len(_del_mes))
        k2.metric("👤 Pacientes", len({str(h.get("paciente_documento")) for h in _del_mes}))
        k3.metric("🆕 Primera vez", _primeras,
                  help="Pacientes sin ninguna historia anterior en la óptica (tampoco del "
                       "cuaderno viejo). Las demás son de control.")
        k4.metric("📄 Fórmulas externas", len(_externas_mes),
                  help="Fórmulas de otro profesional registradas al facturar. No son "
                       "consultas hechas aquí.")

        st.markdown("#### Diagnósticos (CIE-10)",
                    help="El que anotó el optómetra; si la historia no lo tiene, el que se "
                         "deduce de la fórmula: miopía o hipermetropía con un equivalente "
                         "esférico de 0,50 D o más, astigmatismo con un cilindro de 0,50 D o "
                         "más, anisometropía con 2,00 D de diferencia entre ojos y presbicia si "
                         "lleva adición. Una consulta puede tener varios.")
        _conteo_dx = collections.Counter()
        _sin_dx = _deducidos_dx = 0
        for h in _del_mes:
            _dx, _deducido = diagnosticos_de_historia(h)
            if not _dx:
                _sin_dx += 1
            elif _deducido:
                _deducidos_dx += 1
            _conteo_dx.update(_dx)
        if _del_mes:
            st.dataframe(pd.DataFrame([
                {"CIE-10": cod, "Diagnóstico": TODOS_LOS_DIAGNOSTICOS.get(cod, cod),
                 "Consultas": n, "% de las consultas": porcentaje(100 * n / len(_del_mes), 0)}
                for cod, n in sorted(_conteo_dx.items(), key=lambda x: (-x[1], x[0]))]),
                use_container_width=True, hide_index=True)
            if _deducidos_dx:
                st.caption(f"{_deducidos_dx} de {len(_del_mes)}{pl(len(_del_mes), ' consulta(s)')} "
                           f"sin diagnóstico anotado: se deduce de la fórmula.")
            if _sin_dx:
                st.caption(f"⚠️ {_sin_dx}{pl(_sin_dx, ' consulta(s)')} sin diagnóstico ni fórmula "
                           f"legible.")
        else:
            st.info("No hay consultas en este mes.")

        # Edad, sexo y quién atendió: tres tablas de pocas filas, una al
        # lado de la otra (apiladas a lo ancho ocupaban media pantalla).
        if _del_mes:
            _cols_pob = st.columns(3 if _hay_f33_dc else 1)
            _edades = collections.Counter(
                grupo_de_edad((_pac_dc.get(str(h.get("paciente_documento") or "").strip().upper()) or {})
                              .get("fecha_nacimiento"), dia(h.get("fecha"))) or "Sin fecha de nacimiento"
                for h in _del_mes)
            with _cols_pob[0]:
                st.markdown("#### Edad")
                st.dataframe(pd.DataFrame([
                    {"Edad": g, "Consultas": _edades[g]}
                    for g in GRUPOS_DE_EDAD + ("Sin fecha de nacimiento",) if _edades[g]]),
                    use_container_width=True, hide_index=True)
            if _hay_f33_dc:
                _sexos = collections.Counter(
                    SEXOS.get((_pac_dc.get(str(h.get("paciente_documento") or "").strip().upper()) or {})
                              .get("sexo"), "Sin anotar") for h in _del_mes)
                with _cols_pob[1]:
                    st.markdown("#### Sexo")
                    st.dataframe(pd.DataFrame([{"Sexo": s, "Consultas": _sexos[s]}
                                               for s in list(SEXOS.values()) + ["Sin anotar"] if _sexos[s]]),
                                 use_container_width=True, hide_index=True)
                _por_prof = collections.Counter(
                    str(h.get("profesional") or "").strip() or "Sin anotar"
                    for h in _del_mes)
                with _cols_pob[2]:
                    st.markdown("#### Quién atendió")
                    st.dataframe(pd.DataFrame([{"Profesional": p, "Consultas": n}
                                               for p, n in _por_prof.most_common()]),
                                 use_container_width=True, hide_index=True)

        st.markdown("#### Dispensación de lentes")
        _entregados_mes = [f for f, p in _pasos_dc.items() if _en_mes(dia(p.get("Entregado")))]
        _a_tiempo = [r for r in (entregado_a_tiempo(_pasos_dc[f], entrega_a_fecha(
            _venta_por_fac[f].get("fecha_entrega"))) for f in _entregados_mes) if r is not None]
        with st.container(key="cifras_disp"):
            d1, d2, d3, e1, e2 = st.columns(5)
        d1.metric("👓 Gafas vendidas", len(_ventas_mes))
        d2.metric("📦 Entregadas", len(_entregados_mes),
                  help="Según el paso a paso de cada trabajo, que se guarda desde el 20/12/2026.")
        d3.metric("⏱️ Entregadas a tiempo",
                  porcentaje(100 * sum(_a_tiempo) / len(_a_tiempo), 0) if _a_tiempo else "—",
                  help="De las entregadas en el mes con fecha de entrega acordada.")
        if _hay_cc_dc:
            _ind_cc = indicadores_calidad(_controles_dc, _entregados_mes)
            _devueltos_mes = [c for c in _controles_mes if c.get("resultado") == NO_CUMPLE]
            e1.metric("🔍 Revisadas",
                      f"{_ind_cc['con_control']} de {_ind_cc['entregados']}",
                      help="Las entregadas en el mes con control de calidad: su último control "
                           "dice que cumple.")
            e2.metric("↩️ Devueltas", len(_devueltos_mes),
                      help="Controles del mes que no cumplieron: el trabajo volvió al laboratorio.")
            if _ind_cc["sin_control"]:
                st.caption("⚠️ Entregadas sin control de calidad: " + ", ".join(
                    formatear_numero_factura_display(f) for f in _ind_cc["sin_control"][:20])
                    + (" …" if len(_ind_cc["sin_control"]) > 20 else ""))
            if _devueltos_mes:
                _rech = {}
                for c in _devueltos_mes:
                    _rech.setdefault(str(c.get("laboratorio") or "SIN LABORATORIO"), []).append(
                        str(c.get("motivo") or ""))
                st.dataframe(pd.DataFrame([
                    {"Laboratorio": lab, "Devueltos": len(ms), "Qué no cumplió": " · ".join(ms)}
                    for lab, ms in sorted(_rech.items(), key=lambda x: -len(x[1]))]),
                    use_container_width=True, hide_index=True)
        _por_lab = {}
        for f, _p in _pasos_dc.items():
            _d = dias_en_laboratorio(_p)
            _lab = str(_venta_por_fac[f].get("laboratorio") or "").strip().upper()
            if _d is not None and _lab and _en_mes(dia(_p.get("Recibido en Óptica"))):
                _por_lab.setdefault(_lab, []).append(_d)
        if _por_lab:
            st.dataframe(pd.DataFrame([
                {"Laboratorio": lab, "Trabajos": len(ds),
                 "Días en el laboratorio (promedio)": round(sum(ds) / len(ds), 1)}
                for lab, ds in sorted(_por_lab.items())]),
                use_container_width=True, hide_index=True)
        else:
            st.caption("El tiempo de cada laboratorio sale cuando haya trabajos que pasaron por "
                       "«En Laboratorio» y «Recibido en Óptica» desde el 20/12/2026.")

    # ---------------- Historias clínicas ----------------
    with tab_dc_hist:
        st.caption("Qué le falta a cada historia del mes. La historia se conserva 15 años "
                   "desde la última atención (Res. 839 de 2017): aquí no se borra nada.")
        _retenidas = cumplieron_retencion(_hist_dc, _hoy_dc)
        if _retenidas:
            st.caption(f"🗄️ {len(_retenidas)}{pl(len(_retenidas), ' paciente(s)')} con la última "
                       "atención hace 15 años o más: ya cumplieron el tiempo mínimo de "
                       "conservación. La app no borra ninguna.")
        _filas_aud = []
        _totales_aud = collections.Counter()
        for h in _del_mes:
            _doc = str(h.get("paciente_documento") or "").strip().upper()
            _c = completitud(h, _pac_dc.get(_doc), con_fase_33=_hay_f33_dc)
            _totales_aud.update(k for k, ok_ in _c.items() if ok_)
            _faltan = [nombre for k, nombre in _campos_aud_dc if not _c[k]]
            if _faltan:
                _filas_aud.append({
                    "Fecha": dia(h.get("fecha")).strftime("%d/%m/%Y"),
                    "Documento": _doc,
                    "Paciente": str((_pac_dc.get(_doc) or {}).get("nombre_completo") or "—"),
                    "Le falta": ", ".join(_faltan)})
        if _del_mes:
            st.dataframe(pd.DataFrame([
                {"Dato": nombre, "Completas": f"{_totales_aud[k]} de {len(_del_mes)}",
                 "%": porcentaje(100 * _totales_aud[k] / len(_del_mes), 0)}
                for k, nombre in _campos_aud_dc]),
                use_container_width=True, hide_index=True)
            if _hay_f33_dc:
                st.caption("Quién atendió y la agudeza visual se guardan con cada consulta nueva; "
                           "sexo y estado civil, en la ficha del paciente (Consultorio o "
                           "Directorio). Las historias de antes no los tienen.")
            else:
                st.caption("Aún no se guardan en la historia, y la norma los pide: **sexo**, "
                           "**estado civil**, **agudeza visual** y **quién hizo la consulta**. "
                           "Hace falta correr la migración de la fase 33.")
            if _filas_aud:
                st.markdown(f"**{len(_filas_aud)}{pl(len(_filas_aud), ' historia(s)')} con algo pendiente**")
                st.dataframe(pd.DataFrame(_filas_aud), use_container_width=True, hide_index=True)
            else:
                st.success("✅ Todas las historias del mes tienen lo que se revisa.")
        else:
            st.info("No hay consultas en este mes.")

    # ---------------- Trazabilidad ----------------
    with tab_dc_traz:
        st.caption("Cada par de gafas del mes: a quién, con qué fórmula, de qué laboratorio y "
                   "cuándo pasó por cada paso (el paso a paso se guarda desde el 20/12/2026).")
        _fmt_dt = lambda x: x.astimezone(TZ_CO).strftime("%d/%m/%Y %H:%M") if x else ""
        _filas_traz = []
        for v in sorted(_ventas_mes, key=lambda v: str(v.get("fecha_venta"))):
            _p = _pasos_dc.get(str(v["numero_factura"]), {})
            # Primero lo del recorrido del trabajo, que es lo que se busca
            # aquí; la fórmula y el documento, a la derecha.
            _filas_traz.append({
                "Factura": formatear_numero_factura_display(v["numero_factura"]),
                "Fecha": dia(v.get("fecha_venta")).strftime("%d/%m/%Y"),
                "Titular": str(v.get("titular_nombre") or ""),
                "Laboratorio": str(v.get("laboratorio") or ""),
                "Orden lab.": str(v.get("numero_orden_lab") or ""),
                **({"Registro sanitario": str(_cc_ultimo_dc.get(str(v["numero_factura"]), {}).get("registro_sanitario") or ""),
                    "Lote": str(_cc_ultimo_dc.get(str(v["numero_factura"]), {}).get("lote") or ""),
                    "Control de calidad": str(_cc_ultimo_dc.get(str(v["numero_factura"]), {}).get("resultado") or "")}
                   if _hay_cc_dc else {}),
                "Estado": str(v.get("estado_lab") or ""),
                "Enviado": _fmt_dt(_p.get("En Laboratorio")),
                "Recibido": _fmt_dt(_p.get("Recibido en Óptica")),
                "Entregado": _fmt_dt(_p.get("Entregado")),
                "Entrega acordada": formatear_entrega(v.get("fecha_entrega")),
                "Fórmula OD": format_rx_ui(v.get("rx_final_od") or ""),
                "Fórmula OI": format_rx_ui(v.get("rx_final_oi") or ""),
                "ADD": format_add(v.get("adicion")),
                "Origen de la fórmula": str(v.get("origen_rx") or ""),
                "Documento": str(v.get("paciente_documento") or ""),
            })
        if _filas_traz:
            _df_traz = pd.DataFrame(_filas_traz)
            st.dataframe(_df_traz, use_container_width=True, hide_index=True)
            st.download_button(
                "📊 Descargar trazabilidad (.xlsx)",
                data=functools.partial(convert_df_to_excel, _df_traz, "Trazabilidad"),
                file_name=f"trazabilidad_{_mes_dc}.xlsx",
                key="dc_desc_traz")
        else:
            st.info("No hay gafas vendidas en este mes.")

    # ---------------- Control de calidad ----------------
    with tab_dc_cc:
        st.caption(
            "El formato del mes, un trabajo por renglón. Lo demás sale solo de la factura y del "
            "laboratorio; la **lensometría** es la fórmula solicitada (si el lente midió distinto, "
            "se corrige ahí mismo). Se escriben el **lote** y el **material** y se marca "
            "**Aprobado**: también se hace en Control de Trabajos al recibir el trabajo.",
            help="Ingreso: la fecha de la venta. Salida: la de entrega. Fórmula y laboratorio: "
                 "los de la factura. Registro sanitario: el del laboratorio (⚙️ Configuración › "
                 "Laboratorios). El material viene sugerido cuando la factura lo dice.")
        for _err_cc in st.session_state.pop("dc_cc_errores", []):
            st.error(f"⚠️ {_err_cc}")
        if not _hay_cc_dc:
            st.info("Falta correr la migración de la fase 34 para llevar este formato.")
        elif not _ventas_mes:
            st.info("No hay gafas vendidas en este mes.")
        else:
            _vent_cc = sorted(_ventas_mes, key=lambda v: (str(v.get("fecha_venta")),
                                                          str(v.get("numero_factura"))))
            _filas_cc = [fila_formato(v, _cc_ultimo_dc.get(str(v["numero_factura"])),
                                      registro_sanitario_de(v.get("laboratorio")))
                         for v in _vent_cc]
            _mat_cc = list(MATERIALES) + sorted(
                {f["Material"] for f in _filas_cc if f["Material"]} - set(MATERIALES))
            # Sin material, en blanco (y no «None» en gris).
            _df_cc = pd.DataFrame(_filas_cc).drop(columns=["Resultado"])
            _df_cc["Material"] = _df_cc["Material"].map(lambda m: m or CELDA_SIN_ELEGIR)
            # Anchos fijos: la fórmula se lee entera (las pruebas saben
            # además dónde está cada columna).
            _ed_cc = st.data_editor(
                _df_cc, key=f"dc_cc_editor_{_mes_dc}", hide_index=True, use_container_width=False,
                num_rows="fixed",
                disabled=["Fecha ingreso", "Fecha de salida", "Factura", "Fórmula solicitada",
                          "Laboratorio", "Registro sanitario"],
                column_config={
                    nombre: (st.column_config.SelectboxColumn(width=ancho, options=_mat_cc)
                             if nombre == "Material" else
                             st.column_config.CheckboxColumn(width=ancho) if nombre == "Aprobado" else
                             st.column_config.TextColumn(width=ancho, max_chars=40) if nombre == "Lote" else
                             st.column_config.TextColumn(width=ancho, max_chars=120)
                             if nombre == "Lensometría" else
                             st.column_config.TextColumn(width=ancho))
                    for nombre, ancho in ANCHOS_FORMATO_CC})

            def _celda_cc(v):
                """La tabla devuelve lo vacío como None o NaN."""
                try:
                    return "" if v is None or bool(pd.isna(v)) else str(v).strip()
                except (TypeError, ValueError):
                    return str(v).strip()

            _cambios_cc = []
            for _v_cc, _antes_cc, _desp_cc in zip(_vent_cc, _filas_cc, _ed_cc.to_dict("records")):
                # La lensometría se guarda solo si difiere de la fórmula.
                _form_cc = _antes_cc["Fórmula solicitada"]
                _nuevo_cc = (_celda_cc(_desp_cc["Lote"]).upper(), celda_elegida(_desp_cc["Material"]),
                             bool(_desp_cc["Aprobado"]),
                             lensometria_a_guardar(_celda_cc(_desp_cc["Lensometría"]), _form_cc))
                if _nuevo_cc != (_antes_cc["Lote"].upper(), _antes_cc["Material"], _antes_cc["Aprobado"],
                                 lensometria_a_guardar(_antes_cc["Lensometría"], _form_cc)):
                    _cambios_cc.append((_v_cc, *_nuevo_cc))
            if _cambios_cc and st.button(
                    f"💾 Guardar ({len(_cambios_cc)}{pl(len(_cambios_cc), ' trabajo(s)')})",
                    type="primary", key="dc_cc_guardar"):
                _errores_cc, _hechos_cc = [], 0
                for _v_cc, _lote_n, _mat_n, _apr_n, _lenso_n in _cambios_cc:
                    _fac_cc = str(_v_cc["numero_factura"])
                    _fac_d_cc = formatear_numero_factura_display(_fac_cc)
                    _abierto_cc = control_abierto(_cc_ultimo_dc.get(_fac_cc))
                    _ya_apr_cc = bool(_abierto_cc) and _abierto_cc.get("resultado") == CUMPLE
                    if _apr_n and not _ya_apr_cc:
                        _prob_ap = problema_aprobar(_v_cc.get("estado_lab"), _lote_n)
                        if _prob_ap:
                            _errores_cc.append(f"#{_fac_d_cc}: {_prob_ap}.")
                            continue
                    if _apr_n and not _lote_n:
                        _errores_cc.append(f"#{_fac_d_cc}: un trabajo aprobado tiene que tener su lote.")
                        continue
                    _lab_cc_d = str(_v_cc.get("laboratorio") or "").strip().upper()
                    _datos_cc = {"lote": _lote_n or None, "material": _mat_n or None,
                                 "lensometria": _lenso_n, "resultado": CUMPLE if _apr_n else None}
                    if _apr_n and not _ya_apr_cc:
                        # Se aprueba ahora: quién, cuándo y el registro
                        # sanitario que tiene hoy el laboratorio.
                        _datos_cc.update(laboratorio=_lab_cc_d or None,
                                         registro_sanitario=registro_sanitario_de(_lab_cc_d) or None,
                                         verificado_por=_quien_dc, fecha=now_co().isoformat())
                    elif _ya_apr_cc and not _apr_n:
                        _datos_cc["verificado_por"] = None
                    try:
                        if _abierto_cc:
                            supabase.table("control_calidad").update(_datos_cc).eq(
                                "id", _abierto_cc["id"]).execute()
                            anotar_cambios("control_calidad", _abierto_cc["id"], _abierto_cc, _datos_cc)
                        else:
                            supabase.table("control_calidad").insert({
                                "numero_factura": _fac_cc, "laboratorio": _lab_cc_d or None,
                                "registro_sanitario": registro_sanitario_de(_lab_cc_d) or None,
                                "fecha": now_co().isoformat(), **_datos_cc}).execute()
                        _hechos_cc += 1
                    except Exception as _e_ccg:
                        reportar_fallo(f"guardar el control de calidad de #{_fac_d_cc}", _e_ccg)
                        _errores_cc.append(f"#{_fac_d_cc}: no se pudo guardar.")
                st.session_state.dc_cc_errores = _errores_cc
                if _hechos_cc:
                    st.session_state.global_toast = (
                        f"Control de calidad: {_hechos_cc}{pl(_hechos_cc, ' trabajo(s)')} guardado(s).")
                    limpiar_cache_datos()
                st.rerun()

            _aprob_cc = sum(1 for f in _filas_cc if f["Aprobado"])
            st.caption(f"{len(_filas_cc)}{pl(len(_filas_cc), ' trabajo(s)')} · "
                       f"{_aprob_cc}{pl(_aprob_cc, ' aprobado(s)')} · "
                       f"{len(_filas_cc) - _aprob_cc} sin aprobar")
            _pdf_fcc = pdf_formato_calidad(filas_formato_pdf(_filas_cc), nombre_mes(_mes_dc),
                                           json.dumps(datos_direccion_cientifica(), sort_keys=True))
            _df_fcc = pd.DataFrame(_filas_cc).drop(columns=["Aprobado"]).rename(
                columns={"Resultado": "Aprobado"})
            fc1, fc2, fc3 = st.columns(3)
            fc1.download_button(
                "📥 Descargar formato (PDF)", data=_pdf_fcc,
                file_name=f"formato_control_calidad_{_mes_dc}.pdf", mime="application/pdf",
                use_container_width=True, key="dc_desc_formato_cc")
            fc2.download_button(
                "📊 Descargar formato (.xlsx)",
                data=functools.partial(convert_df_to_excel, _df_fcc, "Control de calidad"),
                file_name=f"formato_control_calidad_{_mes_dc}.xlsx",
                use_container_width=True, key="dc_desc_formato_cc_xlsx")
            with fc3:
                panel_impresion(_pdf_fcc, "🖨️ Imprimir formato")

        # Las revisiones hechas en el mes (aprobadas y devueltas), que
        # antes estaban aparte en Reportes: todo el control de calidad,
        # en una sola pestaña. Una revisión del mes puede ser de una venta
        # de un mes anterior.
        if _hay_cc_dc and _controles_mes:
            def _formatos_cc_mes():
                facs = {str(c.get("numero_factura")) for c in _controles_mes}
                ventas = {f: _venta_por_fac[f] for f in facs if f in _venta_por_fac}
                faltan = tuple(sorted(facs - set(ventas)))
                if faltan:
                    for v in consulta("ventas_facturacion", (("in", "numero_factura", faltan),)):
                        ventas[str(v["numero_factura"])] = v
                return pdf_control_calidad([
                    (ventas[str(c.get("numero_factura"))], c)
                    for c in sorted(_controles_mes, key=lambda c: str(c.get("fecha")))
                    if str(c.get("numero_factura")) in ventas])

            st.markdown(f"##### 📋 Revisiones del mes ({len(_controles_mes)})",
                        help=f"El listado: los trabajos revisados en una tabla, {LISTADO_CC_POR_HOJA} "
                             "por hoja (fecha, factura, paciente, fórmula, laboratorio, registro "
                             "sanitario, lote, resultado y quién revisó). Los formatos: una hoja "
                             "por revisión, con lo que no cumplió.")
            _pdf_listado = pdf_listado_calidad(
                tuple(filas_listado_calidad(_controles_mes, _venta_por_fac)),
                nombre_mes(_mes_dc), json.dumps(datos_direccion_cientifica(), sort_keys=True))
            lc_a, lc_b, lc_c = st.columns(3)
            lc_a.download_button(
                "📥 Descargar listado (PDF)", data=_pdf_listado,
                file_name=f"listado_control_calidad_{_mes_dc}.pdf", mime="application/pdf",
                use_container_width=True, key="dc_desc_listado_cc")
            lc_b.download_button(
                "📄 Formatos de control de calidad del mes (PDF)",
                data=_formatos_cc_mes, file_name=f"control_calidad_{_mes_dc}.pdf",
                mime="application/pdf", use_container_width=True, key="dc_desc_cc")
            with lc_c:
                panel_impresion(_pdf_listado, "🖨️ Imprimir listado")

    # ---------------- Tecnovigilancia ----------------
    with tab_dc_tv:
        st.caption("Eventos e incidentes adversos con un dispositivo médico: lentes, monturas, "
                   "lentes de contacto. Los **serios** se reportan al INVIMA dentro de las 72 "
                   "horas; los **no serios**, en el reporte trimestral (Resolución 4816 de "
                   "2008). " + AYUDA_CLASIFICACION)
        if not _hay_reg_dc:
            st.info("Falta correr la migración de la fase 35 para llevar este registro.")
        else:
            with st.expander("➕ Registrar un evento o incidente", expanded=not _tv_dc):
                st.text_input("Factura de las gafas (si se vendieron aquí)", key="tv_factura",
                              on_change=_cargar_factura, args=("tv",),
                              help="Con el número de factura se llenan solos el paciente, el "
                                   "laboratorio, el registro sanitario y el lote.")
                if st.session_state.get("tv_factura") and not st.session_state.get("tv_factura_ok", True):
                    st.caption("⚠️ No se encontró esa factura: llena los datos a mano.")
                tv1, tv2, tv3 = st.columns(3)
                tv1.date_input("Fecha del evento", max_value=_hoy_dc,
                               format="DD/MM/YYYY", key="tv_fecha_evento")
                tv2.date_input("Se detectó el", max_value=_hoy_dc,
                               format="DD/MM/YYYY", key="tv_fecha_deteccion")
                tv3.selectbox("Dispositivo", DISPOSITIVOS, key="tv_dispositivo")
                st.selectbox("Clasificación", CLASIFICACIONES, index=None, key="tv_clasificacion",
                             placeholder="¿Evento o incidente? ¿Serio?", help=AYUDA_CLASIFICACION)
                tv4, tv5 = st.columns(2)
                tv4.text_input("Documento del paciente", key="tv_paciente_documento")
                tv5.text_input("Nombre del paciente", key="tv_paciente_nombre")
                tv6, tv7, tv8 = st.columns(3)
                tv6.text_input("Laboratorio o fabricante", key="tv_laboratorio")
                tv7.text_input("Registro sanitario", key="tv_registro_sanitario")
                tv8.text_input("Lote", key="tv_lote")
                st.text_area("Qué pasó", key="tv_descripcion",
                             placeholder="P. ej. el paciente refiere ardor y enrojecimiento con la "
                                         "solución; se suspendió el uso")
                st.text_area("Qué se hizo", key="tv_acciones",
                             placeholder="P. ej. se retiró el lote, se avisó al proveedor")
                if st.button("💾 Guardar evento", type="primary", key="tv_guardar"):
                    ss = st.session_state
                    _nuevo_tv = {
                        "fecha_evento": ss.tv_fecha_evento.isoformat() if ss.get("tv_fecha_evento") else None,
                        "fecha_deteccion": ss.tv_fecha_deteccion.isoformat() if ss.get("tv_fecha_deteccion") else None,
                        "numero_factura": str(ss.get("tv_factura") or "").strip().upper() or None,
                        "paciente_documento": str(ss.get("tv_paciente_documento") or "").strip().upper() or None,
                        "paciente_nombre": str(ss.get("tv_paciente_nombre") or "").strip().upper() or None,
                        "dispositivo": ss.get("tv_dispositivo"),
                        "laboratorio": str(ss.get("tv_laboratorio") or "").strip().upper() or None,
                        "registro_sanitario": str(ss.get("tv_registro_sanitario") or "").strip().upper() or None,
                        "lote": str(ss.get("tv_lote") or "").strip().upper() or None,
                        "clasificacion": ss.get("tv_clasificacion"),
                        "descripcion": str(ss.get("tv_descripcion") or "").strip().upper(),
                        "acciones": str(ss.get("tv_acciones") or "").strip().upper() or None,
                        "registrado_por": _quien_dc,
                    }
                    _prob_tv = problema_evento(_nuevo_tv)
                    if _prob_tv:
                        st.error(f"⚠️ {_prob_tv}")
                    else:
                        try:
                            supabase.table("tecnovigilancia").insert(_nuevo_tv).execute()
                        except Exception as _e_tv:
                            reportar_fallo("guardar el evento de tecnovigilancia", _e_tv)
                        else:
                            st.session_state.limpiar_tv = True
                            st.session_state.global_toast = (
                                "Evento guardado. " + (aviso_reporte(_nuevo_tv, _hoy_dc) or ""))
                            limpiar_cache_datos()
                            st.rerun()

            if not _tv_dc:
                st.caption("No hay eventos registrados.")
            for _ev in sorted(_tv_dc, key=lambda e: (str(e.get("fecha_evento")), e.get("id") or 0),
                              reverse=True):
                _id_ev = _ev.get("id")
                _cerrado = str(_ev.get("estado") or "").upper() == "CERRADO"
                with st.container(border=True, key=f"tv_ev_{_id_ev}"):
                    st.markdown(
                        f"**{dia(_ev.get('fecha_evento')):%d/%m/%Y} · {_ev.get('clasificacion')}** · "
                        f"{str(_ev.get('dispositivo') or '').lower()}"
                        + (f" · {_ev['paciente_nombre']}" if _ev.get("paciente_nombre") else "")
                        + (f" · factura {formatear_numero_factura_display(_ev['numero_factura'])}"
                           if _ev.get("numero_factura") else "")
                        + (" · ✅ cerrado" if _cerrado else ""))
                    st.caption(" · ".join(x for x in (
                        f"Laboratorio: {_ev['laboratorio']}" if _ev.get("laboratorio") else "",
                        f"Registro sanitario: {_ev['registro_sanitario']}" if _ev.get("registro_sanitario") else "",
                        f"Lote: {_ev['lote']}" if _ev.get("lote") else "",
                        f"Registró: {_ev['registrado_por']}" if _ev.get("registrado_por") else "") if x))
                    st.markdown(f"{_ev.get('descripcion')}")
                    if _ev.get("acciones"):
                        st.caption(f"Qué se hizo: {_ev['acciones']}")
                    _av = aviso_reporte(_ev, _hoy_dc)
                    if _ev.get("reportado_invima"):
                        st.caption(f"📨 Reportado al INVIMA"
                                   + (f" el {dia(_ev['fecha_reporte']):%d/%m/%Y}" if _ev.get("fecha_reporte") else "")
                                   + ".")
                    elif _av:
                        (st.error if "sin reportar" in _av else st.warning)(_av)
                    with st.popover("✏️ Actualizar", use_container_width=False):
                        _acc_n = st.text_area("Qué se hizo", value=_ev.get("acciones") or "",
                                              key=f"tva_acc_{_id_ev}")
                        _rep_n = st.checkbox("Ya se reportó al INVIMA", value=bool(_ev.get("reportado_invima")),
                                             key=f"tva_rep_{_id_ev}")
                        _frep_n = st.date_input(
                            "Fecha del reporte", format="DD/MM/YYYY", key=f"tva_frep_{_id_ev}",
                            value=dia(_ev.get("fecha_reporte")) or _hoy_dc, max_value=_hoy_dc)
                        _cer_n = st.checkbox("Cerrado (no queda nada por hacer)", value=_cerrado,
                                             key=f"tva_cer_{_id_ev}")
                        if st.button("💾 Guardar", key=f"tva_guardar_{_id_ev}", type="primary"):
                            _cambio_ev = {
                                "acciones": _acc_n.strip().upper() or None,
                                "reportado_invima": _rep_n,
                                "fecha_reporte": _frep_n.isoformat() if _rep_n and _frep_n else None,
                                "estado": "CERRADO" if _cer_n else "ABIERTO",
                            }
                            _cambio_ev = {k: v for k, v in _cambio_ev.items() if v != _ev.get(k)}
                            if _cambio_ev:
                                try:
                                    supabase.table("tecnovigilancia").update(
                                        {**_cambio_ev, **sello_auditoria()}).eq("id", _id_ev).execute()
                                    anotar_cambios("tecnovigilancia", _id_ev, _ev, _cambio_ev)
                                except Exception as _e_tva:
                                    reportar_fallo("actualizar el evento de tecnovigilancia", _e_tva)
                                else:
                                    st.session_state.global_toast = "Evento actualizado."
                                    limpiar_cache_datos()
                                    st.rerun()

    # ---------------- Quejas y garantías ----------------
    with tab_dc_q:
        st.caption(f"Quejas, reclamos, garantías, peticiones, sugerencias y felicitaciones. Se "
                   f"responden en {DIAS_HABILES_RESPUESTA} días hábiles (Ley 1755 de 2015); "
                   f"de lunes a viernes, sin contar los festivos de Colombia.")
        if not _hay_reg_dc:
            st.info("Falta correr la migración de la fase 35 para llevar este registro.")
        else:
            with st.expander("➕ Registrar", expanded=not _quejas_dc):
                st.text_input("Factura (si tiene que ver con una venta)", key="qj_factura",
                              on_change=_cargar_factura, args=("qj",),
                              help="Con el número de factura se llenan solos el paciente y su celular.")
                if st.session_state.get("qj_factura") and not st.session_state.get("qj_factura_ok", True):
                    st.caption("⚠️ No se encontró esa factura: llena los datos a mano.")
                q1, q2 = st.columns(2)
                q1.date_input("Fecha", max_value=_hoy_dc, format="DD/MM/YYYY",
                              key="qj_fecha")
                q2.selectbox("Tipo", TIPOS_QUEJA, index=None, key="qj_tipo", placeholder="Elegir")
                q3, q4, q5 = st.columns(3)
                q3.text_input("Documento", key="qj_paciente_documento")
                q4.text_input("Nombre", key="qj_paciente_nombre")
                q5.text_input("Celular", key="qj_celular")
                st.text_area("Qué dijo", key="qj_descripcion")
                if st.button("💾 Guardar", type="primary", key="qj_guardar"):
                    ss = st.session_state
                    _nueva_q = {
                        "fecha": ss.qj_fecha.isoformat() if ss.get("qj_fecha") else None,
                        "tipo": ss.get("qj_tipo"),
                        "numero_factura": str(ss.get("qj_factura") or "").strip().upper() or None,
                        "paciente_documento": str(ss.get("qj_paciente_documento") or "").strip().upper() or None,
                        "paciente_nombre": str(ss.get("qj_paciente_nombre") or "").strip().upper() or None,
                        "celular": "".join(ch for ch in str(ss.get("qj_celular") or "") if ch.isdigit()) or None,
                        "descripcion": str(ss.get("qj_descripcion") or "").strip().upper(),
                        "registrado_por": _quien_dc,
                    }
                    # Una felicitación o una sugerencia no esperan respuesta: se
                    # guardan cerradas.
                    if _nueva_q["tipo"] in ("FELICITACIÓN", "SUGERENCIA"):
                        _nueva_q.update(estado="CERRADA", fecha_cierre=_nueva_q["fecha"])
                    _prob_q = problema_queja(_nueva_q)
                    if _prob_q:
                        st.error(f"⚠️ {_prob_q}")
                    else:
                        try:
                            supabase.table("quejas").insert(_nueva_q).execute()
                        except Exception as _e_q:
                            reportar_fallo("guardar la queja", _e_q)
                        else:
                            st.session_state.limpiar_qj = True
                            st.session_state.global_toast = (
                                f"{_nueva_q['tipo'].capitalize()} guardada"
                                + ("." if _nueva_q.get("estado") == "CERRADA" else
                                   f": hay que responderla a más tardar el "
                                   f"{vence_queja(_nueva_q):%d/%m/%Y}."))
                            limpiar_cache_datos()
                            st.rerun()

            _abiertas_q = [q for q in _quejas_dc if estado_queja(q, _hoy_dc) != "cerrada"]
            _orden_q = {"vencida": 0, "por vencer": 1, "abierta": 2}
            if not _abiertas_q:
                st.caption("No hay quejas por responder.")
            for _qj in sorted(_abiertas_q, key=lambda q: (_orden_q[estado_queja(q, _hoy_dc)],
                                                         str(q.get("fecha")))):
                _id_q = _qj.get("id")
                _est_q = estado_queja(_qj, _hoy_dc)
                with st.container(border=True, key=f"qj_item_{_id_q}"):
                    st.markdown(
                        f"**{str(_qj.get('tipo') or '').capitalize()}** · {dia(_qj.get('fecha')):%d/%m/%Y}"
                        + (f" · {_qj['paciente_nombre']}" if _qj.get("paciente_nombre") else "")
                        + (f" · factura {formatear_numero_factura_display(_qj['numero_factura'])}"
                           if _qj.get("numero_factura") else ""))
                    st.markdown(str(_qj.get("descripcion") or ""))
                    _txt_vence = f"Responder a más tardar el {vence_queja(_qj):%d/%m/%Y}."
                    if _est_q == "vencida":
                        st.error(f"⚠️ Sin responder: el plazo venció el {vence_queja(_qj):%d/%m/%Y}.")
                    elif _est_q == "por vencer":
                        st.warning(f"⏳ {_txt_vence}")
                    else:
                        st.caption(_txt_vence)
                    qa1, qa2 = st.columns([3, 1], vertical_alignment="bottom")
                    _resp_q = qa1.text_area("Qué se le respondió o qué se hizo", key=f"qr_{_id_q}",
                                            height=80)
                    if _qj.get("celular"):
                        qa2.link_button("💬 Escribirle", get_whatsapp_link(
                            _qj["celular"], f"Hola, te escribimos de Boomerang Vision sobre tu "
                                            f"{str(_qj.get('tipo') or '').lower()}."),
                                        use_container_width=True)
                    if qa2.button("✅ Cerrar", key=f"qc_{_id_q}", use_container_width=True):
                        _prob_c = problema_cierre(_resp_q)
                        if _prob_c:
                            st.error(f"⚠️ {_prob_c}")
                        else:
                            _cambio_q = {"respuesta": _resp_q.strip().upper(), "estado": "CERRADA",
                                         "fecha_cierre": _hoy_dc.isoformat()}
                            try:
                                supabase.table("quejas").update(
                                    {**_cambio_q, **sello_auditoria()}).eq("id", _id_q).execute()
                                anotar_cambios("quejas", _id_q, _qj, _cambio_q)
                            except Exception as _e_qc:
                                reportar_fallo("cerrar la queja", _e_qc)
                            else:
                                st.session_state.global_toast = "Queja cerrada."
                                limpiar_cache_datos()
                                st.rerun()

            _cerradas_q = [q for q in _quejas_dc if estado_queja(q, _hoy_dc) == "cerrada"]
            if _cerradas_q:
                with st.expander(f"✅ Cerradas ({len(_cerradas_q)})"):
                    st.dataframe(pd.DataFrame([{
                        "Fecha": dia(q.get("fecha")).strftime("%d/%m/%Y"),
                        "Tipo": q.get("tipo"), "Paciente": q.get("paciente_nombre"),
                        "Qué dijo": q.get("descripcion"), "Respuesta": q.get("respuesta"),
                        "Cerrada": dia(q.get("fecha_cierre")).strftime("%d/%m/%Y") if dia(q.get("fecha_cierre")) else "",
                        "A tiempo": "Sí" if dia(q.get("fecha_cierre")) and vence_queja(q)
                                    and dia(q.get("fecha_cierre")) <= vence_queja(q) else "",
                    } for q in sorted(_cerradas_q, key=lambda q: str(q.get("fecha")), reverse=True)]),
                        use_container_width=True, hide_index=True)

    # ---------------- Reportes ----------------
    with tab_dc_rep:
        st.markdown("#### Informe del mes")
        st.caption("Un Excel con los indicadores, la auditoría de historias y la trazabilidad, "
                   "para tener a mano en una visita de la Secretaría de Salud.")

        def _informe_dc():
            salida = io.BytesIO()
            indicadores = pd.DataFrame([
                {"Indicador": "Consultas", "Valor": len(_del_mes)},
                {"Indicador": "Pacientes", "Valor": len({str(h.get('paciente_documento')) for h in _del_mes})},
                {"Indicador": "Primera vez", "Valor": _primeras},
                {"Indicador": "Fórmulas externas", "Valor": len(_externas_mes)},
                {"Indicador": "Gafas vendidas", "Valor": len(_ventas_mes)},
                {"Indicador": "Gafas entregadas", "Valor": len(_entregados_mes)},
            ] + ([{"Indicador": "Entregadas con control de calidad",
                   "Valor": indicadores_calidad(_controles_dc, _entregados_mes)["con_control"]},
                  {"Indicador": "Devueltas al laboratorio",
                   "Valor": sum(1 for c in _controles_mes if c.get("resultado") == NO_CUMPLE)}]
                 if _hay_cc_dc else []) + [
                {"Indicador": f"{cod} {TODOS_LOS_DIAGNOSTICOS.get(cod, cod)}", "Valor": n}
                 for cod, n in sorted(_conteo_dx.items(), key=lambda x: (-x[1], x[0]))])
            with pd.ExcelWriter(salida, engine="openpyxl") as w:
                indicadores.to_excel(w, index=False, sheet_name="Indicadores")
                pd.DataFrame(_filas_aud or [{"Le falta": "Nada"}]).to_excel(
                    w, index=False, sheet_name="Historias por completar")
                pd.DataFrame(_filas_traz or [{"Factura": "Sin gafas en el mes"}]).to_excel(
                    w, index=False, sheet_name="Trazabilidad")
                if _hay_cc_dc:
                    pd.DataFrame([{
                        "Fecha": (fecha_iso_co(str(c.get("fecha") or "")) or now_co()).strftime("%d/%m/%Y %H:%M"),
                        "Factura": formatear_numero_factura_display(c.get("numero_factura")),
                        "Laboratorio": c.get("laboratorio"), "Registro sanitario": c.get("registro_sanitario"),
                        "Lote": c.get("lote"), "Resultado": c.get("resultado"),
                        "Qué no cumplió": c.get("motivo"), "Revisó": c.get("verificado_por")}
                        for c in sorted(_controles_mes, key=lambda c: str(c.get("fecha")))]
                        or [{"Factura": "Sin controles en el mes"}]).to_excel(
                        w, index=False, sheet_name="Control de calidad")
                if _hay_reg_dc:
                    _en_mes_reg = lambda r, campo: _en_mes(dia(r.get(campo)))
                    for _hoja, _filas_h in (
                        ("Tecnovigilancia", [{
                            "Fecha": dia(e.get("fecha_evento")).strftime("%d/%m/%Y"),
                            "Clasificación": e.get("clasificacion"), "Dispositivo": e.get("dispositivo"),
                            "Paciente": e.get("paciente_nombre"), "Factura": e.get("numero_factura"),
                            "Laboratorio": e.get("laboratorio"), "Registro sanitario": e.get("registro_sanitario"),
                            "Lote": e.get("lote"), "Qué pasó": e.get("descripcion"),
                            "Qué se hizo": e.get("acciones"),
                            "Reportado al INVIMA": "Sí" if e.get("reportado_invima") else "No",
                            "Estado": e.get("estado")} for e in _tv_dc if _en_mes_reg(e, "fecha_evento")]),
                        ("Quejas", [{
                            "Fecha": dia(q.get("fecha")).strftime("%d/%m/%Y"), "Tipo": q.get("tipo"),
                            "Paciente": q.get("paciente_nombre"), "Qué dijo": q.get("descripcion"),
                            "Respuesta": q.get("respuesta"), "Estado": q.get("estado"),
                            "Vence": vence_queja(q).strftime("%d/%m/%Y") if vence_queja(q) else ""}
                            for q in _quejas_dc if _en_mes_reg(q, "fecha")]),
                        ("Equipos", [{
                            "Equipo": e.get("nombre"), "Marca": e.get("marca"), "Modelo": e.get("modelo"),
                            "Serie": e.get("serie"), "Cada (meses)": e.get("periodicidad_meses"),
                            "Estado": estado_equipo(e, _mant_dc, _hoy_dc)[0],
                            "Siguiente": (estado_equipo(e, _mant_dc, _hoy_dc)[1] or "") and
                                         estado_equipo(e, _mant_dc, _hoy_dc)[1].strftime("%d/%m/%Y")}
                            for e in _equipos_dc]),
                        ("Capacitaciones", [{
                            "Fecha": dia(c.get("fecha")).strftime("%d/%m/%Y"), "Tema": c.get("tema"),
                            "Quién la dio": c.get("capacitador"), "Asistentes": c.get("asistentes"),
                            "Horas": c.get("horas")} for c in _cap_dc if _en_mes_reg(c, "fecha")]),
                    ):
                        pd.DataFrame(_filas_h or [{"": "Nada registrado"}]).to_excel(
                            w, index=False, sheet_name=_hoja)
            return salida.getvalue()

        st.download_button(
            "📥 Descargar informe del mes (.xlsx)", data=_informe_dc,
            file_name=f"direccion_cientifica_{_mes_dc}.xlsx",
            type="primary", use_container_width=True, key="dc_desc_informe")
        # ---- RIPS ----
        st.markdown("#### 📨 RIPS del mes")
        if not _hay_rips_dc:
            st.info("Para generar los RIPS falta correr la migración de la fase 36.")
        else:
            _cfg_rips = con_sugeridos(configuracion_json("rips"))
            _faltan_r = faltan_codigos(_cfg_rips)
            st.caption(
                "RIPS sin factura (Resolución 948 de 2026, " + VERSION_DOCUMENTO + "): la óptica no "
                "está obligada a facturar electrónicamente, así que se reporta el valor que pagó "
                "el paciente (0 si la consulta fue gratis con las gafas). Se carga en el "
                "Mecanismo Único de Validación (MUV) del Ministerio, a más tardar en los 5 "
                "primeros días del mes siguiente.")
            if _faltan_r and not _cfg_rips:
                # Nada guardado todavía: la lista de los 14 no dice nada
                # útil, todos vienen sugeridos y se guardan de una vez.
                st.warning("⚠️ Faltan los códigos del RIPS para poder generar el archivo. Ya "
                           "vienen sugeridos: se revisan y se guardan una sola vez en "
                           "🏥 Establecimiento › Datos › Códigos del RIPS.")
            elif _faltan_r:
                st.warning(f"⚠️ Faltan {len(_faltan_r)}{pl(len(_faltan_r), ' código(s)')} para poder "
                           "generar el archivo: " + "; ".join(_faltan_r).lower()
                           + ". Se ponen en 🏥 Establecimiento › Datos › Códigos del RIPS.")
            _items_r = consultas_del_periodo(
                _del_mes, _pac_dc, _tipo_dc,
                {h.get("id_consulta"): h.get("valor_consulta") for h in _del_mes})
            if not _items_r:
                st.info("No hay consultas en este mes.")
            else:
                _sexo_et = {"F": "Mujer", "M": "Hombre", "I": "Indeterminado"}
                _et_sexo = {v: k for k, v in _sexo_et.items()}
                _munis_et = [nombre_municipio(c) for c in MUNICIPIOS]
                _filas_r = []
                for it in _items_r:
                    _p_r = it["paciente"] or {}
                    _muni_r = _p_r.get("cod_municipio_residencia")
                    _falta_r = problemas_consulta(it)
                    _aviso_td = aviso_tipo_documento(
                        _p_r.get("tipo_documento") or "CC", _p_r.get("fecha_nacimiento"),
                        dia(it["historia"].get("fecha")))
                    _filas_r.append({
                        "id": it["historia"].get("id_consulta"),
                        "Fecha": dia(it["historia"].get("fecha")).strftime("%d/%m/%Y"),
                        "Paciente": str(_p_r.get("nombre_completo") or "—"),
                        "Documento": it["documento"],
                        "Sexo": _sexo_et.get(_p_r.get("sexo")) or CELDA_SIN_ELEGIR,
                        "Nacimiento": dia(_p_r.get("fecha_nacimiento")),
                        "Municipio": nombre_municipio(_muni_r) if _muni_r else CELDA_SIN_ELEGIR,
                        "Valor pagado": it["valor"],
                        "Diagnóstico": ", ".join(it["diagnosticos"]),
                        "Le falta": ", ".join(_falta_r + ([f"revisar el documento: {_aviso_td}"]
                                                         if _aviso_td else [])) or "✅",
                    })
                _df_r = pd.DataFrame(_filas_r)
                st.caption("Lo que le falta a una consulta se puede llenar aquí mismo: sexo, fecha "
                           "de nacimiento, municipio y lo que pagó. El diagnóstico viene de la historia; "
                           "el optómetra que atendió es, en todas, el de los Códigos del RIPS.")
                _ed_r = st.data_editor(
                    _df_r, key=f"rips_editor_{_mes_dc}", hide_index=True, use_container_width=True,
                    disabled=["id", "Fecha", "Paciente", "Documento", "Diagnóstico", "Le falta"],
                    column_config={
                        "id": None,
                        "Sexo": st.column_config.SelectboxColumn(options=list(_et_sexo)),
                        "Nacimiento": st.column_config.DateColumn(format="DD/MM/YYYY",
                                                                  max_value=_hoy_dc),
                        "Municipio": st.column_config.SelectboxColumn(options=_munis_et, width="medium"),
                        "Valor pagado": st.column_config.NumberColumn(min_value=0, step=1000, format="$ %d"),
                    })
                _cambios_r = []
                def _vacio_r(v):
                    """La tabla devuelve lo vacío como None, NaN o NaT."""
                    try:
                        return v is None or bool(pd.isna(v))
                    except (TypeError, ValueError):
                        return False

                for _antes_r, _despues_r in zip(_filas_r, _ed_r.to_dict("records")):
                    _doc_r = _antes_r["Documento"]
                    _cp, _ch = {}, {}
                    _sx_n = celda_elegida(_despues_r["Sexo"]) or None
                    if _sx_n and _sx_n != _antes_r["Sexo"]:
                        _cp["sexo"] = _et_sexo[_sx_n]
                    _nac_n = None if _vacio_r(_despues_r["Nacimiento"]) else _despues_r["Nacimiento"]
                    if isinstance(_nac_n, datetime):
                        _nac_n = _nac_n.date()
                    elif _nac_n is not None and hasattr(_nac_n, "to_pydatetime"):
                        _nac_n = _nac_n.to_pydatetime().date()
                    if _nac_n and _nac_n != _antes_r["Nacimiento"]:
                        _cp["fecha_nacimiento"] = _nac_n.isoformat()
                    _mu_n = celda_elegida(_despues_r["Municipio"]) or None
                    if _mu_n and _mu_n != _antes_r["Municipio"] and codigo_municipio(_mu_n):
                        _cp["cod_municipio_residencia"] = codigo_municipio(_mu_n)
                    _vr_n = 0 if _vacio_r(_despues_r["Valor pagado"]) else int(_despues_r["Valor pagado"])
                    if _vr_n != int(_antes_r["Valor pagado"] or 0):
                        _ch["valor_consulta"] = _vr_n
                    if _cp or _ch:
                        _cambios_r.append((_antes_r, _doc_r, _cp, _ch))
                if _cambios_r and st.button(
                        f"💾 Guardar lo corregido ({len(_cambios_r)}{pl(len(_cambios_r), ' consulta(s)')})",
                        type="primary", key="rips_guardar"):
                    _hechos_r = 0
                    for _antes_r, _doc_r, _cp, _ch in _cambios_r:
                        try:
                            if _cp:
                                supabase.table("pacientes").update(
                                    {**_cp, **sello_auditoria()}).eq("documento", _doc_r).execute()
                                anotar_cambios("pacientes", _doc_r, _pac_dc.get(_doc_r) or {}, _cp)
                            if _ch:
                                _h_r = next(h for h in _del_mes if h.get("id_consulta") == _antes_r["id"])
                                supabase.table("historias_clinicas").update(
                                    {**_ch, **sello_auditoria()}).eq("id_consulta", _antes_r["id"]).execute()
                                anotar_cambios("historias_clinicas", _antes_r["id"], _h_r, _ch)
                            _hechos_r += 1
                        except Exception as _e_r:
                            reportar_fallo(f"guardar lo corregido de {_doc_r} para el RIPS", _e_r)
                    st.session_state.global_toast = (
                        f"{_hechos_r}{pl(_hechos_r, ' consulta(s)')} corregida(s) para el RIPS.")
                    limpiar_cache_datos()
                    st.rerun()

                _listas_r = [it for it in _items_r if not problemas_consulta(it)]
                with st.container(key="cifras_rips"):
                    r1, r2, r3 = st.columns(3)
                r1.metric("🩺 Consultas del mes", len(_items_r))
                r2.metric("✅ Listas para el RIPS", len(_listas_r))
                r3.metric("⚠️ Con algo pendiente", len(_items_r) - len(_listas_r),
                          help="Se quedan fuera del archivo hasta completarlas.")
                if not _faltan_r and _listas_r:
                    _rips_mes, _inc_r, _dej_r = armar_rips(_cfg_rips, _items_r)

                    def _anotar_rips():
                        try:
                            supabase.table("rips_reportados").insert({
                                "periodo": _mes_dc, "consultas": len(_inc_r),
                                "usuarios": len(_rips_mes["usuarios"]),
                                "generado_por": st.session_state.user_info.get("nombre"),
                                "generado": now_co().isoformat()}).execute()
                        except Exception as _e_rr:
                            reportar_fallo("anotar el RIPS generado", _e_rr)

                    st.download_button(
                        f"📥 Descargar RIPS de {nombre_mes(_mes_dc)} ({len(_inc_r)}"
                        f"{pl(len(_inc_r), ' consulta(s)')}, JSON)",
                        data=json.dumps(_rips_mes, ensure_ascii=False, indent=2).encode("utf-8"),
                        file_name=f"RIPS_{_cfg_rips.get('nit')}_{_mes_dc}.json",
                        mime="application/json", type="primary", use_container_width=True,
                        key="dc_desc_rips", on_click=_anotar_rips)
                    if _dej_r:
                        st.caption(f"Se quedan fuera {len(_dej_r)}{pl(len(_dej_r), ' consulta(s)')}: "
                                   "complétalas arriba y vuelve a descargarlo.")
                _hist_rips = [r for r in _registros_dc("rips_reportados")] if tabla_existe("rips_reportados") else []
                if _hist_rips:
                    with st.expander(f"📋 RIPS generados ({len(_hist_rips)})"):
                        st.dataframe(pd.DataFrame([{
                            "Mes": nombre_mes(r.get("periodo")), "Consultas": r.get("consultas"),
                            "Pacientes": r.get("usuarios"), "Generó": r.get("generado_por"),
                            "Cuándo": (fecha_iso_co(str(r.get("generado") or "")) or now_co()).strftime("%d/%m/%Y %H:%M"),
                            "CUV": r.get("cuv") or ""}
                            for r in sorted(_hist_rips, key=lambda r: str(r.get("generado")), reverse=True)]),
                            use_container_width=True, hide_index=True)
                        # El CUV es la constancia de que el Ministerio validó
                        # el archivo: se anota en el último RIPS de cada mes.
                        _ult_r = {}
                        for r in sorted(_hist_rips, key=lambda r: str(r.get("generado"))):
                            _ult_r[r.get("periodo")] = r
                        cu1, cu2, cu3 = st.columns([1, 2, 1], vertical_alignment="bottom")
                        _per_cuv = cu1.selectbox("Mes", sorted(_ult_r, reverse=True), format_func=nombre_mes,
                                                 key="rips_cuv_mes")
                        _cuv_txt = cu2.text_input("CUV que dio el MUV", key="rips_cuv_txt",
                                                  placeholder="El código único de validación").strip()
                        if cu3.button("💾 Anotar CUV", key="rips_cuv_guardar", use_container_width=True,
                                      disabled=not _cuv_txt or not _per_cuv):
                            _fila_cuv = _ult_r[_per_cuv]
                            try:
                                supabase.table("rips_reportados").update({"cuv": _cuv_txt}).eq(
                                    "id", _fila_cuv["id"]).execute()
                                anotar_cambios("rips_reportados", _fila_cuv["id"], _fila_cuv, {"cuv": _cuv_txt})
                            except Exception as _e_cuv:
                                reportar_fallo("anotar el CUV", _e_cuv)
                            else:
                                st.session_state.global_toast = f"CUV de {nombre_mes(_per_cuv)} anotado."
                                limpiar_cache_datos()
                                st.rerun()

    # ---------------- Establecimiento ----------------
    with tab_dc_est:
        # Tres cosas del establecimiento en una pestaña: sus datos, sus
        # equipos y la capacitación del personal.
        _secc_est = st.segmented_control(
            "Sección", ["🏥 Datos", "🔧 Equipos", "🎓 Capacitación"], default="🏥 Datos",
            key="dc_secc_est", label_visibility="collapsed") or "🏥 Datos"
        if _secc_est == "🏥 Datos":
            st.markdown("#### Datos del establecimiento")
            st.caption("Quién responde ante la Secretaría de Salud y los registros del "
                       "establecimiento. Se guardan en la configuración de la app.")
            _datos_dc = datos_direccion_cientifica()
            with st.form("form_direccion_cientifica"):
                e1, e2 = st.columns(2)
                _dc_nombre = e1.text_input("Director científico",
                                           value=_datos_dc.get("director", "MATEO FELIPE FELICIANO LEÓN"))
                _dc_tp = e2.text_input("Tarjeta profesional",
                                       value=_datos_dc.get("tarjeta_profesional", "1022396649"))
                # Cada registro al lado de su vencimiento.
                e3, e4 = st.columns(2)
                _dc_reps = e3.text_input("Código de habilitación (REPS)",
                                         value=_datos_dc.get("codigo_reps", ""))
                # La inscripción en el REPS también vence (la «Fecha de
                # Vencimiento» de la consulta pública del REPS).
                _dc_reps_vence = e4.date_input(
                    "La inscripción en el REPS vence el", format="DD/MM/YYYY", key="dc_reps_vence",
                    value=date.fromisoformat(_datos_dc["reps_vence"])
                    if _datos_dc.get("reps_vence") else None)
                e5, e6 = st.columns(2)
                _dc_cert = e5.text_input("Certificado de capacidad de dispensación (número)",
                                         value=_datos_dc.get("certificado", ""))
                _dc_vence = e6.date_input(
                    "El certificado vence el", format="DD/MM/YYYY", key="dc_cert_vence",
                    value=date.fromisoformat(_datos_dc["certificado_vence"])
                    if _datos_dc.get("certificado_vence") else None)
                if st.form_submit_button("💾 Guardar", type="primary", use_container_width=True):
                    _nuevo_dc = {"director": _dc_nombre.strip().upper(),
                                 "tarjeta_profesional": _dc_tp.strip(),
                                 "codigo_reps": _dc_reps.strip(),
                                 "certificado": _dc_cert.strip(),
                                 "certificado_vence": _dc_vence.isoformat() if _dc_vence else None,
                                 "reps_vence": _dc_reps_vence.isoformat() if _dc_reps_vence else None}
                    try:
                        supabase.table("configuracion").upsert({
                            "clave": "direccion_cientifica",
                            "valor": json.dumps(_nuevo_dc, ensure_ascii=False)}).execute()
                        anotar_cambios("configuracion", "direccion_cientifica",
                                       {k: _datos_dc.get(k) for k in _nuevo_dc}, _nuevo_dc)
                    except Exception as _e_dc:
                        reportar_fallo("guardar los datos del establecimiento", _e_dc)
                    else:
                        st.session_state.global_toast = "Datos del establecimiento guardados."
                        st.rerun()
            if _datos_dc.get("certificado_vence"):
                _faltan_dc = (date.fromisoformat(_datos_dc["certificado_vence"]) - _hoy_dc).days
                if _faltan_dc < 0:
                    st.error(f"⚠️ El certificado venció hace {-_faltan_dc} días.")
                elif _faltan_dc <= 60:
                    st.warning(f"⏳ El certificado vence en {_faltan_dc} días.")

            # Los códigos del RIPS: salen del REPS y de las tablas de
            # referencia de web.sispro.gov.co. Sin ellos no se genera el
            # archivo: un código adivinado lo rechaza el validador.
            if _hay_rips_dc:
                _cfg_r = con_sugeridos(configuracion_json("rips"))
                # Lo sugerido sale de las tablas de SISPRO; el código de
                # habilitación, del REPS anotado arriba.
                _sug_r = dict(SUGERIDOS_RIPS)
                _reps_dc = "".join(ch for ch in str(_datos_dc.get("codigo_reps") or "") if ch.isdigit())
                if len(_reps_dc) == 12:
                    _sug_r["cod_prestador"] = _reps_dc
                with st.expander("📨 Códigos del RIPS", expanded=bool(faltan_codigos(_cfg_r))):
                    st.caption("Vienen puestos los que corresponden a una consulta de optometría de "
                               "un paciente particular, sacados de las tablas oficiales de SISPRO. "
                               "Revísalos y guárdalos.")
                    with st.form("form_rips_codigos"):
                        _nuevo_r = {}
                        _cols_r = st.columns(2)
                        for _i_r, (_cl_r, _et_r, _tb_r, _) in enumerate(CODIGOS_RIPS):
                            _val_r = str(_cfg_r.get(_cl_r) or _sug_r.get(_cl_r, ""))
                            if _tb_r:
                                _op_r = opciones_rips(_tb_r)
                                _nuevo_r[_cl_r] = _cols_r[_i_r % 2].selectbox(
                                    _et_r, list(_op_r), key=f"rips_cod_{_cl_r}",
                                    index=list(_op_r).index(_val_r) if _val_r in _op_r else None,
                                    format_func=lambda c, _op=_op_r: f"{c} · {_op[c]}")
                            else:
                                _nuevo_r[_cl_r] = _cols_r[_i_r % 2].text_input(
                                    _et_r, value=_val_r, key=f"rips_cod_{_cl_r}").strip()
                        _nuevo_r = {k: (v or "") for k, v in _nuevo_r.items()}
                        _guardar_r = st.form_submit_button("💾 Guardar códigos", use_container_width=True)
                        _malos_r = [f"{et}: {codigo_invalido(cl, _nuevo_r.get(cl))}"
                                    for cl, et, _, _ in CODIGOS_RIPS
                                    if codigo_invalido(cl, _nuevo_r.get(cl))]
                        if _guardar_r and _malos_r:
                            st.error("⚠️ " + "; ".join(_malos_r) + ".")
                        elif _guardar_r:
                            try:
                                supabase.table("configuracion").upsert({
                                    "clave": "rips",
                                    "valor": json.dumps(_nuevo_r, ensure_ascii=False)}).execute()
                                anotar_cambios("configuracion", "rips",
                                               {k: _cfg_r.get(k) for k in _nuevo_r}, _nuevo_r)
                            except Exception as _e_cr:
                                reportar_fallo("guardar los códigos del RIPS", _e_cr)
                            else:
                                st.session_state.global_toast = "Códigos del RIPS guardados."
                                limpiar_cache_datos()
                                st.rerun()
        # ---- Equipos ----
        elif _secc_est == "🔧 Equipos":
            st.caption("Cada equipo con su hoja de vida: las calibraciones y los mantenimientos. "
                       f"Se avisa {DIAS_AVISO_EQUIPO} días antes de que toque el siguiente.")
            if not _hay_reg_dc:
                st.info("Falta correr la migración de la fase 35 para llevar este registro.")
            else:
                with st.expander("➕ Agregar un equipo", expanded=not _equipos_dc):
                    eq1, eq2, eq3 = st.columns(3)
                    eq1.selectbox("Equipo", EQUIPOS_SUGERIDOS, index=None, accept_new_options=True,
                                  key="eq_nombre", placeholder="Elige o escribe")
                    eq2.text_input("Marca", key="eq_marca")
                    eq3.text_input("Modelo", key="eq_modelo")
                    eq4, eq5, eq6 = st.columns(3)
                    eq4.text_input("Serie", key="eq_serie")
                    eq5.text_input("Registro sanitario (si tiene)", key="eq_registro")
                    eq6.number_input("Cada cuántos meses se calibra", min_value=1, max_value=60,
                                     step=1, key="eq_meses")
                    if st.button("💾 Guardar equipo", type="primary", key="eq_guardar"):
                        _nom_eq = " ".join(str(st.session_state.get("eq_nombre") or "").split()).upper()
                        if not _nom_eq:
                            st.error("⚠️ Elige o escribe qué equipo es.")
                        else:
                            try:
                                supabase.table("equipos").insert({
                                    "nombre": _nom_eq,
                                    "marca": str(st.session_state.get("eq_marca") or "").strip().upper() or None,
                                    "modelo": str(st.session_state.get("eq_modelo") or "").strip().upper() or None,
                                    "serie": str(st.session_state.get("eq_serie") or "").strip().upper() or None,
                                    "registro_sanitario": str(st.session_state.get("eq_registro") or "").strip().upper() or None,
                                    "periodicidad_meses": int(st.session_state.get("eq_meses") or 12),
                                }).execute()
                            except Exception as _e_eq:
                                reportar_fallo("guardar el equipo", _e_eq)
                            else:
                                st.session_state.limpiar_eq = True
                                st.session_state.global_toast = f"{_nom_eq} agregado."
                                limpiar_cache_datos()
                                st.rerun()

                _orden_eq = {"vencido": 0, "por vencer": 1, "sin registro": 2, "al día": 3}
                for _eqp in sorted(_equipos_dc, key=lambda e: (
                        _orden_eq[estado_equipo(e, _mant_dc, _hoy_dc)[0]], str(e.get("nombre")))):
                    _id_eq = _eqp.get("id")
                    _est_e, _prox_e = estado_equipo(_eqp, _mant_dc, _hoy_dc)
                    with st.container(border=True, key=f"eq_item_{_id_eq}"):
                        st.markdown(f"**{_eqp.get('nombre')}** · " + " · ".join(x for x in (
                            _eqp.get("marca"), _eqp.get("modelo"),
                            f"serie {_eqp['serie']}" if _eqp.get("serie") else "") if x))
                        _txt_e = (f"cada {_eqp.get('periodicidad_meses') or 12} meses"
                                  + (f" · el siguiente: {_prox_e:%d/%m/%Y}" if _prox_e else ""))
                        if _est_e == "vencido":
                            st.error(f"⚠️ Vencido: {_txt_e}")
                        elif _est_e == "por vencer":
                            st.warning(f"⏳ Por vencer: {_txt_e}")
                        elif _est_e == "sin registro":
                            st.caption("Sin calibraciones ni mantenimientos registrados.")
                        else:
                            st.caption(f"✅ Al día: {_txt_e}")
                        _hist_e = sorted([m for m in _mant_dc if str(m.get("equipo_id")) == str(_id_eq)],
                                         key=lambda m: str(m.get("fecha")), reverse=True)
                        me1, me2 = st.columns(2)
                        with me1.popover("🔧 Registrar calibración o mantenimiento", use_container_width=True):
                            _fm = st.date_input("Fecha", value=_hoy_dc, max_value=_hoy_dc,
                                                format="DD/MM/YYYY", key=f"eqm_fecha_{_id_eq}")
                            _tm = st.selectbox("Tipo", TIPOS_MANTENIMIENTO, key=f"eqm_tipo_{_id_eq}")
                            _rm = st.text_input("Quién lo hizo (empresa o técnico)", key=f"eqm_quien_{_id_eq}")
                            _cm = st.text_input("N° de certificado o informe", key=f"eqm_cert_{_id_eq}")
                            _om = st.text_area("Observaciones", key=f"eqm_obs_{_id_eq}")
                            if st.button("💾 Guardar", type="primary", key=f"eqm_guardar_{_id_eq}"):
                                try:
                                    supabase.table("mantenimientos_equipo").insert({
                                        "equipo_id": _id_eq, "fecha": _fm.isoformat(), "tipo": _tm,
                                        "realizado_por": _rm.strip().upper() or None,
                                        "certificado": _cm.strip().upper() or None,
                                        "observaciones": _om.strip().upper() or None,
                                        "registrado_por": _quien_dc}).execute()
                                except Exception as _e_m:
                                    reportar_fallo("guardar el mantenimiento", _e_m)
                                else:
                                    st.session_state.global_toast = f"{_tm.capitalize()} registrada."
                                    limpiar_cache_datos()
                                    st.rerun()
                        if _hist_e:
                            with me2.popover(f"📋 Hoja de vida ({len(_hist_e)})", use_container_width=True):
                                st.dataframe(pd.DataFrame([{
                                    "Fecha": dia(m.get("fecha")).strftime("%d/%m/%Y"), "Tipo": m.get("tipo"),
                                    "Quién": m.get("realizado_por"), "Certificado": m.get("certificado"),
                                    "Observaciones": m.get("observaciones")} for m in _hist_e]),
                                    use_container_width=True, hide_index=True)

        # ---- Capacitación ----
        else:
            st.caption("Lo que se le enseña al personal: tecnovigilancia, atención al usuario, "
                       "protección de datos, bioseguridad, uso de los equipos...")
            if not _hay_reg_dc:
                st.info("Falta correr la migración de la fase 35 para llevar este registro.")
            else:
                _del_anio_cap = [c for c in _cap_dc if dia(c.get("fecha")) and dia(c["fecha"]).year == _hoy_dc.year]
                st.caption(f"En {_hoy_dc.year}: **{len(_del_anio_cap)}**"
                           f"{pl(len(_del_anio_cap), ' capacitación(es)')}, "
                           f"{sum(float(c.get('horas') or 0) for c in _del_anio_cap):g} horas.")
                with st.expander("➕ Registrar una capacitación", expanded=not _cap_dc):
                    ca1, ca2 = st.columns([1, 2])
                    ca1.date_input("Fecha", max_value=_hoy_dc, format="DD/MM/YYYY",
                                   key="cap_fecha")
                    ca2.text_input("Tema", key="cap_tema")
                    ca3, ca4 = st.columns([2, 1])
                    ca3.text_input("Quién la dio", key="cap_capacitador")
                    ca4.number_input("Horas", min_value=0.0, max_value=40.0, step=0.5,
                                     key="cap_horas")
                    st.multiselect("Asistentes", sorted({u["nombre"] for u in usuarios_de_la_app().values()}),
                                   accept_new_options=True, key="cap_asistentes",
                                   placeholder="Elige o escribe los nombres")
                    st.text_area("Observaciones", key="cap_observaciones")
                    if st.button("💾 Guardar capacitación", type="primary", key="cap_guardar"):
                        ss = st.session_state
                        _nueva_c = {
                            "fecha": ss.cap_fecha.isoformat() if ss.get("cap_fecha") else None,
                            "tema": str(ss.get("cap_tema") or "").strip().upper(),
                            "capacitador": str(ss.get("cap_capacitador") or "").strip().upper() or None,
                            "asistentes": ", ".join(ss.get("cap_asistentes") or []),
                            "horas": float(ss.get("cap_horas") or 0) or None,
                            "observaciones": str(ss.get("cap_observaciones") or "").strip().upper() or None,
                            "registrado_por": _quien_dc,
                        }
                        _prob_c = problema_capacitacion(_nueva_c)
                        if _prob_c:
                            st.error(f"⚠️ {_prob_c}")
                        else:
                            try:
                                supabase.table("capacitaciones").insert(_nueva_c).execute()
                            except Exception as _e_cap:
                                reportar_fallo("guardar la capacitación", _e_cap)
                            else:
                                st.session_state.limpiar_cap = True
                                st.session_state.global_toast = "Capacitación guardada."
                                limpiar_cache_datos()
                                st.rerun()
                if _cap_dc:
                    st.dataframe(pd.DataFrame([{
                        "Fecha": dia(c.get("fecha")).strftime("%d/%m/%Y"), "Tema": c.get("tema"),
                        "Quién la dio": c.get("capacitador"), "Asistentes": c.get("asistentes"),
                        "Horas": c.get("horas")}
                        for c in sorted(_cap_dc, key=lambda c: str(c.get("fecha")), reverse=True)]),
                        use_container_width=True, hide_index=True)

elif modulo == "⚙️ Configuración":
    styled_header("Configuración", "⚙️")
    st.caption("Lo que se toca poco: la lista de laboratorios, los mensajes de "
               "WhatsApp del CRM, el respaldo de la base y el historial de "
               "correcciones.")
    tab_usuarios, tab_labs, tab_plantillas, tab_an_respaldo = st.tabs(
        ["👥 Usuarios", "🔬 Laboratorios", "💬 Plantillas WhatsApp", "💾 Respaldo y cambios"])

    with tab_usuarios:
        st.markdown("### 👥 Quién entra a la app")
        _filas_u = _filas_usuarios()
        if _filas_u is None:
            st.warning("⚠️ No se pudo leer la tabla de usuarios (o falta correr "
                       "`migraciones/fase30_usuarios.sql`). Vuelve a intentarlo en un momento.")
        else:
            st.caption("Rol, si entra a Consultorio y si tiene acceso. Quitarle el acceso a "
                       "alguien vale desde su siguiente clic. Las contraseñas se guardan "
                       "cifradas: nadie, ni desde aquí, puede ver la de otro.")
            _todos_u = usuarios_de_la_app(con_inactivos=True)
            _yo_u = st.session_state.user_info.get("id")

            def _guardar_usuario(usuario, cambios, antes):
                supabase.table("usuarios_app").update(
                    {**cambios, **sello_auditoria()}).eq("usuario", usuario).execute()
                anotar_cambios("usuarios_app", usuario, antes, cambios)
                _filas_usuarios.clear()

            def _abrir_usuario(u):
                st.session_state.usuario_editando = u

            def _cerrar_usuario():
                st.session_state.pop("usuario_editando", None)

            for _u, _d in sorted(_todos_u.items(), key=lambda x: (not x[1]["activo"], x[1]["nombre"])):
                with st.container(border=True, key=f"usr_{_u}"):
                    st.markdown(
                        f"**{_d['nombre']}** · `{_u}` · {ROLES.get(_d['rol'], _d['rol'])}"
                        + (" · 🩺 Consultorio" if _d["consultorio"] and _d["rol"] == "admin" else "")
                        + ("" if _d["activo"] else " · ⛔ **sin acceso**")
                        + (" · *(tú)*" if _u == _yo_u else ""))
                    if st.session_state.get("usuario_editando") != _u:
                        st.button("✏️ Cambiar", key=f"usr_editar_{_u}",
                                  on_click=_abrir_usuario, args=(_u,))
                        continue
                    ue1, ue2, ue3 = st.columns([2, 1, 1])
                    _rol_n = ue1.selectbox("Rol", list(ROLES), index=list(ROLES).index(_d["rol"]),
                                           format_func=ROLES.get, key=f"usr_rol_{_u}")
                    _con_n = ue2.checkbox("Entra a Consultorio", value=_d["consultorio"],
                                          key=f"usr_cons_{_u}",
                                          help="Solo cuenta para administradores: ve las "
                                               "historias clínicas.")
                    _act_n = ue3.checkbox("Tiene acceso", value=_d["activo"], key=f"usr_act_{_u}")
                    _prof_n = {}
                    # Quien atiende en Consultorio firma la receta con su
                    # nombre y su tarjeta profesional. Sin ellos, la receta
                    # sale a nombre del director científico, como antes.
                    if ((_d["consultorio"] or _d["rol"] == "doctor_limitado")
                            and columna_existe("usuarios_app", "tarjeta_profesional")):
                        up1, up2 = st.columns([2, 1])
                        _prof_n["nombre_profesional"] = " ".join(up1.text_input(
                            "Nombre completo (para la receta)", value=_d.get("nombre_profesional", ""),
                            key=f"usr_nprof_{_u}").split()).upper()
                        _prof_n["tarjeta_profesional"] = up2.text_input(
                            "Tarjeta profesional", value=_d.get("tarjeta_profesional", ""),
                            key=f"usr_tp_{_u}").strip()
                    _cambios_u = {k: v for k, v in
                                  {"rol": _rol_n, "consultorio": _con_n, "activo": _act_n,
                                   **_prof_n}.items()
                                  if v != _d.get(k)}
                    ub1, ub2 = st.columns(2)
                    if ub1.button("💾 Guardar", type="primary", use_container_width=True,
                                  key=f"usr_guardar_{_u}", disabled=not _cambios_u):
                        _prob_u = problema_al_cambiar(_u, _cambios_u, _yo_u, _todos_u)
                        if _prob_u:
                            st.error(f"⚠️ {_prob_u}")
                        else:
                            try:
                                _guardar_usuario(_u, _cambios_u, _d)
                            except Exception as _e_u:
                                reportar_fallo(f"guardar el usuario {_u}", _e_u)
                            else:
                                _cerrar_usuario()
                                st.session_state.global_toast = f"Usuario {_d['nombre']} actualizado."
                                st.rerun()
                    ub2.button("Cerrar", use_container_width=True, key=f"usr_cerrar_{_u}",
                               on_click=_cerrar_usuario)

                    st.markdown("**🔑 Nueva contraseña**")
                    uc1, uc2, uc3 = st.columns([2, 2, 1])
                    _c1 = uc1.text_input("Contraseña nueva", type="password", key=f"usr_c1_{_u}")
                    _c2 = uc2.text_input("Repítela", type="password", key=f"usr_c2_{_u}")
                    if uc3.button("Cambiar", use_container_width=True, key=f"usr_clave_{_u}"):
                        _prob_c = problema_clave(_c1, _c2)
                        if _prob_c:
                            st.error(f"⚠️ {_prob_c}")
                        else:
                            try:
                                supabase.table("usuarios_app").update({
                                    "hash": bcrypt.hashpw(_c1.encode(), bcrypt.gensalt()).decode(),
                                    **sello_auditoria()}).eq("usuario", _u).execute()
                                # Solo que cambió: ni la contraseña ni su hash.
                                anotar_cambios("usuarios_app", _u, {"contraseña": "la anterior"},
                                               {"contraseña": "cambiada"})
                                _filas_usuarios.clear()
                            except Exception as _e_c:
                                reportar_fallo(f"cambiar la contraseña de {_u}", _e_c)
                            else:
                                _cerrar_usuario()
                                st.session_state.global_toast = (
                                    f"Contraseña de {_d['nombre']} cambiada.")
                                st.rerun()

            with st.expander("➕ Nuevo usuario"):
                with st.form("form_nuevo_usuario", clear_on_submit=True):
                    nu1, nu2 = st.columns(2)
                    _nu_user = nu1.text_input("Usuario (normalmente, la cédula)")
                    _nu_nombre = nu2.text_input("Nombre", placeholder="Ej: Ana (Asesora)")
                    nu3, nu4 = st.columns(2)
                    _nu_rol = nu3.selectbox("Rol", list(ROLES), format_func=ROLES.get)
                    _nu_cons = nu4.checkbox("Entra a Consultorio")
                    nu5, nu6 = st.columns(2)
                    _nu_c1 = nu5.text_input("Contraseña", type="password")
                    _nu_c2 = nu6.text_input("Repite la contraseña", type="password")
                    _nu_ok = st.form_submit_button("➕ Crear usuario", type="primary")
                if _nu_ok:
                    _prob_n = problema_usuario_nuevo(_nu_user, _nu_nombre, _nu_rol,
                                                     _nu_c1, _nu_c2, _todos_u)
                    if _prob_n:
                        st.error(f"⚠️ {_prob_n}")
                    else:
                        _u_n = normalizar_usuario(_nu_user)
                        try:
                            supabase.table("usuarios_app").insert({
                                "usuario": _u_n, "nombre": _nu_nombre.strip(), "rol": _nu_rol,
                                "hash": bcrypt.hashpw(_nu_c1.encode(), bcrypt.gensalt()).decode(),
                                "consultorio": bool(_nu_cons), "activo": True,
                                "creado_por": st.session_state.user_info.get("nombre"),
                            }).execute()
                            anotar_cambios("usuarios_app", _u_n, {"estado": "no existía"},
                                           {"estado": f"creado como {ROLES[_nu_rol]}"})
                            _filas_usuarios.clear()
                        except Exception as _e_n:
                            reportar_fallo(f"crear el usuario {_u_n}", _e_n)
                        else:
                            st.session_state.global_toast = (
                                f"Usuario {_nu_nombre.strip()} creado. Ya puede entrar con "
                                f"«{_u_n}» y su contraseña.")
                            st.rerun()

    if "tpl_anual" not in st.session_state or "tpl_cobro" not in st.session_state:
        try:
            tpl_db = supabase.table("configuracion").select("clave,valor").in_("clave", ["tpl_anual","tpl_cumple","tpl_cobro"]).execute().data or []
            tpl_map = {r["clave"]: r["valor"] for r in tpl_db}
        except Exception:
            tpl_map = {}
        st.session_state.tpl_anual = tpl_map.get("tpl_anual", "¡Hola [NOMBRE]! Te saludamos de Boomerang Visión 👓. Ha pasado un año desde tu último examen visual y queremos invitarte a tu control anual para cuidar de tu salud visual. ¿Te gustaría agendar una cita?")
        st.session_state.tpl_cumple = tpl_map.get("tpl_cumple", "¡Feliz cumpleaños, [NOMBRE]! 🥳 Te deseamos un día maravilloso de parte de todo el equipo de Boomerang Visión. Queremos regalarte un descuento especial del 20% en tu próximo par de lentes o montura en este mes. ¡Te esperamos!")
        st.session_state.tpl_cobro = tpl_map.get("tpl_cobro", "¡Hola [NOMBRE]! Te saludamos de Boomerang Visión 👓. Te recordamos que tu factura N° [FACTURA] tiene un saldo pendiente de [SALDO]. Puedes pasar por la óptica cuando quieras. ¡Muchas gracias!")

    with tab_labs:
        st.markdown("### 🧪 Laboratorios externos")
        st.caption("Esta lista es la que sale en TODAS partes: al asignarle "
                   "laboratorio a un trabajo y al registrar su factura. "
                   "Corregir un nombre aquí lo corrige en todo el historial.")

        _cat = _catalogo_laboratorios()
        _nombres_cat = [l["nombre"] for l in _cat]

        # --- añadir ---
        nuevo_lab = st.text_input(
            "Agregar Nuevo Laboratorio:", placeholder="Ej: OPTILAB BOGOTÁ",
            key="nuevo_lab_input").strip().upper()
        # El parecido se avisa mientras se escribe: después de guardar ya
        # hay dos laboratorios donde debía haber uno.
        _parecido_nuevo = laboratorio_parecido(nuevo_lab, _nombres_cat) if nuevo_lab else None
        _lab_malo_c = problema_nombre_laboratorio(nuevo_lab)
        if nuevo_lab and nuevo_lab in _nombres_cat:
            st.info(f"**{nuevo_lab}** ya está en la lista.")
        elif _lab_malo_c:
            st.warning(f"⚠️ {_lab_malo_c}")
        elif _parecido_nuevo:
            st.warning(f"⚠️ «{nuevo_lab}» se parece mucho a **{_parecido_nuevo}**, "
                       f"que ya existe. Así fue como entró «CERLENS» cuando ya "
                       f"estaba CERLENTS. Si es el mismo, no lo añadas.")
        if st.button("➕ Añadir Laboratorio", type="primary", use_container_width=True,
                     disabled=not nuevo_lab or nuevo_lab in _nombres_cat or bool(_lab_malo_c)):
            if registrar_laboratorio(nuevo_lab):
                st.session_state.global_toast = f"{nuevo_lab} añadido."
                st.session_state.trigger_clear_laboratorio = True
                st.rerun()
            else:
                st.error("⚠️ No se pudo añadir. Puede que ya exista o que falte "
                         "crear la tabla en Supabase.")

        st.divider()
        if not _cat:
            st.info("Aún no has registrado laboratorios externos.")
        else:
            st.markdown("**Laboratorios registrados:**")
            st.caption("Ocultar NO borra nada: el laboratorio desaparece de los "
                       "desplegables pero su historial de facturas y trabajos "
                       "sigue intacto. Es para los que ya no se usan.")
            _hay_rs = columna_existe("laboratorios", "registro_sanitario")
            for _l in _cat:
                _nom, _act, _lid = _l["nombre"], _l["activo"], _l["id"]
                # La clave de los widgets no puede depender de que la fila
                # traiga id: dos filas sin id compartirían widget.
                _k = _lid if _lid is not None else _nom
                with st.container(border=True, key=f"tarjeta_lab_{_k}"):
                    if _hay_rs:
                        lc1, lc2, lc_rs, lc3 = st.columns([3, 2, 2, 2])
                    else:
                        lc1, lc2, lc3 = st.columns([4, 2, 2])
                    lc1.markdown(f"🏭 **{_nom}**" + ("" if _act else "  ·  *oculto*"))
                    # El registro sanitario de sus lentes: sale solo en el
                    # formato de control de calidad de cada trabajo.
                    if _hay_rs:
                        _rs_l = _l.get("registro_sanitario") or ""
                        lc1.caption(f"Registro sanitario: **{_rs_l}**" if _rs_l
                                    else "⚠️ Sin registro sanitario")
                        with lc_rs.popover("📋 Registro sanitario", use_container_width=True):
                            _rs_n = " ".join(st.text_input(
                                "Registro sanitario (INVIMA):", value=_rs_l,
                                key=f"rs_lab_{_k}").split()).upper()
                            st.caption("El de los lentes de este laboratorio. Sale en el "
                                       "formato de control de calidad de cada trabajo suyo.")
                            if st.button("Guardar registro", key=f"btn_rs_{_k}",
                                         disabled=_rs_n == _rs_l):
                                try:
                                    supabase.table("laboratorios").update(
                                        {"registro_sanitario": _rs_n or None, **sello_auditoria()}
                                    ).eq(*(("id", _lid) if _lid is not None
                                           else ("nombre", _nom))).execute()
                                    anotar_cambios("laboratorios", _nom,
                                                   {"registro_sanitario": _rs_l or None},
                                                   {"registro_sanitario": _rs_n or None})
                                except Exception as _e_rs:
                                    reportar_fallo(f"guardar el registro sanitario de {_nom}", _e_rs)
                                else:
                                    st.session_state.global_toast = (
                                        f"Registro sanitario de {_nom}: {_rs_n or 'borrado'}.")
                                    limpiar_cache_datos()
                                    st.rerun()

                    with lc2.popover("✏️ Renombrar", use_container_width=True):
                        _nvo = st.text_input(
                            "Nombre correcto:", value=_nom,
                            key=f"ren_lab_{_k}").strip().upper()
                        _choca = _nvo in [n for n in _nombres_cat if n != _nom]
                        if _choca:
                            st.error(f"Ya existe otro laboratorio llamado {_nvo}.")
                        st.caption("Se cambia aquí y en todas sus facturas y "
                                   "trabajos, de una vez.")
                        if st.button("Guardar nombre", key=f"btn_ren_{_k}",
                                     disabled=not _nvo or _nvo == _nom or _choca):
                            try:
                                supabase.table("laboratorios").update(
                                    {"nombre": _nvo, **sello_auditoria()}
                                ).eq(*(("id", _lid) if _lid is not None
                                       else ("nombre", _nom))).execute()
                                # En cascada: si el nombre solo cambiara en el
                                # catálogo, el historial quedaría apuntando a un
                                # laboratorio que ya no existe con ese nombre.
                                for _tabla, _col in (("facturas_laboratorio", "laboratorio"),
                                                     ("ventas_facturacion", "laboratorio")):
                                    try:
                                        supabase.table(_tabla).update({_col: _nvo}) \
                                            .eq(_col, _nom).execute()
                                    except Exception as e:
                                        # Justo lo que la cascada evita: sin
                                        # esto, el historial queda apuntando
                                        # a un laboratorio que ya no existe
                                        # con ese nombre.
                                        reportar_fallo(
                                            f"El laboratorio pasó a llamarse "
                                            f"{_nvo}, pero en {_tabla} siguen "
                                            f"{_nom}: ese historial va a "
                                            "aparecer como de otro laboratorio", e)
                                st.session_state.global_toast = f"{_nom} ahora es {_nvo}."
                                limpiar_cache_datos()
                                st.rerun()
                            except Exception as _e_ren:
                                st.error(f"No se pudo renombrar: {_e_ren}")

                    _etq = "🙈 Ocultar" if _act else "👁️ Mostrar"
                    # Discreto (tertiary): ocultar es la acción delicada y
                    # no debe llamar más la atención que «Renombrar».
                    if lc3.button(_etq, key=f"ocultar_lab_{_k}", type="tertiary",
                                  use_container_width=True):
                        try:
                            supabase.table("laboratorios").update(
                                {"activo": not _act, **sello_auditoria()}
                            ).eq(*(("id", _lid) if _lid is not None
                                   else ("nombre", _nom))).execute()
                            st.session_state.global_toast = (
                                f"{_nom} " + ("oculto." if _act else "visible otra vez."))
                            limpiar_cache_datos()
                            st.rerun()
                        except Exception:
                            st.error("Para ocultar hace falta la columna 'activo' "
                                     "en la tabla laboratorios (migración fase 17).")

    with tab_plantillas:
        st.markdown("### 💬 Mensajes de WhatsApp")
        st.caption("Usa la etiqueta [NOMBRE] para insertar automáticamente el nombre del paciente.")
        st.session_state.tpl_anual = st.text_area(
            "Plantilla Control Anual", value=st.session_state.tpl_anual, height=150)
        st.caption("Aquí también puedes usar [TIEMPO]: se cambia por el tiempo real "
                   "que lleva ese paciente sin venir («1 año», «3 años y 2 meses»). "
                   "Sirve para no decirle «ha pasado un año» a quien lleva seis sin "
                   "aparecer. Ejemplo: «Han pasado [TIEMPO] desde tu último examen».")
        st.session_state.tpl_cumple = st.text_area("Plantilla Cumpleaños", value=st.session_state.tpl_cumple, height=150)
        st.session_state.tpl_cobro = st.text_area(
            "Plantilla Cobro de saldo", value=st.session_state.tpl_cobro, height=150)
        st.caption("Para CRM › 💰 Por cobrar. Además de [NOMBRE] puedes usar [FACTURA] "
                   "(el número) y [SALDO] (lo que debe, con su signo de pesos).")
        if st.button("💾 Guardar Plantillas", type="primary", use_container_width=True):
            try:
                supabase.table("configuracion").upsert({"clave": "tpl_anual", "valor": st.session_state.tpl_anual}).execute()
                supabase.table("configuracion").upsert({"clave": "tpl_cumple", "valor": st.session_state.tpl_cumple}).execute()
                supabase.table("configuracion").upsert({"clave": "tpl_cobro", "valor": st.session_state.tpl_cobro}).execute()
                st.toast("Plantillas guardadas.", icon="✅", duration=3)
            except Exception as e:
                # Antes esto mostraba st.success: un mensaje verde para un
                # guardado que NO ocurrió. La plantilla se perdía al
                # cerrar la sesión y el usuario creía que estaba guardada.
                st.warning(
                    "⚠️ Las plantillas quedaron cambiadas **solo para esta "
                    "sesión**: no se pudieron guardar en la base, así que al "
                    "cerrar se pierden.")
                reportar_fallo(
                    "No se pudieron guardar las plantillas de WhatsApp en la "
                    "base de datos (hay que crear la tabla 'configuracion' "
                    "con columnas clave/valor)", e, aviso=False)

# ------------------------------------------
# MÓDULO 7: ANALÍTICA Y GRÁFICO AGRUPADO
# ------------------------------------------

    with tab_an_respaldo:
        ventas_db = leer("las ventas", _ventas_activas_cacheadas)
        gastos_db = [g for g in gastos_vigentes(leer("los gastos", _gastos_cacheados))
                     if str(g.get("categoria_gasto") or "")
                     not in (CATEGORIA_NO_CONTABLE, CATEGORIA_DEVOLUCION)]
        # -------------------------------------------------------------
        # Qué se cambió: el historial de correcciones (fase 28)
        # -------------------------------------------------------------
        st.markdown("### 🕵️ Qué se cambió")
        st.caption("Cada corrección hecha desde la app deja aquí qué había antes, qué "
                   "quedó, quién la hizo y cuándo: gastos, cobros, facturas, fichas, "
                   "historias y pagos a laboratorio.")
        if not tabla_existe("historial_cambios"):
            st.info("Para activarlo falta crear la tabla: migración "
                    "`fase28_historial_de_cambios.sql`.")
        else:
            _NOMBRE_TABLA = {
                "gastos_caja": "Gasto de caja", "pagos_saldos": "Cobro de saldo",
                "ventas_facturacion": "Factura", "pacientes": "Ficha de paciente",
                "historias_clinicas": "Historia clínica",
                "pagos_laboratorio": "Abono a laboratorio",
                "facturas_laboratorio": "Factura de laboratorio",
            }
            hc1, hc2, hc3 = st.columns(3)
            _dias_h = hc1.selectbox("Periodo", [7, 30, 90, 365], index=1, key="hist_dias",
                                    format_func=lambda d: f"Últimos {d} días")
            try:
                # Desde el comienzo de aquel día, para que la clave de la
                # caché no cambie en cada clic (se leía en cada uno).
                _hist = consulta(
                    "historial_cambios",
                    (("gte", "cuando", (now_co() - timedelta(days=_dias_h)).replace(
                        hour=0, minute=0, second=0, microsecond=0).isoformat()),),
                    orden=("cuando", True))
            except Exception as _e_h:
                _hist = []
                reportar_fallo("leer el historial de cambios", _e_h)
            _q_h = hc2.selectbox("Quién", ["Todos"] + sorted({h.get("quien") or "—" for h in _hist}),
                                 key="hist_quien")
            _t_h = hc3.selectbox("Qué", ["Todo"] + sorted({_NOMBRE_TABLA.get(h.get("tabla"), h.get("tabla"))
                                                           for h in _hist}), key="hist_tabla")
            _filas_h = [h for h in _hist
                        if (_q_h == "Todos" or (h.get("quien") or "—") == _q_h)
                        and (_t_h == "Todo" or _NOMBRE_TABLA.get(h.get("tabla"), h.get("tabla")) == _t_h)]
            if not _filas_h:
                st.info("No hay cambios anotados en ese periodo.")
            else:
                st.caption(f"{len(_filas_h)}{pl(len(_filas_h), ' cambio(s)')}, del más reciente al más antiguo.")
                st.dataframe(pd.DataFrame([{
                    "Cuándo": hora_co(h.get("cuando"), "%d/%m/%Y %H:%M"),
                    "Quién": h.get("quien") or "—",
                    "Qué": _NOMBRE_TABLA.get(h.get("tabla"), h.get("tabla")),
                    "Registro": h.get("registro"),
                    "Campo": h.get("campo"),
                    "Antes": h.get("antes") if h.get("antes") is not None else "(vacío)",
                    "Después": h.get("despues") if h.get("despues") is not None else "(vacío)",
                } for h in _filas_h]), use_container_width=True, hide_index=True)
        st.divider()
        st.markdown("### 💾 Respaldo completo de la base de datos")
        st.caption("Supabase, en el plan gratuito, **no hace copias "
                   "automáticas**: el único respaldo que existe es el que "
                   "descargues aquí. Hazlo cada tanto y guárdalo fuera del "
                   "computador.")
        st.warning("🔒 Este archivo lleva la historia clínica y los datos personales "
                   "de tus pacientes. Es para tu respaldo, en tu computador. "
                   "**No lo compartas con nadie** -- ni conmigo, ni por correo, ni "
                   "por WhatsApp. Si lo que quieres es que alguien revise las "
                   "cifras, usa la exportación de abajo.")
        st.caption(f"Son **{len(TABLAS_RESPALDO)} tablas**, cada una en su hoja: "
                   "los pacientes y sus historias, las facturas y sus abonos, "
                   "la caja, el inventario y sus movimientos, los laboratorios "
                   "y lo que se les paga, el cuaderno viejo entero y el "
                   "histórico del Excel.")

        if st.button("📥 Generar Respaldo Completo en Excel", type="primary", use_container_width=True,
                     key="btn_generar_respaldo"):
            with st.spinner(f"Leyendo {len(TABLAS_RESPALDO)} tablas..."):
                try:
                    datos, informe = armar_respaldo_completo()
                    st.session_state.respaldo_bytes = datos
                    st.session_state.respaldo_informe = informe
                    st.session_state.respaldo_hora = now_co()
                    st.toast("Respaldo listo: ya lo puedes descargar.", icon="✅", duration=3)
                except Exception as e:
                    # Si el respaldo no se puede armar, hay que decirlo y
                    # no dejar a medias el archivo anterior.
                    st.session_state.pop("respaldo_bytes", None)
                    st.session_state.pop("respaldo_informe", None)
                    st.error(f"No se pudo armar el respaldo: {type(e).__name__}: {e}")

        # El archivo se guarda en la sesión: así el botón de descarga no
        # desaparece al pulsarlo y se puede volver a bajar sin esperar
        # otra vez la lectura de todas las tablas.
        if st.session_state.get("respaldo_bytes"):
            informe = st.session_state.get("respaldo_informe") or []
            fallaron = [r for r in informe if r["error"]]
            total_filas = sum(r["filas"] or 0 for r in informe)
            _bytes = len(st.session_state.respaldo_bytes)
            peso = (f"{_bytes / (1024 * 1024):.1f} MB" if _bytes >= 1024 * 1024
                    else f"{_bytes / 1024:.0f} KB")
            hora = st.session_state.get("respaldo_hora") or now_co()

            if fallaron:
                st.error(
                    f"⚠️ El respaldo salió INCOMPLETO: {len(fallaron)} de "
                    f"{len(informe)} tablas no se pudieron leer. Lo que falta "
                    "no está en el archivo:\n\n"
                    + "\n".join(f"- **{r['tabla']}**: {r['error']}" for r in fallaron))
            else:
                st.success(
                    f"Respaldo listo: **{len(informe)} tablas**, "
                    f"**{total_filas:,}** filas, {peso} "
                    f"(generado a las {hora.strftime('%H:%M')})".replace(",", "."))

            st.download_button(
                label="📥 Descargar Respaldo Completo (.xlsx)",
                data=st.session_state.respaldo_bytes,
                file_name=f"RespaldoCompleto_BoomerangVision_"
                          f"{hora.strftime('%Y-%m-%d_%H%M')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                type="primary", key="btn_bajar_respaldo")

            st.caption("Guárdalo FUERA del computador (una memoria USB, un "
                       "disco externo, tu correo personal). Un respaldo que "
                       "vive en el mismo equipo que todo lo demás no es un "
                       "respaldo.")

            with st.expander(f"Ver qué lleva el archivo ({total_filas:,} filas)"
                             .replace(",", ".")):
                for grupo in ("Negocio", "Histórico", "Migraciones"):
                    delgrupo = [r for r in informe if r["grupo"] == grupo]
                    if not delgrupo:
                        continue
                    st.markdown(f"**{grupo}** — "
                                f"{sum(r['filas'] or 0 for r in delgrupo):,} filas"
                                .replace(",", "."))
                    st.dataframe(
                        pd.DataFrame([{
                            "Tabla": r["tabla"],
                            "Hoja del Excel": r["hoja"],
                            "Filas": "no se pudo leer" if r["error"]
                                     else f"{r['filas']:,}".replace(",", "."),
                        } for r in delgrupo]),
                        hide_index=True, use_container_width=True)


        st.divider()

        # -------------------------------------------------------------
        # Exportación para revisión externa
        # -------------------------------------------------------------
        # El Master Backup de arriba sirve para respaldar, no para
        # compartir: lleva pacientes e historias clínicas. Esto es lo
        # contrario -- lo mínimo para que alguien revise las cuentas,
        # con las columnas elegidas una por una.
        #
        # La lista de ventas es BLANCA, no negra: se nombran las columnas
        # que SÍ salen. Si mañana la tabla gana una columna nueva -- una
        # dirección, un diagnóstico -- queda fuera por defecto en vez de
        # colarse en el archivo sin que nadie se dé cuenta.
        COLS_VENTA_REVISION = [
            "numero_factura", "fecha_venta", "subtotal", "descuento", "total",
            "abono", "saldo", "metodo_pago", "estado", "estado_lab",
            "laboratorio", "origen_rx", "tipo_venta", "origen_registro",
            "recargo_pct", "recargo_valor", "fecha_entrega",
        ]
        COLS_GASTO_REVISION = [
            "id_gasto", "fecha_gasto", "descripcion", "monto", "tipo_gasto",
            "categoria_gasto", "metodo_pago",
        ]

        st.markdown("### 🔍 Exportar para revisión")
        st.caption("Para cuando quieras que alguien de fuera mire las cifras. "
                   "Sale lo justo para entender el dinero: **ni un dato de "
                   "paciente, ni una fórmula, ni un diagnóstico**. De las "
                   "ventas salen los importes y el estado, nunca de quién son.")

        meses_exp = st.slider("Meses a exportar", 1, 24, 3, key="meses_export_rev")
        st.caption("Cuantos menos meses, más fácil de revisar. Tres suele "
                   "bastar para ver lo reciente.")
        _corte_exp = (now_co() - pd.DateOffset(months=meses_exp)).replace(
            hour=0, minute=0, second=0, microsecond=0)

        def _csv_recortado(filas, columnas, campo_fecha):
            """Filas del periodo, solo con las columnas de la lista blanca."""
            if not filas:
                return None, 0
            df = pd.DataFrame(filas)
            if campo_fecha in df.columns:
                _f = pd.to_datetime(df[campo_fecha], format="ISO8601",
                                    errors="coerce", utc=True)
                df = df[_f >= pd.Timestamp(_corte_exp).tz_convert("UTC")]
            # reindex y no [columnas]: si una columna aún no existe en la
            # base, sale vacía en vez de reventar la exportación entera.
            df = df.reindex(columns=columnas)
            return df.to_csv(index=False).encode("utf-8-sig"), len(df)

        _hoy_txt = now_co().strftime("%Y-%m-%d")
        exp1, exp2 = st.columns(2)

        csv_g, n_g = _csv_recortado(gastos_db, COLS_GASTO_REVISION, "fecha_gasto")
        if csv_g is not None:
            exp1.download_button(
                f"📥 Gastos ({n_g} filas)", data=csv_g,
                file_name=f"gastos_revision_{_hoy_txt}.csv", mime="text/csv",
                use_container_width=True)
        else:
            exp1.caption("Sin gastos en el periodo.")

        csv_v, n_v = _csv_recortado(ventas_db, COLS_VENTA_REVISION, "fecha_venta")
        if csv_v is not None:
            exp2.download_button(
                f"📥 Ventas ({n_v} filas)", data=csv_v,
                file_name=f"ventas_revision_{_hoy_txt}.csv", mime="text/csv",
                use_container_width=True)
        else:
            exp2.caption("Sin ventas en el periodo.")

        with st.expander("¿Qué sale exactamente en cada archivo?"):
            st.markdown(
                "**Gastos:** " + ", ".join(f"`{c}`" for c in COLS_GASTO_REVISION)
                + "\n\n**Ventas:** " + ", ".join(f"`{c}`" for c in COLS_VENTA_REVISION)
                + "\n\nNo sale **ninguna** columna de la tabla de pacientes ni de "
                  "historias clínicas. De las ventas quedan fuera a propósito el "
                  "nombre, el documento y el teléfono del titular, y toda la "
                  "fórmula: `rx_final_od`, `rx_final_oi`, `adicion`, `dp`, `av_*`. "
                  "Las descripciones de los gastos sí llevan nombres de tu equipo "
                  "(«nómina Rosa»), porque sin ellas no se puede clasificar nada."
            )

# El panel flotante va al final del script: así queda por encima de
# todo lo que haya dibujado el módulo, sea cual sea.
if st.session_state.get("user_info"):
    st.markdown(CSS_PANEL_FLOTANTE, unsafe_allow_html=True)
    panel_historial_flotante()

# =====================================================================
# AVISO DE CAMBIOS SIN GUARDAR — respaldo con beforeunload del navegador
# =====================================================================
# El diálogo de confirmación (_confirmar_salida_sin_guardar) cubre la
# navegación DENTRO de la app (cambiar de módulo con el sidebar). Pero
# si la persona cierra la pestaña o recarga el navegador directamente,
# Streamlit nunca se entera de eso -- por eso también se activa el
# aviso NATIVO del navegador (beforeunload), como respaldo para ese caso.
#
# Tiene que ir por st.components.v1.html y NO por st.markdown: este último
# inyecta el HTML con innerHTML, y los <script> insertados así no se
# ejecutan nunca. components.html lo monta en un iframe con su propio
# documento, donde el script sí corre; desde ahí se alcanza la pestaña
# real con window.parent.
if st.session_state.get("user_info"):
    _hay_cambios_js = "true" if hay_cambios_sin_guardar() else "false"
    components.html(f"""
        <script>
        (function() {{
            var win = window.parent || window;
            if ({_hay_cambios_js}) {{
                win.onbeforeunload = function(e) {{
                    e.preventDefault();
                    e.returnValue = "";
                    return "";
                }};
            }} else {{
                win.onbeforeunload = null;
            }}
        }})();
        </script>
    """, height=0)
