// El visor: banco de trabajo geoespacial.
//
// MapLibre con teselas de Esri, que no piden clave. CARTO empezo a exigirla y
// sus teselas salen marcadas "KEY REQUIRED"; la app de Streamlit ya tuvo que
// cambiarse por eso mismo.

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

  const si = $("#idioma");
  si.innerHTML = Object.entries(E.idiomas)
    .map(([k, v]) => `<option value="${k}"${k === E.lang ? " selected" : ""}>${v}</option>`).join("");
  si.onchange = () => {
    const u = new URL(location.href);
    u.searchParams.set("lang", si.value);
    location.href = u.toString();
  };

  $("#gee-insignia").textContent = E.t.insignia_gee;
  $("#gee-insignia").toggleAttribute("data-off", !E.gee.ok);
  $("#gee-insignia").title = E.gee.ok ? E.t.gee_activo : E.t.gee_inactivo;
  $("#gee-nota").textContent = E.gee.ok ? E.t.gee_activo : E.t.gee_falta;

  const ff = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "short", day: "2-digit" });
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
    if (!midiendo) return;
    medidos.push([ev.lngLat.lng, ev.lngLat.lat]);
    pintarMedida();
  });
  mapa.on("dblclick", ev => { if (midiendo) { ev.preventDefault(); modoMedir(false); } });

  // Controles
  $("#sel-fecha").onchange = cargarNorma;
  $("#sel-param").onchange = aplicarParametro;
  $("#chk-cauce").onchange = ev => {
    const v = ev.target.checked ? "visible" : "none";
    for (const c of ["cauce", "cauce-halo"]) mapa.setLayoutProperty(c, "visibility", v);
  };
  $("#pd-cerrar").onclick = () => { $("#panel-der").hidden = true; elegida = null; refrescar(); };
  $("#t-ajustar").onclick = () => mapa.fitBounds(limites(), { padding: 90 });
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
