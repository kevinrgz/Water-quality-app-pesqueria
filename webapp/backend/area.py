"""Área de estudio subida por quien usa el visor.

El archivo que llega es dato ajeno, así que se trata como tal:

- El zip nunca se extrae a disco. Se lee con `/vsizip/` de GDAL, que entra al
  archivo sin escribir nada fuera, de modo que una entrada con `..` en la ruta
  (el truco clásico del zip-slip) no tiene dónde aterrizar.
- Hay tope de bytes, de capas y de vértices, porque un polígono de cien mil
  nodos no lo dibuja el navegador ni lo acepta Earth Engine de buena gana.
- Solo se lee la primera capa. Un GeoPackage puede traer veinte.
"""
from __future__ import annotations

import json
import secrets
from collections import OrderedDict
import os
import tempfile

MAX_BYTES = 25 * 1024 * 1024        # 25 MB
MAX_VERTICES = 6000                 # por encima, se simplifica
EXTENSIONES = {".zip", ".geojson", ".json", ".kml", ".kmz", ".gpkg", ".gml"}


class AreaInvalida(Exception):
    """El archivo llegó, pero no se puede usar como área de estudio."""


# Las geometrias subidas se guardan aqui para recortar por el poligono y no
# por su rectangulo. No van en la URL porque un contorno municipal son miles
# de vertices; el cliente manda una clave corta y el servidor pone la figura.
# Tope por memoria: cada entrada son unos pocos cientos de KB como mucho.
_GUARDADAS: "OrderedDict[str, dict]" = OrderedDict()
MAX_GUARDADAS = 64


def guardar(geojson: dict) -> str:
    clave = secrets.token_urlsafe(9)
    _GUARDADAS[clave] = geojson
    while len(_GUARDADAS) > MAX_GUARDADAS:
        _GUARDADAS.popitem(last=False)      # fuera la mas vieja
    return clave


def recuperar(clave: str | None) -> dict | None:
    """La geometria de esa clave, o None si no esta.

    Puede no estar si el servidor se reinicio desde que se subio el archivo.
    Quien llama decide que hacer; aqui no se inventa una figura.
    """
    if not clave:
        return None
    g = _GUARDADAS.get(clave)
    if g is not None:
        _GUARDADAS.move_to_end(clave)       # usada: que no caiga la primera
    return g


def _ruta_gdal(ruta: str, nombre: str) -> str:
    """Un zip se abre con el prefijo de GDAL; lo demás, tal cual."""
    return f"/vsizip/{ruta}" if nombre.lower().endswith(".zip") else ruta


def _vertices(geom) -> int:
    from shapely.geometry import mapping

    def contar(x):
        if isinstance(x, (list, tuple)):
            if x and isinstance(x[0], (int, float)):
                return 1
            return sum(contar(i) for i in x)
        return 0

    return contar(mapping(geom)["coordinates"])


def leer(nombre: str, datos: bytes) -> dict:
    """Devuelve el área en EPSG:4326 lista para el mapa y para Earth Engine."""
    ext = os.path.splitext(nombre)[1].lower()
    if ext not in EXTENSIONES:
        raise AreaInvalida(
            "formato no soportado: usa .zip (shapefile), .geojson, .kml o .gpkg")
    if not datos:
        raise AreaInvalida("el archivo llegó vacío")
    if len(datos) > MAX_BYTES:
        raise AreaInvalida(f"el archivo pasa de {MAX_BYTES // (1024 * 1024)} MB")

    import geopandas as gpd

    # Carpeta propia y recién creada, solo para este archivo
    with tempfile.TemporaryDirectory(prefix="area_") as carpeta:
        ruta = os.path.join(carpeta, "subido" + ext)
        with open(ruta, "wb") as f:
            f.write(datos)
        try:
            gdf = gpd.read_file(_ruta_gdal(ruta, nombre), engine="pyogrio")
        except Exception as e:
            raise AreaInvalida(f"no se pudo leer: {type(e).__name__}") from e

        if gdf.empty:
            raise AreaInvalida("el archivo no trae geometrías")

        origen = str(gdf.crs) if gdf.crs else None
        if gdf.crs is None:
            # Sin CRS declarado lo mas probable es que ya venga en grados; se
            # asume 4326 y se avisa, en vez de rechazarlo o de callarselo.
            gdf = gdf.set_crs(4326)
            origen = "no declarado, se asumió EPSG:4326"

        # El area en km2 se mide en una proyeccion de areas iguales. Calcularla
        # en grados da un numero sin significado fisico.
        try:
            km2 = float(gdf.to_crs(6933).area.sum() / 1_000_000)
        except Exception:
            km2 = float("nan")

        gdf = gdf.to_crs(4326)
        partes = int(len(gdf))
        union = gdf.geometry.union_all()

        if union.is_empty:
            raise AreaInvalida("la geometría resultante está vacía")

        # Las auto-intersecciones son de lo mas comun en datos de SIG reales, y
        # una geometria invalida envenena todo lo que viene despues: simplify
        # da resultados impredecibles y Earth Engine la rechaza. Se repara una
        # vez, aqui, en vez de ir sorteandola mas abajo.
        reparado = False
        if not union.is_valid:
            from shapely.validation import make_valid
            arreglo = make_valid(union)
            # make_valid puede devolver una coleccion con lineas y puntos
            # sueltos; del area de estudio solo interesan las superficies.
            if arreglo.geom_type.startswith("Geometry") or \
               arreglo.geom_type in ("MultiPolygon", "Polygon"):
                from shapely.geometry import MultiPolygon, Polygon
                caras = [g for g in getattr(arreglo, "geoms", [arreglo])
                         if isinstance(g, (Polygon, MultiPolygon))]
                if caras:
                    union = caras[0] if len(caras) == 1 else MultiPolygon(
                        [c for g in caras
                         for c in (g.geoms if g.geom_type == "MultiPolygon" else [g])])
                    reparado = True
        if union.is_empty:
            raise AreaInvalida("no quedó superficie tras reparar la geometría")

        simplificado = False
        # Una sola pasada con una tolerancia calculada a ojo se queda corta: el
        # numero de vertices que quita simplify depende de la forma, no solo de
        # la tolerancia. Se sube la tolerancia hasta cumplir el tope, con un
        # maximo de intentos para no quedarse dando vueltas con una geometria
        # rara. ~11 m iniciales, doblando cada vez.
        # Simplificar no puede cambiar el area de estudio, solo aligerarla.
        # Douglas-Peucker sobre una curva suave es de todo o nada: con los
        # nodos muy juntos, en cuanto la tolerancia pasa la flecha del arco se
        # lleva casi todos los vertices de golpe. Por eso no basta con contar:
        # se exige ademas conservar el area dentro del 2 %, y si ninguna
        # tolerancia lo logra, se prefiere el poligono pesado al deformado.
        area_ref = union.area
        original, tol = union, 0.0001
        for _ in range(20):
            if _vertices(union) <= MAX_VERTICES:
                break
            prueba = original.simplify(tol, preserve_topology=True)
            tol *= 1.6
            if prueba.is_empty or not prueba.is_valid:
                continue
            if area_ref > 0 and abs(prueba.area - area_ref) / area_ref > 0.02:
                continue          # deforma: esa tolerancia no sirve
            union = prueba
            simplificado = True
        else:
            # Se agotaron los intentos sin bajar del tope sin deformar. Se deja
            # como esta y se dice, que es mejor que entregar otra figura.
            pass

        minx, miny, maxx, maxy = union.bounds
        from shapely.geometry import mapping
        figura = {"type": "Feature", "properties": {},
                  "geometry": json.loads(json.dumps(mapping(union)))}
        return {
            "clave": guardar(figura),
            "geojson": {"type": "Feature", "properties": {},
                        "geometry": json.loads(json.dumps(mapping(union)))},
            "bbox": [round(minx, 6), round(miny, 6), round(maxx, 6), round(maxy, 6)],
            "area_km2": None if km2 != km2 else round(km2, 2),
            "partes": partes,
            "vertices": _vertices(union),
            "simplificado": simplificado,
            "reparado": reparado,
            "crs_origen": origen,
            "nombre": os.path.basename(nombre),
        }
