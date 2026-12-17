"""Lectura de los datos de campo.

Este modulo no importa streamlit a proposito: lo usan la API nueva y cualquier
script, y la app de Streamlit sigue con su propia copia intacta en app.py. El
CSV y el JSON de metadatos se leen de la raiz del repositorio, que es donde ya
viven, para no duplicar archivos de datos.
"""
from __future__ import annotations

import json
import math
import os
from functools import lru_cache

import pandas as pd


def _km(a: dict, b: dict) -> float:
    """Distancia en linea recta entre dos estaciones, en kilometros."""
    r = 6371.0
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp = p2 - p1
    dl = math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
CSV = os.path.join(RAIZ, "INDICES_completo.csv")
META = os.path.join(RAIZ, "modelo_rf_v3_meta.json")

# Los 14 parametros que el modelo cubre, con su unidad y el limite de la
# NOM-001-SEMARNAT-2021 para rios (promedio mensual). None = la norma no fija
# limite para ese parametro, asi que solo se grafica.
PARAMETROS = {
    "OD_mg/L":    dict(unidad="mg/L",  limite=5.0,  sentido="min"),
    "DQO_TOT":    dict(unidad="mg/L",  limite=210.0, sentido="max"),
    "SST":        dict(unidad="mg/L",  limite=72.0, sentido="max"),
    "SDT":        dict(unidad="mg/L",  limite=None, sentido="max"),
    "TURBIEDAD":  dict(unidad="NTU",   limite=None, sentido="max"),
    "pH_CAMPO":   dict(unidad="pH",    limite=None, sentido="rango", rango=(6.0, 9.0)),
    "COLOR_VER":  dict(unidad="Pt-Co", limite=None, sentido="max"),
    "N_TOT":      dict(unidad="mg/L",  limite=25.0, sentido="max"),
    "N_TOTK":     dict(unidad="mg/L",  limite=None, sentido="max"),
    "N_ORG":      dict(unidad="mg/L",  limite=None, sentido="max"),
    "N_NH3":      dict(unidad="mg/L",  limite=None, sentido="max"),
    "N_NO2":      dict(unidad="mg/L",  limite=None, sentido="max"),
    "N_NO3":      dict(unidad="mg/L",  limite=None, sentido="max"),
    "P_TOT":      dict(unidad="mg/L",  limite=5.0,  sentido="max"),
}

# Orden de aguas abajo. El CSV numera los puntos pero no dice cual esta rio
# arriba; el orden sale de la longitud, que en el Pesqueria crece hacia la
# desembocadura, y se calcula una sola vez en estaciones().


@lru_cache(maxsize=1)
def tabla() -> pd.DataFrame:
    df = pd.read_csv(CSV)
    df["target_date"] = pd.to_datetime(df["target_date"], format="%m/%d/%Y")
    # La columna .geo trae el punto como GeoJSON dentro de una cadena.
    coords = df[".geo"].apply(lambda s: json.loads(s)["coordinates"])
    df["lon"] = coords.apply(lambda c: float(c[0]))
    df["lat"] = coords.apply(lambda c: float(c[1]))
    return df


@lru_cache(maxsize=1)
def metadatos() -> dict:
    with open(META, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def estaciones() -> list[dict]:
    """Las 7 estaciones de muestreo, ordenadas de aguas arriba a aguas abajo."""
    df = tabla()
    filas = []
    for nombre, g in df.groupby("nombre"):
        filas.append(dict(
            id=nombre,
            numero=int(nombre.split("_")[-1]),
            lon=round(float(g["lon"].mean()), 6),
            lat=round(float(g["lat"].mean()), 6),
            muestras=int(len(g)),
            desde=g["target_date"].min().date().isoformat(),
            hasta=g["target_date"].max().date().isoformat(),
        ))
    # El Pesqueria corre hacia el oriente: a mayor longitud, mas aguas abajo.
    filas.sort(key=lambda f: f["lon"])
    # km acumulados sobre la cadena de estaciones. No es la longitud real del
    # cauce, que serpentea y sale mas larga; es lo que los propios datos miden.
    acum = 0.0
    for i, f in enumerate(filas):
        if i:
            acum += _km(filas[i - 1], f)
        f["orden"] = i
        f["km"] = round(acum, 1)
    return filas


@lru_cache(maxsize=1)
def fechas() -> list[str]:
    return sorted({d.date().isoformat() for d in tabla()["target_date"]})


def serie(parametro: str, estacion: str | None = None) -> list[dict]:
    """Serie temporal de un parametro. Sin estacion devuelve todas."""
    df = tabla()
    if parametro not in df.columns:
        raise KeyError(parametro)
    cols = ["target_date", "nombre", parametro]
    sub = df[cols].dropna(subset=[parametro])
    if estacion:
        sub = sub[sub["nombre"] == estacion]
    sub = sub.sort_values("target_date")
    # Se recorren las columnas por nombre y no con itertuples: varios parametros
    # ("OD_mg/L", "P_TOT") no son identificadores validos de Python y itertuples
    # los renombraria a _1, _2 segun su posicion.
    return [
        dict(fecha=f.date().isoformat(), estacion=n, valor=float(v))
        for f, n, v in zip(sub["target_date"], sub["nombre"], sub[parametro])
    ]


def _estado(parametro: str, valor: float) -> str:
    """Semaforo NOM-001: cumple / vigilancia / excede.

    El cumplimiento es binario en el limite: si un maximo normativo se pasa,
    aunque sea por poco, el valor EXCEDE. La banda de vigilancia va del lado
    que cumple, para avisar de lo que anda cerca del limite sin haberlo
    rebasado. Ponerla al otro lado, como estaba, pintaba de ambar
    incumplimientos de hasta un 20 % y eso no se sostiene frente a la norma.
    """
    cfg = PARAMETROS.get(parametro)
    if not cfg:
        return "sin_norma"

    if cfg["sentido"] == "rango":
        lo, hi = cfg["rango"]
        if valor < lo or valor > hi:
            return "excede"
        # Dentro del rango, el 10% de su ancho pegado a cada orilla avisa.
        margen = (hi - lo) * 0.1
        return "vigilancia" if valor <= lo + margen or valor >= hi - margen else "cumple"

    lim = cfg["limite"]
    if lim is None:
        return "sin_norma"

    if cfg["sentido"] == "min":
        if valor < lim:
            return "excede"
        return "vigilancia" if valor <= lim * 1.2 else "cumple"

    if valor > lim:
        return "excede"
    return "vigilancia" if valor >= lim * 0.8 else "cumple"


def norma(fecha: str | None = None) -> dict:
    """Cumplimiento por estacion y parametro en una fecha de muestreo."""
    df = tabla()
    if fecha:
        sub = df[df["target_date"].dt.date.astype(str) == fecha]
    else:
        ultima = df["target_date"].max()
        sub = df[df["target_date"] == ultima]
        fecha = ultima.date().isoformat()
    filas = []
    # Por nombre de columna, no con itertuples: ver la nota en serie().
    for p in PARAMETROS:
        if p not in sub.columns:
            continue
        for est, v in zip(sub["nombre"], sub[p]):
            if pd.isna(v):
                continue
            filas.append(dict(estacion=est, parametro=p,
                              valor=float(v), estado=_estado(p, float(v))))
    return dict(fecha=fecha, filas=filas)


def resumen() -> dict:
    """Cifras duras que la primera pantalla necesita, sin inventar nada."""
    df = tabla()
    est = estaciones()
    return dict(
        estaciones=len(est),
        muestras=int(len(df)),
        parametros=len(PARAMETROS),
        desde=df["target_date"].min().date().isoformat(),
        hasta=df["target_date"].max().date().isoformat(),
        fechas=len(fechas()),
        km=round(est[-1]["km"]),
    )
