"""Sirve teselas de los rásteres propios, sin dejar descargar el original.

La idea: las imágenes de alta resolución se miran pero no se bajan. Al
servirlas como teselas, lo que sale por la red son recortes de 256 px ya
reproyectados; el GeoTIFF entero no se expone en ninguna ruta. Es la misma
razón por la que Earth Engine sirve teselas y no escenas.

No usa rio-tiler ni morecantile a propósito: `WarpedVRT` de rasterio hace la
reproyección al vuelo y el resto es aritmética de Web Mercator. Son cuarenta
líneas y el despliegue no necesita dos paquetes más.
"""
from __future__ import annotations

import datetime as _dt
import io
import json
import math
import os
import re
import threading
from pathlib import Path

CARPETA = Path(os.environ.get(
    "RASTERS_DIR", Path(__file__).resolve().parent.parent / "rasters"))

TAM = 256                      # lado de la tesela, en pixeles
R = 6378137.0                  # radio de Web Mercator
ORIGEN = math.pi * R           # media circunferencia: media anchura del mundo

_abiertos: dict[str, tuple] = {}
_cerrojo = threading.Lock()


def _limites_tesela(z: int, x: int, y: int) -> tuple[float, float, float, float]:
    """Los bordes de una tesela XYZ en metros de Web Mercator (EPSG:3857)."""
    lado = 2 * ORIGEN / (2 ** z)
    izq = -ORIGEN + x * lado
    arr = ORIGEN - y * lado
    return izq, arr - lado, izq + lado, arr


# Nombres legibles, por si el archivo se llama "amm_2026_...". Se editan sin
# tocar codigo: rasters/nombres.json, con una entrada por prefijo y un texto
# por idioma. Lo que no este ahi sale con su propia clave.
def _nombres() -> dict:
    ruta = CARPETA / "nombres.json"
    if not ruta.is_file():
        return {}
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except Exception:
        return {}


# amm_2026_20260319_TCI_2.5m -> zona "amm", fecha 2026-03-19
_PATRON = re.compile(r"^(?P<zona>[a-zA-Z]+)_\d{4}_(?P<fecha>\d{8})_")


def _descifrar(clave: str) -> tuple[str | None, str | None]:
    m = _PATRON.match(clave)
    if not m:
        return None, None
    try:
        f = _dt.datetime.strptime(m.group("fecha"), "%Y%m%d").date()
    except ValueError:
        return m.group("zona"), None
    return m.group("zona"), f.isoformat()


_catalogo: list[dict] | None = None


def catalogo(refrescar: bool = False) -> list[dict]:
    """Que rasteres hay, con su extension en grados y su resolucion.

    Se lee el encabezado de cada archivo, no el archivo entero: con imagenes
    de decenas de miles de pixeles de lado eso importa.
    """
    global _catalogo
    if _catalogo is not None and not refrescar:
        return _catalogo
    if not CARPETA.is_dir():
        _catalogo = []
        return _catalogo
    import rasterio
    from rasterio.warp import transform_bounds

    etiquetas = _nombres()
    salida = []
    for ruta in sorted(CARPETA.glob("*.tif")):
        try:
            zona, fecha = _descifrar(ruta.stem)
            with rasterio.open(ruta) as d:
                caja = transform_bounds(d.crs, "EPSG:4326", *d.bounds)
                salida.append({
                    "clave": ruta.stem,
                    "bbox": [round(v, 6) for v in caja],
                    "resolucion": round(float(d.res[0]), 2),
                    "bandas": d.count,
                    "ancho": d.width, "alto": d.height,
                    # El zoom al que un pixel de pantalla vale un pixel del
                    # raster: pasado eso solo se amplia, no se ve mas detalle.
                    "zoom_max": _zoom_nativo(d, caja),
                    # Sello del archivo. Va en la URL de la tesela para que
                    # al reemplazar un raster el navegador no siga sirviendo
                    # las teselas del anterior: con un ano de cache por
                    # delante, sin esto se quedaria con las viejas.
                    "v": str(int(ruta.stat().st_mtime)),
                    "zona": zona, "fecha": fecha,
                    "nombre": etiquetas.get(zona or "", None),
                })
        except Exception:
            continue          # un archivo ilegible no tumba el catalogo entero
    # La mas reciente primero: es la que casi siempre se quiere ver encima.
    salida.sort(key=lambda r: (r.get("fecha") or "", r["clave"]), reverse=True)
    _catalogo = salida
    return _catalogo


def _zoom_nativo(d, caja) -> int:
    lat = (caja[1] + caja[3]) / 2
    # Metros por pixel de pantalla en el zoom z: 156543.03 * cos(lat) / 2^z
    metros = float(d.res[0])
    if d.crs and d.crs.to_epsg() == 4326:
        metros *= 111_320 * math.cos(math.radians(lat))
    z = math.log2(156543.03392 * math.cos(math.radians(lat)) / max(metros, 1e-9))
    return max(0, min(22, int(round(z)) + 1))


def _abrir(clave: str):
    """Abre el raster una vez y lo deja abierto, con su cerrojo.

    Abrir en cada tesela cuesta mas que leerla. Y el objeto de rasterio no es
    seguro entre hilos —FastAPI sirve las rutas sincronas en un pool—, asi que
    cada uno lleva el suyo.
    """
    with _cerrojo:
        if clave in _abiertos:
            return _abiertos[clave]
        ruta = CARPETA / f"{clave}.tif"
        # El nombre viene de la URL: que no se pueda salir de la carpeta.
        if not ruta.is_file() or ruta.parent.resolve() != CARPETA.resolve():
            raise FileNotFoundError(clave)
        import rasterio
        from rasterio.vrt import WarpedVRT
        d = rasterio.open(ruta)
        # add_alpha convierte la mascara interna del archivo en una banda
        # alfa de verdad. Sin esto, un mosaico de vuelos pinta su rectangulo
        # envolvente en negro opaco sobre el mapa: la huella real es un
        # poligono irregular y el resto son pixeles (0,0,0) que WarpedVRT no
        # distingue del negro legitimo, porque el archivo no declara nodata.
        vrt = WarpedVRT(d, crs="EPSG:3857", resampling=1,   # bilinear
                        add_alpha=True)
        par = (vrt, threading.Lock())
        _abiertos[clave] = par
        return par


def tesela(clave: str, z: int, x: int, y: int) -> bytes:
    """Una tesela PNG. Fuera del raster devuelve transparente, no un error."""
    import numpy as np
    from PIL import Image
    from rasterio.windows import from_bounds

    vrt, cerrojo = _abrir(clave)
    izq, aba, der, arr = _limites_tesela(z, x, y)
    b = vrt.bounds

    # Lo que de verdad se solapa. WarpedVRT no admite lecturas desbordadas,
    # asi que en vez de pedirle el rectangulo entero se le pide la parte que
    # existe y se pega en su sitio dentro de la tesela. El resto queda
    # transparente, que es lo que tiene que pasar en el borde de la imagen.
    cizq, caba = max(izq, b.left), max(aba, b.bottom)
    cder, carr = min(der, b.right), min(arr, b.top)
    if cder <= cizq or carr <= caba:
        return _vacia()

    ancho, alto = der - izq, arr - aba
    px0 = int(round((cizq - izq) / ancho * TAM))
    px1 = int(round((cder - izq) / ancho * TAM))
    py0 = int(round((arr - carr) / alto * TAM))
    py1 = int(round((arr - caba) / alto * TAM))
    if px1 <= px0 or py1 <= py0:
        return _vacia()

    # La ultima banda del VRT es el alfa que add_alpha anadio; el color son
    # las de antes.
    color = min(vrt.count - 1, 3)
    alfa_i = vrt.count
    forma = (py1 - py0, px1 - px0)
    with cerrojo:
        ven = from_bounds(cizq, caba, cder, carr, vrt.transform)
        datos = vrt.read(indexes=list(range(1, color + 1)), window=ven,
                         out_shape=(color, *forma))
        visible = vrt.read(indexes=alfa_i, window=ven, out_shape=forma)

    trozo = datos.astype("uint8")
    rgb = np.repeat(trozo, 3, axis=0) if color == 1 else trozo[:3]
    visible = visible.astype("uint8")

    lienzo = np.zeros((TAM, TAM, 4), dtype="uint8")
    lienzo[py0:py1, px0:px1, 0] = rgb[0]
    lienzo[py0:py1, px0:px1, 1] = rgb[1]
    lienzo[py0:py1, px0:px1, 2] = rgb[2]
    lienzo[py0:py1, px0:px1, 3] = visible

    buf = io.BytesIO()
    Image.fromarray(lienzo, mode="RGBA").save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def _vacia() -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGBA", (TAM, TAM), (0, 0, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()
