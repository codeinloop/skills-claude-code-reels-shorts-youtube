// Animações de apoio: ajudantes e ícones. Canvas 1920x1080 (o render sai em 4K). Cores e fontes só do tema:
// THEME.cores (objeto gerado por animation.theme) e as variáveis CSS --bg, --highlight, --f-title ... (style.css).
// Regra das cenas: opacidade sempre por set/to, nunca só no "from" de um fromTo (o HyperFrames percorre a timeline antes
// de renderizar e o elemento fica invisível).
const ROOT = document.getElementById("root");
const NS = "http://www.w3.org/2000/svg";
const C = Object.assign({}, THEME.colors);

function rgba(hex, a) {
  const h = hex.replace("#", "");
  const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
}
const PANEL = rgba(C.bg, 0.9);

function E(html, parent) {
  const d = document.createElement("div");
  d.innerHTML = html.trim();
  const n = d.firstChild;
  (parent || ROOT).appendChild(n);
  return n;
}
// elemento centrado em (x, y)
function place(n, x, y) { gsap.set(n, { left: x, top: y, xPercent: -50, yPercent: -50 }); return n; }
function hide(...ns) { ns.flat().forEach((n) => gsap.set(n, { opacity: 0 })); }

// ------------------------------------------------------------------ movimento
function pop(tl, n, t, o = {}) {
  const s = o.s ?? 0.55, d = o.d ?? 0.45;
  tl.to(n, { opacity: 1, duration: 0.12, ease: "none" }, t);
  tl.fromTo(n, { scale: s, y: o.y ?? 0, rotation: o.r ?? 0 }, { scale: 1, y: 0, rotation: 0, duration: d, ease: o.ease || "back.out(2.2)" }, t);
}
function fadeIn(tl, n, t, d = 0.3) { tl.to(n, { opacity: 1, duration: d, ease: "power1.out" }, t); }
function fadeOut(tl, n, t, d = 0.25) { tl.to(n, { opacity: 0, duration: d, ease: "power1.in" }, t); }
// entra deslizando (dx < 0 vem da esquerda, > 0 da direita)
function enter(tl, n, t, dx = -80, d = 0.5) {
  tl.to(n, { opacity: 1, duration: 0.14 }, t);
  tl.fromTo(n, { x: dx }, { x: 0, duration: d, ease: "power3.out" }, t);
}
function leave(tl, ns, t, dx = 0, d = 0.3) {
  [ns].flat().forEach((n) => tl.to(n, { opacity: 0, x: dx ? "+=" + dx : "+=0", duration: d, ease: "power2.in" }, t));
}
function shake(tl, n, t, amp = 14, d = 0.4) {
  tl.to(n, { keyframes: { x: [0, -amp, amp * 0.8, -amp * 0.6, amp * 0.4, -amp * 0.2, 0] }, duration: d, ease: "none" }, t);
}
// glifos embaralhados travando da esquerda para a direita
function decode(tl, n, text, t, d = 0.6) {
  const G = "ABCDEFGHJKLMNOPQRSTUVWXYZ0123456789#$%&*+<>/";
  const o = { p: 0 };
  n.textContent = "";
  tl.to(o, { p: 1, duration: d, ease: "none", onUpdate: () => {
    const k = Math.floor(o.p * text.length);
    let s = "";
    for (let i = 0; i < text.length; i++) s += i < k || text[i] === " " ? text[i] : G[(i * 7 + Math.floor(o.p * 60)) % G.length];
    n.textContent = s;
  } }, t);
}
function typeText(tl, n, text, t, cps = 32) {
  const o = { k: 0 };
  n.textContent = "";
  tl.to(o, { k: text.length, duration: text.length / cps, ease: "none", onUpdate: () => { n.textContent = text.slice(0, Math.round(o.k)); } }, t);
}

// ------------------------------------------------------------------ medidas sem DOM (as fontes podem não ter carregado)
// largura aproximada em px: títulos (caixa alta + espaçamento) ~0,74 em, texto ~0,57 em, mono 0,6 em. É estimativa:
// guardar() mede de verdade e bloqueia o render do que vazar da área.
const larg = (s, fs, kind = "text") => s.length * fs * ({ title: 0.74, text: 0.57, mono: 0.6 }[kind] || 0.57);
// o maior tamanho (até max) com que o texto mais longo cabe em w
function fits(texts, w, max, min, kind = "text") {
  const m = Math.max(...texts.map((s) => larg(s, 1, kind)));
  return Math.max(min, Math.min(max, Math.floor(w / m)));
}

// ------------------------------------------------------------------ peças
function kicker(tl, text, x, y, t, o = {}) {
  const fs = o.fs || 34;
  const g = E(`<div class="g" style="position:absolute;left:${x}px;top:${y}px;height:${fs * 1.3}px"></div>`);
  const bar = E(`<div style="position:absolute;left:0;top:${fs * 0.12}px;width:12px;height:${fs * 1.05}px;border-radius:3px;background:${C.highlight}"></div>`, g);
  const tx = E(`<div class="lbl mono" style="left:28px;top:0;font-size:${fs}px;letter-spacing:0.18em;color:${C.soft}"></div>`, g);
  hide(g);
  tl.to(g, { opacity: 1, duration: 0.12 }, t);
  tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.3, ease: "power3.out" }, t);
  decode(tl, tx, text, t + 0.05, Math.min(0.5, 0.03 * text.length + 0.15));
  return g;
}
function chipAt(text, x, y, fs = 40, cls = "") {
  const n = E(`<div class="chip g ${cls}" style="left:${x}px;top:${y}px;font-size:${fs}px">${text}</div>`);
  hide(n);
  return n;
}
// linha com ícone + chip, alinhada à esquerda em x, centrada em y
function iconRow(svg, text, x, y, o = {}) {
  const is = o.is || 80;
  const n = E(`<div class="g" style="position:absolute;left:${x}px;top:${y}px;display:flex;align-items:center;gap:18px;white-space:nowrap">
    ${svg ? `<div style="width:${is}px;height:${is}px;flex:none">${svg}</div>` : ""}
    <div class="chip ${o.cls || ""}" style="position:relative;font-size:${o.fs || 40}px">${text}</div></div>`);
  gsap.set(n, { yPercent: -50 });
  hide(n);
  return n;
}
function bigText(html, x, y, fs, o = {}) {
  const n = E(`<div class="big g" style="left:${x}px;top:${y}px;font-size:${fs}px;${o.color ? `color:${o.color}` : ""}">${html}</div>`);
  if (!o.show) hide(n);
  return n;
}
function stamp(tl, text, x, y, t, o = {}) {
  const n = place(E(`<div class="stamp g" style="font-size:${o.size || 54}px">${text}</div>`), x, y);
  hide(n);
  gsap.set(n, { rotation: o.r ?? -6 });
  tl.to(n, { opacity: 1, duration: 0.06 }, t);
  tl.fromTo(n, { scale: 2.1 }, { scale: 1, duration: 0.32, ease: "power4.out" }, t);
  return n;
}
function underline(tl, x, y, w, t) {
  const u = E(`<div style="position:absolute;left:${x}px;top:${y}px;width:0;height:10px;border-radius:5px;background:${C.highlight};box-shadow:0 0 20px ${C.highlight}"></div>`);
  tl.to(u, { width: w, duration: 0.45, ease: "power3.out" }, t);
  return u;
}
// risco que atravessa (para "não precisa", "deixa de")
function strike(tl, x, y, w, t, rot = -4) {
  const s = E(`<div style="position:absolute;left:${x}px;top:${y}px;width:${w}px;height:9px;border-radius:5px;background:${C.warning};box-shadow:0 0 16px ${C.warning};transform-origin:0 50%"></div>`);
  gsap.set(s, { rotation: rot, scaleX: 0 });
  tl.to(s, { scaleX: 1, duration: 0.28, ease: "power2.out" }, t);
  return s;
}

// ------------------------------------------------------------------ SVG de tela cheia para linhas e setas
function svgLayer() {
  const s = document.createElementNS(NS, "svg");
  s.setAttribute("width", 1920); s.setAttribute("height", 1080); s.setAttribute("viewBox", "0 0 1920 1080");
  s.style.position = "absolute"; s.style.left = "0"; s.style.top = "0"; s.style.overflow = "visible";
  ROOT.appendChild(s);
  return s;
}
function sv(tag, attrs, parent) {
  const n = document.createElementNS(NS, tag);
  for (const k in attrs) n.setAttribute(k, attrs[k]);
  parent.appendChild(n);
  return n;
}
function line(S, x1, y1, x2, y2, o = {}) {
  return sv("path", { d: o.d || `M${x1} ${y1} L${x2} ${y2}`, fill: "none", stroke: o.color || C.soft, "stroke-width": o.w || 6,
                      "stroke-linecap": "round", "stroke-dasharray": o.dash || "none" }, S);
}
// linha que se desenha (a ponta redonda apareceria como um ponto antes da hora: começa invisível)
function draw(tl, n, t, d = 0.5) {
  const L = n.getTotalLength();
  gsap.set(n, { strokeDasharray: L, strokeDashoffset: L, opacity: 0 });
  tl.set(n, { opacity: 1 }, t);
  tl.to(n, { strokeDashoffset: 0, duration: d, ease: "power2.out" }, t);
}
function arrow(S, x1, y1, x2, y2, o = {}) {
  const g = sv("g", {}, S);
  const a = Math.atan2(y2 - y1, x2 - x1), h = o.h || 22;
  line(g, x1, y1, x2, y2, o);
  sv("path", { d: `M${x2 - h * Math.cos(a - 0.5)} ${y2 - h * Math.sin(a - 0.5)} L${x2} ${y2} L${x2 - h * Math.cos(a + 0.5)} ${y2 - h * Math.sin(a + 0.5)}`,
               fill: "none", stroke: o.color || C.soft, "stroke-width": o.w || 6, "stroke-linecap": "round", "stroke-linejoin": "round" }, g);
  return g;
}
function drawArrow(tl, g, t, d = 0.4) {
  const [l, h] = g.children;
  draw(tl, l, t, d);
  gsap.set(h, { opacity: 0 });
  tl.set(h, { opacity: 1 }, t + d * 0.9);
}

// ------------------------------------------------------------------ ícones de linha (SVG, cores do tema)
function icon(svg, x, y, size) {
  const n = E(`<div class="g" style="position:absolute;width:${size}px;height:${size}px">${svg}</div>`);
  place(n, x, y);
  return n;
}
const I = {
  check: () => `<svg viewBox="0 0 60 60" width="100%" height="100%"><circle cx="30" cy="30" r="27" fill="${C.positive}" stroke="${C.text}" stroke-width="3"/><path d="M17 31 L26 40 L44 21" fill="none" stroke="${C.text}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  cross: () => `<svg viewBox="0 0 60 60" width="100%" height="100%"><circle cx="30" cy="30" r="27" fill="${C.warning}" stroke="${C.text}" stroke-width="3"/><path d="M19 19 L41 41 M41 19 L19 41" fill="none" stroke="${C.text}" stroke-width="6" stroke-linecap="round"/></svg>`,
  server: () => `<svg viewBox="0 0 120 120" width="100%" height="100%"><g fill="${PANEL}" stroke="${C.text}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round">
    <rect x="18" y="14" width="84" height="26" rx="6"/><rect x="18" y="47" width="84" height="26" rx="6"/><rect x="18" y="80" width="84" height="26" rx="6"/></g>
    <g stroke="${C.text}" stroke-width="5" stroke-linecap="round"><line x1="32" y1="27" x2="54" y2="27"/><line x1="32" y1="60" x2="54" y2="60"/><line x1="32" y1="93" x2="54" y2="93"/></g>
    <g fill="${C.highlight}"><circle cx="88" cy="27" r="5"/><circle cx="88" cy="60" r="5"/><circle cx="88" cy="93" r="5"/></g></svg>`,
  cloud: () => `<svg viewBox="0 0 160 110" width="100%" height="100%"><path d="M42 92 C18 92 10 74 14 62 C18 48 32 42 44 46 C48 26 64 14 84 16 C104 18 116 32 118 48 C134 46 148 58 146 74 C144 86 134 92 122 92 Z"
    fill="${PANEL}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/></svg>`,
  shield: () => `<svg viewBox="0 0 120 140" width="100%" height="100%"><path d="M60 8 L108 26 L108 64 C108 98 86 122 60 132 C34 122 12 98 12 64 L12 26 Z"
    fill="${rgba(C.strong, 0.45)}" stroke="${C.soft}" stroke-width="6" stroke-linejoin="round"/><path d="M40 70 L55 85 L82 56" fill="none" stroke="${C.text}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  lock: () => `<svg viewBox="0 0 100 120" width="100%" height="100%"><path d="M28 52 L28 34 C28 18 38 10 50 10 C62 10 72 18 72 34 L72 52" fill="none" stroke="${C.text}" stroke-width="7" stroke-linecap="round"/>
    <rect x="16" y="50" width="68" height="58" rx="10" fill="${C.strong}" stroke="${C.text}" stroke-width="6"/><circle cx="50" cy="76" r="7" fill="${C.text}"/><line x1="50" y1="80" x2="50" y2="94" stroke="${C.text}" stroke-width="6" stroke-linecap="round"/></svg>`,
  person: () => `<svg viewBox="0 0 120 120" width="100%" height="100%"><g fill="${PANEL}" stroke="${C.text}" stroke-width="5"><circle cx="60" cy="38" r="22"/>
    <path d="M18 112 C20 82 38 68 60 68 C82 68 100 82 102 112 Z" stroke-linejoin="round"/></g></svg>`,
  house: () => `<svg viewBox="0 0 140 130" width="100%" height="100%"><g fill="${PANEL}" stroke="${C.text}" stroke-width="6" stroke-linejoin="round" stroke-linecap="round">
    <path d="M14 62 L70 14 L126 62"/><path d="M28 52 L28 120 L112 120 L112 52"/></g><rect x="58" y="80" width="24" height="40" rx="3" fill="none" stroke="${C.soft}" stroke-width="5"/></svg>`,
  router: () => `<svg viewBox="0 0 140 100" width="100%" height="100%"><g fill="none" stroke="${C.text}" stroke-width="5" stroke-linecap="round">
    <line x1="38" y1="44" x2="30" y2="12"/><line x1="102" y1="44" x2="110" y2="12"/></g><rect x="12" y="44" width="116" height="42" rx="10" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <g fill="${C.highlight}"><circle cx="34" cy="65" r="5"/><circle cx="52" cy="65" r="5"/><circle cx="70" cy="65" r="5"/></g></svg>`,
  mail: () => `<svg viewBox="0 0 120 90" width="100%" height="100%"><rect x="8" y="8" width="104" height="74" rx="8" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <path d="M12 14 L60 50 L108 14" fill="none" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/></svg>`,
  code: () => `<svg viewBox="0 0 120 100" width="100%" height="100%"><rect x="6" y="10" width="108" height="80" rx="12" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <path d="M44 34 L28 50 L44 66 M76 34 L92 50 L76 66 M66 30 L54 70" fill="none" stroke="${C.soft}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  term: () => `<svg viewBox="0 0 120 100" width="100%" height="100%"><rect x="6" y="10" width="108" height="80" rx="12" fill="${PANEL}" stroke="${C.soft}" stroke-width="5"/>
    <path d="M24 40 L40 52 L24 64" fill="none" stroke="${C.text}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/><line x1="48" y1="66" x2="76" y2="66" stroke="${C.highlight}" stroke-width="6" stroke-linecap="round"/></svg>`,
  gear: () => {
    let t = "";
    for (let k = 0; k < 8; k++) t += `<rect x="43" y="4" width="14" height="20" rx="3" fill="${C.strong}" stroke="${C.text}" stroke-width="4" transform="rotate(${k * 45} 50 50)"/>`;
    return `<svg viewBox="0 0 100 100" width="100%" height="100%">${t}<circle cx="50" cy="50" r="30" fill="${C.strong}" stroke="${C.text}" stroke-width="5"/><circle cx="50" cy="50" r="11" fill="${C.bg}" stroke="${C.soft}" stroke-width="4"/></svg>`;
  },
  folder: () => `<svg viewBox="0 0 120 100" width="100%" height="100%"><path d="M8 20 L44 20 L54 30 L112 30 L112 88 L8 88 Z" fill="${PANEL}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/>
    <path d="M8 40 L112 40 L104 88 L16 88 Z" fill="${C.strong}" stroke="${C.soft}" stroke-width="4" stroke-linejoin="round"/></svg>`,
  doc: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><path d="M22 5 L64 5 L82 23 L82 95 L22 95 Z" fill="${PANEL}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/>
    <path d="M64 5 L64 23 L82 23" fill="none" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/><g stroke="${C.soft}" stroke-width="5" stroke-linecap="round"><line x1="34" y1="44" x2="70" y2="44"/><line x1="34" y1="60" x2="70" y2="60"/><line x1="34" y1="76" x2="58" y2="76"/></g></svg>`,
  chat: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><path d="M12 16 L88 16 L88 70 L44 70 L26 86 L28 70 L12 70 Z" fill="${C.strong}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/>
    <g fill="${C.text}"><circle cx="34" cy="43" r="5"/><circle cx="50" cy="43" r="5"/><circle cx="66" cy="43" r="5"/></g></svg>`,
  bulb: () => `<svg viewBox="0 0 100 120" width="100%" height="100%"><path d="M50 8 C28 8 16 24 16 42 C16 56 24 64 32 72 C36 76 36 82 36 86 L64 86 C64 82 64 76 68 72 C76 64 84 56 84 42 C84 24 72 8 50 8 Z"
    fill="${PANEL}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/><path d="M38 96 L62 96 M40 106 L60 106" stroke="${C.text}" stroke-width="5" stroke-linecap="round"/>
    <path d="M42 70 L42 54 L50 62 L58 54 L58 70" fill="none" stroke="${C.soft}" stroke-width="4" stroke-linejoin="round" stroke-linecap="round"/></svg>`,
  web: () => `<svg viewBox="0 0 120 100" width="100%" height="100%"><rect x="6" y="10" width="108" height="80" rx="10" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <line x1="6" y1="30" x2="114" y2="30" stroke="${C.text}" stroke-width="4"/><g fill="${C.soft}"><circle cx="18" cy="20" r="3.5"/><circle cx="29" cy="20" r="3.5"/><circle cx="40" cy="20" r="3.5"/></g>
    <path d="M50 74 L76 48 M58 48 L76 48 L76 66" fill="none" stroke="${C.highlight}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  phone: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><rect x="26" y="4" width="48" height="92" rx="10" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <line x1="42" y1="14" x2="58" y2="14" stroke="${C.soft}" stroke-width="4" stroke-linecap="round"/><circle cx="50" cy="84" r="4" fill="${C.highlight}"/></svg>`,
  clock: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><circle cx="50" cy="50" r="42" fill="${PANEL}" stroke="${C.text}" stroke-width="5"/>
    <path d="M50 24 L50 50 L68 60" fill="none" stroke="${C.soft}" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
  warn: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><path d="M50 8 L94 88 L6 88 Z" fill="${C.warning}" stroke="${C.text}" stroke-width="5" stroke-linejoin="round"/>
    <line x1="50" y1="36" x2="50" y2="62" stroke="${C.text}" stroke-width="8" stroke-linecap="round"/><circle cx="50" cy="75" r="5" fill="${C.text}"/></svg>`,
  key: () => `<svg viewBox="0 0 120 80" width="100%" height="100%"><circle cx="30" cy="40" r="20" fill="${PANEL}" stroke="${C.text}" stroke-width="6"/>
    <path d="M50 40 L110 40 M92 40 L92 56 M104 40 L104 52" fill="none" stroke="${C.text}" stroke-width="6" stroke-linecap="round"/><circle cx="30" cy="40" r="6" fill="${C.highlight}"/></svg>`,
  db: () => `<svg viewBox="0 0 100 110" width="100%" height="100%"><g fill="${PANEL}" stroke="${C.text}" stroke-width="5"><path d="M14 22 L14 88 C14 98 86 98 86 88 L86 22"/>
    <ellipse cx="50" cy="22" rx="36" ry="12"/></g><path d="M14 44 C14 54 86 54 86 44 M14 66 C14 76 86 76 86 66" fill="none" stroke="${C.soft}" stroke-width="4"/></svg>`,
  chart: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><path d="M12 10 L12 88 L92 88" fill="none" stroke="${C.text}" stroke-width="5" stroke-linecap="round"/>
    <g fill="${C.strong}" stroke="${C.soft}" stroke-width="3"><rect x="24" y="56" width="14" height="32"/><rect x="46" y="38" width="14" height="50"/><rect x="68" y="20" width="14" height="68"/></g></svg>`,
  up: () => `<svg viewBox="0 0 100 100" width="100%" height="100%"><circle cx="50" cy="50" r="44" fill="${PANEL}" stroke="${C.soft}" stroke-width="5"/>
    <path d="M50 74 L50 28 M32 46 L50 28 L68 46" fill="none" stroke="${C.text}" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/></svg>`,
};
const iconSvg = (name) => (name && I[name] ? I[name]() : "");

// ------------------------------------------------------------------ guarda de layout
// cfg.area = [x, y, w, h] no canvas 1920x1080: a parte do quadro livre do rosto e dentro da margem segura. Todo elemento
// com a classe "g" tem que caber nela (com 12 px de folga); senão o validate do HyperFrames vê um erro "LAYOUT" e o
// render é bloqueado. As cenas de tela cheia passam area = [0, 0, 1920, 1080].
function guard(area, name) {
  const [ax, ay, aw, ah] = area;
  const check = () => {
    // mede com tudo já na tela: logo antes da saída (as cenas saem nos últimos ~0,3 s)
    const tl = window.__timelines && window.__timelines.main;
    const t0 = tl ? tl.time() : 0;
    if (tl) tl.seek(Math.max(0, tl.duration() - 0.42), false);
    document.querySelectorAll("#root .g").forEach((n) => {
      const r = n.getBoundingClientRect();
      if (!r.width) return;
      if (r.left < ax - 12 || r.top < ay - 12 || r.right > ax + aw + 12 || r.bottom > ay + ah + 12)
        console.error(`LAYOUT ${name}: "${(n.textContent || "").trim().slice(0, 40)}" sai da área livre ` +
          `[${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)}] fora de [${ax},${ay} ${aw}x${ah}]`);
    });
    if (tl) tl.seek(t0, false);
  };
  (document.fonts && document.fonts.ready ? document.fonts.ready : Promise.resolve()).then(check);
}
