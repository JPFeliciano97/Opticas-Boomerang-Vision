# Pruebas del sistema

Esto comprueba que el sistema sigue funcionando después de cualquier
cambio. Antes vivía fuera del repositorio, en una carpeta temporal, lo
cual tenía un problema grave: cualquiera (o yo mismo en otra sesión)
podía modificar `app.py` sin que nada avisara de lo que se rompía.

## Cómo se usan

```bash
python3 pruebas/ejecutar.py              # todas
python3 pruebas/ejecutar.py --unitarias  # las rápidas (unos 15 segundos)
python3 pruebas/ejecutar.py --navegador  # las del navegador (varios minutos)
python3 pruebas/ejecutar.py -k factura   # solo las que hablen de facturas
python3 pruebas/ejecutar.py --lista      # ver qué hay, sin ejecutar nada
```

Las del navegador van tres a la vez (cada una abre su propia copia de
la aplicación). En una máquina justa de memoria o de núcleos conviene
bajarlo: `--a-la-vez 1`. Y `--callado` imprime el detalle solo de las
que fallan.

**Y se corren solas.** `.github/workflows/pruebas.yml` lanza las
unitarias en cada pull request a `main`, así que una regresión se ve
antes de llegar a producción. Las del navegador no corren en cada PR
(necesitan Chromium y tardan unos 8 minutos): van en su propio trabajo,
que se lanza a mano desde la pestaña Actions y una vez por semana. Si
fallan, suben las capturas de pantalla como artefacto.

Cada prueba es además un programa suelto, útil cuando se está
arreglando algo concreto:

```bash
python3 pruebas/unitarias/prueba_nombres.py
```

Resultado de cada una:

| Resultado    | Qué significa |
|--------------|---------------|
| `PASA`       | Todo bien. |
| `FALLA`      | Hay algo roto, y se imprime qué caso falló. |
| `NO SE PUDO` | No llegó a probarse (falta el navegador, falta una librería). **Cuenta como problema, no como aprobado.** |

Esa tercera columna es a propósito. Una prueba que se salta en
silencio es peor que no tenerla: da la sensación de red de seguridad
sin serlo. Y aquí ya pasó: al traer este banco de pruebas al
repositorio, seis de las del navegador -- las de los módulos centrales,
nada menos -- no comprobaban nada; solo imprimían lo que encontraban, y
habrían dicho PASA con el sistema roto.

## Qué hace falta para correrlas

- **Las unitarias**: Python con `pandas` y `fpdf2` (ya están en el
  `requirements.txt` de la raíz). No tocan red ni base de datos.
- **Las del navegador**: además `streamlit` (también en la raíz),
  `playwright` (en `pruebas/requirements.txt`) y un Chrome/Chromium:

  ```bash
  pip install -r requirements.txt -r pruebas/requirements.txt
  python3 -m playwright install chromium
  ```

  Si la máquina ya trae un Chrome, no hace falta instalar nada más:
  basta decir dónde está con `PRUEBAS_CHROME=/ruta/al/chrome`. El
  lanzador también lo busca solo en los sitios habituales.

El lanzador también elige el intérprete: en una máquina con varios
Python instalados usa el primero que tenga `streamlit`. Para forzar
uno: `PRUEBAS_PYTHON=/ruta/al/python3`.

## Cómo está montado

```
pruebas/
  ejecutar.py          el lanzador
  arnes/
    comun.py           rutas, arranque de la app, informe, ayudas
    fakesupabase.py    un Supabase de mentira que guarda en un JSON
    servidor.py        lo que ejecuta "streamlit run" en las pruebas
    datos/             bases de datos de demo (datos inventados)
  unitarias/           lógica pura, sin interfaz. Segundos.
  navegador/           la app de verdad en un Chrome de verdad. Minutos.
```

**Nada toca la base de datos real.** Las pruebas del navegador
arrancan `app.py` con `fakesupabase`, que reemplaza el módulo
`supabase` entero y guarda en un JSON. Cada prueba trabaja sobre una
**copia** de su base de demo, en un puerto que pide libre al sistema,
así que pueden correr varias a la vez y ninguna ensucia los datos de
otra ni los del repositorio.

Las unitarias no arrancan la interfaz: sacan de `app.py` solo las
funciones que necesitan (`comun.funciones_de_app`). Si una función que
una prueba pide ya no existe en `app.py` — porque se renombró o se
movió dentro de otra función — la prueba **falla** en vez de seguir con
la mitad.

## Sobre los datos

En el repositorio no hay ni un dato de paciente. Esto es una
consecuencia deliberada, no una casualidad:

- Las bases de demo (`arnes/datos/db_*.json`) son inventadas:
  documentos `10000000xx`, celulares `300123456x`, nombres tipo
  MARIA GOMEZ. Los nombres de laboratorio sí son los reales (FALCON,
  ZEISS, CERLENTS...) porque son empresas y ya están en `app.py`.
- Los casos de las pruebas de nombres salieron de parejas reales de la
  base, pero los nombres están cambiados **conservando la forma** de
  cada caso: cuántas letras cambian y dónde, cuántos apellidos sobran,
  la abreviatura, el espacio doble. Eso es lo que la prueba mide, así
  que sigue midiendo lo mismo.
- `arnes/datos/formas_rx_muestra.json` son 325 maneras distintas de
  escribir una graduación, sacadas de la base. Se quitaron las
  casillas que traían texto ajeno (nombres, notas y teléfonos que
  alguien tecleó dentro del campo de la graduación), así que lo que
  queda son graduaciones sueltas, sin nombre, documento ni fecha: no se
  puede saber de quién es ninguna.
- Dos pruebas que existían antes **no** se trajeron porque consultaban
  la base de producción con la clave de servicio. Lo que comprobaban
  se rehízo contra el Supabase de mentira, que es más rápido y no
  depende de la red.

## Qué cubre hoy

Las unitarias (lógica que no se ve pero decide):

| Prueba | Qué protege |
|---|---|
| `prueba_nombres.py` | Cuándo dos nombres son la misma persona. De aquí depende el aviso de celular repetido. |
| `prueba_casilla_nombres.py` | Una casilla con dos personas o con la empresa del paciente dentro. |
| `prueba_busqueda_nombres.py` | Buscar escribiendo solo una parte del nombre, con tildes y con la confusión S/Z. |
| `prueba_rx_numeros.py` | Pasar una graduación escrita a mano a números, contra 325 formas reales de escribirla. |
| `prueba_rx_del_trabajo.py` | Qué graduación del cuaderno viejo entra en la evolución del paciente y cuál no. |
| `prueba_vinculo_legado.py` | Cuándo una fila del cuaderno es la misma venta que una factura (los números se repiten entre años). |
| `prueba_ficha_legado.py` | Que la ficha traiga sus facturas viejas y ninguna de otra persona. |
| `prueba_cedula_compartida.py` | Tres personas bajo una sola cédula por un arrastre del Excel. |
| `prueba_candidatos.py` | Que cada persona salga una sola vez al buscar, sin juntar a dos. |
| `prueba_obs_factura.py` | Que la observación escrita en la factura salga impresa en el papel. |
| `prueba_papel_textos_largos.py` | En la factura, la orden del laboratorio y la receta ningún texto (nombre, dirección, descripción, observación, el nombre de quien atendió) se sale de su casilla; la receta la firma quien atendió, y el director si no se sabe. |
| `prueba_lab_nan.py` | Que las facturas sin laboratorio no se cuenten como un proveedor llamado "NAN". |
| `prueba_calidad.py` | Control de calidad: si cumple basta el lote, si no cumple hay que decir qué; vale el control más reciente de cada trabajo; entregadas con control y rechazos por laboratorio. |
| `prueba_rips.py` | RIPS sin factura (Res. 948 de 2026, Documento Técnico 1): el objeto raíz sin nombre y con numFactura en null, un usuario por paciente con sus consultas, diagnóstico CIE-10 sin punto, fecha y hora de Colombia, el valor pagado (0 si fue gratis con las gafas), y las consultas a las que les falta algo se quedan fuera diciendo qué. |
| `prueba_registros.py` | Registros de la dirección científica: un evento serio se reporta al INVIMA en 72 horas y uno no serio va en el reporte de su trimestre; una queja vence a los 15 días hábiles y para cerrarla hay que decir qué se respondió; la calibración siguiente de un equipo cuenta desde la última (no desde un arreglo). |
| `prueba_direccion.py` | Dirección científica: el diagnóstico CIE-10 que se deduce de la fórmula (sin inventar uno si no hay fórmula), primera vez o control, los grupos de edad en hora Colombia, qué le falta a una historia y el paso a paso de un trabajo (días en el laboratorio, entregado a tiempo). |

Las del navegador (la app de verdad, con clics de verdad):

| Prueba | Qué protege |
|---|---|
| `prueba_arranque.py` | Que la app arranque y se vean los módulos. Si esta falla, lo demás da igual. |
| `prueba_consultorio.py` | Que guardar una historia no le borre al paciente la dirección, la ocupación ni la fecha de nacimiento. |
| `prueba_cargador_consultorio.py` | Que al teclear la cédula se cargue la información antigua del paciente. |
| `prueba_crear.py` | Crear una factura entera: los importes, el saldo, la graduación, el inventario y el papel que sale impreso. |
| `prueba_editar.py` | Corregir una factura, con su sello de quién la cambió, sin tocar sola la historia clínica. |
| `prueba_impresion.py` | Reimprimir: lee el PDF que de verdad recibe la impresora y comprueba que trae las dos copias y nada de la aplicación. |
| `prueba_pdf_imprimir.py` | Que el botón de imprimir mande el MISMO PDF que se descarga. |
| `prueba_obs_e2e.py` | Que la observación escrita en la factura llegue al papel. |
| `prueba_formula_externa.py` | Que la fórmula que el paciente trae de fuera quede también en su historial. |
| `prueba_rx_de_factura.py` | Que esa graduación aparezca luego en la tabla de evolución. |
| `prueba_inventario.py` | Que vender descuente la montura y anular la devuelva. |
| `prueba_cuadre.py` | Que cada movimiento de caja se cuente en su día y por su medio de pago. |
| `prueba_doble_clic.py` | Que un doble clic no registre el gasto dos veces, y que se pueda registrar dos veces a propósito. |
| `prueba_arriendo_apto.py` | El gasto de ARRIENDO APTO partido en dos mitades de nómina. |
| `prueba_fichas_repetidas.py` | CRM › Fichas repetidas: propone la ficha con más actividad, no une sin confirmar, pasa historias, facturas, cobros y contactos sin tocar al titular que era otra persona, completa la ficha que queda, deja la borrada en el historial, y «Son distintas» no vuelve a salir. |
| `prueba_por_cobrar_crm.py` | CRM › Por cobrar: cuadra con la cartera, ordena primero las gafas ya entregadas y la deuda más vieja, el WhatsApp lleva factura y saldo, y «Ya le escribí» queda anotado. |
| `prueba_ingreso_bloqueo.py` | Tras 5 contraseñas fallidas, ese usuario queda bloqueado un rato (aunque luego escriba la buena); los demás entran como siempre. |
| `prueba_paciente_rapido.py` | El registro rápido de Nueva Venta guarda la fecha de nacimiento (y la edad) y no la vuelve a pedir; Nueva Venta y el Consultorio avisan si ya hay una ficha con el mismo nombre y una cédula casi igual. |
| `prueba_control_calidad.py` | Formato de control de calidad: el registro sanitario se anota una vez por laboratorio; en Control de Trabajos solo se escribe el lote; el PDF trae fórmula, lente, laboratorio, orden, registro, lote, paciente y resultado; «No cumple» devuelve el trabajo al laboratorio con su motivo (aunque lleve una raya o un emoji); Dirección Científica cuenta devueltas y da, en su pestaña de Calidad, el listado y los formatos de las revisiones del mes. |
| `prueba_formato_calidad.py` | Dirección Científica › Control de calidad: un renglón por trabajo del mes con ingreso (venta), salida (entrega), fórmula, laboratorio, registro sanitario («PENDIENTE» si falta), lote, lensometría, material (sugerido de la factura) y aprobado; la lensometría es la fórmula y se corrige ahí mismo; el lote y el material se escriben ahí o en la fila de datos de la tarjeta de Control de Trabajos (aun con el trabajo en el laboratorio) y es la misma fila; no se aprueba lo que sigue en el laboratorio; PDF de 15 por hoja y Excel. |
| `prueba_rips_pantalla.py` | Dirección Científica › RIPS del mes: sin los códigos de SISPRO no deja descargar y dice cuáles faltan; los códigos se guardan en Establecimiento; la tabla dice qué le falta a cada consulta y lo que pagó se corrige ahí mismo (con su rastro); el JSON lleva solo las consultas completas, todas a nombre del Dr. Mateo, con la forma del Documento Técnico 1, y queda anotado quién lo generó. |
| `prueba_registros_dc.py` | Dirección Científica › tecnovigilancia, quejas, equipos y capacitación: la factura llena sola paciente, laboratorio, registro sanitario y lote; avisos en el Tablero (reporte al INVIMA, equipo por calibrar); cerrar una queja pide la respuesta; los formularios quedan vacíos al guardar; todo va en el informe del mes. |
| `prueba_consulta_completa.py` | Lo que la historia debe guardar (fase 33): tipo de documento (deducido si no se elige, sin guardarlo como elegido), sexo y estado civil en la ficha; agudeza visual sin valores puestos de antemano; el diagnóstico CIE-10 que se propone solo con la fórmula y la sigue mientras no se toque; quién atendió; editar después solo lo que cambió; Dirección Científica contando lo anotado; el Directorio y el nombre y la tarjeta profesional para la receta. |
| `prueba_direccion_cientifica.py` | Dirección Científica, debajo de CRM: el tablero del mes (consultas, primera vez, fórmulas externas, diagnósticos, edades, gafas entregadas a tiempo, días por laboratorio), qué le falta a cada historia, la trazabilidad de cada par de gafas, el informe en Excel y los datos del establecimiento. La ven administradores y doctores, no los asesores. |
| `prueba_cache_por_tabla.py` | La caché por tabla: cambiar de pestaña no vuelve a leer la base, y guardar una queja relee solo «quejas» (no historias, pacientes ni ventas) y la queja se ve en el acto. Cuenta las lecturas con `CONTAR_CONSULTAS`. |
| `prueba_sin_conexion.py` | Con la tabla de ventas sin responder (`FAKE_FALLA`), cada módulo que la lee dice «la base de datos no respondió» con un botón para volver a intentar, y no el error genérico de Streamlit. |
| `prueba_aviso_al_cerrar.py` | El aviso nativo del navegador al cerrar o recargar la pestaña se prende con algo escrito sin guardar en el Consultorio y se apaga al borrarlo. |
| `prueba_completar_identificacion.py` | Dirección Científica › Historias: la tabla para completar la ficha de los pacientes del mes a los que les falta algo de la identificación; lo escrito va a la ficha en mayúsculas, con quién lo cambió y su rastro, y lo que nadie tocó (un celular viejo) sigue igual. |
| `prueba_buscar_paciente.py` | 🔎 Historial: lo exacto sale como siempre (uno solo se abre directo); además, los parecidos del más al menos parecido, con porcentaje y motivo: nombres mal escritos, en otro orden o a medias (RODRIGES, CAREN LOPES, JOHN PENA, ALEJ RODR), y el documento o el celular en parte o con una cifra mal; «Ver» abre el elegido; con Enter basta. |
| `prueba_cumpleanos.py` | CRM › Cumpleaños: primero el de hoy y luego los que vienen, con la edad que cumple (no la de hoy), de 10 en 10. |
| `prueba_dp_y_altura.py` | La DP (DNP de cada ojo) se avisa si falta en el Consultorio y se puede anotar en la venta; la altura focal se recuerda al facturar con adición y se anota después en Control de Trabajos. |
| `prueba_estancados.py` | El aviso de trabajos parados: por paso (sin enviar, en el laboratorio, sin recoger), con sus facturas, sin los migrados, y el filtro «⏳ Parados». |
| `prueba_trabajos_sueltos.py` | Los trabajos del cuaderno viejo que no tienen dueño. |
| `prueba_corregir_lab.py` | La pantalla de corregir facturas y abonos de laboratorio. |
| `prueba_hist_lab.py` | El historial de pagos a laboratorio, filtrado y ordenado por el abono más reciente. |
| `prueba_filtro_pendientes.py` | Los botones por laboratorio en las facturas por pagar. |
| `prueba_flotante.py` | El panel flotante: que se abra, se cierre y no se coma lo escrito. |
| `prueba_movil.py` | Que la interfaz se use desde un celular. |
| `prueba_sin_pestana_hist.py` | Que las pestañas de Historial retiradas no hayan vuelto. |

Cuatro de ellas leen el PDF de la factura con `pdftotext` (paquete
`poppler-utils`). Si no está instalado, esas pruebas dicen
`NO SE PUDO` en vez de dar por buena una comprobación que no hicieron.

## Cómo añadir una prueba

Una prueba es un programa suelto que imprime sus casos y sale con 0, 1
o 2. El andamiaje lo pone `arnes/comun.py`; lo mínimo es:

```python
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "arnes"))
from comun import funciones_de_app, ok, terminar

f = funciones_de_app(["nombre_de_la_funcion"])   # la saca de app.py
ok("lo que debe pasar", f["nombre_de_la_funcion"]("entrada") == "salida")
terminar()
```

Y una del navegador:

```python
from comun import app_corriendo, abrir_navegador, entrar, ok, terminar

async def main(url):
    async with async_playwright() as p:
        nav, pg, errores = await abrir_navegador(p)
        await entrar(pg, url)
        ok("...", ...)
        await nav.close()

with app_corriendo("db_demo.json") as app:   # o la base que necesite
    asyncio.run(main(app.url))
terminar()
```

Dentro del bloque, `app.tabla("ventas_facturacion")` (o
`datos_actuales()`) lee la base tal como la dejó la aplicación, para
comprobar lo que de verdad se guardó y no solo lo que dice la pantalla.

Dos reglas que valen más que cualquier otra cosa:

1. **Cada prueba tiene que poder fallar.** Una que solo imprima lo que
   encuentra siempre dirá PASA, y es peor que no tenerla. Al traer este
   banco de pruebas al repositorio había seis así, en los módulos
   centrales: parecían cubrir la facturación, el inventario y la caja y
   no comprobaban nada.
2. **Escribe en el título lo que debe pasar, no lo que hace el código.**
   "al anular la factura la montura vuelve al inventario" sirve dentro
   de un año; "comprueba movs()[1]" no.
3. **El tercer argumento de `ok()` se imprime también cuando pasa**, así
   que escríbelo neutro -- el valor medido, `f"stock: {n}"` -- y no como
   mensaje de error. Un `[ok]` seguido de "no se ven los 200.000" se lee
   al revés de lo que pasó.

## Provocar un fallo a propósito

Que la aplicación no se caiga es la mitad; la otra mitad es que **cuando algo
no se puede guardar, lo diga**. Para probar eso hay que provocar el fallo:

```python
with app_corriendo(None, entorno_extra={"FAKE_FALLA": "movimientos_inventario:insert"}) as app:
    ...
```

El Supabase de mentira revienta esa escritura (la operación es opcional: sin
ella falla cualquiera de la tabla). `prueba_fallos_visibles.py` lo usa para
comprobar dos cosas a la vez: que la venta **sí** quedó guardada, y que el
aviso de lo que **no** se pudo anotar aparece en pantalla y no se lo lleva la
siguiente recarga.

## Si una prueba falla

Primero mirar **qué caso** falló: el mensaje dice lo que se esperaba y
lo que salió. Después decidir cuál de los dos está mal, el código o la
prueba — las dos cosas pasan. Lo que no vale es relajar la
comprobación para que pase; si una prueba estorba, es que hay que
cambiarla a mano y dejar escrito por qué.

Las del navegador dejan una captura de pantalla en la carpeta de
salida (se imprime la ruta al correrlas) que normalmente aclara el
problema en un vistazo.
