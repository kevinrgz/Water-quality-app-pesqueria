// El selector de secciones del reporte.
//
// El mismo en la portada y en el visor: el cliente decide qué lleva el PDF.
// Las claves son las de la API, y las etiquetas son los mismos títulos que
// llevará cada sección dentro del documento, para que nadie tenga que
// adivinar qué va a salir.

const SECCIONES = [
  ["resumen", "rep_resumen"],
  ["estaciones", "rep_estaciones"],
  ["norma", "rep_cumplimiento"],
  ["series", "rep_series"],
  ["enso", "rep_enso_sec"],
  ["contexto", "rep_contexto"],
];

export function montar(caja, E, extra = () => ({})) {
  const T = E.t;
  // Contexto sale de Earth Engine: sin credenciales no da cifras, así que se
  // ofrece desmarcado en vez de prometer una página que vendrá vacía.
  const disponibles = SECCIONES.filter(([k]) => k !== "contexto" || E.gee.ok);

  caja.innerHTML =
    `<p class="rotulo">${T.rep_secciones}</p>` +
    `<ul class="secciones">${disponibles.map(([k, t]) =>
      `<li><label class="casilla"><input type="checkbox" value="${k}" checked>` +
      `<span>${T[t]}</span></label></li>`).join("")}</ul>` +
    `<p class="nota">${T.rep_siempre}</p>` +
    `<a class="btn" data-papel="bajar" href="/api/reporte">${T.rep_descargar}</a>`;

  const casillas = [...caja.querySelectorAll("input[type=checkbox]")];
  const enlace = caja.querySelector('[data-papel="bajar"]');

  function refrescar() {
    const puestas = casillas.filter(c => c.checked).map(c => c.value);
    // Sin ninguna marcada no hay reporte que pedir: en vez de mandar una
    // petición que el servidor va a rechazar, se apaga el enlace.
    const vacio = puestas.length === 0;
    enlace.setAttribute("aria-disabled", String(vacio));
    enlace.classList.toggle("apagado", vacio);
    if (vacio) { enlace.removeAttribute("href"); return; }
    // Las cifras de contexto salen del area que se este viendo, asi que el
    // visor manda su bbox y la portada no manda ninguno.
    const p = new URLSearchParams({ lang: E.lang, secciones: puestas.join(","),
                                    ...extra() });
    enlace.href = `/api/reporte?${p}`;
  }

  for (const c of casillas) c.onchange = refrescar;
  enlace.target = "_blank";
  enlace.rel = "noopener";
  refrescar();
  return { refrescar };
}
