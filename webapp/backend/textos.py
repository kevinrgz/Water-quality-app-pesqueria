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
        "es": "Río Pesquería", "en": "Pesquería River", "pt": "Rio Pesquería"},
    "nav_tramo": {"es": "El tramo", "en": "The reach", "pt": "O trecho"},
    "nav_series": {"es": "Series", "en": "Series", "pt": "Séries"},
    "nav_norma": {"es": "Norma", "en": "Standard", "pt": "Norma"},
    "nav_satelite": {"es": "Satélite", "en": "Satellite", "pt": "Satélite"},
    "saltar": {
        "es": "Saltar al contenido", "en": "Skip to content", "pt": "Pular para o conteúdo"},

    # Primera pantalla
    "hero_h1": {
        "es": "{km} kilómetros de río, medidos desde la orilla y desde órbita",
        "en": "{km} kilometres of river, measured from the bank and from orbit",
        "pt": "{km} quilómetros de rio, medidos da margem e da órbita"},
    "hero_entrada": {
        "es": "Siete estaciones sobre el Pesquería, catorce parámetros de calidad del agua y "
              "las imágenes de Sentinel-2 que cubren cada fecha de muestreo. La medición de "
              "campo califica a la imagen; la imagen extiende la medición al resto del cauce.",
        "en": "Seven stations along the Pesquería, fourteen water-quality parameters and the "
              "Sentinel-2 imagery covering every sampling date. The field reading calibrates "
              "the image; the image extends the reading along the rest of the channel.",
        "pt": "Sete estações no Pesquería, catorze parâmetros de qualidade da água e as "
              "imagens Sentinel-2 que cobrem cada data de amostragem. A medição de campo "
              "calibra a imagem; a imagem estende a medição ao resto do canal."},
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
        "es": "Globo terrestre con la cuenca del Pesquería señalada",
        "en": "Globe with the Pesquería basin marked",
        "pt": "Globo terrestre com a bacia do Pesquería assinalada"},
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
