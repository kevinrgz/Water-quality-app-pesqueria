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

## El semáforo de la NOM-001

El cumplimiento es **binario en el límite**: si un máximo normativo se pasa,
aunque sea por poco, el valor **excede**. La banda de vigilancia va del lado
que cumple y marca lo que llega al 20 % del límite sin haberlo rebasado. Es un
criterio de este trabajo y no de la norma, y así se dice en el reporte.

Esto estaba al revés hasta el commit que añadió el PDF: la banda se aplicaba
*fuera* del límite, de modo que un incumplimiento de hasta el 20 % se pintaba
de ámbar. Con 25 mg/L de nitrógeno total, un valor de 26.34 salía «en
vigilancia» en vez de «excede».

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
