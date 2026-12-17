"""El Niño / La Niña frente a las mediciones de campo.

La app de Streamlit saca ENSO de NOAA OISST a través de Earth Engine, lo que
obliga a tener credenciales. Aquí se usa el **índice ONI** publicado por el
CPC de NOAA como texto plano: no pide credenciales, es la serie oficial con la
que se declaran los eventos, y permite algo que un mapa de temperatura del mar
no permite — cruzar cada fecha de muestreo con la fase en que se tomó.

El ONI es la media móvil de 3 meses de la anomalía de temperatura superficial
en la región Niño 3.4. Las fases son las de NOAA: El Niño con ONI ≥ +0.5,
La Niña con ONI ≤ −0.5, y neutral entre ambos.

Una advertencia que el propio módulo calcula y entrega: la campaña 2016–2019
tiene 6 fechas en El Niño, 11 en neutral y **solo 2 en La Niña**. Con dos
muestras no se contrasta nada, así que La Niña se describe pero no entra en
las pruebas, y la API lo dice para que la interfaz pueda decirlo también.
"""
from __future__ import annotations

import os
import statistics
import urllib.request

from . import data

FUENTE = "https://psl.noaa.gov/data/correlation/oni.data"
CACHE = os.path.join(os.path.dirname(__file__), "datos", "oni.data")
AUSENTE = -99.9
# Minimo de FECHAS, no de muestras, para que un grupo entre en las pruebas.
MINIMO_PARA_PRUEBA = 5

_serie: dict[tuple[int, int], float] | None = None
_origen: str = ""


def _parsear(txt: str) -> dict[tuple[int, int], float]:
    oni: dict[tuple[int, int], float] = {}
    for linea in txt.splitlines():
        partes = linea.split()
        # Las filas de datos son año + 12 valores. La cabecera trae dos años y
        # el pie es prosa, así que ambos se caen solos con esta condición.
        if len(partes) != 13 or not partes[0].isdigit():
            continue
        anio = int(partes[0])
        for mes, v in enumerate(partes[1:], start=1):
            try:
                val = float(v)
            except ValueError:
                continue
            if val > AUSENTE + 1:
                oni[(anio, mes)] = val
    return oni


def cargar(refrescar: bool = False) -> tuple[dict[tuple[int, int], float], str]:
    """La serie ONI, de la red si se puede y del respaldo si no.

    El respaldo va versionado en el repositorio a propósito: así el despliegue
    no depende de que NOAA responda, y si no responde la app sigue mostrando
    el análisis en vez de una sección vacía. De dónde salió cada vez se
    devuelve junto con los datos, porque no es lo mismo y hay que decirlo.
    """
    global _serie, _origen
    if _serie is not None and not refrescar:
        return _serie, _origen

    txt = None
    try:
        pedido = urllib.request.Request(
            FUENTE, headers={"User-Agent": "water-quality-research-app/1.0"})
        with urllib.request.urlopen(pedido, timeout=12) as r:
            txt = r.read().decode("utf-8", "replace")
        if _parsear(txt):
            os.makedirs(os.path.dirname(CACHE), exist_ok=True)
            with open(CACHE, "w", encoding="utf-8") as f:
                f.write(txt)
            _serie, _origen = _parsear(txt), "red"
            return _serie, _origen
    except Exception:
        pass                      # sin red o NOAA caído: se usa el respaldo

    if os.path.exists(CACHE):
        with open(CACHE, encoding="utf-8") as f:
            _serie, _origen = _parsear(f.read()), "respaldo"
            return _serie, _origen

    _serie, _origen = ({} if txt is None else _parsear(txt)), "vacio"
    return _serie, _origen


def fase(oni: float) -> str:
    if oni >= 0.5:
        return "nino"
    if oni <= -0.5:
        return "nina"
    return "neutral"


def analisis() -> dict:
    """Cruza cada fecha de muestreo con su ONI y compara entre fases."""
    oni, origen = cargar()
    df = data.tabla()

    fechas = sorted({str(f)[:10] for f in df["target_date"].astype(str)})
    por_fecha = []
    for f in fechas:
        anio, mes = int(f[:4]), int(f[5:7])
        v = oni.get((anio, mes))
        if v is None:
            continue
        por_fecha.append({"fecha": f, "oni": round(v, 2), "fase": fase(v)})

    cuenta: dict[str, int] = {"nino": 0, "neutral": 0, "nina": 0}
    for d in por_fecha:
        cuenta[d["fase"]] += 1

    fase_de = {d["fecha"]: d["fase"] for d in por_fecha}
    comparables = [f for f, n in cuenta.items() if n >= MINIMO_PARA_PRUEBA]

    columnas = [c for c in data.PARAMETROS if c in df.columns]
    parametros = []
    for col in columnas:
        # Dos niveles distintos y no intercambiables:
        #   muestras  -> cada medición (7 estaciones x fecha). Sirve para
        #                describir: media, mediana, dispersión.
        #   por fecha -> la media espacial de cada día de muestreo.
        # La prueba va sobre el nivel de fecha. Las 7 estaciones de un mismo
        # día no son observaciones independientes: están en el mismo río, el
        # mismo día, aguas abajo unas de otras. Contarlas como 42 contra 76
        # multiplica por siete el tamaño de muestra sin añadir información y
        # devuelve una p mucho menor de la que se puede defender.
        muestras: dict[str, list[float]] = {"nino": [], "neutral": [], "nina": []}
        dia: dict[str, dict[str, list[float]]] = {"nino": {}, "neutral": {}, "nina": {}}
        for f, v in zip(df["target_date"].astype(str), df[col]):
            clave = str(f)[:10]
            g = fase_de.get(clave)
            if g is None or v != v:               # sin fase o NaN
                continue
            muestras[g].append(float(v))
            dia[g].setdefault(clave, []).append(float(v))

        medias_dia = {g: [statistics.fmean(vs) for vs in d.values()]
                      for g, d in dia.items()}

        fila = {"parametro": col,
                "unidad": data.PARAMETROS[col].get("unidad", ""),
                "grupos": {g: {"n": len(vs),
                               "fechas": len(dia[g]),
                               "media": round(statistics.fmean(vs), 2) if vs else None,
                               "mediana": round(statistics.median(vs), 2) if vs else None}
                           for g, vs in muestras.items()}}

        if len(comparables) == 2:
            a, b = (medias_dia[g] for g in comparables)
            if len(a) >= MINIMO_PARA_PRUEBA and len(b) >= MINIMO_PARA_PRUEBA:
                try:
                    from scipy import stats
                    u, pv = stats.mannwhitneyu(a, b, alternative="two-sided")
                    fila["prueba"] = {"entre": comparables, "p": round(float(pv), 4),
                                      "nombre": "Mann-Whitney U",
                                      "nivel": "fecha",
                                      "n": [len(a), len(b)],
                                      "significativo": bool(pv < 0.05)}
                except Exception:
                    pass
        parametros.append(fila)

    # Correccion por comparaciones multiples (Benjamini-Hochberg).
    # Se prueban 14 parametros a 0.05: por puro azar cabe esperar casi un
    # falso positivo. Sin corregir, cualquier jurado lo pregunta. Se controla
    # la tasa de falsos descubrimientos, que para un trabajo exploratorio es
    # mas razonable que Bonferroni, mas conservador de la cuenta.
    con_p = [f for f in parametros if "prueba" in f]
    con_p.sort(key=lambda f: f["prueba"]["p"])
    m = len(con_p)
    menor = 1.0
    for i in range(m - 1, -1, -1):
        q = min(menor, con_p[i]["prueba"]["p"] * m / (i + 1))
        menor = q
        con_p[i]["prueba"]["q"] = round(q, 4)
        con_p[i]["prueba"]["significativo_fdr"] = bool(q < 0.05)

    return {
        "origen": origen,
        "fuente": "NOAA CPC · Oceanic Niño Index (ONI)",
        "umbral": {"nino": 0.5, "nina": -0.5},
        "minimo_prueba": MINIMO_PARA_PRUEBA,
        "comparables": comparables,
        "excluidas": [f for f, n in cuenta.items()
                      if 0 < n < MINIMO_PARA_PRUEBA],
        "cuenta": cuenta,
        "fechas": por_fecha,
        # La serie completa del periodo, para dibujar el contexto en el que
        # caen las fechas de muestreo y no solo los 19 puntos sueltos.
        "serie": [{"mes": f"{a}-{m:02d}", "oni": round(v, 2)}
                  for (a, m), v in sorted(oni.items())
                  if por_fecha and por_fecha[0]["fecha"][:4] <= str(a)
                  <= por_fecha[-1]["fecha"][:4]],
        "parametros": parametros,
    }
