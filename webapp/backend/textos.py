"""Textos de la interfaz nueva en los tres idiomas.

La regla del proyecto es que todo lo visible exista en es, en y pt. Aquí vive
una sola tabla y el frontend pide el idioma completo de una vez, así que una
cadena no puede quedarse sin traducir sin que falle faltantes(). Los textos de
la app de Streamlit siguen en i18n.py, intactos.

Las cifras no se escriben a mano: el único número del titular llega como {km} y
sale de medir la cadena de estaciones en data.resumen().
"""
from __future__ import annotations

IDIOMAS = {"es": "Español", "en": "English", "pt": "Português"}

T: dict[str, dict[str, str]] = {
    # Marca y navegación
    "marca": {"es": "Geospatial Mapping", "en": "Geospatial Mapping",
              "pt": "Geospatial Mapping"},
    "marca_sub": {
        "es": "Observación de la Tierra",
        "en": "Earth observation",
        "pt": "Observação da Terra"},
    "nav_tramo": {"es": "El tramo", "en": "The reach", "pt": "O trecho"},
    "nav_series": {"es": "Series", "en": "Series", "pt": "Séries"},
    "nav_norma": {"es": "Norma", "en": "Standard", "pt": "Norma"},
    "nav_satelite": {"es": "Satélite", "en": "Satellite", "pt": "Satélite"},
    "saltar": {
        "es": "Saltar al contenido", "en": "Skip to content", "pt": "Pular para o conteúdo"},

    # Primera pantalla
    "hero_h1": {
        "es": "Observación de la Tierra a escala global",
        "en": "Earth observation at global scale",
        "pt": "Observação da Terra em escala global"},
    "hero_entrada": {
        "es": "Agua, vegetación, temperatura, elevación y uso de suelo sobre el área que elijas: sube un archivo o usa lo que estés viendo en el mapa. Índices espectrales de Sentinel-2 y Landsat desde 2013, ocurrencia histórica de agua desde 1984, Copernicus DEM e imágenes propias de alta resolución. Descarga el compuesto en GeoTIFF o el informe en PDF.",
        "en": "Water, vegetation, temperature, elevation and land cover over the area you choose: upload a file or use what you are looking at on the map. Spectral indices from Sentinel-2 and Landsat since 2013, historical water occurrence since 1984, Copernicus DEM and high-resolution own imagery. Download the composite as GeoTIFF or the report as PDF.",
        "pt": "Água, vegetação, temperatura, elevação e uso do solo sobre a área que você escolher: envie um arquivo ou use o que estiver vendo no mapa. Índices espectrais de Sentinel-2 e Landsat desde 2013, ocorrência histórica de água desde 1984, Copernicus DEM e imagens próprias de alta resolução. Baixe o composto em GeoTIFF ou o relatório em PDF."},
    "hero_accion": {
        "es": "Abrir el visor", "en": "Open the viewer", "pt": "Abrir o visor"},
    "hero_accion_2": {
        "es": "Leer el método", "en": "Read the method", "pt": "Ler o método"},
    "insignia_gee": {"es": "GEE", "en": "GEE", "pt": "GEE"},
    "sede": {
        "es": "UANL · Geomática · Nuevo León, México",
        "en": "UANL · Geomatics · Nuevo León, Mexico",
        "pt": "UANL · Geomática · Nuevo León, México"},
    "globo_alt": {
        "es": "Globo terrestre girando",
        "en": "Rotating globe",
        "pt": "Globo terrestre girando"},
    "pill_calidad": {
        "es": "Calidad del agua", "en": "Water quality", "pt": "Qualidade da água"},
    "pill_indices": {
        "es": "Índices espectrales", "en": "Spectral indices", "pt": "Índices espectrais"},

    # Cifras
    "cifra_estaciones": {"es": "estaciones", "en": "stations", "pt": "estações"},
    "cifra_muestras": {"es": "muestras de campo", "en": "field samples", "pt": "amostras de campo"},
    "cifra_parametros": {"es": "parámetros", "en": "parameters", "pt": "parâmetros"},
    "cifra_fechas": {
        "es": "fechas de muestreo", "en": "sampling dates", "pt": "datas de amostragem"},
    "atajo_muestreo": {"es": "Saltar a un muestreo", "en": "Jump to a sampling date",
                       "pt": "Ir para uma amostragem"},
    "elegir": {"es": "Elegir…", "en": "Choose…", "pt": "Escolher…"},
    "desde": {"es": "desde", "en": "from", "pt": "desde"},
    "per_falta": {"es": "Faltan las dos fechas del periodo.",
                  "en": "Both period dates are required.",
                  "pt": "Faltam as duas datas do período."},
    "per_invertido": {"es": "La fecha final es anterior a la inicial.",
                      "en": "The end date comes before the start date.",
                      "pt": "A data final é anterior à inicial."},
    "per_antes": {"es": "No hay imágenes antes del primer vuelo de",
                  "en": "There are no images before the first flight of",
                  "pt": "Não há imagens antes do primeiro voo de"},
    "per_futuro": {"es": "Ese periodo todavía no ha ocurrido.",
                   "en": "That period has not happened yet.",
                   "pt": "Esse período ainda não aconteceu."},
    "periodo": {"es": "Periodo", "en": "Period", "pt": "Período"},

    # El tramo
    "tramo_h2": {
        "es": "El tramo muestreado", "en": "The sampled reach", "pt": "O trecho amostrado"},
    "tramo_texto": {
        "es": "Las estaciones están ordenadas de aguas arriba a aguas abajo. Elige una para "
              "leer su serie completa.",
        "en": "Stations run from upstream to downstream. Pick one to read its full series.",
        "pt": "As estações vão de montante a jusante. Escolha uma para ler a série completa."},
    "aguas_arriba": {"es": "Aguas arriba", "en": "Upstream", "pt": "Montante"},
    "aguas_abajo": {"es": "Aguas abajo", "en": "Downstream", "pt": "Jusante"},
    "estacion": {"es": "Estación", "en": "Station", "pt": "Estação"},
    "coordenadas": {"es": "Coordenadas", "en": "Coordinates", "pt": "Coordenadas"},
    "muestras_en": {"es": "Muestras", "en": "Samples", "pt": "Amostras"},
    "distancia_origen": {
        "es": "Desde la primera estación", "en": "From the first station",
        "pt": "Desde a primeira estação"},

    # Series
    "series_h2": {
        "es": "Cómo cambia cada parámetro",
        "en": "How each parameter changes",
        "pt": "Como muda cada parâmetro"},
    "series_texto": {
        "es": "Valores medidos en campo. La línea punteada marca el límite de la "
              "NOM-001-SEMARNAT-2021 cuando la norma fija uno.",
        "en": "Values measured in the field. The dashed line marks the NOM-001-SEMARNAT-2021 "
              "limit where the standard sets one.",
        "pt": "Valores medidos em campo. A linha tracejada marca o limite da "
              "NOM-001-SEMARNAT-2021 quando a norma fixa um."},
    "parametro": {"es": "Parámetro", "en": "Parameter", "pt": "Parâmetro"},
    "todas_estaciones": {
        "es": "Todas las estaciones", "en": "All stations", "pt": "Todas as estações"},
    "limite_norma": {"es": "Límite NOM-001", "en": "NOM-001 limit", "pt": "Limite NOM-001"},
    "sin_limite": {
        "es": "La norma no fija límite para este parámetro",
        "en": "The standard sets no limit for this parameter",
        "pt": "A norma não fixa limite para este parâmetro"},

    # Norma
    "norma_h2": {
        "es": "Cumplimiento por estación", "en": "Compliance by station",
        "pt": "Conformidade por estação"},
    "norma_texto": {
        "es": "Cada celda compara el valor medido contra el límite de la norma en la fecha "
              "elegida.",
        "en": "Each cell compares the measured value against the standard's limit on the "
              "chosen date.",
        "pt": "Cada célula compara o valor medido com o limite da norma na data escolhida."},
    "fecha_muestreo": {
        "es": "Fecha de muestreo", "en": "Sampling date", "pt": "Data de amostragem"},
    "cumple": {"es": "Cumple", "en": "Within limit", "pt": "Dentro do limite"},
    "vigilancia": {"es": "Vigilancia", "en": "Watch", "pt": "Vigilância"},
    "excede": {"es": "Excede", "en": "Exceeds", "pt": "Excede"},
    "sin_norma": {"es": "Sin límite", "en": "No limit", "pt": "Sem limite"},
    "sin_dato": {"es": "Sin dato", "en": "No reading", "pt": "Sem dado"},

    # Satélite
    "sat_h2": {
        "es": "La imagen que acompaña cada muestra",
        "en": "The image behind every sample",
        "pt": "A imagem que acompanha cada amostra"},
    "sat_texto": {
        "es": "Sentinel-2 Surface Reflectance, con máscara de nubes QA60 y compuesto por "
              "mediana. De cada escena salen las bandas y los cocientes espectrales que el "
              "modelo usa como variables.",
        "en": "Sentinel-2 Surface Reflectance, QA60 cloud mask, median composite. Each scene "
              "yields the bands and spectral ratios the model uses as predictors.",
        "pt": "Sentinel-2 Surface Reflectance, máscara de nuvens QA60 e composto por mediana. "
              "De cada cena saem as bandas e as razões espectrais que o modelo usa."},
    "gee_activo": {
        "es": "Earth Engine conectado", "en": "Earth Engine connected",
        "pt": "Earth Engine conectado"},
    "gee_inactivo": {
        "es": "Earth Engine sin credenciales en este servidor",
        "en": "Earth Engine has no credentials on this server",
        "pt": "Earth Engine sem credenciais neste servidor"},

    # Estados
    "cargando": {"es": "Cargando", "en": "Loading", "pt": "Carregando"},
    "error_datos": {
        "es": "No se pudieron leer los datos.", "en": "The data could not be read.",
        "pt": "Não foi possível ler os dados."},
    "reintentar": {"es": "Reintentar", "en": "Try again", "pt": "Tentar de novo"},
    "vacio_serie": {
        "es": "Esa combinación no tiene mediciones.",
        "en": "That combination has no readings.",
        "pt": "Essa combinação não tem medições."},

    # Pie
    "pie_inst": {
        "es": "Universidad Autónoma de Nuevo León · Facultad de Ingeniería Civil · "
              "Departamento de Geomática",
        "en": "Universidad Autónoma de Nuevo León · School of Civil Engineering · "
              "Geomatics Department",
        "pt": "Universidad Autónoma de Nuevo León · Faculdade de Engenharia Civil · "
              "Departamento de Geomática"},
    "pie_fuentes": {
        "es": "Datos: muestreo de campo 2016-2019 · Copernicus Sentinel-2 (ESA) · "
              "NOAA OISST v2.1",
        "en": "Data: 2016-2019 field campaign · Copernicus Sentinel-2 (ESA) · NOAA OISST v2.1",
        "pt": "Dados: campanha de campo 2016-2019 · Copernicus Sentinel-2 (ESA) · "
              "NOAA OISST v2.1"},
    "capa_espectral": {
        "es": "Capa espectral", "en": "Spectral layer", "pt": "Camada espectral"},
    "periodo": {"es": "Periodo", "en": "Period", "pt": "Período"},
    "nubes_max": {
        "es": "Nubes máx. por escena", "en": "Max cloud per scene",
        "pt": "Nuvens máx. por cena"},
    "opacidad": {"es": "Opacidad", "en": "Opacity", "pt": "Opacidade"},
    "ninguna": {"es": "Ninguna", "en": "None", "pt": "Nenhuma"},
    "cargando": {"es": "Pidiendo la capa…", "en": "Requesting the layer…",
                 "pt": "A pedir a camada…"},
    "capa_vacia": {
        "es": "No hay escenas de Sentinel-2 en ese periodo con ese umbral de nubes.",
        "en": "No Sentinel-2 scenes in that period at that cloud threshold.",
        "pt": "Não há cenas Sentinel-2 nesse período com esse limiar de nuvens."},
    "capa_error": {
        "es": "Earth Engine no devolvió la capa.",
        "en": "Earth Engine did not return the layer.",
        "pt": "O Earth Engine não devolveu a camada."},
    "escenas": {"es": "escenas", "en": "scenes", "pt": "cenas"},
    "escena_una": {"es": "escena", "en": "scene", "pt": "cena"},
    "compuesto": {
        "es": "Compuesto mediano con máscara de nubes QA60",
        "en": "Median composite with QA60 cloud mask",
        "pt": "Composto mediano com máscara de nuvens QA60"},
    "bandas": {"es": "Bandas", "en": "Bands", "pt": "Bandas"},
    "subir_area": {
        "es": "Subir un archivo", "en": "Upload a file", "pt": "Enviar um ficheiro"},
    "area_formatos": {
        "es": "Shapefile en .zip, GeoJSON, KML o GeoPackage. Máx. 25 MB.",
        "en": "Shapefile as .zip, GeoJSON, KML or GeoPackage. Max 25 MB.",
        "pt": "Shapefile em .zip, GeoJSON, KML ou GeoPackage. Máx. 25 MB."},
    "area_tramo": {
        "es": "Tramo muestreado", "en": "Sampled reach", "pt": "Trecho amostrado"},
    "p_propias": {"es": "Imágenes propias", "en": "Own imagery",
                  "pt": "Imagens próprias"},
    "propias_nota": {
        "es": "Imágenes de alta resolución del proyecto. Se visualizan en el "
              "mapa; no se descargan.",
        "en": "High-resolution project imagery. Viewable on the map; not "
              "downloadable.",
        "pt": "Imagens de alta resolução do projeto. Podem ser vistas no "
              "mapa; não podem ser baixadas."},
    "propias_opacidad": {"es": "Opacidad", "en": "Opacity", "pt": "Opacidade"},
    "propias_detalle": {"es": "{r} m por píxel", "en": "{r} m per pixel",
                        "pt": "{r} m por pixel"},
    "cap_DEM": {"es": "Elevación del terreno", "en": "Terrain elevation",
                "pt": "Elevação do terreno"},
    "dem_nota": {
        "es": "Copernicus DEM GLO-30, 30 m. El rango de color se ajusta al "
              "área que estés viendo.",
        "en": "Copernicus DEM GLO-30, 30 m. The colour range adapts to the "
              "area you are viewing.",
        "pt": "Copernicus DEM GLO-30, 30 m. A faixa de cor se ajusta à área "
              "que você está vendo."},
    "recorte_perdido": {
        "es": "El servidor perdió el contorno del área. Vuelve a subir el "
              "archivo: mientras tanto se recorta al rectángulo y las cifras "
              "incluyen terreno de fuera.",
        "en": "The server lost the area outline. Upload the file again: "
              "meanwhile the clip falls back to the bounding box and the "
              "figures include land outside it.",
        "pt": "O servidor perdeu o contorno da área. Envie o arquivo "
              "novamente: enquanto isso o recorte usa o retângulo e os "
              "números incluem terreno de fora."},
    "nav_caso": {"es": "Caso: Pesquería", "en": "Case: Pesquería",
                 "pt": "Caso: Pesquería"},
    "caso_cejilla": {
        "es": "Caso de estudio · medición de campo",
        "en": "Case study · field measurements",
        "pt": "Estudo de caso · medição de campo"},
    "sub_urb": {"es": "Superficie construida, NDBI y borde urbano",
                "en": "Built-up surface, NDBI and urban edge",
                "pt": "Superfície construída, NDBI e borda urbana"},
    "sub_veg": {"es": "NDVI: mediana y variabilidad temporal",
                "en": "NDVI: median and temporal variability",
                "pt": "NDVI: mediana e variabilidade temporal"},
    "sub_hid": {"es": "Ocurrencia de agua, TWI y MNDWI",
                "en": "Water occurrence, TWI and MNDWI",
                "pt": "Ocorrência de água, TWI e MNDWI"},
    "sub_cli": {"es": "Anomalía y variabilidad de la LST",
                "en": "LST anomaly and variability",
                "pt": "Anomalia e variabilidade da LST"},
    "sub_pie": {
        "es": "Cuatro subíndices normalizados (P2–P98) sobre la cuenca del "
              "Pesquería. Son de la tesis, no capas del visor: el visor sirve "
              "cada índice espectral por separado.",
        "en": "Four normalised sub-indices (P2–P98) over the Pesquería basin. "
              "These belong to the thesis, not to the viewer: the viewer "
              "serves each spectral index on its own.",
        "pt": "Quatro subíndices normalizados (P2–P98) sobre a bacia do "
              "Pesquería. São da tese, não camadas do visor: o visor serve "
              "cada índice espectral separadamente."},
    "foto_rio_alt": {
        "es": "Vista cenital del río Pesquería: el cauce con agua turbia "
              "entre vegetación de ribera y escombro",
        "en": "Overhead view of the Pesquería river: the channel with turbid "
              "water between riparian vegetation and rubble",
        "pt": "Vista aérea do rio Pesquería: o leito com água turva entre "
              "vegetação ribeirinha e entulho"},
    "foto_rio_pie": {
        "es": "Río Pesquería, vuelo propio · Área Metropolitana de Monterrey",
        "en": "Pesquería river, own survey flight · Monterrey Metropolitan Area",
        "pt": "Rio Pesquería, voo próprio · Região Metropolitana de Monterrey"},
    "campo_fuera": {
        "es": "No hay estaciones de muestreo en esta área. Las capas de "
              "satélite funcionan igual; los parámetros medidos en campo son "
              "del río Pesquería y solo se muestran allí.",
        "en": "There are no sampling stations in this area. The satellite "
              "layers work the same; the field parameters are from the "
              "Pesquería river and are only shown there.",
        "pt": "Não há estações de amostragem nesta área. As camadas de "
              "satélite funcionam igual; os parâmetros medidos em campo são "
              "do rio Pesquería e só aparecem lá."},
    "area_vista": {"es": "Usar lo que estoy viendo",
                   "en": "Use what I'm looking at",
                   "pt": "Usar o que estou vendo"},
    "area_vista_nombre": {"es": "Vista del mapa", "en": "Map view",
                          "pt": "Vista do mapa"},
    "area_quitar": {
        "es": "Quitar el área", "en": "Remove the area", "pt": "Remover a área"},
    "area_partes": {"es": "partes", "en": "parts", "pt": "partes"},
    "area_vertices": {"es": "vértices", "en": "vertices", "pt": "vértices"},
    "area_reparado": {
        "es": "Se reparó la geometría: traía auto-intersecciones.",
        "en": "Geometry was repaired: it had self-intersections.",
        "pt": "A geometria foi reparada: tinha auto-interseções."},
    "area_simplificado": {
        "es": "Se simplificó el contorno para poder dibujarlo.",
        "en": "The outline was simplified so it could be drawn.",
        "pt": "O contorno foi simplificado para poder ser desenhado."},
    "area_crs": {"es": "CRS de origen", "en": "Source CRS", "pt": "CRS de origem"},
    "subiendo": {"es": "Leyendo el archivo…", "en": "Reading the file…",
                 "pt": "A ler o ficheiro…"},
    # ── El reporte PDF ───────────────────────────────────────────────────
    "rep_titulo": {
        "es": "Campaña de campo", "en": "Field campaign", "pt": "Campanha de campo"},
    "rep_sub": {
        "es": "Calidad del agua del Río Pesquería",
        "en": "Water quality of the Pesquería River",
        "pt": "Qualidade da água do Rio Pesquería"},
    "rep_descargar": {
        "es": "Reporte PDF", "en": "PDF report", "pt": "Relatório PDF"},
    "rep_generando": {
        "es": "Armando el reporte…", "en": "Building the report…",
        "pt": "A montar o relatório…"},
    "rep_resumen": {"es": "Resumen", "en": "Summary", "pt": "Resumo"},
    "rep_estaciones": {
        "es": "Estaciones de muestreo", "en": "Sampling stations",
        "pt": "Estações de amostragem"},
    "rep_cumplimiento": {
        "es": "Cumplimiento de la NOM-001-SEMARNAT-2021",
        "en": "Compliance with NOM-001-SEMARNAT-2021",
        "pt": "Cumprimento da NOM-001-SEMARNAT-2021"},
    "rep_series": {
        "es": "Evolución de cada parámetro", "en": "Evolution of each parameter",
        "pt": "Evolução de cada parâmetro"},
    "rep_nota": {
        "es": "Nota metodológica", "en": "Methodological note",
        "pt": "Nota metodológica"},
    "rep_citar": {"es": "Cómo citar este reporte", "en": "How to cite this report",
                  "pt": "Como citar este relatório"},
    # La cita no se traduce: una referencia bibliografica se escribe igual en
    # cualquier idioma, y cambiarla por idioma daria tres citas distintas del
    # mismo trabajo. Solo el encabezado y la linea de "consultado el" cambian.
    "rep_cita_obra": {
        "es": "Rodríguez González, K. D., y Yépez Rincón, F. D. "
              "Water Quality Mapping: monitoreo de la calidad del agua en ríos "
              "urbanos basado en Machine Learning y herramientas geoespaciales. "
              "Universidad Autónoma de Nuevo León, Facultad de Ingeniería Civil, "
              "Departamento de Geomática, Monterrey, Nuevo León, México.",
        "en": "Rodríguez González, K. D., y Yépez Rincón, F. D. "
              "Water Quality Mapping: monitoreo de la calidad del agua en ríos "
              "urbanos basado en Machine Learning y herramientas geoespaciales. "
              "Universidad Autónoma de Nuevo León, Facultad de Ingeniería Civil, "
              "Departamento de Geomática, Monterrey, Nuevo León, México.",
        "pt": "Rodríguez González, K. D., y Yépez Rincón, F. D. "
              "Water Quality Mapping: monitoreo de la calidad del agua en ríos "
              "urbanos basado en Machine Learning y herramientas geoespaciales. "
              "Universidad Autónoma de Nuevo León, Facultad de Ingeniería Civil, "
              "Departamento de Geomática, Monterrey, Nuevo León, México."},
    "rep_consultado": {"es": "Reporte generado el", "en": "Report generated on",
                       "pt": "Relatório gerado em"},
    "rep_nota_base": {
        "es": "Las mediciones de este reporte son de campo, de la campaña "
              "2016–2019. No contiene predicciones del modelo.",
        "en": "The measurements in this report are field measurements from "
              "the 2016–2019 campaign. It contains no model predictions.",
        "pt": "As medições deste relatório são de campo, da campanha "
              "2016–2019. Não contém previsões do modelo."},
    "rep_nota_norma": {
        "es": "Frente a la NOM-001-SEMARNAT-2021: donde la norma no fija "
              "límite, la celda aparece sin calificar. El cumplimiento es "
              "binario en el límite, de modo que un máximo rebasado excede "
              "aunque sea por poco. La banda de vigilancia queda del lado que "
              "cumple y marca lo que llega al 20 % del límite sin pasarlo; es "
              "un criterio de este trabajo y no de la norma.",
        "en": "Against NOM-001-SEMARNAT-2021: where the standard sets no "
              "limit, the cell is left unrated. Compliance is binary at the "
              "limit, so a maximum that is passed is exceeded however "
              "narrowly. The watch band sits on the compliant side and marks "
              "values within 20 % of the limit without passing it; it is a "
              "criterion of this work, not of the standard.",
        "pt": "Face à NOM-001-SEMARNAT-2021: onde a norma não fixa limite, a "
              "célula fica sem classificação. O cumprimento é binário no "
              "limite, pelo que um máximo ultrapassado excede ainda que por "
              "pouco. A faixa de vigilância fica do lado que cumpre e "
              "assinala o que chega a 20 % do limite sem o passar; é um "
              "critério deste trabalho, não da norma."},
    "rep_nota_series": {
        "es": "La tendencia de cada serie es una prueba de Mann-Kendall sobre "
              "la media espacial de cada fecha.",
        "en": "The trend of each series is a Mann-Kendall test on the spatial "
              "mean of each date.",
        "pt": "A tendência de cada série é um teste de Mann-Kendall sobre a "
              "média espacial de cada data."},
    "rep_nota_enso": {
        "es": "La sección de ENSO usa el índice ONI del CPC de NOAA. Se "
              "contrasta El Niño contra neutral sobre la media espacial de "
              "cada fecha, porque las siete estaciones de un mismo día no son "
              "observaciones independientes. La Niña queda fuera de las "
              "pruebas por tener solo dos fechas. La columna q corrige por "
              "las catorce comparaciones (Benjamini-Hochberg) y es la que hay "
              "que leer.",
        "en": "The ENSO section uses NOAA CPC's ONI index. El Niño is tested "
              "against neutral on the spatial mean of each date, because the "
              "seven stations of a single day are not independent "
              "observations. La Niña is left out of the tests, having only "
              "two dates. The q column corrects for the fourteen comparisons "
              "(Benjamini-Hochberg) and is the one to read.",
        "pt": "A secção de ENSO usa o índice ONI do CPC da NOAA. Contrasta-se "
              "El Niño com neutral sobre a média espacial de cada data, "
              "porque as sete estações de um mesmo dia não são observações "
              "independentes. La Niña fica fora dos testes por ter apenas "
              "duas datas. A coluna q corrige as catorze comparações "
              "(Benjamini-Hochberg) e é a que importa ler."},
    "rep_nota_contexto": {
        "es": "La sección de contexto NO es medición de campo: son capas "
              "derivadas de satélite (ESA WorldCover 2021 y JRC Global "
              "Surface Water 1984–2021), calculadas sobre el área indicada en "
              "esa misma sección.",
        "en": "The context section is NOT field measurement: these are "
              "satellite-derived layers (ESA WorldCover 2021 and JRC Global "
              "Surface Water 1984–2021), computed over the area stated in "
              "that same section.",
        "pt": "A secção de contexto NÃO é medição de campo: são camadas "
              "derivadas de satélite (ESA WorldCover 2021 e JRC Global "
              "Surface Water 1984–2021), calculadas sobre a área indicada "
              "nessa mesma secção."},
    "cifras_area": {"es": "Cifras del área", "en": "Area figures",
                    "pt": "Números da área"},
    "cifras_pedir": {"es": "Calcular", "en": "Compute", "pt": "Calcular"},
    "rep_contexto_falta": {
        "es": "Este servidor no tiene credenciales de Earth Engine, así que "
              "no se pudieron calcular las cifras de uso de suelo ni de agua "
              "histórica. El resto del reporte no depende de ellas.",
        "en": "This server has no Earth Engine credentials, so the land-cover "
              "and historical-water figures could not be computed. The rest "
              "of the report does not depend on them.",
        "pt": "Este servidor não tem credenciais do Earth Engine, pelo que "
              "não foi possível calcular os valores de uso do solo nem de "
              "água histórica. O resto do relatório não depende deles."},
    "rep_contexto": {"es": "Contexto del área", "en": "Area context",
                     "pt": "Contexto da área"},
    "rep_enso_sec": {"es": "El Niño y La Niña", "en": "El Niño and La Niña",
                     "pt": "El Niño e La Niña"},
    "rep_lulc": {"es": "Uso de suelo", "en": "Land cover", "pt": "Uso do solo"},
    "rep_clase": {"es": "Clase", "en": "Class", "pt": "Classe"},
    "rep_superficie": {"es": "Superficie", "en": "Share", "pt": "Superfície"},
    "rep_agua_hist": {"es": "Agua histórica (JRC, 1984–2021)",
                      "en": "Historical water (JRC, 1984–2021)",
                      "pt": "Água histórica (JRC, 1984–2021)"},
    "rep_occ_media": {"es": "Ocurrencia media", "en": "Mean occurrence",
                      "pt": "Ocorrência média"},
    "rep_occ_max": {"es": "Ocurrencia máxima", "en": "Maximum occurrence",
                    "pt": "Ocorrência máxima"},
    "meses_al_anio": {"es": "meses al año", "en": "months per year",
                      "pt": "meses por ano"},
    "rep_estacionalidad": {"es": "Estacionalidad media",
                           "en": "Mean seasonality", "pt": "Sazonalidade média"},
    "rep_area_calc": {"es": "Área analizada", "en": "Area analysed",
                      "pt": "Área analisada"},
    "rep_siempre": {
        "es": "La portada y la nota metodológica van siempre: un PDF circula "
              "suelto y tiene que decir de dónde salió.",
        "en": "The cover and the methodological note are always included: a "
              "PDF travels on its own and has to say where it came from.",
        "pt": "A capa e a nota metodológica vão sempre: um PDF circula "
              "sozinho e tem de dizer de onde veio."},
    "rep_secciones": {"es": "Qué incluir", "en": "What to include",
                      "pt": "O que incluir"},
    "rep_generado": {"es": "Generado el", "en": "Generated on", "pt": "Gerado a"},
    "rep_col_lat": {"es": "Latitud", "en": "Latitude", "pt": "Latitude"},
    "rep_col_lon": {"es": "Longitud", "en": "Longitude", "pt": "Longitude"},
    "rep_col_km": {"es": "km aguas abajo", "en": "km downstream",
                   "pt": "km a jusante"},
    "rep_col_param": {"es": "Parámetro", "en": "Parameter", "pt": "Parâmetro"},
    "rep_col_limite": {"es": "Límite", "en": "Limit", "pt": "Limite"},
    "rep_min": {"es": "mín.", "en": "min.", "pt": "mín."},
    "rep_max": {"es": "máx.", "en": "max.", "pt": "máx."},
    "rep_sin_limite_corto": {"es": "sin límite", "en": "no limit", "pt": "sem limite"},
    # ── ENSO ─────────────────────────────────────────────────────────────
    "nav_enso": {"es": "ENSO", "en": "ENSO", "pt": "ENSO"},
    "enso_h2": {
        "es": "El Niño y La Niña sobre el muestreo",
        "en": "El Niño and La Niña over the campaign",
        "pt": "El Niño e La Niña sobre a amostragem"},
    "enso_texto": {
        "es": "Cada fecha de muestreo cae en una fase del ENSO. El índice ONI "
              "es la media móvil de tres meses de la anomalía de temperatura "
              "superficial en la región Niño 3.4; El Niño empieza en +0.5 y "
              "La Niña en −0.5.",
        "en": "Each sampling date falls within an ENSO phase. The ONI index is "
              "the three-month running mean of the sea-surface temperature "
              "anomaly in the Niño 3.4 region; El Niño starts at +0.5 and "
              "La Niña at −0.5.",
        "pt": "Cada data de amostragem cai numa fase do ENSO. O índice ONI é a "
              "média móvel de três meses da anomalia da temperatura da "
              "superfície na região Niño 3.4; El Niño começa em +0,5 e "
              "La Niña em −0,5."},
    "fase_nino": {"es": "El Niño", "en": "El Niño", "pt": "El Niño"},
    "fase_neutral": {"es": "Neutral", "en": "Neutral", "pt": "Neutral"},
    "fase_nina": {"es": "La Niña", "en": "La Niña", "pt": "La Niña"},
    "enso_fechas": {"es": "Fechas de muestreo por fase",
                    "en": "Sampling dates by phase",
                    "pt": "Datas de amostragem por fase"},
    "enso_aviso_n": {
        "es": "La campaña solo tiene {n} fechas en La Niña. Con esa muestra no "
              "se contrasta nada, así que esa fase se describe pero queda "
              "fuera de las pruebas. La comparación es El Niño contra neutral.",
        "en": "The campaign has only {n} dates under La Niña. Nothing can be "
              "tested with that sample, so the phase is described but left out "
              "of the tests. The comparison is El Niño against neutral.",
        "pt": "A campanha tem apenas {n} datas em La Niña. Com essa amostra "
              "nada se contrasta, por isso essa fase é descrita mas fica fora "
              "dos testes. A comparação é El Niño contra neutral."},
    "enso_metodo": {
        "es": "Mann-Whitney sobre la media espacial de cada fecha, no sobre "
              "las muestras sueltas: las siete estaciones de un mismo día no "
              "son observaciones independientes. La columna q corrige por las "
              "catorce comparaciones (Benjamini-Hochberg), y es la que hay que "
              "mirar.",
        "en": "Mann-Whitney on the spatial mean of each date, not on the "
              "individual samples: the seven stations of a single day are not "
              "independent observations. The q column corrects for the "
              "fourteen comparisons (Benjamini-Hochberg), and it is the one to "
              "read.",
        "pt": "Mann-Whitney sobre a média espacial de cada data, não sobre as "
              "amostras individuais: as sete estações de um mesmo dia não são "
              "observações independentes. A coluna q corrige as catorze "
              "comparações (Benjamini-Hochberg), e é a que importa."},
    "enso_col_dif": {"es": "Diferencia", "en": "Difference", "pt": "Diferença"},
    "enso_sig": {
        "es": "Aguanta la corrección", "en": "Survives the correction",
        "pt": "Resiste à correção"},
    "enso_origen_red": {
        "es": "ONI descargado de NOAA", "en": "ONI downloaded from NOAA",
        "pt": "ONI descarregado da NOAA"},
    "enso_origen_respaldo": {
        "es": "ONI desde la copia local: NOAA no respondió",
        "en": "ONI from the local copy: NOAA did not answer",
        "pt": "ONI a partir da cópia local: a NOAA não respondeu"},
    # ── Perfil, descarga y animacion ─────────────────────────────────────
    "gee_acciones": {"es": "Con esta capa", "en": "With this layer",
                     "pt": "Com esta camada"},
    "perfil_modo": {"es": "Perfil en un punto", "en": "Profile at a point",
                    "pt": "Perfil num ponto"},
    "perfil_pide": {"es": "Haz clic en el mapa para leer el punto.",
                    "en": "Click the map to read the point.",
                    "pt": "Clique no mapa para ler o ponto."},
    "perfil_titulo": {"es": "Perfil espectral", "en": "Spectral profile",
                      "pt": "Perfil espectral"},
    "perfil_escenas": {"es": "{v} de {n} escenas con dato",
                       "en": "{v} of {n} scenes with data",
                       "pt": "{v} de {n} cenas com dado"},
    "perfil_nota": {
        "es": "Una fecha por escena, sin promediar: un hueco quiere decir que "
              "ese día había nube sobre el punto.",
        "en": "One date per scene, not averaged: a gap means there was cloud "
              "over the point that day.",
        "pt": "Uma data por cena, sem média: uma lacuna significa que nesse "
              "dia havia nuvem sobre o ponto."},
    "perfil_vacio": {"es": "Ninguna escena deja ver este punto.",
                     "en": "No scene can see this point.",
                     "pt": "Nenhuma cena deixa ver este ponto."},
    "descargar_tif": {"es": "Descargar GeoTIFF", "en": "Download GeoTIFF",
                      "pt": "Descarregar GeoTIFF"},
    "tif_listo": {"es": "GeoTIFF listo", "en": "GeoTIFF ready",
                  "pt": "GeoTIFF pronto"},
    "tif_escala": {"es": "{s} m por píxel · {crs}",
                   "en": "{s} m per pixel · {crs}",
                   "pt": "{s} m por píxel · {crs}"},
    "tif_remuestreo": {
        "es": "No es la resolución nativa de 10 m: el área pedida no cabe en "
              "el límite de descarga de Earth Engine.",
        "en": "Not the native 10 m resolution: the requested area does not "
              "fit within Earth Engine's download limit.",
        "pt": "Não é a resolução nativa de 10 m: a área pedida não cabe no "
              "limite de descarga do Earth Engine."},
    "animacion_gif": {"es": "Animación GIF", "en": "GIF animation",
                      "pt": "Animação GIF"},
    "gif_cuadros": {"es": "{n} cuadros, uno por mes con escenas",
                    "en": "{n} frames, one per month with scenes",
                    "pt": "{n} quadros, um por mês com cenas"},
    "gee_trabajando": {"es": "Earth Engine está calculando…",
                       "en": "Earth Engine is computing…",
                       "pt": "O Earth Engine está a calcular…"},
    "abrir": {"es": "Abrir", "en": "Open", "pt": "Abrir"},
    # ── Capas de contexto y oceánicas ────────────────────────────────────
    "capa_sola": {"es": "Capa", "en": "Layer", "pt": "Camada"},
    "oceano_vacio": {
        "es": "No hay dato de esa capa en ese mes.",
        "en": "No data for that layer in that month.",
        "pt": "Não há dado dessa camada nesse mês."},
    "p_contexto": {"es": "Contexto", "en": "Context", "pt": "Contexto"},
    "cap_JRC": {"es": "Ocurrencia de agua (JRC, 1984–2021)",
                "en": "Water occurrence (JRC, 1984–2021)",
                "pt": "Ocorrência de água (JRC, 1984–2021)"},
    "cap_WORLDCOVER": {"es": "Uso de suelo (ESA WorldCover 2021)",
                       "en": "Land cover (ESA WorldCover 2021)",
                       "pt": "Uso do solo (ESA WorldCover 2021)"},
    "jrc_nota": {
        "es": "Porcentaje del tiempo con agua entre 1984 y 2021. Dice si el "
              "cauce de hoy es el de siempre.",
        "en": "Share of the time with water between 1984 and 2021. It tells "
              "whether today's channel is the usual one.",
        "pt": "Percentagem do tempo com água entre 1984 e 2021. Diz se o "
              "leito de hoje é o de sempre."},
    "p_oceano": {"es": "Océano y clima", "en": "Ocean and climate",
                 "pt": "Oceano e clima"},
    "cap_SST": {"es": "Temperatura del mar", "en": "Sea surface temperature",
                "pt": "Temperatura do mar"},
    "cap_SST_ANOM": {"es": "Anomalía de temperatura del mar",
                     "en": "Sea surface temperature anomaly",
                     "pt": "Anomalia da temperatura do mar"},
    "cap_CHLOR": {"es": "Clorofila-a oceánica", "en": "Ocean chlorophyll-a",
                  "pt": "Clorofila-a oceânica"},
    "oceano_nota": {
        "es": "El Niño y La Niña se definen sobre la temperatura del "
              "Pacífico, no sobre el río. Elige el mes de una campaña para "
              "ver en qué condiciones se muestreó.",
        "en": "El Niño and La Niña are defined on Pacific temperature, not on "
              "the river. Pick a campaign month to see the conditions it was "
              "sampled under.",
        "pt": "El Niño e La Niña definem-se sobre a temperatura do Pacífico, "
              "não sobre o rio. Escolha o mês de uma campanha para ver em que "
              "condições se amostrou."},
    "oceano_mes": {"es": "Mes", "en": "Month", "pt": "Mês"},
    "sensor": {"es": "Sensor", "en": "Sensor", "pt": "Sensor"},
    "lst_nota": {
        "es": "Landsat 8/9, banda térmica ST_B10, a su resolución nativa de "
              "30 m. No se afina a 10 m: los métodos que lo hacen se apoyan "
              "en la relación entre temperatura y vegetación, que no vale "
              "sobre el agua.",
        "en": "Landsat 8/9, thermal band ST_B10, at its native 30 m. It is "
              "not sharpened to 10 m: the methods that do so rely on the "
              "temperature–vegetation relationship, which does not hold over "
              "water.",
        "pt": "Landsat 8/9, banda térmica ST_B10, na sua resolução nativa de "
              "30 m. Não é afinada para 10 m: os métodos que o fazem apoiam-se "
              "na relação entre temperatura e vegetação, que não vale sobre a "
              "água."},
    "idioma": {"es": "Idioma", "en": "Language", "pt": "Idioma"},

    # ── El visor ─────────────────────────────────────────────────────────
    "visor": {"es": "Visor", "en": "Viewer", "pt": "Visor"},
    "volver": {"es": "Volver a la portada", "en": "Back to the front page",
               "pt": "Voltar à capa"},
    "p_area": {"es": "Área de estudio", "en": "Study area", "pt": "Área de estudo"},
    "p_fecha": {"es": "Fecha", "en": "Date", "pt": "Data"},
    "p_capa": {"es": "Capa", "en": "Layer", "pt": "Camada"},
    "p_parametro": {"es": "Parámetro", "en": "Parameter", "pt": "Parâmetro"},
    "p_estaciones": {"es": "Estaciones", "en": "Stations", "pt": "Estações"},
    "mapa_base": {"es": "Mapa base", "en": "Basemap", "pt": "Mapa base"},
    "base_satelite": {"es": "Satélite", "en": "Satellite", "pt": "Satélite"},
    "base_oscuro": {"es": "Gris oscuro", "en": "Dark grey", "pt": "Cinza escuro"},
    "base_relieve": {"es": "Relieve", "en": "Terrain", "pt": "Relevo"},
    "ver_cauce": {"es": "Trazo del tramo", "en": "Reach line", "pt": "Traço do trecho"},
    "ajustar": {"es": "Ajustar al tramo", "en": "Zoom to the reach",
                "pt": "Ajustar ao trecho"},
    "medir": {"es": "Medir distancia", "en": "Measure distance", "pt": "Medir distância"},
    "medir_ayuda": {
        "es": "Haz clic para marcar puntos. Doble clic para terminar.",
        "en": "Click to drop points. Double-click to finish.",
        "pt": "Clique para marcar pontos. Duplo clique para terminar."},
    "limpiar": {"es": "Limpiar", "en": "Clear", "pt": "Limpar"},
    "lectura_en": {"es": "Lecturas del", "en": "Readings of", "pt": "Leituras de"},
    "elige_estacion": {
        "es": "Elige una estación en el mapa para ver sus lecturas.",
        "en": "Pick a station on the map to see its readings.",
        "pt": "Escolha uma estação no mapa para ver as suas leituras."},
    "serie_completa": {
        "es": "Serie completa", "en": "Full series", "pt": "Série completa"},
    "zoom": {"es": "Zoom", "en": "Zoom", "pt": "Zoom"},
    "escala": {"es": "Escala", "en": "Scale", "pt": "Escala"},
    "capas_gee": {
        "es": "Capas de Earth Engine", "en": "Earth Engine layers",
        "pt": "Camadas do Earth Engine"},
    "gee_falta": {
        "es": "Este servidor no tiene credenciales de Earth Engine, así que las "
              "capas de Sentinel-2 no se pueden pedir. Todo lo que ves sale del "
              "muestreo de campo.",
        "en": "This server has no Earth Engine credentials, so the Sentinel-2 "
              "layers cannot be requested. Everything you see comes from the "
              "field campaign.",
        "pt": "Este servidor não tem credenciais do Earth Engine, por isso as "
              "camadas Sentinel-2 não podem ser pedidas. Tudo o que vê vem da "
              "campanha de campo."},
}

# Nombre largo de cada parámetro, aparte de T para poder recorrerlo entero
# cuando el frontend arma los selectores.
PARAM_T: dict[str, dict[str, str]] = {
    "OD_mg/L": {"es": "Oxígeno disuelto", "en": "Dissolved oxygen", "pt": "Oxigénio dissolvido"},
    "DQO_TOT": {"es": "Demanda química de oxígeno", "en": "Chemical oxygen demand",
                "pt": "Demanda química de oxigénio"},
    "SST": {"es": "Sólidos suspendidos totales", "en": "Total suspended solids",
            "pt": "Sólidos suspensos totais"},
    "SDT": {"es": "Sólidos disueltos totales", "en": "Total dissolved solids",
            "pt": "Sólidos dissolvidos totais"},
    "TURBIEDAD": {"es": "Turbiedad", "en": "Turbidity", "pt": "Turbidez"},
    "pH_CAMPO": {"es": "pH en campo", "en": "Field pH", "pt": "pH em campo"},
    "COLOR_VER": {"es": "Color verdadero", "en": "True colour", "pt": "Cor verdadeira"},
    "N_TOT": {"es": "Nitrógeno total", "en": "Total nitrogen", "pt": "Nitrogénio total"},
    "N_TOTK": {"es": "Nitrógeno Kjeldahl", "en": "Kjeldahl nitrogen", "pt": "Nitrogénio Kjeldahl"},
    "N_ORG": {"es": "Nitrógeno orgánico", "en": "Organic nitrogen", "pt": "Nitrogénio orgânico"},
    "N_NH3": {"es": "Nitrógeno amoniacal", "en": "Ammonia nitrogen", "pt": "Nitrogénio amoniacal"},
    "N_NO2": {"es": "Nitritos", "en": "Nitrite", "pt": "Nitritos"},
    "N_NO3": {"es": "Nitratos", "en": "Nitrate", "pt": "Nitratos"},
    "P_TOT": {"es": "Fósforo total", "en": "Total phosphorus", "pt": "Fósforo total"},
}


WORLDCOVER_T: dict[int, dict[str, str]] = {
    10:  {"es": "Arbolado", "en": "Tree cover", "pt": "Floresta"},
    20:  {"es": "Matorral", "en": "Shrubland", "pt": "Matagal"},
    30:  {"es": "Pastizal", "en": "Grassland", "pt": "Pastagem"},
    40:  {"es": "Cultivo", "en": "Cropland", "pt": "Cultivo"},
    50:  {"es": "Urbano", "en": "Built-up", "pt": "Urbano"},
    60:  {"es": "Suelo desnudo", "en": "Bare or sparse", "pt": "Solo nu"},
    70:  {"es": "Nieve y hielo", "en": "Snow and ice", "pt": "Neve e gelo"},
    80:  {"es": "Agua permanente", "en": "Permanent water", "pt": "Água permanente"},
    90:  {"es": "Humedal herbáceo", "en": "Herbaceous wetland", "pt": "Zona húmida herbácea"},
    95:  {"es": "Manglar", "en": "Mangroves", "pt": "Mangal"},
    100: {"es": "Musgo y liquen", "en": "Moss and lichen", "pt": "Musgo e líquen"},
}


def worldcover(lang: str) -> dict[str, str]:
    l = lang if lang in IDIOMAS else "es"
    return {str(k): v[l] for k, v in WORLDCOVER_T.items()}


def paquete(lang: str) -> dict[str, str]:
    """Todas las cadenas de un idioma. Un idioma desconocido cae en español."""
    if lang not in IDIOMAS:
        lang = "es"
    return {k: v[lang] for k, v in T.items()}


def params(lang: str) -> dict[str, str]:
    if lang not in IDIOMAS:
        lang = "es"
    return {k: v[lang] for k, v in PARAM_T.items()}


def faltantes() -> list[str]:
    """Claves sin los tres idiomas. La prueba de humo falla si devuelve algo."""
    malas = []
    for tabla, etiqueta in ((T, "T"), (PARAM_T, "PARAM_T")):
        for clave, valores in tabla.items():
            for idioma in IDIOMAS:
                if not valores.get(idioma, "").strip():
                    malas.append(f"{etiqueta}.{clave}:{idioma}")
    return malas

# Nombre de cada indice espectral. El nombre corto (NDWI, SABI) es el mismo en
# todos lados porque es nomenclatura, no traduccion; lo que se traduce es que
# mide cada uno.
INDICE_T: dict[str, dict[str, str]] = {
    "LST": {"es": "Temperatura superficial",
            "en": "Land surface temperature",
            "pt": "Temperatura da superfície"},
    "RGB":     {"es": "Color natural",         "en": "True colour",         "pt": "Cor natural"},
    "NDWI":    {"es": "Agua (McFeeters)",      "en": "Water (McFeeters)",   "pt": "Água (McFeeters)"},
    "MNDWI":   {"es": "Agua turbia (Xu)",      "en": "Turbid water (Xu)",   "pt": "Água turva (Xu)"},
    "NDTI":    {"es": "Turbidez",              "en": "Turbidity",           "pt": "Turbidez"},
    "NDCI":    {"es": "Clorofila red edge",    "en": "Red-edge chlorophyll","pt": "Clorofila red edge"},
    "SABI":    {"es": "Floración algal",       "en": "Algal bloom",         "pt": "Floração de algas"},
    "CDOM":    {"es": "Materia orgánica",      "en": "Organic matter",      "pt": "Matéria orgânica"},
    "AWEInsh": {"es": "Extracción de agua",    "en": "Water extraction",    "pt": "Extração de água"},
    "NDVI":    {"es": "Vegetación",            "en": "Vegetation",          "pt": "Vegetação"},
    "EVI":     {"es": "Vegetación mejorada",   "en": "Enhanced vegetation", "pt": "Vegetação melhorada"},
}


def indices(lang: str) -> dict[str, str]:
    """Nombre completo de cada indice en el idioma pedido."""
    l = lang if lang in IDIOMAS else "es"
    return {k: f"{k} · {v[l]}" if k != "RGB" else v[l] for k, v in INDICE_T.items()}
