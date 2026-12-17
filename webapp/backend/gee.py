"""Capas de Earth Engine para el visor.

Las fórmulas, la máscara de nubes y las paletas están copiadas de `app.py`,
no reescritas: si el visor y la app de la tesis calcularan distinto el mismo
índice, los dos números acabarían en la misma defensa y no cuadrarían.

Lo único que cambia es qué se hace con la imagen. `app.py` la reduce a
estadísticas zonales y a miniaturas para el PDF; aquí se pide un mapa de
teselas XYZ, que es lo que un visor necesita y lo que hace que una capa de
Sentinel-2 se pueda encimar al mapa base sin descargar nada.
"""
from __future__ import annotations

import logging
import os
import threading

from . import config

# Se carga aqui y no en main.py para que valga tambien al usar el modulo desde
# un script o una prueba, no solo al arrancar el servidor.
config.cargar()

# El bbox por defecto: el tramo muestreado con un margen de ~0.05°
BBOX_PESQUERIA = [-100.62, 25.72, -100.05, 25.95]

# ── Índices ─────────────────────────────────────────────────────────────────
# Copiados de app.py. `vis` son los mismos min/max y la misma paleta, para que
# un NDWI aquí y un NDWI allá se vean del mismo color.
INDICES: dict[str, dict] = {
    "NDWI": dict(bandas="B3, B8", vis={"min": -0.5, "max": 0.5, "palette": [
        "#8c510a", "#d8b365", "#f6e8c3", "#c7eae5", "#5ab4ac", "#01665e"]}),
    "MNDWI": dict(bandas="B3, B11", vis={"min": -0.5, "max": 0.5, "palette": [
        "#7f3b08", "#b35806", "#fee0b6", "#d8daeb", "#8073ac", "#542788"]}),
    "NDTI": dict(bandas="B4, B3", vis={"min": -0.3, "max": 0.3, "palette": [
        "#08519c", "#6baed6", "#fee5d9", "#fc9272", "#de2d26", "#a50f15"]}),
    "NDCI": dict(bandas="B5, B4", vis={"min": -0.3, "max": 0.3, "palette": [
        "#ffffcc", "#c2e699", "#78c679", "#31a354", "#006837"]}),
    "SABI": dict(bandas="B8, B4, B2, B3", vis={"min": -0.1, "max": 0.2, "palette": [
        "#081d58", "#253494", "#225ea8", "#41b6c4", "#7fcdbb", "#c7e9b4", "#ffffcc"]}),
    "CDOM": dict(bandas="B3, B4", vis={"min": 0.5, "max": 3.0, "palette": [
        "#fff7ec", "#fee8c8", "#fdd49e", "#fdbb84", "#fc8d59", "#e34a33", "#b30000"]}),
    "AWEInsh": dict(bandas="B3, B8, B11, B12", vis={"min": -0.5, "max": 0.5, "palette": [
        "#543005", "#bf812d", "#f6e8c3", "#c7eae5", "#35978f", "#003c30"]}),
    "NDVI": dict(bandas="B8, B4", vis={"min": -0.2, "max": 0.8, "palette": [
        "#a50026", "#d73027", "#fee08b", "#d9ef8b", "#66bd63", "#1a9850", "#006837"]}),
    "EVI": dict(bandas="B8, B4, B2", vis={"min": -0.1, "max": 0.8, "palette": [
        "#a50026", "#f46d43", "#fee08b", "#d9ef8b", "#66bd63", "#1a9850", "#004529"]}),
    # LST no sale de Sentinel-2: Sentinel-2 no lleva banda térmica. Viene de
    # la banda ST_B10 de Landsat 8/9, a su resolución nativa de 30 m.
    "LST": dict(bandas="ST_B10", fuente="landsat", escala=30, unidad="°C",
                vis={"min": 15, "max": 45, "palette": [
                    "#313695", "#4575b4", "#abd9e9", "#ffffbf",
                    "#fdae61", "#d73027", "#a50026"]}),
    # Color natural, para mirar la escena antes de creerle a un índice
    "RGB": dict(bandas="B4, B3, B2",
                vis={"min": 0, "max": 3000, "bands": ["B4", "B3", "B2"]}),
}

_log = logging.getLogger(__name__)

# Motivos cortos y sin datos dentro. Lo demas va al log del servidor.
_MOTIVOS = {
    "EEException": "proyecto_sin_acceso",
    "InvalidValue": "credenciales_mal_formadas",
    "ValueError": "credenciales_mal_formadas",
    "DefaultCredentialsError": "sin_credenciales",
    "RefreshError": "credenciales_rechazadas",
}

_estado: tuple[bool, str | None] | None = None
_candado = threading.Lock()


def disponible() -> tuple[bool, str | None]:
    """¿Se puede hablar con Earth Engine? Se resuelve una vez por proceso.

    Dos caminos: la cuenta de servicio que usa el despliegue (dos variables de
    entorno), o las credenciales de usuario ya guardadas en la máquina más un
    proyecto de Cloud, que es lo que Earth Engine exige desde 2023.
    """
    global _estado
    if _estado is not None:
        return _estado
    with _candado:
        if _estado is None:
            _estado = _conectar()
    return _estado


def _conectar() -> tuple[bool, str | None]:
    """Conecta con Earth Engine y devuelve un MOTIVO CORTO si no pudo.

    El motivo viaja al navegador en /api/arranque, asi que nunca puede ser el
    mensaje de la excepcion. Cuando la clave de la cuenta de servicio esta mal
    formada, la libreria la incluye entera en el error — clave privada
    incluida —, y eso acabaria servido a cualquiera que abra la pagina. Lo
    largo va al log del servidor, que solo ve quien lo opera.
    """
    try:
        import ee
    except ImportError:
        return False, "sin_earthengine_api"

    sa = os.environ.get("GEE_SERVICE_ACCOUNT")
    clave = os.environ.get("GEE_CREDENTIALS")
    proyecto = os.environ.get("GEE_PROJECT")

    via = ""
    try:
        if sa and clave:
            via = "cuenta de servicio"
            ee.Initialize(ee.ServiceAccountCredentials(sa, key_data=clave))
        elif proyecto:
            via = f"proyecto {proyecto}"
            ee.Initialize(project=proyecto)
        else:
            return False, "sin_credenciales"
        # Initialize no llama a nadie: el primer getInfo es el que de verdad
        # dice si hay permiso, y conviene enterarse aqui y no en cada tesela.
        ee.Number(1).getInfo()
        return True, None
    except Exception as e:
        _log.warning("Earth Engine no conecto por %s: %s", via, type(e).__name__,
                     exc_info=True)
        # Solo el tipo, nunca el texto: el texto puede traer la clave dentro.
        return False, _MOTIVOS.get(type(e).__name__, "error_de_conexion")


def _mascara_nubes(imagen):
    """Máscara píxel a píxel con la banda QA60. Igual que en app.py."""
    qa = imagen.select("QA60")
    limpio = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return imagen.updateMask(limpio)


def _calcular(img, indice: str):
    """Las fórmulas de app.py, sin tocar un coeficiente."""
    if indice == "NDVI":
        return img.normalizedDifference(["B8", "B4"]).rename("NDVI")
    if indice == "NDWI":
        return img.normalizedDifference(["B3", "B8"]).rename("NDWI")
    if indice == "MNDWI":
        return img.normalizedDifference(["B3", "B11"]).rename("MNDWI")
    if indice == "NDTI":
        return img.normalizedDifference(["B4", "B3"]).rename("NDTI")
    if indice == "NDCI":
        return img.normalizedDifference(["B5", "B4"]).rename("NDCI")
    if indice == "SABI":
        num = img.select("B8").subtract(img.select("B4"))
        den = img.select("B2").add(img.select("B3"))
        return num.divide(den.where(den.eq(0), 0.0001)).rename("SABI")
    if indice == "CDOM":
        b4 = img.select("B4").where(img.select("B4").eq(0), 1)
        return img.select("B3").divide(b4).rename("CDOM")
    if indice == "AWEInsh":
        b3 = img.select("B3").toFloat()
        b8 = img.select("B8").toFloat()
        b11 = img.select("B11").toFloat()
        b12 = img.select("B12").toFloat()
        return (b3.subtract(b11)).multiply(4).subtract(
            b8.multiply(0.25).add(b12.multiply(2.75))).rename("AWEInsh")
    if indice == "EVI":
        b8 = img.select("B8").toFloat()
        b4 = img.select("B4").toFloat()
        b2 = img.select("B2").toFloat()
        num = b8.subtract(b4).multiply(2.5)
        den = b8.add(b4.multiply(6)).subtract(b2.multiply(7.5)).add(10000)
        return num.divide(den).rename("EVI")
    return None


def teselas(indice: str, inicio: str, fin: str, nubes: int = 60,
            bbox: list[float] | None = None) -> dict:
    """Devuelve la plantilla XYZ de un compuesto mediano del periodo.

    Mediana y no la escena más limpia: una sola fecha deja huecos donde la
    máscara QA60 quitó nubes, y un hueco en un visor se lee como «aquí no hay
    agua», que es justo lo contrario de lo que pasa.
    """
    # El argumento se valida antes que la conexion: un indice que no existe es
    # una peticion mal hecha, haya credenciales o no, y debe contestar 400.
    if indice not in INDICES:
        raise ValueError(f"indice desconocido: {indice}")
    ok, detalle = disponible()
    if not ok:
        raise RuntimeError(detalle or "sin_credenciales")

    import ee

    geom = ee.Geometry.Rectangle(bbox or BBOX_PESQUERIA)
    # El mismo criterio que app.py: umbral de escena generoso, porque la
    # mascara QA60 ya descarta la nube real pixel a pixel. Filtrar fuerte por
    # el porcentaje de la escena entera tira imagenes utiles.
    umbral = max(int(nubes), 80)
    cfg = INDICES[indice]

    # LST viene de otro satélite y no pasa por la máscara QA60 de Sentinel-2.
    if cfg.get("fuente") == "landsat":
        coll = _coleccion_lst(geom, inicio, fin, umbral)
        n = coll.size().getInfo()
        if n == 0:
            return {"vacio": True, "escenas": 0}
        mapa = coll.median().clip(geom).getMapId(cfg["vis"])
        return {
            "vacio": False, "url": mapa["tile_fetcher"].url_format,
            "escenas": int(n), "indice": indice, "bandas": cfg["bandas"],
            "fuente": "Landsat 8/9 C2 L2", "escala": cfg["escala"],
            "unidad": cfg["unidad"],
            "vis": {"min": cfg["vis"]["min"], "max": cfg["vis"]["max"],
                    "palette": cfg["vis"]["palette"]},
            "inicio": inicio, "fin": fin, "nubes": umbral,
        }

    coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geom)
            .filterDate(inicio, fin)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", umbral)))

    n = coll.size().getInfo()
    if n == 0:
        return {"vacio": True, "escenas": 0}

    compuesto = coll.map(_mascara_nubes).median().clip(geom)

    if indice == "RGB":
        imagen = compuesto.select(["B4", "B3", "B2"])
        vis = {k: v for k, v in cfg["vis"].items() if k != "bands"}
    else:
        imagen = _calcular(compuesto, indice)
        vis = cfg["vis"]

    mapa = imagen.getMapId(vis)
    return {
        "vacio": False,
        "url": mapa["tile_fetcher"].url_format,
        "escenas": int(n),
        "indice": indice,
        "bandas": cfg["bandas"],
        "vis": {"min": cfg["vis"]["min"], "max": cfg["vis"]["max"],
                "palette": cfg["vis"].get("palette")},
        "inicio": inicio, "fin": fin, "nubes": umbral,
    }


# ── Limites de Earth Engine que conviene respetar desde aqui ────────────────
# getDownloadURL corta en 32 MB. Un GeoTIFF float32 de una banda son 4 bytes
# por pixel, asi que 4 millones de pixeles van holgados y 8 ya rozan. Se
# ajusta la escala a la superficie pedida en vez de dejar que Earth Engine
# conteste un error que el usuario no puede interpretar.
MAX_PIXELES = 4_000_000
ESCALAS = [10, 20, 30, 60, 100, 200, 300, 500, 1000]
MAX_CUADROS = 60          # un GIF mas largo que esto no lo ve nadie


def _coleccion(geom, inicio: str, fin: str, nubes: int):
    """La coleccion Sentinel-2 del periodo, ya sin nubes."""
    import ee
    umbral = max(int(nubes), 80)
    return (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geom)
            .filterDate(inicio, fin)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", umbral))
            .map(_mascara_nubes))


def _preparar(indice: str, inicio: str, fin: str, bbox: list[float] | None,
              nubes: int):
    """Validacion y conexion, en ese orden, comunes a las tres salidas."""
    if indice not in INDICES:
        raise ValueError(f"indice desconocido: {indice}")
    ok, detalle = disponible()
    if not ok:
        raise RuntimeError(detalle or "sin_credenciales")
    import ee
    geom = ee.Geometry.Rectangle(bbox or BBOX_PESQUERIA)
    return ee, geom, _coleccion(geom, inicio, fin, nubes)


def _visualizar(img, indice: str):
    cfg = INDICES[indice]
    if indice == "RGB":
        vis = {k: v for k, v in cfg["vis"].items() if k != "bands"}
        return img.select(["B4", "B3", "B2"]).visualize(**vis)
    return _calcular(img, indice).visualize(**cfg["vis"])


def perfil(indice: str, lat: float, lon: float, inicio: str, fin: str,
           nubes: int = 60) -> dict:
    """El valor del indice en un punto, escena a escena.

    Esto es lo que no se puede leer en un mapa: como se mueve el indice en un
    sitio concreto a lo largo del periodo. Sirve para poner una estacion de
    muestreo al lado de lo que el satelite vio ese dia.

    Devuelve una fecha por escena, no un compuesto: aqui si interesa el dato
    suelto, con sus huecos, porque un hueco significa que ese dia habia nube
    sobre el punto y eso tambien es informacion.
    """
    if indice == "RGB":
        raise ValueError("RGB no es un indice: no tiene perfil")
    ee, geom, coll = _preparar(indice, inicio, fin, None, nubes)
    if INDICES[indice].get("fuente") == "landsat":
        coll = _coleccion_lst(geom, inicio, fin, max(int(nubes), 80))

    punto = ee.Geometry.Point([float(lon), float(lat)])
    coll = coll.filterBounds(punto)
    n = coll.size().getInfo()
    if n == 0:
        return {"vacio": True, "escenas": 0}
    if n > 400:
        raise ValueError("periodo demasiado largo para un perfil")

    esLandsat = INDICES[indice].get("fuente") == "landsat"
    escala = INDICES[indice].get("escala", 10)
    serie = coll.map(lambda img: (img.select("LST") if esLandsat
                                  else _calcular(img, indice))
                     .rename("v")
                     .copyProperties(img, ["system:time_start"]))
    filas = ee.ImageCollection(serie).getRegion(punto, escala).getInfo()

    # La primera fila es la cabecera: [id, longitude, latitude, time, v]
    cab = filas[0]
    iT, iV = cab.index("time"), cab.index("v")
    import datetime as dt
    puntos = []
    for f in filas[1:]:
        if f[iV] is None:            # nube sobre el punto ese dia
            continue
        puntos.append({
            "fecha": dt.datetime.fromtimestamp(
                f[iT] / 1000, dt.timezone.utc).strftime("%Y-%m-%d"),
            "valor": round(float(f[iV]), 4),
        })
    puntos.sort(key=lambda p: p["fecha"])

    cfg = INDICES[indice]
    return {
        "vacio": not puntos,
        "indice": indice, "lat": float(lat), "lon": float(lon),
        "escenas": int(n), "validas": len(puntos),
        "vis": {"min": cfg["vis"]["min"], "max": cfg["vis"]["max"]},
        "puntos": puntos,
    }


def _escala_para(geom, ee) -> tuple[int, int]:
    """La escala mas fina que cabe en el limite de descarga, y sus pixeles."""
    area = geom.area(maxError=1).getInfo()
    for s in ESCALAS:
        if area / (s * s) <= MAX_PIXELES:
            return s, int(area / (s * s))
    return ESCALAS[-1], int(area / (ESCALAS[-1] ** 2))


def descarga(indice: str, inicio: str, fin: str,
             bbox: list[float] | None = None, nubes: int = 60) -> dict:
    """URL de descarga del compuesto como GeoTIFF, para llevarlo a un SIG.

    El visor sirve para mirar; para medir, recortar o cruzar con otra capa
    hace falta el raster en el disco. Va con su CRS y su escala declaradas,
    porque un GeoTIFF sin eso no se puede usar en un trabajo serio.
    """
    ee, geom, coll = _preparar(indice, inicio, fin, bbox, nubes)
    n = coll.size().getInfo()
    if n == 0:
        return {"vacio": True, "escenas": 0}

    esLandsat = INDICES[indice].get("fuente") == "landsat"
    if esLandsat:
        coll = _coleccion_lst(geom, inicio, fin, max(int(nubes), 80))
        n = coll.size().getInfo()
        if n == 0:
            return {"vacio": True, "escenas": 0}
    escala, pixeles = _escala_para(geom, ee)
    # Nunca mas fino que la resolucion de la fuente: pedir LST a 10 m no
    # inventa detalle, solo infla el archivo con pixeles repetidos.
    escala = max(escala, INDICES[indice].get("escala", 10))
    compuesto = coll.median().clip(geom)
    if esLandsat:
        imagen = compuesto.select("LST")
    elif indice == "RGB":
        imagen = compuesto.select(["B4", "B3", "B2"])
    else:
        imagen = _calcular(compuesto, indice).rename(indice)

    url = imagen.getDownloadURL({
        "region": geom, "scale": escala, "crs": "EPSG:4326",
        "format": "GEO_TIFF", "filePerBand": False,
    })
    return {
        "vacio": False, "url": url, "indice": indice, "escenas": int(n),
        # Se dice la escala porque casi nunca es la nativa de 10 m: el tramo
        # entero no cabe en el limite de descarga, y alguien que mida sobre
        # el raster tiene que saber con que resolucion esta midiendo.
        "escala": escala, "nativa": escala == INDICES[indice].get("escala", 10), "pixeles": pixeles,
        "crs": "EPSG:4326", "inicio": inicio, "fin": fin,
    }


def animacion(indice: str, inicio: str, fin: str,
              bbox: list[float] | None = None, nubes: int = 60,
              fps: int = 3) -> dict:
    """GIF con un compuesto por mes: la evolucion del tramo en el periodo."""
    ee, geom, coll = _preparar(indice, inicio, fin, bbox, nubes)
    if coll.size().getInfo() == 0:
        return {"vacio": True, "cuadros": 0}

    d0, d1 = ee.Date(inicio), ee.Date(fin)
    meses = d1.difference(d0, "month").ceil().getInfo()
    if meses > MAX_CUADROS:
        raise ValueError("periodo demasiado largo para una animacion")

    def por_mes(i):
        ini = d0.advance(i, "month")
        sub = coll.filterDate(ini, ini.advance(1, "month"))
        # Un mes sin escenas da una imagen toda enmascarada. Se marca con n
        # para poder quitarlo: un cuadro en blanco en mitad del GIF se lee
        # como "el rio desaparecio", que no es lo que paso.
        return (_visualizar(sub.median().clip(geom), indice)
                .set("n", sub.size())
                .set("mes", ini.format("YYYY-MM")))

    serie = (ee.ImageCollection(ee.List.sequence(0, meses - 1).map(por_mes))
             .filter(ee.Filter.gt("n", 0)))
    cuadros = serie.size().getInfo()
    if cuadros == 0:
        return {"vacio": True, "cuadros": 0}

    url = serie.getVideoThumbURL({
        "region": geom, "dimensions": 640, "format": "gif",
        "framesPerSecond": max(1, min(int(fps), 10)),
    })
    return {
        "vacio": False, "url": url, "indice": indice, "cuadros": int(cuadros),
        "meses": [m for m in serie.aggregate_array("mes").getInfo()],
        "inicio": inicio, "fin": fin,
    }


# ── Capas de contexto: no son indices del agua, son el marco donde esta ─────
CONTEXTO: dict[str, dict] = {
    # Ocurrencia historica de agua 1984-2021: que porcentaje del tiempo hubo
    # agua en cada pixel. Dice si el cauce que se ve hoy es el de siempre.
    "JRC": dict(
        coleccion="JRC/GSW1_4/GlobalSurfaceWater", banda="occurrence",
        vis={"min": 0, "max": 100,
             "palette": ["#ffffff", "#d0e7ff", "#6ab5ff", "#0066cc", "#003580"]},
        unidad="%", credito="JRC Global Surface Water 1984-2021"),
    "WORLDCOVER": dict(
        coleccion="ESA/WorldCover/v200",
        credito="ESA WorldCover 2021 (v200)"),
}

# Codigos de clase de ESA WorldCover y su color oficial.
WORLDCOVER_CLASES: list[tuple[int, str]] = [
    (10, "006400"), (20, "ffbb22"), (30, "ffff4c"), (40, "f096ff"),
    (50, "fa0000"), (60, "b4b4b4"), (70, "f0f0f0"), (80, "0064c8"),
    (90, "0096a0"), (95, "00cf75"), (100, "fae6a0"),
]

# Capas oceanicas: el contexto climatico, no el rio.
OCEANO: dict[str, dict] = {
    "SST": dict(vis={"min": 10, "max": 32, "palette": [
        "#313695", "#4575b4", "#74add1", "#abd9e9", "#e0f3f8", "#ffffbf",
        "#fee090", "#fdae61", "#f46d43", "#d73027", "#a50026"]},
        unidad="°C", credito="NOAA CDR OISST v2.1"),
    "SST_ANOM": dict(vis={"min": -4, "max": 4, "palette": [
        "#313695", "#4575b4", "#74add1", "#abd9e9", "#ffffbf",
        "#fdae61", "#f46d43", "#d73027", "#a50026"]},
        unidad="°C", credito="NOAA CDR OISST v2.1 · anomalía vs 1982-presente"),
    "CHLOR": dict(vis={"min": -1.5, "max": 1.0, "palette": [
        "#08306b", "#08519c", "#2171b5", "#4292c6", "#6baed6", "#74c476",
        "#41ab5d", "#238b45", "#006d2c", "#ffeda0", "#feb24c"]},
        unidad="log₁₀ mg/m³", credito="NASA OceanData L3SMI"),
}


def _coleccion_lst(geom, inicio: str, fin: str, nubes: int):
    """Landsat 8 y 9 Collection 2, nivel 2, en grados Celsius.

    LST no sale de Sentinel-2: Sentinel-2 no lleva banda termica. Viene de la
    banda ST_B10 de Landsat, con los coeficientes de escala de Collection 2.
    """
    import ee

    def a_celsius(img):
        return (img.select("ST_B10")
                .multiply(0.00341802).add(149.0).subtract(273.15)
                .rename("LST")
                .copyProperties(img, ["system:time_start"]))

    def una(cual):
        return (ee.ImageCollection(cual)
                .filterBounds(geom).filterDate(inicio, fin)
                .filter(ee.Filter.lt("CLOUD_COVER", max(int(nubes), 80))))

    return (una("LANDSAT/LC08/C02/T1_L2")
            .merge(una("LANDSAT/LC09/C02/T1_L2"))
            .map(a_celsius))


def contexto(cual: str, bbox: list[float] | None = None) -> dict:
    """Capas de referencia que no dependen de la fecha elegida."""
    if cual not in CONTEXTO:
        raise ValueError(f"capa de contexto desconocida: {cual}")
    ok, detalle = disponible()
    if not ok:
        raise RuntimeError(detalle or "sin_credenciales")

    import ee
    geom = ee.Geometry.Rectangle(bbox or BBOX_PESQUERIA)
    cfg = CONTEXTO[cual]

    if cual == "WORLDCOVER":
        img = ee.ImageCollection(cfg["coleccion"]).first().clip(geom)
        # Se remapea a 0..10 en vez de estirar 10..100 linealmente sobre once
        # colores: los codigos de clase no estan repartidos de forma regular
        # (95 y 100 van pegados), asi que el estiramiento le da a alguna clase
        # un color interpolado que no es el suyo. Remapeado, cada clase recibe
        # exactamente su color oficial.
        codigos = [c for c, _ in WORLDCOVER_CLASES]
        img = img.remap(codigos, list(range(len(codigos))))
        vis = {"min": 0, "max": len(codigos) - 1,
               "palette": [f"#{h}" for _, h in WORLDCOVER_CLASES]}
        datos = {"clases": codigos}
    else:
        img = ee.Image(cfg["coleccion"]).select(cfg["banda"]).clip(geom)
        vis = cfg["vis"]
        datos = {"unidad": cfg.get("unidad", "")}

    mapa = img.getMapId(vis)
    return {"vacio": False, "url": mapa["tile_fetcher"].url_format,
            "capa": cual, "credito": cfg["credito"],
            "vis": {"min": vis["min"], "max": vis["max"],
                    "palette": vis.get("palette")},
            **datos}


def oceano(cual: str, anio: int, mes: int) -> dict:
    """Temperatura del mar, su anomalía y clorofila, mes a mes.

    Es el contexto climático del muestreo: El Niño y La Niña se definen sobre
    la temperatura del Pacífico, no sobre el río. Aquí se puede ver el mes
    concreto en que se tomó cada campaña.
    """
    if cual not in OCEANO:
        raise ValueError(f"capa oceánica desconocida: {cual}")
    if not (1 <= int(mes) <= 12):
        raise ValueError("mes fuera de rango")
    ok, detalle = disponible()
    if not ok:
        raise RuntimeError(detalle or "sin_credenciales")

    import ee
    ini = f"{int(anio)}-{int(mes):02d}-01"
    sig = ee.Date(ini).advance(1, "month")
    cfg = OCEANO[cual]

    if cual == "CHLOR":
        # MODIS-Aqua desde 2002; VIIRS cubre lo que MODIS ya no alcanza.
        fuente, img = None, None
        for nombre, col in (("MODIS-Aqua", "NASA/OCEANDATA/MODIS-Aqua/L3SMI"),
                            ("VIIRS-Snpp", "NASA/OCEANDATA/VIIRS-Snpp/L3SMI")):
            c = ee.ImageCollection(col).filterDate(ini, sig).select("chlor_a")
            if c.size().getInfo() > 0:
                fuente, img = nombre, c.mean()
                break
        if img is None:
            return {"vacio": True, "capa": cual}
        # En logaritmo: la clorofila abarca tres ordenes de magnitud y en
        # escala lineal todo el oceano abierto sale del mismo color.
        imagen = img.log10().rename("chl_log")
        extra = {"sensor": fuente}
    else:
        sst = (ee.ImageCollection("NOAA/CDR/OISST/V2_1")
               .filterDate(ini, sig).select("sst")
               .map(lambda i: i.multiply(0.01).rename("SST")).mean())
        if cual == "SST":
            imagen, extra = sst, {}
        else:
            import datetime as _dt
            clim = (ee.ImageCollection("NOAA/CDR/OISST/V2_1")
                    .filterDate("1982-01-01", f"{_dt.date.today().year + 1}-01-01")
                    .select("sst")
                    .filter(ee.Filter.calendarRange(int(mes), int(mes), "month"))
                    .map(lambda i: i.multiply(0.01).rename("SST")).mean())
            imagen = sst.subtract(clim).rename("SST_anom")
            extra = {"climatologia": "1982–presente, mismo mes"}

    mapa = imagen.getMapId(cfg["vis"])
    return {"vacio": False, "url": mapa["tile_fetcher"].url_format,
            "capa": cual, "anio": int(anio), "mes": int(mes),
            "credito": cfg["credito"], "unidad": cfg["unidad"],
            "vis": {"min": cfg["vis"]["min"], "max": cfg["vis"]["max"],
                    "palette": cfg["vis"]["palette"]},
            **extra}


def _cifra(crudo: dict, banda: str, reductor: str) -> float | None:
    """Saca una cifra de un reduceRegion sin fiarse del nombre de la clave.

    Earth Engine la nombra segun el reductor: con uno combinado sale
    "banda_mean", con uno solo sale "banda" a secas. Pedir la forma que no es
    devuelve None, y un `or 0` detras convierte ese None en un cero que se
    publica como si fuera una medicion. Paso de verdad con la estacionalidad.

    Devuelve None cuando no hay valor, y quien llame decide: omitir la cifra,
    nunca inventarla.
    """
    for clave in (f"{banda}_{reductor}", banda):
        v = crudo.get(clave)
        if v is not None:
            return round(v, 1)
    return None


def estadisticas(bbox: list[float] | None = None) -> dict:
    """Cifras del área: cuánta agua hubo y en qué se usa el suelo.

    Las capas se pueden mirar, pero un trabajo necesita el número. Sale del
    mismo recorte que se está viendo, así que si hay un área subida, las
    cifras son de esa área y no del tramo por defecto.
    """
    ok, detalle = disponible()
    if not ok:
        raise RuntimeError(detalle or "sin_credenciales")

    import ee
    geom = ee.Geometry.Rectangle(bbox or BBOX_PESQUERIA)
    res: dict = {"area_km2": round(geom.area(maxError=1).getInfo() / 1e6, 2)}

    # Cada bloque va por separado: que falle la ocurrencia de agua no tiene
    # por que dejar sin cifras al uso de suelo.
    try:
        jrc = ee.Image(CONTEXTO["JRC"]["coleccion"]).clip(geom)
        # Un solo reduceRegion con el reductor combinado sobre las dos bandas:
        # asi las claves salen todas con sufijo y no hay dos convenios de
        # nombres conviviendo, que es justo lo que se colo la primera vez.
        crudo = jrc.select(["occurrence", "seasonality"]).reduceRegion(
            reducer=ee.Reducer.mean().combine(ee.Reducer.max(), sharedInputs=True),
            geometry=geom, scale=30, maxPixels=int(1e8)).getInfo()
        cifras = {
            "ocurrencia_media": _cifra(crudo, "occurrence", "mean"),
            "ocurrencia_max": _cifra(crudo, "occurrence", "max"),
            "estacionalidad": _cifra(crudo, "seasonality", "mean"),
        }
        # Sin el valor, fuera la clave. Publicar un 0 por no encontrarlo seria
        # dar por medido lo que no se midio.
        res["jrc"] = {k: v for k, v in cifras.items() if v is not None}
    except Exception as e:
        res["jrc_error"] = f"{type(e).__name__}"

    try:
        wc = ee.ImageCollection(CONTEXTO["WORLDCOVER"]["coleccion"]).first().clip(geom)
        hist = wc.reduceRegion(reducer=ee.Reducer.frequencyHistogram(),
                               geometry=geom, scale=10,
                               maxPixels=int(1e9)).getInfo()
        crudo = hist.get("Map") or {}
        total = sum(crudo.values()) or 1
        # Lista de pares y no diccionario: JavaScript reordena las claves de
        # objeto que parecen enteros, asi que un dict con codigos de clase
        # llegaria al navegador ordenado por codigo y no por superficie.
        # Ordenado de mayor a menor: lo primero que alguien quiere saber es
        # que domina el area, no cual es la clase numero 10.
        res["lulc"] = sorted(
            ([int(k), round(v / total * 100, 1)] for k, v in crudo.items() if v > 0),
            key=lambda x: -x[1])
        res["lulc_pixeles"] = int(total)
    except Exception as e:
        res["lulc_error"] = f"{type(e).__name__}"

    return res
