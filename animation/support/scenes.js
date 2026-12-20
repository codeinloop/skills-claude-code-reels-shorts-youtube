// Cenas de apoio genéricas. Cada cena: SCENES.<nome>(tl, B, D, cfg)
//   B   batidas em segundos relativos ao início da cena (cada chave = uma palavra dita: o elemento entra nela)
//   D   duração da cena
//   cfg o que a cena mostra + cfg.area = [x, y, w, h] (canvas 1920x1080), a parte do quadro livre do rosto e dentro da
//       margem segura; quem monta (long.assemble) calcula pelo layout e pelo rosto. Tudo que a cena desenha cabe nela.
// Um job pode acrescentar cenas próprias num .js (SCENES_JS em long/assembly.py do job); elas usam os mesmos ajudantes de lib.js.
const SCENES = {};
const AREA = (cfg) => cfg.area || [64, 120, 1792, 840];
const b = (B, k, d) => (B[k] !== undefined ? B[k] : d);

// ------------------------------------------------------------------ rótulo: título + subtítulo digitado + chips
// cfg: titulo, sub?, chips? [[texto, chave]], ancora? "bottom" | "topo" (padrão: pela posição da área)
// B: on (entrada), sub (quando o subtítulo começa a ser digitado), chaves dos chips
SCENES.tag = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const atBottom = (cfg.anchor || (ay + ah / 2 > 540 ? "bottom" : "top")) === "bottom";
  const fsT = fits([cfg.title], aw - 60, 52, 34, "title");
  const fsS = cfg.sub ? fits([cfg.sub], aw - 60, 40, 30, "mono") : 0;
  const g = E(`<div class="g" style="position:absolute;left:${ax}px;${atBottom ? `bottom:${1080 - ay - ah}px` : `top:${ay}px`};
    padding:16px 34px 18px 38px;border-radius:16px;background:${PANEL};box-shadow:0 8px 0 ${rgba("#000000", 0.45)};max-width:${aw}px"></div>`);
  const bar = E(`<div style="position:absolute;left:0;top:0;width:12px;height:100%;border-radius:16px 0 0 16px;background:${C.highlight}"></div>`, g);
  const ti = E(`<div class="lbl" style="position:relative;font-size:${fsT}px;letter-spacing:0.06em;min-height:${fsT * 1.15}px"></div>`, g);
  hide(g);
  tl.to(g, { opacity: 1, duration: 0.12 }, B.on);
  tl.fromTo(g, { x: -70 }, { x: 0, duration: 0.45, ease: "power3.out" }, B.on);
  tl.fromTo(bar, { scaleY: 0 }, { scaleY: 1, duration: 0.3, ease: "power3.out" }, B.on);
  decode(tl, ti, cfg.title, B.on + 0.08, Math.min(0.55, 0.025 * cfg.title.length + 0.2));
  if (cfg.sub) {
    const su = E(`<div class="lbl mono" style="position:relative;margin-top:6px;font-size:${fsS}px;color:${C.soft};min-height:${fsS * 1.2}px"></div>`, g);
    typeText(tl, su, cfg.sub, b(B, "sub", B.on + 0.6), 40);
  }
  if (cfg.chips) {
    const fsC = fits([cfg.chips.map((c) => c[0]).join("    ")], aw - 80, 36, 26, "mono");
    const row = E(`<div style="position:relative;margin-top:10px;display:flex;gap:14px;flex-wrap:wrap"></div>`, g);
    cfg.chips.forEach(([s, k]) => {
      const c = E(`<div class="chip on" style="position:relative;font-size:${fsC}px;padding:4px 18px 6px">${s}</div>`, row);
      hide(c); pop(tl, c, b(B, k, B.on + 0.5) - 0.1, { s: 0.6 });
    });
  }
  leave(tl, g, D - 0.32, -30);
  guard(AREA(cfg), "tag");
};

// ------------------------------------------------------------------ lista: rótulo + linhas (ícone + texto) que entram na fala
// cfg: titulo?, itens [[texto, chave, icone?, "on"|"off"?]]   (icone = nome em I: check, server, lock, ...)
SCENES.bullets = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const n = cfg.entries.length;
  const top = cfg.title ? 70 : 0;
  const step = Math.min(118, (ah - top) / Math.max(n, 1));
  const is = Math.min(84, step - 26, Math.round(aw * 0.15));
  const hasIcon = cfg.entries.some((it) => it[2]);
  const fs = fits(cfg.entries.map((it) => it[0]), aw - (hasIcon ? is + 18 : 0) - 60, 44, 30, "mono");
  const y0 = ay + top + (ah - top - step * n) / 2 + step / 2;
  const dir = ax > 960;
  const k = cfg.title ? kicker(tl, cfg.title, ax, ay + Math.max(0, (ah - top - step * n) / 2) - 6, b(B, "on", 0.1)) : null;
  const rows = cfg.entries.map(([s, key, ic, est], i) => {
    const r = iconRow(iconSvg(ic), s, ax, y0 + i * step, { is, fs, cls: est || "" });
    enter(tl, r, b(B, key, 0.3 + i * 0.4) - 0.12, dir ? 70 : -70);
    return r;
  });
  leave(tl, [k, ...rows].filter(Boolean), D - 0.3, dir ? 40 : -40);
  guard(AREA(cfg), "bullets");
};

// ------------------------------------------------------------------ régua de passos (faixa de baixo, gravação de tela)
// cfg: titulo?, passos [[texto, chave]]; a régua anda para a esquerda quando o passo novo passaria da borda
SCENES.steps = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const FS = 34, GAPX = 56, NB = 50, Y = ay + ah - 44;
  const ON = { background: C.strong, color: C.text, borderColor: C.soft }, OFF = { background: PANEL, color: C.soft, borderColor: C.highlight };
  const k = cfg.title ? E(`<div class="lbl mono g" style="left:${ax}px;top:${Y - 92}px;font-size:28px;letter-spacing:0.2em;color:${C.muted}">${cfg.title}</div>`) : null;
  if (k) { hide(k); fadeIn(tl, k, B[cfg.steps[0][1]] - 0.3); }
  const clip = E(`<div style="position:absolute;left:${ax}px;top:${Y - 44}px;width:${aw}px;height:88px;overflow:hidden"></div>`);
  const track = E(`<div style="position:absolute;left:0;top:44px;height:70px"></div>`, clip);
  let x = 0;
  const S = [];
  cfg.steps.forEach(([s, key], i) => {
    const w = larg(s, FS, "mono") + 18 + 24 + 14 + NB + 8;
    const c = E(`<div class="chip" style="left:${x}px;top:0;font-size:${FS}px;padding:6px 24px 8px 14px;display:flex;align-items:center;gap:14px">
      <span style="display:inline-flex;align-items:center;justify-content:center;width:${NB}px;height:${NB}px;border-radius:50%;background:${C.strong};border:3px solid ${C.soft};color:${C.text};font-size:26px">${i + 1}</span>${s}</div>`, track);
    gsap.set(c, { yPercent: -50 });
    hide(c);
    const t = B[key];
    tl.to(c, { opacity: 1, duration: 0.1 }, t - 0.12);
    tl.fromTo(c, { y: 30, scale: 0.85 }, { y: 0, scale: 1, duration: 0.4, ease: "back.out(2)" }, t - 0.12);
    tl.set(c, ON, t - 0.12);
    if (S.length) {
      tl.set(S[S.length - 1].c, OFF, t - 0.12);
      const ar = E(`<div style="position:absolute;left:${x - GAPX + 10}px;top:-5px;width:${GAPX - 20}px;height:10px;border-radius:5px;background:${C.highlight}"></div>`, track);
      gsap.set(ar, { scaleX: 0, transformOrigin: "0 50%" });
      tl.to(ar, { scaleX: 1, duration: 0.2, ease: "power2.out" }, t - 0.25);
    }
    if (x + w > aw) tl.to(track, { x: -(x + w - aw), duration: 0.45, ease: "power3.inOut" }, t - 0.35);
    S.push({ c, x, w });
    x += w + GAPX;
  });
  leave(tl, [clip, k].filter(Boolean), D - 0.32);
  guard(AREA(cfg), "steps");
};

// ------------------------------------------------------------------ fluxo: caixas ligadas por setas (A → B → C)
// cfg: title?, nodes [[texto, chave, icon?]]; deitado quando a área é larga, em pé quando é alta
SCENES.flow = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const n = cfg.nodes.length;
  const lying = cfg.direction ? cfg.direction === "lying" : aw > ah * 1.4;
  const top = cfg.title ? 70 : 0;
  const k = cfg.title ? kicker(tl, cfg.title, ax, ay, b(B, "on", 0.1)) : null;
  const S = svgLayer();
  const pos = [];
  let bw, bh;
  if (lying) {
    const gap = 70;
    bw = Math.min(380, (aw - gap * (n - 1)) / n); bh = Math.min(ah - top - 10, bw * 0.75);
    const tot = bw * n + gap * (n - 1), x0 = ax + (aw - tot) / 2, yc = ay + top + (ah - top) / 2;
    for (let i = 0; i < n; i++) pos.push([x0 + i * (bw + gap) + bw / 2, yc]);
  } else {
    const gap = 54;
    bh = Math.min(170, (ah - top - gap * (n - 1)) / n); bw = Math.min(aw, 560);
    const tot = bh * n + gap * (n - 1), y0 = ay + top + (ah - top - tot) / 2, xc = ax + bw / 2;
    for (let i = 0; i < n; i++) pos.push([xc, y0 + i * (bh + gap) + bh / 2]);
  }
  const els = cfg.nodes.map(([s, key, ic], i) => {
    const [cx, cy] = pos[i];
    const is = Math.min(lying ? bh * 0.45 : bh * 0.62, 110);
    const fs = fits([s], lying ? bw - 30 : bw - is - 60, 40, 26);
    const nd = E(`<div class="panel g" style="left:${cx - bw / 2}px;top:${cy - bh / 2}px;width:${bw}px;height:${bh}px;display:flex;
      ${lying ? "flex-direction:column;justify-content:center" : "flex-direction:row;padding-left:24px"};align-items:center;gap:14px">
      ${ic ? `<div style="width:${is}px;height:${is}px;flex:none">${iconSvg(ic)}</div>` : ""}
      <div class="lbl" style="position:relative;font-size:${fs}px;letter-spacing:0.03em;text-transform:none">${s}</div></div>`);
    hide(nd);
    pop(tl, nd, b(B, key, 0.3 + i * 0.6) - 0.1, { s: 0.6 });
    if (i) {
      const [px, py] = pos[i - 1];
      const a = lying ? arrow(S, px + bw / 2 + 10, py, cx - bw / 2 - 12, cy, { color: C.highlight, w: 7 })
                        : arrow(S, px, py + bh / 2 + 8, cx, cy - bh / 2 - 10, { color: C.highlight, w: 7 });
      drawArrow(tl, a, b(B, key, 0.3 + i * 0.6) - 0.35, 0.3);
    }
    return nd;
  });
  leave(tl, [k, S, ...els].filter(Boolean), D - 0.32);
  guard(AREA(cfg), "flow");
};

// ------------------------------------------------------------------ texto de impacto ("COMO ASSIM?")
// cfg: texto, cor? (nome de cor do tema), r? (rotação)
SCENES.pop = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const lines = cfg.text.split("<br>");
  const fs = Math.min(cfg.size || 130, fits(lines, aw - 40, 150, 50, "title"), Math.floor((ah - 20) / (lines.length * 1.08)));
  const n = E(`<div class="big g" style="font-size:${fs}px;text-align:center;color:${cfg.color ? C[cfg.color] : C.text}">${cfg.text}</div>`);
  place(n, ax + aw / 2, ay + ah / 2); hide(n);
  gsap.set(n, { rotation: cfg.r ?? -3 });
  const t = b(B, "on", 0.05);
  tl.to(n, { opacity: 1, duration: 0.05 }, t);
  tl.fromTo(n, { scale: 2.0 }, { scale: 1, duration: 0.3, ease: "power4.out" }, t);
  shake(tl, n, t + 0.3, 10, 0.3);
  tl.to(n, { opacity: 0, scale: 0.92, duration: 0.25 }, D - 0.3);
  guard(AREA(cfg), "pop");
};

// ------------------------------------------------------------------ número que conta (7 + 4 + 2 = 13)
// cfg: value (número final), start? (0), label (texto embaixo), prefix?, suffix?; B.on (começa), B.end (chega no número)
SCENES.number = (tl, B, D, cfg) => {
  const [ax, ay, aw, ah] = AREA(cfg);
  const fsN = Math.min(220, ah * 0.5, fits([`${cfg.prefix || ""}${cfg.value}${cfg.suffix || ""}`], aw - 40, 220, 80, "title"));
  const nn = E(`<div class="big g" style="font-size:${fsN}px;color:${C.text}"></div>`);
  place(nn, ax + aw / 2, ay + ah / 2 - fsN * 0.2); hide(nn);
  const o = { v: cfg.start || 0 };
  const fmt = () => { nn.textContent = `${cfg.prefix || ""}${Math.round(o.v)}${cfg.suffix || ""}`; };
  fmt();
  const t0 = b(B, "on", 0.1), t1 = Math.max(t0 + 0.4, b(B, "end", t0 + 1.2));
  pop(tl, nn, t0, { s: 0.5 });
  tl.to(o, { v: cfg.value, duration: t1 - t0, ease: "power2.out", onUpdate: fmt }, t0);
  if (cfg.label) {
    const fsR = fits([cfg.label], aw - 40, 48, 30, "title");
    const r = E(`<div class="lbl g" style="font-size:${fsR}px;color:${C.soft}">${cfg.label}</div>`);
    place(r, ax + aw / 2, ay + ah / 2 + fsN * 0.45); hide(r);
    fadeIn(tl, r, t0 + 0.25);
    leave(tl, r, D - 0.3);
  }
  tl.to(nn, { scale: 1.12, duration: 0.15, yoyo: true, repeat: 1, ease: "power2.out" }, t1);
  leave(tl, nn, D - 0.3);
  guard(AREA(cfg), "number");
};

// ------------------------------------------------------------------ destaques sobre a gravação de tela
// cfg.boxes: [[x0, y0, x1, y1, texto|null, chave_on, chave_off|null]] em px do quadro 1920x1080 (sem área)
SCENES.highlight = (tl, B, D, cfg) => {
  cfg.boxes.forEach(([x0, y0, x1, y1, txt, kon, koff]) => {
    const t = B[kon], t1 = koff ? B[koff] : D;
    const r = E(`<div style="position:absolute;left:${x0}px;top:${y0}px;width:${x1 - x0}px;height:${y1 - y0}px;border:7px solid ${C.highlight};border-radius:18px;
      box-shadow:0 0 0 4px ${rgba(C.bg, 0.6)}, 0 0 40px ${rgba(C.highlight, 0.6)}"></div>`);
    hide(r);
    tl.to(r, { opacity: 1, duration: 0.1 }, t);
    tl.fromTo(r, { scale: 1.15 }, { scale: 1, duration: 0.35, ease: "back.out(2)" }, t);
    if (txt) {
      const dir = x1 + 30 + larg(txt, 34, "mono") < 1880;
      const l = E(`<div class="chip on" style="font-size:34px;${dir ? `left:${x1 + 24}px` : `right:${1920 - x0 + 24}px`};top:${(y0 + y1) / 2 - 30}px">${txt}</div>`);
      hide(l); pop(tl, l, t + 0.15, { s: 0.6 }); fadeOut(tl, l, t1 - 0.2);
    }
    fadeOut(tl, r, t1 - 0.2);
  });
};

// ------------------------------------------------------------------ cartão de capítulo (tela cheia, opaco)
// cfg: kicker ("PARTE 01"), titulo [linhas], sub?, tsize?
SCENES.card = (tl, B, D, cfg) => {
  const bg = E(`<div class="bg"></div>`); E(`<div class="dots"></div>`);
  tl.fromTo(bg, { scale: 1.0, x: 0 }, { scale: 1.06, x: -30, duration: D, ease: "none" }, 0);
  const sweep = E(`<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;background:${C.strong};transform-origin:100% 50%"></div>`);
  tl.fromTo(sweep, { scaleX: 1 }, { scaleX: 0, duration: 0.42, ease: "power3.inOut" }, 0.0);
  const ts = cfg.tsize || fits(cfg.title, 1600, 110, 60, "title");
  const y0 = 540 - ((ts + 18) * cfg.title.length + (cfg.sub ? 80 : 0)) / 2;
  const kick = E(`<div class="lbl mono" style="font-size:32px;letter-spacing:0.3em;color:${C.soft};left:140px;top:${y0 - 92}px"></div>`);
  decode(tl, kick, cfg.kicker || "", 0.2, 0.45);
  const bar = E(`<div style="position:absolute;left:140px;top:${y0 - 40}px;width:0px;height:8px;border-radius:4px;background:${C.highlight}"></div>`);
  tl.to(bar, { width: 150, duration: 0.4, ease: "power3.out" }, 0.3);
  cfg.title.forEach((t, i) => {
    const n = E(`<div class="big" style="font-size:${ts}px;letter-spacing:0.02em;left:134px;top:${y0 + i * (ts + 18)}px;${i ? `color:${C.soft}` : ""}">${t}</div>`);
    hide(n);
    tl.to(n, { opacity: 1, duration: 0.15 }, 0.32 + i * 0.12);
    tl.fromTo(n, { x: -110 }, { x: 0, duration: 0.55, ease: "power3.out" }, 0.32 + i * 0.12);
  });
  if (cfg.sub) {
    const sub = E(`<div class="lbl mono" style="font-size:38px;color:${C.text};left:140px;top:${y0 + cfg.title.length * (ts + 18) + 34}px"></div>`);
    typeText(tl, sub, cfg.sub, 0.8, 52);
  }
  const fade = E(`<div style="position:absolute;left:0;top:0;width:1920px;height:1080px;background:${C.bg}"></div>`);
  hide(fade);
  tl.to(fade, { opacity: 1, duration: 0.32, ease: "power1.in" }, D - 0.34);
};
