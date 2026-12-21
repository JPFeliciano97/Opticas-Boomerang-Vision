---
name: boomerang-vision-streamlit-ui
description: Reglas técnicas, convenciones y hechos de los datos para trabajar en el ERP de Boomerang Visión (óptica colombiana, app Streamlit + Supabase, app.py de ~12.000 líneas). Úsala SIEMPRE que se vaya a tocar este proyecto -- la interfaz (pestañas, botones, formularios, layout, CSS), la lógica de negocio (facturación, consultorio, inventario, caja, laboratorios), los datos migrados del cuaderno viejo, la impresión de facturas, el caché, o las pruebas. Consúltala antes de escribir cualquier st.form(), st.tabs(), st.dialog(), st.expander(), st.pills(), st.toast(), st.date_input() o number_input con botones +/-, antes de tocar algo que lea o escriba en Supabase, y antes de dar por bueno un cambio sin correr las pruebas de pruebas/. Evita errores de runtime ya confirmados en producción (StreamlitInvalidFormCallbackError, StreamlitAPIException), varios intentos fallidos de CSS que ya se probaron, y errores de datos que llegaron a verse en pantalla (un proveedor llamado "NAN", la fórmula de otro paciente en una ficha, un gasto registrado dos veces).
---

# UI/UX para el ERP de Boomerang Visión (Streamlit + Supabase)

Este proyecto es un ERP en Streamlit para una óptica en Colombia, con Supabase como
base de datos. Esta skill resume las reglas técnicas duras y las convenciones de
diseño ya establecidas, aprendidas a lo largo de muchísimas iteraciones reales
(incluyendo errores en producción que ya se diagnosticaron y corrigieron). El
objetivo es no repetir esos mismos errores al seguir tocando la interfaz.

## Antes de tocar la interfaz: lee esto primero

Streamlit re-ejecuta el script COMPLETO en cada interacción. No es una SPA con
estado persistente en el navegador -- cualquier cambio de interfaz debe pensarse
bajo ese modelo. Las siguientes son restricciones DURAS del framework, no
preferencias de estilo -- ignorarlas produce errores reales, no solo un resultado
subóptimo.

### 1. `on_change` está PROHIBIDO en widgets dentro de un `st.form()`

Streamlit lanza `StreamlitInvalidFormCallbackError` en tiempo de ejecución (no en
el momento de escribir el código) si cualquier widget dentro de un `st.form()`
tiene `on_change=`. Esto ya rompió la app en producción una vez en este proyecto.

**Si necesitas corregir un valor mientras se escribe (ej: forzar signo negativo,
reformatear moneda) y el campo está dentro de un form:** no se puede hacer en
vivo. Aplica la corrección a la variable Python DESPUÉS del submit, justo antes
de guardar en la base de datos -- no en el widget.

```python
# ✅ Fuera de un form: on_change funciona en vivo
st.number_input("Cilindro OD", key="cil_od", on_change=force_negative_cyl, args=("cil_od",))

# ❌ Dentro de un st.form(): esto revienta en producción
with st.form("mi_form"):
    st.number_input("Cilindro OD", key="cil_od", on_change=force_negative_cyl, args=("cil_od",))

# ✅ Dentro de un form: corregir DESPUÉS del submit
with st.form("mi_form"):
    cil_od = st.number_input("Cilindro OD", key="cil_od")
    enviar = st.form_submit_button("Guardar")
if enviar:
    cil_od = -abs(cil_od) if cil_od > 0 else cil_od  # corrección aquí, no en el widget
```

Antes de agregar CUALQUIER `on_change` a un campo, confirma si está dentro de un
`with st.form(...):` recorriendo hacia arriba en la indentación. Si el proyecto ya
tiene decenas de forms, un `grep -n "st.form("` rápido contra el rango de líneas
del campo confirma esto en segundos.

### 2. No se puede asignar a `st.session_state[key]` después de que ese widget ya se renderizó en la misma ejecución

Causa `StreamlitAPIException`. El patrón seguro y ya establecido en este proyecto
es el de **trigger flags procesados en un bloque centralizado al inicio del
script**, antes de que se rendericen los módulos:

```python
# Al final de una acción de guardado, en vez de tocar los campos directamente:
st.session_state.trigger_clear_mi_formulario = True
st.rerun()

# Y en un bloque centralizado AL PRINCIPIO del archivo (antes de cualquier módulo):
if st.session_state.get("trigger_clear_mi_formulario"):
    st.session_state.campo_x = ""
    st.session_state.campo_y = 0.0
    st.session_state.trigger_clear_mi_formulario = False
```

Esto también aplica a "prellenar" un campo antes de mostrarlo (ej: cargar los
datos de un paciente en un formulario tras un clic en "Editar") -- es seguro
SIEMPRE que la asignación ocurra en el código ANTES de que ese widget específico
se declare en esa misma pasada del script.

### 3. Cambiar de pestaña desde Python: sí se puede, con `key` y `on_change`

Hasta Streamlit 1.4x no había forma, y esta regla decía lo contrario. Con la
versión del proyecto (1.67) `st.tabs` acepta `key=` y `on_change="rerun"`:
entonces la pestaña abierta vive en `st.session_state[key]` (su etiqueta) y
se puede cambiar desde un callback, antes de que las pestañas se dibujen
(regla 2). Es lo que hace «🔍 Buscar Factura» en Facturación:

```python
tabs = st.tabs([TAB_A, TAB_B], key="tabs_x", on_change="rerun")

def _ir_a_b(numero):           # on_click de un botón
    st.session_state.campo_de_b = numero      # prellenar la pestaña
    st.session_state.tabs_x = TAB_B            # y abrirla
```

Cuidado: con `on_change` cada cambio de pestaña vuelve a ejecutar el script.
Y NO te saltes el contenido de las pestañas cerradas con `tab.open`: un
widget que no se dibuja pierde su valor, y se borraría lo escrito a medias
(una venta, un formulario). Dibuja todas siempre.

Sigue sin valer la pena reemplazar `st.tabs()` por botones: ya se intentó y
el usuario prefirió las pestañas nativas.

### 4. Estilizar `st.tabs()` con CSS dirigido a clases internas de BaseWeb NO es confiable

Se intentó 2-3 veces en este proyecto (separar visualmente un grupo de tabs del
resto, aplanar la apariencia de botones para que parecieran tabs) apuntando a
selectores como `[data-baseweb="tab-list"] button:nth-child(...)`, y ninguno
tomó efecto de forma verificable. **El único selector CSS confirmado y
documentado que sí funciona en este framework es `.st-key-<key>`**, disponible
cuando el contenedor/widget tiene un parámetro `key=` explícito:

```python
st.markdown("""
    <style>
    .st-key-mi_contenedor button { background-color: transparent; border: none; }
    </style>
""", unsafe_allow_html=True)
with st.container(key="mi_contenedor"):
    st.button("Ejemplo")
```

Antes de escribir CSS dirigido a clases internas de Streamlit/BaseWeb que no
sean `.st-key-`, hay que verificarlo con una fuente actual (documentación oficial
o foro de la comunidad de Streamlit) -- no asumir la estructura del DOM interno.
Ya ha fallado repetidamente por esa vía.

### 5. `st.expander(expanded=...)` solo fija el estado INICIAL, no lo controla en vivo

Para forzar que un expander se abra o cierre como reacción a una acción (ej:
contraerlo automáticamente tras un clic en otro botón), hay que leer y escribir
explícitamente una key propia de session_state, referenciada en el parámetro
`expanded=`:

```python
with st.expander("Título", expanded=st.session_state.get("mi_expander_abierto", False)):
    ...
    if st.button("Acción que debe contraer el panel"):
        st.session_state.mi_expander_abierto = False  # antes del próximo render
        st.rerun()
```

**Ojo:** revisa TODOS los puntos del código que tocan esa misma key. En este
proyecto un bug tardó dos rondas en resolverse porque había otros dos lugares
(una limpieza al cambiar de módulo, y un guardado exitoso en otro flujo) que
reescribían la key a `True` sin que fuera obvio a primera vista. Antes de dar por
buena una corrección de este tipo, busca TODAS las asignaciones a esa key, no
solo el lugar donde se nota el síntoma.

### 6. Los botones +/- de `number_input` son límites duros del lado del cliente

Con `min_value=0`, el botón "-" queda deshabilitado exactamente en 0 -- y como
está deshabilitado, ningún `on_change` se dispara (el valor nunca cambia). No hay
forma de interceptar "el usuario intentó bajar de 0" directamente.

**Para lograr un comportamiento "circular" (ej: un ángulo de 0° a 175° en pasos
de 5°, donde bajar de 0 debería dar la vuelta a 175):** amplía el rango real un
paso de más en cada extremo (`min_value=-5, max_value=180` en vez de `0, 175`),
para que el botón nunca quede deshabilitado, y corrige el valor con `on_change`
en cuanto se sale del rango útil real:

```python
def wrap_valor(key):
    v = st.session_state.get(key, 0)
    if v < 0: st.session_state[key] = 175
    elif v > 175: st.session_state[key] = 0

st.number_input("Ángulo", min_value=-5, max_value=180, step=5, key="mi_angulo", on_change=wrap_valor, args=("mi_angulo",))
```

Si el campo está dentro de un `st.form()` (regla 1), esta corrección se hace
sobre el valor devuelto, después del submit -- no vía `on_change`.

### 7. `st.dialog()` funciona en el navegador real, pero `AppTest` (testing) no ejecuta los botones internos

Confirmado como bug conocido del propio framework de Streamlit, no del código de
este proyecto: si estás escribiendo pruebas automatizadas con `streamlit.testing.v1.AppTest`
para un flujo que usa `st.dialog()`, los clics en botones DENTRO del diálogo no
disparan su callback en el entorno de pruebas (sí funcionan en producción). No
pierdas tiempo depurando "por qué mi código no se ejecuta" si el síntoma es
específicamente eso -- es una limitación externa conocida, verifica el resto del
flujo (que el diálogo se abra/cierre en las condiciones correctas) y sigue
adelante.

### 8. El icono `?` de `help=` se alinea a la COLUMNA, no a la etiqueta

`help=` no pone el `?` al lado del texto de la etiqueta: lo empuja al extremo
derecho del contenedor donde vive el widget. Si el campo está dentro de una
columna ancha, o si es el único campo de una fila a ancho completo, el icono se
va a cientos de píxeles de su etiqueta y además estira la altura de esa fila,
desalineando los campos vecinos.

Esto ya se corrigió una vez en este proyecto y volvió a colarse. Medido en el
navegador real, tres campos de Inventario tenían su `?` a **309 px, 309 px y
1.024 px** de la etiqueta a la que pertenecía.

**Comprobación obligatoria antes de dar por bueno cualquier formulario nuevo o
retocado:** mide en el navegador la distancia horizontal entre cada icono `?` y
el final del texto de su etiqueta. Si pasa de ~100 px, quita el `help=` y pon
ese texto en un `st.caption()` justo debajo del campo.

```python
# Ejecutar contra la página ya renderizada (Playwright, page.evaluate)
const filas = [...document.querySelectorAll('[data-testid="stTooltipIcon"]')].map(ic => {
  const lbl = ic.closest('[data-testid="stWidgetLabel"], label')
                ?.querySelector('p, div');
  if (!lbl) return null;
  const a = lbl.getBoundingClientRect(), b = ic.getBoundingClientRect();
  return { etiqueta: lbl.innerText.trim().slice(0, 40), distancia: Math.round(b.left - a.right) };
}).filter(Boolean);
console.table(filas);   // cualquier distancia > 100 hay que corregirla
```

Regla práctica para no tener que medir: **`help=` solo es aceptable en campos
estrechos** (columnas de un tercio o menos, donde el `?` cae físicamente cerca).
Para todo lo demás, la ayuda va en un `st.caption()` -- se lee sin pasar el ratón
por encima, que además es lo que hace falta en tablet.

### 9. Hay una regla global de CSS que gana a `.st-key-` aunque pongas `!important`

El CSS global de la app pinta un borde a TODOS los bloques verticales:

```css
[data-testid="stLayoutWrapper"] > [data-testid="stVerticalBlock"] {
    border: 1px solid #d0d0d0 !important;
    border-radius: 10px !important;
    padding-bottom: 6px !important;
}
```

Eso son **dos selectores de atributo (peso 0,2,0)**, y una sola clase
`.st-key-mi_panel` pesa 0,1,0. Con `!important` en los dos lados gana el de más
peso, o sea el global. Es exactamente el bug del "borde extra" del panel
flotante: se quitaba el borde en la regla del panel y seguía ahí.

**La forma correcta de ganarle** es subir el peso del selector propio, no repetir
`!important`:

```css
/* 0,1,0 -- PIERDE contra la regla global */
.st-key-bv_flotante { border: none !important; }

/* 0,2,0 -- gana */
[data-testid="stVerticalBlock"].st-key-bv_flotante { border: none !important; }
```

Un `:not(...)` también añade peso por sí solo, si hace falta otro truco. Y si
estás depurando un borde o un fondo que "no se quita", lo primero es buscar la
regla global, no añadir más `!important`.

Dato suelto por si lo necesitas: el gris del borde al pasar el ratón es
`#b8b8b8`. Y **no midas un color justo después de hacer clic** -- el estado
`:active`/`:focus` te devuelve otro valor y acabas "arreglando" algo que no
estaba roto (ya pasó).

### 10. `st.pills` se DESELECCIONA al volver a pulsar la opción activa

Un `st.pills` no es un grupo de radios: si pulsas la opción que ya está activa,
la suelta y devuelve `None`. En el DOM se dibuja como `<button role="radio">`,
así que parece un radio y no lo es.

Consecuencias prácticas:

- Si la opción que quieres ya viene elegida por defecto (por ejemplo "Fórmula del
  Sistema" en Nueva Venta), **no la pulses**: la apagarías.
- Al leer el valor hay que contar con `None`, no solo con las opciones válidas.

### 11. Un `st.info`/`st.success` justo antes de `st.rerun()` no se ve nunca

El `st.rerun()` vuelve a dibujar la página desde cero y se lleva el mensaje por
delante. Para avisar de algo que ocurre justo antes de un rerun, el proyecto ya
tiene el patrón del toast global:

```python
st.session_state.global_toast = "Factura #1234 actualizada."
st.rerun()
```

Hay un bloque al principio de `app.py` que lo recoge y lo muestra con
`st.toast(...)`. Este error ya estaba documentado en el propio archivo y se
volvió a cometer: antes de poner un aviso, mira si después hay un `st.rerun()`.

**Ojo al probar:** un `st.toast` se desvanece solo en unos segundos. No se puede
comprobar en una prueba con una espera fija de 8 segundos (ya falló así). Para
verificar que algo se guardó, lee la base; para verificar la pantalla, mira algo
estable (que el formulario se cerró, que no hay alerta de error).

### 12. El `<input>` de `st.date_input` está ESCONDIDO fuera de la pantalla

En esta versión de Streamlit el campo de fecha que se ve no es un `<input>`: el
input de verdad vive en un contenedor `hidden-dateinput-container` con
`position: fixed` en las coordenadas `-1,-1`, y lo visible es un campo propio de
react-aria partido en tres trozos con `role="spinbutton"` -- día, mes y año.

Por eso **no se puede hacer clic en él, ni rellenarlo, ni enfocarlo y teclear**:
el `fill()` escribe en un campo que nadie mira y la pantalla se queda en la fecha
anterior. Esto tuvo la prueba del cuadre de caja mirando siempre el día de hoy
(todo en ceros) sin que fallara.

La forma que funciona está en el arnés de pruebas (`comun.poner_fecha`): hacer
clic en el primer trozo y teclear día, mes y año seguidos; cada trozo salta al
siguiente solo.

### 13. El caché puede dejar la pantalla mintiendo: hay que limpiarlo al escribir

Los datos se leen con envoltorios `@st.cache_data(ttl=60)` sobre
`traer_todas_las_filas(...)`, que pagina de 1.000 en 1.000 porque PostgREST no
devuelve más de 1.000 filas por petición (si alguna vez ves justo 1.000 filas de
algo, es esto, no es que haya 1.000).

**Ya no hace falta llamar a `limpiar_cache_datos()` a mano después de escribir:**
`supabase` es un `_ClienteQueLimpia`, y CUALQUIER `insert`/`update`/`upsert`/
`delete` vacía las cachés al ejecutarse (comprobado con la librería real,
supabase 2.34.1). Antes dependía de cada guardado y ~19 no lo hacían; el bug real
fue el número de factura sugerido que seguía siendo el ya usado. Las cachés son
del servidor: un guardado de una persona refresca lo que ven las demás. Si añades
una función con `@st.cache_data` nueva, súmala a la lista de
`limpiar_cache_datos()` o no se vaciará.

**Lecturas que se repiten en cada clic: `consulta()`, no la base directa.**
Streamlit corre el módulo entero, con TODAS sus pestañas, en cada interacción:
una lectura suelta se paga en cada número que se escribe. `consulta(tabla,
filtros=(("eq", col, v), ("gte", col, v), ...), columnas=, orden=(col, desc),
todas=True)` lee con 5 min de caché (solo cuentan para cambios hechos por fuera de la app). Mídelo con `pruebas/visual/tiempos.py`
(cuenta consultas por clic; los ms locales no son los de producción, el número de
idas a la base sí). Dos cuidados:
- Una clave con `now_co()` y segundos cambia en cada clic y la caché no sirve:
  redondea a la hora (`.replace(minute=0, second=0, microsecond=0)`).
- **La comprobación de duplicado justo antes de guardar va EN VIVO**
  (`supabase.table(...)...execute()`), nunca con la lista en caché: es la que
  tiene que ver lo que otra persona acaba de registrar.

### 14. El panel flotante usa `@st.fragment`, y eso cambia cómo se recarga

El buscador flotante de historial está dentro de un `@st.fragment`, así que
dentro de él hay que usar `st.rerun(scope="fragment")`: un `st.rerun()` normal
recarga la página entera y cierra el panel. Si añades algo ahí dentro, mira
primero en qué fragmento estás.

### 15. Quién ve qué módulo está escrito a mano en `app.py`

El módulo de Consultorio solo se le muestra a una lista de documentos concretos:

```python
clinica_mods = ["👨‍⚕️ Consultorio"] if (user_rol == "admin" and user_id in ["...", "..."]) \
               or user_rol == "doctor_limitado" else []
```

Dos cosas importantes: (a) si cambias esa lista, el módulo desaparece para quien
lo usa a diario; (b) el arnés de pruebas **no copia esos documentos**, los lee de
`app.py` con una expresión regular, para no duplicar cédulas de personas reales
en el repositorio y para que las pruebas sigan funcionando si la lista cambia.

A futuro esto debería vivir en la base (un rol por usuario), no en el código.

## Convenciones de diseño ya establecidas en este proyecto

- **Paleta**: negro / blanco / rojo, y hay DOS rojos con papeles distintos:
  - **`#d50000`, el rojo de acción** (botones, cualquier cosa con texto encima).
    Está en `.streamlit/config.toml` como `primaryColor`. Es el que hay que usar
    cuando algo tiene que destacar y lleva letra: da 5,48:1 de contraste con
    blanco, por encima del 4,5:1 que pide la norma.
  - **`#e57373`, el rojo de marca** (`COLOR_MARCA` en `app.py`), que **se queda
    solo en adornos sin texto encima** -- bordes, líneas, iconos. Como color de
    botón daba 2,99:1, medido en los botones reales, y por eso se dejó de usar
    ahí. Para lo secundario también hay rosa `#ffb8b8`.

  No inventes un rojo nuevo, y sobre todo no escribas un color a mano: hay una
  paleta semántica con nombres (`COLOR_MARCA`, `COLOR_EXITO`, `COLOR_ALERTA`,
  `COLOR_INFO`, `COLOR_URGENTE`) que existe precisamente porque llegó a haber
  tres verdes distintos y tres ámbares para el mismo significado.
- **El tema vive en `.streamlit/config.toml`**, no en CSS inyectado: eso
  reemplazó ~250 líneas de `!important` y hace que Streamlit genere los estilos
  correctos para todos los widgets. Antes de escribir CSS para un color, un
  fondo o una tipografía, mira si es una opción del tema.
- **Al dueño se le habla de TÚ**, no de usted -- él lo pidió así. Vale tanto
  para la conversación como para los textos de la aplicación.
- **Idioma**: todo en español (Colombia), incluyendo mensajes de error,
  `st.warning`/`st.error`/`st.success`, labels de campos y nombres de columnas
  mostradas al usuario.
- **Encabezados de sección**: usa la función auxiliar `styled_header(texto, emoji)`
  ya existente en vez de un `st.markdown("# ...")` suelto, para mantener el
  estilo consistente entre módulos.
- **Formato de moneda**: usa siempre `format_currency_co(valor)` para mostrar
  pesos colombianos -- separador de miles con punto, nunca coma ni apóstrofe, y
  preserva el signo negativo (una "ganancia neta" en pérdida debe poder verse
  como negativa, no perder el signo).
- **Hora/fecha**: usa siempre `now_co()` para la hora actual (Colombia, GMT-5) en
  vez de `datetime.now()` puro. Postgres/Supabase normaliza `timestamptz` a UTC al
  devolverlo -- cualquier comparación de fecha/mes/hora sobre un valor leído de
  la base de datos necesita convertirse explícitamente a hora Colombia antes de
  comparar (`hora_co(valor, formato)` ya existe para esto).
- **Limpiar un formulario tras guardar**: usa el patrón de trigger flag (regla 2),
  nunca asignación directa a los campos después del botón de guardado.
- **Auditoría en acciones sensibles**: cualquier UPDATE que modifique datos ya
  guardados (anular, editar, corregir un dato) debe incluir
  `**sello_auditoria()` en el diccionario del update -- ya existe esta función
  auxiliar y registra quién hizo el cambio y cuándo.
- **Si un guardado puede fallar, úsalo con `reportar_fallo()`**, nunca con un
  `except: pass`. Esa función deja el fallo en el registro del servidor (con
  traza y usuario) y lo apunta en la sesión para que se vea en pantalla hasta
  que alguien lo lea. Lo que se le pasa como primer argumento se le muestra al
  usuario tal cual, así que se escribe diciendo **qué quedó sin hacer**: no
  "error en update", sino "la factura se guardó, pero el nombre no se actualizó
  en la ficha del paciente". Un `st.warning` suelto no sirve si después hay un
  `st.rerun()` (regla 11), y un `st.toast` se desvanece: para un fallo eso es
  insuficiente.
  - Un `except: pass` sigue estando bien cuando lo que falla es interpretar un
    dato y hay un valor de reserva razonable (una fecha que no se puede leer se
    queda como está). La regla es por consecuencia, no por forma: **si el
    usuario podría creer que guardó algo que no está, hay que decirlo.**
- **Validar antes de guardar, no después**: los campos de documento de
  identificación deben pasar por `documento_parece_valido()` (Consultorio, admite
  alfanumérico) o `es_documento_numerico()` (Facturación, solo dígitos) antes de
  persistir -- ya existe este patrón para evitar que se repita el bug real de un
  nombre tecleado por error en el campo de documento.

## Los datos con los que de verdad trabajas

Casi todos los errores que han llegado a verse en pantalla no eran de interfaz:
eran de dar por supuesto algo de los datos. Esto está medido sobre la base real.

- **Las graduaciones están escritas a mano, como texto.** Las columnas numéricas
  de `historias_clinicas` (`esfera_od`, `cilindro_od`, `eje_od`...) están
  **vacías en las 3.546 filas**: todo vive en campos de texto, y cada persona lo
  escribió a su manera -- con coma, con punto, sin separador (`-075` son 0,75),
  con grados (`x 0°`), con erratas (`+1,00.5,50X0`). Para pasar eso a números
  está `_rx_a_numeros`, y la regla es **antes de inventar un número, no devolver
  nada**: una graduación mal leída acaba en unas gafas mal hechas. Hay un
  catálogo de 325 formas reales de escribirlo en
  `pruebas/arnes/datos/formas_rx_muestra.json`.
- **`origen` distingue lo migrado de lo nuevo**: `LEGADO` (volcado del cuaderno
  viejo) o `ACTUAL` (registrado en el sistema). Cualquier cuenta que se le
  presente al usuario como *tarea pendiente* tiene que excluir los `LEGADO`:
  entraron con el estado que tuvieran el día del volcado y nadie los va a cerrar
  uno por uno. El aviso de trabajos sin entregar decía 98 (el más antiguo, siete
  años y medio) cuando de verdad eran 21.
- **El NaN de pandas es verdadero para Python.** `str(x or "")` sobre un NaN
  devuelve el texto `"nan"`, y así apareció en la gráfica de proveedores un
  laboratorio llamado **NAN** que era el más grande de todos: eran las 4.403
  facturas sin laboratorio. Para vaciar un valor hay que usar `pd.isna` dentro de
  un `try` (cubre `None`, el NaN de numpy y el `NA` de pandas; `isinstance(x,
  float)` NO cubre `pd.NA`).
- **Los números de factura del cuaderno se repiten** entre años y entre hojas, así
  que el número por sí solo no sirve para enlazar una fila antigua con una
  factura: tienen que cuadrar también la hoja y la fecha
  (`legado_cuadra_con_factura`, con `HOJAS_NUMERO_NO_ES_FACTURA` y un margen de 7
  días). Si se afloja esto, a un paciente le aparece en su ficha el trabajo de
  otra persona de otro año, que es el peor error posible aquí.
- **Una cédula puede tener tres personas dentro.** Al importar el Excel la columna
  se arrastró hacia abajo y hay filas seguidas con el mismo documento siendo
  gente distinta. Por eso la ficha reparte: lo que coincide por nombre se muestra
  como suyo, lo demás se aparta **con su nombre a la vista** para poder
  corregirlo. Nunca te fíes solo de la cédula.
- **Dos personas pueden compartir el celular** (una madre y su hija). La regla de
  "es la misma persona" perdona letras de MÁS o de MENOS, pero no letras
  CAMBIADAS, justo para que dos hermanas (`MARIA` / `MARTA` con el mismo
  apellido) no se mezclen. Un aviso de más se confirma de un vistazo; dos fichas
  mezcladas no se ven nunca.
- **La fecha `2019-01-01` no es una visita: es "no se sabe".** El volcado se la
  puso a las 798 historias que no traían fecha, y para **537 pacientes** es la
  más reciente que tienen. Cualquier pantalla que calcule "cuánto hace que no
  viene" tiene que decir que esa fecha no es fiable en vez de restar desde ella.
  Está en `nucleo/formato.FECHA_DEL_VOLCADO`.
- **Quien lleva mucho sin venir no estaba en ninguna lista.** El Control Anual
  miraba solo de 330 a 400 días: 27 personas, contra **2.315** que ya pasaron el
  año y quedaban fuera (100 de 1 a 2 años, 532 de 2 a 4, 1.683 de más de 4). Hoy
  se eligen por tramo (`nucleo/formato.TRAMOS_CONTROL`) y el selector dice
  cuánta gente hay en cada uno. Si añades un tramo, que no deje huecos ni se
  pise con otro: `pruebas/unitarias/prueba_hace_cuanto.py` lo comprueba día a
  día hasta los 16 años.
- **La ocupación y la dirección salieron del Excel, no del sistema.** La hoja
  HISTORIAS CLINICAS las traía y la base las tenía casi vacías (94 fichas con
  ocupación, 116 con dirección). La fase 26 las subió: **2.301 y 1.666**. La
  tabla `importado_excel_historias` guarda las dos versiones, la del Excel tal
  cual y la limpia, y `tools/importar_excel_historias.py` rehace el proceso.
- **Al limpiar texto escrito a mano, lo que importa es lo que NO se corrige.**
  Un corrector por parecido convierte "SOLDADO PROFESIONAL" (grado militar) en
  "SOLDADOR", "EST. PSICOLOGIA" en "PSICOLOGA", y CONTADOR en CONTADORA, que
  es cambiarle el género a la persona. La regla que lo evita: **solo se
  corrige una palabra si el cambio es INTERIOR** (las dos últimas letras
  coinciden). Las erratas de dedo caen en medio; las diferencias de
  terminación son otra palabra. Está en `prueba_limpiar_ocupacion.py`.
- **La fecha de un gasto migrado no tiene hora.** Los que vienen del volcado
  tienen `00:00:00`, y de ahí sale la heurística `_registrado_en_sistema`. No es
  elegante, pero es el único dato que los distingue.
- **Hay cuatro tablas `historico_*` con 23.714 filas que la app no lee nunca.**
  Antes de "arreglar" algo que falta, comprueba si el dato está ahí.
- **El nombre de la FICHA manda sobre el de la historia en todas las pantallas.**
  De ahí que crear una ficha con el nombre equivocado sea PEOR que no crearla:
  empieza a tapar el nombre correcto del paciente. Por eso las migraciones de
  fichas dejan fuera, a propósito, todo documento con dudas.
- **Las fichas se crearon en dos fases y queda una cola de revisión.** La
  `pacientes` tenía 168 fichas contra 2.854 documentos con historia; la fase 23
  creó 2.573, la fase 24 otras 85 y la fase 25 las 3 últimas, hasta **2.829**.
  Siguen sin ficha 78 documentos: **76 con varios nombres que decide una
  persona**, uno cuyo nombre es una fecha y otro que es solo un nombre de pila.
  A esos dos no se les crea ficha a propósito: una ficha con un nombre que no
  distingue a nadie tapa el de la historia sin aportar nada. Esos 76 viven en la tabla `revision_nombres_duplicados`
  (`decision`: `misma_persona` / `personas_distintas` / `por_decidir`) y se
  resuelven en **CRM → 🔍 Nombres por revisar**, que al marcar "misma persona"
  crea la ficha con el nombre elegido y lo apunta en `respaldo_fichas_creadas`.
  Lo que el script `tools/clasificar_nombres_duplicados.py` pudo decidir solo
  (un apellido que falta, una letra de más) ya está hecho.

## La factura no es HTML: es un PDF dentro de un componente

Esto cambió y hay código (y había pruebas) mirando el diseño viejo:

- La factura se arma con FPDF, se mete en un `components.html` como base64 (la
  variable `B64` dentro del componente) y se muestra en un `<iframe id="visor">`.
  **La clase `.bv-hoja` ya no existe**; si ves código buscándola, está muerto.
- El botón `#btnImp` **no llama a `window.print()`**: crea en la PÁGINA PRINCIPAL
  un iframe oculto (`bv-pdf-imprimir`) con el PDF como blob y le manda imprimir a
  ese iframe. Se crea en la página principal a propósito: si el blob se crea
  dentro del componente, la página no lo puede abrir. Y el iframe se oculta con
  `left:-9999px`, **no** con `display:none`, porque un iframe sin caja no termina
  de cargar el PDF y entonces no hay nada que imprimir.
- Para comprobar qué sale en el papel, lo correcto es leer **ese** PDF (el arnés
  tiene `pdf_para_imprimir()` y `texto_de_pdf()`), no una captura de pantalla ni
  el `pg.pdf()` de la página.
- **No dejes que una prueba llame al `print()` de verdad**: abrir la impresión
  real revienta la pestaña en un Chromium sin pantalla (no trae visor de PDF).
  Se intercepta `URL.createObjectURL` y se comprueba que el PDF se creó.

## Las pruebas: existen, están en el repositorio y hay que correrlas

```bash
python3.13 pruebas/ejecutar.py --unitarias   # las unitarias, ~15 segundos
python3.13 pruebas/ejecutar.py              # las 73, con navegador (~9 min, 4 a la vez)
python3.13 pruebas/ejecutar.py -k factura   # solo las que hablen de facturas
```

GitHub las corre todas en cada PR (`.github/workflows/pruebas.yml`).

Revisión visual (no son pruebas, dejan capturas para el agente
`revisor-visual`): `pruebas/visual/recorrido.py` (todas las pantallas, PC y
teléfono) y `pruebas/visual/flujos_venta.py` (Nueva Venta por dentro).

- Las 26 del navegador levantan `app.py` de verdad en un Chrome de verdad contra
  un Supabase de mentira (`pruebas/arnes/fakesupabase.py`, guarda en un JSON),
  cada una sobre su propia **copia** de una base de demo y en un puerto libre.
  **Nunca tocan la base real.**
- Las 15 unitarias no arrancan la interfaz: sacan de `app.py` solo las funciones
  que necesitan con `comun.funciones_de_app`. Si una función que una prueba pide
  ya no existe (se renombró, o se movió dentro de otra función), la prueba
  **falla** en vez de seguir con la mitad.
- Tres resultados: `PASA`, `FALLA` y `NO SE PUDO`. **El tercero cuenta como
  problema**, nunca como aprobado.
- **Cada prueba tiene que poder fallar.** Al traer este banco de pruebas al
  repositorio, seis de las del navegador -- consultorio, crear factura, editar
  factura, inventario, cuadre de caja y el doble clic en gastos, o sea los
  módulos centrales -- solo imprimían lo que encontraban: habrían dicho PASA con
  el sistema roto. Si escribes una prueba nueva, asegúrate de que hay un `ok()`
  que pueda dar falso, y de paso comprueba a mano que falla si rompes el código a
  propósito.
- **Se puede provocar un fallo a propósito** para comprobar que la aplicación lo
  dice en vez de callárselo: `app_corriendo(entorno_extra={"FAKE_FALLA":
  "movimientos_inventario:insert"})` hace que esa escritura reviente. Así está
  probado que una venta se guarda aunque falle su anotación de inventario, y que
  el aviso aparece en pantalla. Úsalo cada vez que toques un `reportar_fallo`.
- Detalle de qué cubre cada una, cómo añadir una y qué datos pueden entrar:
  `pruebas/README.md`.

## Probar la interfaz de verdad: trampas del DOM ya pagadas

Si vas a mirar la app con Playwright (es la única forma de comprobar de verdad un
cambio de interfaz), estas te van a pasar:

- **Las pestañas cerradas siguen en el DOM.** Un campo o una tabla de otra
  pestaña aparece en los selectores aunque no se vea. Filtra siempre por
  `visible=true`, o te acabas midiendo la tabla equivocada.
- **`st.dataframe` se pinta en un canvas**: el texto NO está en el DOM. Hay que
  leer las etiquetas de accesibilidad (`[role="gridcell"]`,
  `[data-testid="glide-cell"]`), y el arnés ya trae `celdas()` para eso. Ojo con
  el índice de columna: contar mal una columna me hizo reportar un fallo de
  ordenación que no existía.
- **El valor de un selectbox** está en el atributo `value` de su input, no en el
  texto de la página.
- **`help=` crea un botón duplicado de 0×0** que en móvil aparece ANTES en el
  orden del DOM. Si cuentas botones o pulsas "el primero", te toca el fantasma.
- **Nunca esperes ni midas con una espera fija** (`wait_for_timeout`). Si esperas
  1,65 s y luego mides, el número es tu propia espera; y la suite pasaba 21
  minutos en pausas así. Usa `quieta()`: espera a que Streamlit termine
  (`data-test-script-state` de `stApp` pasa de `running` a `notRunning`), a
  verlo ARRANCAR primero (hasta 2 s: con varias pruebas a la vez tarda) y medio
  segundo sin cambios en la página. Tras abrir la página, `app_lista()`.
- **La burbuja verde de confirmación** (st.toast) se queda 3 s en pantalla con
  su texto: si compruebas que algo YA NO aparece, lee solo la pantalla
  (`[data-testid="stMain"]`), no `body`.
- Y la regla general: **cuando una prueba "pasa" sin haber hecho lo que dice,
  sospecha de la prueba.** Tres de las de aquí llevaban tiempo buscando cosas que
  ya no existían (`.bv-hoja`, el campo de fecha, el campo de anular con otro
  nombre) e informaban "0 hojas" o se saltaban el flujo entero sin fallar.

## Lo que NO entra al repositorio

- **Ningún dato de paciente.** Ni nombres, ni celulares, ni documentos, ni
  direcciones -- tampoco dentro de una prueba, un fixture o un mensaje de commit.
  Las bases de demo usan documentos `10000000xx`, celulares `300123456x` y
  nombres inventados. Si un caso de prueba viene de un caso real, se cambian los
  nombres **conservando la forma** (las letras que cambian y dónde, los apellidos
  que sobran, la abreviatura): así la prueba sigue midiendo lo mismo.
- **Ninguna clave.** La `service_role` de Supabase y el `AUTH_SECRET` no se
  escriben en el repositorio ni se pegan en el chat: van en los secretos de
  Streamlit Cloud. El `.gitignore` ya cubre `.env` y `.streamlit/secrets.toml`.
- Si necesitas un dato real para investigar, úsalo en la carpeta temporal de la
  sesión y no lo copies al repositorio.

## RLS: ya está cerrado, no hay nada que tapar

Esto ya se revisó y se documentó en `migraciones/fase22_revision_rls.sql`.
Resumen, para no volver a abrir el tema:

Las 26 tablas tienen **RLS activo y cero políticas**. En Postgres eso **niega
todo**: las políticas solo CONCEDEN, así que la ausencia de políticas es el "no"
más cerrado que hay. La clave pública (anon) no puede leer ni escribir nada;
solo pasa la clave de servicio, que salta el RLS. Escribir políticas "deny all"
no añadiría nada -- sería trabajo decorativo sobre una puerta ya cerrada.

Y algo propio de Streamlit que lo refuerza: **el navegador nunca habla con
Supabase**. El script corre en el servidor y al navegador solo le llega la
pantalla dibujada, así que aquí no existe el caso de "la clave viaja al
navegador".

Supabase clasifica `rls_enabled_no_policy` como INFO, no como vulnerabilidad.

Lo único que hay que vigilar: **una tabla nueva sin RLS sí sería un agujero**.
Al crear cualquier tabla (incluidas las de respaldo de una migración):

```sql
alter table <nueva> enable row level security;
```

Políticas de verdad harán falta el día que la aplicación deje de usar la clave
de servicio y pase a la autenticación de Supabase. Hasta entonces el control de
acceso es el rol de la sesión de la propia aplicación.

## Migraciones de datos

Van en `migraciones/faseNN_descripcion.sql`, numeradas, y cada una lleva:

1. una tabla de respaldo con RLS de lo que se va a tocar, antes de tocarlo;
2. el `UPDATE`/`INSERT` acotado (nunca sin `WHERE`);
3. las filas que se excluyen a propósito, con el motivo escrito;
4. el SQL para deshacerlo, al final del archivo.

La base de producción tiene datos clínicos reales: primero se mira, después se
escribe, y nada destructivo sin confirmación explícita del usuario.

Y dos reglas que salieron de equivocarse de verdad en la fase 24:

- **Se aplica EL FICHERO, nunca lo que uno recuerda del fichero.** Teclear el SQL
  a mano dentro de la llamada de migración, "con una corrección de última hora",
  creó 16 fichas que no estaban en el fichero y dejó sin crear 15 que sí. Se
  detectó comparando la base contra el fichero, y hubo que deshacerlo entero.
  Lee el fichero y aplícalo tal cual; si hay que corregir algo, se corrige en el
  fichero y se vuelve a leer.
- **Ni un nombre ni una cédula de paciente dentro del fichero `.sql`.** Si la
  migración necesita una lista de personas, la lista vive en una tabla de la
  base (como `revision_nombres_duplicados`) y el fichero solo lleva el SQL que
  la usa; si hace falta un criterio que el SQL no sabe expresar, va en un script
  de `tools/` que lee la base. Después de aplicarla, comprueba que ninguna fila
  creada tiene un dato que no estuviera ya en la base:

```sql
-- tiene que dar 0
select count(*) from pacientes p
 where p.modificado_por = 'Migración fase NN'
   and not exists (select 1 from historias_clinicas h
                    where h.paciente_documento = p.documento
                      and upper(trim(h.nombre_legado)) = upper(trim(p.nombre_completo)));
```

## `app.py` es 100 % CRLF

El archivo tiene unas 11.400 líneas y **todos** sus saltos de línea son CRLF, sin una sola excepción. Si editas con un
script (sed, python, un reemplazo masivo), **vuelve a normalizar y comprueba que
quedan 0 LF sueltos** antes de dar el cambio por bueno:

```python
datos = open("app.py", "rb").read()
print("LF sueltos:", datos.count(b"\n") - datos.count(b"\r\n"))   # tiene que ser 0
```

## Proceso recomendado para cambios de interfaz

1. **Antes de proponer una solución con CSS o un hack de layout**, revisa si hay
   una forma NATIVA/documentada de lograrlo (parámetro nativo del widget, `key=`
   + `.st-key-`, `st.container(horizontal=...)` si la versión de Streamlit lo
   soporta). Preferir lo documentado sobre lo inferido reduce a cero el riesgo de
   repetir un intento fallido.
2. **Si el cambio toca un campo dentro de un formulario**, revisa primero si ese
   campo ya está envuelto en `st.form()` antes de decidir el mecanismo de
   validación/corrección (reglas 1 y 6).
3. **Si el cambio requiere "recordar" un estado entre interacciones** (qué está
   seleccionado, si un panel debe estar abierto, si hay una edición en curso),
   usa una key de session_state explícita y verifica CADA punto del código que
   la lea o escriba antes de dar el cambio por terminado (regla 5).
4. **Después de implementar, corre las pruebas del repositorio.** Existen y
   están en `pruebas/`:

   ```bash
   python3 pruebas/ejecutar.py --unitarias   # ~15 segundos, siempre
   python3 pruebas/ejecutar.py              # todo, incluido el navegador
   ```

   Las unitarias son tan rápidas que no hay excusa para no correrlas tras
   cualquier cambio. Las del navegador levantan `app.py` de verdad en un
   Chrome de verdad contra un Supabase de mentira (`pruebas/arnes/`), así
   que nunca tocan la base real. `python3 -m py_compile` es el mínimo
   absoluto, no un sustituto. Detalle de qué cubre cada una y cómo añadir
   una nueva: `pruebas/README.md`.

   Un resultado `NO SE PUDO` **no es un aprobado**: significa que la prueba
   no llegó a ejecutarse. Si vas a levantar un entorno con `AppTest` en vez
   de con el arnés, recuerda la limitación de `st.dialog()` (regla 7) para
   no perseguir un falso bug.
5. **No repitas un intento de CSS/layout que ya falló.** Si ya se intentó algo
   parecido antes en este proyecto (ver reglas 3-4), no lo reintentes con una
   variación menor esperando un resultado distinto -- cambia de enfoque o
   pregunta directamente qué trade-off prefiere el usuario.
6. **Comprueba antes de afirmar, también contra los datos.** Si vas a decirle al
   usuario que algo pasa o no pasa en la base, mídelo (un `select` acotado, un
   conteo) en vez de deducirlo del código. En este proyecto una afirmación mía
   sobre "321 nombres escondidos en una columna equivocada" era falsa: eran
   tipos de lente (POLY AR, CR BLUE), y solo se vio al contrastarlos con la
   tabla de pacientes. Si te equivocas, corrígelo en una frase y sigue.
7. **Antes de tocar un PR, mira si ya se mergeó.** Un PR cerrado puede estar
   mergeado (`merged: true`); cerrar o rehacer uno que ya entró se pierde y no
   se puede reabrir. Ya pasó aquí con el #46. Y una rama cuyo PR se mergeó
   puede quedarse **detrás de main** mientras conserva commits sin mergear: lo
   correcto es rebasarla sobre main, no forzar el push tal cual (así se
   recuperó el commit de los contadores en el #53).

## Si algo que lees aquí ya no cuadra con el código

Esta skill se escribió a partir de errores reales, pero el código se mueve: la
hoja HTML de la factura desapareció, el campo de fecha cambió de forma, el
módulo de Historial se quitó. **Si una regla de aquí no cuadra con lo que ves en
`app.py`, gana `app.py`** -- compruébalo, haz el cambio, y actualiza esta skill
en el mismo PR. Una regla desactualizada hace perder más tiempo que no tenerla.
