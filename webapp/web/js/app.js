import { tramo } from "./tramo.js";
import { grafica } from "./grafica.js";
import { grafica as ensoGrafica, tabla as ensoTabla } from "./enso.js";

const $ = s => document.querySelector(s);
const api = (ruta, qs) =>
  fetch(`/api/${ruta}${qs ? "?" + new URLSearchParams(qs) : ""}`)
    .then(r => { if (!r.ok) throw new Error(r.status); return r.json(); });

let E = null;       // el paquete de arranque
let mandoTramo = null;

// ── Idioma ──────────────────────────────────────────────────────────────────
// El idioma viaja en el fragmento de consulta, no en memoria del navegador:
// así una liga compartida llega en el idioma en que se compartió.
const idiomaInicial = () =>
  new URLSearchParams(location.search).get("lang")
  || (navigator.language || "es").slice(0, 2);

function pintarTextos() {
  document.documentElement.lang = E.lang;
  for (const n of document.querySelectorAll("[data-t]")) {
    const s = E.t[n.dataset.t];
    if (s == null) continue;
    n.textContent = n.dataset.t === "hero_h1" ? s.replace("{km}", E.resumen.km) : s;
  }
  // Lo que no es texto visible pero si lo lee alguien: alt y aria-label
  for (const n of document.querySelectorAll("[data-t-alt]")) {
    const s = E.t[n.dataset.tAlt];
    if (s) n.setAttribute(n.tagName === "IMG" ? "alt" : "aria-label", s);
  }
  document.title = `${E.t.marca} — ${E.t.marca_sub}`;
}

// ── Primera pantalla ────────────────────────────────────────────────────────
function pintarCifras() {
  const r = E.resumen;
  const f = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "short" });
  const d = s => f.format(new Date(s + "T00:00:00"));
  $("#cifras").innerHTML = [
    [r.estaciones, E.t.cifra_estaciones],
    [r.muestras, E.t.cifra_muestras],
    [r.parametros, E.t.cifra_parametros],
    [r.fechas, E.t.cifra_fechas],
  ].map(([n, et]) =>
    `<div><span class="cifra-n">${n}</span><span class="rotulo">${et}</span></div>`
  ).join("");
  const gee = $("#gee-estado");
  gee.textContent = E.gee.ok ? E.t.gee_activo : E.t.gee_inactivo;
  gee.toggleAttribute("data-off", !E.gee.ok);
  $("#gee-insignia").toggleAttribute("data-off", !E.gee.ok);
  $("#gee-insignia").title = E.gee.ok ? E.t.gee_activo : E.t.gee_inactivo;
  // El periodo se dice una vez, bajo las cifras, y no se repite en cada tarjeta
  $("#cifras").insertAdjacentHTML("afterend",
    `<p class="rotulo" style="margin-top:var(--e3)">${E.t.periodo} · ${d(r.desde)} — ${d(r.hasta)}</p>`);
}

// ── El tramo ────────────────────────────────────────────────────────────────
function pintarTablaEstaciones() {
  const f = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "short" });
  const d = s => f.format(new Date(s + "T00:00:00"));
  $("#tabla-est").innerHTML =
    `<thead><tr>
       <th scope="col">${E.t.estacion}</th>
       <th scope="col">km</th>
       <th scope="col">${E.t.coordenadas}</th>
       <th scope="col">${E.t.muestras_en}</th>
       <th scope="col">${E.t.periodo}</th>
     </tr></thead><tbody>` +
    E.estaciones.map((e, i) =>
      `<tr class="clicable" data-i="${i}" aria-selected="false">
         <th scope="row">${E.t.estacion} ${e.numero}</th>
         <td>${e.km.toFixed(1)}</td>
         <td>${e.lat.toFixed(4)}°, ${e.lon.toFixed(4)}°</td>
         <td>${e.muestras}</td>
         <td>${d(e.desde)} — ${d(e.hasta)}</td>
       </tr>`).join("") + "</tbody>";

  $("#tabla-est").querySelectorAll("tr.clicable").forEach(tr => {
    tr.onclick = () => mandoTramo?.elegir(Number(tr.dataset.i));
  });
}

function pintarEstacion(e) {
  $("#est-titulo").textContent = `${E.t.estacion} ${e.numero}`;
  $("#est-km").textContent = `${e.km} km · ${E.t.distancia_origen}`;
  const f = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "short", day: "2-digit" });
  const d = s => f.format(new Date(s + "T00:00:00"));
  $("#est-ficha").innerHTML = [
    [E.t.coordenadas, `${e.lat.toFixed(4)}°, ${e.lon.toFixed(4)}°`],
    [E.t.muestras_en, e.muestras],
    [E.t.periodo, `${d(e.desde)} — ${d(e.hasta)}`],
  ].map(([k, v]) =>
    `<div><dt class="rotulo">${k}</dt><dd>${v}</dd></div>`
  ).join("");

  for (const tr of $("#tabla-est").querySelectorAll("tr.clicable"))
    tr.setAttribute("aria-selected", String(E.estaciones[tr.dataset.i].id === e.id));

  if ($("#sel-est").value !== e.id) {
    $("#sel-est").value = e.id;
    dibujarSerie();
  }
}

// ── Series ──────────────────────────────────────────────────────────────────
async function dibujarSerie() {
  const parametro = $("#sel-param").value;
  const estacion = $("#sel-est").value || null;
  const env = $("#gfx-env");
  env.innerHTML = `<p class="cargando">${E.t.cargando}</p>`;

  const limite = E.limites[parametro];
  const aviso = $("#aviso-limite");
  aviso.hidden = limite != null;
  aviso.textContent = E.t.sin_limite;

  try {
    const r = await api("serie", estacion ? { parametro, estacion } : { parametro });
    env.innerHTML = "";
    env.append(grafica(r.puntos, {
      unidad: E.unidades[parametro],
      limite,
      limiteTexto: E.t.limite_norma,
      vacio: E.t.vacio_serie,
    }));
  } catch {
    env.innerHTML = `<p class="vacio">${E.t.error_datos}</p>`;
  }
}

// ── Norma ───────────────────────────────────────────────────────────────────
async function dibujarNorma() {
  const env = $("#norma-env");
  env.innerHTML = `<p class="cargando" style="padding:var(--e5)">${E.t.cargando}</p>`;
  try {
    const r = await api("norma", { fecha: $("#sel-fecha").value });
    const porEst = new Map();
    for (const f of r.filas) {
      if (!porEst.has(f.estacion)) porEst.set(f.estacion, {});
      porEst.get(f.estacion)[f.parametro] = f;
    }
    const params = Object.keys(E.params);
    const ths = params.map(p => `<th scope="col" title="${E.params[p]}">${p.replace("_", " ")}</th>`).join("");
    const filas = E.estaciones.map(e => {
      const d = porEst.get(e.id) || {};
      const tds = params.map(p => {
        const c = d[p];
        if (!c) return `<td class="celda" data-estado="sin_norma"><span class="pill">—</span></td>`;
        const v = c.valor >= 100 ? c.valor.toFixed(0) : c.valor.toFixed(2);
        return `<td class="celda" data-estado="${c.estado}" title="${E.params[p]} · ${E.t[c.estado]}">` +
               `<span class="pill">${v}</span></td>`;
      }).join("");
      return `<tr><th scope="row">${E.t.estacion} ${e.numero}</th>${tds}</tr>`;
    }).join("");

    env.innerHTML =
      // El titulo de la seccion ya dice lo mismo; aqui solo hace falta para
      // quien lee la tabla con lector de pantalla, fuera de su contexto.
      `<table><caption class="solo-lector">${E.t.norma_h2} · ${r.fecha}</caption>` +
      `<thead><tr><th scope="col">${E.t.estacion}</th>${ths}</tr></thead>` +
      `<tbody>${filas}</tbody></table>`;

    $("#leyenda").innerHTML = ["cumple", "vigilancia", "excede", "sin_norma"].map(k =>
      `<span data-estado="${k}"><span class="pill">${E.t[k]}</span></span>`).join("");
  } catch {
    env.innerHTML = `<p class="vacio">${E.t.error_datos}</p>`;
  }
}

// ── Navegación: marca la sección visible ────────────────────────────────────
function espiarSecciones() {
  const ligas = [...document.querySelectorAll(".nav a")];
  const obs = new IntersectionObserver(entradas => {
    for (const en of entradas) {
      if (!en.isIntersecting) continue;
      for (const a of ligas)
        a.setAttribute("aria-current", String(a.getAttribute("href") === "#" + en.target.id));
    }
  }, { rootMargin: "-20% 0px -70% 0px" });
  for (const s of document.querySelectorAll("main section[id]")) obs.observe(s);
}

// ── Arranque ────────────────────────────────────────────────────────────────
async function arrancar(lang) {
  E = await api("arranque", { lang });
  pintarTextos();
  pintarCifras();

  // El reporte se pide en el idioma que se esta viendo, no en el del servidor
  for (const a of document.querySelectorAll('a[href="/api/reporte"]'))
    a.href = `/api/reporte?lang=${E.lang}`;

  const si = $("#idioma");
  si.innerHTML = Object.entries(E.idiomas)
    .map(([k, v]) => `<option value="${k}"${k === E.lang ? " selected" : ""}>${v}</option>`).join("");
  si.onchange = () => {
    const u = new URL(location.href);
    u.searchParams.set("lang", si.value);
    history.replaceState(null, "", u);
    location.reload();
  };

  $("#sel-param").innerHTML = Object.entries(E.params)
    .map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
  $("#sel-param").value = "OD_mg/L";
  $("#sel-est").innerHTML =
    `<option value="">${E.t.todas_estaciones}</option>` +
    E.estaciones.map(e => `<option value="${e.id}">${E.t.estacion} ${e.numero}</option>`).join("");

  const ff = new Intl.DateTimeFormat(E.lang, { year: "numeric", month: "short", day: "2-digit" });
  $("#sel-fecha").innerHTML = [...E.fechas].reverse()
    .map(f => `<option value="${f}">${ff.format(new Date(f + "T00:00:00"))}</option>`).join("");

  $("#sel-param").onchange = dibujarSerie;
  $("#sel-est").onchange = () => {
    const i = E.estaciones.findIndex(e => e.id === $("#sel-est").value);
    if (i >= 0 && mandoTramo) mandoTramo.elegir(i); else dibujarSerie();
  };
  $("#sel-fecha").onchange = dibujarNorma;

  pintarTablaEstaciones();
  mandoTramo = tramo($("#tramo-barra"), E.estaciones, { t: E.t, onElegir: pintarEstacion });
  mandoTramo.elegir(0);

  espiarSecciones();
  // ENSO va aparte del Promise.all: depende de NOAA, y si tarda o no
  // responde no tiene por que retrasar el resto de la pagina.
  await Promise.all([dibujarSerie(), dibujarNorma()]);
  dibujarEnso();
}

async function dibujarEnso() {
  const seccion = $("#enso");
  try {
    var d = await api("enso");
  } catch {
    seccion.hidden = true;            // sin ONI no hay nada honesto que mostrar
    return;
  }
  if (!d.fechas.length) { seccion.hidden = true; return; }

  const n = new Intl.NumberFormat(E.lang);
  $("#enso-fases").innerHTML = ["nino", "neutral", "nina"].map(f =>
    `<li data-fase="${f}"><b>${d.cuenta[f]}</b>` +
    `<span>${E.t["fase_" + f]}</span></li>`).join("");
  $("#enso-fases").setAttribute("aria-label", E.t.enso_fechas);

  // El aviso solo aparece si de verdad hay una fase corta, y dice cual.
  const aviso = $("#enso-aviso");
  const corta = d.excluidas[0];
  if (corta) {
    aviso.hidden = false;
    aviso.textContent = E.t.enso_aviso_n.replace("{n}", n.format(d.cuenta[corta]))
      .replace("La Niña", E.t["fase_" + corta]);
  } else {
    aviso.hidden = true;
  }

  ensoGrafica($("#enso-grafica"), d, E.t);
  ensoTabla($("#tabla-enso"), d, E.t, E.params);
  $("#enso-origen").textContent =
    `${d.fuente} · ${d.origen === "red" ? E.t.enso_origen_red : E.t.enso_origen_respaldo}`;
}

arrancar(idiomaInicial()).catch(err => {
  console.error(err);
  document.querySelector("main").insertAdjacentHTML("afterbegin",
    `<div class="wrap"><p class="vacio">No se pudieron leer los datos. / The data could not be read. / Não foi possível ler os dados.</p></div>`);
});
