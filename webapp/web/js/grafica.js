// Gráfica de serie temporal, dibujada a mano en SVG.
//
// Sin librería a propósito: una línea, una rejilla y una regla de la norma no
// justifican 300 KB de dependencia, y así el color, la tipografía y el
// espaciado salen de los mismos tokens que el resto de la página.

const NS = "http://www.w3.org/2000/svg";

const el = (nombre, atrs = {}, texto) => {
  const n = document.createElementNS(NS, nombre);
  for (const [k, v] of Object.entries(atrs)) n.setAttribute(k, v);
  if (texto != null) n.textContent = texto;
  return n;
};

// Escalones "bonitos" para el eje: 1, 2, 5 por década.
function paso(bruto) {
  const exp = Math.floor(Math.log10(bruto));
  const base = bruto / 10 ** exp;
  const m = base <= 1 ? 1 : base <= 2 ? 2 : base <= 5 ? 5 : 10;
  return m * 10 ** exp;
}

/**
 * @param {Array<{fecha:string, valor:number, estacion:string}>} puntos
 * @param {{unidad?:string, limite?:number|null, limiteTexto?:string, vacio?:string}} opc
 */
export function grafica(puntos, opc = {}) {
  const W = 900, H = 340;
  const M = { t: 16, r: 18, b: 34, i: 56 };   // i = inicio (izquierda)
  const svg = el("svg", {
    class: "gfx", viewBox: `0 0 ${W} ${H}`,
    role: "img", preserveAspectRatio: "xMidYMid meet",
  });

  if (!puntos.length) {
    svg.append(el("text", {
      class: "gfx-vacio", x: W / 2, y: H / 2, "text-anchor": "middle",
    }, opc.vacio || ""));
    return svg;
  }

  const xs = puntos.map(p => new Date(p.fecha + "T00:00:00Z").getTime());
  const ys = puntos.map(p => p.valor);
  const x0 = Math.min(...xs), x1 = Math.max(...xs);

  // El límite de la norma entra en el rango para que la regla siempre se vea.
  const candidatos = [...ys];
  if (opc.limite != null) candidatos.push(opc.limite);
  let yMin = Math.min(...candidatos), yMax = Math.max(...candidatos);
  if (yMin === yMax) { yMin -= 1; yMax += 1; }
  const p = paso((yMax - yMin) / 4);
  yMin = Math.floor(yMin / p) * p;
  yMax = Math.ceil(yMax / p) * p;

  const px = t => M.i + ((t - x0) / (x1 - x0 || 1)) * (W - M.i - M.r);
  const py = v => H - M.b - ((v - yMin) / (yMax - yMin)) * (H - M.t - M.b);

  // Rejilla horizontal y eje de valores
  for (let v = yMin; v <= yMax + 1e-9; v += p) {
    const y = py(v);
    svg.append(el("line", { class: "gfx-rejilla", x1: M.i, x2: W - M.r, y1: y, y2: y }));
    svg.append(el("text", {
      class: "gfx-rotulo", x: M.i - 10, y: y + 3, "text-anchor": "end",
    }, Number(v.toFixed(p < 1 ? 2 : 0)).toLocaleString()));
  }
  svg.append(el("line", { class: "gfx-eje", x1: M.i, x2: W - M.r, y1: py(yMin), y2: py(yMin) }));

  // Eje de fechas: solo los años, que es lo que se lee de un vistazo
  const años = new Set();
  for (const t of xs) {
    const a = new Date(t).getUTCFullYear();
    if (años.has(a)) continue;
    años.add(a);
    svg.append(el("text", {
      class: "gfx-rotulo", x: px(t), y: H - 12, "text-anchor": "middle",
    }, String(a)));
    svg.append(el("line", {
      class: "gfx-eje", x1: px(t), x2: px(t), y1: py(yMin), y2: py(yMin) + 4,
    }));
  }

  // Una serie por estación, para que "todas" no salga como una madeja
  const porEstacion = new Map();
  for (const pt of puntos) {
    if (!porEstacion.has(pt.estacion)) porEstacion.set(pt.estacion, []);
    porEstacion.get(pt.estacion).push(pt);
  }
  const sola = porEstacion.size === 1;

  for (const [, serie] of porEstacion) {
    serie.sort((a, b) => a.fecha.localeCompare(b.fecha));
    const d = serie.map((pt, i) =>
      `${i ? "L" : "M"}${px(new Date(pt.fecha + "T00:00:00Z").getTime()).toFixed(1)},${py(pt.valor).toFixed(1)}`
    ).join(" ");

    if (sola) {
      svg.append(el("path", {
        class: "gfx-area",
        d: `${d} L${px(x1).toFixed(1)},${py(yMin).toFixed(1)} L${px(x0).toFixed(1)},${py(yMin).toFixed(1)} Z`,
      }));
    }
    svg.append(el("path", {
      class: "gfx-linea", d,
      style: sola ? "" : "opacity:.55;stroke-width:1.25",
    }));
    if (sola) {
      for (const pt of serie) {
        const c = el("circle", {
          class: "gfx-punto", r: 3.2,
          cx: px(new Date(pt.fecha + "T00:00:00Z").getTime()), cy: py(pt.valor),
        });
        c.append(el("title", {}, `${pt.fecha} · ${pt.valor} ${opc.unidad || ""}`.trim()));
        svg.append(c);
      }
    }
  }

  // La regla de la norma va encima de todo: es el punto de comparación
  if (opc.limite != null) {
    const y = py(opc.limite);
    svg.append(el("line", { class: "gfx-limite", x1: M.i, x2: W - M.r, y1: y, y2: y }));
    // La etiqueta va al inicio del eje: al final suele caer encima de la
    // serie, que es justo lo que hay que poder comparar contra la regla.
    svg.append(el("text", {
      class: "gfx-limite-t", x: M.i + 6, y: y - 7, "text-anchor": "start",
    }, `${opc.limiteTexto || ""} ${opc.limite} ${opc.unidad || ""}`.trim()));
  }

  return svg;
}
