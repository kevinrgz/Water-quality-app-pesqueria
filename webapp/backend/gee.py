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

import os
import threading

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
    # Color natural, para mirar la escena antes de creerle a un índice
    "RGB": dict(bandas="B4, B3, B2",
                vis={"min": 0, "max": 3000, "bands": ["B4", "B3", "B2"]}),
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
    try:
        import ee
    except ImportError:
        return False, "sin_earthengine_api"

    sa = os.environ.get("GEE_SERVICE_ACCOUNT")
    clave = os.environ.get("GEE_CREDENTIALS")
    proyecto = os.environ.get("GEE_PROJECT")

    try:
        if sa and clave:
            ee.Initialize(ee.ServiceAccountCredentials(sa, key_data=clave))
        elif proyecto:
            ee.Initialize(project=proyecto)
        else:
            return False, "sin_credenciales"
        # Initialize no llama a nadie: el primer getInfo es el que de verdad
        # dice si hay permiso, y conviene enterarse aqui y no en cada tesela.
        ee.Number(1).getInfo()
        return True, None
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"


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
    coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
            .filterBounds(geom)
            .filterDate(inicio, fin)
            .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", umbral)))

    n = coll.size().getInfo()
    if n == 0:
        return {"vacio": True, "escenas": 0}

    compuesto = coll.map(_mascara_nubes).median().clip(geom)
    cfg = INDICES[indice]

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
