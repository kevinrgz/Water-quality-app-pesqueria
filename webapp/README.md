# App nueva — Calidad del Agua, Río Pesquería

Reemplazo de la app de Streamlit. Vive en su propia rama (`app-v2`) para que
`main` siga siendo la app de Streamlit que ya está desplegada y que sirve de
respaldo para la tesis. Las dos leen los mismos archivos de datos de la raíz
del repositorio (`INDICES_completo.csv`, `modelo_rf_v3_meta.json`) y ninguna
toca los archivos de la otra.

## Por qué esta pila

Un solo proceso de Python sirve la API y la página, así que basta un
contenedor y una URL al desplegar, y toda la lógica que ya existe —Earth
Engine, geopandas, reportlab— se reutiliza tal cual.

El frontend es HTML, CSS y módulos de JavaScript escritos a mano, sin paso de
compilación. No hay Node en la máquina de trabajo, y para una app de este
tamaño el CSS directo da más libertad de diseño que un framework, no menos.

## Correr en local

    python -m uvicorn --app-dir webapp backend.main:app --port 8600 --reload

Luego http://127.0.0.1:8600

Earth Engine se activa solo si el servidor trae `GEE_SERVICE_ACCOUNT` y
`GEE_CREDENTIALS` en el entorno. Sin ellas la app funciona igual: todo lo que
sale del muestreo de campo es independiente de Earth Engine.

## El sistema de diseño

El color sale del héroe de la app de Streamlit, que es el que el usuario
eligió: fondo `#020A14`, aurora de `#0EA5E9` / `#22D3EE` / `#14B8A6` por
detrás, retícula cian al 5 %, textos en `#CBD5E1` y `#8EAAC8`. Los valores
están copiados de ahí, no aproximados.

Del `DESIGN.md` adjunto se conservan la escala tipográfica, los radios de 4 y
8 px, los filetes de 1 px sin sombras y la regla de componer el dato en
monoespaciada con interletraje. Lo que **no** se conserva es su modelo de dos
registros: aquí todo es oscuro, de la portada al visor, porque un instrumento
geoespacial no se parte en banda clara y banda oscura. Las bandas se
distinguen por elevación (`#020A14` → `#061019` → `#0B1824`).

Dos cosas medidas, no supuestas:

- Sobre `#020A14` el cian da 11:1 y el `#8EAAC8` da 8.3:1. Por eso aquí el
  cian **sí** puede ser texto, al revés que sobre el azul medianoche de la
  versión anterior, que es lo que obligaba a tener bandas claras para el dato.
- El cian es un tono claro: blanco encima da **1.8:1**. Ningún botón ni
  estado se rellena de cian con texto blanco. Los rellenos van en tinte al
  14 % con la tinta en cian, y el CTA es una píldora oscura con filete claro.

El semáforo de la NOM-001 usa los tonos claros de cada familia
(`#34D399` / `#FBBF24` / `#F87171`), porque sobre fondo oscuro los tintes
desaturados desaparecen. No es identidad: es estado.


## La forma: banco de trabajo

La disposición viene del Copernicus Browser y de Google Earth Pro, que es el
estándar que la gente de teledetección ya sabe usar: panel de control fijo a
la izquierda, el mapa ocupando todo el viewport sin scroll, riel de
herramientas a la derecha y barra de estado abajo. Esos dos programas aportan
la disposición y nada más — ni su azul institucional, ni sus botones
biselados, ni sus avisos amarillos, que es lo que los hace verse de la década
pasada. La piel sigue siendo la del DESIGN.md, cuyo propio nombre es «sala de
control de medianoche».

Son dos rutas:

- `/` la portada: el héroe con el globo, el tramo, las series y la norma.
  Sirve para presentar el trabajo.
- `/visor` el banco de trabajo: el mapa manda y no hay scroll.

El globo del héroe viene del héroe de la app de Streamlit. Encaja con el
DESIGN.md casi literalmente, porque la firma de esa referencia es una esfera
central con halo y un solo degradado radial detrás.

## Earth Engine: ponerlo a funcionar

Un comando:

    cd webapp
    python configurar_gee.py

Dice qué hay y qué falta. Luego, **una** de estas dos:

    python configurar_gee.py --proyecto TU-PROYECTO
    python configurar_gee.py --clave ruta/a/la/clave.json

La primera sirve si ya hay credenciales de usuario en
`~/.config/earthengine/credentials` —que es el caso tras correr
`earthengine authenticate`— y solo falta el id de un proyecto de Google Cloud
con la API de Earth Engine habilitada. Earth Engine **exige** proyecto: unas
credenciales sin él fallan con *«Not signed up for Earth Engine or project is
not registered»*, que no dice que lo que falta sea el proyecto.

La segunda toma el JSON de una cuenta de servicio. Es el mismo par que la app
de Streamlit lee de `st.secrets["gee"]`, así que sirve el de la app
desplegada.

Lo que ponga se guarda en `webapp/.env`, que está en `.gitignore`. Hay un
`.env.ejemplo` con el formato. El comando **nunca imprime la clave**: dice de
dónde la leyó y si sirvió.

Y comprueba dos cosas distintas, que es el punto:

1. que **conecta**, y
2. que **da capas** — pide un NDWI real sobre el Pesquería. Conectar no es
   poder: una cuenta puede entrar y no tener acceso a Sentinel-2, o el
   proyecto no tener la API habilitada.

En un despliegue no hace falta `.env`: las variables de entorno de verdad
**ganan** sobre el archivo, para que un `.env` olvidado en una imagen no pise
las que pone la plataforma.

## Earth Engine: credenciales

Hacen falta **una de estas dos**:

- `GEE_SERVICE_ACCOUNT` + `GEE_CREDENTIALS` — el correo de la cuenta de
  servicio y el JSON de su clave, en una sola línea. Es lo mismo que la app de
  Streamlit lee de `st.secrets["gee"]`, así que sirve el mismo par.
- `GEE_PROJECT` — el id de un proyecto de Google Cloud con la API de Earth
  Engine habilitada, si ya hay credenciales de usuario en
  `~/.config/earthengine/credentials`.

**El motivo del fallo que se devuelve al navegador es un código corto y
nunca el texto de la excepción.** Cuando la clave de la cuenta de servicio
está mal formada, la librería de Earth Engine la incluye **entera** en el
mensaje de error, clave privada incluida, y ese valor viaja en
`/api/arranque` a cualquiera que abra la página. Los códigos son
`sin_credenciales`, `sin_earthengine_api`, `proyecto_sin_acceso`,
`credenciales_mal_formadas`, `credenciales_rechazadas` y `error_de_conexion`.
El detalle completo va al log del servidor, que solo ve quien lo opera.

Si se toca `_conectar()`, no devolver nunca `str(e)`.

## Earth Engine

Las fórmulas de los índices, la máscara de nubes QA60 y las paletas están
**copiadas de `app.py`**, no reescritas (`webapp/backend/gee.py`). Si el visor
y la app de la tesis calcularan distinto el mismo NDWI, los dos números
acabarían en la misma defensa sin cuadrar.

Lo que cambia es el destino: `app.py` reduce la imagen a estadísticas zonales
y miniaturas para el PDF; aquí se pide un mapa de teselas XYZ con
`getMapId`, que es lo que deja encimar Sentinel-2 al mapa base sin descargar
nada. Siempre compuesto **mediano** del periodo, no la escena más limpia: una
sola fecha deja huecos donde QA60 quitó nubes, y un hueco en un visor se lee
como «aquí no hay agua».

Para encenderlo hace falta una de dos cosas en el entorno:

- `GEE_SERVICE_ACCOUNT` + `GEE_CREDENTIALS` — la cuenta de servicio que ya usa
  el despliegue de Streamlit.
- `GEE_PROJECT` — el id de un proyecto de Google Cloud con Earth Engine
  habilitado, usando las credenciales de usuario de la máquina.

Sin ninguna de las dos el visor lo dice y sigue funcionando: todo lo demás
sale del muestreo de campo.

## Área de estudio subida

`POST /api/area` acepta shapefile en `.zip`, GeoJSON, KML o GeoPackage y
devuelve la geometría en EPSG:4326 con su bbox y su área en km². El bbox pasa
a mandar sobre el del tramo cuando se piden capas de Earth Engine.

El archivo es dato ajeno y se trata como tal (`webapp/backend/area.py`):

- **El zip nunca se extrae a disco.** Se lee con `/vsizip/` de GDAL, que entra
  al archivo sin escribir fuera, así que una entrada con `..` en la ruta —el
  zip-slip de toda la vida— no tiene dónde aterrizar. Probado con un zip
  trampa: no escribió nada y se rechazó.
- Topes de bytes (25 MB), de extensión y de vértices. Solo se lee la primera
  capa; un GeoPackage puede traer veinte.
- **La geometría se repara al entrar** con `make_valid`. Las
  auto-intersecciones son comunes en datos de SIG reales y envenenan todo lo
  que viene después: `simplify` da resultados impredecibles sobre una
  geometría inválida y Earth Engine la rechaza.
- Si hay que simplificar, cada intento parte del original (encadenarlos compone
  el error) y se exige conservar el área dentro del 2 %. Si ninguna tolerancia
  lo logra, se prefiere el polígono pesado al deformado, y se dice.

Todo lo que se le hace al archivo aparece en el panel: si se reparó, si se
simplificó, y en qué CRS venía. Si lo dibujado no es exactamente lo que
subieron, tienen que saberlo.

## Reporte PDF, a la carta

`GET /api/reporte?lang=&fecha=&secciones=&bbox=` arma el PDF con lo que el
cliente pida. Secciones: `resumen`, `estaciones`, `norma`, `series`, `enso`,
`contexto`. Sin el parámetro van todas; con una lista vacía **falla**, porque
«no quiero nada» no es lo mismo que «no me dijeron nada» y devolverle el
reporte entero a quien lo desmarcó todo sería ignorarle.

La portada y la nota metodológica **van siempre**. Un PDF se imprime y circula
suelto, sin la pantalla al lado que lo explique, así que tiene que decir
siempre de dónde salió.

**La nota se arma con lo que el reporte lleve de verdad.** Cada pieza entra
solo si su sección está: una nota que explica algo que el lector no tiene
delante sobra, y una que calla algo que sí tiene delante engaña. Si va
`contexto`, la nota dice que esa sección **no es medición de campo** sino
capas derivadas de satélite; si va `enso`, explica lo de La Niña y la
corrección por comparaciones múltiples; si va `norma`, el criterio del
semáforo.

El selector vive en `web/js/reporte.js` y lo usan la portada y el visor. El
visor manda además su `bbox`, para que las cifras de contexto sean del área
que se esté viendo y no del tramo por defecto.

## Desplegar

Hay `Dockerfile` en la raíz. Sin Node: el frontend son módulos ES y CSS
escritos a mano, no hay compilación que ejecutar.

```
docker build -t wq .
docker run -p 8000:8000 \
  -e GEE_SERVICE_ACCOUNT=...@...iam.gserviceaccount.com \
  -e GEE_CREDENTIALS="$(cat clave.json)" \
  -v /ruta/a/los/tif:/datos/rasters:ro \
  wq
```

**Las credenciales van por variable de entorno, nunca en la imagen.**
`GEE_SERVICE_ACCOUNT` y `GEE_CREDENTIALS` (el JSON entero como texto); si no
están, el servidor arranca igual y la página dice que Earth Engine no
responde, en vez de caerse.

**Los rásteres se montan, no se copian.** Pesan más que todo lo demás junto,
así que `.dockerignore` los deja fuera y `RASTERS_DIR` dice dónde están. Sin
ese volumen la sección «Imágenes propias» simplemente no aparece.

**Un solo worker.** Earth Engine se inicializa una vez por proceso, y cada
worker repetiría ese arranque y su cuota.

El `.pkl` del modelo tampoco entra en la imagen: son 77 MB y el visor no lo
usa — lo que mapea son datos de campo interpolados, no predicciones.

`/api/salud` sirve de comprobación: dice si Earth Engine responde y si falta
algún texto en algún idioma.

## Las imágenes de la portada

La página era todo gráficas, tablas y un globo: ni una fotografía. Un trabajo
de campo de tres años leído así parece una plantilla. Ahora el tramo se
presenta con una **vista cenital del cauce**, de un vuelo propio.

Se muestra a 520 px como mucho, y el original tiene 1032 de ancho: así cae a
2x en pantallas densas y se ve nítida. Estirada a sangre saldría blanda, que
es peor que no ponerla.

En la sección de método van los **cuatro subíndices de la tesis** sobre la
cuenca. Los rótulos no están dentro de la imagen sino en el HTML, para que
existan en los tres idiomas como todo lo demás; el fondo blanco de la
diapositiva se pasó a transparente para que la cuenca se apoye en el oscuro
de la sección. El pie dice que son de la tesis y no capas del visor, porque
el visor sirve cada índice espectral por separado y confundirlos sería
prometer algo que la aplicación no hace.

Salen de `Defensa_Tesis_Doctoral_KRodriguez_v5.pptx`. Si se reemplazan, el
recorte y el paso a transparente están descritos arriba.

## El recorte es por el contorno, no por su rectángulo

Si subes el contorno de tu municipio, las capas y las cifras salen de **esa
figura**, no del rectángulo que la envuelve. La diferencia no es cosmética:
un corredor diagonal de 221 km² tiene un rectángulo envolvente de 1215 km²
—5,5 veces más— y recortando por él la ocurrencia de agua salía 34,1 % en
vez de 22,6 %. Eran las cifras de otra superficie.

Un contorno municipal son miles de vértices, así que no cabe en la URL. Al
subir el archivo el servidor guarda la figura y devuelve una **clave corta**;
el cliente la manda en `area=` y el servidor pone la geometría. Caben 64
áreas a la vez y se descarta la más vieja.

Si el servidor se reinicia pierde las figuras. En ese caso recorta por el
rectángulo y **lo dice** en `recorte_exacto: false`, y el visor pide que se
vuelva a subir el archivo. Callarlo sería dar por buena una medida de otra
superficie.

**Un GeoTIFF se mide por su caja, no por su figura.** La escala de descarga
se calcula sobre el rectángulo envolvente: el archivo es rectangular aunque
el recorte no lo sea. Midiendo el polígono, un contorno estrecho daba una
escala cinco veces más fina de la que cabe y Earth Engine devolvía un 500.
Con rectángulos las dos medidas coincidían y por eso no se había visto.

## Rásteres propios de alta resolución

Se nombran solos. El patrón `zona_anio_AAAAMMDD_producto_resolucion.tif`
—`amm_2026_20260319_TCI_2.5m.tif`— da zona y fecha, y la lista sale ordenada
de más reciente a más antigua. El nombre legible de cada zona vive en
`rasters/nombres.json`, con un texto por idioma: se edita sin tocar código.
Un archivo que no siga el patrón sale con su propia clave y no rompe nada.

Cuando hay dos fechas del mismo sitio, el deslizador de opacidad es la forma
más directa de ver qué cambió entre una y otra.

En `webapp/rasters/` se dejan GeoTIFF propios y aparecen solos en el visor,
bajo «Imágenes propias». Los sirve `backend/propias.py` como teselas XYZ en
`/api/propia/{clave}/{z}/{x}/{y}.png`.

**Se sirven teselas, no el archivo.** Lo que sale por la red son recortes de
256 px ya reproyectados; el GeoTIFF no está expuesto en ninguna ruta y la
carpeta queda fuera de la que sirve los estáticos. Por eso estas capas no
llevan botón de descarga: es a propósito, no un olvido. El GeoTIFF sí se
descarga en Sentinel-2, Landsat y el DEM.

No usa rio-tiler ni morecantile: `WarpedVRT` reproyecta al vuelo y el resto
es aritmética de Web Mercator. Cuarenta líneas en vez de dos dependencias.

Dos cosas que costaron:

**`WarpedVRT` no admite lecturas desbordadas.** En el borde del ráster hay
que recortar la ventana a lo que existe y pegarla en su sitio dentro de la
tesela, no pedirle el rectángulo entero.

**La máscara interna no se propaga sin `add_alpha=True`.** Un mosaico de
vuelos tiene huella irregular y el resto son píxeles (0,0,0) que el archivo
no declara como nodata. Sin esa opción, el visor pinta el rectángulo
envolvente en negro opaco sobre el mapa.

Las teselas se cachean un día y llevan `?v=` con la fecha del archivo, para
que al reemplazar un ráster el navegador no siga sirviendo las del anterior.

## Elevación del terreno

`COPERNICUS/DEM/GLO30_2024_1`, 30 m, y no SRTM porque SRTM se corta en el
paralelo 60 N y esto tiene que servir en cualquier parte. Se descarga en
GeoTIFF como las demás.

**El rango de color se calcula sobre el área, no está fijo.** Un 0–3000
escrito a mano deja plana una llanura y satura una sierra. Con percentiles
2 y 98: delta del Ebro −2 a 62 m, Cusco 2952 a 4712 m, Islandia 534 a 946 m.

## Funciona en cualquier parte, no solo en el Pesquería

La portada ya no dice que esto va del Pesquería. Dice lo que hace —medir el
agua de cualquier sitio desde órbita— y nombra el Pesquería por lo que es: el
caso con medición de campo que calibra el método. La píldora que decía
«Random Forest» ahora dice «Landsat 8/9», que es lo que la aplicación sirve
de verdad.

**El visor se calla lo que no sabe.** Si en el área elegida no cae ninguna
estación de muestreo, los selectores de parámetro y de fecha desaparecen y en
su sitio queda una nota. Enseñar «Oxígeno disuelto · 14 ene 2019» sobre una
laguna de Quintana Roo sugiere que allí hay una medición, y no la hay. Se
cuenta por estaciones dentro del bbox, no por «hay área subida o no»: así
vuelve sola si alguien se acerca otra vez al tramo.

Las capas de Earth Engine, sus índices y las cifras del área salen del **bbox
que se le pase**, y todas las colecciones que usa son globales. Comprobado
contra el servicio real: Guadalajara, Cancún, Xochimilco, el lago Titicaca en
Perú y el delta del Ebro en España devuelven imágenes y estadísticas propias.

Lo que faltaba no era el backend sino **la puerta de entrada**: para mirar su
propio municipio había que fabricar antes un shapefile, y eso deja fuera a
quien no sabe hacerlo — justo a quien más le serviría. El botón **«Usar lo que
estoy viendo»** toma como área lo que haya en pantalla.

Lo que sigue siendo del Pesquería, y tiene que serlo, son los **datos de
campo**: las 7 estaciones, los 14 parámetros y las 19 fechas se midieron allí.
El semáforo NOM-001 y las series son de esa campaña. El satélite es de
cualquiera; las muestras, no.

## Periodo libre

El periodo son **dos fechas**, como en Copernicus, no un desplegable de
campañas. Las fechas de muestreo siguen a mano en un atajo —son las que
importan en esta tesis— pero a partir de ahí se mueven libremente.

**Cada índice tiene su propio suelo**, porque cada uno viene de un satélite
distinto. Las fechas no salen de la documentación sino de preguntarle a Earth
Engine cuál es la primera imagen de cada colección:

| Colección | Primera imagen |
|---|---|
| `COPERNICUS/S2_SR_HARMONIZED` | 2015-07-04 (sobre el Pesquería, 2015-10-18) |
| `LANDSAT/LC08/C02/T1_L2` | 2013-03-18 |
| `LANDSAT/LC09/C02/T1_L2` | 2021-10-31 |

Comprobarlo importó: la primera versión puso 2017-03-28 para Sentinel-2 —la
fecha de cobertura global que cita la documentación de L2A— y eso habría
escondido 2015 y 2016 enteros, **incluido el primer muestreo de la campaña**,
del 2016-02-25.

Pedir antes del suelo **no da error** en Earth Engine: da una colección vacía,
que se parece demasiado a «no hubo escenas sin nubes». Por eso se valida antes
de llamar, y el mensaje dice que el satélite aún no volaba.

El calendario nativo se pinta siempre en el idioma del navegador y no hay
forma de cambiarlo. Se deja el nativo —uno propio se maneja peor con teclado y
con lector de pantalla— y debajo se escribe el periodo en el idioma de la
página: `02/06/2019` es ambiguo, `6 feb 2019` no.

## Tres fallos que solo aparecieron con las fechas libres

Los tres venían de que **cada salida elegía su colección por su cuenta**.
Ahora lo hace `_coleccion_de()`, en un solo sitio.

1. **`descarga` con LST antes de Sentinel-2 decía «0 escenas»** mientras el
   visor pintaba 5: construía la colección de Sentinel-2, la veía vacía y se
   rendía antes de llegar a la rama térmica.
2. **`animacion` con LST daba 500**: no tenía rama térmica en absoluto. Y de
   paso, un mes sin escenas produce una imagen **sin bandas**, y `select()`
   sobre eso falla en el servidor antes de que el filtro posterior la pueda
   descartar — con Sentinel-2 también, en cuanto falta un mes entero. Ahora
   los cuadros se arman solo con los meses que de verdad tienen escenas.
3. **`descarga` con RGB daba 500**: el presupuesto de píxeles no contaba las
   bandas, y RGB lleva tres. Earth Engine corta en 48 MiB y pedía 110 MB. El
   presupuesto es ahora por banda, y RGB baja a 60 m en vez de a 20.

## Cifras del área

**Cuidado con el nombre de la clave que devuelve `reduceRegion`.** Earth Engine
la bautiza según el reductor: con uno **combinado** sale `banda_mean`, con uno
**solo** sale `banda` a secas. Pedir la forma que no es devuelve `None`, y un
`or 0` detrás lo convierte en un cero que se publica como si fuera una
medición. Pasó con la estacionalidad del JRC: estuvo saliendo **0 meses al
año** desde el primer día, cuando el valor real sobre el tramo es **6,6**.

Dos cosas lo evitan ahora: un solo `reduceRegion` con reductor combinado sobre
las dos bandas, para que no convivan dos convenios de nombres; y `_cifra()`,
que busca las dos formas y devuelve `None` si no hay valor. Quien llama
**omite la cifra** en vez de inventarla, y tanto el visor como el PDF se saltan
la fila que falte. Nunca un `or 0` sobre un dato medido.


`GET /api/estadisticas?bbox=` devuelve la ocurrencia de agua del JRC (media,
máxima y estacionalidad) y el reparto de uso de suelo de WorldCover. Salen en
el panel de contexto del visor y, si se pide, en el PDF.

El reparto de uso de suelo se devuelve como **lista de pares, no como
diccionario**: JavaScript reordena numéricamente las claves de objeto que
parecen enteros, así que un `dict` con códigos de clase llegaba al navegador
ordenado por código en vez de por superficie, deshaciendo en silencio el orden
que el backend había puesto. Con lista, el orden sobrevive.

## Reporte PDF

`GET /api/reporte?lang=&fecha=` arma el reporte de la campaña de campo:
portada con los escudos, resumen, tabla de estaciones, matriz de cumplimiento
de la NOM-001 con su semáforo, una serie por parámetro acotado con su prueba
de Mann-Kendall, y la nota metodológica.

Reusa `pdf_report_module.py` de la raíz en lugar de copiarlo: de ahí salen los
estilos, la paleta institucional, la cabecera con logo y la figura de serie.
Ese módulo no importa streamlit, así que se puede usar desde aquí sin
arrastrar media app. Se carga tarde, porque trae matplotlib y reportlab y el
resto de la API no los necesita para responder.

Dos cosas que conviene saber al tocarlo:

- **Nada de `≥` ni `≤`.** No están en WinAnsiEncoding, que es lo que usa
  Helvetica en PDF, y salen como cuadros negros. El criterio se dice con
  palabra («mín. 5 mg/L»), que además se traduce.
- La última página dice qué contiene el reporte y qué no. Un PDF se imprime y
  se defiende suelto, sin la pantalla al lado que lo explique.

## Capas de contexto y de océano

El visor ya no es solo del tramo. Dos grupos nuevos en el panel:

**Contexto** (`GET /api/contexto`), recortado al área de estudio:

- **JRC Global Surface Water** — porcentaje del tiempo con agua entre 1984 y
  2021. Responde una pregunta que una sola fecha no puede: si el cauce que se
  ve hoy es el de siempre.
- **ESA WorldCover 2021** — uso de suelo, con leyenda de las once clases
  traducidas. Se **remapea** a 0–10 en vez de estirar 10–100 linealmente sobre
  once colores, porque los códigos de clase no están repartidos de forma
  regular (95 y 100 van pegados) y el estiramiento le daba a alguna clase un
  color interpolado que no es el suyo.

**Océano y clima** (`GET /api/oceano`), mes a mes:

- Temperatura del mar y su **anomalía** (NOAA OISST v2.1), y clorofila-a
  (MODIS-Aqua, con VIIRS de respaldo), en logaritmo porque abarca tres órdenes
  de magnitud.
- Los meses del desplegable son los de la campaña, no un calendario entero: lo
  que interesa es en qué condiciones se tomó cada muestreo.
- Al elegir una de estas capas el mapa **se abre al Pacífico oriental** y
  dibuja el recuadro de **Niño 3.4** (5°N–5°S, 170°O–120°O), que es de donde
  sale el ONI de la sección de ENSO. Sin eso no se vería nada: el tramo está
  tierra adentro y estas capas solo tienen dato sobre el mar. Al quitarla, el
  mapa vuelve al tramo.

## LST, y por qué va a 30 m

`LST` es un índice más en el desplegable, pero **no sale de Sentinel-2**:
Sentinel-2 no lleva banda térmica. Viene de la banda ST_B10 de Landsat 8/9
Collection 2, con los coeficientes de escala de esa colección, y **a su
resolución nativa de 30 m**. El panel lo declara: con LST puesto, la línea de
información dice «Landsat 8/9 C2 L2 · 30 m», no la frase de la máscara QA60,
que es de Sentinel-2 y aquí no interviene.

**No se portó el afinado a 10 m que hace `app.py`**, y conviene explicar por
qué. Ese código calcula:

    LST_10m = LST_30m * (NDVI_10m / NDVI_30m)

Multiplicar una temperatura **en grados Celsius** por un cociente no es una
operación válida: el Celsius es una escala de intervalo, no de razón, y su
cero es arbitrario. Los números que salen:

| caso | LST 30 m | NDVI 10 m | NDVI 30 m | cociente | LST «afinada» |
|---|---|---|---|---|---|
| agua homogénea | 25.0 | −0.28 | −0.260 | 1.08 | 26.9 |
| agua con orilla | 25.0 | 0.15 | −0.200 | −0.75 | **−18.7** |
| borde, NDVI≈0 | 28.0 | −0.30 | 0.005 | −30.00 | **−840.0** |
| vegetación dispar | 30.0 | 0.62 | 0.410 | 1.51 | 45.4 |

El caso del borde viene del propio código: `safe_30m` fuerza el denominador a
0.01 cuando el NDVI es casi cero, así que el cociente se dispara.

Además, el método real de TsHARP **ajusta una regresión** entre temperatura y
vegetación a resolución gruesa y la aplica a la fina con corrección de
residuales; no multiplica. Y ni siquiera eso valdría aquí: el afinado térmico
basado en NDVI se apoya en la relación temperatura–vegetación, **que no existe
sobre el agua**, que es justo donde este trabajo mide.

Treinta metros reales valen más que diez metros inventados.

## Perfil, GeoTIFF y GIF

Tres salidas que parten del mismo compuesto que se está viendo, así que se
apagan en cuanto no hay capa puesta.

- `GET /api/perfil` — el índice en un punto, **escena a escena**. Esto es lo
  que un mapa no puede enseñar: cómo se mueve el índice en un sitio concreto a
  lo largo del periodo. No se promedia, a propósito: un hueco significa que
  ese día había nube sobre el punto, y eso también es información. **RGB no
  tiene perfil** —tres bandas no dan una serie de un número— y el botón se
  apaga en vez de dejar que el servidor conteste 400.
- `GET /api/descarga` — el compuesto como GeoTIFF, para llevarlo a QGIS o
  ArcGIS. **Casi nunca sale a 10 m.** `getDownloadURL` corta en 32 MB y el
  tramo entero a resolución nativa no cabe, así que la escala se ajusta a la
  superficie pedida y **se declara en la interfaz**, con un aviso de que no es
  la nativa: quien mida sobre el raster tiene que saber con qué resolución
  está midiendo.
- `GET /api/animacion` — un GIF con un compuesto por mes. Los meses sin
  escenas se descartan: un cuadro en blanco en mitad de la animación se lee
  como «el río desapareció», que no es lo que pasó.

Nada de esto se pudo probar contra Earth Engine de verdad, porque no hay
credenciales en esta máquina. Lo que sí está verificado: las doce rutas de
error (400 / 422 / 503) y la interfaz completa contra un Earth Engine
simulado. Para activarlo de verdad hacen falta `GEE_PROJECT` o
`GEE_SERVICE_ACCOUNT` + `GEE_CREDENTIALS`.

## El semáforo de la NOM-001

El cumplimiento es **binario en el límite**: si un máximo normativo se pasa,
aunque sea por poco, el valor **excede**. La banda de vigilancia va del lado
que cumple y marca lo que llega al 20 % del límite sin haberlo rebasado. Es un
criterio de este trabajo y no de la norma, y así se dice en el reporte.

Esto estaba al revés hasta el commit que añadió el PDF: la banda se aplicaba
*fuera* del límite, de modo que un incumplimiento de hasta el 20 % se pintaba
de ámbar. Con 25 mg/L de nitrógeno total, un valor de 26.34 salía «en
vigilancia» en vez de «excede».

## ENSO

`GET /api/enso` cruza cada fecha de muestreo con la fase de El Niño / La Niña
en que se tomó, y compara los parámetros entre fases.

La app de Streamlit saca ENSO de NOAA OISST **a través de Earth Engine**, lo
que obliga a tener credenciales. Aquí se usa el **índice ONI** del CPC de NOAA
como texto plano: no pide credenciales, es la serie oficial con la que se
declaran los eventos, y permite algo que un mapa de temperatura del mar no
permite — cruzarlo con las mediciones. Se descarga al vuelo y se guarda una
copia en `backend/datos/oni.data`, versionada a propósito para que el
despliegue no dependa de que NOAA responda. La interfaz dice de dónde salió.

Tres decisiones estadísticas que hay que conservar si se toca esto:

- **La prueba va sobre la media espacial de cada fecha, no sobre las muestras
  sueltas.** Las siete estaciones de un mismo día no son observaciones
  independientes: mismo río, mismo día, unas aguas abajo de otras. Contarlas
  como 42 contra 76 multiplica por siete el tamaño de muestra sin añadir
  información y devuelve una p que no se puede defender. Se nota: DQO pasa de
  p=0.056 a p=0.35 y SST de 0.086 a 0.59 al corregirlo. Eso era ruido.
- **La Niña queda fuera de las pruebas.** Solo cubre 2 de las 19 fechas. Se
  describe, con su media, pero no se contrasta. El aviso ámbar lo dice arriba,
  no en una nota al pie.
- **Hay corrección por comparaciones múltiples** (Benjamini-Hochberg). Catorce
  pruebas a 0.05 producen casi un falso positivo por azar. La columna que vale
  es **q**, no p.

Con eso, lo que aguanta es nitrógeno amoniacal (14.06 contra 7.21 mg/L,
q=0.022) y nitrógeno Kjeldahl (15.33 contra 8.89, q=0.022): ambos son
nitrógeno reducido y Kjeldahl incluye al amoniacal, así que concuerdan.
Nitrógeno total y fósforo total quedan cerca (q=0.068 y 0.096) pero no pasan.

## Estructura

    DESIGN.md          el sistema de diseño, tal como lo entrega UXKIN
    backend/data.py    lectura del CSV, estaciones, series, semáforo NOM-001
    backend/textos.py  es / en / pt — faltantes() falla si falta una traducción
    backend/main.py    la API y los archivos estáticos
    web/css/tokens.css el sistema de diseño
    web/visor.html     el banco de trabajo
    web/js/visor.js    mapa, estaciones, semáforo por fecha y medición
    web/js/tramo.js    la barra del tramo: eje del río, selector y leyenda
    web/js/grafica.js  series en SVG, sin librería

## Pendiente

- Capas de Earth Engine (Sentinel-2, índices espectrales, mapas de riesgo)
- Carga del shapefile del área de estudio
- Reportes en PDF
- Sección ENSO
