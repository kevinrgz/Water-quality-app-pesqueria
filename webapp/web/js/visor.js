// El visor: banco de trabajo geoespacial.
//
// MapLibre con teselas de Esri, que no piden clave. CARTO empezo a exigirla y
// sus teselas salen marcadas "KEY REQUIRED"; la app de Streamlit ya tuvo que
// cambiarse por eso mismo.

import { montar as montarReporte } from "./reporte.js";

const $ = s => document.querySelector(s);
const api = (ruta, qs) =>
  fetch(`/api/${ruta}${qs ? "?" + new URLSearchParams(qs) : ""}`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });

const COLOR = { cumple: "#34d399", vigilancia: "#fbbf24", excede: "#f87171",
                sin_norma: "#8eaac8", sin_dato: "#3b4a5c" };

const BASES = {
  satelite: {
    clave: "base_satelite",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
    credito: "Esri · Maxar · Earthstar Geographics",
  },
  oscuro: {
    clave: "base_oscuro",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}",
    credito: "Esri — Dark Gray Canvas",
  },
  relieve: {
    clave: "base_relieve",
    url: "https://server.arcgisonline.com/ArcGIS/rest/services/World_Terrain_Base/MapServer/tile/{z}/{y}/{x}",
    credito: "Esri — World Terrain",
  },
};

let E = null, mapa = null, base = "satelite", estados = {}, elegida = null;
let midiendo = false, medidos = [];
let capaGEE = null, peticionGEE = 0, areaSubida = null;
let eligiendoPunto = false;

const idiomaInicial = () =>
  new URLSearchParams(location.search).get("lang")
  || (navigator.language || "es").slice(0, 2);

function textos() {
  document.documentElement.lang = E.lang;
  for (const n of document.querySelectorAll("[data-t]")) {
    const s = E.t[n.dataset.t];
    if (s != null) n.textContent = s;
  }
  document.title = `${E.t.visor} — ${E.t.marca}, ${E.t.marca_sub}`;
}

// ── Mapa ────────────────────────────────────────────────────────────────────
function estiloBase(cual) {
  return {
    version: 8,
    // Sin esta URL las capas de simbolos no dibujan nada: MapLibre necesita de
    // donde sacar los glifos, y el estilo se arma a mano, no viene de un
    // proveedor que ya la traiga.
    glyphs: "https://demotiles.maplibre.org/font/{fontstack}/{range}.pbf",
    sources: { base: { type: "raster", tiles: [BASES[cual].url], tileSize: 256,
                       maxzoom: 19 } },
    layers: [{ id: "base", type: "raster", source: "base" }],
  };
}

function limites() {
  const b = new maplibregl.LngLatBounds();
  for (const e of E.estaciones) b.extend([e.lon, e.lat]);
  return b;
}

function pintarCapas() {
  // El cauce: la poligonal de las estaciones, ordenada aguas abajo. No es el
  // trazo real del rio, que serpentea; es lo que los datos miden.
  const linea = {
    type: "Feature", properties: {},
    geometry: { type: "LineString",
                coordinates: E.estaciones.map(e => [e.lon, e.lat]) },
  };
  mapa.addSource("cauce", { type: "geojson", data: linea });
  mapa.addLayer({ id: "cauce-halo", type: "line", source: "cauce",
    paint: { "line-color": "#22d3ee", "line-width": 7, "line-blur": 6,
             "line-opacity": 0.35 } });
  mapa.addLayer({ id: "cauce", type: "line", source: "cauce",
    paint: { "line-color": "#22d3ee", "line-width": 1.75 } });

  mapa.addSource("estaciones", { type: "geojson", data: fcEstaciones() });
  mapa.addLayer({ id: "est-halo", type: "circle", source: "estaciones",
    paint: { "circle-radius": 13, "circle-color": ["get", "color"],
             "circle-opacity": 0.18 } });
  mapa.addLayer({ id: "est", type: "circle", source: "estaciones",
    paint: { "circle-radius": ["case", ["get", "elegida"], 9, 6],
             "circle-color": ["get", "color"],
             "circle-stroke-width": ["case", ["get", "elegida"], 2.5, 1.5],
             "circle-stroke-color": "#ffffff" } });
  mapa.addLayer({ id: "est-nom", type: "symbol", source: "estaciones",
    layout: { "text-field": ["get", "n"], "text-size": 11,
              "text-offset": [0, -1.6], "text-font": ["Noto Sans Regular"],
              "text-allow-overlap": true },
    paint: { "text-color": "#ffffff", "text-halo-color": "#020a14",
             "text-halo-width": 1.5 } });

  // El orden importa: la capa espectral se mete siempre debajo del cauce,
  // porque la imagen es contexto y el dato de campo es lo que se consulta.
  if (capaGEE) ponerCapaGEE(capaGEE);

  mapa.addSource("area", { type: "geojson",
    data: areaSubida ? areaSubida.geojson
                     : { type: "FeatureCollection", features: [] } });
  mapa.addLayer({ id: "area-relleno", type: "fill", source: "area",
    paint: { "fill-color": "#22d3ee", "fill-opacity": 0.07 } });
  mapa.addLayer({ id: "area-borde", type: "line", source: "area",
    paint: { "line-color": "#22d3ee", "line-width": 1.5,
             "line-dasharray": [3, 2] } });

  mapa.addSource("medida", { type: "geojson",
    data: { type: "FeatureCollection", features: [] } });
  mapa.addLayer({ id: "medida-l", type: "line", source: "medida",
    paint: { "line-color": "#0ea5e9", "line-width": 2, "line-dasharray": [2, 1.5] } });
  mapa.addLayer({ id: "medida-p", type: "circle", source: "medida",
    filter: ["==", "$type", "Point"],
    paint: { "circle-radius": 4, "circle-color": "#ffffff",
             "circle-stroke-color": "#0ea5e9", "circle-stroke-width": 2 } });

  for (const capa of ["est", "est-halo"]) {
    mapa.on("click", capa, ev => elegir(ev.features[0].properties.id));
    mapa.on("mouseenter", capa, () => { if (!midiendo) mapa.getCanvas().style.cursor = "pointer"; });
    mapa.on("mouseleave", capa, () => { mapa.getCanvas().style.cursor = ""; });
  }
}

function fcEstaciones() {
  return {
    type: "FeatureCollection",
    features: E.estaciones.map(e => ({
      type: "Feature",
      geometry: { type: "Point", coordinates: [e.lon, e.lat] },
      properties: {
        id: e.id, n: String(e.numero), elegida: e.id === elegida,
        color: COLOR[estados[e.id] || "sin_dato"],
      },
    })),
  };
}

function refrescar() {
  if (mapa.getSource("estaciones")) mapa.getSource("estaciones").setData(fcEstaciones());
  for (const b of document.querySelectorAll("#lista-est button")) {
    b.setAttribute("aria-current", String(b.dataset.id === elegida));
    b.querySelector("i").style.setProperty("--c", COLOR[estados[b.dataset.id] || "sin_dato"]);
  }
}

// ── Estado por fecha y parametro ────────────────────────────────────────────
let normaCache = null;

async function cargarNorma() {
  const fecha = $("#sel-fecha").value;
  normaCache = await api("norma", { fecha });
  aplicarParametro();
  $("#e-fecha").textContent = fecha;
  if (elegida) abrirPanel(elegida);
}

function aplicarParametro() {
  const p = $("#sel-param").value;
  estados = {};
  for (const f of normaCache.filas) if (f.parametro === p) estados[f.estacion] = f.estado;
  refrescar();
}

// ── Panel de lectura ────────────────────────────────────────────────────────
function abrirPanelLibre(titulo, html) {
  $("#panel-der").hidden = false;
  $("#pd-titulo").textContent = titulo;
  $("#pd-cuerpo").innerHTML = html;
}

function abrirPanel(id) {
  const e = E.estaciones.find(x => x.id === id);
  if (!e) return;
  $("#panel-der").hidden = false;
  $("#pd-titulo").textContent = `${E.t.estacion} ${e.numero}`;
  const filas = normaCache.filas.filter(f => f.estacion === id);
  const lista = filas.map(f =>
    `<li data-estado="${f.estado}"><i style="--c:${COLOR[f.estado]}"></i>` +
    `<span class="nom">${E.params[f.parametro] || f.parametro}</span>` +
    `<span class="val">${f.valor >= 100 ? f.valor.toFixed(0) : f.valor.toFixed(2)} ` +
    `${E.unidades[f.parametro] || ""}</span></li>`).join("");
  $("#pd-cuerpo").innerHTML =
    `<p class="rotulo" style="margin-bottom:var(--s15)">${E.t.lectura_en} ${normaCache.fecha}` +
    ` · ${e.km} km</p>` +
    (filas.length ? `<ul class="lecturas">${lista}</ul>`
                  : `<p class="nota">${E.t.vacio_serie}</p>`);
}

function elegir(id, volar = true) {
  elegida = id;
  refrescar();
  abrirPanel(id);
  const e = E.estaciones.find(x => x.id === id);
  if (volar && e) mapa.flyTo({ center: [e.lon, e.lat], zoom: Math.max(mapa.getZoom(), 12), speed: 0.9 });
}

// ── Área de estudio ─────────────────────────────────────────────────────────
// Lo que define el area en una peticion. Va la clave del archivo subido
// cuando la hay: con ella el servidor recorta por el contorno de verdad y no
// por el rectangulo que lo envuelve. El bbox se manda igual, porque si el
// servidor se reinicio y perdio la figura, con el rectangulo al menos
// responde algo — y lo dice en "recorte_exacto".
function recorte() {
  const r = { bbox: bboxActual().join(",") };
  if (areaSubida && areaSubida.clave) r.area = areaSubida.clave;
  return r;
}

// Si se pidio recortar por el area subida y el servidor ya no tiene su
// figura —se reinicio—, responde con el rectangulo. Hay que decirlo: las
// cifras de un rectangulo no son las del contorno, y callarlo seria dar por
// buena una medida de otra superficie.
function avisarRecorte(d) {
  if (!areaSubida || !areaSubida.clave) return;
  const info = $("#area-info");
  if (d && d.recorte_exacto === false) {
    info.setAttribute("data-mal", "");
    info.textContent = E.t.recorte_perdido;
  }
}

function bboxActual() {
  return areaSubida ? areaSubida.bbox : E.gee.bbox;
}

function limitesActuales() {
  if (!areaSubida) return limites();
  const [a, b, c, d] = areaSubida.bbox;
  return new maplibregl.LngLatBounds([a, b], [c, d]);
}

function pintarArea() {
  const src = mapa.getSource("area");
  if (src) src.setData(areaSubida ? areaSubida.geojson
                                  : { type: "FeatureCollection", features: [] });
}

function textoArea(d) {
  const n = new Intl.NumberFormat(E.lang);
  const trozos = [`${n.format(d.area_km2 ?? 0)} km²`,
                  `${n.format(d.vertices)} ${E.t.area_vertices}`];
  // El numero de partes solo se dice si hay mas de una: con una sola sobra, y
  // asi no hay que arrastrar singular y plural en tres idiomas.
  if (d.partes > 1) trozos.splice(1, 0, `${d.partes} ${E.t.area_partes}`);
  if (d.crs_origen) trozos.push(`${E.t.area_crs}: ${d.crs_origen}`);
  // Lo que se le hizo al archivo se dice, no se hace en silencio: si el area
  // dibujada no es exactamente la que subio, tiene que saberlo.
  if (d.reparado) trozos.push(E.t.area_reparado);
  if (d.simplificado) trozos.push(E.t.area_simplificado);
  return trozos.join(" · ");
}

async function subirArea(archivo) {
  const info = $("#area-info");
  info.hidden = false; info.removeAttribute("data-mal");
  info.textContent = E.t.subiendo;
  const cuerpo = new FormData();
  cuerpo.append("archivo", archivo);
  try {
    const r = await fetch("/api/area", { method: "POST", body: cuerpo });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || r.status);
    areaSubida = d;
    pintarArea();
    $("#area-actual").textContent = d.nombre;
    info.textContent = textoArea(d);
    $("#area-quitar").hidden = false;
    mapa.fitBounds(limitesActuales(), { padding: 60 });
    ajustarCampo();
    if ($("#sel-indice") && $("#sel-indice").value) pedirCapa();
  } catch (err) {
    console.error(err);
    info.setAttribute("data-mal", "");
    info.textContent = String(err.message || err);
  }
}

// Tomar como area lo que se ve en pantalla. Sin esto, para mirar su propio
// municipio hay que fabricar un shapefile primero, y eso deja fuera a
// cualquiera que no sepa hacerlo — justo a quien mas le serviria la
// herramienta. Earth Engine ya responde en cualquier parte del mundo; lo que
// faltaba era la puerta de entrada.
function areaDeLaVista() {
  const b = mapa.getBounds();
  const [o, s_, e, n] = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
  const anillo = [[o, s_], [e, s_], [e, n], [o, n], [o, s_]];
  // Area del rectangulo por la formula del coseno de la latitud media: no
  // hace falta precision geodesica para una cifra que solo orienta.
  const latMedia = (s_ + n) / 2 * Math.PI / 180;
  const km2 = Math.abs((e - o) * 111.32 * Math.cos(latMedia)) *
              Math.abs((n - s_) * 110.57);
  areaSubida = {
    nombre: E.t.area_vista_nombre,
    bbox: [o, s_, e, n],
    area_km2: Math.round(km2 * 10) / 10,
    vertices: 4, partes: 1,
    geojson: { type: "FeatureCollection", features: [{
      type: "Feature", properties: {},
      geometry: { type: "Polygon", coordinates: [anillo] } }] },
  };
  pintarArea();
  $("#area-actual").textContent = areaSubida.nombre;
  const info = $("#area-info");
  info.hidden = false; info.removeAttribute("data-mal");
  info.textContent = textoArea(areaSubida);
  $("#area-quitar").hidden = false;
  $("#sel-area").value = "";
  ajustarCampo();
  if ($("#sel-indice") && $("#sel-indice").value) pedirCapa();
}

// Cuantas estaciones de campo caen dentro del area que se esta mirando.
// Importa porque las capas de satelite valen en cualquier parte del mundo
// pero las muestras no: se tomaron en el Pesqueria y en ningun otro sitio.
// Ensenar "Oxigeno disuelto, 14 ene 2019" sobre una laguna de Quintana Roo
// sugiere que ahi hay una medicion, y no la hay.
function estacionesEnArea() {
  const [o, s_, e, n] = bboxActual();
  return E.estaciones.filter(p => p.lon >= o && p.lon <= e &&
                                  p.lat >= s_ && p.lat <= n).length;
}

function ajustarCampo() {
  const n = estacionesEnArea();
  const grupo = $("#sel-param").closest(".grupo");
  const gfecha = $("#sel-fecha").closest(".grupo");
  const aviso = $("#campo-aviso");
  for (const g of [grupo, gfecha]) g.hidden = n === 0;
  aviso.hidden = n > 0;
  if (n === 0) aviso.textContent = E.t.campo_fuera;
}

function quitarArea() {
  areaSubida = null;
  pintarArea();
  $("#area-actual").textContent = E.t.area_tramo;
  $("#area-info").hidden = true;
  $("#area-quitar").hidden = true;
  $("#sel-area").value = "";
  mapa.fitBounds(limites(), { padding: 90 });
  ajustarCampo();
  if ($("#sel-indice") && $("#sel-indice").value) pedirCapa();
}

// ── Capa espectral ──────────────────────────────────────────────────────────
function quitarCapaGEE() {
  if (mapa.getLayer("gee")) mapa.removeLayer("gee");
  if (mapa.getSource("gee")) mapa.removeSource("gee");
}

function ponerCapaGEE(datos) {
  quitarCapaGEE();
  mapa.addSource("gee", { type: "raster", tiles: [datos.url], tileSize: 256 });
  const op = +$("#sel-opacidad").value / 100;
  // beforeId: por debajo del cauce. Si el cauce aun no existe, va al final y
  // pintarCapas la volvera a colocar cuando toque.
  mapa.addLayer({ id: "gee", type: "raster", source: "gee",
                  paint: { "raster-opacity": op } },
                mapa.getLayer("area-relleno") ? "area-relleno"
                : (mapa.getLayer("cauce-halo") ? "cauce-halo" : undefined));
}

function rampa(vis) {
  const caja = $("#gee-rampa");
  if (!vis.palette) { caja.hidden = true; return; }
  caja.hidden = false;
  $("#rampa-barra").style.background = `linear-gradient(90deg, ${vis.palette.join(",")})`;
  $("#rampa-min").textContent = vis.min;
  $("#rampa-max").textContent = vis.max;
}


// ── Perfil, GeoTIFF y GIF sobre la capa puesta ──────────────────────────────
// Las tres salen del mismo compuesto que se esta viendo, asi que no tienen
// sentido sin capa: se apagan en cuanto no hay.

function accionesCapa(hay) {
  for (const id of ["b-tif", "b-gif"]) $("#" + id).disabled = !hay;
  $("#b-perfil").disabled = !hay || !perfilPosible();
  if (!hay) {
    modoPerfil(false);
    $("#capa-salida").hidden = true;
    $("#capa-aviso").hidden = true;
  }
}

function modoPerfil(on) {
  eligiendoPunto = on;
  $("#b-perfil").setAttribute("aria-pressed", String(on));
  document.querySelector(".banco").classList.toggle("eligiendo", on);
  const aviso = $("#capa-aviso");
  aviso.hidden = !on;
  if (on) aviso.textContent = E.t.perfil_pide;
}

// RGB no es un indice: tres bandas no dan una serie de un solo numero. El
// boton se apaga en vez de dejar que el servidor conteste 400.
function perfilPosible() {
  return capaGEE && capaGEE.indice !== "RGB";
}

// ---------------------------------------------------------------- periodo

// El periodo tal y como este puesto ahora en los dos calendarios.
function periodo() {
  return [$("#f-inicio").value, $("#f-fin").value];
}

// Ventana de 45 dias centrada en una fecha de muestreo: bastante ancha para
// que la mediana tenga escenas, bastante estrecha para no mezclar dos
// temporadas distintas.
function ventana(fecha) {
  const d = new Date(fecha + "T00:00:00");
  const a = new Date(d); a.setDate(a.getDate() - 22);
  const b = new Date(d); b.setDate(b.getDate() + 23);
  const iso = x => x.toISOString().slice(0, 10);
  return [iso(a), iso(b)];
}

// "1 escenas" canta. Intl sabe de plurales en los tres idiomas; una regla
// propia con n === 1 valdria aqui, pero se rompe en cuanto entre un idioma
// con dual o con plural para el cero.
const plural = new Intl.PluralRules(document.documentElement.lang || "es");
const escenas = n => plural.select(n) === "one" ? E.t.escena_una : E.t.escenas;

const fechaCorta = iso => new Intl.DateTimeFormat(E.lang, {
  year: "numeric", month: "short", day: "numeric",
}).format(new Date(iso + "T00:00:00"));

// Cada indice viene de un satelite, y cada satelite tiene su primera imagen.
// Landsat llega a 2013 y Sentinel-2 solo a 2017: poner el mismo minimo a los
// dos esconderia cuatro anos de termicas que si se pueden pedir.
function limitesPeriodo() {
  const cob = (E.gee.cobertura || {})[$("#sel-indice").value];
  return [cob ? cob.desde : null, E.gee.hoy, cob ? cob.mision : null];
}

// El calendario nativo se pinta SIEMPRE en el idioma del navegador, no en el
// de la pagina: no hay forma de cambiarlo sin escribir un calendario propio,
// y uno propio se maneja peor con teclado y con lector de pantalla. Asi que
// se deja el nativo y se escribe debajo el periodo en el idioma elegido.
// "02/06/2019" puede ser el 2 de junio o el 6 de febrero; "6 feb 2019" no.
function ecoPeriodo() {
  const [a, b] = periodo();
  const eco = $("#periodo-eco");
  eco.hidden = !(a && b);
  if (a && b) eco.textContent = `${fechaCorta(a)} – ${fechaCorta(b)}`;
}

function ponerLimites() {
  const [desde, hoy, mision] = limitesPeriodo();
  for (const id of ["#f-inicio", "#f-fin"]) {
    const el = $(id);
    if (desde) el.min = desde; else el.removeAttribute("min");
    el.max = hoy;
  }
  const nota = $("#cobertura-nota");
  nota.hidden = !desde;
  if (!desde) return;
  nota.textContent = `${mision} · ${E.t.desde} ${fechaCorta(desde)}`;
  // Si el periodo cae antes del satelite recien elegido, se MUEVE ENTERO al
  // principio de la mision conservando su duracion. Recortar las dos fechas
  // contra el minimo las dejaria iguales, y un periodo de cero dias no trae
  // ninguna escena: el usuario pidio "tres meses", no "un instante".
  const ini = $("#f-inicio"), fin = $("#f-fin");
  if (!ini.value || !fin.value) return;
  if (fin.value < desde) {
    const dias = Math.round(
      (new Date(fin.value) - new Date(ini.value)) / 86400000);
    const corrido = new Date(desde + "T00:00:00");
    corrido.setDate(corrido.getDate() + Math.max(dias, 1));
    ini.value = desde;
    fin.value = [corrido.toISOString().slice(0, 10), hoy].sort()[0];
  } else if (ini.value < desde) {
    ini.value = desde;
  }
  ecoPeriodo();
}

// Lo que esta mal, dicho en una frase, o null si no hay nada que decir. Se
// comprueba aqui ademas de en el servidor: no para fiarse del navegador,
// sino para no gastar un viaje de ida y vuelta en decir algo que ya se sabe.
function problemaPeriodo() {
  const [ini, fin] = periodo();
  if (!ini || !fin) return E.t.per_falta;
  if (fin < ini) return E.t.per_invertido;
  const [desde, hoy, mision] = limitesPeriodo();
  if (desde && fin < desde)
    return `${E.t.per_antes} ${mision}, ${fechaCorta(desde)}.`;
  if (ini > hoy) return E.t.per_futuro;
  return null;
}

// Traduce los motivos que manda el servidor. Van como codigo y no como frase
// hecha justamente para poder decirlos en los tres idiomas.
function motivoPeriodo(texto) {
  const [codigo, desde, mision] = String(texto).split(":");
  if (codigo === "antes_de_la_mision")
    return `${E.t.per_antes} ${mision}, ${fechaCorta(desde)}.`;
  return { fecha_mal_formada: E.t.per_falta,
           fin_antes_de_inicio: E.t.per_invertido,
           periodo_en_el_futuro: E.t.per_futuro }[codigo] || texto;
}

async function pedirPerfil(lngLat) {
  modoPerfil(false);
  const [ini, fin] = periodo();
  abrirPanelLibre(E.t.perfil_titulo, `<p class="nota">${E.t.gee_trabajando}</p>`);
  try {
    const d = await api("perfil", {
      indice: capaGEE.indice, lat: lngLat.lat.toFixed(5),
      lon: lngLat.lng.toFixed(5), inicio: ini, fin,
      nubes: $("#sel-nubes").value });
    abrirPanelLibre(E.t.perfil_titulo, d.vacio || !d.puntos.length
      ? `<p class="nota">${E.t.perfil_vacio}</p>`
      : perfilHTML(d));
  } catch {
    abrirPanelLibre(E.t.perfil_titulo, `<p class="nota">${E.t.capa_error}</p>`);
  }
}

function perfilHTML(d) {
  // M es el margen izquierdo: tiene que caber la etiqueta del eje
  // completa ("-0.35" son ~30 px), o el viewBox la recorta.
  const W = 300, H = 110, M = 36;
  const vs = d.puntos.map(p => p.valor);
  const lo = Math.min(...vs, d.vis.min), hi = Math.max(...vs, d.vis.max);
  const x = i => M + (i / Math.max(1, d.puntos.length - 1)) * (W - M - 6);
  const y = v => 6 + (1 - (v - lo) / (hi - lo || 1)) * (H - 6 - M);
  const linea = d.puntos.map((p, i) =>
    `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.valor).toFixed(1)}`).join(" ");
  const pts = d.puntos.map((p, i) =>
    `<circle class="perfil-punto" cx="${x(i).toFixed(1)}" cy="${y(p.valor).toFixed(1)}" r="2">` +
    `<title>${p.fecha} · ${p.valor}</title></circle>`).join("");
  const n = new Intl.NumberFormat(E.lang);
  return `
    <p class="dato-pareja"><span>${E.t.coordenadas}</span>
      <b>${d.lat.toFixed(4)}°, ${d.lon.toFixed(4)}°</b></p>
    <svg class="perfil-gfx" viewBox="0 0 ${W} ${H}" role="img"
         aria-label="${E.t.perfil_titulo}">
      <line class="perfil-eje" x1="${M}" x2="${W - 6}" y1="${y(lo)}" y2="${y(lo)}"/>
      <text class="gfx-rotulo" x="${M - 6}" y="11" text-anchor="end">${n.format(Math.round(hi * 100) / 100)}</text>
      <text class="gfx-rotulo" x="${M - 6}" y="${y(lo) + 3}" text-anchor="end">${n.format(Math.round(lo * 100) / 100)}</text>
      <path class="perfil-linea" d="${linea}"/>${pts}
    </svg>
    <p class="nota">${E.t.perfil_escenas.replace("{v}", d.validas).replace("{n}", d.escenas)}</p>
    <p class="nota">${E.t.perfil_nota}</p>`;
}

async function pedirSalida(cual, boton) {
  const [ini, fin] = periodo();
  const salida = $("#capa-salida");
  boton.setAttribute("aria-busy", "true");
  salida.hidden = false;
  salida.textContent = E.t.gee_trabajando;
  try {
    const d = await api(cual, { indice: capaGEE.indice, inicio: ini, fin,
                                nubes: $("#sel-nubes").value,
                                ...recorte() });
    if (d.vacio) { salida.textContent = E.t.capa_vacia; return; }
    // El enlace lo abre el usuario: es su descarga, no una que yo dispare.
    const abrir = `<a href="${d.url}" target="_blank" rel="noopener">${E.t.abrir}</a>`;
    if (cual === "descarga") {
      const esc = E.t.tif_escala.replace("{s}", d.escala).replace("{crs}", d.crs);
      salida.innerHTML = `${E.t.tif_listo} · ${esc} · ${abrir}` +
        (d.nativa ? "" : `<br>${E.t.tif_remuestreo}`);
    } else {
      salida.innerHTML =
        `${E.t.gif_cuadros.replace("{n}", d.cuadros)} · ${abrir}`;
    }
  } catch {
    salida.textContent = E.t.capa_error;
  } finally {
    boton.removeAttribute("aria-busy");
  }
}


// ── Capas de contexto y océano ──────────────────────────────────────────────
// Van por debajo del trazo del cauce y de las estaciones: son el fondo sobre
// el que se lee el rio, no lo que hay que leer.

// Niño 3.4: 5°N-5°S, 170°O-120°O. Es la caja con la que NOAA define El Niño.
const NINO34 = [[-170, -5], [-120, -5], [-120, 5], [-170, 5], [-170, -5]];
const VISTA_OCEANO = [[-178, -22], [-78, 36]];

function debajoDe() {
  for (const id of ["gee", "area-relleno", "cauce-halo"])
    if (mapa.getLayer(id)) return id;
  return undefined;
}

function quitarCapa(id) {
  if (mapa.getLayer(id)) mapa.removeLayer(id);
  if (mapa.getSource(id)) mapa.removeSource(id);
}

function ponerRaster(id, url, opacidad = 0.8, zoomMax = null) {
  quitarCapa(id);
  const fuente = { type: "raster", tiles: [url], tileSize: 256 };
  // Pasado el zoom nativo del raster no hay mas detalle que pedir: se amplia
  // la ultima tesela en vez de descargar teselas vacias.
  if (zoomMax) fuente.maxzoom = zoomMax;
  mapa.addSource(id, fuente);
  mapa.addLayer({ id, type: "raster", source: id,
                  paint: { "raster-opacity": opacidad } }, debajoDe());
}

function degradado(barra, vis) {
  barra.style.background =
    `linear-gradient(90deg, ${(vis.palette || []).join(", ")})`;
}

// Cada capa de contexto con su casilla, su leyenda y como se pinta. Antes
// esto era un if/else para dos capas; con la tercera ya tocaba tabla.
const CONTEXTO_UI = {
  JRC: { chk: "chk-jrc", caja: "jrc-rampa", opacidad: 0.85,
         pinta: d => degradado($("#jrc-barra"), d.vis) },
  WORLDCOVER: { chk: "chk-wc", caja: "leyenda-wc", opacidad: 0.7,
    pinta: d => { $("#leyenda-wc").innerHTML = d.clases.map(c =>
      `<li><i style="--c:${E.gee.wc_colores[c]}"></i>` +
      `${E.gee.worldcover[c] || c}</li>`).join(""); } },
  DEM: { chk: "chk-dem", caja: "dem-rampa", opacidad: 0.8,
    pinta: d => {
      degradado($("#dem-barra"), d.vis);
      // El rango lo calcula el servidor sobre el area, asi que la leyenda
      // cambia con el sitio: no sirve un 0-3000 escrito a mano.
      $("#dem-min").textContent = `${d.vis.min} ${d.unidad}`;
      $("#dem-max").textContent = `${d.vis.max} ${d.unidad}`;
    } },
};

// Rasteres propios de alta resolucion. El servidor los sirve como teselas y
// no expone el GeoTIFF, asi que aqui no hay boton de descarga: la imagen se
// mira, no se baja. Es a proposito, no un olvido.
function montarPropias() {
  const lista = E.propias || [];
  if (!lista.length) return;
  $("#grupo-propias").hidden = false;

  // El nombre sale de rasters/nombres.json y la fecha del propio archivo, en
  // el formato del idioma. Mostrar "amm_2026_20260319_TCI_2.5m" sirve para
  // quien hizo el archivo y para nadie mas.
  const titulo = r => {
    const n = r.nombre ? (r.nombre[E.lang] || r.nombre.es) : null;
    const base = n || r.clave.replace(/_/g, " ");
    return r.fecha ? `${base} · ${fechaCorta(r.fecha)}` : base;
  };

  $("#lista-propias").innerHTML = lista.map(r => `
    <label class="casilla"><input type="checkbox" data-propia="${r.clave}">
      <span>${titulo(r)}</span></label>
    <p class="nota nota-propia">${
      E.t.propias_detalle.replace("{r}", r.resolucion)}</p>`).join("");

  const encendidas = () =>
    [...document.querySelectorAll("[data-propia]")].filter(c => c.checked);

  for (const chk of document.querySelectorAll("[data-propia]")) {
    chk.onchange = ev => {
      const clave = ev.target.dataset.propia;
      const r = lista.find(x => x.clave === clave);
      const id = "propia-" + clave;
      if (!ev.target.checked) {
        quitarCapa(id);
      } else {
        ponerRaster(id,
          `/api/propia/${encodeURIComponent(clave)}/{z}/{x}/{y}.png?v=${r.v}`,
          opacidadPropias(), r.zoom_max);
        const [o, s_, e, n] = r.bbox;
        mapa.fitBounds(new maplibregl.LngLatBounds([o, s_], [e, n]),
                       { padding: 40 });
      }
      $("#propias-opacidad").hidden = encendidas().length === 0;
    };
  }

  // Con dos fechas del mismo sitio, bajarle la opacidad a la de encima es la
  // forma mas directa de ver que cambio entre una y otra.
  $("#rng-propias").oninput = () => {
    const v = opacidadPropias();
    for (const chk of encendidas()) {
      const id = "propia-" + chk.dataset.propia;
      if (mapa.getLayer(id)) mapa.setPaintProperty(id, "raster-opacity", v);
    }
  };
}

const opacidadPropias = () => Number($("#rng-propias").value) / 100;

// El DEM no depende del periodo ni del indice, asi que no pasa por
// pedirSalida: no tiene escenas que contar ni fechas que mandar.
async function descargarDEM(boton) {
  const salida = $("#dem-salida");
  boton.setAttribute("aria-busy", "true");
  salida.hidden = false;
  salida.textContent = E.t.gee_trabajando;
  try {
    const d = await api("descarga_contexto",
                        { capa: "DEM", ...recorte() });
    const abrir = `<a href="${d.url}" target="_blank" rel="noopener">${E.t.abrir}</a>`;
    salida.innerHTML = `${E.t.tif_listo} · ` +
      `${E.t.tif_escala.replace("{s}", d.escala).replace("{crs}", "EPSG:4326")}` +
      ` · ${abrir}`;
  } catch {
    salida.textContent = E.t.capa_error;
  } finally {
    boton.removeAttribute("aria-busy");
  }
}

async function capaContexto(cual, encendida) {
  const cfg = CONTEXTO_UI[cual];
  const id = "ctx-" + cual.toLowerCase();
  const caja = $("#" + cfg.caja);
  if (!encendida) { quitarCapa(id); caja.hidden = true; return; }
  try {
    const d = await api("contexto", { capa: cual, ...recorte() });
    avisarRecorte(d);
    ponerRaster(id, d.url, cfg.opacidad);
    caja.hidden = false;
    cfg.pinta(d);
  } catch {
    $("#" + cfg.chk).checked = false;
    caja.hidden = true;
  }
}

function cajaNino(mostrar) {
  if (!mostrar) {
    for (const c of ["nino34-linea", "nino34-texto"])
      if (mapa.getLayer(c)) mapa.removeLayer(c);
    if (mapa.getSource("nino34")) mapa.removeSource("nino34");
    return;
  }
  if (mapa.getSource("nino34")) return;
  mapa.addSource("nino34", { type: "geojson", data: {
    type: "Feature", properties: { nombre: "Niño 3.4" },
    geometry: { type: "Polygon", coordinates: [NINO34] } } });
  mapa.addLayer({ id: "nino34-linea", type: "line", source: "nino34",
    paint: { "line-color": "#22d3ee", "line-width": 1.5,
             "line-dasharray": [3, 2] } });
  // Sin rotulo la caja es un rectangulo sin explicacion. Es de donde sale el
  // ONI que usa la seccion de ENSO, y conviene que se vea dicho.
  mapa.addLayer({ id: "nino34-texto", type: "symbol", source: "nino34",
    layout: { "text-field": ["get", "nombre"], "text-size": 11,
              "text-font": ["Noto Sans Regular"], "text-offset": [0, -1.2] },
    paint: { "text-color": "#22d3ee", "text-halo-color": "#020a14",
             "text-halo-width": 1.5 } });
}

async function capaOceano() {
  const cual = $("#sel-oceano").value;
  const info = $("#oceano-info"), rampa = $("#oceano-rampa");
  $("#campo-mes").hidden = !cual;
  if (!cual) {
    quitarCapa("oceano"); cajaNino(false);
    info.hidden = true; rampa.hidden = true;
    // Volver al tramo: quien quita la capa oceanica quiere ver el rio otra
    // vez, y a zoom 2 no lo encuentra solo. Usa limitesActuales y no
    // limites, para respetar el area que el usuario haya subido.
    mapa.fitBounds(limitesActuales(), { padding: 90 });
    return;
  }
  // Sin esto no se ve nada: el tramo esta tierra adentro y estas capas solo
  // tienen dato sobre el mar. Se abre el encuadre al Pacifico oriental.
  mapa.fitBounds(VISTA_OCEANO, { padding: 30 });
  cajaNino(true);
  info.hidden = false; info.textContent = E.t.cargando;
  const [anio, mes] = $("#sel-mes").value.split("-");
  try {
    const d = await api("oceano", { capa: cual, anio, mes });
    if (d.vacio) { quitarCapa("oceano"); info.textContent = E.t.oceano_vacio;
                   rampa.hidden = true; return; }
    ponerRaster("oceano", d.url, 0.85);
    rampa.hidden = false;
    degradado($("#oc-barra"), d.vis);
    $("#oc-min").textContent = `${d.vis.min} ${d.unidad}`;
    $("#oc-max").textContent = `${d.vis.max} ${d.unidad}`;
    info.textContent = [d.credito, d.sensor && `${E.t.sensor}: ${d.sensor}`]
      .filter(Boolean).join(" · ");
  } catch {
    quitarCapa("oceano"); info.textContent = E.t.capa_error; rampa.hidden = true;
  }
}

async function pedirCifras(boton) {
  const caja = $("#cifras");
  boton.setAttribute("aria-busy", "true");
  caja.hidden = false;
  caja.innerHTML = `<p class="nota">${E.t.gee_trabajando}</p>`;
  try {
    const d = await api("estadisticas", recorte());
  avisarRecorte(d);
    const n = new Intl.NumberFormat(E.lang, { maximumFractionDigits: 1 });
    const filas = [[E.t.rep_area_calc, `${n.format(d.area_km2)} km²`]];
    // Cada cifra solo si vino. El backend omite la que no pudo medir, y
    // pintar "0" o "undefined" en su hueco seria peor que no pintar la fila.
    if (d.jrc) {
      const j = d.jrc;
      if (j.ocurrencia_media != null)
        filas.push([E.t.rep_occ_media, `${n.format(j.ocurrencia_media)} %`]);
      if (j.ocurrencia_max != null)
        filas.push([E.t.rep_occ_max, `${n.format(j.ocurrencia_max)} %`]);
      if (j.estacionalidad != null)
        filas.push([E.t.rep_estacionalidad,
                    `${n.format(j.estacionalidad)} ${E.t.meses_al_anio}`]);
    }
    let html = `<dl class="cifras-lista">${filas.map(([k, v]) =>
      `<div><dt>${k}</dt><dd>${v}</dd></div>`).join("")}</dl>`;
    if (d.lulc) {
      // Con su color al lado: la misma barra que la leyenda del mapa, para
      // que el porcentaje y lo que se ve encima sean la misma cosa.
      html += `<ul class="leyenda-wc">${d.lulc.map(([c, v]) =>
        `<li><i style="--c:${E.gee.wc_colores[c]}"></i>` +
        `${E.gee.worldcover[c] || c}<b class="pct">${n.format(v)} %</b></li>`
      ).join("")}</ul>`;
    }
    caja.innerHTML = html;
  } catch {
    caja.innerHTML = `<p class="nota">${E.t.capa_error}</p>`;
  } finally {
    boton.removeAttribute("aria-busy");
  }
}

async function pedirCapa() {
  const indice = $("#sel-indice").value;
  const info = $("#gee-info");
  if (!indice) {
    capaGEE = null; quitarCapaGEE();
    info.hidden = true; $("#gee-rampa").hidden = true;
    accionesCapa(false);
    $("#lst-nota").hidden = true;
    $("#campo-opacidad").hidden = true;
    return;
  }
  // Antes de pedir nada: si el periodo no se sostiene, se dice y se para.
  // Mandarlo igual gastaria una llamada para volver con un mapa en blanco.
  const mal = problemaPeriodo();
  $("#periodo-error").hidden = !mal;
  if (mal) {
    $("#periodo-error").textContent = mal;
    capaGEE = null; quitarCapaGEE();
    info.hidden = true; $("#gee-rampa").hidden = true;
    accionesCapa(false);
    return;
  }

  // Cada peticion lleva numero: si el usuario cambia de indice mientras la
  // anterior sigue en vuelo, la que llega tarde no debe pisar a la nueva.
  const mia = ++peticionGEE;
  info.hidden = false; info.toggleAttribute("data-cargando", true);
  info.textContent = E.t.cargando;

  const [ini, fin] = periodo();
  try {
    const d = await api("capa", { indice, inicio: ini, fin,
                                  nubes: $("#sel-nubes").value,
                                  ...recorte() });
    if (mia !== peticionGEE) return;
    info.toggleAttribute("data-cargando", false);
    if (d.vacio) {
      capaGEE = null; quitarCapaGEE();
      info.textContent = E.t.capa_vacia;
    accionesCapa(false);
    $("#lst-nota").hidden = true;
      $("#gee-rampa").hidden = true; $("#campo-opacidad").hidden = true;
      return;
    }
    capaGEE = d;
    ponerCapaGEE(d);
    accionesCapa(true);
    $("#campo-opacidad").hidden = false;
    rampa(d.vis);
    // LST no viene de Sentinel-2 ni pasa por la mascara QA60: decir lo
    // contrario seria describir mal de donde sale el numero.
    info.textContent = d.fuente
      ? `${d.escenas} ${escenas(d.escenas)} · ${d.fuente} · ${d.escala} m · ` +
        `${E.t.bandas} ${d.bandas}`
      : `${d.escenas} ${escenas(d.escenas)} · ${E.t.compuesto} · ` +
        `${E.t.bandas} ${d.bandas}`;
    $("#lst-nota").hidden = !d.fuente;
  } catch (err) {
    if (mia !== peticionGEE) return;
    console.error(err);
    info.toggleAttribute("data-cargando", false);
    info.textContent = E.t.capa_error;
    capaGEE = null; quitarCapaGEE();
    accionesCapa(false);
    $("#lst-nota").hidden = true;
  }
}

// Un deslizador dispara decenas de eventos; cada uno seria un compuesto de
// Sentinel-2. Se espera a que el usuario suelte.
function aplazar(fn, ms = 450) {
  let t; return (...a) => { clearTimeout(t); t = setTimeout(() => fn(...a), ms); };
}

// ── Medición ────────────────────────────────────────────────────────────────
const RADIO = 6371;
function km(a, b) {
  const r = Math.PI / 180;
  const p1 = a[1] * r, p2 = b[1] * r;
  const h = Math.sin((p2 - p1) / 2) ** 2 +
            Math.cos(p1) * Math.cos(p2) * Math.sin((b[0] - a[0]) * r / 2) ** 2;
  return 2 * RADIO * Math.asin(Math.sqrt(h));
}

function pintarMedida() {
  const f = medidos.map(c => ({ type: "Feature", geometry: { type: "Point", coordinates: c } }));
  if (medidos.length > 1)
    f.push({ type: "Feature", geometry: { type: "LineString", coordinates: medidos } });
  mapa.getSource("medida").setData({ type: "FeatureCollection", features: f });
  let total = 0;
  for (let i = 1; i < medidos.length; i++) total += km(medidos[i - 1], medidos[i]);
  $("#e-escala").textContent = medidos.length > 1
    ? `${total.toFixed(2)} km` : `${E.t.escala} —`;
}

function modoMedir(on) {
  midiendo = on;
  $("#t-medir").setAttribute("aria-pressed", String(on));
  mapa.getCanvas().style.cursor = on ? "crosshair" : "";
  let aviso = $("#aviso-medir");
  if (on && !aviso) {
    aviso = document.createElement("p");
    aviso.id = "aviso-medir"; aviso.className = "aviso-mapa";
    aviso.textContent = E.t.medir_ayuda;
    $("#mapa").append(aviso);
  } else if (!on && aviso) aviso.remove();
}

// ── Arranque ────────────────────────────────────────────────────────────────
async function arrancar(lang) {
  E = await api("arranque", { lang });
  textos();

  // El reporte se pide en el idioma que se esta viendo, no en el del servidor
  for (const a of document.querySelectorAll('a[href="/api/reporte"]'))
    a.href = `/api/reporte?lang=${E.lang}`;

  const si = $("#idioma");
  si.innerHTML = Object.entries(E.idiomas)
    .map(([k, v]) => `<option value="${k}"${k === E.lang ? " selected" : ""}>${v}</option>`).join("");
  si.onchange = () => {
    const u = new URL(location.href);
    u.searchParams.set("lang", si.value);
    location.href = u.toString();
  };

  const ff = new Intl.DateTimeFormat(E.lang,
    { year: "numeric", month: "short", day: "2-digit" });

  $("#gee-insignia").textContent = E.t.insignia_gee;
  $("#gee-insignia").toggleAttribute("data-off", !E.gee.ok);
  $("#gee-insignia").title = E.gee.ok ? E.t.gee_activo : E.t.gee_inactivo;

  if (E.gee.ok) {
    $("#gee-controles").hidden = false;
    $("#sel-indice").innerHTML =
      `<option value="">${E.t.ninguna}</option>` +
      Object.entries(E.gee.indices)
        .map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
    // El periodo es libre, como en Copernicus: dos fechas y punto. Pero las
    // de muestreo siguen a mano en un atajo, porque son las que importan en
    // esta tesis: mirar el satelite el dia que alguien estuvo en el rio.
    $("#sel-periodo").innerHTML =
      `<option value="">${E.t.elegir}</option>` +
      [...E.fechas].reverse().map(f => {
        const [a, b] = ventana(f);
        return `<option value="${a}/${b}">${ff.format(
          new Date(f + "T00:00:00"))} ±22 d</option>`;
      }).join("");
    // Arranca en el ultimo muestreo, que es lo que habia antes por defecto.
    const [a0, b0] = ventana(E.fechas[E.fechas.length - 1]);
    $("#f-inicio").value = a0;
    $("#f-fin").value = b0;
    ponerLimites();
    ecoPeriodo();

    $("#sel-oceano").innerHTML =
      `<option value="">${E.t.ninguna}</option>` +
      E.gee.oceano.map(k => `<option value="${k}">${E.t["cap_" + k]}</option>`).join("");
    // Los meses son los del muestreo, no un calendario entero: lo que
    // interesa es en que condiciones se tomo cada campana.
    const fm = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "long" });
    const meses = [...new Set(E.fechas.map(f => f.slice(0, 7)))].reverse();
    $("#sel-mes").innerHTML = meses.map(m =>
      `<option value="${m.replace("-", "-")}">` +
      `${fm.format(new Date(m + "-01T00:00:00"))}</option>`).join("");
  } else {
    // Sin credenciales no hay ninguna de estas capas: se ocultan enteros en
    // vez de dejar mandos que no pueden hacer nada.
    for (const g of [$("#chk-jrc"), $("#chk-wc"), $("#sel-oceano")])
      g.closest(".grupo").hidden = true;
    $("#gee-nota").hidden = false;
    $("#gee-nota").textContent = E.t.gee_falta;
  }

  $("#sel-fecha").innerHTML = [...E.fechas].reverse()
    .map(f => `<option value="${f}">${ff.format(new Date(f + "T00:00:00"))}</option>`).join("");
  $("#sel-param").innerHTML = Object.entries(E.params)
    .map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
  $("#sel-param").value = "OD_mg/L";

  $("#leyenda-v").innerHTML = ["cumple", "vigilancia", "excede", "sin_norma"].map(k =>
    `<li><i style="--c:${COLOR[k]}"></i>${E.t[k]}</li>`).join("");

  $("#bases").innerHTML = Object.entries(BASES).map(([k, b]) =>
    `<button type="button" role="radio" data-base="${k}" aria-checked="${k === base}">` +
    `${E.t[b.clave]}</button>`).join("");

  $("#lista-est").innerHTML = E.estaciones.map(e =>
    `<li><button type="button" data-id="${e.id}" aria-current="false">` +
    `<i></i>${E.t.estacion} ${e.numero}<span class="km">${e.km} km</span>` +
    `</button></li>`).join("");
  for (const b of document.querySelectorAll("#lista-est button"))
    b.onclick = () => elegir(b.dataset.id);

  mapa = new maplibregl.Map({
    container: "mapa", style: estiloBase(base),
    bounds: limites(), fitBoundsOptions: { padding: 90 },
    attributionControl: false,
  });
  mapa.addControl(new maplibregl.NavigationControl({ visualizePitch: false }), "bottom-right");
  mapa.addControl(new maplibregl.ScaleControl({ unit: "metric" }), "bottom-left");

  mapa.on("load", async () => {
    // Se reajusta aqui ademas de en el constructor: si el lienzo todavia no
    // tenia su tamano final al construirse, el encuadre inicial sale mal.
    mapa.fitBounds(limites(), { padding: 90, animate: false });
    pintarCapas();
    await cargarNorma();
    $("#e-cred").textContent = BASES[base].credito;
  });

  mapa.on("mousemove", ev => {
    $("#e-coord").textContent =
      `${ev.lngLat.lat.toFixed(5)}°, ${ev.lngLat.lng.toFixed(5)}°`;
  });
  mapa.on("move", () => { $("#e-zoom").textContent = `${E.t.zoom} ${mapa.getZoom().toFixed(1)}`; });

  mapa.on("click", ev => {
    if (eligiendoPunto) { pedirPerfil(ev.lngLat); return; }
    if (!midiendo) return;
    medidos.push([ev.lngLat.lng, ev.lngLat.lat]);
    pintarMedida();
  });
  mapa.on("dblclick", ev => { if (midiendo) { ev.preventDefault(); modoMedir(false); } });

  // Controles
  $("#b-cifras").onclick = ev => pedirCifras(ev.currentTarget);
  $("#chk-jrc").onchange = ev => capaContexto("JRC", ev.target.checked);
  $("#chk-wc").onchange = ev => capaContexto("WORLDCOVER", ev.target.checked);
  $("#chk-dem").onchange = ev => capaContexto("DEM", ev.target.checked);
  $("#b-dem-tif").onclick = ev => descargarDEM(ev.currentTarget);
  montarPropias();
  $("#sel-oceano").onchange = capaOceano;
  $("#sel-mes").onchange = () => { if ($("#sel-oceano").value) capaOceano(); };

  $("#t-reporte").onclick = () => {
    abrirPanelLibre(E.t.rep_descargar, '<div class="armar-reporte"></div>');
    montarReporte($("#pd-cuerpo .armar-reporte"), E,
                  () => recorte());
  };

  $("#b-perfil").onclick = () => modoPerfil(!eligiendoPunto);
  $("#b-tif").onclick = ev => pedirSalida("descarga", ev.currentTarget);
  $("#b-gif").onclick = ev => pedirSalida("animacion", ev.currentTarget);
  // Esc sale del modo sin tener que volver al boton
  document.addEventListener("keydown", ev => {
    if (ev.key === "Escape" && eligiendoPunto) modoPerfil(false);
  });
  accionesCapa(false);
    $("#lst-nota").hidden = true;

  $("#sel-fecha").onchange = cargarNorma;
  $("#sel-param").onchange = aplicarParametro;
  $("#chk-cauce").onchange = ev => {
    const v = ev.target.checked ? "visible" : "none";
    for (const c of ["cauce", "cauce-halo"]) mapa.setLayoutProperty(c, "visibility", v);
  };
  $("#sel-indice").onchange = () => { ponerLimites(); pedirCapa(); };
  // El atajo rellena los dos calendarios; a partir de ahi se pueden mover a
  // mano, que es de lo que se trata.
  $("#sel-periodo").onchange = ev => {
    if (!ev.target.value) return;
    const [a, b] = ev.target.value.split("/");
    $("#f-inicio").value = a; $("#f-fin").value = b;
    ecoPeriodo();
    pedirCapa();
  };
  for (const id of ["#f-inicio", "#f-fin"]) $(id).onchange = () => {
    // Al mover una fecha a mano, el atajo deja de describir lo que hay.
    $("#sel-periodo").value = "";
    ecoPeriodo();
    pedirCapa();
  };
  const nubesAplazado = aplazar(pedirCapa);
  $("#sel-nubes").oninput = ev => {
    $("#v-nubes").textContent = ev.target.value;
    if ($("#sel-indice").value) nubesAplazado();
  };
  $("#sel-opacidad").oninput = ev => {
    $("#v-opacidad").textContent = ev.target.value;
    if (mapa.getLayer("gee"))
      mapa.setPaintProperty("gee", "raster-opacity", +ev.target.value / 100);
  };

  $("#sel-area").onchange = ev => {
    const f = ev.target.files && ev.target.files[0];
    if (f) subirArea(f);
  };
  $("#area-quitar").onclick = quitarArea;
  $("#area-vista").onclick = areaDeLaVista;

  $("#pd-cerrar").onclick = () => { $("#panel-der").hidden = true; elegida = null; refrescar(); };
  $("#t-ajustar").onclick = () => mapa.fitBounds(limitesActuales(), { padding: 60 });
  $("#t-medir").onclick = () => modoMedir(!midiendo);
  $("#t-limpiar").onclick = () => {
    medidos = []; pintarMedida(); modoMedir(false);
    $("#e-escala").textContent = "—";
  };

  $("#bases").onclick = ev => {
    const b = ev.target.closest("button[data-base]");
    if (!b || b.dataset.base === base) return;
    base = b.dataset.base;
    for (const o of document.querySelectorAll("#bases button"))
      o.setAttribute("aria-checked", String(o.dataset.base === base));
    // Cambiar el estilo borra las capas propias, asi que se vuelven a poner
    mapa.setStyle(estiloBase(base));
    mapa.once("styledata", () => {
      if (!mapa.getSource("estaciones")) { pintarCapas(); refrescar(); pintarMedida(); }
      $("#e-cred").textContent = BASES[base].credito;
    });
  };

  document.addEventListener("keydown", ev => {
    if (ev.key === "Escape" && midiendo) modoMedir(false);
  });
}

arrancar(idiomaInicial()).catch(err => {
  console.error(err);
  document.querySelector(".lienzo").innerHTML =
    `<p class="aviso-mapa">No se pudieron leer los datos. / The data could not be read. ` +
    `/ Não foi possível ler os dados.</p>`;
});
