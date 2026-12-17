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
    "marca": {
        "es": "Calidad del Agua", "en": "Water Quality", "pt": "Qualidade da Água"},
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
        "es": "Ver el tramo", "en": "View the reach", "pt": "Ver o trecho"},
    "hero_accion_2": {
        "es": "Leer el método", "en": "Read the method", "pt": "Ler o método"},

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
    "idioma": {"es": "Idioma", "en": "Language", "pt": "Idioma"},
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
