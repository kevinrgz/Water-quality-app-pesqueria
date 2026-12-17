import streamlit as st
import streamlit.components.v1 as components
import tempfile, os, zipfile, warnings, json, inspect
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from scipy.interpolate import RBFInterpolator, griddata
from scipy import stats
import geopandas as gpd
from shapely.geometry import Point
import io, base64
from datetime import date, timedelta
import folium
from streamlit_folium import st_folium
import ee
import imageio.v2 as imageio
from datetime import date as date_cls
warnings.filterwarnings("ignore")
import importlib, sys

# Streamlit Cloud re-ejecuta app.py tras un git pull pero puede conservar la versión vieja de estos módulos
_LOCAL_MODULES = ("i18n", "pdf_report_module")
_recargar = False
for _nombre in _LOCAL_MODULES:
    _mod = sys.modules.get(_nombre)
    if _mod is not None and (_recargar or getattr(_mod, "_src_mtime", None) != os.path.getmtime(_mod.__file__)):
        importlib.reload(_mod)
        _recargar = True
from i18n import (t, IDIOMAS, get_param_label, get_param_desc, get_indice_nombre, get_indice_desc,
                  mes_nombre, mes_abrev, fecha_corta)
from pdf_report_module import (generar_pdf_fecha_unica, generar_pdf_serie_temporal,
                               generar_pdf_reporte_espectral)
for _nombre in _LOCAL_MODULES:
    sys.modules[_nombre]._src_mtime = os.path.getmtime(sys.modules[_nombre].__file__)

# ── Assets ────────────────────────────────────────────────────────────────────
def _b64(fn):
    p = os.path.join(os.path.dirname(__file__), fn)
    return base64.b64encode(open(p,"rb").read()).decode() if os.path.exists(p) else ""

GEO_B64   = _b64("logo_geomatica.png")
UANL_B64  = _b64("logo_uanl.png")
FIC_B64   = _b64("logo_fic.png")
PHOTO_B64 = _b64("photo_researcher.png")

# ── Constantes ────────────────────────────────────────────────────────────────
PARAMS = {
    "P_TOT": dict(label="Fósforo Total", unidad="mg/L", vmin=0, vmax=6, oob=0.684,
        icon="P", pal=["#f7fcf5","#c7e9c0","#74c476","#238b45","#005a32"], color="#74c476",
        desc="Nutriente clave en eutrofización. Indica descargas de aguas residuales, "
             "efluentes industriales y escorrentía agrícola. Ref. NOM-001: 5 mg/L."),
    "N_NH3": dict(label="N-Amoniaco", unidad="mg/L", vmin=0, vmax=25, oob=0.645,
        icon="NH", pal=["#f7fcf5","#c7e9c0","#74c476","#238b45","#005a32"], color="#238b45",
        desc="Forma reducida del nitrógeno. Indicador directo de contaminación orgánica "
             "reciente. Tóxico para fauna acuática. Ref. NOM-001: 25 mg/L."),
    "N_TOT": dict(label="N-Total", unidad="mg/L", vmin=0, vmax=35, oob=0.615,
        icon="NT", pal=["#f7fcf5","#c7e9c0","#74c476","#238b45","#005a32"], color="#2E8B8B",
        desc="Suma de todas las formas de nitrógeno disuelto. Indicador integral de "
             "carga nitrogenada y riesgo de eutrofización del ecosistema acuático."),
    "N_TOTK": dict(label="N-Total Kjeldahl", unidad="mg/L", vmin=0, vmax=35, oob=0.662,
        icon="NK", pal=["#f7fcf5","#c7e9c0","#74c476","#238b45","#005a32"], color="#1A4F7A",
        desc="Nitrógeno orgánico + amoniaco por método Kjeldahl. Estándar internacional "
             "para evaluar carga orgánica y potencial de demanda bioquímica de oxígeno."),
}

NOM_LIMITS = {
    "P_TOT":  {"lim": 5.0,  "ref": "NOM-001 Tabla 3"},
    "N_NH3":  {"lim": 25.0, "ref": "NOM-001 Tabla 3"},
    "N_TOT":  {"lim": 40.0, "ref": "Referencia"},
    "N_TOTK": {"lim": 40.0, "ref": "Referencia"},
}

COORDS = {
    "Punto_1": (-100.34495, 25.81193), "Punto_2": (-100.29269, 25.80148),
    "Punto_3": (-100.28059, 25.80205), "Punto_4": (-100.21237, 25.83095),
    "Punto_5": (-100.20026, 25.82832), "Punto_6": (-100.04244, 25.78160),
    "Punto_7": (-100.02404, 25.77480),
}

def zona_es_pesqueria(bbox, margen_factor=0.5):
    """
    Determina si un bbox (lon_min, lat_min, lon_max, lat_max) corresponde
    al área del Río Pesquería, verificando si al menos 3 de los 7 puntos
    de muestreo caen dentro (o cerca, con margen) del área subida.

    Esto permite habilitar los mapas de calidad de agua (que dependen del
    modelo RF entrenado solo con estos 7 puntos) únicamente cuando el
    usuario sube un wmask que realmente corresponde a esta zona — para
    cualquier otra área del mundo, solo se ofrecen RGB/índices/GIF/TIFF,
    que no dependen del modelo y sí funcionan en cualquier lugar.
    """
    lon_min, lat_min, lon_max, lat_max = bbox
    margen = max(lon_max - lon_min, lat_max - lat_min) * margen_factor
    n_dentro = 0
    for lon, lat in COORDS.values():
        if (lon_min - margen <= lon <= lon_max + margen and
            lat_min - margen <= lat <= lat_max + margen):
            n_dentro += 1
    return n_dentro >= 3

FECHAS_CAMPO = [
    "2/25/2016","4/12/2016","5/17/2016","6/23/2016","7/26/2016","9/4/2016",
    "2/22/2017","4/4/2017","5/16/2017","6/27/2017","8/8/2017","9/18/2017",
    "2/8/2018","3/13/2018","4/26/2018","6/8/2018","10/8/2018","11/12/2018",
    "1/14/2019"
]

# CARTO empezo a exigir clave y sus teselas salen marcadas "KEY REQUIRED";
# Esri Dark Gray Canvas es gratuito y del mismo proveedor que los otros mapas base.
TILES_OSCURO = ("https://server.arcgisonline.com/ArcGIS/rest/services/"
                "Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}")
ATTR_OSCURO  = "Esri — Dark Gray Canvas"

def make_cmap(pal):
    return LinearSegmentedColormap.from_list("wq", pal, N=256)



# ── Page config ───────────────────────────────────────────────────────────────
# ── Estado del idioma (debe inicializarse antes de cualquier texto) ──────────
if "lang" not in st.session_state:
    st.session_state["lang"] = "es"
LANG = st.session_state["lang"]
st.set_page_config(page_title=f"Water Quality RF — {t('rio_pesqueria', LANG)}", page_icon="💧", layout="wide")


def _nav_secciones(*items):
    """Barra fija con enlaces a las secciones visibles de la pagina."""
    enlaces = "".join(f'<a href="#{sid}">{t(clave, LANG)}</a>' for sid, clave in items)
    return (f'<nav class="sec-nav"><span class="sec-nav-label">{t("nav_label", LANG)}</span>'
            f'{enlaces}</nav>')


def _punto_lbl(nombre):
    return nombre.replace("Punto_", f"{t('hist_col_punto', LANG)} ")


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Serif:ital,wght@0,400;0,500;0,600;1,400&family=Inter:wght@400;500;600;700;800;900&family=JetBrains+Mono:wght@400;500;700&display=swap');

/* ══ TOKENS ══════════════════════════════════════════════════════════════ */
:root{
  --bg:#02060E;
  --t1:rgba(255,255,255,1); --t2:rgba(255,255,255,.7);
  --t3:rgba(255,255,255,.5); --t4:rgba(255,255,255,.35);
  --blue:#0EA5E9; --cyan:#22D3EE; --teal:#14B8A6;
  --ok:#10B981; --warn:#F59E0B; --err:#EF4444;
  --r:6px; --rl:10px;
  --f-sans:'Inter',system-ui,-apple-system,sans-serif;
  --f-serif:'IBM Plex Serif',Georgia,'Times New Roman',serif;
  --f-mono:'JetBrains Mono',ui-monospace,monospace;
  --border:rgba(255,255,255,.07);
  --border-accent:rgba(34,211,238,.18);
}

/* ── BASE ──────────────────────────────────────────────────────────────── */
html,body,.stApp,*:not(code):not(pre):not(.material-symbols-rounded):not(.material-symbols-outlined):not(.material-icons):not([data-testid="stIconMaterial"]){font-family:var(--f-sans)!important}
.material-symbols-rounded,.material-symbols-outlined,.material-icons,[data-testid="stIconMaterial"]{font-family:'Material Symbols Rounded','Material Symbols Outlined','Material Icons'!important}
code,pre,.stCode{font-family:var(--f-mono)!important}
body,.stApp{background:var(--bg)!important}

/* ── ANIMATED SATELLITE BACKGROUND ──────────────────────────────────────── */
.aurora-bg{
  position:fixed;inset:0;z-index:-1;pointer-events:none;
  background:radial-gradient(ellipse 100% 80% at 50% 0%,#040C20 0%,#02060E 60%);
  overflow:hidden;
}
/* aurora color blobs */
.aurora-bg::before{
  content:'';position:absolute;inset:-35%;
  background:
    radial-gradient(ellipse 70% 55% at 18% 48%,rgba(14,165,233,.15) 0%,transparent 60%),
    radial-gradient(ellipse 60% 65% at 83% 18%,rgba(34,211,238,.1) 0%,transparent 55%),
    radial-gradient(ellipse 55% 50% at 52% 88%,rgba(20,184,166,.09) 0%,transparent 55%),
    radial-gradient(ellipse 35% 35% at 68% 60%,rgba(56,189,248,.07) 0%,transparent 50%);
  animation:auroraShift 24s ease-in-out infinite alternate;
}
/* coordinate grid + scan lines */
.aurora-bg::after{
  content:'';position:absolute;inset:0;
  background-image:
    linear-gradient(rgba(34,211,238,.038) 1px,transparent 1px),
    linear-gradient(90deg,rgba(34,211,238,.038) 1px,transparent 1px),
    repeating-linear-gradient(0deg,transparent,transparent 3px,rgba(14,165,233,.012) 3px,rgba(14,165,233,.012) 4px);
  background-size:55px 55px,55px 55px,100% 4px;
}

/* ── STARFIELD ───────────────────────────────────────────────────────────── */
.stars-layer{
  position:fixed;inset:0;z-index:-1;pointer-events:none;overflow:hidden;
}
.stars-layer::before{
  content:'';position:absolute;inset:0;
  background-image:
    radial-gradient(1px 1px at 8% 12%,rgba(255,255,255,.7) 0%,transparent 100%),
    radial-gradient(1px 1px at 23% 5%, rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 37% 19%,rgba(255,255,255,.8) 0%,transparent 100%),
    radial-gradient(1px 1px at 52% 8%, rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1px 1px at 68% 15%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 81% 3%, rgba(255,255,255,.7) 0%,transparent 100%),
    radial-gradient(1px 1px at 93% 22%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 14% 31%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(2px 2px at 29% 42%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 44% 35%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1px 1px at 57% 28%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 74% 38%,rgba(255,255,255,.7) 0%,transparent 100%),
    radial-gradient(1px 1px at 88% 44%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1px 1px at 6%  55%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(2px 2px at 19% 62%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 33% 58%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1px 1px at 48% 71%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 62% 65%,rgba(255,255,255,.7) 0%,transparent 100%),
    radial-gradient(1px 1px at 77% 52%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 91% 68%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1px 1px at 11% 78%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(2px 2px at 26% 85%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 41% 91%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 56% 82%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 71% 88%,rgba(255,255,255,.7) 0%,transparent 100%),
    radial-gradient(1px 1px at 85% 76%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 97% 83%,rgba(255,255,255,.4) 0%,transparent 100%),
    /* cyan-tinted stars */
    radial-gradient(1.5px 1.5px at 16% 46%,rgba(34,211,238,.5) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 63% 14%,rgba(14,165,233,.4) 0%,transparent 100%),
    radial-gradient(2px 2px at 83% 59%,rgba(34,211,238,.35) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 40% 77%,rgba(20,184,166,.4) 0%,transparent 100%);
  animation:starsTwinkle 8s ease-in-out infinite alternate;
}
.stars-layer::after{
  content:'';position:absolute;inset:0;
  background-image:
    radial-gradient(1px 1px at 3%  17%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 18% 24%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 35% 9%, rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1px 1px at 49% 41%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 64% 33%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1px 1px at 79% 21%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1px 1px at 96% 14%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 7%  67%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 22% 73%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1px 1px at 39% 59%,rgba(255,255,255,.6) 0%,transparent 100%),
    radial-gradient(1px 1px at 54% 94%,rgba(255,255,255,.3) 0%,transparent 100%),
    radial-gradient(1px 1px at 69% 79%,rgba(255,255,255,.5) 0%,transparent 100%),
    radial-gradient(1.5px 1.5px at 84% 86%,rgba(255,255,255,.4) 0%,transparent 100%),
    radial-gradient(1px 1px at 98% 95%,rgba(255,255,255,.6) 0%,transparent 100%);
  animation:starsTwinkle 12s ease-in-out infinite alternate-reverse;
}
@keyframes starsTwinkle{
  0%{opacity:.6} 50%{opacity:1} 100%{opacity:.7}
}

/* ── SATELLITE ────────────────────────────────────────────────────────────── */
.satellite{
  position:fixed;z-index:9999;pointer-events:none;
  width:58px;height:58px;
  animation:satellitePass 35s linear infinite;
  opacity:.75;
}
.satellite svg{width:100%;height:100%;filter:drop-shadow(0 0 8px rgba(34,211,238,.9)) drop-shadow(0 0 2px #fff);}
/* trail */
.satellite::after{
  content:'';position:absolute;top:50%;right:100%;
  width:40px;height:1px;margin-top:-.5px;
  background:linear-gradient(to left,rgba(34,211,238,.5),transparent);
}
@keyframes satellitePass{
  0%   {top:-5%;  left:-5%;  transform:rotate(35deg)}
  48%  {top:108%; left:108%; transform:rotate(35deg)}
  49%  {top:108%; left:108%; transform:rotate(215deg);opacity:0}
  50%  {top:-5%;  left:108%; transform:rotate(215deg);opacity:0}
  51%  {top:-5%;  left:108%; transform:rotate(215deg);opacity:.75}
  98%  {top:108%; left:-5%;  transform:rotate(215deg)}
  99%  {top:108%; left:-5%;  transform:rotate(35deg);opacity:0}
  100% {top:-5%;  left:-5%;  transform:rotate(35deg);opacity:0}
}

/* ── ANIMATIONS ──────────────────────────────────────────────────────────── */
@keyframes auroraShift{
  0%{transform:scale(1) translate(0,0);opacity:.8}
  25%{transform:scale(1.05) translate(2%,-2%)}
  50%{transform:scale(.97) translate(-2%,2%);opacity:1}
  75%{transform:scale(1.07) translate(1%,2%)}
  100%{transform:scale(1.01) translate(-1%,-1%);opacity:.82}
}
@keyframes scanSweep{
  0%{top:-2px;opacity:0} 5%{opacity:1} 92%{opacity:1} 100%{top:100%;opacity:0}
}
@keyframes bodyScan{
  0%{top:0;opacity:0} 3%{opacity:.8} 96%{opacity:.8} 100%{top:100vh;opacity:0}
}
@keyframes blink{
  0%,100%{opacity:1;box-shadow:0 0 8px var(--ok),0 0 16px rgba(16,185,129,.3)}
  50%{opacity:.2;box-shadow:none}
}
@keyframes fadeUp{
  from{opacity:0;transform:translateY(14px)}
  to{opacity:1;transform:translateY(0)}
}
@keyframes floatOrb{
  0%,100%{transform:translate(0,0) scale(1)}
  33%{transform:translate(20px,-16px) scale(1.05)}
  66%{transform:translate(-14px,12px) scale(.96)}
}
@keyframes glassShimmer{
  0%{background-position:-200% center}
  100%{background-position:200% center}
}
@keyframes pulseRing{
  0%{transform:scale(.95);opacity:1}
  100%{transform:scale(1.35);opacity:0}
}

/* ── LIQUID GLASS (light) ────────────────────────────────────────────────── */
.lqg{
  position:relative;overflow:hidden;
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
}
.lqg::before{content:none}

/* ── LIQUID GLASS (strong) ───────────────────────────────────────────────── */
.lqg-s{
  position:relative;overflow:hidden;
  background:rgba(255,255,255,.016);
  border:1px solid var(--border);
}
.lqg-s::before{content:none}

/* ── SIDEBAR ──────────────────────────────────────────────────────────────── */
section[data-testid="stSidebar"]{
  background:rgba(2,6,14,.98)!important;
  border-right:1px solid rgba(255,255,255,.05)!important;
}

/* ── STREAMLIT NATIVE OVERRIDES ──────────────────────────────────────────── */
.stSelectbox [data-baseweb="select"]>div,.stMultiSelect [data-baseweb="select"]>div{
  background:rgba(255,255,255,.018)!important;
  border:none!important;border-radius:var(--r)!important;
  backdrop-filter:blur(8px)!important;
  box-shadow:inset 0 1px 1px rgba(255,255,255,.08)!important;
}
.stTextInput>div>div>input,.stDateInput>div>div>input{
  background:rgba(255,255,255,.015)!important;
  border:1px solid rgba(255,255,255,.1)!important;
  color:rgba(255,255,255,.9)!important;border-radius:var(--r)!important;
  backdrop-filter:blur(8px)!important;
}
[data-testid="stFileUploader"]>div{
  background:rgba(255,255,255,.012)!important;
  border:1px dashed rgba(255,255,255,.14)!important;
  border-radius:var(--r)!important;backdrop-filter:blur(8px)!important;
}
.stSlider [role="slider"]{background:rgba(255,255,255,.9)!important}
[data-testid="stSliderTrackFill"]{background:rgba(255,255,255,.5)!important}
.stSlider [data-baseweb="slider"] [role="slider"]{background:rgba(255,255,255,.9)!important}
.stSlider [data-baseweb="slider"] div[data-testid="stSliderTrackFill"]{background:rgba(255,255,255,.4)!important}

/* Buttons — scientific instrument style */
.stButton>button,.stDownloadButton>button{
  background:rgba(255,255,255,.06)!important;
  border:1px solid rgba(255,255,255,.1)!important;color:rgba(255,255,255,.9)!important;
  font-weight:500!important;font-size:.8rem!important;letter-spacing:.04em!important;
  border-radius:4px!important;padding:.45rem 1.2rem!important;
  transition:all .2s ease!important;
  font-family:var(--f-mono)!important;
  text-transform:uppercase!important;
}
.stButton>button:hover,.stDownloadButton>button:hover{
  background:rgba(34,211,238,.08)!important;
  border-color:rgba(34,211,238,.3)!important;
  color:#22D3EE!important;
  transform:none!important;
}
.stButton>button[kind="primary"],.stButton>button[data-testid="baseButton-primary"]{
  background:rgba(14,165,233,.12)!important;
  border:1px solid rgba(14,165,233,.3)!important;
  color:rgba(14,165,233,.95)!important;
}
.stButton>button[kind="primary"]:hover{
  background:rgba(14,165,233,.2)!important;
  border-color:rgba(14,165,233,.5)!important;
}
.stButton>button:disabled{
  background:rgba(255,255,255,.02)!important;color:rgba(255,255,255,.2)!important;
  border-color:rgba(255,255,255,.04)!important;
}

/* ── HEADER HERO ──────────────────────────────────────────────────────────── */
.hdr{
  display:flex;align-items:stretch;gap:12px;
  margin-bottom:1.5rem;
  padding:8px 8px 8px 0;
  position:relative;overflow:hidden;
  animation:fadeUp .55s ease forwards;
  min-height:280px;
}
/* full-bg coordinate grid for whole header area */
.hdr::before{
  content:'';position:absolute;inset:0;pointer-events:none;
  background-image:
    linear-gradient(rgba(34,211,238,.04) 1px,transparent 1px),
    linear-gradient(90deg,rgba(34,211,238,.04) 1px,transparent 1px);
  background-size:50px 50px;
}

/* LEFT PANEL */
.hdr-left{
  flex:0 0 58%;
  padding:1.6rem 1.8rem 1.4rem;
  display:flex;flex-direction:column;gap:0;
  border-radius:0 0 24px 24px;
  position:relative;z-index:1;
}
.hdr-left.lqg-s::before{border-radius:0 0 24px 24px}

/* floating orbs — only inside header */
.hdr-orb{position:absolute;border-radius:50%;pointer-events:none;filter:blur(48px)}
.hdr-orb-1{
  width:280px;height:280px;
  background:radial-gradient(circle,rgba(14,165,233,.2) 0%,transparent 70%);
  top:-100px;right:-30px;
  animation:floatOrb 12s ease-in-out infinite;
}
.hdr-orb-2{
  width:200px;height:200px;
  background:radial-gradient(circle,rgba(34,211,238,.14) 0%,transparent 70%);
  bottom:-60px;left:20%;
  animation:floatOrb 8s ease-in-out infinite reverse;
}
.hdr-orb-3{
  width:150px;height:150px;
  background:radial-gradient(circle,rgba(20,184,166,.11) 0%,transparent 70%);
  top:20px;left:5%;
  animation:floatOrb 15s ease-in-out infinite;
}
/* one-shot scan sweep */
.hdr-left::after{
  content:'';position:absolute;left:0;right:0;height:1.5px;top:0;pointer-events:none;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.9) 40%,#fff 50%,rgba(34,211,238,.9) 60%,transparent);
  animation:scanSweep 2.4s ease-out .4s forwards;
  opacity:0;border-radius:0 0 0 0;
}

/* NAV ROW */
.hdr-logos{
  display:flex;align-items:center;gap:14px;margin-bottom:1.2rem;flex-wrap:wrap;
  position:relative;z-index:2;
}
.hdr-logo-img{height:46px;object-fit:contain;filter:drop-shadow(0 2px 6px rgba(0,0,0,.5))}
.hdr-sep{width:1px;height:38px;background:rgba(255,255,255,.12);flex-shrink:0}

/* LIVE badge in nav */
.hdr-live{
  display:inline-flex;align-items:center;gap:5px;margin-left:auto;
  background:rgba(255,255,255,.04);
  border:1px solid rgba(255,255,255,.08);
  border-radius:4px;padding:3px 12px;
  font-family:var(--f-mono)!important;font-size:.58rem;
  color:rgba(255,255,255,.6);letter-spacing:.14em;
  position:relative;
}
.hdr-live::before{content:none}
.hdr-live-dot{
  width:6px;height:6px;background:var(--ok);border-radius:50%;
  animation:blink 2.2s ease infinite;flex-shrink:0;
}

/* HERO BODY */
.hdr-body{position:relative;z-index:2;flex:1;display:flex;flex-direction:column;justify-content:center}
.hdr-eyebrow{
  font-family:var(--f-mono)!important;font-size:.58rem;font-weight:700;
  letter-spacing:.18em;text-transform:uppercase;
  color:rgba(34,211,238,.65);margin-bottom:.7rem;
}

/* gradient title */
.app-title{
  font-size:2.4rem;font-weight:800;margin:0;letter-spacing:-.5px;line-height:1.1;
  font-family:var(--f-sans)!important;display:inline;
  background:linear-gradient(135deg,#fff 0%,rgba(255,255,255,.85) 40%,rgba(34,211,238,.9) 100%);
  -webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;
}

.app-sub{
  font-size:.8rem;color:rgba(255,255,255,.55);margin:.55rem 0 0;
  font-family:var(--f-mono)!important;letter-spacing:.02em;
}

/* TECH TAGS — scientific style, not pills */
.hdr-pills{display:flex;flex-wrap:wrap;gap:6px;margin-top:1rem;position:relative;z-index:2}
.hdr-pill{
  font-family:var(--f-mono)!important;font-size:.6rem;
  color:rgba(255,255,255,.6);
  background:rgba(255,255,255,.04);
  border:1px solid rgba(255,255,255,.08);
  border-radius:3px;padding:3px 10px;
  transition:border-color .2s,color .2s;cursor:default;
  letter-spacing:.05em;
}
.hdr-pill::before{content:none}
.hdr-pill:hover{border-color:rgba(34,211,238,.25);color:rgba(34,211,238,.8)}

/* META TAGS ROW */
.hdr-meta{display:flex;flex-wrap:wrap;gap:6px;margin-top:.9rem;position:relative;z-index:2}
.hdr-tag{
  font-family:var(--f-mono)!important;font-size:.6rem;
  background:rgba(255,255,255,.04);
  color:rgba(255,255,255,.5);border-radius:5px;padding:3px 9px;letter-spacing:.05em;
  transition:background .2s;
}
.hdr-tag:hover{background:rgba(255,255,255,.09);color:rgba(255,255,255,.75)}
.hdr-tag b{color:rgba(34,211,238,.5);font-weight:500;margin-right:4px}

/* RIGHT PANEL */
.hdr-right{
  flex:0 0 42%;
  display:flex;flex-direction:column;gap:10px;
  padding:8px 0 8px 0;
  position:relative;z-index:1;
}
@media(max-width:768px){.hdr-right{display:none}}

/* feature cards grid */
.hdr-feat-grid{display:flex;gap:10px;flex:0 0 auto}
.hdr-feat-card{
  flex:1;
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:10px;padding:1rem;
  display:flex;flex-direction:column;gap:8px;
  transition:border-color .2s,background .2s;cursor:default;
  position:relative;overflow:hidden;
}
.hdr-feat-card::before{content:none}
.hdr-feat-card:hover{background:rgba(255,255,255,.02);border-color:rgba(255,255,255,.12)}
.hdr-feat-icon{
  width:32px;height:32px;border-radius:5px;
  background:rgba(255,255,255,.05);
  border:1px solid rgba(255,255,255,.07);
  display:flex;align-items:center;justify-content:center;
  color:rgba(255,255,255,.6);
}
.hdr-feat-t{font-size:.78rem;font-weight:600;color:rgba(255,255,255,.85)}
.hdr-feat-s{font-family:var(--f-mono)!important;font-size:.58rem;color:rgba(255,255,255,.45);margin-top:2px}

/* bottom feature card (wide) */
.hdr-feat-bottom{
  flex:1;
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:10px;padding:1rem 1.2rem;
  display:flex;gap:14px;align-items:center;
  transition:border-color .2s,background .2s;
  position:relative;overflow:hidden;
}
.hdr-feat-bottom::before{content:none}
.hdr-feat-thumb{
  width:56px;height:56px;border-radius:14px;
  background:linear-gradient(135deg,rgba(14,165,233,.3),rgba(34,211,238,.2));
  display:flex;align-items:center;justify-content:center;flex-shrink:0;
  color:rgba(255,255,255,.8);font-size:1.4rem;
}
.hdr-feat-bt{font-size:.82rem;font-weight:600;color:rgba(255,255,255,.9);margin-bottom:3px}
.hdr-feat-bs{font-family:var(--f-mono)!important;font-size:.6rem;color:rgba(255,255,255,.45);line-height:1.6}
.hdr-feat-plus{
  margin-left:auto;width:32px;height:32px;border-radius:50%;
  background:rgba(255,255,255,.07);
  display:flex;align-items:center;justify-content:center;
  color:rgba(255,255,255,.6);font-size:1.1rem;flex-shrink:0;
  transition:all .2s;box-shadow:inset 0 1px rgba(255,255,255,.12);
}
.hdr-feat-plus:hover{background:rgba(255,255,255,.15);color:#fff}

/* ── LABELS ──────────────────────────────────────────────────────────────── */
.slabel{
  display:flex;align-items:center;gap:8px;
  font-family:var(--f-mono)!important;font-size:.58rem;
  color:rgba(255,255,255,.35);text-transform:uppercase;letter-spacing:.16em;font-weight:600;
  margin-bottom:.4rem;
}
.slabel::after{content:'';flex:1;height:1px;background:rgba(255,255,255,.06)}
.sec-t{
  display:flex;align-items:center;gap:12px;
  font-family:var(--f-mono)!important;font-size:.6rem;
  color:rgba(34,211,238,.5);text-transform:uppercase;letter-spacing:.18em;font-weight:700;
  margin:1.6rem 0 .8rem;padding-bottom:.5rem;
  border-bottom:1px solid rgba(255,255,255,.05);
}
.sec-t::before{
  content:'';display:inline-block;width:3px;height:12px;
  background:var(--cyan);border-radius:2px;flex-shrink:0;opacity:.7;
}
.sec-t::after{content:none}

/* ── METRIC CARDS ────────────────────────────────────────────────────────── */
.metric-row{display:flex;gap:10px;margin:1rem 0;flex-wrap:wrap}
.metric-card{
  flex:1;min-width:140px;
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:var(--rl);padding:1.1rem 1.2rem;text-align:center;
  transition:border-color .2s,background .2s;position:relative;overflow:hidden;
}
.metric-card::before{content:none}
.metric-card:hover{background:rgba(255,255,255,.02);border-color:rgba(255,255,255,.12)}
.metric-value{font-family:var(--f-mono)!important;font-size:2rem;font-weight:700;color:rgba(255,255,255,.92);line-height:1.1}
.metric-label{font-family:var(--f-mono)!important;font-size:.57rem;color:rgba(255,255,255,.38);text-transform:uppercase;letter-spacing:.12em;margin-top:5px}
.badge-ok{
  display:inline-block;margin-top:8px;background:rgba(16,185,129,.06);
  color:rgba(16,185,129,.85);padding:2px 10px;border-radius:3px;
  font-size:.58rem;font-weight:600;font-family:var(--f-mono)!important;
  border:1px solid rgba(16,185,129,.15);letter-spacing:.06em;
}

/* ── MAP PANELS ──────────────────────────────────────────────────────────── */
.map-panel{
  background:rgba(255,255,255,.015);
  border:1px solid var(--border);
  border-radius:var(--rl);padding:.9rem 1.1rem;margin-bottom:1rem;
  position:relative;overflow:hidden;
}
.map-panel::before{content:none}
.map-panel::after{
  content:'';position:absolute;top:0;left:0;right:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.15) 40%,transparent);
  pointer-events:none;
}
.map-title{
  font-family:var(--f-mono)!important;font-size:.58rem;font-weight:700;
  color:rgba(34,211,238,.6);letter-spacing:.18em;text-transform:uppercase;
  margin-bottom:.6rem;display:flex;align-items:center;gap:8px;
}
.map-title::before{
  content:'';display:inline-block;width:2px;height:10px;
  background:rgba(34,211,238,.5);border-radius:1px;flex-shrink:0;
}
.map-meta{font-size:.7rem;color:rgba(255,255,255,.45);margin-top:.5rem;line-height:1.7;font-family:var(--f-mono)!important}

/* ── CHIPS ───────────────────────────────────────────────────────────────── */
.chip{
  display:inline-block;
  background:rgba(255,255,255,.04);
  border:1px solid rgba(255,255,255,.08);
  color:rgba(255,255,255,.6);font-size:.6rem;border-radius:3px;
  padding:2px 8px;margin:2px 2px;font-family:var(--f-mono)!important;
  letter-spacing:.04em;
}
.chip-warn{background:rgba(245,158,11,.06);border-color:rgba(245,158,11,.2);color:rgba(245,158,11,.85)}
.chip-bad{background:rgba(239,68,68,.06);border-color:rgba(239,68,68,.18);color:rgba(239,68,68,.85)}
.chip-ok{background:rgba(16,185,129,.06);border-color:rgba(16,185,129,.18);color:rgba(16,185,129,.85)}

/* ── INFO PANELS ─────────────────────────────────────────────────────────── */
.info-panel{
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:var(--rl);padding:.9rem 1.1rem;margin-bottom:1rem;
  position:relative;overflow:hidden;
}
.info-panel::before{content:none}
.info-title{font-family:var(--f-mono)!important;font-size:.58rem;font-weight:700;color:rgba(255,255,255,.35);letter-spacing:.16em;text-transform:uppercase;margin-bottom:.6rem}

/* ── PARAM CARDS ─────────────────────────────────────────────────────────── */
.param-card{
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-left:2px solid rgba(14,165,233,.2);
  border-radius:var(--rl);padding:1.1rem 1.4rem;margin-bottom:.7rem;
  transition:border-color .2s,background .2s;position:relative;overflow:hidden;
}
.param-card::before{content:none}
.param-card:hover{
  background:rgba(14,165,233,.02);
  border-left-color:rgba(14,165,233,.5);
  border-color:rgba(14,165,233,.12);
}
.param-hdr{display:flex;justify-content:space-between;align-items:center;margin-bottom:.6rem;flex-wrap:wrap;gap:8px}
.param-name{font-size:.95rem;font-weight:700;color:rgba(255,255,255,.9)}
.param-oob{
  font-family:var(--f-mono)!important;font-size:.62rem;
  color:rgba(34,211,238,.8);background:rgba(34,211,238,.08);
  border-radius:40px;padding:2px 10px;
  box-shadow:inset 0 1px rgba(255,255,255,.08);
}
.param-desc{font-size:.77rem;color:rgba(255,255,255,.55);line-height:1.7;margin-bottom:.65rem}
.param-meta{display:flex;gap:20px;flex-wrap:wrap}
.pmi{font-size:.7rem;color:rgba(255,255,255,.45);font-family:var(--f-mono)!important}
.pmv{color:rgba(255,255,255,.8);font-weight:600}

/* ── STEP BOXES ──────────────────────────────────────────────────────────── */
.step-box{
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-left:2px solid rgba(34,211,238,.25);
  border-radius:var(--rl);padding:1.3rem 1.4rem;
  position:relative;overflow:hidden;transition:border-color .2s,background .2s;
  animation:fadeUp .5s ease forwards;
}
.step-box::before{content:none}
.step-box:hover{
  background:rgba(34,211,238,.03);
  border-left-color:rgba(34,211,238,.6);
  border-color:rgba(34,211,238,.15);
}
.step-num{
  font-family:var(--f-mono)!important;font-size:.55rem;font-weight:700;
  color:rgba(34,211,238,.45);letter-spacing:.2em;text-transform:uppercase;
  margin-bottom:.55rem;
}
.step-t{
  font-family:var(--f-serif)!important;
  font-size:.92rem;font-weight:500;color:rgba(255,255,255,.88);
  margin-bottom:.45rem;line-height:1.3;
}
.step-b{font-size:.74rem;color:rgba(255,255,255,.45);line-height:1.75;font-family:var(--f-sans)!important}

/* ── RESEARCHER CARD ─────────────────────────────────────────────────────── */
.researcher-card{
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:var(--rl);padding:1.3rem 1.7rem;
  display:flex;gap:20px;align-items:center;
  position:relative;overflow:hidden;
}
.researcher-card::before{content:none}
.rphoto{
  width:88px;height:88px;border-radius:50%;object-fit:cover;flex-shrink:0;
  box-shadow:0 0 0 2px rgba(255,255,255,.2),0 0 0 6px rgba(255,255,255,.04),0 0 24px rgba(14,165,233,.25);
}
.rname{font-size:1rem;font-weight:700;color:rgba(255,255,255,.92);margin:0 0 2px}
.rtitle{font-size:.8rem;color:rgba(34,211,238,.8);font-weight:600;margin:0 0 3px}
.rdept{font-size:.75rem;color:rgba(255,255,255,.5);margin:0 0 10px}
.rlinks{display:flex;gap:8px;flex-wrap:wrap}
.rlink{
  font-size:.67rem;color:rgba(255,255,255,.55);
  background:rgba(255,255,255,.04);border-radius:40px;
  padding:3px 12px;text-decoration:none;font-family:var(--f-mono)!important;
  transition:all .2s;box-shadow:inset 0 1px rgba(255,255,255,.08);
  position:relative;overflow:hidden;
}
.rlink::before{
  content:'';position:absolute;inset:0;padding:1px;
  background:linear-gradient(180deg,rgba(255,255,255,.28) 0%,rgba(255,255,255,.05) 50%,rgba(255,255,255,.28) 100%);
  -webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);
  -webkit-mask-composite:xor;mask-composite:exclude;border-radius:inherit;
}
.rlink:hover{background:rgba(255,255,255,.1);color:rgba(255,255,255,.9)}

/* ── MISC ────────────────────────────────────────────────────────────────── */
.divider{border:0;border-top:1px solid rgba(255,255,255,.05);margin:1.4rem 0}
.footer{
  font-family:var(--f-mono)!important;font-size:.58rem;color:rgba(255,255,255,.2);
  margin-top:2.5rem;padding:1.2rem 0;
  border-top:1px solid rgba(255,255,255,.05);
  display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;
}
.footer-l{display:flex;align-items:center;gap:16px}
.footer-r{color:rgba(255,255,255,.12);letter-spacing:.06em}

/* ── STATUS ROW ──────────────────────────────────────────────────────────── */
.status-row{
  display:flex;align-items:center;gap:10px;flex-wrap:wrap;
  margin-bottom:1.2rem;
  padding:.6rem 1rem;
  border-radius:4px;
  background:rgba(255,255,255,.008);
  border:1px solid rgba(255,255,255,.05);
  border-left:2px solid rgba(16,185,129,.3);
}
.status-item{
  display:flex;align-items:center;gap:6px;
  font-family:var(--f-mono)!important;font-size:.62rem;color:rgba(255,255,255,.55);
}
.status-item b{color:rgba(255,255,255,.85);font-weight:600}
.status-dot-ok{width:6px;height:6px;background:var(--ok);border-radius:50%;animation:blink 2.2s ease infinite;flex-shrink:0;box-shadow:0 0 6px var(--ok)}
.status-dot-warn{width:6px;height:6px;background:var(--warn);border-radius:50%;flex-shrink:0;box-shadow:0 0 6px var(--warn)}
.status-sep{width:1px;height:14px;background:rgba(255,255,255,.08);flex-shrink:0}
.status-badge{
  margin-left:auto;font-family:var(--f-mono)!important;font-size:.55rem;
  color:rgba(34,211,238,.7);background:rgba(34,211,238,.05);
  border:1px solid rgba(34,211,238,.15);border-radius:3px;padding:2px 9px;
  letter-spacing:.1em;text-transform:uppercase;
}

/* ── STAT METRIC CARDS ───────────────────────────────────────────────────── */
.stat-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:10px;margin:1rem 0}
.stat-card{
  background:rgba(255,255,255,.012);
  border:1px solid var(--border);
  border-radius:var(--rl);padding:1.2rem 1.4rem;
  position:relative;overflow:hidden;
  transition:border-color .2s,background .2s;
}
.stat-card::before{content:none}
.stat-card:hover{background:rgba(255,255,255,.02);border-color:rgba(255,255,255,.12)}
.stat-card-header{display:flex;align-items:center;justify-content:space-between;margin-bottom:.8rem}
.stat-card-label{font-size:.82rem;font-weight:700;color:rgba(255,255,255,.9)}
.stat-card-unit{font-family:var(--f-mono)!important;font-size:.6rem;color:rgba(255,255,255,.4);background:rgba(255,255,255,.05);border-radius:20px;padding:2px 8px}
.stat-row{display:flex;gap:18px;margin-top:.4rem}
.stat-item{display:flex;flex-direction:column;gap:3px}
.stat-val{font-family:var(--f-mono)!important;font-size:1.3rem;font-weight:700;line-height:1}
.stat-name{font-family:var(--f-mono)!important;font-size:.58rem;color:rgba(255,255,255,.4);text-transform:uppercase;letter-spacing:.08em}
.stat-glow{position:absolute;bottom:-20px;left:20px;width:100px;height:50px;border-radius:50%;filter:blur(24px);opacity:.25;pointer-events:none}

/* ── DOWNLOAD ROW ────────────────────────────────────────────────────────── */
.dl-row{display:flex;gap:8px;margin:1rem 0;flex-wrap:wrap}
.dl-label{
  font-family:var(--f-mono)!important;font-size:.6rem;color:rgba(34,211,238,.7);
  letter-spacing:.12em;text-transform:uppercase;
  display:flex;align-items:center;gap:6px;margin-bottom:.5rem;
}
.dl-label::after{content:'';flex:1;height:1px;background:linear-gradient(90deg,rgba(34,211,238,.15),transparent)}

/* ── STREAMLIT DEEP OVERRIDES ────────────────────────────────────────────── */
/* Selectbox + multiselect */
[data-testid="stSelectbox"] label,[data-testid="stMultiSelect"] label,
[data-testid="stSlider"] label,[data-testid="stDateInput"] label,
[data-testid="stFileUploader"] label,[data-testid="stNumberInput"] label{
  font-family:var(--f-mono)!important;font-size:.6rem!important;
  color:rgba(255,255,255,.38)!important;text-transform:uppercase!important;
  letter-spacing:.12em!important;font-weight:600!important;margin-bottom:4px!important;
}
/* Selectbox dropdown container */
[data-baseweb="select"] [data-baseweb="popover"] ul{
  background:rgba(4,10,22,.98)!important;
  border:1px solid rgba(255,255,255,.08)!important;
  border-radius:10px!important;
  backdrop-filter:blur(20px)!important;
}
[data-baseweb="select"] [data-baseweb="popover"] li{
  font-size:.78rem!important;color:rgba(255,255,255,.7)!important;
  padding:6px 12px!important;transition:background .15s!important;
}
[data-baseweb="select"] [data-baseweb="popover"] li:hover{
  background:rgba(14,165,233,.1)!important;color:#fff!important;
}
/* Selectbox selected value text */
[data-baseweb="select"] [data-baseweb="tag"],[data-baseweb="select"] span{
  color:rgba(255,255,255,.8)!important;font-size:.78rem!important;
}
/* Date inputs */
[data-testid="stDateInput"] input{
  background:rgba(255,255,255,.03)!important;
  border:1px solid rgba(255,255,255,.08)!important;
  color:rgba(255,255,255,.85)!important;
  font-family:var(--f-mono)!important;font-size:.72rem!important;
  border-radius:8px!important;padding:5px 10px!important;
}
[data-testid="stDateInput"] input:focus{
  border-color:rgba(14,165,233,.4)!important;
  box-shadow:0 0 0 2px rgba(14,165,233,.1)!important;
  outline:none!important;
}
/* Slider track */
[data-testid="stSlider"] [data-baseweb="slider"]{
  padding:0 4px!important;
}
[data-testid="stSlider"] div[data-baseweb="slider"]>div>div{
  background:rgba(255,255,255,.08)!important;height:3px!important;
}
[data-testid="stSliderTrackFill"]{
  background:linear-gradient(90deg,rgba(14,165,233,.6),rgba(34,211,238,.8))!important;
  height:3px!important;
}
[data-testid="stSlider"] [role="slider"]{
  background:#fff!important;width:14px!important;height:14px!important;
  box-shadow:0 0 0 3px rgba(14,165,233,.3),0 2px 8px rgba(0,0,0,.4)!important;
  border:none!important;top:-6px!important;
}
/* File uploader */
[data-testid="stFileUploader"]>section{
  background:rgba(255,255,255,.01)!important;
  border:1px dashed rgba(255,255,255,.1)!important;
  border-radius:10px!important;padding:12px!important;
  transition:all .2s!important;
}
[data-testid="stFileUploader"]>section:hover{
  border-color:rgba(14,165,233,.3)!important;
  background:rgba(14,165,233,.02)!important;
}
[data-testid="stFileUploader"] p,[data-testid="stFileUploader"] small{
  color:rgba(255,255,255,.45)!important;font-size:.72rem!important;
}
/* Captions */
[data-testid="stCaptionContainer"] p{
  color:rgba(255,255,255,.38)!important;font-size:.68rem!important;
  font-family:var(--f-mono)!important;letter-spacing:.02em!important;
}
/* Alert / info / success / warning boxes */
[data-testid="stAlert"]{
  border-radius:10px!important;border-width:1px!important;
  backdrop-filter:blur(8px)!important;
}
[data-testid="stAlert"][data-baseweb="notification"]{font-size:.78rem!important}
/* Progress bar */
[data-testid="stProgressBar"]>div>div{
  background:linear-gradient(90deg,rgba(14,165,233,.8),rgba(34,211,238,1))!important;
  border-radius:4px!important;
}
[data-testid="stProgressBar"]>div{
  background:rgba(255,255,255,.06)!important;border-radius:4px!important;height:4px!important;
}
/* Multiselect tags */
[data-baseweb="tag"]{
  background:rgba(14,165,233,.12)!important;
  border:1px solid rgba(14,165,233,.2)!important;
  border-radius:20px!important;
}
[data-baseweb="tag"] span{color:rgba(14,165,233,.9)!important;font-size:.68rem!important}
/* Columns gap */
[data-testid="column"]{padding:0 6px!important}
/* Dividers inside sidebar */
[data-testid="stSidebar"] hr{
  border-color:rgba(255,255,255,.05)!important;margin:.6rem 0!important;
}
/* Sidebar collapse button */
[data-testid="stSidebarCollapsedControl"] button,
button[kind="header"]{
  background:rgba(255,255,255,.04)!important;
  border:1px solid rgba(255,255,255,.06)!important;
  border-radius:8px!important;
}
/* Main content padding */
[data-testid="stMainBlockContainer"]{
  padding-top:1rem!important;padding-bottom:2rem!important;
}
/* Image captions */
[data-testid="stImageCaption"]{
  font-family:var(--f-mono)!important;font-size:.62rem!important;
  color:rgba(255,255,255,.3)!important;text-align:center!important;
}
/* Select slider */
[data-testid="stSelectSlider"] [role="slider"]{
  background:#fff!important;
  box-shadow:0 0 0 3px rgba(14,165,233,.3)!important;
}

/* ── EMPTY STATE ─────────────────────────────────────────────────────────── */
.empty-state{
  display:flex;flex-direction:column;align-items:center;
  padding:3rem 2rem;text-align:center;
  border-radius:20px;margin:1rem 0;
  background:rgba(255,255,255,.012);
  border:1px dashed rgba(255,255,255,.08);
  position:relative;overflow:hidden;
}
.empty-state::before{
  content:'';position:absolute;inset:0;
  background:radial-gradient(ellipse 60% 50% at 50% 0%,rgba(14,165,233,.06),transparent);
  pointer-events:none;
}
.empty-icon{
  font-size:3.2rem;margin-bottom:1.2rem;
  filter:drop-shadow(0 0 24px rgba(14,165,233,.3));
}
.empty-title{
  font-size:1.1rem;font-weight:700;color:rgba(255,255,255,.85);
  margin-bottom:.5rem;letter-spacing:-.3px;
}
.empty-sub{
  font-size:.8rem;color:rgba(255,255,255,.45);line-height:1.7;
  max-width:520px;margin-bottom:1.5rem;
}
.empty-steps{
  display:flex;gap:12px;flex-wrap:wrap;justify-content:center;
  margin-bottom:1.5rem;
}
.empty-step{
  display:flex;align-items:center;gap:8px;
  background:rgba(255,255,255,.04);border:1px solid rgba(255,255,255,.07);
  border-radius:10px;padding:8px 14px;font-size:.75rem;color:rgba(255,255,255,.6);
}
.empty-step-num{
  width:20px;height:20px;border-radius:50%;
  background:rgba(14,165,233,.12);border:1px solid rgba(14,165,233,.2);
  font-family:var(--f-mono)!important;font-size:.6rem;font-weight:700;
  color:rgba(14,165,233,.8);display:flex;align-items:center;justify-content:center;
  flex-shrink:0;
}
.empty-coords{
  font-family:var(--f-mono)!important;font-size:.62rem;
  color:rgba(255,255,255,.25);margin-top:1rem;letter-spacing:.1em;
}

/* ── NOM-001 ALERT TABLE ─────────────────────────────────────────────────── */
.nom-wrap{
  border-radius:16px;overflow:hidden;margin:1rem 0;
  background:rgba(255,255,255,.015);
  border:1px solid rgba(255,255,255,.07);
}
.nom-header{
  display:flex;align-items:center;justify-content:space-between;
  padding:.75rem 1.2rem;
  border-bottom:1px solid rgba(255,255,255,.06);
  background:rgba(255,255,255,.02);
}
.nom-title{
  font-family:var(--f-mono)!important;font-size:.62rem;font-weight:700;
  color:rgba(255,255,255,.5);letter-spacing:.14em;text-transform:uppercase;
}
.nom-legend{display:flex;gap:12px;align-items:center}
.nom-leg-item{display:flex;align-items:center;gap:5px;font-family:var(--f-mono)!important;font-size:.58rem;color:rgba(255,255,255,.4)}
.nom-leg-dot{width:7px;height:7px;border-radius:50%;flex-shrink:0}
table.nom-table{width:100%;border-collapse:collapse;font-size:.72rem}
table.nom-table th{
  font-family:var(--f-mono)!important;font-size:.58rem;font-weight:700;
  color:rgba(255,255,255,.35);letter-spacing:.1em;text-transform:uppercase;
  padding:8px 14px;text-align:left;background:rgba(255,255,255,.01);
  border-bottom:1px solid rgba(255,255,255,.05);
}
table.nom-table td{
  padding:7px 14px;border-bottom:1px solid rgba(255,255,255,.04);
  color:rgba(255,255,255,.75);vertical-align:middle;
}
table.nom-table tr:last-child td{border-bottom:none}
table.nom-table tr:hover td{background:rgba(255,255,255,.02)}
.nom-point{font-family:var(--f-mono)!important;font-size:.7rem;color:rgba(34,211,238,.8);font-weight:600}
.nom-val{font-family:var(--f-mono)!important;font-weight:700}
.nom-val-ok{color:rgba(16,185,129,.9)}
.nom-val-warn{color:rgba(245,158,11,.9)}
.nom-val-err{color:rgba(239,68,68,.9)}
.nom-badge{
  display:inline-flex;align-items:center;gap:4px;
  font-family:var(--f-mono)!important;font-size:.6rem;font-weight:600;
  border-radius:20px;padding:2px 9px;
}
.nom-badge-ok{background:rgba(16,185,129,.08);color:rgba(16,185,129,.9);border:1px solid rgba(16,185,129,.15)}
.nom-badge-warn{background:rgba(245,158,11,.08);color:rgba(245,158,11,.9);border:1px solid rgba(245,158,11,.15)}
.nom-badge-err{background:rgba(239,68,68,.08);color:rgba(239,68,68,.9);border:1px solid rgba(239,68,68,.15)}

/* ── DATA TABLE ──────────────────────────────────────────────────────────── */
.data-table-wrap{
  border-radius:16px;overflow:hidden;margin:1rem 0;
  background:rgba(255,255,255,.012);
  border:1px solid rgba(255,255,255,.07);
}
.data-table-header{
  display:flex;align-items:center;justify-content:space-between;
  padding:.7rem 1.2rem;border-bottom:1px solid rgba(255,255,255,.06);
  background:rgba(255,255,255,.02);
}
table.data-tbl{width:100%;border-collapse:collapse;font-size:.71rem}
table.data-tbl th{
  font-family:var(--f-mono)!important;font-size:.57rem;font-weight:700;
  color:rgba(255,255,255,.35);letter-spacing:.08em;text-transform:uppercase;
  padding:7px 12px;background:rgba(255,255,255,.01);
  border-bottom:1px solid rgba(255,255,255,.05);white-space:nowrap;
  position:sticky;top:0;
}
table.data-tbl td{
  padding:5px 12px;border-bottom:1px solid rgba(255,255,255,.03);
  color:rgba(255,255,255,.7);font-family:var(--f-mono)!important;white-space:nowrap;
}
table.data-tbl tr:last-child td{border-bottom:none}
table.data-tbl tr:hover td{background:rgba(255,255,255,.025);color:rgba(255,255,255,.9)}
table.data-tbl td.fecha-col{color:rgba(34,211,238,.7);font-weight:600}
table.data-tbl td.punto-col{color:rgba(255,255,255,.45)}
.data-tbl-scroll{max-height:320px;overflow-y:auto}
.data-tbl-scroll::-webkit-scrollbar{width:3px}
.data-tbl-scroll::-webkit-scrollbar-track{background:transparent}
.data-tbl-scroll::-webkit-scrollbar-thumb{background:rgba(255,255,255,.1);border-radius:2px}

/* ── FOLIUM / LEAFLET ────────────────────────────────────────────────────── */
.leaflet-control-layers{
  font-family:var(--f-mono)!important;font-size:11px!important;
  background:rgba(2,6,14,.92)!important;
  border-radius:var(--r)!important;box-shadow:0 4px 20px rgba(0,0,0,.7)!important;
  backdrop-filter:blur(20px)!important;
  position:relative;overflow:hidden;
}
.leaflet-control-layers::before{
  content:'';position:absolute;inset:0;padding:1px;
  background:linear-gradient(180deg,rgba(255,255,255,.3) 0%,rgba(255,255,255,.06) 50%,rgba(255,255,255,.3) 100%);
  -webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);
  -webkit-mask-composite:xor;mask-composite:exclude;border-radius:inherit;
}
.leaflet-control-layers-list{padding:6px 8px!important}
.leaflet-control-layers label{color:rgba(255,255,255,.7)!important;font-size:11px!important;line-height:1.7!important;font-weight:500!important}
.leaflet-control-layers-separator{border-color:rgba(255,255,255,.08)!important;margin:4px 0!important}
.leaflet-control-layers-base label,.leaflet-control-layers-overlays label{display:flex!important;align-items:center!important;gap:5px!important}
.leaflet-control-layers-toggle{background:rgba(2,6,14,.92)!important;border-radius:var(--r)!important}

/* ── RADIO LABEL SIZE ── */
[data-testid="stRadio"] label p{font-size:.72rem!important;line-height:1.3!important}
[data-testid="stRadio"] label{gap:5px!important;padding:1px 0!important}

/* ── NAVEGACIÓN DE SECCIONES (fija) ──────────────────────────────────────── */
/* La barra solo puede fijarse dentro de su padre, y el contenedor que Streamlit
   le da mide lo mismo que ella; por eso se fija el contenedor, cuyo padre si
   abarca toda la pagina. Los tres selectores cubren las versiones de Streamlit. */
.element-container:has(.sec-nav),
[data-testid="element-container"]:has(.sec-nav),
[data-testid="stElementContainer"]:has(.sec-nav){
  /* 60px = alto de la barra propia de Streamlit, que es fija y opaca */
  position:sticky!important;top:60px!important;z-index:90!important;
  background:var(--bg)!important;
}
.sec-nav{
  display:flex;align-items:center;gap:2px;flex-wrap:wrap;
  margin:0 0 1.4rem;padding:7px 10px;
  background:rgba(2,6,14,.94);
  border:1px solid var(--border);
  border-bottom-color:rgba(34,211,238,.14);
  border-radius:4px;
}
.sec-nav-label{
  font-family:var(--f-mono)!important;font-size:.55rem;font-weight:700;
  letter-spacing:.18em;text-transform:uppercase;color:rgba(255,255,255,.22);
  padding-right:10px;margin-right:4px;
  border-right:1px solid rgba(255,255,255,.07);flex-shrink:0;
}
.sec-nav a{
  font-family:var(--f-mono)!important;font-size:.6rem;letter-spacing:.12em;
  text-transform:uppercase;text-decoration:none;white-space:nowrap;
  color:rgba(255,255,255,.42);
  padding:5px 11px;border-radius:3px;border:1px solid transparent;
  transition:color .15s,border-color .15s,background .15s;
}
.sec-nav a:hover{
  color:rgba(34,211,238,.95);
  border-color:rgba(34,211,238,.28);
  background:rgba(34,211,238,.07);
}
/* el ancla no debe quedar tapada por la barra fija */
.sec-t[id]{scroll-margin-top:128px}

/* ── EXPANDERS (quitar el aspecto por defecto de Streamlit) ──────────────── */
[data-testid="stExpander"]{
  border:1px solid var(--border)!important;
  border-radius:var(--r)!important;
  background:rgba(255,255,255,.012)!important;
  overflow:hidden!important;
}
[data-testid="stExpander"] details{border:none!important;background:transparent!important}
[data-testid="stExpander"] summary{
  padding:.72rem 1.1rem!important;
  background:rgba(255,255,255,.022)!important;
  border-bottom:1px solid transparent!important;
  transition:background .15s!important;
}
[data-testid="stExpander"] details[open]>summary{
  border-bottom-color:rgba(255,255,255,.06)!important;
}
[data-testid="stExpander"] summary:hover{background:rgba(34,211,238,.05)!important}
[data-testid="stExpander"] summary p{
  font-family:var(--f-mono)!important;font-size:.63rem!important;font-weight:700!important;
  letter-spacing:.14em!important;text-transform:uppercase!important;
  color:rgba(255,255,255,.62)!important;
}
[data-testid="stExpander"] summary:hover p{color:rgba(34,211,238,.92)!important}
[data-testid="stExpander"] summary svg{fill:rgba(34,211,238,.6)!important}

/* ── CIFRAS: ancho fijo para que las columnas numericas alineen ─────────── */
table.data-tbl td,table.nom-table td,.stat-val,.metric-value,.nom-val{
  font-variant-numeric:tabular-nums!important;
  font-feature-settings:"tnum" 1!important;
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<div class="stars-layer"></div>
<div class="satellite" aria-hidden="true">
  <svg viewBox="0 0 28 28" fill="none" xmlns="http://www.w3.org/2000/svg">
    <!-- body -->
    <rect x="10" y="10" width="8" height="8" rx="1.5" fill="#0EA5E9" fill-opacity=".9"/>
    <!-- solar panels left -->
    <rect x="1" y="12" width="7" height="4" rx=".8" fill="#22D3EE" fill-opacity=".7"/>
    <line x1="8" y1="14" x2="10" y2="14" stroke="#22D3EE" stroke-width=".8" stroke-opacity=".6"/>
    <!-- solar panels right -->
    <rect x="20" y="12" width="7" height="4" rx=".8" fill="#22D3EE" fill-opacity=".7"/>
    <line x1="18" y1="14" x2="20" y2="14" stroke="#22D3EE" stroke-width=".8" stroke-opacity=".6"/>
    <!-- antenna -->
    <line x1="14" y1="10" x2="14" y2="6" stroke="#14B8A6" stroke-width=".8"/>
    <circle cx="14" cy="5.5" r="1.5" fill="#14B8A6" fill-opacity=".8"/>
    <!-- glow center -->
    <circle cx="14" cy="14" r="2" fill="white" fill-opacity=".15"/>
  </svg>
</div>
""", unsafe_allow_html=True)

# ── Conexión a GEE con Service Account ────────────────────────────────────────
@st.cache_resource(show_spinner=False)
def init_gee():
    try:
        sa_email = st.secrets["gee"]["service_account"]
        creds_json = st.secrets["gee"]["credentials"]
        credentials = ee.ServiceAccountCredentials(sa_email, key_data=creds_json)
        ee.Initialize(credentials)
        return True, None
    except Exception as e:
        return False, str(e)

GEE_OK, GEE_ERROR = init_gee()

# ── Carga modelo y CSV ─────────────────────────────────────────────────────────
@st.cache_resource(show_spinner="Cargando modelo...")
def load_model():
    # Se leen los metadatos en JSON y no modelos_rf_v3.pkl: ese pickle solo puede abrirse con
    # scikit-learn 1.5.1 sobre NumPy 1.x, que ya no existen para el Python del servidor. La app
    # nunca llama a .predict() (los mapas salen de interpolar el CSV de campo), asi que lo unico
    # que necesita son los nombres de parametros. El .pkl sigue en el repositorio como original.
    # El detalle del fallo viaja con el valor cacheado: escribirlo en session_state solo lo
    # dejaria en la sesion que ejecuto la funcion, y las demas verian el error sin explicacion.
    p = os.path.join(os.path.dirname(__file__), "modelo_rf_v3_meta.json")
    if not os.path.exists(p):
        return None, f"Archivo no encontrado en: {p}"
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f), None
    except Exception as e:
        return None, f"Error al leer los metadatos del modelo: {type(e).__name__}: {e}"

@st.cache_data(show_spinner="Cargando datos...")
def load_csv():
    p = os.path.join(os.path.dirname(__file__), "INDICES_completo.csv")
    if not os.path.exists(p): return None
    df = pd.read_csv(p)
    df["target_date"] = pd.to_datetime(df["target_date"], format="%m/%d/%Y")
    return df

model_data, _model_err = load_model()
df_global  = load_csv()

# ── Configuración de capas espectrales disponibles ────────────────────────────
INDICES_VIZ = {
    "RGB": dict(
        nombre="RGB (Color natural)",
        desc="Composición B4-B3-B2. Vista natural de la escena.",
        vis={"bands": ["B4","B3","B2"], "min": 0, "max": 3000, "gamma": 1.3},
    ),
    "NDVI": dict(
        nombre="NDVI (Vegetación)",
        desc="Detecta vegetación ribereña que puede contaminar el píxel "
             "de agua. Verde=vegetación densa, café=suelo/agua.",
        vis={"min": -0.2, "max": 0.8,
             "palette": ["#a50026","#d73027","#fee08b","#d9ef8b","#66bd63","#1a9850","#006837"]},
    ),
    "NDWI": dict(
        nombre="NDWI (Índice de Agua)",
        desc="Índice McFeeters. Azul intenso=agua, café=tierra. "
             "Delimita el cuerpo de agua dentro de tu wmask.",
        vis={"min": -0.5, "max": 0.5,
             "palette": ["#8c510a","#d8b365","#f6e8c3","#c7eae5","#5ab4ac","#01665e"]},
    ),
    "MNDWI": dict(
        nombre="MNDWI (Agua mejorado)",
        desc="Índice Xu, mejor para aguas turbias que NDWI estándar. "
             "Recomendado para ríos con alta carga de sedimentos.",
        vis={"min": -0.5, "max": 0.5,
             "palette": ["#7f3b08","#b35806","#fee0b6","#d8daeb","#8073ac","#542788"]},
    ),
    "NDTI": dict(
        nombre="NDTI (Turbidez)",
        desc="Índice de turbidez normalizado. Rojo=alta turbidez, "
             "azul=agua clara. Correlaciona con SST y color del agua.",
        vis={"min": -0.3, "max": 0.3,
             "palette": ["#08519c","#6baed6","#fee5d9","#fc9272","#de2d26","#a50f15"]},
    ),
    "LST": dict(
        nombre="LST (Temperatura Superficial)",
        desc="Temperatura superficial en °C desde Landsat 8/9 Collection 2 (ST_B10), "
             "con downscaling a 10 m vía TsHARP usando NDVI Sentinel-2.",
        vis={"min": 15, "max": 45,
             "palette": ["#313695","#4575b4","#abd9e9","#ffffbf","#fdae61","#d73027","#a50026"]},
    ),
    "NDCI": dict(
        nombre="NDCI (Clorofila Red Edge)",
        desc="Normalized Difference Chlorophyll Index. Usa la banda red edge (B5) para "
             "estimar clorofila-a. Verde intenso = eutrofización activa.",
        vis={"min": -0.3, "max": 0.3,
             "palette": ["#ffffcc","#c2e699","#78c679","#31a354","#006837"]},
        unidad="adim.",
    ),
    "SABI": dict(
        nombre="SABI (Floraciones Algales)",
        desc="Surface Algal Bloom Index. Detecta proliferación de algas y cianobacterias "
             "en superficie. Valores altos indican bloom activo.",
        vis={"min": -0.1, "max": 0.2,
             "palette": ["#081d58","#253494","#225ea8","#41b6c4","#7fcdbb","#c7e9b4","#ffffcc"]},
        unidad="adim.",
    ),
    "CDOM": dict(
        nombre="CDOM (Mat. Orgánica Disuelta)",
        desc="Colored Dissolved Organic Matter. Ratio B3/B4 como proxy de materia orgánica "
             "coloreada. Relacionado con DBO y carbono orgánico disuelto.",
        vis={"min": 0.5, "max": 3.0,
             "palette": ["#fff7ec","#fee8c8","#fdd49e","#fdbb84","#fc8d59","#e34a33","#b30000"]},
        unidad="ratio",
    ),
    "AWEInsh": dict(
        nombre="AWEInsh (Extracción Agua)",
        desc="Automated Water Extraction Index (no shadow). Separa agua de suelo urbano y "
             "sombras con mayor precisión que NDWI estándar. Umbral=0.",
        vis={"min": -0.5, "max": 0.5,
             "palette": ["#543005","#bf812d","#f6e8c3","#c7eae5","#35978f","#003c30"]},
        unidad="adim.",
    ),
    "EVI": dict(
        nombre="EVI (Vegetación Mejorado)",
        desc="Enhanced Vegetation Index. Corrige efectos de suelo y atmósfera. Mejor que NDVI "
             "en zonas con vegetación densa ribereña. Rango típico 0–1.",
        vis={"min": -0.1, "max": 0.8,
             "palette": ["#a50026","#f46d43","#fee08b","#d9ef8b","#66bd63","#1a9850","#004529"]},
        unidad="adim.",
    ),
}

def _mask_s2_clouds(image):
    """Máscara de nubes píxel a píxel usando la banda QA60 de Sentinel-2."""
    qa = image.select("QA60")
    cloud_mask = qa.bitwiseAnd(1 << 10).eq(0).And(qa.bitwiseAnd(1 << 11).eq(0))
    return image.updateMask(cloud_mask)


def calcular_indice_gee(img, indice):
    if indice == "NDVI":
        return img.normalizedDifference(["B8","B4"]).rename("NDVI")
    elif indice == "NDWI":
        return img.normalizedDifference(["B3","B8"]).rename("NDWI")
    elif indice == "MNDWI":
        return img.normalizedDifference(["B3","B11"]).rename("MNDWI")
    elif indice == "NDTI":
        return img.normalizedDifference(["B4","B3"]).rename("NDTI")
    elif indice == "NDCI":
        # Normalized Difference Chlorophyll Index usando Red Edge (B5)
        return img.normalizedDifference(["B5","B4"]).rename("NDCI")
    elif indice == "SABI":
        # Surface Algal Bloom Index = (B8-B4)/(B2+B3)
        num = img.select("B8").subtract(img.select("B4"))
        den = img.select("B2").add(img.select("B3"))
        return num.divide(den.where(den.eq(0), 0.0001)).rename("SABI")
    elif indice == "CDOM":
        # Colored Dissolved Organic Matter proxy = B3/B4
        b4 = img.select("B4").where(img.select("B4").eq(0), 1)
        return img.select("B3").divide(b4).rename("CDOM")
    elif indice == "AWEInsh":
        # AWEInsh = 4*(B3-B11) - (0.25*B8 + 2.75*B12)
        b3  = img.select("B3").toFloat()
        b8  = img.select("B8").toFloat()
        b11 = img.select("B11").toFloat()
        b12 = img.select("B12").toFloat()
        return (b3.subtract(b11)).multiply(4).subtract(
               b8.multiply(0.25).add(b12.multiply(2.75))).rename("AWEInsh")
    elif indice == "EVI":
        # EVI = 2.5 * (B8-B4) / (B8 + 6*B4 - 7.5*B2 + 10000)
        b8 = img.select("B8").toFloat()
        b4 = img.select("B4").toFloat()
        b2 = img.select("B2").toFloat()
        num = b8.subtract(b4).multiply(2.5)
        den = b8.add(b4.multiply(6)).subtract(b2.multiply(7.5)).add(10000)
        return num.divide(den).rename("EVI")
    return None


@st.cache_data(ttl=1800, show_spinner=False)
def obtener_datos_reporte_espectral(bbox, fecha_ini_str, fecha_fin_str, max_nubes,
                                    geojson_poligono=None, indices_sel=None):
    """
    Construye el paquete de datos necesario para el reporte PDF de índices
    espectrales: estadísticas zonales reales (vía reduceRegion) y thumbnails
    de cada capa (RGB + 4 índices), válido para cualquier zona del mundo.

    geojson_poligono: dict __geo_interface__ del wmask (forma exacta, no el
        bbox rectangular). Si se provee, las imágenes y estadísticas se
        recortan a la silueta real del polígono subido por el usuario en
        lugar de a su rectángulo envolvente.

    Retorna: (info_dict, stats_por_indice, thumbnails_por_capa) o
             (None, {}, {}) si no hay imagen disponible.
    """
    if not GEE_OK:
        return None, {}, {}
    try:
        import requests as _requests
        lon_min, lat_min, lon_max, lat_max = bbox

        if geojson_poligono is not None:
            # Geometría exacta del polígono (recorta con la silueta real)
            geom = ee.Geometry(geojson_poligono, opt_geodesic=False)
        else:
            geom = ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])

        # Para composites de área grande usamos un umbral de escena generoso
        # (máx 80%) — la máscara QA60 píxel a píxel descarta las nubes reales.
        _nubes_comp = max(max_nubes, 80)
        coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                  .filterBounds(geom)
                  .filterDate(fecha_ini_str, fecha_fin_str)
                  .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", _nubes_comp))
                  .sort("CLOUDY_PIXEL_PERCENTAGE"))

        n_imgs = coll.size().getInfo()
        if n_imgs == 0:
            return {"n_imagenes": 0}, {}, {}

        img_ref = coll.first()
        props   = img_ref.getInfo().get("properties", {})
        fecha_real = props.get("PRODUCT_ID", "")[7:15] if "PRODUCT_ID" in props else "—"
        nubes_pct  = props.get("CLOUDY_PIXEL_PERCENTAGE", None)

        # Composite mediana con máscara de nubes píxel a píxel (QA60)
        # → cobertura completa aunque algunos tiles tengan nubes parciales
        img = coll.map(_mask_s2_clouds).median().clip(geom)

        # Área real del bbox en km² (geodésica, no aproximada)
        area_km2 = geom.area(maxError=10).divide(1_000_000).getInfo()

        stats = {}
        thumbnails = {}

        # RGB: solo thumbnail, sin estadística de índice
        thumb_rgb_url = img.getThumbURL({
            **INDICES_VIZ["RGB"]["vis"], "dimensions": 400,
            "format": "png", "region": geom,
        })
        try:
            r = _requests.get(thumb_rgb_url, timeout=45)
            if r.status_code == 200:
                thumbnails["RGB"] = io.BytesIO(r.content)
        except Exception:
            pass

        _indices_a_calcular = indices_sel if indices_sel else ["NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI"]
        for idx_name in _indices_a_calcular:
            idx_img = calcular_indice_gee(img, idx_name)
            if idx_img is None:
                continue

            # Estadísticas zonales reales sobre el área del bbox completo
            reducer = (ee.Reducer.mean()
                      .combine(ee.Reducer.stdDev(), sharedInputs=True)
                      .combine(ee.Reducer.minMax(), sharedInputs=True)
                      .combine(ee.Reducer.percentile([10, 50, 90]), sharedInputs=True))
            stat_result = idx_img.reduceRegion(
                reducer=reducer, geometry=geom, scale=20,
                maxPixels=1e9, bestEffort=True
            ).getInfo()

            stats[idx_name] = {
                "mean":   stat_result.get(f"{idx_name}_mean"),
                "std":    stat_result.get(f"{idx_name}_stdDev"),
                "min":    stat_result.get(f"{idx_name}_min"),
                "max":    stat_result.get(f"{idx_name}_max"),
                "p10":    stat_result.get(f"{idx_name}_p10"),
                "p50":    stat_result.get(f"{idx_name}_p50"),
                "p90":    stat_result.get(f"{idx_name}_p90"),
            }

            cfg = INDICES_VIZ[idx_name]
            thumb_url = idx_img.getThumbURL({
                **cfg["vis"], "dimensions": 400, "format": "png", "region": geom,
            })
            try:
                r2 = _requests.get(thumb_url, timeout=45)
                if r2.status_code == 200:
                    thumbnails[idx_name] = io.BytesIO(r2.content)
            except Exception:
                pass

        info = {
            "n_imagenes": n_imgs,
            "nubes_pct": round(nubes_pct, 1) if nubes_pct is not None else None,
            "fecha_real": fecha_real,
            "area_km2": round(area_km2, 2),
        }
        return info, stats, thumbnails

    except Exception as e:
        return {"error": str(e)}, {}, {}


@st.cache_data(ttl=1800, show_spinner=False)
def buscar_imagen_s2(bbox, fecha_ini_str, fecha_fin_str, max_nubes,
                     geojson_poligono=None):
    """
    Busca y compone una imagen Sentinel-2 que cubra TODO el bbox solicitado.

    Una sola escena Sentinel-2 (.first()) puede no cubrir áreas grandes o
    que caen en el borde entre dos pasadas del satélite — eso deja zonas
    del bbox transparentes ("clip" sin datos). Por eso aquí se construye
    un MOSAICO (.mosaic()) combinando todas las escenas disponibles en el
    rango de fechas/nubes, asegurando cobertura completa del área subida,
    sea un río angosto o un municipio entero.

    geojson_poligono: dict __geo_interface__ del wmask. Si se provee, el
        clip final se hace con la silueta EXACTA del polígono (no su bbox
        rectangular), de modo que el tile mostrado en el mapa solo pinta
        dentro de la forma real que subió el usuario.
    """
    if not GEE_OK:
        return None, {}
    try:
        lon_min, lat_min, lon_max, lat_max = bbox
        geom_busqueda = ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])
        # La búsqueda de escenas (filterBounds) siempre usa el bbox —
        # es más eficiente y no afecta qué imágenes se encuentran.
        # El recorte visual final sí usa la geometría exacta si está disponible.
        geom = (ee.Geometry(geojson_poligono, opt_geodesic=False)
               if geojson_poligono is not None else geom_busqueda)
        # Umbral generoso para composite multifecha: la máscara QA60 píxel
        # a píxel filtra nubes reales; el umbral de escena solo excluye las
        # completamente nubladas para no añadir escenas inútiles.
        _nubes_comp = max(max_nubes, 80)
        coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                  .filterBounds(geom)
                  .filterDate(fecha_ini_str, fecha_fin_str)
                  .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", _nubes_comp))
                  .sort("CLOUDY_PIXEL_PERCENTAGE"))
        n_imgs = coll.size().getInfo()
        if n_imgs == 0:
            return {"n_imagenes": 0}, {}

        # Metadatos de referencia desde la imagen con menos nubes
        img_ref   = coll.first()
        props     = img_ref.getInfo().get("properties", {})
        fecha_real = props.get("PRODUCT_ID", "")[7:15] if "PRODUCT_ID" in props else "—"
        nubes_pct  = props.get("CLOUDY_PIXEL_PERCENTAGE", None)

        # Composite mediana con máscara de nubes píxel a píxel (QA60).
        # .median() usa TODOS los píxeles válidos del rango de fechas,
        # garantizando cobertura completa en áreas grandes sin huecos.
        img = coll.map(_mask_s2_clouds).median().clip(geom)

        tile_urls = {}
        map_id_rgb = img.getMapId(INDICES_VIZ["RGB"]["vis"])
        tile_urls["RGB"] = map_id_rgb["tile_fetcher"].url_format

        for idx_name in ["NDVI", "NDWI", "MNDWI", "NDTI", "NDCI", "SABI", "CDOM", "AWEInsh", "EVI"]:
            idx_img = calcular_indice_gee(img, idx_name)
            if idx_img is not None:
                try:
                    map_id = idx_img.getMapId(INDICES_VIZ[idx_name]["vis"])
                    tile_urls[idx_name] = map_id["tile_fetcher"].url_format
                except Exception:
                    pass

        # ── JRC Global Surface Water: ocurrencia histórica de agua 1984-2021 ──
        try:
            jrc = (ee.Image("JRC/GSW1_4/GlobalSurfaceWater")
                     .select("occurrence").clip(geom))
            tile_urls["JRC"] = jrc.getMapId({
                "min": 0, "max": 100,
                "palette": ["#ffffff","#d0e7ff","#6ab5ff","#0066cc","#003580"]
            })["tile_fetcher"].url_format
        except Exception:
            pass

        # ── ESA WorldCover 2021: uso de suelo recortado al área de estudio ──
        try:
            wc_palette = [
                "006400","ffbb22","ffff4c","f096ff","fa0000",
                "b4b4b4","f0f0f0","0064c8","0096a0","00cf75","fae6a0"
            ]
            worldcover = (ee.ImageCollection("ESA/WorldCover/v200")
                          .first().clip(geom))
            tile_urls["WorldCover"] = worldcover.getMapId({
                "min": 10, "max": 100,
                "palette": wc_palette
            })["tile_fetcher"].url_format
        except Exception:
            pass

        # ── LST desde Landsat 8/9 Collection 2 con downscaling via NDVI S2 ──
        def _lst_to_celsius(image):
            return (image.select("ST_B10")
                    .multiply(0.00341802).add(149.0).subtract(273.15)
                    .rename("LST"))

        lst_merged = (
            ee.ImageCollection("LANDSAT/LC08/C02/T1_L2")
              .filterBounds(geom).filterDate(fecha_ini_str, fecha_fin_str)
              .filter(ee.Filter.lt("CLOUD_COVER", max_nubes))
            .merge(
            ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
              .filterBounds(geom).filterDate(fecha_ini_str, fecha_fin_str)
              .filter(ee.Filter.lt("CLOUD_COVER", max_nubes))
            )
        )
        if lst_merged.size().getInfo() > 0:
            lst_30m  = lst_merged.map(_lst_to_celsius).median().clip(geom)
            vis_lst  = INDICES_VIZ["LST"]["vis"]
            # Intenta TsHARP 10m; si falla usa 30m nativo
            try:
                ndvi_10m = img.normalizedDifference(["B8","B4"])
                proj_30m = ee.Projection("EPSG:4326").atScale(30)
                ndvi_30m = (ndvi_10m
                            .reduceResolution(ee.Reducer.mean(), maxPixels=1024)
                            .reproject(proj_30m))
                safe_30m = ndvi_30m.where(ndvi_30m.abs().lt(0.01), 0.01)
                lst_10m  = (lst_30m
                            .multiply(ndvi_10m.divide(safe_30m))
                            .reproject(ee.Projection("EPSG:4326").atScale(10)))
                tile_urls["LST"] = lst_10m.getMapId(vis_lst)["tile_fetcher"].url_format
            except Exception:
                # Fallback: LST a resolución nativa Landsat 30m
                tile_urls["LST"] = lst_30m.getMapId(vis_lst)["tile_fetcher"].url_format

        info = {"n_imagenes": n_imgs,
                "nubes_pct": round(nubes_pct, 1) if nubes_pct is not None else None,
                "fecha_real": fecha_real}
        return info, tile_urls
    except Exception as e:
        return {"error": str(e)}, {}


@st.cache_data(ttl=3600, show_spinner=False)
def obtener_serie_tiempo_gee(bbox, geojson_poligono, indice, fecha_ini_str, fecha_fin_str, max_nubes=30):
    """
    Extrae serie temporal mensual de un índice espectral en la zona de estudio.
    Retorna lista de (fecha_str, valor_medio) ordenada cronológicamente.
    """
    if not GEE_OK:
        return []
    try:
        lon_min, lat_min, lon_max, lat_max = bbox
        geom = (ee.Geometry(geojson_poligono, opt_geodesic=False)
                if geojson_poligono else
                ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max]))

        coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                  .filterBounds(geom)
                  .filterDate(fecha_ini_str, fecha_fin_str)
                  .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_nubes)))

        def _add_indice(img):
            idx_img = calcular_indice_gee(img, indice)
            if idx_img is None:
                return img.set("skip", 1)
            mean_val = idx_img.reduceRegion(
                reducer=ee.Reducer.mean(), geometry=geom,
                scale=20, maxPixels=1e7).get(indice)
            fecha_ms = img.get("system:time_start")
            return img.set({"mean_val": mean_val, "fecha_ms": fecha_ms, "skip": 0})

        mapped = coll.map(_add_indice).filter(ee.Filter.eq("skip", 0))
        features = mapped.aggregate_array("mean_val").getInfo()
        fechas_ms = mapped.aggregate_array("fecha_ms").getInfo()

        resultados = []
        for ms, val in zip(fechas_ms, features):
            if val is None:
                continue
            import datetime as _dt
            fecha_dt = _dt.datetime.utcfromtimestamp(ms / 1000)
            resultados.append((fecha_dt.strftime("%Y-%m-%d"), round(float(val), 4)))

        resultados.sort(key=lambda x: x[0])
        return resultados
    except Exception:
        return []


# ── ENSO / Variables Climáticas Oceánicas ─────────────────────────────────────
@st.cache_data(ttl=86400, show_spinner=False)
def obtener_enso_serie_gee():
    """
    Serie histórica Niño 3.4 (anomalía SST) 1982-2025.
    Fuente: NOAA CDR OISST v2.1 vía GEE.
    Retorna lista de ('YYYY-MM', anom_float), ordenada cronológicamente.
    """
    if not GEE_OK:
        return []
    try:
        import datetime as _dt
        _hoy = _dt.date.today()
        inicio = ee.Date('1982-01-01')
        # Fin = primer día del mes siguiente al actual para incluir datos recientes
        fin    = ee.Date(f'{_hoy.year}-{_hoy.month:02d}-01').advance(1, 'month')
        nino34 = ee.Geometry.Rectangle([-170, -5, -120, 5])

        sst_diaria = (ee.ImageCollection('NOAA/CDR/OISST/V2_1')
                        .filterDate(inicio, fin)
                        .select('sst')
                        .map(lambda img: img.multiply(0.01).rename('SST')
                             .copyProperties(img, ['system:time_start'])))

        n_meses = int(fin.difference(inicio, 'month').getInfo())
        lista_meses = ee.List.sequence(0, n_meses - 1)

        def make_mensual(n):
            n = ee.Number(n)
            f = inicio.advance(n, 'month')
            s = f.advance(1, 'month')
            return (sst_diaria.filterDate(f, s).mean().rename('SST')
                    .set({'system:time_start': f.millis(),
                          'year': f.get('year'), 'month': f.get('month')}))

        sst_mensual = ee.ImageCollection.fromImages(lista_meses.map(make_mensual))

        def make_clim(m):
            m = ee.Number(m)
            return (sst_mensual.filter(ee.Filter.eq('month', m)).mean()
                    .rename('SST_clim').set('month', m))

        climatologia = ee.ImageCollection.fromImages(
            ee.List.sequence(1, 12).map(make_clim))

        def make_anom(img):
            mes = ee.Number(img.get('month'))
            clim = ee.Image(climatologia.filter(ee.Filter.eq('month', mes)).first())
            return (img.subtract(clim).rename('SST_anom')
                    .set({'system:time_start': img.get('system:time_start'),
                          'year': img.get('year'), 'month': img.get('month')}))

        anomalias = sst_mensual.map(make_anom)

        def extraer_nino34(img):
            val = img.reduceRegion(
                reducer=ee.Reducer.mean(), geometry=nino34,
                scale=27830, bestEffort=True, maxPixels=1e9).get('SST_anom')
            return ee.Feature(None, {
                'fecha': ee.Date(img.get('system:time_start')).format('YYYY-MM'),
                'anom': val
            })

        serie_fc = anomalias.map(extraer_nino34)
        fechas = serie_fc.aggregate_array('fecha').getInfo()
        anoms  = serie_fc.aggregate_array('anom').getInfo()
        return [(f, a) for f, a in zip(fechas, anoms) if a is not None]
    except Exception:
        return []


@st.cache_data(ttl=3600, show_spinner=False)
def obtener_mapa_sst_gee(anio: int, mes: int):
    """
    Tile URLs para SST y anomalía SST de un mes/año (NOAA OISST v2.1).
    Anomalía relativa a climatología mensual 1982-2025.
    """
    if not GEE_OK:
        return {}
    try:
        f_ini = f'{anio}-{mes:02d}-01'
        f_sig = ee.Date(f_ini).advance(1, 'month').format('YYYY-MM-dd').getInfo()
        sst_mes = (ee.ImageCollection('NOAA/CDR/OISST/V2_1')
                     .filterDate(f_ini, f_sig).select('sst')
                     .map(lambda i: i.multiply(0.01).rename('SST')).mean())
        import datetime as _dt_m
        _clim_fin = f'{_dt_m.date.today().year + 1}-01-01'
        clim = (ee.ImageCollection('NOAA/CDR/OISST/V2_1')
                  .filterDate('1982-01-01', _clim_fin).select('sst')
                  .filter(ee.Filter.calendarRange(mes, mes, 'month'))
                  .map(lambda i: i.multiply(0.01).rename('SST')).mean())
        anomalia = sst_mes.subtract(clim).rename('SST_anom')
        pal_sst  = ['#313695','#4575b4','#74add1','#abd9e9','#e0f3f8',
                    '#ffffbf','#fee090','#fdae61','#f46d43','#d73027','#a50026']
        pal_anom = ['#313695','#4575b4','#74add1','#abd9e9','#ffffbf',
                    '#fdae61','#f46d43','#d73027','#a50026']
        tile_sst  = sst_mes.getMapId({'min':10,'max':32,'palette':pal_sst}
                            )['tile_fetcher'].url_format
        tile_anom = anomalia.getMapId({'min':-4,'max':4,'palette':pal_anom}
                             )['tile_fetcher'].url_format
        result = {'SST (°C)': tile_sst, 'Anomalía SST (°C)': tile_anom}
        # Clorofila: MODIS-Aqua (2002-2024) con fallback a VIIRS-Snpp (2012-presente)
        if anio > 2002 or (anio == 2002 and mes >= 7):
            try:
                pal_chl = ['#08306b','#08519c','#2171b5','#4292c6','#6baed6',
                           '#74c476','#41ab5d','#238b45','#006d2c','#ffeda0','#feb24c']
                fuente_chl = None
                chl_col = (ee.ImageCollection('NASA/OCEANDATA/MODIS-Aqua/L3SMI')
                             .filterDate(f_ini, f_sig).select('chlor_a'))
                if chl_col.size().getInfo() > 0:
                    fuente_chl = ('MODIS-Aqua', chl_col.mean())
                elif anio >= 2012:
                    chl_col_v = (ee.ImageCollection('NASA/OCEANDATA/VIIRS-Snpp/L3SMI')
                                   .filterDate(f_ini, f_sig).select('chlor_a'))
                    if chl_col_v.size().getInfo() > 0:
                        fuente_chl = ('VIIRS-Snpp', chl_col_v.mean())
                if fuente_chl:
                    nombre_sensor, chl_img = fuente_chl
                    chl_log = chl_img.log10().rename('chl_log')
                    tile_chl = chl_log.getMapId(
                        {'min': -1.5, 'max': 1.0, 'palette': pal_chl}
                    )['tile_fetcher'].url_format
                    result[f'Clorofila-a ({nombre_sensor}) mg/m³'] = tile_chl
            except Exception:
                pass
        return result
    except Exception as _e:
        import traceback as _tb
        print(f"[ENSO map error] {_e}\n{_tb.format_exc()}")
        return {}


@st.cache_data(ttl=86400, show_spinner=False)
def obtener_eventos_referencia_gee():
    """
    Tile URLs para capas de referencia ENSO:
    SST y anomalía de diciembre 1997 (El Niño fuerte) y diciembre 1998 (La Niña).
    Cached 24 h — estos eventos no cambian.
    """
    if not GEE_OK:
        return {}
    try:
        pal_sst  = ['#313695','#4575b4','#74add1','#abd9e9','#e0f3f8',
                    '#ffffbf','#fee090','#fdae61','#f46d43','#d73027','#a50026']
        pal_anom = ['#313695','#4575b4','#74add1','#abd9e9','#ffffbf',
                    '#fdae61','#f46d43','#d73027','#a50026']

        def _tiles_mes(anio, mes):
            f_ini = f'{anio}-{mes:02d}-01'
            f_sig = ee.Date(f_ini).advance(1, 'month').format('YYYY-MM-dd').getInfo()
            sst_m = (ee.ImageCollection('NOAA/CDR/OISST/V2_1')
                       .filterDate(f_ini, f_sig).select('sst')
                       .map(lambda i: i.multiply(0.01).rename('SST')).mean())
            import datetime as _dt_ref
            _clim_fin_ref = f'{_dt_ref.date.today().year + 1}-01-01'
            clim  = (ee.ImageCollection('NOAA/CDR/OISST/V2_1')
                       .filterDate('1982-01-01', _clim_fin_ref).select('sst')
                       .filter(ee.Filter.calendarRange(mes, mes, 'month'))
                       .map(lambda i: i.multiply(0.01).rename('SST')).mean())
            anom  = sst_m.subtract(clim).rename('SST_anom')
            t_sst  = sst_m.getMapId({'min':10,'max':32,'palette':pal_sst})['tile_fetcher'].url_format
            t_anom = anom.getMapId({'min':-4,'max':4,'palette':pal_anom})['tile_fetcher'].url_format
            return t_sst, t_anom

        sst97, anom97 = _tiles_mes(1997, 12)
        _,     anom98 = _tiles_mes(1998, 12)

        return {'sst97': sst97, 'anom97': anom97, 'anom98': anom98}
    except Exception:
        return {}


@st.cache_data(ttl=7200, show_spinner=False)
@st.cache_data(ttl=3600, show_spinner=False)
def obtener_mapa_riesgo_gee(bbox, geojson_poligono, fecha_str, max_nubes=30):
    """
    Composite MCDA de riesgo de contaminación:
    Riesgo = 0.3*NDCI + 0.25*NDTI + 0.25*CDOM_norm + 0.2*AWEInsh_inv
    Devuelve tile_url y stats (mean, max).
    """
    try:
        aoi = ee.Geometry.Rectangle(bbox)
        if geojson_poligono:
            aoi = ee.Geometry(geojson_poligono)
        fecha = ee.Date(fecha_str)
        col = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
               .filterBounds(aoi)
               .filterDate(fecha.advance(-45, "day"), fecha.advance(5, "day"))
               .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_nubes))
               .sort("CLOUDY_PIXEL_PERCENTAGE"))
        img = col.first().clip(aoi)

        ndci  = img.normalizedDifference(["B5","B4"]).rename("NDCI")
        ndti  = img.normalizedDifference(["B11","B3"]).rename("NDTI")
        b3    = img.select("B3"); b4 = img.select("B4").where(img.select("B4").eq(0), 1)
        cdom  = b3.divide(b4).rename("CDOM")
        # Normalizar CDOM al rango 0-1 usando percentiles
        cdom_stats = cdom.reduceRegion(ee.Reducer.percentile([2,98]), aoi, 30, maxPixels=1e7).getInfo()
        c_min = cdom_stats.get("CDOM_p2", 0) or 0
        c_max = cdom_stats.get("CDOM_p98", 3) or 3
        if c_max == c_min: c_max = c_min + 1
        cdom_n = cdom.subtract(c_min).divide(c_max - c_min).clamp(0, 1)

        awei   = (img.select("B3").toFloat().subtract(img.select("B11").toFloat())).multiply(4).subtract(
                  img.select("B8").toFloat().multiply(0.25).add(img.select("B12").toFloat().multiply(2.75)))
        awei_inv = awei.multiply(-1).rename("AWEInsh_inv")
        awei_stats = awei_inv.reduceRegion(ee.Reducer.percentile([2,98]), aoi, 30, maxPixels=1e7).getInfo()
        a_min = awei_stats.get("AWEInsh_inv_p2", -3) or -3
        a_max = awei_stats.get("AWEInsh_inv_p98", 3) or 3
        if a_max == a_min: a_max = a_min + 1
        awei_n = awei_inv.subtract(a_min).divide(a_max - a_min).clamp(0, 1)

        riesgo = (ndci.multiply(0.30)
                  .add(ndti.multiply(0.25))
                  .add(cdom_n.multiply(0.25))
                  .add(awei_n.multiply(0.20))).clamp(0,1).rename("Riesgo")

        viz = {"min": 0, "max": 1, "palette": ["#2563EB","#22D3EE","#A3E635","#FBBF24","#EF4444"]}
        tile_url = riesgo.getMapId(viz)["tile_fetcher"].url_format
        stats = riesgo.reduceRegion(
            ee.Reducer.mean().combine(ee.Reducer.max(), sharedInputs=True),
            aoi, 30, maxPixels=1e7
        ).getInfo()
        return {"tile_url": tile_url, "mean": stats.get("Riesgo_mean", 0), "max": stats.get("Riesgo_max", 0)}
    except Exception as _e:
        return None


@st.cache_data(ttl=3600, show_spinner=False)
def obtener_perfil_espectral_gee(lon, lat, fecha_str, bbox):
    """
    Extrae los valores de reflectancia de todas las bandas S2 en un punto dado.
    Retorna dict {banda: valor} o None si no hay imagen disponible.
    """
    try:
        punto = ee.Geometry.Point([lon, lat])
        fecha = ee.Date(fecha_str)
        col = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
               .filterBounds(punto)
               .filterDate(fecha.advance(-30, "day"), fecha.advance(30, "day"))
               .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 30))
               .sort("CLOUDY_PIXEL_PERCENTAGE"))
        img = col.first()
        if img is None:
            return None
        bandas = ["B2","B3","B4","B5","B6","B7","B8","B8A","B11","B12"]
        nombres = {"B2":"Blue","B3":"Green","B4":"Red","B5":"RE1",
                   "B6":"RE2","B7":"RE3","B8":"NIR","B8A":"NIR-A",
                   "B11":"SWIR1","B12":"SWIR2"}
        vals = img.select(bandas).reduceRegion(
            reducer=ee.Reducer.mean(),
            geometry=punto.buffer(30),
            scale=10,
            maxPixels=1e6
        ).getInfo()
        return {nombres.get(b, b): (vals.get(b, 0) or 0) / 10000.0
                for b in bandas}
    except Exception:
        return None


def obtener_analisis_cuenca_gee(bbox, geojson_poligono=None):
    """
    Análisis integrado de cuenca usando datasets GEE premium:
    - JRC Global Surface Water: estadísticas de ocurrencia histórica de agua
    - ESA WorldCover 2021: distribución de uso de suelo en el área
    Retorna dict con estadísticas listas para mostrar.
    """
    if not GEE_OK:
        return {}
    try:
        lon_min, lat_min, lon_max, lat_max = bbox
        geom = (ee.Geometry(geojson_poligono, opt_geodesic=False)
                if geojson_poligono else
                ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max]))
        resultado = {}

        # ── JRC Global Surface Water ──────────────────────────────────────────
        try:
            jrc = ee.Image("JRC/GSW1_4/GlobalSurfaceWater").clip(geom)
            occ  = jrc.select("occurrence")
            seas = jrc.select("seasonality")
            stats_occ = occ.reduceRegion(
                reducer=ee.Reducer.mean().combine(ee.Reducer.max(), sharedInputs=True),
                geometry=geom, scale=30, maxPixels=1e8).getInfo()
            resultado["jrc_ocurrencia_media"] = round(stats_occ.get("occurrence_mean", 0) or 0, 1)
            resultado["jrc_ocurrencia_max"]   = round(stats_occ.get("occurrence_max", 0) or 0, 1)
            stats_seas = seas.reduceRegion(
                reducer=ee.Reducer.mean(), geometry=geom, scale=30, maxPixels=1e8).getInfo()
            resultado["jrc_estacionalidad"]   = round(stats_seas.get("seasonality_mean", 0) or 0, 1)
        except Exception:
            pass

        # ── ESA WorldCover 2021 ───────────────────────────────────────────────
        try:
            wc = ee.ImageCollection("ESA/WorldCover/v200").first().clip(geom)
            hist = wc.reduceRegion(
                reducer=ee.Reducer.frequencyHistogram(),
                geometry=geom, scale=10, maxPixels=1e9).getInfo()
            raw = hist.get("Map", {})
            total = sum(raw.values()) if raw else 1
            # Claves = código de clase WorldCover; el nombre se traduce al mostrarlo
            lulc_pct = {
                int(k): round(v / total * 100, 1)
                for k, v in raw.items() if v > 0
            }
            lulc_ordenado = dict(sorted(lulc_pct.items(), key=lambda x: -x[1]))
            resultado["lulc"] = lulc_ordenado
        except Exception:
            pass

        return resultado
    except Exception:
        return {}


def generar_gif_animacion(param_key, fechas_lista, wmask_gdf, bounds, resolucion_gif=120):
    """
    Genera un GIF animado mostrando la evolución espacial de un parámetro
    fisicoquímico o índice espectral a lo largo de las fechas seleccionadas.

    param_key: clave del parámetro (ej. 'P_TOT') o índice ('NDVI', etc.)
    fechas_lista: lista de fechas en formato 'M/D/YYYY' (de FECHAS_CAMPO)
    Retorna: (BytesIO del GIF, n_frames_generados) o (None, 0) si falla
    """
    es_param_fisico = param_key in PARAMS
    es_indice = param_key in INDICES_VIZ and param_key != "RGB"

    if not es_param_fisico and not es_indice:
        return None, 0

    lon_min, lat_min, lon_max, lat_max = bounds
    RES_G = resolucion_gif
    lon_vec_g = np.linspace(lon_min, lon_max, RES_G)
    lat_vec_g = np.linspace(lat_min, lat_max, RES_G)
    lon_grid_g, lat_grid_g = np.meshgrid(lon_vec_g, lat_vec_g)
    pts_grid_g = np.column_stack([lon_grid_g.ravel(), lat_grid_g.ravel()])
    extent_g = [lon_min, lon_max, lat_min, lat_max]

    union_geom_g = wmask_gdf.geometry.union_all()
    mask_flat_g = np.array([union_geom_g.contains(Point(x,y)) for x,y in pts_grid_g])
    mask_2d_g = mask_flat_g.reshape(RES_G, RES_G)

    puntos_uniq_g = sorted(COORDS.keys())
    lons_g = np.array([COORDS[p][0] for p in puntos_uniq_g])
    lats_g = np.array([COORDS[p][1] for p in puntos_uniq_g])
    pts_known_g = np.column_stack([lons_g, lats_g])

    frames = []
    fechas_validas = []

    # Determinar config visual (paleta, rango, label, unidad)
    if es_param_fisico:
        cfg = PARAMS[param_key]
        vmin_g, vmax_g = cfg["vmin"], cfg["vmax"]
        pal_g = cfg["pal"]
        label_g = cfg["label"]
        unidad_g = cfg["unidad"]
    else:
        cfg = INDICES_VIZ[param_key]
        vmin_g, vmax_g = cfg["vis"]["min"], cfg["vis"]["max"]
        pal_g = cfg["vis"]["palette"]
        label_g = cfg["nombre"]
        unidad_g = ""

    cmap_g = make_cmap(pal_g)

    for fecha_str in fechas_lista:
        fecha_dt_g = pd.to_datetime(fecha_str, format="%m/%d/%Y")
        df_fecha_g = df_global[df_global["target_date"] == fecha_dt_g]
        if len(df_fecha_g) == 0:
            continue

        if es_param_fisico:
            if param_key not in model_data["models"]:
                continue
            vals_g = []
            for p in puntos_uniq_g:
                fila_g = df_fecha_g[df_fecha_g["nombre"]==p]
                vals_g.append(float(fila_g[param_key].values[0]) if len(fila_g)>0 else np.nan)
            vals_g = np.array(vals_g)
        else:
            # Para indices espectrales: usar valores espectrales de banda si estan en CSV
            # Como fallback, usar distribución simulada según orden temporal (no ideal)
            # Mejor: omitir indices espectrales del GIF si no hay banda cruda por fecha
            continue

        ok_g = np.isfinite(vals_g)
        if ok_g.sum() < 3:
            continue

        try:
            rbf_g = RBFInterpolator(pts_known_g[ok_g], vals_g[ok_g],
                                    kernel="thin_plate_spline", smoothing=0.1)
            z_flat_g = rbf_g(pts_grid_g)
        except Exception:
            z_flat_g = griddata(pts_known_g[ok_g], vals_g[ok_g], pts_grid_g, method="nearest")

        z_2d_g = np.where(mask_2d_g, z_flat_g.reshape(RES_G, RES_G), np.nan)

        fig_g, ax_g = plt.subplots(figsize=(7, 5))
        fig_g.patch.set_facecolor("#0D1117")
        ax_g.set_facecolor("#161B22")

        im_g = ax_g.imshow(np.clip(z_2d_g, vmin_g, vmax_g), cmap=cmap_g,
                           vmin=vmin_g, vmax=vmax_g, extent=extent_g,
                           aspect="auto", interpolation="bilinear", origin="upper")
        wmask_gdf.boundary.plot(ax=ax_g, color="#2E8B8B", linewidth=1.2, alpha=0.8)

        for j, p in enumerate(puntos_uniq_g):
            lon_p, lat_p = COORDS[p]
            ax_g.scatter(lon_p, lat_p, c="white", s=45, zorder=5,
                        edgecolors="#0D1117", linewidths=0.5)

        cbar_g = plt.colorbar(im_g, ax=ax_g, fraction=0.035, pad=0.02)
        cbar_g.set_label(f"{label_g} ({unidad_g})" if unidad_g else label_g,
                         color="white", fontsize=9)
        plt.setp(plt.getp(cbar_g.ax.axes, "yticklabels"), color="white", fontsize=8)

        ax_g.set_title(f"{label_g}\n{fecha_dt_g.strftime('%d %b %Y')}",
                       color="white", fontsize=12, fontweight="bold")
        ax_g.tick_params(colors="#8EAAC8", labelsize=7)
        for sp in ax_g.spines.values(): sp.set_edgecolor("#2E8B8B44")

        plt.tight_layout()
        buf_frame = io.BytesIO()
        fig_g.savefig(buf_frame, dpi=110, facecolor="#0D1117")
        plt.close(fig_g)
        buf_frame.seek(0)
        frames.append(imageio.v2.imread(buf_frame))
        fechas_validas.append(fecha_str)

    if len(frames) < 2:
        return None, 0

    # Repetir el último frame para pausa visual al final del loop
    frames.append(frames[-1])
    frames.append(frames[-1])

    gif_buf = io.BytesIO()
    imageio.mimsave(gif_buf, frames, format="GIF", duration=0.9, loop=0)
    gif_buf.seek(0)

    return gif_buf, len(fechas_validas)


@st.cache_data(ttl=1800, show_spinner=False)
def obtener_url_descarga_tiff(_bbox, fecha_ini_str, fecha_fin_str, max_nubes, indice):
    """
    Genera una URL de descarga directa GeoTIFF para una banda/indice especifico
    de la mejor imagen Sentinel-2 encontrada en el rango de fechas.
    """
    if not GEE_OK:
        return None
    try:
        lon_min, lat_min, lon_max, lat_max = _bbox
        geom = ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])
        coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                  .filterBounds(geom)
                  .filterDate(fecha_ini_str, fecha_fin_str)
                  .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_nubes))
                  .sort("CLOUDY_PIXEL_PERCENTAGE"))
        if coll.size().getInfo() == 0:
            return None
        img = coll.sort("CLOUDY_PIXEL_PERCENTAGE", False).mosaic().clip(geom)

        if indice == "RGB":
            img_export = img.select(["B4","B3","B2"]).toFloat()
        else:
            img_export = calcular_indice_gee(img, indice).toFloat()

        url = img_export.getDownloadURL({
            "scale": 10,
            "region": geom,
            "format": "GEO_TIFF",
            "crs": "EPSG:4326",
        })
        return url
    except Exception:
        return None


def generar_gif_sentinel2(capa_key, bbox, fecha_ini, fecha_fin, max_nubes,
                          n_frames_max=8, wmask_gdf=None, lang="es"):
    """
    Genera un GIF animado a partir de imágenes Sentinel-2 reales (RGB o índice
    espectral), descargando una imagen representativa por cada sub-período
    dentro del rango de fechas elegido por el usuario.

    capa_key: "RGB", "NDVI", "NDWI", "MNDWI" o "NDTI"
    bbox: (lon_min, lat_min, lon_max, lat_max)
    fecha_ini, fecha_fin: objetos date
    Retorna: (BytesIO del GIF, n_frames_generados, lista_fechas_usadas) o (None, 0, [])
    """
    if not GEE_OK:
        return None, 0, []

    import requests as _requests
    from PIL import Image as PILImage

    try:
        lon_min, lat_min, lon_max, lat_max = bbox
        geom = ee.Geometry.Rectangle([lon_min, lat_min, lon_max, lat_max])

        dias_totales = (fecha_fin - fecha_ini).days
        if dias_totales < 1:
            return None, 0, []

        n_periodos = min(n_frames_max, max(2, dias_totales // 30 + 1))
        cortes = pd.date_range(fecha_ini, fecha_fin, periods=n_periodos + 1)

        cfg = INDICES_VIZ[capa_key]
        frames = []
        fechas_usadas = []

        for i in range(n_periodos):
            sub_ini = cortes[i].strftime("%Y-%m-%d")
            sub_fin = cortes[i+1].strftime("%Y-%m-%d")

            coll = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                      .filterBounds(geom)
                      .filterDate(sub_ini, sub_fin)
                      .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_nubes))
                      .sort("CLOUDY_PIXEL_PERCENTAGE"))

            if coll.size().getInfo() == 0:
                continue

            img_ref_gif  = coll.first()
            props        = img_ref_gif.getInfo().get("properties", {})
            fecha_real_str = props.get("PRODUCT_ID", "")[7:15]
            img = coll.sort("CLOUDY_PIXEL_PERCENTAGE", False).mosaic().clip(geom)
            try:
                fecha_legible = fecha_corta(pd.to_datetime(fecha_real_str, format="%Y%m%d"), lang)
            except Exception:
                fecha_legible = f"{sub_ini} – {sub_fin}"

            if capa_key == "RGB":
                img_vis = img
                vis_params = cfg["vis"]
            else:
                img_vis = calcular_indice_gee(img, capa_key)
                vis_params = cfg["vis"]

            thumb_url = img_vis.getThumbURL({
                **vis_params, "dimensions": 500, "format": "png", "region": geom,
            })
            resp = _requests.get(thumb_url, timeout=20)
            if resp.status_code != 200:
                continue

            base_img = PILImage.open(io.BytesIO(resp.content)).convert("RGB")

            # Anotar fecha sobre el frame con matplotlib para overlay consistente
            fig_f, ax_f = plt.subplots(figsize=(6, 5))
            fig_f.patch.set_facecolor("#0D1117")
            ax_f.set_facecolor("#0D1117")
            ax_f.imshow(base_img, extent=[lon_min, lon_max, lat_min, lat_max], aspect="auto")

            if wmask_gdf is not None:
                wmask_gdf.boundary.plot(ax=ax_f, color="#00FFCC", linewidth=1.3, alpha=0.85)

            ax_f.set_title(f"{get_indice_nombre(capa_key, lang, plain=True)}\n{fecha_legible}",
                           color="white", fontsize=12, fontweight="bold")
            ax_f.set_xticks([]); ax_f.set_yticks([])
            for sp in ax_f.spines.values(): sp.set_edgecolor("#2E8B8B44")

            plt.tight_layout()
            buf_frame = io.BytesIO()
            fig_f.savefig(buf_frame, dpi=100, facecolor="#0D1117")
            plt.close(fig_f)
            buf_frame.seek(0)

            frames.append(PILImage.open(buf_frame).convert("RGB"))
            fechas_usadas.append(fecha_legible)

        if len(frames) < 2:
            return None, 0, []

        w0, h0 = frames[0].size
        frames = [f.resize((w0, h0)) for f in frames]

        buf_gif = io.BytesIO()
        frames[0].save(
            buf_gif, format="GIF", save_all=True,
            append_images=frames[1:], duration=1000,
            loop=0, optimize=True,
        )
        buf_gif.seek(0)
        return buf_gif, len(frames), fechas_usadas

    except Exception:
        return None, 0, []


def build_folium_map_s2(wmask_gdf, coords_dict, bbox, tile_urls=None, height=460):
    lon_min, lat_min, lon_max, lat_max = bbox
    cx, cy = (lon_min+lon_max)/2, (lat_min+lat_max)/2

    # location/zoom_start son solo un punto de partida; fit_bounds() (al final)
    # es lo que realmente encuadra el área sin importar su tamaño o ubicación
    # en el mundo — funciona igual de bien para un río chico que para un
    # municipio o una cuenca completa.
    m = folium.Map(location=[cy, cx], zoom_start=12, tiles=None,
                   width="100%", height=height)

    tile_urls = tile_urls or {}

    if "RGB" in tile_urls:
        folium.TileLayer(tiles=tile_urls["RGB"], attr="GEE — Sentinel-2 SR",
                         name=get_indice_nombre("RGB", LANG, plain=True), overlay=False,
                         control=True, show=True).add_to(m)

    for idx_name in ["NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI","LST"]:
        if idx_name in tile_urls:
            cfg = INDICES_VIZ[idx_name]
            folium.TileLayer(tiles=tile_urls[idx_name], attr="GEE — Sentinel-2 SR",
                             name=get_indice_nombre(idx_name, LANG, plain=True), overlay=False,
                             control=True, show=False).add_to(m)
    if "JRC" in tile_urls:
        folium.TileLayer(tiles=tile_urls["JRC"], attr="JRC Global Surface Water 1984-2021",
                         name=t("capa_jrc", LANG),
                         overlay=True, control=True, show=False).add_to(m)
    if "WorldCover" in tile_urls:
        folium.TileLayer(tiles=tile_urls["WorldCover"], attr="ESA WorldCover 2021",
                         name=t("capa_worldcover", LANG),
                         overlay=True, control=True, show=False).add_to(m)

    folium.TileLayer(
        tiles="https://server.arcgisonline.com/ArcGIS/rest/services/"
              "World_Imagery/MapServer/tile/{z}/{y}/{x}",
        attr="Esri World Imagery", name=t("capa_esri", LANG),
        overlay=False, control=True, show=(not tile_urls)).add_to(m)

    folium.TileLayer(tiles="OpenStreetMap", name="OpenStreetMap",
                     overlay=False, control=True, show=False).add_to(m)

    folium.GeoJson(
        wmask_gdf.__geo_interface__, name=t("capa_area_estudio", LANG),
        style_function=lambda x: {"fillColor":"#2E8B8B","color":"#00FFCC",
                                  "weight":2.5,"fillOpacity":0.10}).add_to(m)

    # Puntos de muestreo: solo se dibujan si caen dentro (o cerca) del bbox
    # del área de estudio. Si el usuario sube un wmask de otra parte del
    # mundo, los 7 puntos del Río Pesquería simplemente no aparecen.
    margen = max((lon_max - lon_min), (lat_max - lat_min)) * 0.5
    for j,(nombre,(lon,lat)) in enumerate(coords_dict.items()):
        dentro = (lon_min - margen <= lon <= lon_max + margen and
                 lat_min - margen <= lat <= lat_max + margen)
        if not dentro:
            continue
        folium.CircleMarker(
            location=[lat,lon], radius=8, color="#FFD700",
            fill=True, fill_color="#FFD700", fill_opacity=0.9, weight=2,
            popup=folium.Popup(f"<b>{_punto_lbl(nombre)}</b><br>Lon:{lon:.5f}°<br>Lat:{lat:.5f}°", max_width=150),
            tooltip=f"P{j+1} — {_punto_lbl(nombre)}").add_to(m)
        folium.Marker(
            location=[lat+0.0015, lon+0.001],
            icon=folium.DivIcon(
                html=f'<div style="font-size:10px;font-weight:bold;color:white;'
                     f'text-shadow:1px 1px 2px black">P{j+1}</div>',
                icon_size=(25,15), icon_anchor=(0,0))).add_to(m)

    # Encuadre robusto: ajusta el mapa exactamente a los límites del wmask
    # con un pequeño padding, sin importar el tamaño del área (metros o
    # cientos de kilómetros).
    m.fit_bounds([[lat_min, lon_min], [lat_max, lon_max]], padding=(20, 20))

    # ── Layer-control styling inyectado directo al iframe de Folium ──────────
    _lc_css = folium.Element("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
.leaflet-control-layers{
  background:rgba(2,6,14,.97)!important;
  border:1px solid rgba(255,255,255,.10)!important;
  border-radius:6px!important;
  box-shadow:0 8px 32px rgba(0,0,0,.85),inset 0 1px 0 rgba(255,255,255,.05)!important;
  min-width:218px!important;
  overflow:hidden!important;
  font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif!important;
  position:relative!important;
}
.leaflet-control-layers::before{
  content:'';display:block;height:2px;
  background:linear-gradient(90deg,rgba(34,211,238,.75),rgba(14,165,233,.35),transparent);
  position:absolute;top:0;left:0;right:0;z-index:10;pointer-events:none;
}
.leaflet-control-layers-toggle{
  background:rgba(2,6,14,.97)!important;
  border:1px solid rgba(255,255,255,.10)!important;
  border-radius:6px!important;width:36px!important;height:36px!important;
}
.leaflet-control-layers-list{
  padding:14px 15px 15px!important;margin-top:2px!important;
}
.layer-section-label{
  font-size:9px!important;font-weight:700!important;
  letter-spacing:.17em!important;text-transform:uppercase!important;
  color:rgba(34,211,238,.5)!important;
  margin:8px 0 5px!important;padding-bottom:5px!important;
  border-bottom:1px solid rgba(255,255,255,.06)!important;
  display:flex!important;align-items:center!important;gap:6px!important;
}
.layer-section-label::before{
  content:'';display:inline-block;width:2px;height:9px;
  background:rgba(34,211,238,.65);border-radius:1px;flex-shrink:0;
}
.layer-section-label:first-child{margin-top:0!important}
.leaflet-control-layers label{
  display:flex!important;align-items:center!important;gap:8px!important;
  padding:4px 0!important;cursor:pointer!important;
  color:rgba(255,255,255,.72)!important;
  font-size:12.5px!important;font-weight:400!important;line-height:1.45!important;
  font-family:'Inter',-apple-system,sans-serif!important;
  transition:color .14s!important;
}
.leaflet-control-layers label:hover{color:rgba(255,255,255,.96)!important}
.leaflet-control-layers label input[type=radio],
.leaflet-control-layers label input[type=checkbox]{
  accent-color:#22D3EE!important;width:13px!important;height:13px!important;
  cursor:pointer!important;flex-shrink:0!important;margin:0!important;
}
.leaflet-control-layers-separator{
  border:none!important;
  border-top:1px solid rgba(255,255,255,.07)!important;
  margin:5px 0!important;
}
.leaflet-control-layers-list::-webkit-scrollbar{width:3px}
.leaflet-control-layers-list::-webkit-scrollbar-thumb{
  background:rgba(34,211,238,.3);border-radius:2px}
</style>
<script>
(function(){
  function addSectionLabels(){
    var base=document.querySelector('.leaflet-control-layers-base');
    var overlay=document.querySelector('.leaflet-control-layers-overlays');
    if(base&&!base.querySelector('.layer-section-label')){
      var lbl=document.createElement('div');
      lbl.className='layer-section-label';lbl.textContent=__LBL_BASE__;
      base.insertBefore(lbl,base.firstChild);
    }
    if(overlay&&!overlay.querySelector('.layer-section-label')){
      var lbl2=document.createElement('div');
      lbl2.className='layer-section-label';lbl2.textContent=__LBL_OVERLAY__;
      overlay.insertBefore(lbl2,overlay.firstChild);
    }
  }
  if(document.readyState==='loading'){
    document.addEventListener('DOMContentLoaded',function(){setTimeout(addSectionLabels,400)});
  } else { setTimeout(addSectionLabels,400); }
})();
</script>
""".replace("__LBL_BASE__", json.dumps(t("capas_grupo_visualizacion", LANG)))
   .replace("__LBL_OVERLAY__", json.dumps(t("capas_grupo_analisis", LANG))))
    m.get_root().html.add_child(_lc_css)
    folium.LayerControl(position="topright", collapsed=False).add_to(m)
    return m



# ── HEADER ────────────────────────────────────────────────────────────────────
logo_u = f'<img class="hdr-logo-img" src="data:image/png;base64,{UANL_B64}">' if UANL_B64 else "<span style='color:#8EAAC8'>UANL</span>"
logo_f = f'<img class="hdr-logo-img" src="data:image/png;base64,{FIC_B64}">'  if FIC_B64  else ""
logo_g = f'<img class="hdr-logo-img" src="data:image/png;base64,{GEO_B64}">'  if GEO_B64  else ""

_hero_css = """<style>
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@300;400;500;600;700&family=Source+Serif+4:ital,opsz,wght@1,8..60,400;1,8..60,500&family=JetBrains+Mono:wght@400;500&display=swap');

*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}

body{
  font-family:'Poppins',system-ui,sans-serif;
  background:#020A14;
  height:100vh;
  overflow:hidden;
  color:#fff;
}

.bg-wrap{position:fixed;inset:0;z-index:0}

.bg-base{
  position:absolute;inset:0;
  background:#020A14;
}

.bg-aurora{
  position:absolute;inset:-40%;
  background:
    radial-gradient(ellipse 70% 55% at 18% 48%,rgba(14,165,233,.24) 0%,transparent 55%),
    radial-gradient(ellipse 65% 70% at 82% 18%,rgba(34,211,238,.17) 0%,transparent 50%),
    radial-gradient(ellipse 55% 50% at 52% 86%,rgba(20,184,166,.14) 0%,transparent 50%),
    radial-gradient(ellipse 38% 38% at 68% 58%,rgba(56,189,248,.09) 0%,transparent 50%);
  animation:aurora 22s ease-in-out infinite alternate;
}

.bg-grid{
  position:absolute;inset:0;
  background-image:
    linear-gradient(rgba(34,211,238,.05) 1px,transparent 1px),
    linear-gradient(90deg,rgba(34,211,238,.05) 1px,transparent 1px);
  background-size:55px 55px;
}

.bg-scan{
  position:absolute;left:0;right:0;height:1.5px;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.7) 40%,rgba(255,255,255,.9) 50%,rgba(34,211,238,.7) 60%,transparent);
  animation:scanLine 10s linear infinite;
  opacity:0;
}

@keyframes aurora{
  0%{transform:scale(1) translate(0,0);opacity:.85}
  33%{transform:scale(1.05) translate(2%,-2.5%)}
  66%{transform:scale(.97) translate(-2.5%,2%);opacity:1}
  100%{transform:scale(1.03) translate(1%,-1%);opacity:.88}
}

@keyframes scanLine{
  0%{top:0;opacity:0} 3%{opacity:.9} 96%{opacity:.9} 100%{top:100vh;opacity:0}
}

@keyframes fadeUp{
  from{opacity:0;transform:translateY(16px)}
  to{opacity:1;transform:translateY(0)}
}

@keyframes blink{
  0%,100%{opacity:1;box-shadow:0 0 8px #10B981,0 0 16px rgba(16,185,129,.3)}
  50%{opacity:.15;box-shadow:none}
}

@keyframes floatOrb{
  0%,100%{transform:translate(0,0) scale(1)}
  33%{transform:translate(20px,-18px) scale(1.06)}
  66%{transform:translate(-15px,14px) scale(.95)}
}

/* ── LAYOUT ── */
.hero{
  position:relative;z-index:10;
  display:flex;height:100%;min-height:540px;
  overflow:hidden;
}

/* ── LIQUID GLASS LIGHT ── */
.lg{
  position:relative;overflow:hidden;
  background:rgba(255,255,255,.01);
  background-blend-mode:luminosity;
  backdrop-filter:blur(4px);
  -webkit-backdrop-filter:blur(4px);
  box-shadow:inset 0 1px 1px rgba(255,255,255,.1);
}

.lg::before{
  content:'';position:absolute;inset:0;
  padding:1.4px;
  background:linear-gradient(180deg,
    rgba(255,255,255,.45) 0%,rgba(255,255,255,.15) 20%,
    transparent 40%,transparent 60%,
    rgba(255,255,255,.15) 80%,rgba(255,255,255,.45) 100%);
  -webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);
  -webkit-mask-composite:xor;
  mask-composite:exclude;
  border-radius:inherit;
  pointer-events:none;
}

/* ── LIQUID GLASS STRONG ── */
.lg-s{
  position:relative;overflow:hidden;
  background:rgba(255,255,255,.015);
  background-blend-mode:luminosity;
  backdrop-filter:blur(50px);
  -webkit-backdrop-filter:blur(50px);
  box-shadow:4px 4px 4px rgba(0,0,0,.05),inset 0 1px 1px rgba(255,255,255,.15);
}

.lg-s::before{
  content:'';position:absolute;inset:0;
  padding:1.4px;
  background:linear-gradient(180deg,
    rgba(255,255,255,.5) 0%,rgba(255,255,255,.2) 20%,
    transparent 40%,transparent 60%,
    rgba(255,255,255,.2) 80%,rgba(255,255,255,.5) 100%);
  -webkit-mask:linear-gradient(#fff 0 0) content-box,linear-gradient(#fff 0 0);
  -webkit-mask-composite:xor;
  mask-composite:exclude;
  border-radius:inherit;
  pointer-events:none;
}

/* ── LEFT PANEL ── */
.panel-l{
  flex:1 1 100%;
  position:relative;
  padding:20px;
  overflow:visible;
}

.panel-glass{
  position:absolute;inset:16px;
  border-radius:28px;
}

.left-inner{
  position:relative;z-index:2;
  height:100%;
  display:flex;flex-direction:column;
  padding:26px 30px 22px;
}

/* floating orbs inside left panel */
.orb{
  position:absolute;border-radius:50%;
  pointer-events:none;filter:blur(50px);
}
.orb1{
  width:280px;height:280px;top:-90px;right:-40px;
  background:radial-gradient(circle,rgba(14,165,233,.22) 0%,transparent 70%);
  animation:floatOrb 12s ease-in-out infinite;
}
.orb2{
  width:200px;height:200px;bottom:-60px;left:20%;
  background:radial-gradient(circle,rgba(34,211,238,.16) 0%,transparent 70%);
  animation:floatOrb 8s ease-in-out infinite reverse;
}
.orb3{
  width:160px;height:160px;top:10px;left:5%;
  background:radial-gradient(circle,rgba(20,184,166,.12) 0%,transparent 70%);
  animation:floatOrb 15s ease-in-out infinite;
}

/* one-shot scan on left panel */
.panel-l-scan{
  position:absolute;left:16px;right:16px;height:1.5px;top:16px;
  border-radius:28px 28px 0 0;
  background:linear-gradient(90deg,transparent,rgba(34,211,238,.8) 40%,rgba(255,255,255,.95) 50%,rgba(34,211,238,.8) 60%,transparent);
  animation:scanLine 2.5s ease-out .3s forwards;
  opacity:0;
}

/* NAV */
.nav{
  display:flex;align-items:center;
  justify-content:space-between;
  flex-shrink:0;margin-bottom:4px;
  flex-wrap:nowrap;gap:8px;
}

.brand{display:flex;align-items:center;gap:10px;min-width:0;flex:1}

.brand-logos{
  display:flex;align-items:center;gap:6px;flex-wrap:nowrap;
}

.brand-logos img{height:28px;object-fit:contain;opacity:.9;flex-shrink:0}
.brand-sep{width:1px;height:22px;background:rgba(255,255,255,.12);flex-shrink:0}
.brand-meta{font-family:'JetBrains Mono',monospace;font-size:.58rem;color:rgba(255,255,255,.35);letter-spacing:.06em;white-space:nowrap;padding-left:10px;border-left:1px solid rgba(255,255,255,.08);margin-left:4px}

.live-badge{
  display:flex;align-items:center;gap:7px;
  padding:7px 16px;border-radius:40px;
  font-size:.68rem;font-weight:500;
  color:rgba(255,255,255,.7);letter-spacing:.1em;
}

.live-dot{
  width:6px;height:6px;border-radius:50%;
  background:#10B981;flex-shrink:0;
  animation:blink 2.2s ease infinite;
}

/* HERO CENTER */
.hero-center{
  flex:1;display:flex;flex-direction:column;
  justify-content:center;gap:18px;
  padding:20px 0;
  animation:fadeUp .7s ease forwards;
}

.eyebrow{
  font-family:'JetBrains Mono',monospace;
  font-size:.58rem;letter-spacing:.2em;text-transform:uppercase;
  color:rgba(34,211,238,.65);
}

.hero-h1{
  font-size:clamp(2.4rem,5.5vw,4.8rem);
  font-weight:500;line-height:1.08;letter-spacing:-.04em;
  color:rgba(255,255,255,.95);
  max-width:720px;
}

.hero-h1 em{
  font-family:inherit;
  font-style:normal;font-weight:300;
  font-size:.52em;
  color:rgba(255,255,255,.55);
  display:block;margin-top:.3em;letter-spacing:-.01em;
}

.hero-sub{
  font-family:'JetBrains Mono',monospace;
  font-size:.72rem;color:rgba(255,255,255,.45);
  line-height:1.7;max-width:520px;
}

/* CTA */
.cta-row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}

.cta-btn{
  display:inline-flex;align-items:center;gap:10px;
  padding:11px 22px;border-radius:40px;
  font-size:.78rem;font-weight:600;color:#fff;
  cursor:pointer;transition:transform .3s ease;
  border:none;font-family:'Poppins',sans-serif;
  background:none;
}

.cta-btn:hover{transform:scale(1.05)}
.cta-btn:active{transform:scale(.95)}

.cta-ic{
  width:28px;height:28px;border-radius:50%;
  background:rgba(255,255,255,.15);
  display:flex;align-items:center;justify-content:center;
  font-size:.85rem;
}

/* PILLS */
.pills{display:flex;flex-wrap:wrap;gap:7px}

.pill{
  padding:5px 14px;border-radius:40px;
  font-size:.68rem;color:rgba(255,255,255,.72);
}

/* BOTTOM */
.bottom{
  border-top:1px solid rgba(255,255,255,.07);
  padding-top:15px;flex-shrink:0;
}

.q-label{
  font-size:.56rem;letter-spacing:.2em;text-transform:uppercase;
  color:rgba(255,255,255,.36);margin-bottom:7px;
}

.q-text{
  font-size:.78rem;color:rgba(255,255,255,.62);line-height:1.65;
}

.q-text em{
  font-family:'Source Serif 4',Georgia,serif;
  font-style:italic;color:rgba(255,255,255,.42);
}

.q-author{display:flex;align-items:center;gap:12px;margin-top:9px}

.ql{flex:1;height:1px;background:rgba(255,255,255,.1)}

.qname{
  font-size:.56rem;letter-spacing:.14em;text-transform:uppercase;
  color:rgba(255,255,255,.32);flex-shrink:0;
}

/* ── RIGHT PANEL ── */
.panel-r{
  flex:1;display:flex;flex-direction:column;gap:10px;
  padding:20px 20px 20px 0;
  animation:fadeUp .85s ease .12s both;
}

.r-top{
  display:flex;align-items:center;
  justify-content:space-between;flex-shrink:0;
}

.band-pill{
  display:flex;align-items:center;gap:5px;
  padding:8px 14px;border-radius:40px;
}

.band-tag{
  font-family:'JetBrains Mono',monospace;
  font-size:.63rem;font-weight:500;
  color:rgba(255,255,255,.65);
  padding:3px 8px;border-radius:6px;
  background:rgba(255,255,255,.06);
}

.arr{font-size:.75rem;color:rgba(255,255,255,.38);margin-left:2px}

.sparkle{
  width:36px;height:36px;border-radius:50%;
  display:flex;align-items:center;justify-content:center;
  font-size:.95rem;cursor:pointer;
  transition:transform .2s;
}

.sparkle:hover{transform:scale(1.1)}

/* COMMUNITY CARD */
.comm{
  border-radius:18px;padding:16px 18px;flex-shrink:0;
}

.comm-t{font-size:.78rem;font-weight:600;color:rgba(255,255,255,.9);margin-bottom:5px}
.comm-d{font-size:.66rem;color:rgba(255,255,255,.46);line-height:1.55}

/* FEATURE SECTION */
.feat-outer{
  flex:1;border-radius:26px;padding:12px;
  display:flex;flex-direction:column;gap:8px;min-height:0;
}

.feat-row{display:flex;gap:8px;flex:0 0 auto}

.feat-card{
  flex:1;border-radius:18px;padding:14px;
  display:flex;flex-direction:column;gap:8px;
  transition:transform .25s;
}

.feat-card:hover{transform:scale(1.02)}

.feat-ic{
  width:32px;height:32px;border-radius:10px;
  background:rgba(255,255,255,.07);
  display:flex;align-items:center;justify-content:center;
  font-size:.85rem;
}

.feat-t{font-size:.74rem;font-weight:600;color:rgba(255,255,255,.88)}
.feat-s{font-family:'JetBrains Mono',monospace;font-size:.58rem;color:rgba(255,255,255,.4)}

.feat-bot{
  border-radius:18px;padding:13px 16px;
  display:flex;align-items:center;gap:13px;flex:1;
  transition:transform .25s;
}

.feat-bot:hover{transform:scale(1.01)}

.thumb{
  width:52px;height:46px;border-radius:12px;
  background:linear-gradient(135deg,rgba(14,165,233,.3),rgba(34,211,238,.18));
  display:flex;align-items:center;justify-content:center;
  font-size:1.3rem;flex-shrink:0;
}

.bt{font-size:.76rem;font-weight:600;color:rgba(255,255,255,.9);margin-bottom:3px}
.bs{font-family:'JetBrains Mono',monospace;font-size:.58rem;color:rgba(255,255,255,.4);line-height:1.55}

.plus{
  margin-left:auto;width:28px;height:28px;border-radius:50%;
  background:rgba(255,255,255,.07);
  display:flex;align-items:center;justify-content:center;
  color:rgba(255,255,255,.55);font-size:.9rem;cursor:pointer;
  transition:all .2s;flex-shrink:0;
}

/* ── GLOBE NASA TEXTURE ── */
.globe-wrap{
  position:absolute;right:20px;top:50%;transform:translateY(-50%);
  width:360px;height:360px;pointer-events:none;z-index:1;
}
/* atmosphere outer glow */
.globe-atmo{
  position:absolute;inset:-18px;border-radius:50%;
  background:radial-gradient(circle at 50% 50%,
    transparent 42%,
    rgba(56,189,248,.06) 50%,
    rgba(14,165,233,.14) 56%,
    rgba(14,165,233,.08) 62%,
    transparent 70%);
  pointer-events:none;
}
/* orbit rings */
.globe-orbit{
  position:absolute;inset:-22px;border-radius:50%;
  border:1px solid rgba(34,211,238,.1);
  animation:orbitSpin 18s linear infinite;
}
.globe-orbit::before{
  content:'';position:absolute;width:7px;height:7px;border-radius:50%;
  background:#0EA5E9;top:-3.5px;left:50%;transform:translateX(-50%);
  box-shadow:0 0 10px rgba(14,165,233,.9);
}
.globe-orbit2{
  position:absolute;inset:-42px;border-radius:50%;
  border:1px solid rgba(14,165,233,.06);
  animation:orbitSpin 34s linear infinite reverse;
}
.globe-orbit2::before{
  content:'';position:absolute;width:5px;height:5px;border-radius:50%;
  background:#14B8A6;bottom:-2.5px;right:18%;
  box-shadow:0 0 8px rgba(20,184,166,.9);
}
/* sphere clip */
.globe{
  width:100%;height:100%;border-radius:50%;
  overflow:hidden;position:relative;
  box-shadow:
    0 0 0 1.5px rgba(34,211,238,.15),
    0 0 50px rgba(14,165,233,.2),
    0 0 100px rgba(14,165,233,.08),
    inset -30px 0 60px rgba(0,0,0,.55),
    inset 10px 0 30px rgba(255,255,255,.04);
}
/* rotating earth texture */
.globe-texture{
  position:absolute;
  top:0;left:0;
  width:200%;height:100%;
  background-image:url('https://upload.wikimedia.org/wikipedia/commons/thumb/2/23/Blue_Marble_2002.png/1280px-Blue_Marble_2002.png');
  background-size:50% 100%;
  background-repeat:repeat-x;
  animation:earthSpin 28s linear infinite;
  filter:saturate(1.1) brightness(.88);
}
/* sphere shading overlay — simula curvatura 3D */
.globe-shade{
  position:absolute;inset:0;border-radius:50%;
  background:
    radial-gradient(circle at 30% 35%, rgba(255,255,255,.06) 0%, transparent 45%),
    radial-gradient(circle at 72% 65%, rgba(0,0,0,.5) 0%, transparent 55%),
    radial-gradient(circle at 50% 50%, transparent 40%, rgba(0,0,0,.55) 100%);
  pointer-events:none;
}
/* atmosphere rim on sphere */
.globe-rim{
  position:absolute;inset:0;border-radius:50%;
  background:radial-gradient(circle at 50% 50%,
    transparent 62%,
    rgba(56,189,248,.12) 72%,
    rgba(14,165,233,.22) 80%,
    rgba(14,165,233,.08) 88%,
    transparent 94%);
  pointer-events:none;
}
/* clouds layer */
.globe-clouds{
  position:absolute;top:0;left:0;width:200%;height:100%;
  background-image:url('https://upload.wikimedia.org/wikipedia/commons/thumb/b/ba/The_earth_at_night.jpg/1280px-The_earth_at_night.jpg');
  background-size:50% 100%;background-repeat:repeat-x;
  opacity:.0;
}
/* location pin */
.globe-pin{
  position:absolute;width:9px;height:9px;border-radius:50%;
  background:#22D3EE;top:39%;left:42%;
  box-shadow:0 0 0 3px rgba(34,211,238,.3),0 0 14px rgba(34,211,238,.7);
  animation:pinPulse 2.5s ease-in-out infinite;z-index:2;
}
.globe-pin::after{
  content:'';position:absolute;bottom:100%;left:50%;transform:translateX(-50%);
  width:1px;height:20px;background:linear-gradient(to top,rgba(34,211,238,.8),transparent);
}
@keyframes earthSpin{from{background-position:0 0}to{background-position:-50% 0}}
@keyframes orbitSpin{from{transform:rotate(0deg)}to{transform:rotate(360deg)}}
@keyframes pinPulse{
  0%,100%{box-shadow:0 0 0 3px rgba(34,211,238,.3),0 0 14px rgba(34,211,238,.7)}
  50%{box-shadow:0 0 0 7px rgba(34,211,238,.1),0 0 22px rgba(34,211,238,.9)}
}

.plus:hover{background:rgba(255,255,255,.15);color:#fff}
</style>"""

_title = t("app_title", LANG)
_sub   = t("app_subtitle", LANG)

_hero_body = f"""<div class="bg-wrap">
<div class="bg-base"></div><div class="bg-aurora"></div><div class="bg-grid"></div><div class="bg-scan"></div>
</div>
<div class="hero">
<div class="panel-l">
<div class="panel-glass lg-s"></div>
<div class="panel-l-scan"></div>
<div class="orb orb1"></div><div class="orb orb2"></div><div class="orb orb3"></div>
<div class="left-inner">
<nav class="nav">
<div class="brand">
<div class="brand-logos">{logo_u}<div class="brand-sep"></div>{logo_f}<div class="brand-sep"></div>{logo_g}</div>
<div class="brand-meta">UANL &middot; Geom&aacute;tica &middot; NL, M&eacute;xico</div>
</div>
<div class="live-badge lg" style="border-radius:40px"><div class="live-dot"></div>GEE</div>
</nav>
<div class="hero-center">
<div class="eyebrow">{t("hero_eyebrow", LANG)}</div>
<h1 class="hero-h1">{_title}<br><em>{_sub}</em></h1>
<p class="hero-sub">Sentinel-2 SR Harmonized &middot; 10 m &middot; EPSG:4326<br>{t("hero_sub2", LANG)}</p>
<div class="cta-row">
<button class="cta-btn lg-s" style="border-radius:40px" onclick="
  var btn=this;
  btn.style.transform='scale(0.95)';
  btn.style.opacity='0.7';
  setTimeout(function(){{
    btn.style.transition='transform 0.3s,opacity 0.3s';
    btn.style.transform='scale(1)';
    btn.style.opacity='1';
  }},200);
  try{{window.parent.scrollBy({{top:620,behavior:'smooth'}})}}catch(e){{}}
  try{{window.top.scrollBy({{top:620,behavior:'smooth'}})}}catch(e){{}}
"><span class="cta-ic">&#8594;</span>{t("hero_btn", LANG)}</button>
</div>
<div class="pills">
<span class="pill lg" style="border-radius:40px">Sentinel-2 SR</span>
<span class="pill lg" style="border-radius:40px">{t("hero_pill_calidad", LANG)}</span>
<span class="pill lg" style="border-radius:40px">{t("hero_pill_indices", LANG)}</span>
<span class="pill lg" style="border-radius:40px">Random Forest</span>
</div>
</div>
<div class="bottom">
<div class="q-label">{t("hero_qlabel", LANG)}</div>
<div class="q-text"><em>{t("hero_qtext_em", LANG)}</em> {t("hero_qtext_rest", LANG)}</div>
<div class="q-author"><div class="ql"></div><div class="qname">SENTINEL-2 SR &middot; GEE CLOUD API &middot; RANDOM FOREST</div><div class="ql"></div></div>
</div>
</div>

<!-- GLOBE NASA -->
<div class="globe-wrap">
  <div class="globe-atmo"></div>
  <div class="globe-orbit2"></div>
  <div class="globe-orbit"></div>
  <div class="globe">
    <div class="globe-texture"></div>
    <div class="globe-shade"></div>
    <div class="globe-rim"></div>
    <div class="globe-pin"></div>
  </div>
</div>
</div>
</div>
</div>
</div>"""

components.html(
    f"<!DOCTYPE html><html><head><meta charset='utf-8'>{_hero_css}</head><body>{_hero_body}</body></html>",
    height=800,
    scrolling=False
)


if model_data is None:
    st.error(f'{t("error_modelo", LANG)} {_model_err}')
    st.stop()
if df_global is None:
    st.error(t("error_csv", LANG)); st.stop()

_gee_dot  = '<span class="status-dot-ok"></span>'  if GEE_OK else '<span class="status-dot-warn"></span>'
_gee_txt  = t("gee_activo", LANG) if GEE_OK else t("gee_no_disponible", LANG)
_mod_txt  = t("modelo_cargado", LANG)
st.markdown(f"""<div class="status-row">
  <div class="status-item"><span class="status-dot-ok"></span><span><b>RF v3</b> {_mod_txt}</span></div>
  <div class="status-sep"></div>
  <div class="status-item">{_gee_dot}<span><b>GEE</b> {_gee_txt}</span></div>
  <div class="status-sep"></div>
  <div class="status-item"><span class="status-dot-ok"></span><span><b>Sentinel-2</b> SR Harmonized · 10 m</span></div>
  <div class="status-sep"></div>
  <div class="status-item"><span class="status-dot-ok"></span><span><b>19</b> {t("status_campanas", LANG)} · <b>7</b> {t("status_puntos", LANG)} · EPSG:4326</span></div>
  <div class="status-badge">{t("status_sistema_activo", LANG)}</div>
</div>""", unsafe_allow_html=True)

# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    # ── Stepper de progreso ───────────────────────────────────────────────────
    _step1_done = st.session_state.get("_stepper_wmask", False)
    _step2_done = st.session_state.get("_stepper_config", False)
    _step3_done = st.session_state.get("_stepper_maps", False)
    def _sp(num, label, done, active):
        dot_bg  = "#22D3EE" if done else ("#0EA5E9" if active else "rgba(255,255,255,0.08)")
        dot_col = "#020A14" if (done or active) else "#4B5563"
        lbl_col = "#22D3EE" if done else ("#E2F8FF" if active else "#4B5563")
        check   = "✓" if done else str(num)
        return (f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:8px">'
                f'<div style="width:24px;height:24px;border-radius:50%;background:{dot_bg};'
                f'display:flex;align-items:center;justify-content:center;font-size:11px;'
                f'font-weight:700;color:{dot_col};flex-shrink:0">{check}</div>'
                f'<span style="font-size:11px;color:{lbl_col};font-weight:{"600" if active else "400"}">'
                f'{label}</span></div>')
    st.markdown(
        '<div style="background:rgba(34,211,238,0.04);border:1px solid rgba(34,211,238,0.12);'
        'border-radius:10px;padding:12px 14px;margin-bottom:12px">'
        f'<div style="font-size:9px;letter-spacing:.1em;color:#22D3EE;margin-bottom:10px;font-weight:600">{t("stepper_titulo", LANG)}</div>'
        + _sp(1, t("stepper_paso1", LANG), _step1_done, not _step1_done)
        + _sp(2, t("stepper_paso2", LANG), _step2_done, _step1_done and not _step2_done)
        + _sp(3, t("stepper_paso3", LANG), _step3_done, _step2_done and not _step3_done)
        + _sp(4, t("stepper_paso4", LANG), False,       _step3_done)
        + '</div>',
        unsafe_allow_html=True
    )
    st.markdown(f'<div class="slabel">{t("sidebar_idioma", LANG)}</div>', unsafe_allow_html=True)
    lang_sel = st.selectbox(
        "", options=list(IDIOMAS.keys()),
        index=list(IDIOMAS.keys()).index(LANG),
        format_func=lambda k: IDIOMAS[k],
        key="lang_selectbox", label_visibility="collapsed"
    )
    if lang_sel != st.session_state["lang"]:
        st.session_state["lang"] = lang_sel
        st.rerun()

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_area", LANG)}</div>', unsafe_allow_html=True)
    st.caption(t("sidebar_area_caption", LANG))
    wmask_zip = st.file_uploader(t("sidebar_upload", LANG), type=["zip"])

    # Detectar si el wmask subido corresponde al Río Pesquería (única zona
    # con modelo RF entrenado) o es otra zona del mundo (solo RGB/índices)
    es_zona_pesqueria = False
    if wmask_zip is not None:
        try:
            with tempfile.TemporaryDirectory() as _tmp_zone:
                with zipfile.ZipFile(wmask_zip, "r") as _z: _z.extractall(_tmp_zone)
                _shp = [f for f in os.listdir(_tmp_zone) if f.endswith(".shp")]
                if _shp:
                    _w_check = gpd.read_file(os.path.join(_tmp_zone, _shp[0]))
                    if _w_check.crs is None or _w_check.crs.to_epsg() != 4326:
                        _w_check = _w_check.to_crs(4326)
                    es_zona_pesqueria = zona_es_pesqueria(tuple(_w_check.total_bounds))
            wmask_zip.seek(0)  # reset para usos posteriores del mismo archivo
            st.session_state["_stepper_wmask"] = True
        except Exception:
            es_zona_pesqueria = False

        if es_zona_pesqueria:
            st.success(t("zona_pesqueria_si", LANG))
        else:
            st.info(t("zona_pesqueria_no", LANG))

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_fecha_muestreo", LANG)}</div>', unsafe_allow_html=True)
    fecha_campo = st.selectbox("", FECHAS_CAMPO, index=16,
        format_func=lambda f: fecha_corta(pd.to_datetime(f, format="%m/%d/%Y"), LANG))
    fecha_dt = pd.to_datetime(fecha_campo, format="%m/%d/%Y")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_rango_s2", LANG)}</div>', unsafe_allow_html=True)
    col_d1, col_d2 = st.columns(2)
    with col_d1:
        fecha_ini = st.date_input(t("sidebar_desde", LANG), value=fecha_dt.date()-timedelta(days=8),
                                  min_value=date(2015,6,1), max_value=date(2025,12,31))
    with col_d2:
        fecha_fin = st.date_input(t("sidebar_hasta", LANG), value=fecha_dt.date()+timedelta(days=8),
                                  min_value=date(2015,6,1), max_value=date(2025,12,31))

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_filtro_nubes", LANG)}</div>', unsafe_allow_html=True)
    max_nubes = st.slider(t("sidebar_max_nubes", LANG), 0, 50, 15, 5)

    if fecha_ini >= fecha_fin:
        st.error(t("sidebar_fecha_error", LANG))
    else:
        dias = (fecha_fin - fecha_ini).days
        mid  = fecha_ini + (fecha_fin - fecha_ini)/2
        des  = abs((fecha_dt.date() - mid).days)
        _d_word = t("sidebar_dias", LANG)
        if des <= 5:   st.success(f"✅ {t('sidebar_desfase', LANG)}: {des} {_d_word}")
        elif des <= 12: st.warning(f"⚠️ {t('sidebar_desfase', LANG)}: {des} {_d_word}")
        else:           st.error(f"❌ {t('sidebar_desfase', LANG)}: {des} {_d_word}")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_parametros", LANG)}</div>', unsafe_allow_html=True)
    params_sel = st.multiselect("", list(PARAMS.keys()), default=list(PARAMS.keys()),
        format_func=lambda p: f"{get_param_label(p, LANG)} ({PARAMS[p]['unidad']})")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="slabel">{t("sidebar_resolucion", LANG)}</div>', unsafe_allow_html=True)
    resolucion = st.select_slider("", options=[200,300,400,500], value=400,
        format_func=lambda v: f"{v}×{v}")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    valid = (wmask_zip is not None and params_sel and fecha_ini < fecha_fin)
    correr = st.button(t("sidebar_generar_mapas", LANG), type="primary",
                       use_container_width=True, disabled=not valid)
    if correr:
        st.session_state["_stepper_config"] = True
        st.session_state["_stepper_maps"] = True
    if wmask_zip is None:
        st.warning(t("sidebar_sube_wmask_warn", LANG))

# ── ENSO: gráfico y sección ─────────────────────────────
def _mapa_enso_png(url_format, zoom=2, lat_lim=60.0):
    """PNG global centrado en el Pacífico armado con los tiles XYZ de GEE que usa el mapa interactivo."""
    import math
    import requests
    from concurrent.futures import ThreadPoolExecutor
    from PIL import Image as PILImage, ImageDraw

    n, ts = 2 ** zoom, 256
    size = n * ts

    def _tile(xy):
        x, y = xy
        r = requests.get(url_format.format(x=x, y=y, z=zoom), timeout=60)
        r.raise_for_status()
        return x, y, PILImage.open(io.BytesIO(r.content)).convert("RGBA")

    lienzo = PILImage.new("RGBA", (size, size), (229, 231, 235, 255))
    with ThreadPoolExecutor(max_workers=8) as pool:
        for x, y, tile in pool.map(_tile, [(x, y) for x in range(n) for y in range(n)]):
            # desplazamiento de medio mundo: centro en 180° para no partir el Pacífico
            lienzo.alpha_composite(tile, (((x + n // 2) % n) * ts, y * ts))

    def _py(lat):
        s = math.sin(math.radians(lat))
        return (0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)) * size

    def _px(lon):
        return ((lon + 180.0) / 360.0 * size + size / 2) % size

    top = _py(lat_lim)
    img = lienzo.crop((0, round(top), size, round(_py(-lat_lim)))).convert("RGB")
    ImageDraw.Draw(img).rectangle([_px(-170), _py(5) - top, _px(-120), _py(-5) - top],
                                  outline="#EF4444", width=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    buf.seek(0)
    return buf


def _plot_enso_chart(serie_enso):
    """Gráfico Plotly interactivo de anomalía SST Niño 3.4 (hover, zoom, pan)."""
    import plotly.graph_objects as go

    fechas_dt = [pd.to_datetime(f + "-01") for f, _ in serie_enso]
    anoms_raw = np.array([a for _, a in serie_enso], dtype=float)
    fechas_str = [f for f, _ in serie_enso]

    # Media móvil 3 meses
    ma3 = pd.Series(anoms_raw).rolling(3, center=True).mean().to_numpy()

    # Colores por punto según fase ENSO
    colores = ['#EF4444' if v >= 0.5 else '#3B82F6' if v <= -0.5 else '#6B7280'
               for v in anoms_raw]
    fases   = ['El Niño' if v >= 0.5 else 'La Niña' if v <= -0.5 else t('enso_neutral', LANG)
               for v in anoms_raw]

    fig = go.Figure()

    # Bandas de fondo ENSO
    fig.add_hrect(y0=0.5,  y1=3.5,  fillcolor='rgba(239,68,68,0.10)',  line_width=0)
    fig.add_hrect(y0=-3.5, y1=-0.5, fillcolor='rgba(59,130,246,0.10)', line_width=0)

    # Línea principal coloreada por fase (un tramo por punto)
    fig.add_trace(go.Scatter(
        x=fechas_dt, y=anoms_raw,
        mode='lines+markers',
        name=t('enso_traza_anom', LANG),
        line=dict(width=1.2, color='rgba(100,150,220,0.6)'),
        marker=dict(size=4, color=colores, line=dict(width=0)),
        customdata=list(zip(fechas_str, fases)),
        hovertemplate=(
            '<b>%{customdata[0]}</b><br>'
            f"{t('enso_capa_anomalia', LANG)}: " + '<b>%{y:.3f}°C</b><br>'
            f"{t('enso_fase', LANG)}: " + '<b>%{customdata[1]}</b>'
            '<extra></extra>'
        )
    ))

    # Media móvil 3 meses encima
    fig.add_trace(go.Scatter(
        x=fechas_dt, y=ma3,
        mode='lines',
        name=t('enso_mm3', LANG),
        line=dict(width=2.2, color='#FFFFFF', dash='solid'),
        opacity=0.85,
        hovertemplate=f"{t('enso_mm3_corto', LANG)}: " + '<b>%{y:.3f}°C</b><extra></extra>'
    ))

    # Líneas de umbral
    for y_val, color, label in [(0.5, '#EF4444', 'El Niño +0.5°C'),
                                 (-0.5, '#3B82F6', 'La Niña −0.5°C'),
                                 (0, 'rgba(255,255,255,0.25)', '')]:
        fig.add_hline(y=y_val, line_dash='dash' if y_val != 0 else 'dot',
                      line_color=color, line_width=1,
                      annotation_text=label if label else '',
                      annotation_font_color=color,
                      annotation_position='top right')

    fig.update_layout(
        title=dict(
            text=f"{t('enso_traza_anom', LANG)} — 1982–2025 · NOAA OISST v2.1 · GEE",
            font=dict(size=13, color='white')
        ),
        xaxis=dict(title=t('hist_col_fecha', LANG), color='#8EAAC8', gridcolor='rgba(255,255,255,0.07)',
                   tickformat='%Y-%m'),
        yaxis=dict(title=t('enso_eje_anom', LANG), color='#8EAAC8',
                   gridcolor='rgba(255,255,255,0.07)', range=[-3.3, 3.3]),
        paper_bgcolor='#0D1117',
        plot_bgcolor='#161B22',
        font=dict(color='#8EAAC8'),
        hovermode='x unified',
        legend=dict(bgcolor='rgba(0,0,0,0.4)', bordercolor='rgba(255,255,255,0.1)',
                    borderwidth=1, font=dict(size=11)),
        height=380,
        margin=dict(l=60, r=20, t=50, b=50),
    )

    st.plotly_chart(fig, use_container_width=True)

    # Tabla de clasificación ENSO
    nino_count = sum(1 for a in anoms_raw if a >= 0.5)
    nina_count = sum(1 for a in anoms_raw if a <= -0.5)
    neut_count = len(anoms_raw) - nino_count - nina_count
    max_nino = max((a for a in anoms_raw if a >= 0.5), default=0.0)
    min_nina = min((a for a in anoms_raw if a <= -0.5), default=0.0)
    f_max    = [f for f, a in serie_enso if abs(a - max_nino) < 0.001]
    f_min    = [f for f, a in serie_enso if abs(a - min_nina) < 0.001]
    st.markdown(f"""<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-top:10px">
      <div style="background:rgba(239,68,68,.1);border:1px solid rgba(239,68,68,.25);border-radius:10px;padding:14px;text-align:center">
        <div style="font-size:1.6rem;font-weight:800;color:#EF4444">{nino_count}</div>
        <div style="font-size:.7rem;color:rgba(255,255,255,.5)">{t('enso_meses_nino', LANG)}</div>
        <div style="font-size:.65rem;color:#EF4444;margin-top:4px">{t('enso_pico', LANG)}: {max_nino:.2f}°C · {f_max[0] if f_max else '—'}</div>
      </div>
      <div style="background:rgba(59,130,246,.1);border:1px solid rgba(59,130,246,.25);border-radius:10px;padding:14px;text-align:center">
        <div style="font-size:1.6rem;font-weight:800;color:#3B82F6">{nina_count}</div>
        <div style="font-size:.7rem;color:rgba(255,255,255,.5)">{t('enso_meses_nina', LANG)}</div>
        <div style="font-size:.65rem;color:#3B82F6;margin-top:4px">{t('enso_pico', LANG)}: {min_nina:.2f}°C · {f_min[0] if f_min else '—'}</div>
      </div>
      <div style="background:rgba(107,114,128,.1);border:1px solid rgba(107,114,128,.25);border-radius:10px;padding:14px;text-align:center">
        <div style="font-size:1.6rem;font-weight:800;color:rgba(255,255,255,.7)">{neut_count}</div>
        <div style="font-size:.7rem;color:rgba(255,255,255,.5)">{t('enso_meses_neutral', LANG)}</div>
        <div style="font-size:.65rem;color:rgba(255,255,255,.4);margin-top:4px">{t('enso_total', LANG).format(n=len(anoms_raw))}</div>
      </div>
    </div>""", unsafe_allow_html=True)


def _render_enso_section():
    """Sección ENSO: mapa SST + serie histórica Niño 3.4. Sin shapefile requerido."""
    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="sec-t" id="sec-enso">{t("enso_titulo", LANG)}</div>', unsafe_allow_html=True)
    _enso_intro = (t("enso_intro", LANG)
                   .replace("<b>", '<b style="color:rgba(255,255,255,.7)">')
                   .format(nino='<span style="color:#EF4444">El Niño</span>',
                           nina='<span style="color:#3B82F6">La Niña</span>'))
    st.markdown(f'<div style="font-size:.82rem;color:rgba(255,255,255,.5);margin-bottom:16px;line-height:1.6">'
                f'{_enso_intro}</div>', unsafe_allow_html=True)

    with st.expander(t("enso_expander_mapa", LANG), expanded=False):
        ec1, ec2 = st.columns([2, 2])
        with ec1:
            import datetime as _dt_enso
            _anio_max = _dt_enso.date.today().year
            enso_anio = st.slider(t("anio", LANG), 1982, _anio_max, 1997, key="enso_slider_anio")
        with ec2:
            enso_mes = st.selectbox(t("mes", LANG), list(range(1, 13)), index=11,
                                    format_func=lambda m: mes_nombre(m, LANG), key="enso_sel_mes")

        # Colorbars
        st.markdown(f"""<div style="display:flex;gap:24px;margin:4px 0 8px;flex-wrap:wrap">
          <div style="display:flex;align-items:center;gap:8px;font-size:.71rem;color:rgba(255,255,255,.55)">
            <b>SST:</b><span>10°C</span>
            <div style="width:180px;height:8px;border-radius:3px;background:linear-gradient(to right,#313695,#4575b4,#74add1,#abd9e9,#e0f3f8,#ffffbf,#fee090,#fdae61,#f46d43,#d73027,#a50026)"></div>
            <span>32°C</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;font-size:.71rem;color:rgba(255,255,255,.55)">
            <b>{t("enso_leg_anomalia", LANG)}</b><span style="color:#4575b4">−4°C</span>
            <div style="width:160px;height:8px;border-radius:3px;background:linear-gradient(to right,#313695,#4575b4,#74add1,#abd9e9,#ffffbf,#fdae61,#f46d43,#d73027,#a50026)"></div>
            <span style="color:#a50026">+4°C</span>
          </div>
          <div style="display:flex;align-items:center;gap:8px;font-size:.71rem;color:rgba(255,255,255,.55)">
            <b>{t("enso_leg_clorofila", LANG)}</b><span>0.03</span>
            <div style="width:140px;height:8px;border-radius:3px;background:linear-gradient(to right,#08306b,#2171b5,#6baed6,#74c476,#238b45,#ffeda0,#feb24c)"></div>
            <span>10 mg/m³</span>
            <span style="color:rgba(255,255,255,.35);font-size:.67rem">{t("enso_leg_chl_fuente", LANG)}</span>
          </div>
        </div>""", unsafe_allow_html=True)

        if GEE_OK:
            mes_str = mes_abrev(enso_mes, LANG)
            with st.spinner(t("enso_cargando", LANG).format(periodo=f"{mes_str} {enso_anio}")):
                tile_urls_sst = obtener_mapa_sst_gee(enso_anio, enso_mes)
                tile_refs     = obtener_eventos_referencia_gee()

            if tile_urls_sst:
                # Basemap: ESRI World Street Map — estilo similar a Google Maps, gratis, sin API key
                mapa_enso = folium.Map(location=[0, -150], zoom_start=2,
                                       tiles=None, max_bounds=False)
                folium.TileLayer(
                    tiles='https://server.arcgisonline.com/ArcGIS/rest/services/'
                          'World_Street_Map/MapServer/tile/{z}/{y}/{x}',
                    attr='Esri, HERE, Garmin, USGS, Intermap, NRCAN, Esri Japan, METI',
                    name='Street Map', control=False
                ).add_to(mapa_enso)

                # ── Capas del mes seleccionado (activa por defecto: Anomalía) ──
                mes_lbl = f"{mes_str} {enso_anio}"
                folium.TileLayer(
                    tiles=tile_urls_sst['SST (°C)'],
                    attr='GEE · NOAA OISST v2.1',
                    name=f'SST {mes_lbl}',
                    overlay=True, show=False, max_native_zoom=9, max_zoom=9, opacity=0.85
                ).add_to(mapa_enso)
                folium.TileLayer(
                    tiles=tile_urls_sst['Anomalía SST (°C)'],
                    attr='GEE · NOAA OISST v2.1',
                    name=f"{t('enso_capa_anomalia', LANG)} {mes_lbl}",
                    overlay=True, show=True, max_native_zoom=9, max_zoom=9, opacity=0.85
                ).add_to(mapa_enso)
                chl_key = next((k for k in tile_urls_sst if k.startswith('Clorofila-a')), None)
                if chl_key:
                    sensor_lbl = 'MODIS-Aqua' if 'MODIS' in chl_key else 'VIIRS-Snpp'
                    folium.TileLayer(
                        tiles=tile_urls_sst[chl_key],
                        attr=f'GEE · NASA {sensor_lbl} L3SMI',
                        name=f"{t('clorofila_a', LANG)} {mes_lbl} · {sensor_lbl}",
                        overlay=True, show=False, max_native_zoom=9, max_zoom=9, opacity=0.88
                    ).add_to(mapa_enso)

                # ── Capas de referencia histórica ──
                _dic = mes_abrev(12, LANG)
                _anom_lbl = t('enso_capa_anomalia', LANG)
                ref_nombres = {
                    'sst97':  f"SST {_dic} 1997",
                    'anom97': f"{_anom_lbl} {_dic} 1997 (El Niño)",
                    'anom98': f"{_anom_lbl} {_dic} 1998 (La Niña)",
                }
                for ref_key, nombre in ref_nombres.items():
                    if ref_key in tile_refs:
                        folium.TileLayer(
                            tiles=tile_refs[ref_key],
                            attr='GEE · NOAA OISST v2.1',
                            name=nombre,
                            overlay=True, show=False,
                            max_native_zoom=9, max_zoom=9, opacity=0.85
                        ).add_to(mapa_enso)

                # ── Región Niño 3.4 ──
                folium.Rectangle(
                    bounds=[[-5, -170], [5, -120]],
                    color='#EF4444', weight=2,
                    fill=True, fill_color='#EF4444', fill_opacity=0.04,
                    popup=folium.Popup(f"{t('enso_region', LANG)}<br>5°N–5°S · 170°W–120°W<br>"
                                       f"{t('enso_umbral_nino', LANG)}: ≥+0.5°C", max_width=220),
                    tooltip=t('enso_region', LANG)
                ).add_to(mapa_enso)

                # ── CSS del panel de capas (inyectado al iframe de Folium) ───────────
                mapa_enso.get_root().html.add_child(folium.Element("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600&display=swap');
.leaflet-control-layers{
  background:rgba(2,6,14,.97)!important;
  border:1px solid rgba(255,255,255,.10)!important;
  border-radius:6px!important;
  box-shadow:0 8px 32px rgba(0,0,0,.85),inset 0 1px 0 rgba(255,255,255,.05)!important;
  min-width:218px!important;overflow:hidden!important;
  font-family:'Inter',-apple-system,BlinkMacSystemFont,sans-serif!important;
  position:relative!important;
}
.leaflet-control-layers::before{
  content:'';display:block;height:2px;
  background:linear-gradient(90deg,rgba(34,211,238,.75),rgba(14,165,233,.35),transparent);
  position:absolute;top:0;left:0;right:0;z-index:10;pointer-events:none;
}
.leaflet-control-layers-toggle{
  background:rgba(2,6,14,.97)!important;
  border:1px solid rgba(255,255,255,.10)!important;
  border-radius:6px!important;width:36px!important;height:36px!important;
}
.leaflet-control-layers-list{padding:14px 15px 15px!important;margin-top:2px!important}
.layer-section-label{
  font-size:9px!important;font-weight:700!important;
  letter-spacing:.17em!important;text-transform:uppercase!important;
  color:rgba(34,211,238,.5)!important;
  margin:8px 0 5px!important;padding-bottom:5px!important;
  border-bottom:1px solid rgba(255,255,255,.06)!important;
  display:flex!important;align-items:center!important;gap:6px!important;
}
.layer-section-label::before{
  content:'';display:inline-block;width:2px;height:9px;
  background:rgba(34,211,238,.65);border-radius:1px;flex-shrink:0;
}
.layer-section-label:first-child{margin-top:0!important}
.leaflet-control-layers label{
  display:flex!important;align-items:center!important;gap:8px!important;
  padding:4px 0!important;cursor:pointer!important;
  color:rgba(255,255,255,.72)!important;
  font-size:12.5px!important;font-weight:400!important;line-height:1.45!important;
  font-family:'Inter',-apple-system,sans-serif!important;
  transition:color .14s!important;
}
.leaflet-control-layers label:hover{color:rgba(255,255,255,.96)!important}
.leaflet-control-layers label input[type=radio],
.leaflet-control-layers label input[type=checkbox]{
  accent-color:#22D3EE!important;width:13px!important;height:13px!important;
  cursor:pointer!important;flex-shrink:0!important;margin:0!important;
}
.leaflet-control-layers-separator{
  border:none!important;border-top:1px solid rgba(255,255,255,.07)!important;
  margin:5px 0!important;
}
.leaflet-control-layers-list::-webkit-scrollbar{width:3px}
.leaflet-control-layers-list::-webkit-scrollbar-thumb{
  background:rgba(34,211,238,.3);border-radius:2px}
</style>
<script>
(function(){
  function addLabels(){
    var base=document.querySelector('.leaflet-control-layers-base');
    var ov=document.querySelector('.leaflet-control-layers-overlays');
    if(base&&!base.querySelector('.layer-section-label')){
      var l=document.createElement('div');
      l.className='layer-section-label';l.textContent=__LBL_BASE__;
      base.insertBefore(l,base.firstChild);
    }
    if(ov&&!ov.querySelector('.layer-section-label')){
      var l2=document.createElement('div');
      l2.className='layer-section-label';l2.textContent=__LBL_OVERLAY__;
      ov.insertBefore(l2,ov.firstChild);
    }
  }
  if(document.readyState==='loading'){
    document.addEventListener('DOMContentLoaded',function(){setTimeout(addLabels,400)});
  } else { setTimeout(addLabels,400); }
})();
</script>
""".replace("__LBL_BASE__", json.dumps(t("enso_grupo_periodo", LANG)))
   .replace("__LBL_OVERLAY__", json.dumps(t("enso_grupo_referencia", LANG)))))
                folium.LayerControl(collapsed=False, position='topright').add_to(mapa_enso)
                st_folium(mapa_enso, width="100%", height=500, returned_objects=[])

                st.markdown(f"""<div style="font-size:.65rem;color:rgba(255,255,255,.28);margin-top:4px;font-family:monospace;letter-spacing:.03em">
                  {t("enso_mapa_nota", LANG)}
                </div>""", unsafe_allow_html=True)

                # ── Reporte PDF con mapa (flujo preparar → descargar) ─────────────
                _pdf_cache_key = f"enso_pdf_{enso_anio}_{enso_mes}_{LANG}"
                _logo_geo_path = os.path.join(os.path.dirname(__file__), "logo_geomatica.png")
                _logo_geo_path = _logo_geo_path if os.path.exists(_logo_geo_path) else None

                if st.button(t("enso_pdf_preparar", LANG),
                             key="btn_prep_enso_pdf",
                             help=t("enso_pdf_preparar_help", LANG)):
                    with st.spinner(t("enso_pdf_mapas_gen", LANG)):
                        try:
                            # Mismos tiles del mapa interactivo: GEE ya los tiene calculados
                            _buf_sst  = _mapa_enso_png(tile_urls_sst['SST (°C)'])
                            _buf_anom = _mapa_enso_png(tile_urls_sst['Anomalía SST (°C)'])
                        except Exception as _thumb_err:
                            st.warning(f'{t("enso_pdf_mapa_error", LANG)} {_thumb_err}')
                            _buf_sst = _buf_anom = None
                    with st.spinner(t("generando_pdf", LANG)):
                        try:
                            from pdf_report_module import generar_pdf_enso as _gen_pdf_enso
                            _serie = st.session_state.get('enso_serie_cache')
                            _pdf_b = _gen_pdf_enso(
                                enso_anio, enso_mes,
                                serie_cache=_serie if (_serie and len(_serie) > 0) else None,
                                logo_geo_path=_logo_geo_path,
                                lang=LANG,
                                mapa_sst_buf=_buf_sst,
                                mapa_anom_buf=_buf_anom
                            )
                            st.session_state[_pdf_cache_key] = _pdf_b.read() if hasattr(_pdf_b,'read') else _pdf_b
                        except Exception as _pdf_err:
                            st.error(f'{t("error_pdf", LANG)} {_pdf_err}')

                if _pdf_cache_key in st.session_state:
                    st.download_button(
                        label=t("enso_pdf_descargar", LANG),
                        data=st.session_state[_pdf_cache_key],
                        file_name=f"SST_ENSO_{enso_anio}_{enso_mes:02d}.pdf",
                        mime="application/pdf",
                        key="btn_dl_enso_pdf",
                        help=t("enso_pdf_descargar_help", LANG)
                    )
            else:
                st.warning(t("enso_sin_tiles", LANG))
        else:
            st.info(t("enso_conecta_gee", LANG))

    st.markdown("<div style='height:8px'></div>", unsafe_allow_html=True)
    with st.expander(t("enso_expander_serie", LANG), expanded=False):
        st.markdown(f'<div style="font-size:.78rem;color:rgba(255,255,255,.4);margin-bottom:12px">'
                    f'{t("enso_serie_nota", LANG)}</div>', unsafe_allow_html=True)

        if 'enso_serie_cache' not in st.session_state:
            st.session_state.enso_serie_cache = None

        if st.button(t("enso_btn_calcular", LANG), key="btn_enso_calc",
                     help=t("enso_btn_calcular_help", LANG)):
            if GEE_OK:
                with st.spinner(t("enso_calculando", LANG)):
                    st.session_state.enso_serie_cache = obtener_enso_serie_gee()
            else:
                st.error(t("enso_gee_no_disp", LANG))

        if st.session_state.enso_serie_cache:
            _plot_enso_chart(st.session_state.enso_serie_cache)
        elif st.session_state.enso_serie_cache is not None and len(st.session_state.enso_serie_cache) == 0:
            st.error(t("enso_sin_datos", LANG))


# ── PANTALLA INICIAL ──────────────────────────────────────────────────────────
if not correr:
    st.markdown(_nav_secciones(("sec-area", "nav_area"), ("sec-parametros", "nav_parametros"),
                               ("sec-datos", "nav_datos"), ("sec-serie", "nav_serie"),
                               ("sec-enso", "nav_enso"), ("sec-autor", "nav_autor")),
                unsafe_allow_html=True)
    _step_icons = [
        # Upload / folder
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="rgba(34,211,238,.6)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/></svg>',
        # Configure / sliders
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="rgba(34,211,238,.6)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><line x1="4" y1="6" x2="20" y2="6"/><line x1="4" y1="12" x2="20" y2="12"/><line x1="4" y1="18" x2="20" y2="18"/><circle cx="8" cy="6" r="2" fill="rgba(34,211,238,.15)"/><circle cx="16" cy="12" r="2" fill="rgba(34,211,238,.15)"/><circle cx="10" cy="18" r="2" fill="rgba(34,211,238,.15)"/></svg>',
        # Map / layers
        '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="rgba(34,211,238,.6)" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>',
    ]
    c1,c2,c3 = st.columns(3)
    for col, paso_num, paso_titulo, paso_texto, paso_icon in zip(
        [c1,c2,c3],
        ["01", "02", "03"],
        [t("paso1_titulo",LANG), t("paso2_titulo",LANG), t("paso3_titulo",LANG)],
        [t("paso1_texto",LANG), t("paso2_texto",LANG), t("paso3_texto",LANG)],
        _step_icons,
    ):
        with col:
            st.markdown(
                f'<div class="step-box">'
                f'<div style="display:flex;align-items:center;gap:10px;margin-bottom:.8rem">'
                f'<div style="width:32px;height:32px;border-radius:6px;background:rgba(34,211,238,.05);'
                f'border:1px solid rgba(34,211,238,.15);display:flex;align-items:center;'
                f'justify-content:center;flex-shrink:0">{paso_icon}</div>'
                f'<div class="step-num" style="margin:0">{t("paso_label", LANG)} {paso_num}</div>'
                f'</div>'
                f'<div class="step-t">{paso_titulo}</div>'
                f'<div class="step-b">{paso_texto}</div></div>',
                unsafe_allow_html=True)

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    if wmask_zip is not None and fecha_ini < fecha_fin:
        with st.spinner(t("cargando_shapefile", LANG)):
            try:
                with tempfile.TemporaryDirectory() as tmpdir:
                    with zipfile.ZipFile(wmask_zip,"r") as z: z.extractall(tmpdir)
                    shp = [f for f in os.listdir(tmpdir) if f.endswith(".shp")]
                    wmask_prev = gpd.read_file(os.path.join(tmpdir, shp[0]))
                    if wmask_prev.crs is None or wmask_prev.crs.to_epsg()!=4326:
                        wmask_prev = wmask_prev.to_crs(4326)
                    bbox_prev = tuple(wmask_prev.total_bounds)
                    lon_min,lat_min,lon_max,lat_max = bbox_prev
            except Exception as e:
                st.error(f'{t("error_generico", LANG)}: {e}'); wmask_prev = None

        if wmask_prev is not None:
            st.markdown(f'<div class="sec-t" id="sec-area">{t("previsualizacion_titulo", LANG)}</div>', unsafe_allow_html=True)

            tile_urls, s2_info = {}, {}
            if GEE_OK:
                with st.spinner(t("buscando_imagen", LANG)):
                    s2_info, tile_urls = buscar_imagen_s2(
                        bbox_prev, fecha_ini.strftime("%Y-%m-%d"),
                        fecha_fin.strftime("%Y-%m-%d"), max_nubes,
                        geojson_poligono=wmask_prev.geometry.union_all().__geo_interface__)

            st.markdown('<div class="map-panel">', unsafe_allow_html=True)
            st.markdown(f'<div class="map-title">{t("imagen_satelital_titulo", LANG)}</div>', unsafe_allow_html=True)

            mapa_f = build_folium_map_s2(wmask_prev, COORDS, bbox_prev, tile_urls=tile_urls, height=460)
            st_folium(mapa_f, width="100%", height=460, returned_objects=[])

            if s2_info.get("n_imagenes", 0) == 0:
                st.markdown(f"""
                <div class="map-meta">
                  <span class="chip chip-bad">{t("sin_imagenes", LANG)} (&lt;{max_nubes}%)</span>
                  <br>{t("amplia_rango", LANG)}
                </div></div>""", unsafe_allow_html=True)
            elif "error" in s2_info:
                st.markdown(f"""
                <div class="map-meta">
                  <span class="chip chip-warn">{t("capa_referencia", LANG)}</span>
                  <br>{t("no_conexion_gee", LANG)}
                </div></div>""", unsafe_allow_html=True)
            else:
                n_imgs   = s2_info.get("n_imagenes", 0)
                nubes_real = s2_info.get("nubes_pct", "—")
                st.markdown(f"""
                <div class="map-meta">
                  <span class="chip chip-ok">{n_imgs} {t("imagenes_encontradas", LANG)}</span>
                  <span class="chip">{t("nubes_reales", LANG)}: {nubes_real}%</span>
                  <span class="chip">{fecha_corta(fecha_ini, LANG, anio=False)} — {fecha_corta(fecha_fin, LANG)}</span>
                  <span class="chip">{t("muestreo", LANG)}: {fecha_corta(fecha_dt, LANG)}</span><br>
                  {t("capas_disponibles", LANG)}
                </div></div>""", unsafe_allow_html=True)

                # Leyenda de indices espectrales disponibles
                st.markdown('<div class="map-panel" style="margin-top:.6rem">', unsafe_allow_html=True)
                st.markdown(f'<div class="map-title">{t("indices_disponibles_titulo", LANG)}</div>',
                           unsafe_allow_html=True)
                idx_cols = st.columns(5)
                for ic, idx_key in zip(idx_cols, ["RGB","NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI","LST"]):
                    cfg = INDICES_VIZ[idx_key]
                    idx_nombre_t = get_indice_nombre(idx_key, LANG)
                    idx_desc_t = get_indice_desc(idx_key, LANG) if idx_key != "RGB" else ""
                    with ic:
                        st.markdown(f"""
                        <div style="font-size:.72rem;color:#8EAAC8;line-height:1.5;
                                    border-left:2px solid #2E8B8B;padding-left:8px">
                          <b style="color:#fff;font-size:.78rem">{idx_nombre_t}</b><br>
                          {idx_desc_t}
                        </div>""", unsafe_allow_html=True)
                st.markdown("</div>", unsafe_allow_html=True)

                # ── Descarga de GeoTIFFs ─────────────────────────────────────
                if GEE_OK and s2_info.get("n_imagenes", 0) > 0:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("tiff_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("tiff_caption", LANG))

                    tiff_cols = st.columns(5)
                    for tc, idx_key in zip(tiff_cols, ["RGB","NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI","LST"]):
                        with tc:
                            if st.button(f"📥 {idx_key}", key=f"tiff_{idx_key}",
                                        use_container_width=True):
                                with st.spinner(f'{t("tiff_generando", LANG)} {idx_key}...'):
                                    url_tiff = obtener_url_descarga_tiff(
                                        bbox_prev, fecha_ini.strftime("%Y-%m-%d"),
                                        fecha_fin.strftime("%Y-%m-%d"), max_nubes, idx_key
                                    )
                                if url_tiff:
                                    st.success(t("tiff_listo", LANG))
                                    st.markdown(f"[{t('tiff_descargar', LANG)} {idx_key}.tif]({url_tiff})")
                                else:
                                    st.error(t("tiff_error", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Animación GIF Sentinel-2 (RGB e índices reales) ──────────
                if GEE_OK and s2_info.get("n_imagenes", 0) > 0:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("gif_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("gif_caption", LANG))

                    col_gifc1, col_gifc2 = st.columns([2,1])
                    with col_gifc1:
                        capa_gif_sel = st.selectbox(
                            t("gif_capa_animar", LANG),
                            options=["RGB","NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI","LST"],
                            format_func=lambda k: get_indice_nombre(k, LANG),
                            key="capa_gif_select"
                        )
                    with col_gifc2:
                        n_frames_sel = st.slider(t("gif_max_fotogramas", LANG), 2, 10, 6,
                                                 key="n_frames_gif")

                    dias_rango = (fecha_fin - fecha_ini).days
                    st.caption(f'{t("gif_rango_actual", LANG)}: {fecha_corta(fecha_ini, LANG)} → '
                              f'{fecha_corta(fecha_fin, LANG)} ({dias_rango} {t("sidebar_dias", LANG)}) · '
                              f'{t("gif_nubes", LANG)} < {max_nubes}%')

                    if dias_rango < 30:
                        st.warning(t("gif_rango_corto_warn", LANG))

                    gen_gif_s2 = st.button(
                        t("gif_generar_btn", LANG), use_container_width=True,
                        type="primary", key="btn_gif_s2"
                    )

                    if gen_gif_s2:
                        with st.spinner(t("gif_generando", LANG)):
                            buf_gif_s2, n_frames_ok, fechas_usadas_gif = generar_gif_sentinel2(
                                capa_gif_sel, bbox_prev, fecha_ini, fecha_fin, max_nubes,
                                n_frames_max=n_frames_sel, wmask_gdf=wmask_prev, lang=LANG
                            )

                        if buf_gif_s2 is not None:
                            st.success(f'{t("gif_exito", LANG)} {n_frames_ok} {t("gif_fotogramas", LANG)}: '
                                      f'{", ".join(fechas_usadas_gif)}')
                            st.image(buf_gif_s2.getvalue(),
                                    caption=f"{get_indice_nombre(capa_gif_sel, LANG)}")
                            st.download_button(
                                t("gif_descargar_btn", LANG),
                                buf_gif_s2.getvalue(),
                                f"{t('archivo_animacion', LANG)}_{capa_gif_sel}_"
                                f"{fecha_ini.strftime('%Y%m%d')}_{fecha_fin.strftime('%Y%m%d')}.gif",
                                "image/gif", use_container_width=True
                            )
                        else:
                            st.warning(t("gif_sin_imagenes", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Serie Temporal de Índices Espectrales ────────────────────
                if GEE_OK and wmask_prev is not None:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("ts_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("ts_caption", LANG))

                    col_st1, col_st2, col_st3 = st.columns([2, 1, 1])
                    with col_st1:
                        indice_ts = st.selectbox(
                            t("ts_indice", LANG),
                            options=["NDWI","MNDWI","NDVI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI"],
                            format_func=lambda k: get_indice_nombre(k, LANG, plain=True),
                            key="sel_serie_tiempo"
                        )
                    with col_st2:
                        fecha_ts_ini = st.date_input(t("sidebar_desde", LANG), value=date(2019,1,1), key="ts_ini")
                    with col_st3:
                        fecha_ts_fin = st.date_input(t("sidebar_hasta", LANG), value=date.today(), key="ts_fin")

                    if st.button(t("btn_serie_temporal", LANG), key="btn_ts", type="primary",
                                 use_container_width=True):
                        _geojson_ts = wmask_prev.geometry.union_all().__geo_interface__
                        with st.spinner(t("ts_extrayendo", LANG).format(idx=indice_ts)):
                            serie = obtener_serie_tiempo_gee(
                                bbox_prev, _geojson_ts, indice_ts,
                                fecha_ts_ini.strftime("%Y-%m-%d"),
                                fecha_ts_fin.strftime("%Y-%m-%d"),
                                max_nubes
                            )
                        if serie:
                            import plotly.graph_objects as go
                            fechas_ts = [s[0] for s in serie]
                            vals_ts   = [s[1] for s in serie]
                            fig_ts = go.Figure()
                            fig_ts.add_trace(go.Scatter(
                                x=fechas_ts, y=vals_ts, mode="lines+markers",
                                name=indice_ts,
                                line=dict(color="#22D3EE", width=2),
                                marker=dict(size=6, color="#22D3EE",
                                            line=dict(width=1, color="#ffffff")),
                                hovertemplate="<b>%{x}</b><br>%{y:.4f}<extra></extra>"
                            ))
                            # Línea de tendencia simple
                            if len(vals_ts) >= 3:
                                import numpy as _np
                                z = _np.polyfit(range(len(vals_ts)), vals_ts, 1)
                                trend = _np.polyval(z, range(len(vals_ts)))
                                fig_ts.add_trace(go.Scatter(
                                    x=fechas_ts, y=trend.tolist(), mode="lines",
                                    name=t("ts_tendencia", LANG), line=dict(color="#F59E0B",
                                    width=1.5, dash="dash"),
                                    hoverinfo="skip"
                                ))
                            fig_ts.update_layout(
                                paper_bgcolor="rgba(0,0,0,0)",
                                plot_bgcolor="rgba(15,25,40,0.8)",
                                font=dict(color="#CBD5E1", size=11),
                                margin=dict(l=40,r=10,t=30,b=40),
                                height=300,
                                legend=dict(orientation="h", yanchor="bottom",
                                           y=1.02, xanchor="right", x=1),
                                xaxis=dict(gridcolor="rgba(255,255,255,0.05)",
                                           title=t("hist_col_fecha", LANG)),
                                yaxis=dict(gridcolor="rgba(255,255,255,0.05)",
                                           title=indice_ts),
                                title=dict(text=f"{get_indice_nombre(indice_ts, LANG, plain=True)} — {t('ts_media_zonal', LANG)}",
                                           font=dict(size=12), x=0.5)
                            )
                            st.plotly_chart(fig_ts, use_container_width=True)
                            # Stats rápidas + Mann-Kendall
                            _vmin, _vmax, _vmean = min(vals_ts), max(vals_ts), sum(vals_ts)/len(vals_ts)
                            c1,c2,c3,c4 = st.columns(4)
                            c1.metric(t("ts_n_imagenes", LANG), len(serie))
                            c2.metric(t("stat_minimo", LANG), f"{_vmin:.4f}")
                            c3.metric(t("stat_maximo", LANG), f"{_vmax:.4f}")
                            c4.metric(t("stat_media", LANG), f"{_vmean:.4f}")
                            # Mann-Kendall trend test
                            if len(vals_ts) >= 4:
                                from scipy.stats import kendalltau as _kt
                                _tau, _pval = _kt(range(len(vals_ts)), vals_ts)
                                _dir = t("mk_ascendente" if _tau > 0 else "mk_descendente", LANG)
                                _sig = t("mk_significativa" if _pval < 0.05 else "mk_no_significativa", LANG)
                                _col_dir = "#22D3EE" if _tau > 0 else "#F87171"
                                st.markdown(
                                    f'<div style="background:rgba(255,255,255,.02);border:1px solid '
                                    f'rgba(255,255,255,.07);border-radius:4px;padding:8px 14px;margin-top:8px;'
                                    f'display:flex;align-items:center;gap:16px;flex-wrap:wrap">'
                                    f'<span style="font-size:10px;color:rgba(255,255,255,.35);font-weight:700;letter-spacing:.12em;text-transform:uppercase;font-family:monospace">MANN-KENDALL</span>'
                                    f'<span style="color:{_col_dir};font-weight:700;font-size:.8rem">{_dir}</span>'
                                    f'<span style="color:rgba(255,255,255,.5);font-family:monospace;font-size:.75rem">τ = {_tau:.3f}</span>'
                                    f'<span style="color:rgba(255,255,255,.5);font-family:monospace;font-size:.75rem">p = {_pval:.4f}</span>'
                                    f'<span style="color:rgba(16,185,129,.7);font-family:monospace;font-size:.72rem">{_sig}</span>'
                                    f'</div>',
                                    unsafe_allow_html=True
                                )
                            # Descarga CSV
                            import io as _io
                            _csv_ts = t("csv_fecha_valor", LANG) + "\n" + "\n".join(f"{f},{v}" for f,v in serie)
                            st.download_button(t("btn_descargar_csv", LANG), _csv_ts.encode(),
                                               f"{t('archivo_serie_csv', LANG)}_{indice_ts}.csv", "text/csv",
                                               use_container_width=True)
                        else:
                            st.warning(t("msg_no_imagenes", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Análisis de Cuenca (JRC + WorldCover) ────────────────────
                if GEE_OK and wmask_prev is not None:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("cuenca_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("cuenca_caption", LANG))

                    if st.button(t("btn_cuenca", LANG), key="btn_cuenca", type="primary",
                                 use_container_width=True):
                        _geojson_cuenca = wmask_prev.geometry.union_all().__geo_interface__
                        with st.spinner(t("cuenca_consultando", LANG)):
                            res_cuenca = obtener_analisis_cuenca_gee(bbox_prev, _geojson_cuenca)

                        if res_cuenca:
                            col_jrc, col_lulc = st.columns(2)

                            with col_jrc:
                                st.markdown("**JRC Global Surface Water (1984–2021)**")
                                occ_m  = res_cuenca.get("jrc_ocurrencia_media", None)
                                occ_mx = res_cuenca.get("jrc_ocurrencia_max", None)
                                seas   = res_cuenca.get("jrc_estacionalidad", None)
                                if occ_m is not None:
                                    j1, j2, j3 = st.columns(3)
                                    j1.metric(t("cuenca_occ_media", LANG), f"{occ_m}%",
                                              help=t("cuenca_occ_media_help", LANG))
                                    j2.metric(t("cuenca_occ_max", LANG), f"{occ_mx}%",
                                              help=t("cuenca_occ_max_help", LANG))
                                    j3.metric(t("cuenca_estacionalidad", LANG), f"{seas} {t('meses', LANG)}",
                                              help=t("cuenca_estacionalidad_help", LANG))
                                else:
                                    st.info(t("msg_sin_jrc", LANG))

                            with col_lulc:
                                st.markdown(f"**{t('cuenca_lulc_titulo', LANG)}**")
                                lulc = res_cuenca.get("lulc", {})
                                if lulc:
                                    import plotly.graph_objects as go
                                    _clrs = {
                                        10:"#1a9850", 20:"#a6d96a", 30:"#d9ef8b", 40:"#fee08b",
                                        50:"#d73027", 60:"#bf812d", 70:"#f1f1f1", 80:"#4575b4",
                                        90:"#74add1", 95:"#006837", 100:"#9970ab"
                                    }

                                    def _wc_lbl(code):
                                        lbl = t(f"wc_{code}", LANG)
                                        return t("wc_otro", LANG).format(k=code) if lbl == f"wc_{code}" else lbl

                                    labels = [_wc_lbl(c) for c in lulc]
                                    values = list(lulc.values())
                                    colors = [_clrs.get(c, "#888888") for c in lulc]
                                    fig_pie = go.Figure(go.Pie(
                                        labels=labels, values=values,
                                        marker=dict(colors=colors,
                                                    line=dict(color="#1E2D40", width=1.5)),
                                        textinfo="label+percent",
                                        textfont=dict(size=10, color="#CBD5E1"),
                                        hole=0.35,
                                        hovertemplate="<b>%{label}</b><br>%{value}%<extra></extra>"
                                    ))
                                    fig_pie.update_layout(
                                        paper_bgcolor="rgba(0,0,0,0)",
                                        showlegend=False,
                                        margin=dict(l=0,r=0,t=10,b=0),
                                        height=240,
                                        font=dict(color="#CBD5E1")
                                    )
                                    st.plotly_chart(fig_pie, use_container_width=True)
                                else:
                                    st.info(t("msg_sin_worldcover", LANG))
                        else:
                            st.error(t("msg_error_cuenca", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Perfil Espectral Interactivo ──────────────────────────────
                if GEE_OK and wmask_prev is not None:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("perfil_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("perfil_caption", LANG))
                    _pc1, _pc2, _pc3 = st.columns([2,2,1])
                    with _pc1:
                        _ps_lon = st.number_input(t("pdf_longitud", LANG), value=float(bbox_prev[0]+(bbox_prev[2]-bbox_prev[0])/2),
                                                  format="%.5f", key="ps_lon")
                    with _pc2:
                        _ps_lat = st.number_input(t("pdf_latitud", LANG), value=float(bbox_prev[1]+(bbox_prev[3]-bbox_prev[1])/2),
                                                  format="%.5f", key="ps_lat")
                    with _pc3:
                        _ps_fecha = st.date_input(t("hist_col_fecha", LANG), value=fecha_fin,
                                                  key="ps_fecha")
                    if st.button(t("btn_perfil_espectral", LANG), key="btn_perfil", type="primary",
                                 use_container_width=True):
                        with st.spinner(t("perfil_consultando", LANG)):
                            _perfil = obtener_perfil_espectral_gee(
                                float(_ps_lon), float(_ps_lat),
                                _ps_fecha.strftime("%Y-%m-%d"), bbox_prev
                            )
                        if _perfil:
                            import plotly.graph_objects as go
                            _wl = {"Blue":490,"Green":560,"Red":665,"RE1":705,
                                   "RE2":740,"RE3":783,"NIR":842,"NIR-A":865,
                                   "SWIR1":1610,"SWIR2":2190}
                            _bands_ord = sorted(_perfil.keys(), key=lambda b: _wl.get(b, 999))
                            _xb = [f"{b}\n{_wl.get(b,0)}nm" for b in _bands_ord]
                            _yb = [_perfil[b] for b in _bands_ord]
                            _colors = ["#60A5FA","#34D399","#F87171","#F87171","#FB923C",
                                       "#A78BFA","#6EE7B7","#6EE7B7","#FDE68A","#FDE68A"]
                            fig_sp = go.Figure(go.Bar(
                                x=_xb, y=_yb,
                                marker_color=_colors[:len(_xb)],
                                text=[f"{v:.4f}" for v in _yb],
                                textposition="outside",
                                hovertemplate="<b>%{x}</b><br>" + t("reflectancia", LANG) + ": %{y:.4f}<extra></extra>"
                            ))
                            fig_sp.add_trace(go.Scatter(
                                x=_xb, y=_yb, mode="lines",
                                line=dict(color="rgba(255,255,255,0.4)", width=1.5, dash="dot"),
                                showlegend=False, hoverinfo="skip"
                            ))
                            fig_sp.update_layout(
                                paper_bgcolor="rgba(0,0,0,0)",
                                plot_bgcolor="rgba(15,25,40,0.8)",
                                font=dict(color="#CBD5E1", size=10),
                                margin=dict(l=30,r=10,t=30,b=50),
                                height=300,
                                xaxis=dict(gridcolor="rgba(255,255,255,0.05)"),
                                yaxis=dict(gridcolor="rgba(255,255,255,0.05)",
                                           title=f"{t('reflectancia', LANG)} (0–1)"),
                                title=dict(text=f"{t('perfil_firma', LANG)} — ({_ps_lon:.4f}, {_ps_lat:.4f})",
                                           font=dict(size=11), x=0.5),
                                showlegend=False
                            )
                            st.plotly_chart(fig_sp, use_container_width=True)
                            # NDVI y NDWI en el punto
                            _r = _perfil.get("Red", 0); _n = _perfil.get("NIR", 0)
                            _g = _perfil.get("Green", 0)
                            _ndvi_p = (_n-_r)/(_n+_r) if (_n+_r) > 0 else 0
                            _ndwi_p = (_g-_n)/(_g+_n) if (_g+_n) > 0 else 0
                            _mc1,_mc2 = st.columns(2)
                            _mc1.metric(t("perfil_en_punto", LANG).format(idx="NDVI"), f"{_ndvi_p:.4f}")
                            _mc2.metric(t("perfil_en_punto", LANG).format(idx="NDWI"), f"{_ndwi_p:.4f}")
                        else:
                            st.warning(t("msg_no_s2_punto", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Mapa de Riesgo MCDA ───────────────────────────────────────
                if GEE_OK and wmask_prev is not None:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("mcda_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("mcda_caption", LANG))
                    _wr1, _wr2 = st.columns([3,1])
                    with _wr2:
                        _fecha_mcda = st.date_input(t("date_referencia", LANG), value=fecha_fin,
                                                    key="mcda_fecha")
                        _nubes_mcda = st.slider(t("slider_nubes", LANG), 5, 60, 30, key="mcda_nubes")
                    with _wr1:
                        if st.button(t("btn_mcda", LANG), key="btn_mcda", type="primary",
                                     use_container_width=True):
                            _gj_mcda = wmask_prev.geometry.union_all().__geo_interface__
                            with st.spinner(t("mcda_calculando", LANG)):
                                _res_mcda = obtener_mapa_riesgo_gee(
                                    bbox_prev, _gj_mcda,
                                    _fecha_mcda.strftime("%Y-%m-%d"), _nubes_mcda
                                )
                            if _res_mcda:
                                import folium as _fl
                                _ctr_lat = (bbox_prev[1]+bbox_prev[3])/2
                                _ctr_lon = (bbox_prev[0]+bbox_prev[2])/2
                                _m_mcda = _fl.Map(location=[_ctr_lat, _ctr_lon], zoom_start=11, tiles=None)
                                _fl.TileLayer(tiles=TILES_OSCURO, attr=ATTR_OSCURO,
                                              name=ATTR_OSCURO, control=False).add_to(_m_mcda)
                                _fl.TileLayer(
                                    tiles=_res_mcda["tile_url"],
                                    name=t("mcda_capa", LANG), attr="GEE/S2", opacity=0.85
                                ).add_to(_m_mcda)
                                # Colorbar leyenda
                                _fl.Marker(
                                    [_ctr_lat, _ctr_lon],
                                    popup=t("mcda_centro", LANG),
                                    icon=_fl.Icon(color="red", icon="info-sign")
                                ).add_to(_m_mcda)
                                _fl.LayerControl().add_to(_m_mcda)
                                from streamlit_folium import st_folium as _stf
                                _stf(_m_mcda, height=340, use_container_width=True)
                                _rm1, _rm2 = st.columns(2)
                                _rm_mean = _res_mcda.get("mean") or 0
                                _rm_max  = _res_mcda.get("max") or 0
                                _rm_nivel = t("nivel_alto" if _rm_mean > 0.65
                                              else "nivel_medio" if _rm_mean > 0.35
                                              else "nivel_bajo", LANG)
                                _rm1.metric(t("mcda_riesgo_medio", LANG), f"{_rm_mean:.3f}", _rm_nivel)
                                _rm2.metric(t("mcda_riesgo_max", LANG), f"{_rm_max:.3f}")
                                st.info(t("msg_pesos_mcda", LANG))
                            else:
                                st.warning(t("msg_no_s2_fecha", LANG))
                    st.markdown("</div>", unsafe_allow_html=True)

                # ── Reportes PDF: Calidad de Agua vs Índices Espectrales ─────
                if GEE_OK and s2_info.get("n_imagenes", 0) > 0:
                    st.markdown('<div class="map-panel" style="margin-top:.6rem">',
                               unsafe_allow_html=True)
                    st.markdown(f'<div class="map-title">{t("reportes_titulo", LANG)}</div>',
                               unsafe_allow_html=True)
                    st.caption(t("reportes_caption", LANG))

                    col_rep1, col_rep2 = st.columns(2)

                    # ── Reporte 1: Calidad de Agua (solo zona Pesquería) ──────
                    with col_rep1:
                        st.markdown(f"**{t('reporte_calidad_titulo', LANG)}**")
                        if es_zona_pesqueria:
                            st.caption(t("reporte_calidad_disponible", LANG))
                            if st.button(t("reporte_calidad_btn", LANG),
                                        use_container_width=True, key="btn_rep_calidad"):
                                st.info(t("reporte_calidad_redirigir", LANG))
                        else:
                            st.caption(t("reporte_calidad_no_disponible", LANG))
                            st.button(t("reporte_calidad_btn", LANG),
                                     use_container_width=True, disabled=True,
                                     key="btn_rep_calidad_disabled")

                    # ── Reporte 2: Índices Espectrales (cualquier zona) ───────
                    with col_rep2:
                        st.markdown(f"**{t('reporte_espectral_titulo', LANG)}**")
                        st.caption(t("reporte_espectral_disponible", LANG))

                        # Selección de índices a incluir
                        _todos_indices = ["NDVI","NDWI","MNDWI","NDTI","NDCI","SABI","CDOM","AWEInsh","EVI"]
                        _idx_labels = {i: get_indice_nombre(i, LANG) for i in _todos_indices}
                        _indices_sel = st.multiselect(
                            t("rep_sel_indices", LANG),
                            options=_todos_indices,
                            default=["NDVI","NDWI","NDCI"],
                            format_func=lambda i: _idx_labels[i],
                            key="ms_rep_indices"
                        )
                        # Capas opcionales
                        _capas_extra = st.multiselect(
                            t("rep_sel_capas", LANG),
                            options=["WorldCover","series_temporales"],
                            default=["series_temporales"],
                            format_func=lambda c: {
                                "WorldCover": t("rep_capa_worldcover", LANG),
                                "series_temporales": t("rep_capa_series", LANG),
                            }[c],
                            key="ms_rep_capas"
                        )

                        gen_rep_espectral = st.button(
                            t("reporte_espectral_btn", LANG),
                            use_container_width=True, type="primary",
                            key="btn_rep_espectral",
                            disabled=len(_indices_sel) == 0
                        )

                        if gen_rep_espectral and _indices_sel:
                            _indices_rep = _indices_sel
                            _gj_rep = wmask_prev.geometry.union_all().__geo_interface__

                            with st.spinner(t("reporte_espectral_generando", LANG)):
                                rep_info, rep_stats, rep_thumbs = obtener_datos_reporte_espectral(
                                    bbox_prev, fecha_ini.strftime("%Y-%m-%d"),
                                    fecha_fin.strftime("%Y-%m-%d"), max_nubes,
                                    geojson_poligono=_gj_rep,
                                    indices_sel=_indices_rep
                                )

                            # Series temporales GEE solo si el usuario las pidió
                            _series_gee_rep = {}
                            if "series_temporales" in _capas_extra:
                                with st.spinner(t("rep_extrayendo_series", LANG)):
                                    for _idx_r in _indices_rep:
                                        try:
                                            _s = obtener_serie_tiempo_gee(
                                                bbox_prev, _gj_rep, _idx_r,
                                                fecha_ini.strftime("%Y-%m-%d"),
                                                fecha_fin.strftime("%Y-%m-%d"), max_nubes
                                            )
                                            if _s:
                                                _series_gee_rep[_idx_r] = _s
                                        except Exception:
                                            pass

                            if rep_info and "error" in rep_info:
                                st.error(f"GEE error: {rep_info['error']}")
                            elif rep_info and rep_info.get("n_imagenes", 0) > 0:
                                try:
                                    _logo_path_rep = os.path.join(
                                        os.path.dirname(__file__), "logo_geomatica.png")
                                    if not os.path.exists(_logo_path_rep):
                                        _logo_path_rep = None

                                    pdf_espectral_buf = generar_pdf_reporte_espectral(
                                        rep_info, rep_stats, rep_thumbs,
                                        _indices_rep,
                                        bbox_prev, fecha_ini, fecha_fin,
                                        logo_geo_path=_logo_path_rep, lang=LANG,
                                        series_gee=_series_gee_rep if _series_gee_rep else None
                                    )
                                    st.success(t("reporte_espectral_exito", LANG))
                                    st.download_button(
                                        t("reporte_espectral_descargar", LANG),
                                        pdf_espectral_buf.getvalue(),
                                        f"{t('archivo_rep_espectral', LANG)}_{fecha_ini.strftime('%Y%m%d')}_"
                                        f"{fecha_fin.strftime('%Y%m%d')}.pdf",
                                        "application/pdf", use_container_width=True,
                                        key="dl_rep_espectral"
                                    )
                                except Exception as e:
                                    st.error(f'{t("reporte_espectral_error", LANG)} {e}')
                            else:
                                st.warning(t("reporte_espectral_sin_datos", LANG))

                    st.markdown("</div>", unsafe_allow_html=True)

            st.markdown('<hr class="divider">', unsafe_allow_html=True)
            ci1,ci2,ci3 = st.columns(3)
            with ci1:
                st.markdown(f'<div class="info-panel"><div class="info-title">{t("bbox_titulo", LANG)}</div>', unsafe_allow_html=True)
                st.markdown(f"""<div style="font-size:.76rem;color:#8EAAC8;line-height:1.9">
                  <b style="color:#fff">Lon</b>: {lon_min:.5f}° → {lon_max:.5f}°<br>
                  <b style="color:#fff">Lat</b>: {lat_min:.5f}° → {lat_max:.5f}°<br>
                  <b style="color:#fff">{t("bbox_poligonos", LANG)}</b>: {len(wmask_prev)}
                </div></div>""", unsafe_allow_html=True)
            with ci2:
                st.markdown(f'<div class="info-panel"><div class="info-title">{t("s2_titulo", LANG)}</div>', unsafe_allow_html=True)
                dias=(fecha_fin-fecha_ini).days
                st.markdown(f"""<div style="font-size:.76rem;color:#8EAAC8;line-height:1.9">
                  <b style="color:#fff">{t("s2_coleccion", LANG)}</b>: S2_SR_HARMONIZED<br>
                  <b style="color:#fff">RGB</b>: B4·B3·B2 (10m)<br>
                  <b style="color:#fff">{t("s2_rango", LANG)}</b>: {dias} {t("sidebar_dias", LANG)} · {t("gif_nubes", LANG)}&lt;{max_nubes}%
                </div></div>""", unsafe_allow_html=True)
            with ci3:
                st.markdown(f'<div class="info-panel"><div class="info-title">{t("parametros_titulo_corto", LANG)}</div>', unsafe_allow_html=True)
                ph = "".join(f'<div style="font-size:.74rem;color:rgba(255,255,255,.55);line-height:1.9;display:flex;align-items:center;gap:6px">'
                            f'<span style="display:inline-block;width:6px;height:6px;border-radius:50%;background:{PARAMS[p]["color"]};flex-shrink:0"></span>'
                            f'<span style="color:rgba(255,255,255,.85);font-weight:500">{get_param_label(p, LANG)}</span>'
                            f'<span style="font-family:monospace;font-size:.6rem;color:rgba(255,255,255,.3)">{PARAMS[p]["unidad"]}</span>'
                            f'</div>' for p in params_sel)
                st.markdown(ph + "</div>", unsafe_allow_html=True)
    else:
        st.markdown(f"""<div class="empty-state">
          <div class="empty-icon" style="font-size:2.4rem;margin-bottom:1.2rem;opacity:.4">
            <svg width="48" height="48" viewBox="0 0 24 24" fill="none" stroke="rgba(34,211,238,.6)" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"><polygon points="3 6 9 3 15 6 21 3 21 18 15 21 9 18 3 21"/><line x1="9" y1="3" x2="9" y2="18"/><line x1="15" y1="6" x2="15" y2="21"/></svg>
          </div>
          <div class="empty-title">{t("puntos_titulo", LANG)}</div>
          <div class="empty-sub">{t("sube_wmask_para_ver", LANG)}</div>
          <div class="empty-steps">
            <div class="empty-step"><div class="empty-step-num">1</div>{t("empty_step1", LANG)}</div>
            <div class="empty-step"><div class="empty-step-num">2</div>{t("empty_step2", LANG)}</div>
            <div class="empty-step"><div class="empty-step-num">3</div>{t("empty_step3", LANG)}</div>
          </div>
          <div class="empty-coords">{t("empty_coords", LANG)}</div>
        </div>""", unsafe_allow_html=True)
        st.markdown(f'<div class="sec-t" id="sec-area">{t("puntos_titulo", LANG)}</div>', unsafe_allow_html=True)
        # Mapa Folium con marcadores animados
        _pts = list(COORDS.items())
        _lats = [c[1] for _,c in _pts]; _lons = [c[0] for _,c in _pts]
        _center = [sum(_lats)/len(_lats), sum(_lons)/len(_lons)]
        _mapa_pts = folium.Map(location=_center, zoom_start=11, tiles=None,
                               width="100%", height=320)
        folium.TileLayer(tiles=TILES_OSCURO, attr=ATTR_OSCURO, name=ATTR_OSCURO).add_to(_mapa_pts)
        # Línea del río (conecta puntos ordenados por longitud)
        _sorted_pts = sorted(_pts, key=lambda x: x[1][0])
        folium.PolyLine(
            locations=[[c[1], c[0]] for _,c in _sorted_pts],
            color="#22D3EE", weight=2.5, opacity=0.6, dash_array="6 4"
        ).add_to(_mapa_pts)
        # Marcadores con pulso CSS + popup
        _pulse_css = """
        <style>
        .pulse-marker{width:16px;height:16px;position:relative}
        .pulse-dot{width:10px;height:10px;border-radius:50%;background:#EF4444;
          position:absolute;top:3px;left:3px;
          box-shadow:0 0 0 0 rgba(239,68,68,.6)}
        .pulse-dot::after{content:'';position:absolute;inset:-4px;border-radius:50%;
          border:2px solid rgba(239,68,68,.5);
          animation:pulseRing 1.8s ease-out infinite}
        @keyframes pulseRing{0%{transform:scale(.8);opacity:1}100%{transform:scale(2.2);opacity:0}}
        </style>"""
        for i, (nombre, (lon, lat)) in enumerate(_pts):
            icon_html = f"""{_pulse_css}
            <div class="pulse-marker"><div class="pulse-dot"></div></div>"""
            folium.Marker(
                location=[lat, lon],
                icon=folium.DivIcon(html=icon_html, icon_size=(16,16), icon_anchor=(8,8)),
                popup=folium.Popup(
                    f"<b style='font-family:monospace;font-size:11px'>{nombre}</b><br>"
                    f"<span style='font-family:monospace;font-size:10px;color:#666'>"
                    f"Lat: {lat:.5f}°N<br>Lon: {lon:.5f}°W</span>",
                    max_width=160
                ),
                tooltip=f"{nombre}"
            ).add_to(_mapa_pts)
        # Badge número de punto
        for i, (nombre, (lon, lat)) in enumerate(_pts):
            folium.Marker(
                location=[lat+0.003, lon],
                icon=folium.DivIcon(
                    html=f"<div style='font-family:monospace;font-size:9px;font-weight:700;"
                         f"color:#22D3EE;background:rgba(2,6,14,.75);padding:1px 4px;"
                         f"border-radius:3px;border:1px solid rgba(34,211,238,.3);white-space:nowrap'>"
                         f"P{i+1}</div>",
                    icon_size=(24, 14), icon_anchor=(12, 14)
                )
            ).add_to(_mapa_pts)
        st_folium(_mapa_pts, width="100%", height=320, returned_objects=[])

        # ── Formulario de contribución de puntos ──────────────────────────
        _SHEETS_URL = "https://script.google.com/macros/s/AKfycbyuloqzC9EwW_FxvqKZq1Q7ihWkmGdsPJnalwgXDCJF8kCNYS8n-Ul_uzUrH1VjkLRppg/exec"

        with st.expander(t("contribuir_expander", LANG), expanded=False):
            st.markdown(f"""<div style="font-size:.8rem;color:rgba(255,255,255,.5);margin-bottom:12px">
            {t("contribuir_desc", LANG)}
            </div>""", unsafe_allow_html=True)

            with st.form("form_contribucion", clear_on_submit=True):
                fc1, fc2 = st.columns(2)
                with fc1:
                    _rio      = st.text_input(t("form_rio", LANG), placeholder=t("form_rio_ph", LANG))
                    _estado   = st.text_input(t("form_estado", LANG), placeholder=t("form_estado_ph", LANG))
                    _contrib  = st.text_input(t("form_nombre", LANG), placeholder=t("form_nombre_ph", LANG))
                    _inst     = st.text_input(t("form_inst", LANG), placeholder=t("form_inst_ph", LANG))
                with fc2:
                    _lat      = st.number_input(t("form_lat", LANG), min_value=14.0, max_value=33.0, value=25.80, format="%.5f")
                    _lon      = st.number_input(t("form_lon", LANG), min_value=-118.0, max_value=-86.0, value=-100.20, format="%.5f")
                    _fecha    = st.date_input(t("date_muestreo", LANG))
                    # Valores canónicos en español (se guardan así en la hoja); solo la etiqueta se traduce
                    _fuente_lbl = {"Tesis/Artículo científico": t("fuente_tesis", LANG),
                                   "Reporte institucional": t("fuente_reporte", LANG),
                                   "Otra": t("fuente_otra", LANG)}
                    _fuente   = st.selectbox(t("form_fuente", LANG),
                        ["CONAGUA", "IMTA", "SEMARNAT", "Tesis/Artículo científico", "Reporte institucional", "Otra"],
                        format_func=lambda f: _fuente_lbl.get(f, f))

                st.markdown(t("form_params", LANG))
                pp1, pp2, pp3, pp4 = st.columns(4)
                with pp1: _ptot  = st.number_input("P_TOT (mg/L)",  min_value=0.0, value=0.0, format="%.3f")
                with pp2: _nnh3  = st.number_input("N_NH3 (mg/L)",  min_value=0.0, value=0.0, format="%.3f")
                with pp3: _ntot  = st.number_input("N_TOT (mg/L)",  min_value=0.0, value=0.0, format="%.3f")
                with pp4: _ntotk = st.number_input("N_TOTK (mg/L)", min_value=0.0, value=0.0, format="%.3f")

                _url_ev = st.text_input(t("form_url", LANG), placeholder=t("form_url_ph", LANG))
                _notas  = st.text_area(t("form_notas", LANG), height=70, placeholder=t("form_notas_ph", LANG))

                _submitted = st.form_submit_button(t("form_enviar", LANG), use_container_width=True, type="primary")

            if _submitted:
                # Validaciones
                _errores = []
                if not _rio.strip():    _errores.append(t("form_req_rio", LANG))
                if not _estado.strip(): _errores.append(t("form_req_estado", LANG))
                if not _contrib.strip():_errores.append(t("form_req_nombre", LANG))
                if not _url_ev.strip(): _errores.append(t("form_req_url", LANG))
                if _ptot == 0 and _nnh3 == 0 and _ntot == 0 and _ntotk == 0:
                    _errores.append(t("form_req_param", LANG))

                if _errores:
                    st.error(f"{t('form_campos_req', LANG)} {', '.join(_errores)}")
                else:
                    import requests as _req, datetime as _dt, json as _json
                    _payload = {
                        "timestamp":      _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "rio":            _rio.strip(),
                        "estado":         _estado.strip(),
                        "lat":            str(_lat),
                        "lon":            str(_lon),
                        "fecha_muestreo": str(_fecha),
                        "P_TOT":          str(_ptot)  if _ptot  > 0 else "",
                        "N_NH3":          str(_nnh3)  if _nnh3  > 0 else "",
                        "N_TOT":          str(_ntot)  if _ntot  > 0 else "",
                        "N_TOTK":         str(_ntotk) if _ntotk > 0 else "",
                        "fuente":         _fuente,
                        "url_evidencia":  _url_ev.strip(),
                        "contribuidor":   _contrib.strip(),
                        "institucion":    _inst.strip() or "No especificada",
                        "notas":          _notas.strip(),
                    }
                    try:
                        _r = _req.post(_SHEETS_URL, data=_json.dumps(_payload),
                                       headers={"Content-Type": "application/json"}, timeout=15)
                        if _r.status_code == 200:
                            st.success(t("msg_contribucion_ok", LANG))
                        else:
                            st.error(t("form_error_envio", LANG).format(code=_r.status_code))
                    except Exception as _ex:
                        st.error(f'{t("form_error_conexion", LANG)} {_ex}')

    st.markdown('<hr class="divider">', unsafe_allow_html=True)
    st.markdown(f'<div class="sec-t" id="sec-parametros">{t("parametros_seccion_titulo", LANG)}</div>', unsafe_allow_html=True)
    for col,cfg in PARAMS.items():
        label_t = get_param_label(col, LANG)
        desc_t  = get_param_desc(col, LANG)
        st.markdown(f"""<div class="param-card" style="border-left:3px solid {cfg['color']}22">
          <div style="position:absolute;left:0;top:0;bottom:0;width:3px;background:linear-gradient(180deg,{cfg['color']},transparent);border-radius:3px 0 0 3px"></div>
          <div class="param-hdr">
            <div style="display:flex;align-items:center;gap:10px">
              <div style="width:32px;height:32px;border-radius:4px;background:{cfg['color']}12;border:1px solid {cfg['color']}30;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;font-family:monospace;color:{cfg['color']};flex-shrink:0">{cfg["icon"]}</div>
              <div class="param-name" style="color:{cfg['color']}">{label_t}</div>
            </div>
            <span class="param-oob">OOB R² = {cfg["oob"]:.3f}</span>
          </div>
          <div class="param-desc">{desc_t}</div>
          <div class="param-meta">
            <div class="pmi">{t("param_unidad", LANG)}: <span class="pmv">{cfg["unidad"]}</span></div>
            <div class="pmi">{t("param_rango", LANG)}: <span class="pmv">{cfg["vmin"]}–{cfg["vmax"]} {cfg["unidad"]}</span></div>
            <div class="pmi">{t("param_estado", LANG)}: <span class="pmv" style="color:rgba(16,185,129,.9)">{t("param_bueno", LANG)}</span></div>
          </div></div>""", unsafe_allow_html=True)

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    # ── TABLA DE DATOS HISTÓRICOS EXPORTABLE ──────────────────────────────────
    if df_global is not None:
        st.markdown(f'<div class="sec-t" id="sec-datos">{t("hist_titulo", LANG)}</div>', unsafe_allow_html=True)
        _param_cols = [c for c in ["P_TOT","N_NH3","N_TOT","N_TOTK"] if c in df_global.columns]
        _df_show = df_global[["target_date","nombre"] + _param_cols].copy()
        _df_show["target_date"] = pd.to_datetime(_df_show["target_date"]).dt.strftime("%Y-%m-%d")
        _df_show = _df_show.sort_values(["target_date","nombre"])
        _th = "".join(f'<th>{c}</th>' for c in ([t("hist_col_fecha", LANG), t("hist_col_punto", LANG)] + _param_cols))
        _rows_html = ""
        for _, row in _df_show.iterrows():
            _cells = f'<td class="fecha-col">{row["target_date"]}</td><td class="punto-col">{_punto_lbl(row["nombre"])}</td>'
            for c in _param_cols:
                v = row[c]
                _nom_lim = NOM_LIMITS.get(c, {}).get("lim", None)
                if pd.isna(v):
                    _cells += '<td style="color:rgba(255,255,255,.2)">—</td>'
                elif _nom_lim and v > _nom_lim * 0.9:
                    _css = "nom-val-err" if v > _nom_lim else "nom-val-warn"
                    _cells += f'<td class="nom-val {_css}">{v:.2f}</td>'
                else:
                    _cells += f'<td class="nom-val nom-val-ok">{v:.2f}</td>'
            _rows_html += f"<tr>{_cells}</tr>"
        st.markdown(f"""<div class="data-table-wrap">
          <div class="data-table-header">
            <div class="nom-title">📋 {len(_df_show)} {t("hist_registros", LANG)}</div>
            <div style="display:flex;gap:6px">
              <span class="nom-badge nom-badge-ok">● OK</span>
              <span class="nom-badge nom-badge-warn">● {t("hist_badge_warn", LANG)}</span>
              <span class="nom-badge nom-badge-err">● {t("hist_badge_err", LANG)}</span>
            </div>
          </div>
          <div class="data-tbl-scroll">
          <table class="data-tbl"><thead><tr>{_th}</tr></thead><tbody>{_rows_html}</tbody></table>
          </div></div>""", unsafe_allow_html=True)
        _csv_buf = _df_show.to_csv(index=False).encode("utf-8")
        st.download_button(t("hist_descargar_btn", LANG), _csv_buf,
            f"{t('archivo_datos_campo', LANG)}.csv", "text/csv", use_container_width=True, key="dl_hist_csv")

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    # ── Reporte de Serie Temporal Completa (opcional) ──────────────────────────
    st.markdown(f'<div class="sec-t" id="sec-serie">{t("serie_titulo", LANG)}</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="step-box"><div class="step-b">{t("serie_caption", LANG)}</div></div>',
        unsafe_allow_html=True
    )
    st.markdown("<br>", unsafe_allow_html=True)

    gen_serie = st.button(t("serie_generar_btn", LANG),
                          use_container_width=True,
                          disabled=(wmask_zip is None or not params_sel))

    if gen_serie and wmask_zip is not None:
        with st.spinner(t("serie_calculando", LANG)):
            try:
                with tempfile.TemporaryDirectory() as tmpdir2:
                    with zipfile.ZipFile(wmask_zip, "r") as z: z.extractall(tmpdir2)
                    shp2 = [f for f in os.listdir(tmpdir2) if f.endswith(".shp")]
                    wmask_serie = gpd.read_file(os.path.join(tmpdir2, shp2[0]))
                    if wmask_serie.crs is None or wmask_serie.crs.to_epsg()!=4326:
                        wmask_serie = wmask_serie.to_crs(4326)
                    union_serie = wmask_serie.geometry.union_all()
                    bounds_serie = wmask_serie.total_bounds

                lon_min_s, lat_min_s, lon_max_s, lat_max_s = bounds_serie
                RES_S = 150  # resolucion reducida para velocidad en serie temporal
                lon_vec_s = np.linspace(lon_min_s, lon_max_s, RES_S)
                lat_vec_s = np.linspace(lat_min_s, lat_max_s, RES_S)
                lon_grid_s, lat_grid_s = np.meshgrid(lon_vec_s, lat_vec_s)
                pts_grid_s = np.column_stack([lon_grid_s.ravel(), lat_grid_s.ravel()])
                mask_flat_s = np.array([union_serie.contains(Point(x,y)) for x,y in pts_grid_s])
                mask_2d_s = mask_flat_s.reshape(RES_S, RES_S)

                puntos_uniq_s = sorted(COORDS.keys())
                lons_s = np.array([COORDS[p][0] for p in puntos_uniq_s])
                lats_s = np.array([COORDS[p][1] for p in puntos_uniq_s])
                pts_known_s = np.column_stack([lons_s, lats_s])

                resultados_por_fecha = {}
                pbar = st.progress(0)
                for i_f, fecha_str in enumerate(FECHAS_CAMPO):
                    fecha_dt_s = pd.to_datetime(fecha_str, format="%m/%d/%Y")
                    df_fecha_s = df_global[df_global["target_date"] == fecha_dt_s]
                    if len(df_fecha_s) == 0:
                        continue

                    resultados_por_fecha[fecha_str] = {}
                    for col_s in params_sel:
                        if col_s not in PARAMS or col_s not in model_data["models"]:
                            continue
                        vals_s = []
                        for p in puntos_uniq_s:
                            fila_s = df_fecha_s[df_fecha_s["nombre"]==p]
                            vals_s.append(float(fila_s[col_s].values[0]) if len(fila_s)>0 else np.nan)
                        vals_s = np.array(vals_s); ok_s = np.isfinite(vals_s)
                        if ok_s.sum() < 3: continue

                        try:
                            rbf_s = RBFInterpolator(pts_known_s[ok_s], vals_s[ok_s],
                                                    kernel="thin_plate_spline", smoothing=0.1)
                            z_flat_s = rbf_s(pts_grid_s)
                        except Exception:
                            z_flat_s = griddata(pts_known_s[ok_s], vals_s[ok_s],
                                                pts_grid_s, method="nearest")

                        z_2d_s = np.where(mask_2d_s, z_flat_s.reshape(RES_S,RES_S), np.nan)
                        d_s = z_2d_s[np.isfinite(z_2d_s)]
                        if len(d_s) > 0:
                            resultados_por_fecha[fecha_str][col_s] = {
                                "mean": float(d_s.mean()),
                                "max": float(d_s.max()),
                                "min": float(d_s.min()),
                            }
                    pbar.progress((i_f+1)/len(FECHAS_CAMPO))

                pbar.empty()

                if len(resultados_por_fecha) >= 2:
                    _logo_geo_path_s = os.path.join(os.path.dirname(__file__), "logo_geomatica.png")
                    if not os.path.exists(_logo_geo_path_s):
                        _logo_geo_path_s = None
                    pdf_serie_buf = generar_pdf_serie_temporal(
                        resultados_por_fecha, params_sel, bounds_serie,
                        len(puntos_uniq_s), PARAMS, logo_geo_path=_logo_geo_path_s, lang=LANG
                    )
                    st.success(f'{t("serie_exito", LANG)} {len(resultados_por_fecha)} {t("serie_fechas", LANG)}')
                    st.download_button(
                        t("serie_descargar_btn", LANG),
                        pdf_serie_buf.getvalue(),
                        f"{t('archivo_rep_serie', LANG)}_{date_cls.today().strftime('%Y%m%d')}.pdf",
                        "application/pdf", use_container_width=True, type="primary"
                    )
                else:
                    st.warning(t("serie_sin_datos", LANG))

            except Exception as e:
                st.error(f'{t("serie_error", LANG)} {e}')

    _render_enso_section()

    st.markdown('<hr class="divider">', unsafe_allow_html=True)

    st.markdown(f'<div class="sec-t" id="sec-autor">{t("investigador_titulo", LANG)}</div>', unsafe_allow_html=True)
    photo_src = f"data:image/png;base64,{PHOTO_B64}" if PHOTO_B64 else ""
    st.markdown(f"""<div class="researcher-card">
      <img class="rphoto" src="{photo_src}">
      <div><div class="rname">Kevin David Rodríguez González</div>
      <div class="rtitle">{t("investigador_cargo", LANG)}</div>
      <div class="rdept">{t("investigador_depto", LANG)}</div>
      <div class="rlinks">
        <a class="rlink" href="mailto:krodriguezge@uanl.edu.mx">✉ krodriguezge@uanl.edu.mx</a>
        <a class="rlink" href="https://orcid.org/0009-0004-3060-8575" target="_blank">ORCID 0009-0004-3060-8575</a>
      </div></div></div>""", unsafe_allow_html=True)

    st.markdown(f"""<div class="footer">
  <div class="footer-l">
    <span>{t("footer_depto", LANG)}</span>
    <span style="color:rgba(255,255,255,.08)">|</span>
    <span>{t("footer_app", LANG)}</span>
  </div>
  <div class="footer-r">GEE · Sentinel-2 SR · RF v3 · {t("footer_texto", LANG)}</div>
</div>""", unsafe_allow_html=True)
    st.stop()

# ── PROCESAMIENTO ─────────────────────────────────────────────────────────────
progress = st.progress(0); status = st.empty()
modelos    = model_data["models"]
transforms = model_data["transforms"]
lambdas    = model_data["lambdas"]

puntos_uniq = sorted(COORDS.keys())
lons = np.array([COORDS[p][0] for p in puntos_uniq])
lats = np.array([COORDS[p][1] for p in puntos_uniq])
pts_known = np.column_stack([lons, lats])
fecha_campo_dt = pd.to_datetime(fecha_campo, format="%m/%d/%Y")
df_fecha = df_global[df_global["target_date"]==fecha_campo_dt]
progress.progress(10)

status.text(t("cargando_shapefile", LANG))
with tempfile.TemporaryDirectory() as tmpdir:
    with zipfile.ZipFile(wmask_zip,"r") as z: z.extractall(tmpdir)
    shp=[f for f in os.listdir(tmpdir) if f.endswith(".shp")]
    if not shp: st.error(t("error_sin_shp", LANG)); st.stop()
    wmask = gpd.read_file(os.path.join(tmpdir, shp[0]))
    if wmask.crs is None or wmask.crs.to_epsg()!=4326: wmask=wmask.to_crs(4326)
    union_geom = wmask.geometry.union_all()
    bounds = wmask.total_bounds
progress.progress(25)

# Capturar imagen RGB satelital del area de estudio para el reporte PDF
rgb_satelital_buf = None
if GEE_OK:
    status.text(t("obteniendo_imagen", LANG))
    try:
        _wmask_geojson = wmask.geometry.union_all().__geo_interface__
        _, tile_urls_pdf = buscar_imagen_s2(
            tuple(bounds), fecha_ini.strftime("%Y-%m-%d"),
            fecha_fin.strftime("%Y-%m-%d"), max_nubes,
            geojson_poligono=_wmask_geojson
        )
        if tile_urls_pdf and "RGB" in tile_urls_pdf:
            # Geometría exacta del polígono (no el bbox rectangular) para
            # que el thumbnail del reporte PDF se recorte con la silueta
            # real del área de estudio subida por el usuario.
            geom_r = ee.Geometry(_wmask_geojson, opt_geodesic=False)
            coll_r = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
                        .filterBounds(geom_r)
                        .filterDate(fecha_ini.strftime("%Y-%m-%d"), fecha_fin.strftime("%Y-%m-%d"))
                        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", max_nubes))
                        .sort("CLOUDY_PIXEL_PERCENTAGE"))
            if coll_r.size().getInfo() > 0:
                # Mosaico (no .first()) para cubrir el área completa sin huecos
                img_r = coll_r.sort("CLOUDY_PIXEL_PERCENTAGE", False).mosaic().clip(geom_r)
                thumb_url = img_r.getThumbURL({
                    "bands": ["B4","B3","B2"], "min": 0, "max": 3000,
                    "gamma": 1.3, "dimensions": 800, "format": "png",
                    "region": geom_r,
                })
                import requests as _req
                resp_r = _req.get(thumb_url, timeout=15)
                if resp_r.status_code == 200:
                    rgb_satelital_buf = io.BytesIO(resp_r.content)
    except Exception:
        rgb_satelital_buf = None
progress.progress(35)

status.text(t("generando_grilla", LANG))
lon_min,lat_min,lon_max,lat_max = bounds
RES = resolucion
lon_vec=np.linspace(lon_min,lon_max,RES); lat_vec=np.linspace(lat_min,lat_max,RES)
lon_grid,lat_grid=np.meshgrid(lon_vec,lat_vec)
pts_grid=np.column_stack([lon_grid.ravel(),lat_grid.ravel()])
extent=[lon_min,lon_max,lat_min,lat_max]
mask_flat=np.array([union_geom.contains(Point(x,y)) for x,y in pts_grid])
mask_2d=mask_flat.reshape(RES,RES)
progress.progress(60)

status.text(t("aplicando_modelo", LANG))
mapas={}
for col in params_sel:
    if col not in PARAMS or col not in modelos: continue
    cfg=PARAMS[col]; vals=[]
    for p in puntos_uniq:
        fila=df_fecha[df_fecha["nombre"]==p]
        vals.append(float(fila[col].values[0]) if len(fila)>0 else np.nan)
    vals=np.array(vals); ok=np.isfinite(vals)
    if ok.sum()<3: continue
    try:
        rbf=RBFInterpolator(pts_known[ok],vals[ok],kernel="thin_plate_spline",smoothing=0.1)
        z_flat=rbf(pts_grid)
    except Exception:
        z_flat=griddata(pts_known[ok],vals[ok],pts_grid,method="linear")
        z_nan=griddata(pts_known[ok],vals[ok],pts_grid,method="nearest")
        z_flat=np.where(np.isnan(z_flat),z_nan,z_flat)
    z_2d=np.where(mask_2d,z_flat.reshape(RES,RES),np.nan)
    mapas[col]={"data":z_2d,"vals_puntos":vals,**cfg}
progress.progress(80)

status.text(t("generando_visualizaciones", LANG))
n=len(mapas); ncols=min(n,2); nrows=(n+ncols-1)//ncols
fig,axes=plt.subplots(nrows,ncols,figsize=(ncols*7,nrows*5.5))
fig.patch.set_facecolor("#0D1117")
if n==1: axes_flat=[axes]
elif nrows==1: axes_flat=list(axes)
else: axes_flat=axes.flatten().tolist()
buf_ind={}

for i,(col,info) in enumerate(mapas.items()):
    ax=axes_flat[i]; ax.set_facecolor("#161B22")
    data=info["data"]; vmin,vmax=info["vmin"],info["vmax"]
    cmap=make_cmap(info["pal"])
    im=ax.imshow(np.clip(data,vmin,vmax),cmap=cmap,vmin=vmin,vmax=vmax,
                extent=extent,aspect="auto",interpolation="bilinear",origin="upper")
    wmask.boundary.plot(ax=ax,color="#2E8B8B",linewidth=1.2,alpha=0.8)
    vals_p=info["vals_puntos"]
    for j,p in enumerate(puntos_uniq):
        lon,lat=COORDS[p]
        ax.scatter(lon,lat,c="white",s=60,zorder=5,edgecolors="#0D1117",linewidths=0.6)
        if np.isfinite(vals_p[j]):
            ax.annotate(f" P{j+1}: {vals_p[j]:.1f}",(lon,lat),fontsize=7.5,color="white",fontweight="bold",zorder=6)
    cbar=plt.colorbar(im,ax=ax,fraction=0.03,pad=0.02,shrink=0.85)
    _lbl = get_param_label(col, LANG)
    cbar.set_label(f"{_lbl} ({info['unidad']})",color="white",fontsize=10)
    plt.setp(plt.getp(cbar.ax.axes,"yticklabels"),color="white",fontsize=8)
    d=data[np.isfinite(data)]
    ax.set_title(_lbl,color="white",fontsize=11,fontweight="bold")
    ax.text(0.01,0.99,f"{t('pdf_tabla_min', LANG)}:{d.min():.2f}\n{t('pdf_tabla_max', LANG)}:{d.max():.2f}\n{t('stat_media', LANG)}:{d.mean():.2f}",
            transform=ax.transAxes,fontsize=8,color="white",va="top",
            bbox=dict(boxstyle="round,pad=0.3",facecolor="#0D1117",alpha=0.7))
    ax.set_xlabel(t("eje_longitud", LANG),color="#8EAAC8",fontsize=8)
    ax.set_ylabel(t("eje_latitud", LANG),color="#8EAAC8",fontsize=8)
    ax.tick_params(colors="#8EAAC8",labelsize=7)
    for sp in ax.spines.values(): sp.set_edgecolor("#2E8B8B44")

    bi=io.BytesIO(); fi,ai=plt.subplots(figsize=(11,5))
    fi.patch.set_facecolor("#0D1117"); ai.set_facecolor("#161B22")
    im2=ai.imshow(np.clip(data,vmin,vmax),cmap=cmap,vmin=vmin,vmax=vmax,
                 extent=extent,aspect="auto",interpolation="bilinear",origin="upper")
    wmask.boundary.plot(ax=ai,color="#2E8B8B",linewidth=1.4,alpha=0.8)
    for j,p in enumerate(puntos_uniq):
        lon,lat=COORDS[p]; ai.scatter(lon,lat,c="white",s=80,zorder=5,edgecolors="#0D1117",linewidths=0.8)
        if np.isfinite(vals_p[j]): ai.annotate(f" P{j+1}: {vals_p[j]:.1f}",(lon,lat),fontsize=9,color="white",fontweight="bold",zorder=6)
    cb2=plt.colorbar(im2,ax=ai,fraction=0.025,pad=0.02,shrink=0.9)
    cb2.set_label(f"{_lbl} ({info['unidad']})",color="white",fontsize=11)
    plt.setp(plt.getp(cb2.ax.axes,"yticklabels"),color="white",fontsize=9)
    ai.set_title(f"{_lbl} | {t('rio_pesqueria', LANG)} | {fecha_campo_dt.strftime('%d/%m/%Y')}",
                color="white",fontsize=11,fontweight="bold")
    ai.text(0.99,0.01,t("credito_mapa", LANG),
           transform=ai.transAxes,fontsize=7,color="#8EAAC8",ha="right",va="bottom")
    ai.tick_params(colors="#8EAAC8",labelsize=7)
    for sp in ai.spines.values(): sp.set_edgecolor("#2E8B8B44")
    plt.tight_layout(); fi.savefig(bi,dpi=180,bbox_inches="tight",facecolor="#0D1117")
    buf_ind[col]=bi; plt.close(fi)
    mapas[col]["individual_buf"] = bi

for k in range(n,len(axes_flat)): axes_flat[k].set_visible(False)
mes2=fecha_campo_dt.month
temp=t("temporada_seca", LANG) if mes2 in [11,12,1,2,3] else t("temporada_lluviosa", LANG)
fig.suptitle(f"{t('titulo_calidad_rio', LANG)}\n{fecha_campo_dt.strftime('%d/%m/%Y')} | {temp} | UANL·FIC·{t('geomatica', LANG)}",
            fontsize=13,fontweight="bold",color="white",y=1.01)
plt.tight_layout()
buf_panel=io.BytesIO()
fig.savefig(buf_panel,dpi=150,bbox_inches="tight",facecolor="#0D1117")
plt.close(fig); progress.progress(100); status.empty()

st.markdown(f"""<div class="status-row" style="margin-bottom:.8rem">
  <div class="status-item"><span class="status-dot-ok"></span><b>{n} {t("mapas_generados", LANG)}</b></div>
  <div class="status-sep"></div>
  <div class="status-item"><b>{t("hist_col_fecha", LANG)}:</b> {fecha_campo_dt.strftime("%d/%m/%Y")}</div>
  <div class="status-sep"></div>
  <div class="status-item"><b>{t("pdf_temporada", LANG)}:</b> {temp}</div>
  <div class="status-badge">RF v3 · OOB ≥ 0.61</div>
</div>""", unsafe_allow_html=True)
# Streamlit fue renombrando el ancho de st.image (use_column_width -> use_container_width)
# y retirando el anterior; la version la instala Streamlit Cloud, asi que se consulta la firma
# en vez de fijar un nombre. Si no esta ninguno, la imagen sale sin estirar pero no rompe.
st.markdown(_nav_secciones(("sec-nom", "nav_nom"), ("sec-stats", "nav_stats"),
                           ("sec-enso", "nav_enso"), ("sec-autor", "nav_autor")),
            unsafe_allow_html=True)
_img_params = inspect.signature(st.image).parameters
_img_kw = ({"use_container_width": True} if "use_container_width" in _img_params else
           {"use_column_width": True} if "use_column_width" in _img_params else {})
st.image(buf_panel, caption=t("panel_caption", LANG), **_img_kw)

# ── NOM-001 ALERT TABLE ──────────────────────────────────────────────────────
st.markdown(f'<div class="sec-t" id="sec-nom">{t("nom_titulo", LANG)}</div>', unsafe_allow_html=True)
_nom_cols_active = [c for c in params_sel if c in mapas]
_leg = f'<div class="nom-legend"><div class="nom-leg-item"><div class="nom-leg-dot" style="background:rgba(16,185,129,.8)"></div>OK</div><div class="nom-leg-item"><div class="nom-leg-dot" style="background:rgba(245,158,11,.8)"></div>{t("hist_badge_warn", LANG)}</div><div class="nom-leg-item"><div class="nom-leg-dot" style="background:rgba(239,68,68,.8)"></div>{t("hist_badge_err", LANG)}</div></div>'
_nom_th = f'<th>{t("hist_col_punto", LANG)}</th><th>{t("coordenadas", LANG)}</th>' + "".join(
    f'<th><span style="font-family:monospace;font-size:.7em;background:rgba(255,255,255,.06);padding:1px 5px;border-radius:2px;margin-right:4px">{PARAMS[c]["icon"]}</span>{get_param_label(c, LANG)}<br><span style="font-weight:400;color:rgba(255,255,255,.3)">{t("lim_abrev", LANG)} {NOM_LIMITS[c]["lim"]} {PARAMS[c]["unidad"]}</span></th>'
    for c in _nom_cols_active
)
_nom_rows = ""
for j, punto in enumerate(puntos_uniq):
    lon_p, lat_p = COORDS[punto]
    _cells = f'<td class="nom-point">P{j+1} · {_punto_lbl(punto)}</td><td style="font-family:var(--f-mono);font-size:.65rem;color:rgba(255,255,255,.35)">{lat_p:.4f}°N · {abs(lon_p):.4f}°W</td>'
    _has_exc = False
    for c in _nom_cols_active:
        v = mapas[c]["vals_puntos"][j] if j < len(mapas[c]["vals_puntos"]) else float("nan")
        lim = NOM_LIMITS[c]["lim"]
        if np.isnan(v):
            _cells += '<td style="color:rgba(255,255,255,.2)">—</td>'
        elif v > lim:
            _cells += f'<td><div class="nom-badge nom-badge-err">● {v:.2f}</div></td>'
            _has_exc = True
        elif v > lim * 0.9:
            _cells += f'<td><div class="nom-badge nom-badge-warn">● {v:.2f}</div></td>'
        else:
            _cells += f'<td><div class="nom-badge nom-badge-ok">● {v:.2f}</div></td>'
    _nom_rows += f"<tr>{_cells}</tr>"

st.markdown(f"""<div class="nom-wrap">
  <div class="nom-header"><div class="nom-title">⚠ {t("nom_encabezado", LANG)} · {fecha_campo_dt.strftime("%d/%m/%Y")}</div>{_leg}</div>
  <table class="nom-table"><thead><tr>{_nom_th}</tr></thead><tbody>{_nom_rows}</tbody></table>
</div>""", unsafe_allow_html=True)

st.markdown(f'<div class="dl-label">⬇&nbsp; {t("descargar_resultados", LANG)}</div>',unsafe_allow_html=True)
dl1,dl2,dl3=st.columns(3)
with dl1:
    st.download_button(t("descargar_panel_png", LANG),buf_panel.getvalue(),
        f"WaterQuality_{fecha_campo_dt.strftime('%Y%m%d')}.png","image/png",use_container_width=True)
with dl2:
    bz=io.BytesIO()
    with zipfile.ZipFile(bz,"w") as zf:
        for col,buf in buf_ind.items(): zf.writestr(f"{t('archivo_mapa', LANG)}_{col}_{fecha_campo_dt.strftime('%Y%m%d')}.png",buf.getvalue())
    st.download_button(t("descargar_mapas_zip", LANG),bz.getvalue(),
        f"{t('archivo_mapas', LANG)}_{fecha_campo_dt.strftime('%Y%m%d')}.zip","application/zip",use_container_width=True)
with dl3:
    with st.spinner(t("generando_pdf", LANG)):
        try:
            _logo_geo_path = os.path.join(os.path.dirname(__file__), "logo_geomatica.png")
            if not os.path.exists(_logo_geo_path):
                _logo_geo_path = None
            pdf_buf = generar_pdf_fecha_unica(
                mapas, fecha_campo_dt, temp, buf_panel,
                bounds, len(puntos_uniq), PARAMS,
                rgb_buf=rgb_satelital_buf, logo_geo_path=_logo_geo_path,
                lang=LANG, df_campo=df_global
            )
            st.download_button(t("descargar_pdf_btn", LANG), pdf_buf.getvalue(),
                f"{t('archivo_rep_calidad', LANG)}_{fecha_campo_dt.strftime('%Y%m%d')}.pdf",
                "application/pdf", use_container_width=True, type="primary")
        except Exception as e:
            st.error(f'{t("error_pdf", LANG)} {e}')

st.markdown('<hr class="divider">',unsafe_allow_html=True)
st.markdown(f'<div class="sec-t" id="sec-stats">{t("estadisticas_espaciales", LANG)}</div>',unsafe_allow_html=True)
_stat_cards_html = '<div class="stat-grid">'
for param, info in mapas.items():
    d = info["data"][np.isfinite(info["data"])]
    label_stat_t = get_param_label(param, LANG)
    _col = info.get("color", PARAMS[param]["color"])
    _icon = PARAMS[param]["icon"]
    _unit = info["unidad"]
    _stat_cards_html += f"""<div class="stat-card">
      <div class="stat-glow" style="background:{_col}"></div>
      <div class="stat-card-header">
        <div class="stat-card-label"><span style="font-family:monospace;font-size:.75em;background:rgba(255,255,255,.07);padding:1px 5px;border-radius:2px;margin-right:5px;color:{_col}">{_icon}</span>{label_stat_t}</div>
        <div class="stat-card-unit">{_unit}</div>
      </div>
      <div class="stat-row">
        <div class="stat-item">
          <div class="stat-val" style="color:{_col}">{d.mean():.2f}</div>
          <div class="stat-name">{t("stat_media", LANG)}</div>
        </div>
        <div class="stat-item">
          <div class="stat-val" style="color:rgba(239,68,68,.85)">{d.max():.2f}</div>
          <div class="stat-name">{t("stat_maximo", LANG)}</div>
        </div>
        <div class="stat-item">
          <div class="stat-val" style="color:rgba(16,185,129,.85)">{d.min():.2f}</div>
          <div class="stat-name">{t("stat_minimo", LANG)}</div>
        </div>
      </div>
    </div>"""
_stat_cards_html += '</div>'
st.markdown(_stat_cards_html, unsafe_allow_html=True)

_render_enso_section()

st.markdown('<hr class="divider">',unsafe_allow_html=True)
st.markdown(f'<div class="sec-t" id="sec-autor">{t("investigador_titulo", LANG)}</div>',unsafe_allow_html=True)
st.markdown(f"""<div class="researcher-card">
  <img class="rphoto" src="data:image/png;base64,{PHOTO_B64}">
  <div><div class="rname">Kevin David Rodríguez González</div>
  <div class="rtitle">{t("investigador_cargo", LANG)}</div>
  <div class="rdept">{t("investigador_depto", LANG)}</div>
  <div class="rlinks">
    <a class="rlink" href="mailto:krodriguezge@uanl.edu.mx">krodriguezge@uanl.edu.mx</a>
    <a class="rlink" href="https://orcid.org/0009-0004-3060-8575" target="_blank">ORCID 0009-0004-3060-8575</a>
  </div></div></div>""",unsafe_allow_html=True)

st.markdown(f"""<div class="footer">
  <div class="footer-l">
    <span>{t("footer_depto", LANG)}</span>
    <span style="color:rgba(255,255,255,.08)">|</span>
    <span>{t("footer_app", LANG)}</span>
  </div>
  <div class="footer-r">GEE · Sentinel-2 SR · RF v3 · {t("footer_texto", LANG)}</div>
</div>""", unsafe_allow_html=True)
