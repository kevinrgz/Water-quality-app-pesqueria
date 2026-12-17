// El movimiento propio de esta interfaz: la barra del tramo.
//
// Las siete estaciones caen en su kilómetro real sobre el cauce, no repartidas
// a ojo, así que la separación que se ve es la separación que hay. La misma
// pieza hace tres trabajos: eje del río, selector de estación y leyenda.
//
// Por dentro es un radiogroup corriente: flechas para moverse, Inicio y Fin
// para los extremos, Enter o espacio para elegir. Nada que el teclado no sepa.

const NS = "http://www.w3.org/2000/svg";
const el = (n, a = {}, t) => {
  const x = document.createElementNS(NS, n);
  for (const [k, v] of Object.entries(a)) x.setAttribute(k, v);
  if (t != null) x.textContent = t;
  return x;
};

/**
 * @param {HTMLElement} host
 * @param {Array} estaciones  de data.estaciones(), ya ordenadas aguas abajo
 * @param {{onElegir:Function, t:Object}} opc
 */
export function tramo(host, estaciones, opc) {
  const W = 620, H = 300;
  const M = { t: 28, r: 34, b: 44, i: 34 };
  const kmMax = estaciones.at(-1).km || 1;

  host.textContent = "";
  const svg = el("svg", {
    class: "tramo-svg", viewBox: `0 0 ${W} ${H}`,
    role: "radiogroup", "aria-label": opc.t.tramo_h2 || "",
    preserveAspectRatio: "xMidYMid meet",
  });

  // El halo del cauce. El DESIGN.md reserva el Arc Cyan para la atmosfera y
  // el resplandor; aqui es lo que hace que el trazo lea como una descarga y
  // no como un borde de interfaz.
  const defs = el("defs");
  defs.innerHTML =
    `<filter id="halo" x="-30%" y="-120%" width="160%" height="340%">
       <feGaussianBlur stdDeviation="3.5" result="b"/>
       <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
     </filter>`;
  svg.append(defs);

  const px = km => M.i + (km / kmMax) * (W - M.i - M.r);
  // La altura de cada estación sigue su latitud real, así que el trazo tiene la
  // forma del cauce y no es una recta decorativa.
  const lats = estaciones.map(e => e.lat);
  const loMin = Math.min(...lats), loMax = Math.max(...lats);
  const py = lat => {
    const banda = H - M.t - M.b;
    if (loMax === loMin) return M.t + banda / 2;
    return M.t + banda * 0.18 + (1 - (lat - loMin) / (loMax - loMin)) * banda * 0.5;
  };

  // Eje de kilómetros
  const yEje = H - M.b + 14;
  svg.append(el("line", { class: "tramo-eje", x1: M.i, x2: W - M.r, y1: yEje, y2: yEje }));
  for (let km = 0; km <= kmMax; km += 10) {
    svg.append(el("line", { class: "tramo-tick", x1: px(km), x2: px(km), y1: yEje, y2: yEje + 5 }));
    svg.append(el("text", {
      class: "tramo-km", x: px(km), y: yEje + 17, "text-anchor": "middle",
    }, `${km} km`));
  }

  // El cauce: una curva suave por las siete estaciones
  const pts = estaciones.map(e => [px(e.km), py(e.lat)]);
  let d = `M${pts[0][0].toFixed(1)},${pts[0][1].toFixed(1)}`;
  for (let i = 1; i < pts.length; i++) {
    const [x0, y0] = pts[i - 1], [x1, y1] = pts[i];
    const cx = (x0 + x1) / 2;
    d += ` C${cx.toFixed(1)},${y0.toFixed(1)} ${cx.toFixed(1)},${y1.toFixed(1)} ${x1.toFixed(1)},${y1.toFixed(1)}`;
  }
  svg.append(el("path", { class: "tramo-cauce", d }));
  const vivo = el("path", { class: "tramo-cauce-vivo", d });
  svg.append(vivo);

  // Las estaciones
  const nodos = [];
  estaciones.forEach((e, i) => {
    const g = el("g", {
      class: "est", role: "radio", tabindex: i === 0 ? "0" : "-1",
      "aria-checked": "false",
      "aria-label": `${opc.t.estacion} ${e.numero} · ${e.km} km · ${e.muestras} ${opc.t.muestras_en}`,
      transform: `translate(${pts[i][0].toFixed(1)},${pts[i][1].toFixed(1)})`,
      style: `animation-delay:${320 + i * 90}ms`,
    });
    g.append(el("circle", { class: "est-halo", r: 12 }));
    g.append(el("circle", { class: "est-punto", r: 5 }));
    g.append(el("text", {
      class: "est-nom", y: i % 2 ? 24 : -15, "text-anchor": "middle",
    }, String(e.numero)));
    svg.append(g);
    nodos.push(g);
  });

  host.append(svg);

  const extremos = document.createElement("div");
  extremos.className = "tramo-extremos";
  extremos.innerHTML =
    `<span class="rotulo"></span><span class="rotulo"></span>`;
  extremos.children[0].textContent = opc.t.aguas_arriba;
  extremos.children[1].textContent = opc.t.aguas_abajo;
  host.append(extremos);

  // La entrada se arma una sola vez, cuando el trazo ya está en el documento
  const largo = vivo.getTotalLength?.() || 600;
  host.style.setProperty("--largo", largo.toFixed(0));

  let actual = -1;
  function elegir(i, foco = false) {
    if (i < 0 || i >= nodos.length) return;
    actual = i;
    nodos.forEach((n, j) => {
      n.setAttribute("aria-checked", String(j === i));
      n.setAttribute("tabindex", j === i ? "0" : "-1");
    });
    if (foco) nodos[i].focus();
    opc.onElegir(estaciones[i], i);
  }

  nodos.forEach((n, i) => {
    n.addEventListener("click", () => elegir(i));
    n.addEventListener("keydown", ev => {
      const salto = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[ev.key];
      if (salto) { ev.preventDefault(); elegir((i + salto + nodos.length) % nodos.length, true); }
      else if (ev.key === "Home") { ev.preventDefault(); elegir(0, true); }
      else if (ev.key === "End") { ev.preventDefault(); elegir(nodos.length - 1, true); }
      else if (ev.key === " " || ev.key === "Enter") { ev.preventDefault(); elegir(i); }
    });
  });

  return { elegir, indice: () => actual };
}
