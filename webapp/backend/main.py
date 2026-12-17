"""API de la app nueva.

Un solo proceso sirve la API y los archivos del frontend, asi que basta un
contenedor y una URL al desplegar. La app de Streamlit no se toca: esta vive en
webapp/ y solo lee los mismos archivos de datos de la raiz del repositorio.
"""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import data, textos

WEB = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "web"))

app = FastAPI(title="Calidad del Agua — Rio Pesqueria", docs_url="/api/docs",
              openapi_url="/api/openapi.json")


def _gee() -> tuple[bool, str | None]:
    """Earth Engine solo si el servidor trae credenciales en el entorno.

    En local no las hay, y la app tiene que seguir funcionando sin ellas en vez
    de reventar al arrancar: todo lo que sale del CSV de campo es independiente
    de GEE.
    """
    sa = os.environ.get("GEE_SERVICE_ACCOUNT")
    key = os.environ.get("GEE_CREDENTIALS")
    if not sa or not key:
        return False, "sin_credenciales"
    try:
        import ee
        ee.Initialize(ee.ServiceAccountCredentials(sa, key_data=key))
        return True, None
    except Exception as e:  # noqa: BLE001 — el detalle se muestra tal cual
        return False, f"{type(e).__name__}: {e}"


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
    gee_ok, gee_err = _gee()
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
        "gee": {"ok": gee_ok, "detalle": gee_err},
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


@app.get("/api/salud")
def salud():
    gee_ok, gee_err = _gee()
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


app.mount("/", StaticFiles(directory=WEB, html=True), name="web")
