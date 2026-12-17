// La serie del ONI con las fechas de muestreo encima.
//
// Se dibuja a mano y no con grafica.js: aquella traza una serie por estación
// contra una regla horizontal, y aquí hace falta otra cosa — bandas de fase
// detrás, dos umbrales, y los 19 días de muestreo marcados sobre la curva.

const NS = "http://www.w3.org/2000/svg";
const el = (t, a = {}, txt) => {
  const n = document.createElementNS(NS, t);
  for (const [k, v] of Object.entries(a)) n.setAttribute(k, v);
  if (txt != null) n.textContent = txt;
  return n;
};

export function grafica(destino, datos, T) {
  destino.replaceChildren();
  const serie = datos.serie;
  if (!serie.length) return;

  const W = 1000, H = 300, M = { i: 44, d: 16, s: 16, f: 34 };
  const anchoU = W - M.i - M.d, altoU = H - M.s - M.f;

  const vals = serie.map(p => p.oni);
  const lo = Math.min(-1.5, Math.floor(Math.min(...vals) * 2) / 2);
  const hi = Math.max(1.5, Math.ceil(Math.max(...vals) * 2) / 2);
  const x = i => M.i + (i / (serie.length - 1)) * anchoU;
  const y = v => M.s + (1 - (v - lo) / (hi - lo)) * altoU;

  const svg = el("svg", {
    viewBox: `0 0 ${W} ${H}`, class: "gfx", role: "img",
    "aria-label": T.enso_h2,
  });

  // Bandas de fase: El Niño por encima de +0.5, La Niña por debajo de −0.5
  svg.append(el("rect", { class: "oni-banda-nino", x: M.i, y: y(hi),
                          width: anchoU, height: Math.max(0, y(0.5) - y(hi)) }));
  svg.append(el("rect", { class: "oni-banda-nina", x: M.i, y: y(-0.5),
                          width: anchoU, height: Math.max(0, y(lo) - y(-0.5)) }));

  for (const v of [lo, -0.5, 0, 0.5, hi]) {
    svg.append(el("line", {
      class: v === 0 ? "oni-cero" : "oni-umbral",
      x1: M.i, x2: W - M.d, y1: y(v), y2: y(v),
    }));
    svg.append(el("text", { class: "gfx-rotulo", x: M.i - 8, y: y(v) + 4,
                            "text-anchor": "end" }, v > 0 ? `+${v}` : `${v}`));
  }

  svg.append(el("path", {
    class: "oni-linea",
    d: serie.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(p.oni).toFixed(1)}`).join(" "),
  }));

  // Años en el eje
  let ultimo = "";
  serie.forEach((p, i) => {
    const anio = p.mes.slice(0, 4);
    if (anio !== ultimo) {
      ultimo = anio;
      svg.append(el("text", { class: "gfx-rotulo", x: x(i), y: H - 12,
                              "text-anchor": "middle" }, anio));
    }
  });

  // Las fechas de muestreo, en el punto de la curva que les toca
  const indice = new Map(serie.map((p, i) => [p.mes, i]));
  for (const f of datos.fechas) {
    const i = indice.get(f.fecha.slice(0, 7));
    if (i == null) continue;
    const c = el("circle", {
      class: "oni-muestra", "data-fase": f.fase,
      cx: x(i), cy: y(f.oni), r: 5,
    });
    c.append(el("title", {}, `${f.fecha} · ONI ${f.oni > 0 ? "+" : ""}${f.oni} · ${T["fase_" + f.fase]}`));
    svg.append(c);
  }

  destino.append(svg);
}

export function tabla(destino, datos, T, P) {
  const n = new Intl.NumberFormat(document.documentElement.lang);
  const fmt = v => v == null ? "—" : n.format(v);
  // La unidad se calla si el nombre ya la trae: "pH de campo" no necesita
  // llevar "pH" detras.
  const nom = f => {
    const n = P[f.parametro] || f.parametro;
    const u = f.unidad || "";
    if (!u || n.toLowerCase().includes(u.toLowerCase())) return n;
    return `${n}<span class="uni"> ${u}</span>`;
  };
  const ths = ["", T.fase_nino, T.fase_neutral, T.fase_nina,
               T.enso_col_dif, "p", "q"];

  // Ordenadas por q: lo que aguanta la corrección va arriba, que es lo que
  // alguien quiere ver primero.
  const filas = [...datos.parametros].sort(
    (a, b) => (a.prueba?.q ?? 9) - (b.prueba?.q ?? 9));

  destino.innerHTML =
    `<thead><tr>${ths.map((t, i) =>
      `<th scope="col"${i ? ' class="num"' : ""}>${t}</th>`).join("")}</tr></thead>` +
    `<tbody>${filas.map(f => {
      const g = f.grupos, pr = f.prueba;
      const dif = (g.nino.media != null && g.neutral.media != null)
        ? g.nino.media - g.neutral.media : null;
      const signo = dif == null ? "" : (dif > 0 ? "+" : "");
      return `<tr>` +
        `<th scope="row">${nom(f)}</th>` +
        `<td class="num">${fmt(g.nino.media)}</td>` +
        `<td class="num">${fmt(g.neutral.media)}</td>` +
        `<td class="num">${fmt(g.nina.media)}</td>` +
        `<td class="num">${dif == null ? "—" : signo + n.format(Math.round(dif * 100) / 100)}</td>` +
        `<td class="num">${pr ? pr.p.toFixed(4) : "—"}</td>` +
        `<td class="num q"${pr && pr.significativo_fdr ? ' data-sig title="' + T.enso_sig + '"' : ""}>` +
        `${pr ? pr.q.toFixed(4) : "—"}</td>` +
        `</tr>`;
    }).join("")}</tbody>`;
}
