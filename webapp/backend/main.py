"""API de la app nueva.

Un solo proceso sirve la API y los archivos del frontend, asi que basta un
contenedor y una URL al desplegar. La app de Streamlit no se toca: esta vive en
webapp/ y solo lee los mismos archivos de datos de la raiz del repositorio.
"""
from __future__ import annotations

import os

import datetime as _dt

from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import area, data, enso, gee, propias, reporte, textos

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web"))

app = FastAPI(title="Calidad del Agua — Rio Pesqueria", docs_url="/api/docs",
              openapi_url="/api/openapi.json")


@app.middleware("http")
async def sin_cache(request, call_next):
    """El HTML, el CSS y el JS se revalidan siempre.

    Sin esto el navegador se queda con la version vieja despues de cada cambio,
    y en produccion evita que alguien vea una pagina a medio actualizar. Los
    archivos son pocos y pequenos, asi que el costo es despreciable.
    """
    r = await call_next(request)
    if not request.url.path.startswith("/api/"):
        r.headers["Cache-Control"] = "no-cache, must-revalidate"
    return r


@app.get("/api/arranque")
def arranque(lang: str = Query("es")):
    """Todo lo que la primera pantalla necesita, en una sola peticion."""
    gee_ok, gee_err = gee.disponible()
    res = data.resumen()
    return {
        "lang": lang if lang in textos.IDIOMAS else "es",
        "idiomas": textos.IDIOMAS,
        "t": textos.paquete(lang),
        "params": textos.params(lang),
        "unidades": {k: v["unidad"] for k, v in data.PARAMETROS.items()},
        "limites": {k: v["limite"] for k, v in data.PARAMETROS.items()},
        "resumen": res,
        "estaciones": data.estaciones(),
        "fechas": data.fechas(),
        "gee": {"ok": gee_ok, "detalle": gee_err,
                "indices": textos.indices(lang),
                "contexto": list(gee.CONTEXTO),
                "oceano": list(gee.OCEANO),
                "worldcover": textos.worldcover(lang),
                "wc_colores": {str(c): f"#{h}" for c, h in gee.WORLDCOVER_CLASES},
                # Desde cuando se puede pedir cada indice. El visor lo usa para
                # poner el minimo del calendario, asi que no se puede elegir
                # una fecha en la que el satelite aun no volaba.
                "cobertura": {k: gee.cobertura(k) for k in gee.INDICES},
                "hoy": _dt.date.today().isoformat(),
                "bbox": gee.BBOX_PESQUERIA},
        # Rasteres propios de alta resolucion. Van fuera del bloque "gee"
        # porque no vienen de Earth Engine: los sirve este mismo servidor.
        "propias": propias.catalogo(),
    }


@app.get("/api/serie")
def serie(parametro: str, estacion: str | None = None):
    try:
        return {"parametro": parametro, "estacion": estacion,
                "puntos": data.serie(parametro, estacion)}
    except KeyError:
        raise HTTPException(404, f"Parametro desconocido: {parametro}")


@app.get("/api/norma")
def norma(fecha: str | None = None):
    return data.norma(fecha)


def _caja(bbox: str | None) -> list[float] | None:
    """lon_min,lat_min,lon_max,lat_max -> lista, o 400 si viene mal."""
    if not bbox:
        return None
    try:
        caja = [float(v) for v in bbox.split(",")]
    except ValueError:
        caja = []
    if len(caja) != 4:
        raise HTTPException(400, "bbox debe ser lon_min,lat_min,lon_max,lat_max")
    return caja


def _recorte(bbox: str | None, area_clave: str | None):
    """Por donde se recorta: el poligono subido si lo hay, o el rectangulo.

    Devuelve (recorte, exacto). `exacto` es False cuando se pidio recortar por
    un area pero su geometria ya no esta —el servidor se reinicio— y hubo que
    caer al rectangulo. Se dice en la respuesta en vez de callarlo: un
    rectangulo donde se esperaba un contorno cambia las cifras.
    """
    figura = area.recuperar(area_clave)
    if figura is not None:
        return figura, True
    return _caja(bbox), not area_clave


@app.get("/api/capa")
def capa(indice: str = Query(...), inicio: str = Query(...), fin: str = Query(...),
         nubes: int = Query(60, ge=0, le=100),
         bbox: str | None = Query(None, description="lon_min,lat_min,lon_max,lat_max"),
         area_clave: str | None = Query(None, alias="area")):
    """Plantilla XYZ de un compuesto de Sentinel-2 para encimar al mapa base."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.teselas(indice, inicio, fin, nubes, recorte),
                "recorte_exacto": exacto}
    except RuntimeError as e:
        # Sin credenciales no es un error del cliente: es una capacidad que
        # este servidor no tiene, y el visor ya sabe decirlo.
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/perfil")
def perfil(indice: str = Query(...), lat: float = Query(..., ge=-90, le=90),
           lon: float = Query(..., ge=-180, le=180),
           inicio: str = Query(...), fin: str = Query(...),
           nubes: int = Query(60, ge=0, le=100)):
    """El indice en un punto, escena a escena, a lo largo del periodo."""
    try:
        return gee.perfil(indice, lat, lon, inicio, fin, nubes)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/descarga")
def descarga(indice: str = Query(...), inicio: str = Query(...),
             fin: str = Query(...), nubes: int = Query(60, ge=0, le=100),
             bbox: str | None = Query(None),
             area_clave: str | None = Query(None, alias="area")):
    """URL de descarga del compuesto como GeoTIFF."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.descarga(indice, inicio, fin, recorte, nubes),
                "recorte_exacto": exacto}
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/animacion")
def animacion(indice: str = Query(...), inicio: str = Query(...),
              fin: str = Query(...), nubes: int = Query(60, ge=0, le=100),
              fps: int = Query(3, ge=1, le=10),
              bbox: str | None = Query(None),
              area_clave: str | None = Query(None, alias="area")):
    """GIF con un compuesto mensual del periodo."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.animacion(indice, inicio, fin, recorte, nubes, fps),
                "recorte_exacto": exacto}
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/descarga_contexto")
def descarga_contexto(capa: str = Query(...), bbox: str | None = Query(None),
                      area_clave: str | None = Query(None, alias="area")):
    """GeoTIFF de una capa de contexto. No lleva periodo: no depende de el."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.descarga_contexto(capa, recorte),
                "recorte_exacto": exacto}
    except ValueError as e:
        raise HTTPException(400, str(e))
    except RuntimeError as e:
        raise HTTPException(503, str(e))


@app.get("/api/contexto")
def contexto(capa: str = Query(...), bbox: str | None = Query(None),
             area_clave: str | None = Query(None, alias="area")):
    """Capas de referencia: ocurrencia de agua y uso de suelo."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.contexto(capa, recorte), "recorte_exacto": exacto}
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/oceano")
def oceano(capa: str = Query(...), anio: int = Query(..., ge=1982, le=2100),
           mes: int = Query(..., ge=1, le=12)):
    """Temperatura del mar, su anomalía y clorofila, mes a mes."""
    try:
        return gee.oceano(capa, anio, mes)
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/estadisticas")
def estadisticas(bbox: str | None = Query(None),
                 area_clave: str | None = Query(None, alias="area")):
    """Cifras del área: ocurrencia de agua y reparto del uso de suelo."""
    try:
        recorte, exacto = _recorte(bbox, area_clave)
        return {**gee.estadisticas(recorte), "recorte_exacto": exacto}
    except RuntimeError as e:
        raise HTTPException(503, str(e))
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/area")
async def subir_area(archivo: UploadFile = File(...)):
    """Lee el área de estudio que sube quien usa el visor.

    El archivo es dato ajeno: ni se extrae a disco ni se ejecuta nada de él.
    Ver backend/area.py para los topes y la lectura con /vsizip/.
    """
    datos = await archivo.read(area.MAX_BYTES + 1)
    try:
        return area.leer(archivo.filename or "", datos)
    except area.AreaInvalida as e:
        raise HTTPException(400, str(e))


@app.get("/api/reporte")
def pdf_reporte(lang: str = Query("es"), fecha: str | None = Query(None),
                secciones: str | None = Query(
                    None, description="lista separada por comas; vacío = todas"),
                bbox: str | None = Query(None),
                area_clave: str | None = Query(None, alias="area")):
    """Reporte PDF a la carta: el cliente dice qué secciones quiere."""
    # secciones ausente -> None (todas). Presente pero vacio -> [], que el
    # armador rechaza en vez de interpretarlo como "todas".
    pedidas = (None if secciones is None
               else [x.strip() for x in secciones.split(",") if x.strip()])
    try:
        recorte, _ = _recorte(bbox, area_clave)
        pdf = reporte.campana(lang, fecha, pedidas, recorte)
    except ValueError as e:
        # Pedir una seccion que no existe es una peticion mal hecha, y hay que
        # decir cual: un 500 generico no deja arreglarla.
        raise HTTPException(400, str(e))
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, f"no se pudo armar el reporte: {type(e).__name__}")
    nombre = f"campana-pesqueria-{fecha or data.resumen()['hasta']}-{lang}.pdf"
    return Response(
        pdf, media_type="application/pdf",
        # inline y no attachment: asi se puede mirar antes de guardarlo, y el
        # nombre sigue puesto para cuando se descargue.
        headers={"Content-Disposition": f'inline; filename="{nombre}"'})


@app.get("/api/enso")
def enso_analisis():
    """Fase del ENSO en cada fecha de muestreo y contraste entre fases."""
    return enso.analisis()


@app.get("/api/salud")
def salud():
    gee_ok, gee_err = gee.disponible()
    return {"ok": True, "gee": gee_ok, "gee_detalle": gee_err,
            "textos_faltantes": textos.faltantes()}


# Los logos viven en la raiz del repositorio porque los usa tambien la app de
# Streamlit. Se sirven de uno en uno y no montando la carpeta: ahi estan
# tambien el CSV de campo y el pickle de 77 MB.
LOGOS = {"uanl": "logo_uanl.png", "fic": "logo_fic.png",
         "geomatica": "logo_geomatica.png"}


@app.get("/logo/{cual}")
def logo(cual: str):
    nombre = LOGOS.get(cual)
    if not nombre:
        raise HTTPException(404, "logo desconocido")
    return FileResponse(os.path.join(data.RAIZ, nombre), media_type="image/png")


@app.get("/visor")
def visor():
    return FileResponse(os.path.join(WEB, "visor.html"))


@app.get("/")
def raiz():
    return FileResponse(os.path.join(WEB, "index.html"))


@app.exception_handler(404)
async def no_encontrado(request, exc):
    if request.url.path.startswith("/api/"):
        return JSONResponse({"error": "no encontrado"}, status_code=404)
    return FileResponse(os.path.join(WEB, "index.html"), status_code=200)


@app.get("/api/propia/{clave}/{z}/{x}/{y}.png")
def propia(clave: str, z: int, x: int, y: int):
    """Una tesela de un raster propio.

    Se sirven teselas y no el archivo: la imagen se mira, no se baja. El
    GeoTIFF original no esta expuesto en ninguna ruta.
    """
    try:
        datos = propias.tesela(clave, z, x, y)
    except FileNotFoundError:
        raise HTTPException(404, "raster desconocido")
    except Exception as e:
        raise HTTPException(500, type(e).__name__)
    # Las teselas de un raster fijo no cambian: que el navegador las guarde.
    return Response(content=datos, media_type="image/png",
                    headers={"Cache-Control": "public, max-age=86400"})


# El mount en la raiz atrapa cualquier ruta que se declare despues de el,
# asi que va el ultimo.
app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
