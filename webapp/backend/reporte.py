"""Reporte PDF de la campaña de campo.

Reusa `pdf_report_module.py` de la raíz del repositorio en lugar de copiarlo:
de ahí salen los estilos, la paleta institucional, la cabecera con el logo y
la figura de serie con su prueba de Mann-Kendall. Ese módulo no importa
streamlit, así que se puede usar desde aquí sin arrastrar media app.

Lo que este reporte contiene es exactamente lo que se midió en campo. No hay
predicciones del modelo ni estimaciones de satélite, y la nota metodológica lo
dice en la última página, porque un PDF se imprime y se defiende suelto, sin
la pantalla al lado que lo explique.
"""
from __future__ import annotations

import io
import os
from datetime import datetime

from . import data, textos

RAIZ = data.RAIZ
_LOGOS = {k: os.path.join(RAIZ, v) for k, v in (
    ("uanl", "logo_uanl.png"), ("fic", "logo_fic.png"),
    ("geo", "logo_geomatica.png"))}


def _pdfmod():
    """El módulo de la raíz, cargado tarde y una sola vez.

    Tarde a propósito: arrastra matplotlib y reportlab, y el resto de la API
    no los necesita para responder. Importarlos al arrancar le sumaría un par
    de segundos a cada despliegue para nada.
    """
    import sys
    if RAIZ not in sys.path:
        sys.path.insert(0, RAIZ)
    import pdf_report_module as m
    return m


def _limite_texto(info: dict, T: dict) -> str:
    """Contra que se compara el parametro, tal como se compara.

    El pH no tiene tope sino un intervalo, y si la celda se pinta de verde hay
    que poder ver contra que. Decir "sin limite" de algo que si se califica
    deja al lector sin forma de comprobar el color.
    """
    rango = info.get("rango")
    if rango:
        return f"{rango[0]:g} – {rango[1]:g}"
    lim = info.get("limite")
    if lim is None:
        return T["rep_sin_limite_corto"]
    unidad = info.get("unidad", "")
    # Con palabra y no con "≥"/"≤": esos signos no estan en WinAnsiEncoding,
    # que es lo que usa Helvetica en PDF, y saldrian como cuadros negros.
    signo = T["rep_min"] if info.get("sentido") == "min" else T["rep_max"]
    return f"{signo} {lim:g} {unidad}".strip()


def _estado_color(m, estado: str):
    return {
        "cumple": m.colors.HexColor("#D1FAE5"),
        "vigilancia": m.colors.HexColor("#FEF3C7"),
        "excede": m.colors.HexColor("#FEE2E2"),
    }.get(estado, m.colors.HexColor("#F3F4F6"))


def _tinta_estado(m, estado: str):
    return {
        "cumple": m.colors.HexColor("#065F46"),
        "vigilancia": m.colors.HexColor("#92400E"),
        "excede": m.colors.HexColor("#991B1B"),
    }.get(estado, m.PDF_GREY)


# Lo que el cliente puede pedir. La portada y la nota metodologica no estan
# aqui: van siempre. Un PDF se imprime y circula suelto, sin la pantalla al
# lado, asi que tiene que decir siempre de donde salio y que no es.
SECCIONES = ("resumen", "estaciones", "norma", "series", "enso", "contexto")


def _tabla(m, filas, anchos=None):
    """Tabla con el estilo del reporte. Era el de estaciones, repetido."""
    t = m.Table(filas, colWidths=anchos, repeatRows=1, hAlign="LEFT")
    t.setStyle(m.TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), m.PDF_BLUE),
        ("TEXTCOLOR", (0, 0), (-1, 0), m.colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8.2),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [m.colors.white, m.PDF_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.4, m.colors.HexColor("#D0D8E0")),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def _cifra(v) -> str:
    return "—" if v is None else f"{v:,.2f}"


# El idioma manda tambien en la fecha: "17 dic 2026" y "Dec 17, 2026" son la
# misma fecha, y una cita con el mes en otro idioma canta.
_MESES = {
    "es": ["ene", "feb", "mar", "abr", "may", "jun",
           "jul", "ago", "sep", "oct", "nov", "dic"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
           "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
    "pt": ["jan", "fev", "mar", "abr", "mai", "jun",
           "jul", "ago", "set", "out", "nov", "dez"],
}


def _hoy_texto(lang: str) -> str:
    h = datetime.now()
    mes = _MESES.get(lang, _MESES["es"])[h.month - 1]
    return f"{h.day} {mes} {h.year}" if lang != "en" else f"{mes} {h.day}, {h.year}"


def campana(lang: str = "es", fecha: str | None = None,
            secciones: list[str] | None = None,
            bbox: list[float] | None = None) -> bytes:
    """Arma el reporte con las secciones pedidas y lo devuelve en bytes."""
    # None es "no me dijeron nada", y entonces va todo. Una lista vacia es
    # "no quiero nada", que es otra cosa y tiene que fallar: devolver el
    # reporte entero a quien lo desmarco todo seria ignorarle.
    sec = set(SECCIONES) if secciones is None else set(secciones)
    desconocidas = sec - set(SECCIONES)
    if desconocidas:
        raise ValueError(f"secciones desconocidas: {sorted(desconocidas)}")
    if not sec:
        raise ValueError("hay que pedir al menos una sección")
    m = _pdfmod()
    T = textos.paquete(lang)
    P = textos.params(lang)
    est = data.estaciones()
    res = data.resumen()
    norma = data.norma(fecha)
    styles = m.get_pdf_styles()

    buf = io.BytesIO()
    doc = m.SimpleDocTemplate(
        buf, pagesize=m.letter,
        leftMargin=2 * m.cm, rightMargin=2 * m.cm,
        topMargin=2.2 * m.cm, bottomMargin=2 * m.cm,
        title=f"{T['rep_titulo']} — {T['rep_sub']}",
        author=T["pie_inst"])

    def chrome(canvas, documento):
        m._draw_header_footer(canvas, documento,
                              titulo_corto=f"{T['rep_titulo']} · {T['rep_sub']}",
                              logo_geo_path=_LOGOS["geo"], lang=lang)

    H = []
    P_ = m.Paragraph
    S = m.Spacer

    # ── Portada ─────────────────────────────────────────────────────────────
    escudos = [c for c in (_LOGOS["uanl"], _LOGOS["fic"]) if os.path.exists(c)]
    if escudos:
        fila = [m.RLImage(c, width=2.1 * m.cm, height=2.1 * m.cm,
                          kind="proportional") for c in escudos]
        t = m.Table([fila], colWidths=[2.6 * m.cm] * len(fila))
        t.setStyle(m.TableStyle([("ALIGN", (0, 0), (-1, -1), "CENTER"),
                                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
        t.hAlign = "CENTER"
        H += [S(1, 1.4 * m.cm), t, S(1, 0.7 * m.cm)]

    H += [P_(T["rep_titulo"], styles["TituloPortada"]),
          P_(T["rep_sub"], styles["SubtituloPortada"]),
          S(1, 0.3 * m.cm),
          P_(f"{res['desde']} — {res['hasta']} · {res['km']} km",
             styles["MetaPortada"]),
          P_(T["pie_inst"], styles["MetaPortada"]),
          P_(f"{T['rep_generado']} {datetime.now():%Y-%m-%d}",
             styles["MetaPortada"]),
          S(1, 0.8 * m.cm),
          m.HRFlowable(width="60%", thickness=1, color=m.PDF_TEAL,
                       hAlign="CENTER"),
          S(1, 0.7 * m.cm)]

    # ── Resumen ─────────────────────────────────────────────────────────────
    if "resumen" in sec:
        H.append(P_(T["rep_resumen"], styles["SeccionTitulo"]))
        cifras = [(res["estaciones"], T["cifra_estaciones"]),
                  (res["muestras"], T["cifra_muestras"]),
                  (res["parametros"], T["cifra_parametros"]),
                  (res["fechas"], T["cifra_fechas"])]
        t = m.Table([[P_(f"<b>{v}</b>", styles["SubseccionTitulo"]) for v, _ in cifras],
                     [P_(e, styles["CuerpoTextoChico"]) for _, e in cifras]],
                    colWidths=[4.2 * m.cm] * 4)
        t.setStyle(m.TableStyle([
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("BOX", (0, 0), (-1, -1), 0.6, m.colors.HexColor("#D0D8E0")),
            ("INNERGRID", (0, 0), (-1, -1), 0.4, m.colors.HexColor("#E5EAF0")),
            ("TOPPADDING", (0, 0), (-1, -1), 7),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
        H += [t, S(1, 0.5 * m.cm)]

    # ── Estaciones ──────────────────────────────────────────────────────────
    if "estaciones" in sec:
        H.append(P_(T["rep_estaciones"], styles["SeccionTitulo"]))
        cab = [T["estacion"], T["rep_col_lat"], T["rep_col_lon"], T["rep_col_km"]]
        filas = [[f"{T['estacion']} {e['numero']}", f"{e['lat']:.5f}",
                  f"{e['lon']:.5f}", f"{e['km']:.1f}"] for e in est]
        t = m.Table([cab] + filas, colWidths=[4.6 * m.cm, 3.6 * m.cm,
                                              3.6 * m.cm, 3.6 * m.cm], repeatRows=1)
        t.setStyle(m.TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), m.PDF_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), m.colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.2),
            ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1),
             [m.colors.white, m.PDF_LIGHT]),
            ("GRID", (0, 0), (-1, -1), 0.4, m.colors.HexColor("#D0D8E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        H += [t, S(1, 0.3 * m.cm),
              P_(T["tramo_texto"], styles["CuerpoTextoChico"])]

    # ── Cumplimiento ────────────────────────────────────────────────────────
    if "norma" in sec:
        H.append(m.PageBreak())
        H.append(P_(T["rep_cumplimiento"], styles["SeccionTitulo"]))
        H.append(P_(f"{T['p_fecha']}: <b>{norma['fecha']}</b> · {T['norma_texto']}",
                    styles["CuerpoTexto"]))

        por_param: dict[str, dict] = {}
        for f in norma["filas"]:
            por_param.setdefault(f["parametro"], {})[f["estacion"]] = f

        cab = [T["rep_col_param"], T["rep_col_limite"]] + [str(e["numero"]) for e in est]
        cuerpo, estilos_celda = [cab], []
        for i, (clave, por_est) in enumerate(por_param.items(), start=1):
            info = data.PARAMETROS.get(clave, {})
            unidad = info.get("unidad", "")
            fila = [P_(P.get(clave, clave), styles["CuerpoTextoChico"]),
                    _limite_texto(info, T)]
            for e in est:
                d = por_est.get(e["id"])
                if d is None:
                    fila.append("—")
                    continue
                v = d["valor"]
                fila.append(f"{v:.0f}" if abs(v) >= 100 else f"{v:.2f}")
                estilos_celda += [
                    ("BACKGROUND", (2 + e["numero"] - 1, i),
                     (2 + e["numero"] - 1, i), _estado_color(m, d["estado"])),
                    ("TEXTCOLOR", (2 + e["numero"] - 1, i),
                     (2 + e["numero"] - 1, i), _tinta_estado(m, d["estado"]))]
            cuerpo.append(fila)

        t = m.Table(cuerpo, repeatRows=1,
                    colWidths=[4.0 * m.cm, 2.1 * m.cm] + [1.42 * m.cm] * len(est))
        t.setStyle(m.TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), m.PDF_BLUE),
            ("TEXTCOLOR", (0, 0), (-1, 0), m.colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.4),
            ("ALIGN", (1, 0), (-1, -1), "CENTER"),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("GRID", (0, 0), (-1, -1), 0.4, m.colors.HexColor("#D0D8E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 3.5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5)] + estilos_celda))
        H += [t, S(1, 0.3 * m.cm)]

        leyenda = [[P_(f"<b>{T[k]}</b>", styles["CuerpoTextoChico"])
                    for k in ("cumple", "vigilancia", "excede", "sin_norma")]]
        tl = m.Table(leyenda, colWidths=[4.0 * m.cm] * 4)
        tl.setStyle(m.TableStyle([
            ("BACKGROUND", (0, 0), (0, 0), _estado_color(m, "cumple")),
            ("BACKGROUND", (1, 0), (1, 0), _estado_color(m, "vigilancia")),
            ("BACKGROUND", (2, 0), (2, 0), _estado_color(m, "excede")),
            ("BACKGROUND", (3, 0), (3, 0), _estado_color(m, "sin_norma")),
            ("TEXTCOLOR", (0, 0), (0, 0), _tinta_estado(m, "cumple")),
            ("TEXTCOLOR", (1, 0), (1, 0), _tinta_estado(m, "vigilancia")),
            ("TEXTCOLOR", (2, 0), (2, 0), _tinta_estado(m, "excede")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER"),
            ("GRID", (0, 0), (-1, -1), 0.4, m.colors.HexColor("#D0D8E0")),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        H.append(tl)

    # ── Series ──────────────────────────────────────────────────────────────
    if "series" in sec:
        H.append(m.PageBreak())
        H.append(P_(T["rep_series"], styles["SeccionTitulo"]))
        # Solo los parametros que la norma acota, sea con un tope o con un rango:
        # son los que se pueden leer contra algo. Los demas quedan en la matriz de
        # arriba, con su valor pero sin calificar, que es todo lo que se puede
        # decir de ellos honestamente.
        con_limite = [k for k, v in data.PARAMETROS.items()
                      if v.get("limite") is not None or v.get("rango")]
        for clave in con_limite:
            puntos = data.serie(clave)
            if not puntos:
                continue
            por_fecha: dict[str, list[float]] = {}
            for p in puntos:
                por_fecha.setdefault(p["fecha"], []).append(p["valor"])
            fechas = sorted(por_fecha)
            medias = [sum(por_fecha[f]) / len(por_fecha[f]) for f in fechas]
            maximos = [max(por_fecha[f]) for f in fechas]
            info = data.PARAMETROS[clave]
            img = m._figura_serie_param(fechas, medias, maximos,
                                        P.get(clave, clave), info.get("unidad", ""),
                                        lang=lang)
            H.append(m.KeepTogether([
                m.RLImage(img, width=16.0 * m.cm, height=6.2 * m.cm),
                S(1, 0.25 * m.cm)]))

    # ── ENSO ────────────────────────────────────────────────────────────────
    if "enso" in sec:
        from . import enso as _enso
        a = _enso.analisis()
        H += [m.PageBreak(), P_(T["rep_enso_sec"], styles["SeccionTitulo"]),
              P_(T["enso_texto"], styles["CuerpoTexto"]), S(1, 0.3 * m.cm)]
        H.append(P_(" · ".join(
            f"{a['cuenta'][f]} {T['fase_' + f]}" for f in ("nino", "neutral", "nina")),
            styles["CuerpoTexto"]))
        corta = a["excluidas"][0] if a["excluidas"] else None
        if corta:
            H += [S(1, 0.2 * m.cm),
                  P_(T["enso_aviso_n"].replace("{n}", str(a["cuenta"][corta]))
                     .replace("La Niña", T["fase_" + corta]),
                     styles["CuerpoTextoChico"])]
        filas = [[T["rep_col_param"], T["fase_nino"], T["fase_neutral"],
                  T["fase_nina"], "p", "q"]]
        for f in sorted(a["parametros"],
                        key=lambda x: x.get("prueba", {}).get("q", 9)):
            g, pr = f["grupos"], f.get("prueba")
            filas.append([P.get(f["parametro"], f["parametro"]),
                          _cifra(g["nino"]["media"]),
                          _cifra(g["neutral"]["media"]),
                          _cifra(g["nina"]["media"]),
                          f"{pr['p']:.4f}" if pr else "—",
                          f"{pr['q']:.4f}" if pr else "—"])
        t = _tabla(m, filas, [5.2 * m.cm] + [2.0 * m.cm] * 5)
        H += [S(1, 0.4 * m.cm), t]

    # ── Contexto ────────────────────────────────────────────────────────────
    if "contexto" in sec:
        from . import gee as _gee
        H += [m.PageBreak(), P_(T["rep_contexto"], styles["SeccionTitulo"])]
        try:
            e = _gee.estadisticas(bbox)
        except Exception:
            e = None
        if not e:
            # Sin Earth Engine no hay cifras. Se dice, en vez de dejar la
            # seccion muda o, peor, inventar una tabla vacia.
            H.append(P_(T["rep_contexto_falta"], styles["CuerpoTexto"]))
        else:
            H.append(P_(f"{T['rep_area_calc']}: {e['area_km2']:,.2f} km²",
                        styles["CuerpoTexto"]))
            if e.get("jrc"):
                j = e["jrc"]
                # Solo las cifras que vinieron: el backend omite la que no
                # pudo medir, y rellenar el hueco con un 0 la daria por buena.
                trozos = []
                if j.get("ocurrencia_media") is not None:
                    trozos.append(f"{T['rep_occ_media']}: {j['ocurrencia_media']} %")
                if j.get("ocurrencia_max") is not None:
                    trozos.append(f"{T['rep_occ_max']}: {j['ocurrencia_max']} %")
                if j.get("estacionalidad") is not None:
                    trozos.append(f"{T['rep_estacionalidad']}: "
                                  f"{j['estacionalidad']} {T['meses_al_anio']}")
                if trozos:
                    H += [S(1, 0.3 * m.cm),
                          P_(T["rep_agua_hist"], styles["SubseccionTitulo"]),
                          P_(" · ".join(trozos), styles["CuerpoTexto"])]
            if e.get("lulc"):
                wc = textos.worldcover(lang)
                filas = [[T["rep_clase"], T["rep_superficie"]]]
                filas += [[wc.get(str(k), str(k)), f"{v:.1f} %"]
                          for k, v in e["lulc"]]
                t = _tabla(m, filas, [8 * m.cm, 3 * m.cm])
                H += [S(1, 0.3 * m.cm),
                      P_(T["rep_lulc"], styles["SubseccionTitulo"]),
                      S(1, 0.2 * m.cm), t]

    # ── Nota ────────────────────────────────────────────────────────────────
    H += [m.PageBreak(),
          P_(T["rep_nota"], styles["SeccionTitulo"]),
          P_(T["rep_nota_base"], styles["CuerpoTexto"])]
    # Cada pieza entra solo si su seccion esta: una nota que explica algo que
    # el lector no tiene delante sobra, y una que calla algo que si tiene
    # delante engana.
    for clave, pieza in (("norma", "rep_nota_norma"), ("series", "rep_nota_series"),
                         ("enso", "rep_nota_enso"), ("contexto", "rep_nota_contexto")):
        if clave in sec:
            H += [S(1, 0.25 * m.cm), P_(T[pieza], styles["CuerpoTexto"])]
    # ── Como citar ──────────────────────────────────────────────────────────
    # Va siempre, como la portada y la nota: un PDF circula suelto y quien lo
    # reciba tiene que poder citarlo sin volver a la pagina a buscar como.
    H += [S(1, 0.5 * m.cm),
          P_(T["rep_citar"], styles["SubseccionTitulo"]),
          P_(T["rep_cita_obra"], styles["CuerpoTexto"]),
          S(1, 0.2 * m.cm),
          P_(f"{T['rep_consultado']} {_hoy_texto(lang)}.",
             styles["CuerpoTextoChico"])]
    H += [
          S(1, 0.4 * m.cm),
          P_(T["pie_fuentes"], styles["CuerpoTextoChico"])]

    doc.build(H, onFirstPage=chrome, onLaterPages=chrome)
    return buf.getvalue()
