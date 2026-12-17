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

Sale de `DESIGN.md` (referencia «Ameba»): azul medianoche, Signal Blue como
única acción rellena, Arc Cyan solo atmosférico, filetes de 1px y nunca
sombras, radios de 4 y 8px, titulares en peso 300 con tracking negativo e IBM
Plex Mono para todo lo que genera la máquina.

Dos puntos donde el documento roza con el dominio y cómo se resolvieron, con
la razón escrita en `web/css/tokens.css`:

- El semáforo de la NOM-001 necesita verde, ámbar y rojo. No es identidad de
  marca sino estado, y el propio documento los admite como tintes desaturados
  en su componente «Status Pill».
- El texto secundario que el documento fija sobre oscuro (#6b6b83) da 3.8:1 y
  el mínimo legible es 4.5:1. Se usa el siguiente tono de la misma paleta,
  Mist (#8185a0), que da 5.4:1.

La página sigue su modelo de dos registros: bandas oscuras de ambiente para
el héroe y el tramo, y bandas claras donde se ve el producto de verdad — las
series y la matriz de la norma.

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
