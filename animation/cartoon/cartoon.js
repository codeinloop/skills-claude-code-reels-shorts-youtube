// cartoon-explicativo: desenhos em SVG feitos em código (personagens, cenário, objetos) + receitas de movimento GSAP.
// Cores: só do tema (const THEME, injetado antes deste arquivo pelo kit, a partir de animation/themes/<name>.json); os tons
// da ilustração saem de misturas das cores do tema, então trocar o tema repinta tudo. Fontes: a de título e a mono do tema.
// Tudo é determinístico: nada de Math.random, só hash(i, k).
//
// Convenção de posicionamento: cada coisa animável é  <g transform="translate(x,y) scale(k)"><g id=… class="a">…</g></g>.
// O GSAP só mexe no <g> de dentro (que nasce sem transform), então pop/queda/escala nunca brigam com a posição.
// Origem local dos personagens e objetos "de chão" = centro da base (pés); y negativo para cima.

const C = (() => {
  const K = THEME.colors;
  const hx = (c) => { const h = c.replace("#", ""); return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)); };
  const mix = (a, b, t) => "#" + hx(a).map((v, i) => Math.round(v + (hx(b)[i] - v) * t).toString(16).padStart(2, "0")).join("");
  const OL = K.outline || K.bg;                      // contorno
  const PAL = {
    // os papéis do tema, com o mesmo nome
    bg: K.bg, band: K.band, panel: K.panel, line: K.line, text: K.text, muted: K.muted,
    highlight: K.highlight, strong: K.strong, soft: K.soft, positive: K.positive, warning: K.warning,
    // nomes curtos que as cenas usam (navy = faixa, purple = destaque, pdeep = forte, lav = suave, white = texto, dim = apagado)
    navy: K.band, deep: K.bg, ink: mix(K.panel, K.line, 0.1), purple: K.highlight, pdeep: K.strong, lav: K.soft, white: K.text,
    dim: K.muted, green: K.positive, red: K.warning,
    // tons da ilustração (céu, prédios, chão, roupas), misturas do tema
    sky0: K.panel, sky1: mix(K.panel, K.strong, 0.2), sky2: mix(K.panel, K.strong, 0.42),
    b1: mix(K.panel, K.line, 0.6), b2: mix(K.line, K.strong, 0.08), b3: mix(K.line, K.strong, 0.2),
    win: K.soft, ground: mix(K.bg, K.panel, 0.8), road: mix(K.panel, K.line, 0.35),
    curb: mix(K.panel, K.line, 0.8), pave: mix(K.panel, K.line, 0.5), bush: mix(K.panel, K.strong, 0.25),
    canopy: mix(K.panel, K.strong, 0.35), trunk: mix(K.line, K.strong, 0.2), hood: mix(K.panel, K.strong, 0.12),
    glove: mix(K.muted, K.panel, 0.35), shade: mix(K.bg, K.panel, 0.3), bunt1: mix(K.highlight, K.strong, 0.3),
    bunt2: mix(K.strong, K.bg, 0.15), dsky0: mix(K.bg, K.panel, 0.2), dsky1: mix(K.panel, K.strong, 0.05),
    dsky2: mix(K.panel, K.strong, 0.2), gdeep: mix(K.positive, K.bg, 0.5),
    // pele, cabelo, boca e madeira não seguem o tema
    mouth: "#3a1030", wood: "#6b4a32",
    skin: ["#f2c6a0", "#d9a27a", "#a8704a", "#7a4b30"], hair: ["#1d1530", "#3b2a20", "#5b3a26", "#c9c3d9"],
  };
  const FT = { title: `'${THEME.fonts.title}', sans-serif`, mono: `'${THEME.fonts.mono}', monospace` };
  const hash = (i, k) => { let n = (i * 374761393 + k * 668265263) | 0; n = Math.imul(n ^ (n >>> 13), 1274126177); return ((n ^ (n >>> 16)) >>> 0) / 4294967296; };
  const esc = (s) => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
  const st = (w) => `stroke="${OL}" stroke-width="${w === undefined ? 5 : w}" stroke-linejoin="round" stroke-linecap="round"`;
  // posição + grupo animável
  const at = (id, x, y, k, inner, cls) => `<g transform="translate(${x},${y}) scale(${k || 1})"><g id="${id}" class="a ${cls || ""}">${inner}</g></g>`;
  const label = (x, y, txt, o = {}) => `<text x="${x}" y="${y}" text-anchor="${o.anchor || "middle"}" font-family="${FT.title}" font-weight="700" font-size="${o.size || 30}" fill="${o.fill || PAL.navy}"${o.stroke ? ` stroke="${o.stroke}" stroke-width="${o.sw || 8}" paint-order="stroke" stroke-linejoin="round"` : ""}${o.ls ? ` letter-spacing="${o.ls}"` : ""}>${esc(txt)}</text>`;
  const mono = (x, y, txt, o = {}) => `<text x="${x}" y="${y}" text-anchor="${o.anchor || "start"}" font-family="${FT.mono}" font-weight="${o.bold ? 700 : 400}" font-size="${o.size || 26}" fill="${o.fill || PAL.white}">${esc(txt)}</text>`;

  // ------------------------------------------------------------------ cenário
  function sky(w, h, o = {}) {
    const id = "sk" + Math.round(hash(w, h) * 1e6);
    let s = `<defs><linearGradient id="${id}" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${o.top || PAL.sky0}"/><stop offset="0.65" stop-color="${o.mid || PAL.sky1}"/><stop offset="1" stop-color="${o.bot || PAL.sky2}"/></linearGradient>
      <radialGradient id="${id}g" cx="0.5" cy="1" r="0.7"><stop offset="0" stop-color="${PAL.lav}" stop-opacity="0.28"/><stop offset="1" stop-color="${PAL.lav}" stop-opacity="0"/></radialGradient></defs>
      <rect x="-200" y="-200" width="${w + 400}" height="${h + 400}" fill="url(#${id})"/><rect x="-200" y="${h * 0.25}" width="${w + 400}" height="${h * 0.8}" fill="url(#${id}g)"/>`;
    for (let i = 0; i < (o.stars === undefined ? 36 : o.stars); i++)
      s += `<circle cx="${(hash(i, 1) * (w + 200) - 100).toFixed(0)}" cy="${(hash(i, 2) * h * 0.55).toFixed(0)}" r="${(1.5 + hash(i, 3) * 2.6).toFixed(1)}" fill="${PAL.white}" opacity="${(0.25 + hash(i, 4) * 0.5).toFixed(2)}"/>`;
    if (o.moon) s += `<circle cx="${o.moon[0]}" cy="${o.moon[1]}" r="${o.moon[2] || 46}" fill="${PAL.lav}" opacity="0.9"/><circle cx="${o.moon[0] + 16}" cy="${o.moon[1] - 8}" r="${o.moon[2] || 46}" fill="${o.mid || PAL.sky1}" opacity="0.55"/>`;
    return s;
  }
  // linha de prédios: x0..x1, base em y, alturas entre hmin..hmax (seed muda o desenho)
  function skyline(x0, x1, y, hmin, hmax, seed, o = {}) {
    let s = "", x = x0, i = 0;
    const cols = o.cols || [PAL.b1, PAL.b2, PAL.b3];
    while (x < x1) {
      const w = 70 + hash(seed, i) * 90, h = hmin + hash(i, seed) * (hmax - hmin), c = cols[i % cols.length];
      s += `<rect x="${x.toFixed(0)}" y="${(y - h).toFixed(0)}" width="${w.toFixed(0)}" height="${(h + 4).toFixed(0)}" fill="${c}" ${st(o.ow === undefined ? 4 : o.ow)}/>`;
      if (hash(i, seed + 7) > 0.55) s += `<rect x="${(x + w / 2 - 6).toFixed(0)}" y="${(y - h - 26).toFixed(0)}" width="12" height="26" fill="${c}" ${st(3)}/>`;
      for (let r = 0; r < Math.floor((h - 30) / 38); r++)
        for (let q = 0; q < Math.floor((w - 16) / 26); q++)
          if (hash(i * 31 + r, q + seed) > 0.42)
            s += `<rect x="${(x + 12 + q * 26).toFixed(0)}" y="${(y - h + 18 + r * 38).toFixed(0)}" width="12" height="18" rx="2" fill="${hash(q, r + i) > 0.7 ? PAL.white : PAL.win}" opacity="${(o.lit || 0.55).toFixed(2)}"/>`;
      x += w + 6; i++;
    }
    return s;
  }
  function street(w, y, h, seed) {          // chão "cheio": calçada, rua, calçada da frente com arbustos e postes
    let s = `<rect x="-200" y="${y}" width="${w + 400}" height="${h + 200}" fill="${PAL.ground}"/>` +
      `<rect x="-200" y="${y}" width="${w + 400}" height="46" fill="${PAL.curb}" stroke="${OL}" stroke-width="4"/>` +
      `<rect x="-200" y="${y + 46}" width="${w + 400}" height="150" fill="${PAL.road}"/>` +
      Array.from({ length: Math.ceil((w + 400) / 130) }, (_, i) => `<rect x="${-200 + i * 130}" y="${y + 117}" width="66" height="9" rx="4" fill="${PAL.dim}" opacity="0.45"/>`).join("") +
      `<rect x="-200" y="${y + 196}" width="${w + 400}" height="${h}" fill="${PAL.pave}" stroke="${OL}" stroke-width="4"/>`;
    for (let i = 0; i < Math.ceil((w + 400) / 54); i++) s += `<path d="M${-200 + i * 54},${y + 196} L${-200 + i * 54},${y + h + 200}" stroke="${OL}" stroke-width="2" opacity="0.35"/>`;
    for (let i = 0; i < 4; i++) {           // postes (luz lavanda)
      const x = 60 + i * 320 + hash(i, seed) * 60, yb = y + 330;
      s += `<rect x="${x - 7}" y="${yb - 300}" width="14" height="300" rx="5" fill="${PAL.b2}" stroke="${OL}" stroke-width="4"/>` +
        `<path d="M${x},${yb - 296} Q${x + 10},${yb - 330} ${x + 54},${yb - 320}" fill="none" stroke="${OL}" stroke-width="12" stroke-linecap="round"/><path d="M${x},${yb - 296} Q${x + 10},${yb - 330} ${x + 54},${yb - 320}" fill="none" stroke="${PAL.b2}" stroke-width="5" stroke-linecap="round"/>` +
        `<ellipse cx="${x + 58}" cy="${yb - 312}" rx="20" ry="11" fill="${PAL.lav}" stroke="${OL}" stroke-width="4"/>` +
        `<ellipse cx="${x + 58}" cy="${yb - 250}" rx="44" ry="70" fill="${PAL.lav}" opacity="0.07"/>`;
    }
    for (let i = 0; i < 14; i++) {          // arbustos na frente
      const x = -60 + i * 90 + hash(i, seed + 3) * 40, r = 46 + hash(seed, i) * 30, yb = y + 410 + hash(i, 5) * 40;
      s += `<circle cx="${x}" cy="${yb}" r="${r}" fill="${i % 3 ? PAL.bush : PAL.canopy}" stroke="${OL}" stroke-width="5"/><circle cx="${x - r * 0.3}" cy="${yb - r * 0.35}" r="${r * 0.28}" fill="${PAL.lav}" opacity="0.12"/>`;
    }
    return s;
  }
  function ground(w, y, h, o = {}) {
    return `<rect x="-200" y="${y}" width="${w + 400}" height="${h + 200}" fill="${o.fill || PAL.ground}"/>` +
      (o.road ? `<rect x="-200" y="${y + o.road[0]}" width="${w + 400}" height="${o.road[1]}" fill="${PAL.road}"/>` +
        Array.from({ length: Math.ceil((w + 400) / 120) }, (_, i) => `<rect x="${-200 + i * 120}" y="${y + o.road[0] + o.road[1] / 2 - 4}" width="60" height="8" rx="4" fill="${PAL.dim}" opacity="0.5"/>`).join("") : "");
  }

  // ------------------------------------------------------------------ personagens
  // o: { skin, hair: "short|curly|long|bald", hairC, shirt, pants, glasses, beard, badge, expr: "happy|neutral|worried|angry", hand }
  function person(id, o = {}) {
    const sk = o.skin || PAL.skin[0], hc = o.hairC || PAL.hair[0], sh = o.shirt || PAL.pdeep, pa = o.pants || PAL.ink;
    const brow = { happy: ["M-34,-306 Q-22,-314 -10,-308", "M10,-308 Q22,-314 34,-306"], neutral: ["M-34,-306 L-10,-307", "M10,-307 L34,-306"],
      worried: ["M-34,-300 Q-22,-312 -10,-312", "M10,-312 Q22,-312 34,-300"], angry: ["M-34,-314 L-10,-302", "M10,-302 L34,-314"] }[o.expr || "happy"];
    const mouth0 = { happy: "M-17,-248 Q0,-232 17,-248", neutral: "M-14,-244 L14,-244", worried: "M-15,-238 Q0,-250 15,-238", angry: "M-15,-238 Q0,-248 15,-238" }[o.expr || "happy"];
    const hair = {
      short: `<path d="M-62,-286 Q-66,-356 0,-358 Q66,-356 62,-286 Q54,-322 0,-326 Q-54,-322 -62,-286Z" fill="${hc}" ${st()}/>`,
      curly: `<path d="M-66,-280 Q-84,-318 -58,-342 Q-52,-372 -20,-368 Q0,-388 24,-370 Q56,-374 62,-344 Q86,-320 66,-280 Q60,-320 30,-326 Q0,-318 -30,-326 Q-58,-320 -66,-280Z" fill="${hc}" ${st()}/>`,
      long: `<path d="M-66,-200 Q-80,-300 -56,-340 Q-30,-370 0,-366 Q30,-370 56,-340 Q80,-300 66,-200 Q58,-260 56,-300 Q30,-318 0,-322 Q-30,-318 -56,-300 Q-58,-260 -66,-200Z" fill="${hc}" ${st()}/>`,
      bald: `<path d="M-58,-300 Q-50,-340 -20,-346" fill="none" stroke="${PAL.white}" stroke-width="5" opacity="0.35"/>`,
    }[o.hair || "short"];
    const glasses = o.glasses ? `<g fill="${PAL.white}" fill-opacity="0.18" ${st(4)}><rect x="-44" y="-300" width="36" height="30" rx="10"/><rect x="8" y="-300" width="36" height="30" rx="10"/><path d="M-8,-288 L8,-288" fill="none"/></g>` : "";
    const beard = o.beard ? `<path d="M-50,-262 Q-46,-214 0,-206 Q46,-214 50,-262 Q30,-240 0,-238 Q-30,-240 -50,-262Z" fill="${hc}" ${st(4)}/>` : "";
    const badge = o.badge ? `<g transform="translate(0,-128)"><rect x="-54" y="-18" width="108" height="36" rx="6" fill="${PAL.white}" ${st(4)}/>${label(0, 9, o.badge, { size: o.badge.length > 9 ? 15 : 18 })}</g>` : "";
    const hand = o.hand || "";
    return `<g id="${id}" class="char">
      <g class="legs"><rect x="-44" y="-74" width="36" height="74" rx="14" fill="${pa}" ${st()}/><rect x="8" y="-74" width="36" height="74" rx="14" fill="${pa}" ${st()}/>
        <ellipse cx="-27" cy="-4" rx="26" ry="11" fill="${PAL.deep}" ${st(4)}/><ellipse cx="27" cy="-4" rx="26" ry="11" fill="${PAL.deep}" ${st(4)}/></g>
      <g class="armL"><path d="M-58,-196 Q-88,-150 -84,-104" fill="none" stroke="${OL}" stroke-width="34" stroke-linecap="round"/><path d="M-58,-196 Q-88,-150 -84,-104" fill="none" stroke="${sh}" stroke-width="24" stroke-linecap="round"/><circle cx="-84" cy="-98" r="15" fill="${sk}" ${st(4)}/></g>
      <g class="armR"><path d="M58,-196 Q88,-150 84,-104" fill="none" stroke="${OL}" stroke-width="34" stroke-linecap="round"/><path d="M58,-196 Q88,-150 84,-104" fill="none" stroke="${sh}" stroke-width="24" stroke-linecap="round"/><circle cx="84" cy="-98" r="15" fill="${sk}" ${st(4)}/>${hand}</g>
      <path d="M-64,-202 Q-74,-126 -58,-66 L58,-66 Q74,-126 64,-202 Q0,-226 -64,-202Z" fill="${sh}" ${st()}/>
      <path d="M-20,-214 L0,-186 L20,-214" fill="${PAL.white}" ${st(4)}/>
      ${badge}
      <g class="head">
        <rect x="-16" y="-226" width="32" height="26" fill="${sk}" ${st(4)}/>
        <circle cx="-60" cy="-276" r="13" fill="${sk}" ${st(4)}/><circle cx="60" cy="-276" r="13" fill="${sk}" ${st(4)}/>
        <ellipse cx="0" cy="-280" rx="60" ry="66" fill="${sk}" ${st()}/>
        ${hair}
        <g class="eyes"><ellipse cx="-24" cy="-284" rx="13" ry="15" fill="${PAL.white}" ${st(3.5)}/><ellipse cx="24" cy="-284" rx="13" ry="15" fill="${PAL.white}" ${st(3.5)}/>
          <circle cx="-22" cy="-281" r="6.5" fill="${OL}"/><circle cx="26" cy="-281" r="6.5" fill="${OL}"/></g>
        <g class="lids" opacity="0"><ellipse cx="-24" cy="-284" rx="15" ry="17" fill="${sk}"/><ellipse cx="24" cy="-284" rx="15" ry="17" fill="${sk}"/><path d="M-38,-283 L-10,-283 M10,-283 L38,-283" stroke="${OL}" stroke-width="4" stroke-linecap="round"/></g>
        <path class="brows" d="${brow[0]} ${brow[1]}" fill="none" stroke="${OL}" stroke-width="6" stroke-linecap="round"/>
        ${glasses}${beard}
        <path class="m0" d="${mouth0}" fill="none" stroke="${OL}" stroke-width="5" stroke-linecap="round"/>
        <ellipse class="m1" cx="0" cy="-242" rx="13" ry="10" fill="${PAL.mouth}" stroke="${OL}" stroke-width="4" opacity="0"/>
      </g>
    </g>`;
  }
  // invasor: capuz, rosto na sombra, olhos acesos (o mesmo personagem do vídeo longo, agora em cartoon)
  function hacker(id, o = {}) {
    const hood = o.hood || PAL.hood, trim = PAL.pdeep;
    const tool = o.tool === "hammer" ? `<g class="tool" transform="translate(84,-104) rotate(-35)"><rect x="-7" y="-150" width="14" height="160" rx="6" fill="${PAL.wood}" ${st(4)}/><rect x="-44" y="-196" width="88" height="56" rx="10" fill="${PAL.dim}" ${st()}/><rect x="-44" y="-196" width="88" height="14" rx="6" fill="${PAL.white}" opacity="0.4"/></g>` : "";
    return `<g id="${id}" class="char">
      <g class="legs"><rect x="-44" y="-74" width="36" height="74" rx="14" fill="${PAL.deep}" ${st()}/><rect x="8" y="-74" width="36" height="74" rx="14" fill="${PAL.deep}" ${st()}/>
        <ellipse cx="-27" cy="-4" rx="26" ry="11" fill="${PAL.ink}" ${st(4)}/><ellipse cx="27" cy="-4" rx="26" ry="11" fill="${PAL.ink}" ${st(4)}/></g>
      <g class="armL"><path d="M-60,-196 Q-92,-150 -86,-104" fill="none" stroke="${OL}" stroke-width="36" stroke-linecap="round"/><path d="M-60,-196 Q-92,-150 -86,-104" fill="none" stroke="${hood}" stroke-width="26" stroke-linecap="round"/><circle cx="-86" cy="-98" r="15" fill="${PAL.glove}" ${st(4)}/></g>
      <g class="armR">${tool}<path d="M60,-196 Q92,-150 86,-104" fill="none" stroke="${OL}" stroke-width="36" stroke-linecap="round"/><path d="M60,-196 Q92,-150 86,-104" fill="none" stroke="${hood}" stroke-width="26" stroke-linecap="round"/><circle cx="86" cy="-98" r="15" fill="${PAL.glove}" ${st(4)}/></g>
      <path d="M-68,-204 Q-78,-126 -60,-64 L60,-64 Q78,-126 68,-204 Q0,-230 -68,-204Z" fill="${hood}" ${st()}/>
      <path d="M-26,-150 L26,-150 L22,-110 L-22,-110Z" fill="${PAL.ink}" ${st(3)}/>
      <g class="head">
        <path d="M-78,-214 Q-92,-330 0,-362 Q92,-330 78,-214 Q40,-232 0,-230 Q-40,-232 -78,-214Z" fill="${hood}" ${st()}/>
        <path d="M-50,-226 Q-58,-312 0,-326 Q58,-312 50,-226 Q0,-212 -50,-226Z" fill="${PAL.shade}" ${st(3)}/>
        <path d="M-78,-214 Q-40,-232 0,-230 Q40,-232 78,-214" fill="none" stroke="${trim}" stroke-width="7"/>
        <g class="eyes"><path d="M-36,-286 L-12,-278 L-14,-270 L-34,-274Z" fill="${PAL.lav}"/><path d="M36,-286 L12,-278 L14,-270 L34,-274Z" fill="${PAL.lav}"/></g>
        <g class="lids" opacity="0"><path d="M-38,-276 L-10,-276 M10,-276 L38,-276" stroke="${PAL.lav}" stroke-width="4"/></g>
        <path class="m0" d="M-12,-246 L12,-246" stroke="${PAL.dim}" stroke-width="3" opacity="0.5"/>
        <ellipse class="m1" cx="0" cy="-246" rx="9" ry="6" fill="${PAL.dim}" opacity="0"/>
      </g>
    </g>`;
  }
  // a Cloudflare como personagem: nuvem com cara de segurança (óculos escuros opcionais)
  function cloud(id, o = {}) {
    const f = o.fill || PAL.white, sh = o.shade || PAL.lav;
    const face = o.face === false ? "" : `<g class="head">
        <g class="eyes"><ellipse cx="-38" cy="-96" rx="12" ry="15" fill="${OL}"/><ellipse cx="38" cy="-96" rx="12" ry="15" fill="${OL}"/><circle cx="-34" cy="-101" r="4" fill="${PAL.white}"/><circle cx="42" cy="-101" r="4" fill="${PAL.white}"/></g>
        <g class="lids" opacity="0"><path d="M-52,-96 L-24,-96 M24,-96 L52,-96" stroke="${OL}" stroke-width="5" stroke-linecap="round"/></g>
        ${o.shades ? `<g class="shades"><path d="M-70,-112 L70,-112 L64,-86 Q40,-74 16,-86 L10,-100 L-10,-100 L-16,-86 Q-40,-74 -64,-86Z" fill="${OL}"/><path d="M-56,-104 L-30,-104" stroke="${PAL.white}" stroke-width="4" opacity="0.5"/></g>` : ""}
        <path class="brows" d="${o.angry ? "M-56,-124 L-20,-112 M20,-112 L56,-124" : "M-54,-122 Q-38,-132 -22,-124 M22,-124 Q38,-132 54,-122"}" fill="none" stroke="${OL}" stroke-width="6" stroke-linecap="round"/>
        <path class="m0" d="M-22,-60 Q0,-44 22,-60" fill="none" stroke="${OL}" stroke-width="6" stroke-linecap="round"/>
        <ellipse class="m1" cx="0" cy="-56" rx="16" ry="12" fill="${PAL.mouth}" stroke="${OL}" stroke-width="4" opacity="0"/></g>`;
    return `<g id="${id}" class="char">
      <path d="M-150,-10 Q-196,-14 -190,-60 Q-188,-104 -142,-104 Q-140,-162 -82,-170 Q-56,-222 0,-218 Q58,-226 82,-176 Q140,-172 146,-110 Q194,-108 194,-58 Q196,-10 150,-10Z" fill="${f}" ${st(6)}/>
      <path d="M-150,-10 Q-180,-14 -184,-44 Q-120,-30 0,-34 Q120,-30 186,-46 Q182,-12 150,-10Z" fill="${sh}" opacity="0.8"/>
      ${face}
      ${o.label ? `<g transform="translate(0,26)"><rect x="-${o.label.length * 11 + 26}" y="-26" width="${o.label.length * 22 + 52}" height="52" rx="14" fill="${PAL.pdeep}" ${st(5)}/>${label(0, 11, o.label, { size: 30, fill: PAL.white })}</g>` : ""}
    </g>`;
  }

  // ------------------------------------------------------------------ objetos
  function padlock(color, o = {}) {
    const c = color || PAL.purple, open = o.open;
    return `<path d="${open ? "M-22,-48 L-22,-74 Q-22,-104 6,-104 Q34,-104 34,-80" : "M-24,-48 L-24,-74 Q-24,-104 0,-104 Q24,-104 24,-74 L24,-48"}" fill="none" stroke="${OL}" stroke-width="20" stroke-linecap="round"/>
      <path d="${open ? "M-22,-48 L-22,-74 Q-22,-104 6,-104 Q34,-104 34,-80" : "M-24,-48 L-24,-74 Q-24,-104 0,-104 Q24,-104 24,-74 L24,-48"}" fill="none" stroke="${PAL.dim}" stroke-width="10" stroke-linecap="round"/>
      <rect x="-42" y="-54" width="84" height="66" rx="14" fill="${c}" ${st()}/><circle cx="0" cy="-28" r="9" fill="${OL}"/><rect x="-4" y="-26" width="8" height="18" rx="3" fill="${OL}"/>`;
  }
  function shield(txt, o = {}) {
    return `<path d="M0,-170 Q60,-150 110,-152 Q118,-40 0,10 Q-118,-40 -110,-152 Q-60,-150 0,-170Z" fill="${o.fill || PAL.purple}" ${st(6)}/>
      <path d="M0,-142 Q46,-128 84,-130 Q88,-48 0,-14 Q-88,-48 -84,-130 Q-46,-128 0,-142Z" fill="${o.inner || PAL.pdeep}" opacity="0.9"/>
      ${txt ? label(0, -62, txt, { size: txt.length > 4 ? 34 : 44, fill: PAL.white }) : ""}`;
  }
  function wall(txt, w = 300, h = 230) {
    let s = `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" fill="${PAL.pdeep}" ${st(6)}/>`;
    for (let r = 0; r < Math.floor(h / 38); r++) {
      const y = -h + 8 + r * 38, off = r % 2 ? 0 : 36;
      for (let x = -w / 2 + 8 - off; x < w / 2 - 8; x += 72) {
        const x0 = Math.max(x, -w / 2 + 8), x1 = Math.min(x + 64, w / 2 - 8);
        if (x1 - x0 > 10) s += `<rect x="${x0}" y="${y}" width="${x1 - x0}" height="30" rx="4" fill="${(r + Math.round(x)) % 3 ? PAL.bunt1 : PAL.bunt2}" stroke="${OL}" stroke-width="2.5"/>`;
      }
    }
    if (!txt) return s;
    const lw = Math.max(172, txt.length * 27 + 44);
    return s + `<g transform="translate(0,${-h - 26})"><rect x="${-lw / 2}" y="-32" width="${lw}" height="64" rx="12" fill="${PAL.white}" ${st(5)}/>${label(0, 14, txt, { size: 40 })}</g>`;
  }
  function house(o = {}) {
    return `<path d="M-150,0 L-150,-170 L0,-280 L150,-170 L150,0Z" fill="${o.fill || PAL.b3}" ${st(6)}/>
      <path d="M-176,-160 L0,-300 L176,-160" fill="none" stroke="${OL}" stroke-width="34" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M-176,-160 L0,-300 L176,-160" fill="none" stroke="${o.roof || PAL.purple}" stroke-width="22" stroke-linecap="round" stroke-linejoin="round"/>
      <rect x="-40" y="-104" width="80" height="104" rx="8" fill="${PAL.ink}" ${st(5)}/><circle cx="24" cy="-50" r="5" fill="${PAL.lav}"/>
      <rect x="-124" y="-140" width="66" height="60" rx="6" fill="${PAL.win}" opacity="0.85" ${st(4)}/><rect x="58" y="-140" width="66" height="60" rx="6" fill="${PAL.win}" opacity="0.85" ${st(4)}/>
      ${o.label ? `<g transform="translate(0,-200)"><rect x="-${o.label.length * 10 + 18}" y="-24" width="${o.label.length * 20 + 36}" height="44" rx="8" fill="${PAL.white}" ${st(4)}/>${label(0, 8, o.label, { size: 24 })}</g>` : ""}`;
  }
  function rack(o = {}) {
    const n = o.units || 4, h = n * 46 + 24;
    let s = `<rect x="-70" y="${-h}" width="140" height="${h}" rx="10" fill="${PAL.b1}" ${st(5)}/>`;
    for (let i = 0; i < n; i++) {
      const y = -h + 12 + i * 46;
      s += `<rect x="-58" y="${y}" width="116" height="36" rx="5" fill="${PAL.ink}" stroke="${OL}" stroke-width="3"/><circle class="led" cx="-40" cy="${y + 18}" r="5" fill="${PAL.lav}"/><circle class="led" cx="-24" cy="${y + 18}" r="5" fill="${hash(i, n) > 0.5 ? PAL.purple : PAL.lav}"/>` +
        `<rect x="0" y="${y + 13}" width="46" height="5" rx="2" fill="${PAL.dim}" opacity="0.6"/><rect x="0" y="${y + 22}" width="34" height="5" rx="2" fill="${PAL.dim}" opacity="0.4"/>`;
    }
    return s + (o.label ? label(0, 40, o.label, { size: o.size || 28, fill: PAL.white, stroke: OL, sw: 9 }) : "");
  }
  function router(o = {}) {
    return `<path d="M-60,-70 L-74,-170" stroke="${OL}" stroke-width="14" stroke-linecap="round"/><path d="M60,-70 L74,-170" stroke="${OL}" stroke-width="14" stroke-linecap="round"/>
      <path d="M-60,-70 L-74,-170" stroke="${PAL.dim}" stroke-width="6" stroke-linecap="round"/><path d="M60,-70 L74,-170" stroke="${PAL.dim}" stroke-width="6" stroke-linecap="round"/>
      <rect x="-120" y="-80" width="240" height="80" rx="16" fill="${PAL.b2}" ${st(6)}/>
      ${[0, 1, 2, 3].map((i) => `<rect class="port" x="${-96 + i * 50}" y="-50" width="36" height="28" rx="4" fill="${PAL.deep}" stroke="${OL}" stroke-width="3"/>`).join("")}
      ${[0, 1, 2].map((i) => `<circle cx="${70 + i * 0}" cy="${-66}" r="0"/>`).join("")}
      <circle cx="-96" cy="-64" r="5" fill="${PAL.lav}"/><circle cx="-80" cy="-64" r="5" fill="${PAL.purple}"/>
      ${o.label ? label(0, 44, o.label, { size: 28, fill: PAL.white, stroke: OL, sw: 9 }) : ""}`;
  }
  // janela de navegador: w x h, barra de endereço com cadeado (id `${id}_lock`) e url
  function browser(id, url, o = {}) {
    const w = o.w || 460, h = o.h || 300;
    return `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="16" fill="${PAL.white}" ${st(6)}/>
      <path d="M${-w / 2},${-h + 16} Q${-w / 2},${-h} ${-w / 2 + 16},${-h} L${w / 2 - 16},${-h} Q${w / 2},${-h} ${w / 2},${-h + 16} L${w / 2},${-h + 64} L${-w / 2},${-h + 64}Z" fill="${PAL.ink}" stroke="${OL}" stroke-width="5"/>
      <circle cx="${-w / 2 + 26}" cy="${-h + 32}" r="7" fill="${PAL.purple}"/><circle cx="${-w / 2 + 48}" cy="${-h + 32}" r="7" fill="${PAL.lav}"/><circle cx="${-w / 2 + 70}" cy="${-h + 32}" r="7" fill="${PAL.dim}"/>
      <rect x="${-w / 2 + 94}" y="${-h + 14}" width="${w - 112}" height="36" rx="18" fill="${PAL.navy}" stroke="${PAL.dim}" stroke-width="2"/>
      <g transform="translate(${-w / 2 + 116},${-h + 44}) scale(0.22)"><g id="${id}_lock" class="a">${padlock(o.lockColor || PAL.green)}</g></g>
      <g id="${id}_url">${mono(-w / 2 + 140, -h + 40, url, { size: 22, fill: PAL.white })}</g>
      <rect x="${-w / 2 + 24}" y="${-h + 86}" width="${w * 0.42}" height="26" rx="6" fill="${PAL.pdeep}"/>
      <rect x="${-w / 2 + 24}" y="${-h + 128}" width="${w - 48}" height="12" rx="6" fill="${PAL.dim}" opacity="0.55"/>
      <rect x="${-w / 2 + 24}" y="${-h + 152}" width="${w - 110}" height="12" rx="6" fill="${PAL.dim}" opacity="0.55"/>
      <rect x="${-w / 2 + 24}" y="${-h + 184}" width="${(w - 64) / 2}" height="${h - 210}" rx="10" fill="${PAL.lav}" opacity="0.7"/>
      <rect x="${8}" y="${-h + 184}" width="${(w - 64) / 2}" height="${h - 210}" rx="10" fill="${PAL.purple}" opacity="0.5"/>`;
  }
  function laptop(inner, o = {}) {
    const w = o.w || 500, h = o.h || 320;
    return `<rect x="${-w / 2 - 18}" y="${-h - 40}" width="${w + 36}" height="${h + 40}" rx="18" fill="${PAL.b1}" ${st(6)}/>
      <g transform="translate(0,-18)">${inner}</g>
      <path d="M${-w / 2 - 60},0 L${w / 2 + 60},0 L${w / 2 + 30},-20 L${-w / 2 - 30},-20Z" fill="${PAL.dim}" ${st(5)}/>`;
  }
  // terminal: linhas como <text> com uma <tspan> por caractere (cls t_<id>_<linha>), para digitar com tl.set
  function terminal(id, lines, o = {}) {
    const w = o.w || 520, h = o.h || 250, lh = o.lh || 42;
    let s = `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="14" fill="${PAL.deep}" ${st(6)}/>
      <rect x="${-w / 2}" y="${-h}" width="${w}" height="40" rx="14" fill="${PAL.ink}" stroke="${OL}" stroke-width="5"/>
      <circle cx="${-w / 2 + 24}" cy="${-h + 20}" r="7" fill="${PAL.purple}"/><circle cx="${-w / 2 + 46}" cy="${-h + 20}" r="7" fill="${PAL.lav}"/>`;
    lines.forEach((L, k) => {
      const txt = typeof L === "string" ? L : L.t, col = (typeof L === "object" && L.c) || (k === 0 ? PAL.lav : PAL.white);
      s += `<text id="${id}_l${k}" x="${-w / 2 + 22}" y="${-h + 82 + k * lh}" font-family="${FT.mono}" font-size="${o.size || 26}" fill="${col}" font-weight="${(typeof L === "object" && L.b) ? 700 : 400}">` +
        [...txt].map((ch, i) => `<tspan class="ch" opacity="0">${esc(ch)}</tspan>`).join("") + `</text>`;
    });
    return s;
  }
  function certificate(o = {}) {
    return `<rect x="-150" y="-210" width="300" height="210" rx="10" fill="${PAL.white}" ${st(6)}/>
      <rect x="-134" y="-194" width="268" height="178" rx="6" fill="none" stroke="${PAL.lav}" stroke-width="4"/>
      ${label(0, -150, o.title || "CERTIFICADO", { size: 30, ls: 1 })}
      <rect x="-100" y="-124" width="200" height="10" rx="5" fill="${PAL.dim}" opacity="0.6"/><rect x="-80" y="-102" width="160" height="10" rx="5" fill="${PAL.dim}" opacity="0.6"/>
      <g transform="translate(92,-46)"><path d="M-14,10 L-24,52 L-8,42 L0,58 L8,42 L24,52 L14,10Z" fill="${PAL.pdeep}" ${st(4)}/><circle r="32" fill="${PAL.purple}" ${st(5)}/><circle r="20" fill="none" stroke="${PAL.white}" stroke-width="4"/></g>`;
  }
  function stamp(txt, o = {}) {
    const w = txt.length * 30 + 50;
    return `<g transform="rotate(${o.rot === undefined ? -10 : o.rot})"><rect x="${-w / 2}" y="-38" width="${w}" height="76" rx="12" fill="${o.fill || "none"}" stroke="${o.color || PAL.purple}" stroke-width="9"/>
      ${label(0, 16, txt, { size: 46, fill: o.color || PAL.purple, ls: 2 })}</g>`;
  }
  function tag(txt, o = {}) {
    const w = Math.max(120, txt.length * (o.size || 30) * 0.66 + 44), h = (o.size || 30) + 30;
    return `<path d="M${-w / 2},${-h / 2} L${w / 2 - 18},${-h / 2} L${w / 2 + 10},0 L${w / 2 - 18},${h / 2} L${-w / 2},${h / 2}Z" fill="${o.fill || PAL.white}" ${st(5)}/>
      <circle cx="${w / 2 - 14}" cy="0" r="6" fill="${OL}"/>` + (o.mono ? mono(-w / 2 + 20, (o.size || 30) * 0.35, txt, { size: o.size || 30, fill: o.color || PAL.navy, bold: true }) :
      label(-6, (o.size || 30) * 0.36, txt, { size: o.size || 30, fill: o.color || PAL.navy }));
  }
  function bot(o = {}) {
    const c = o.fill || PAL.pdeep;
    return `<path d="M0,-58 L0,-74" stroke="${OL}" stroke-width="5"/><circle cx="0" cy="-78" r="7" fill="${PAL.lav}" ${st(3)}/>
      <rect x="-34" y="-58" width="68" height="52" rx="14" fill="${c}" ${st(5)}/>
      <rect x="-22" y="-44" width="44" height="22" rx="8" fill="${PAL.deep}"/><circle cx="-10" cy="-33" r="5" fill="${PAL.lav}"/><circle cx="10" cy="-33" r="5" fill="${PAL.lav}"/>`;
  }
  // balão de fala/pensamento; ponta para baixo-esquerda
  function balloon(txt, o = {}) {
    const w = Math.max(150, txt.length * (o.size || 30) * 0.64 + 54), h = (o.size || 30) + 44;
    return `<path d="M${-w / 2 + 18},${-h} L${w / 2 - 18},${-h} Q${w / 2},${-h} ${w / 2},${-h + 18} L${w / 2},-18 Q${w / 2},0 ${w / 2 - 18},0 L${-w / 2 + 64},0 L${-w / 2 + 30},28 L${-w / 2 + 40},0 L${-w / 2 + 18},0 Q${-w / 2},0 ${-w / 2},-18 L${-w / 2},${-h + 18} Q${-w / 2},${-h} ${-w / 2 + 18},${-h}Z" fill="${o.fill || PAL.white}" ${st(5)}/>` +
      label(0, -h / 2 + (o.size || 30) * 0.36, txt, { size: o.size || 30, fill: o.color || PAL.navy });
  }
  function tree(o = {}) {
    return `<rect x="-9" y="-70" width="18" height="70" rx="6" fill="${PAL.trunk}" ${st(4)}/><circle cx="0" cy="-104" r="${o.r || 52}" fill="${o.fill || PAL.canopy}" ${st(5)}/><circle cx="-16" cy="-120" r="16" fill="${PAL.lav}" opacity="0.18"/>`;
  }
  function arrow(id, d, o = {}) {      // seta desenhável (DrawSVG): caminho + ponta
    return `<g id="${id}"><path class="draw" d="${d}" fill="none" stroke="${OL}" stroke-width="${(o.w || 10) + 8}" stroke-linecap="round" stroke-dasharray="${o.dash || "none"}"/>
      <path class="draw" d="${d}" fill="none" stroke="${o.color || PAL.lav}" stroke-width="${o.w || 10}" stroke-linecap="round" stroke-dasharray="${o.dash || "none"}"/></g>`;
  }
  // ------------------------------------------------------------------ peças genéricas (1º uso: short hotel, 2026-12-03)
  const star = (r, c) => `<path d="M0,${-r} L${r * 0.28},${-r * 0.28} L${r},0 L${r * 0.28},${r * 0.28} L0,${r} L${-r * 0.28},${r * 0.28} L${-r},0 L${-r * 0.28},${-r * 0.28}Z" fill="${c || PAL.white}" ${st(4)}/>`;
  const ring = (r, c) => `<circle r="${r}" fill="none" stroke="${c || PAL.lav}" stroke-width="8"/>`;
  // "bloqueado": selo roxo com X branco; "ok": selo verde com check
  const xmark = (r = 44) => `<circle r="${r}" fill="${PAL.pdeep}" ${st(6)}/><path d="M${-r * 0.42},${-r * 0.42} L${r * 0.42},${r * 0.42} M${r * 0.42},${-r * 0.42} L${-r * 0.42},${r * 0.42}" stroke="${PAL.white}" stroke-width="${r * 0.24}" stroke-linecap="round"/>`;
  const check = (r = 40) => `<circle r="${r}" fill="${PAL.green}" ${st(6)}/><path d="M${-r * 0.42},${r * 0.02} L${-r * 0.1},${r * 0.34} L${r * 0.46},${-r * 0.32}" fill="none" stroke="${PAL.white}" stroke-width="${r * 0.22}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const globe = (r = 60) => `<circle r="${r}" fill="${PAL.lav}" ${st(6)}/><ellipse rx="${r * 0.45}" ry="${r}" fill="none" stroke="${PAL.pdeep}" stroke-width="4"/>
      <path d="M${-r},0 L${r},0 M${-r * 0.86},${-r * 0.5} L${r * 0.86},${-r * 0.5} M${-r * 0.86},${r * 0.5} L${r * 0.86},${r * 0.5}" stroke="${PAL.pdeep}" stroke-width="4"/>`;
  const GYS = 690, GYC = 1010;          // linha do chão no viewBox: split (painel 742 px) e cartoon (1492 px)
  // fundo padrão: céu + prédios + chão (rua cheia no cartoon)
  function bg(H, seed, o = {}) {
    const gy = H > 1000 ? GYC : GYS;
    return sky(1080, H, { moon: o.moon, top: o.dark ? PAL.dsky0 : undefined, mid: o.dark ? PAL.dsky1 : undefined, bot: o.dark ? PAL.dsky2 : undefined, stars: o.stars }) +
      skyline(-80, 1160, gy, H > 1000 ? 220 : 150, H > 1000 ? 520 : 330, seed, { lit: o.dark ? 0.35 : 0.55 }) +
      (H > 1000 ? street(1080, gy, H - gy, seed) : ground(1080, gy, H - gy, { road: [20, 40] }));
  }
  function scene(svg, inner) { svg.innerHTML = `<g class="kb">${inner}</g>`; return svg.querySelector(".kb"); }
  // prédio (hotel): térreo com porta + n andares. ids: _hl{k} destaque do andar k (opacity), _d{k} laje animável abaixo do andar k
  // (k = 0 é a laje entre o térreo e o 1º andar; k = n é o teto), _sign placa no topo. o.cut = andares em corte, com portas.
  function building(id, o = {}) {
    const w = o.w || 440, n = o.n || 3, fh = o.fh || 96, lb = o.lobby || 116, H = lb + n * fh;
    let s = `<rect x="${-w / 2}" y="${-H}" width="${w}" height="${H}" fill="${o.fill || PAL.b3}" ${st(6)}/>` +
      `<rect x="${-w / 2 - 16}" y="${-H - 20}" width="${w + 32}" height="24" rx="6" fill="${PAL.pdeep}" ${st(5)}/>`;
    // térreo
    s += `<path d="M-120,${-lb + 6} L120,${-lb + 6} L104,${-lb + 34} L-104,${-lb + 34}Z" fill="${PAL.purple}" ${st(4)}/>` +
      `<rect x="-48" y="-92" width="96" height="92" rx="6" fill="${PAL.lav}" fill-opacity="0.85" ${st(5)}/><path d="M0,-92 L0,0" stroke="${OL}" stroke-width="4"/>` +
      `<rect x="${-w / 2 + 26}" y="-86" width="${Math.min(90, w / 2 - 90)}" height="56" rx="6" fill="${PAL.win}" opacity="0.85" ${st(4)}/>` +
      `<rect x="${w / 2 - 26 - Math.min(90, w / 2 - 90)}" y="-86" width="${Math.min(90, w / 2 - 90)}" height="56" rx="6" fill="${PAL.win}" opacity="0.85" ${st(4)}/>`;
    for (let k = 0; k < n; k++) {
      const y1 = -(lb + (k + 1) * fh);
      if (!o.cut) {
        const m = o.win || 4;
        for (let j = 0; j < m; j++) s += `<rect x="${(-w / 2 + (w / m) * (j + 0.5) - 24).toFixed(1)}" y="${y1 + 20}" width="48" height="${fh - 40}" rx="6" fill="${hash(j, k + 3) > 0.35 ? PAL.win : PAL.ink}" opacity="0.85" ${st(4)}/>`;
      } else {
        const r = o.rooms || 3, rw = (w - 24) / r;
        s += `<rect x="${-w / 2 + 12}" y="${y1 + 10}" width="${w - 24}" height="${fh - 18}" fill="${PAL.ink}"/>`;
        for (let j = 0; j < r; j++) {
          const x0 = -w / 2 + 12 + j * rw;
          if (j) s += `<path d="M${x0},${y1 + 10} L${x0},${y1 + fh - 8}" stroke="${OL}" stroke-width="5"/>`;
          s += `<rect x="${x0 + rw - 46}" y="${y1 + fh - 8 - Math.min(64, fh - 30)}" width="30" height="${Math.min(64, fh - 30)}" rx="4" fill="${PAL.b2}" ${st(3)}/>` +
            `<circle cx="${x0 + 24}" cy="${y1 + 26}" r="7" fill="${PAL.lav}" opacity="0.8"/>`;
        }
      }
      s += `<rect id="${id}_hl${k}" x="${-w / 2 + 6}" y="${y1 + 6}" width="${w - 12}" height="${fh - 12}" rx="6" fill="${PAL.lav}" opacity="0"/>`;
    }
    if (o.slabs !== false)
      for (let k = 0; k <= n; k++) s += `<g transform="translate(0,${-(lb + k * fh)})"><g id="${id}_d${k}" class="a"><rect x="${-w / 2 - 22}" y="-8" width="${w + 44}" height="16" rx="6" fill="${PAL.purple}" ${st(4)}/></g></g>`;
    if (o.sign) s += `<g transform="translate(0,${-H - 20})"><g id="${id}_sign" class="a"><path d="M-70,0 L-70,-26 M70,0 L70,-26" stroke="${OL}" stroke-width="8"/>` +
      `<rect x="-120" y="-92" width="240" height="68" rx="12" fill="${PAL.navy}" ${st(5)}/>${label(0, -44, o.sign, { size: 44, fill: PAL.lav, ls: 4 })}</g></g>`;
    return `<g id="${id}">${s}</g>`;
  }
  // andar em corte: lajes de cima e de baixo (ids _top/_bot), n quartos com porta (ids _r{k}); origem = centro da laje de baixo
  function floorXs(o = {}) { const w = o.w || 1000, n = o.n || 3, gap = o.gap || 16, rw = (w - (n + 1) * gap) / n; return Array.from({ length: n }, (_, k) => -w / 2 + gap + rw / 2 + k * (rw + gap)); }
  function floor(id, o = {}) {
    const w = o.w || 1000, h = o.h || 330, n = o.n || 3, gap = o.gap || 16, rw = (w - (n + 1) * gap) / n, rh = h - 28;
    let s = `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" fill="${PAL.b1}" ${st(6)}/>`;
    floorXs(o).forEach((x, k) => {
      const dw = Math.min(70, rw * 0.22), dh = Math.min(rh * 0.66, 200);
      s += `<g transform="translate(${x},-12)"><g id="${id}_r${k}" class="a"><rect x="${-rw / 2}" y="${-rh}" width="${rw}" height="${rh}" rx="8" fill="${PAL.b2}" ${st(4)}/>` +
        `<rect x="${-rw / 2}" y="-16" width="${rw}" height="16" fill="${PAL.ink}"/>` +
        `<rect x="${rw / 2 - dw - 18}" y="${-dh}" width="${dw}" height="${dh}" rx="6" fill="${PAL.ink}" ${st(4)}/><circle cx="${rw / 2 - dw - 6}" cy="${-dh / 2}" r="5" fill="${PAL.lav}"/>` +
        `<path d="M${-rw * 0.12},${-rh} L${-rw * 0.12},${-rh + 30}" stroke="${OL}" stroke-width="4"/><circle cx="${-rw * 0.12}" cy="${-rh + 40}" r="11" fill="${PAL.lav}" ${st(3)}/>` +
        `<ellipse cx="${-rw * 0.12}" cy="${-rh + 90}" rx="${rw * 0.3}" ry="60" fill="${PAL.lav}" opacity="0.08"/></g></g>`;
    });
    const slab = (sid, y) => `<g transform="translate(0,${y})"><g id="${id}_${sid}" class="a"><rect x="${-w / 2 - 16}" y="-12" width="${w + 32}" height="24" rx="8" fill="${o.slab || PAL.purple}" ${st(5)}/></g></g>`;
    return `<g id="${id}">${s}${slab("top", -h)}${slab("bot", 0)}</g>`;
  }
  function desk(txt) {
    return `<rect x="-160" y="-96" width="320" height="96" rx="12" fill="${PAL.pdeep}" ${st(6)}/><rect x="-176" y="-108" width="352" height="22" rx="8" fill="${PAL.lav}" ${st(5)}/>` +
      (txt ? `<rect x="-${txt.length * 10 + 24}" y="-70" width="${txt.length * 20 + 48}" height="44" rx="8" fill="${PAL.white}" ${st(4)}/>${label(0, -38, txt, { size: 26 })}` : "");
  }
  // container (caixa de carga) com placa; origem = centro da base
  function container(txt, o = {}) {
    const w = o.w || 220, h = o.h || 120;
    let s = `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="8" fill="${o.fill || PAL.pdeep}" ${st(6)}/>`;
    for (let x = -w / 2 + 16; x < w / 2 - 8; x += 18) s += `<path d="M${x},${-h + 10} L${x},-10" stroke="${OL}" stroke-width="3" opacity="0.45"/>`;
    s += `<rect x="${-w / 2 - 6}" y="${-h - 6}" width="${w + 12}" height="14" rx="5" fill="${PAL.purple}" ${st(4)}/>`;
    if (txt) { const z = o.size || 26, lw = Math.max(100, txt.length * z * 0.66 + 30); s += `<rect x="${-lw / 2}" y="${-h / 2 - z * 0.85}" width="${lw}" height="${z * 1.7}" rx="8" fill="${PAL.white}" ${st(4)}/>${label(0, -h / 2 + z * 0.35, txt, { size: z })}`; }
    return s;
  }
  const media = (s = 120) => `<rect x="${-s / 2}" y="${-s}" width="${s}" height="${s}" rx="${s * 0.22}" fill="${PAL.purple}" ${st(6)}/>` +
    `<path d="M${-s * 0.14},${-s * 0.74} L${s * 0.26},${-s * 0.5} L${-s * 0.14},${-s * 0.26}Z" fill="${PAL.white}" ${st(4)}/>`;
  const monitor = (o = {}) => `<rect x="-14" y="-44" width="28" height="44" fill="${PAL.dim}" ${st(4)}/><rect x="-46" y="-10" width="92" height="12" rx="5" fill="${PAL.dim}" ${st(4)}/>` +
    `<rect x="-74" y="-150" width="148" height="106" rx="10" fill="${PAL.b1}" ${st(6)}/><rect x="-60" y="-136" width="120" height="78" rx="5" fill="${o.screen || PAL.navy}"/>` +
    `<rect x="-50" y="-126" width="56" height="10" rx="4" fill="${PAL.lav}"/><rect x="-50" y="-108" width="96" height="8" rx="4" fill="${PAL.dim}" opacity="0.6"/><rect x="-50" y="-94" width="76" height="8" rx="4" fill="${PAL.dim}" opacity="0.6"/>`;
  // aparelho de rede (client de VPN, Pi-hole...): caixa com leds e placa; origem = centro da base
  function device(txt, o = {}) {
    const w = o.w || 200, h = o.h || 96;
    return `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="14" fill="${o.fill || PAL.lav}" ${st(6)}/>` +
      `<circle class="led" cx="${-w / 2 + 24}" cy="${-h + 24}" r="7" fill="${PAL.green}"/><circle class="led" cx="${-w / 2 + 46}" cy="${-h + 24}" r="7" fill="${PAL.lav}"/>` +
      [0, 1, 2, 3].map((i) => `<rect x="${w / 2 - 30 - i * 16}" y="${-h + 16}" width="8" height="18" rx="3" fill="${PAL.ink}"/>`).join("") +
      (txt ? `<rect x="${-w / 2 + 14}" y="${-h + 44}" width="${w - 28}" height="40" rx="8" fill="${PAL.white}" ${st(4)}/>${label(0, -h + 73, txt, { size: txt.length > 9 ? 20 : 24 })}` : "");
  }
  // placa branca com rótulo (centro)
  const plate = (txt, size = 26) => { const lw = Math.max(90, txt.length * size * 0.68 + 34); return `<rect x="${-lw / 2}" y="${-size * 0.92}" width="${lw}" height="${size * 1.84}" rx="9" fill="${PAL.white}" ${st(5)}/>` + label(0, size * 0.36, txt, { size }); };
  // túnel (DrawSVG): tubo grosso com tracejado no meio
  const tube = (id, d, o = {}) => `<g id="${id}"><path class="draw" d="${d}" fill="none" stroke="${OL}" stroke-width="${(o.w || 38) + 14}" stroke-linecap="round"/>` +
    `<path class="draw" d="${d}" fill="none" stroke="${o.color || PAL.pdeep}" stroke-width="${o.w || 38}" stroke-linecap="round"/>` +
    `<path class="draw" d="${d}" fill="none" stroke="${o.dash || PAL.lav}" stroke-width="6" stroke-linecap="round" stroke-dasharray="16 16"/></g>`;
  const dome = (r, o = {}) => `<path d="M${-r},0 A${r},${r} 0 0 1 ${r},0Z" fill="${PAL.lav}" fill-opacity="${o.op || 0.16}" stroke="${PAL.lav}" stroke-width="7" stroke-dasharray="${o.dash || "none"}"/>`;
  const packet = `<circle r="15" fill="${PAL.white}" ${st(5)}/><circle r="6" fill="${PAL.purple}"/>`;
  const flame = `<path d="M0,0 Q-30,-22 -14,-60 Q-4,-38 4,-44 Q2,-74 20,-94 Q18,-58 34,-38 Q42,-14 0,0Z" fill="${PAL.purple}" ${st(5)}/><path d="M2,-8 Q-14,-20 -4,-40 Q4,-28 10,-34 Q14,-20 2,-8Z" fill="${PAL.lav}"/>`;
  // envelope (centro)
  const envelope = (w = 120, h = 80) => `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="8" fill="${PAL.white}" ${st(5)}/><path d="M${-w / 2 + 4},${-h / 2 + 4} L0,${h * 0.12} L${w / 2 - 4},${-h / 2 + 4}" fill="none" stroke="${OL}" stroke-width="5" stroke-linejoin="round"/>`;
  // crachá / documento de identidade (centro)
  function idcard(o = {}) {
    const w = o.w || 200, h = o.h || 128;
    return `<rect x="-16" y="${-h / 2 - 16}" width="32" height="22" rx="5" fill="${PAL.dim}" ${st(4)}/>` +
      `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="14" fill="${PAL.white}" ${st(5)}/><path d="M${-w / 2 + 14},${-h / 2} L${w / 2 - 14},${-h / 2} Q${w / 2},${-h / 2} ${w / 2},${-h / 2 + 14} L${w / 2},${-h / 2 + 28} L${-w / 2},${-h / 2 + 28} L${-w / 2},${-h / 2 + 14} Q${-w / 2},${-h / 2} ${-w / 2 + 14},${-h / 2}Z" fill="${PAL.purple}" ${st(4)}/>` +
      `<circle cx="${-w / 2 + 48}" cy="12" r="30" fill="${PAL.lav}" ${st(4)}/><circle cx="${-w / 2 + 48}" cy="2" r="11" fill="${PAL.pdeep}"/><path d="M${-w / 2 + 28},34 Q${-w / 2 + 48},14 ${-w / 2 + 68},34" fill="${PAL.pdeep}"/>` +
      `<rect x="${-w / 2 + 92}" y="-8" width="${w - 112}" height="12" rx="6" fill="${PAL.dim}"/><rect x="${-w / 2 + 92}" y="14" width="${(w - 112) * 0.7}" height="12" rx="6" fill="${PAL.dim}" opacity="0.6"/>`;
  }
  // aba anônima: chapéu + óculos (centro)
  const incognito = () => `<ellipse cx="0" cy="-20" rx="112" ry="20" fill="${PAL.ink}" ${st(6)}/><path d="M-62,-26 L-48,-98 Q0,-114 48,-98 L62,-26Z" fill="${PAL.ink}" ${st(6)}/>` +
    `<rect x="-58" y="-50" width="116" height="16" fill="${PAL.pdeep}"/>` +
    `<circle cx="-42" cy="34" r="30" fill="${PAL.white}" fill-opacity="0.15" stroke="${PAL.ink}" stroke-width="10"/><circle cx="42" cy="34" r="30" fill="${PAL.white}" fill-opacity="0.15" stroke="${PAL.ink}" stroke-width="10"/><path d="M-12,32 Q0,22 12,32" fill="none" stroke="${PAL.ink}" stroke-width="8"/>`;
  // painel de gestão genérico (centro da base): barra, menu lateral, linhas animáveis (ids _row{k}) e gráfico
  function dashboard(id, o = {}) {
    const w = o.w || 700, h = o.h || 460, rows = o.rows || 4;
    let s = `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="16" fill="${PAL.navy}" ${st(6)}/>` +
      `<rect x="${-w / 2}" y="${-h}" width="${w}" height="46" rx="16" fill="${PAL.ink}" stroke="${OL}" stroke-width="5"/>` +
      `<circle cx="${-w / 2 + 26}" cy="${-h + 23}" r="7" fill="${PAL.purple}"/><circle cx="${-w / 2 + 48}" cy="${-h + 23}" r="7" fill="${PAL.lav}"/>` +
      `<rect x="${-w / 2 + 12}" y="${-h + 58}" width="160" height="${h - 70}" rx="10" fill="${PAL.ink}"/>`;
    for (let i = 0; i < 6; i++) s += `<rect x="${-w / 2 + 28 + (i % 3 ? 18 : 0)}" y="${-h + 76 + i * 34}" width="${i % 3 ? 100 : 120}" height="14" rx="6" fill="${i % 3 ? PAL.dim : PAL.lav}" opacity="${i % 3 ? 0.55 : 0.9}"/>`;
    const x0 = -w / 2 + 190, rw = w - 210, rh = Math.min(56, (h - 200) / rows - 10);
    for (let k = 0; k < rows; k++) {
      const y = -h + 64 + k * (rh + 10);
      s += `<g transform="translate(${x0},${y})"><g id="${id}_row${k}" class="a"><rect width="${rw}" height="${rh}" rx="8" fill="${PAL.b2}" stroke="${OL}" stroke-width="3"/>` +
        `<circle cx="22" cy="${rh / 2}" r="8" fill="${PAL.green}"/><rect x="42" y="${rh / 2 - 7}" width="${rw * 0.3}" height="14" rx="6" fill="${PAL.white}" opacity="0.85"/>` +
        `<rect x="${rw * 0.55}" y="${rh / 2 - 6}" width="${rw * 0.38}" height="12" rx="6" fill="${PAL.ink}"/><rect x="${rw * 0.55}" y="${rh / 2 - 6}" width="${rw * (0.1 + hash(k, 3) * 0.26)}" height="12" rx="6" fill="${PAL.purple}"/></g></g>`;
    }
    const cy = -24, ch = Math.max(60, h - 64 - rows * (rh + 10) - 40);
    let pl = "";
    for (let i = 0; i <= 10; i++) pl += `${x0 + 10 + i * (rw - 20) / 10},${cy - 10 - (0.25 + hash(i, 7) * 0.7) * (ch - 20)} `;
    return `<g id="${id}">${s}<rect x="${x0}" y="${cy - ch}" width="${rw}" height="${ch}" rx="8" fill="${PAL.ink}"/><polyline points="${pl}" fill="none" stroke="${PAL.lav}" stroke-width="5" stroke-linejoin="round"/></g>`;
  }
  // portão: postes + grade (origem = centro da base); o.open = grade aberta (girada para fora)
  function gate(o = {}) {
    const w = o.w || 220, h = o.h || 200;
    const bars = (x0, x1) => { let b = `<rect x="${x0}" y="${-h + 30}" width="${x1 - x0}" height="14" rx="4" fill="${PAL.dim}" ${st(3)}/><rect x="${x0}" y="-44" width="${x1 - x0}" height="14" rx="4" fill="${PAL.dim}" ${st(3)}/>`; for (let x = x0 + 8; x < x1 - 4; x += 26) b += `<rect x="${x}" y="${-h + 22}" width="10" height="${h - 32}" rx="4" fill="${PAL.dim}" ${st(3)}/>`; return b; };
    const panel = o.open ? `<g transform="translate(${-w / 2 + 20},0) scale(0.28,1) translate(${w / 2 - 20},0)">${bars(-w / 2 + 20, w / 2 - 20)}</g>` : bars(-w / 2 + 20, w / 2 - 20);
    return panel + `<rect x="${-w / 2 - 12}" y="${-h - 20}" width="32" height="${h + 20}" rx="6" fill="${PAL.b3}" ${st(5)}/><rect x="${w / 2 - 20}" y="${-h - 20}" width="32" height="${h + 20}" rx="6" fill="${PAL.b3}" ${st(5)}/>` +
      `<circle cx="${-w / 2 + 4}" cy="${-h - 24}" r="14" fill="${PAL.lav}" ${st(4)}/><circle cx="${w / 2 - 4}" cy="${-h - 24}" r="14" fill="${PAL.lav}" ${st(4)}/>`;
  }
  // cluster genérico (hexágono com nós), caixa de API e ícone de backup — sem logos de marca
  const cluster = (r = 100) => { const pts = Array.from({ length: 6 }, (_, i) => `${(r * Math.cos(Math.PI / 6 + i * Math.PI / 3)).toFixed(1)},${(r * Math.sin(Math.PI / 6 + i * Math.PI / 3)).toFixed(1)}`).join(" ");
    const n = [[0, -r * 0.42], [-r * 0.4, r * 0.3], [r * 0.4, r * 0.3]];
    return `<polygon points="${pts}" fill="${PAL.pdeep}" ${st(6)}/><path d="M${n[0]} L${n[1]} L${n[2]}Z" fill="none" stroke="${PAL.lav}" stroke-width="6"/>` + n.map(([x, y]) => `<circle cx="${x}" cy="${y}" r="${r * 0.17}" fill="${PAL.white}" ${st(4)}/>`).join(""); };
  const apibox = (s = 120) => `<rect x="${-s * 0.6}" y="${-s / 2}" width="${s * 1.2}" height="${s}" rx="18" fill="${PAL.b2}" ${st(6)}/>${mono(0, s * 0.17, "{ }", { size: s * 0.5, fill: PAL.lav, bold: true, anchor: "middle" })}`;
  const backup = (s = 120) => `<ellipse cx="0" cy="${-s * 0.32}" rx="${s * 0.42}" ry="${s * 0.14}" fill="${PAL.lav}" ${st(5)}/><path d="M${-s * 0.42},${-s * 0.32} L${-s * 0.42},${s * 0.3} Q0,${s * 0.5} ${s * 0.42},${s * 0.3} L${s * 0.42},${-s * 0.32}" fill="${PAL.pdeep}" ${st(5)}/>` +
    `<ellipse cx="0" cy="${-s * 0.32}" rx="${s * 0.42}" ry="${s * 0.14}" fill="${PAL.lav}" ${st(5)}/><path d="M${-s * 0.2},${s * 0.06} A${s * 0.2},${s * 0.2} 0 1 0 0,${-s * 0.13}" fill="none" stroke="${PAL.white}" stroke-width="${s * 0.07}" stroke-linecap="round"/><path d="M${-s * 0.04},${-s * 0.22} L${s * 0.04},${-s * 0.13} L${-s * 0.05},${-s * 0.05}" fill="none" stroke="${PAL.white}" stroke-width="${s * 0.06}" stroke-linecap="round" stroke-linejoin="round"/>`;
  // pontos de uma curva quadrática (para M.along)
  const qpts = (p0, p1, p2, n = 12) => Array.from({ length: n + 1 }, (_, i) => { const t = i / n, u = 1 - t; return [u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0], u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]]; });
  // ------------------------------------------------------------------ peças de dev + IA (bug, celular, pergunta, PR, repositório…)
  // inseto "bug" de frente (origem = centro da base): .char com .eyes/.lids/.brows/.m0/.m1 (blink/talk) e .legs
  function insect(id, o = {}) {
    const c = o.fill || PAL.purple, d = o.dark || PAL.pdeep, k = o.k || 1;
    const leg = (s, y, q) => `<path d="M${s * 58},${y} Q${s * 104},${y - 22 + q} ${s * 120},${y + 34 + q}" fill="none" stroke="${OL}" stroke-width="13" stroke-linecap="round"/>` +
      `<path d="M${s * 58},${y} Q${s * 104},${y - 22 + q} ${s * 120},${y + 34 + q}" fill="none" stroke="${PAL.ink}" stroke-width="6" stroke-linecap="round"/>`;
    const brows = o.expr === "angry" ? "M-34,-196 L-8,-184 M8,-184 L34,-196" : o.expr === "worried" ? "M-34,-184 Q-20,-196 -8,-196 M8,-196 Q20,-196 34,-184" : "M-32,-194 Q-20,-202 -8,-196 M8,-196 Q20,-202 32,-194";
    return `<g id="${id}" class="char" transform="scale(${k})">
      <g class="legs">${leg(-1, -112, 0)}${leg(-1, -78, 14)}${leg(-1, -44, 30)}${leg(1, -112, 0)}${leg(1, -78, 14)}${leg(1, -44, 30)}</g>
      <path d="M-22,-196 Q-40,-252 -70,-262" fill="none" stroke="${OL}" stroke-width="7" stroke-linecap="round"/><path d="M22,-196 Q40,-252 70,-262" fill="none" stroke="${OL}" stroke-width="7" stroke-linecap="round"/>
      <circle cx="-72" cy="-264" r="13" fill="${PAL.lav}" ${st(4)}/><circle cx="72" cy="-264" r="13" fill="${PAL.lav}" ${st(4)}/>
      <ellipse cx="0" cy="-82" rx="82" ry="74" fill="${c}" ${st(6)}/>
      <path d="M0,-150 L0,-10" stroke="${OL}" stroke-width="5"/>
      <circle cx="-38" cy="-92" r="13" fill="${d}"/><circle cx="34" cy="-60" r="16" fill="${d}"/><circle cx="-30" cy="-44" r="9" fill="${d}"/><circle cx="40" cy="-110" r="9" fill="${d}"/>
      <g class="head"><ellipse cx="0" cy="-178" rx="54" ry="44" fill="${PAL.ink}" ${st(6)}/>
        <g class="eyes"><ellipse cx="-20" cy="-180" rx="14" ry="16" fill="${PAL.white}" ${st(3.5)}/><ellipse cx="20" cy="-180" rx="14" ry="16" fill="${PAL.white}" ${st(3.5)}/>
          <circle cx="-17" cy="-177" r="7" fill="${OL}"/><circle cx="23" cy="-177" r="7" fill="${OL}"/></g>
        <g class="lids" opacity="0"><ellipse cx="-20" cy="-180" rx="16" ry="18" fill="${PAL.ink}"/><ellipse cx="20" cy="-180" rx="16" ry="18" fill="${PAL.ink}"/></g>
        <path class="brows" d="${brows}" fill="none" stroke="${PAL.lav}" stroke-width="6" stroke-linecap="round"/>
        <path class="m0" d="${o.expr === "angry" ? "M-14,-150 Q0,-160 14,-150" : "M-14,-154 Q0,-142 14,-154"}" fill="none" stroke="${PAL.lav}" stroke-width="5" stroke-linecap="round"/>
        <ellipse class="m1" cx="0" cy="-152" rx="11" ry="8" fill="${PAL.mouth}" stroke="${PAL.lav}" stroke-width="3" opacity="0"/></g>
      ${o.label ? `<g transform="translate(0,-82)">${plate(o.label, o.size || 30)}</g>` : ""}
    </g>`;
  }
  // celular (centro): tela navy com o conteúdo `inner` centrado; o.w/o.h
  function phone(inner, o = {}) {
    const w = o.w || 250, h = o.h || 460;
    return `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="38" fill="${PAL.ink}" ${st(7)}/>` +
      `<rect x="${-w / 2 + 14}" y="${-h / 2 + 14}" width="${w - 28}" height="${h - 28}" rx="28" fill="${o.screen || PAL.navy}"/>` +
      `<rect x="-34" y="${-h / 2 + 22}" width="68" height="16" rx="8" fill="${OL}"/>` + `<g>${inner || ""}</g>`;
  }
  // cartão de pergunta (centro): cabeçalho roxo com "?" e as linhas do texto
  function qcard(lines, o = {}) {
    const z = o.size || 34, w = o.w || Math.max(360, Math.max(...lines.map((l) => l.length)) * z * 0.62 + 70), h = 96 + lines.length * z * 1.25;
    return `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="26" fill="${PAL.white}" ${st(6)}/>` +
      `<path d="M${-w / 2 + 26},${-h / 2} L${w / 2 - 26},${-h / 2} Q${w / 2},${-h / 2} ${w / 2},${-h / 2 + 26} L${w / 2},${-h / 2 + 62} L${-w / 2},${-h / 2 + 62} L${-w / 2},${-h / 2 + 26} Q${-w / 2},${-h / 2} ${-w / 2 + 26},${-h / 2}Z" fill="${PAL.pdeep}" stroke="${OL}" stroke-width="6"/>` +
      `<circle cx="${-w / 2 + 40}" cy="${-h / 2 + 31}" r="18" fill="${PAL.white}"/>` + label(-w / 2 + 40, -h / 2 + 42, "?", { size: 30, fill: PAL.pdeep }) +
      lines.map((l, k) => o.typed ? typed(`${o.typed}_l${k}`, 0, -h / 2 + 62 + 22 + (k + 0.8) * z * 1.2, l, { size: z }) : label(0, -h / 2 + 62 + 22 + (k + 0.8) * z * 1.2, l, { size: z })).join("");
  }
  // texto na fonte de título digitável (uma <tspan class="ch"> por caractere, como o terminal): M.type(id, t, cps)
  function typed(id, x, y, txt, o = {}) {
    return `<text id="${id}" x="${x}" y="${y}" text-anchor="${o.anchor || "middle"}" font-family="${FT.title}" font-weight="700" font-size="${o.size || 30}" fill="${o.fill || PAL.navy}">` +
      [...txt].map((ch) => `<tspan class="ch" opacity="0">${esc(ch)}</tspan>`).join("") + "</text>";
  }
  // cartão de repositório (centro): cabeçalho com ícone de ramo, nome e linhas de arquivos
  function repo(txt, o = {}) {
    const w = o.w || 260, h = o.h || 200;
    let s = `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="18" fill="${PAL.white}" ${st(6)}/>` +
      `<path d="M${-w / 2 + 18},${-h / 2} L${w / 2 - 18},${-h / 2} Q${w / 2},${-h / 2} ${w / 2},${-h / 2 + 18} L${w / 2},${-h / 2 + 58} L${-w / 2},${-h / 2 + 58} L${-w / 2},${-h / 2 + 18} Q${-w / 2},${-h / 2} ${-w / 2 + 18},${-h / 2}Z" fill="${o.fill || PAL.pdeep}" stroke="${OL}" stroke-width="6"/>` +
      `<g transform="translate(${-w / 2 + 34},${-h / 2 + 29})"><circle cx="-6" cy="-10" r="6" fill="none" stroke="${PAL.white}" stroke-width="4"/><circle cx="-6" cy="12" r="6" fill="none" stroke="${PAL.white}" stroke-width="4"/><circle cx="12" cy="12" r="6" fill="none" stroke="${PAL.white}" stroke-width="4"/><path d="M-6,-4 L-6,6 M12,6 Q12,-10 2,-10" fill="none" stroke="${PAL.white}" stroke-width="4"/></g>` +
      label(14, -h / 2 + 42, txt, { size: Math.min(32, (w - 90) / Math.max(2, txt.length * 0.66)), fill: PAL.white });
    for (let i = 0; i < 4; i++) s += `<rect x="${-w / 2 + 24}" y="${-h / 2 + 78 + i * 28}" width="16" height="14" rx="3" fill="${PAL.lav}"/><rect x="${-w / 2 + 50}" y="${-h / 2 + 80 + i * 28}" width="${(w - 90) * (0.45 + hash(i, txt.length) * 0.5)}" height="10" rx="5" fill="${PAL.dim}" opacity="0.6"/>`;
    return s;
  }
  // documento (centro): duas metades animáveis (ids _a, _b) para rasgar; título e linhas
  function doc(id, title, o = {}) {
    const w = o.w || 300, h = o.h || 380, half = (side) => {
      const tear = Array.from({ length: 7 }, (_, i) => `L${i % 2 ? 12 : -12},${(-h / 2 + ((i + 1) * h) / 8).toFixed(1)}`).join(" ");
      const ex = side ? w / 2 : -w / 2;
      const path = `M${ex},${-h / 2} L0,${-h / 2} ${tear} L0,${h / 2} L${ex},${h / 2}Z`;
      let s = `<path d="${path}" fill="${PAL.white}" ${st(6)}/>`;
      for (let r = 0; r < 6; r++) s += `<rect x="${side ? 14 : -w / 2 + 28}" y="${-h / 2 + 130 + r * 34}" width="${w / 2 - 42 - (r % 3) * 14}" height="11" rx="5" fill="${PAL.dim}" opacity="0.6"/>`;
      return `<g id="${id}_${side ? "b" : "a"}" class="a">${s}</g>`;
    };
    return `<g id="${id}">${half(0)}${half(1)}<g id="${id}_h" class="a"><rect x="${-w / 2 + 20}" y="${-h / 2 + 26}" width="${w - 40}" height="74" rx="10" fill="${PAL.pdeep}" ${st(4)}/>` +
      (title.length > 12 ? label(0, -h / 2 + 58, title.split(" ").slice(0, Math.ceil(title.split(" ").length / 2)).join(" "), { size: 24, fill: PAL.white }) +
        label(0, -h / 2 + 88, title.split(" ").slice(Math.ceil(title.split(" ").length / 2)).join(" "), { size: 24, fill: PAL.white }) : label(0, -h / 2 + 75, title, { size: 30, fill: PAL.white })) + `</g></g>`;
  }
  // chip (centro) com pinos e rótulo
  function chip(txt, o = {}) {
    const s = o.s || 200;
    let p = "";
    for (let i = 0; i < 5; i++) { const q = -s / 2 + s * (i + 1) / 6;
      p += `<rect x="${q - 7}" y="${-s / 2 - 26}" width="14" height="30" rx="4" fill="${PAL.dim}" ${st(3)}/><rect x="${q - 7}" y="${s / 2 - 4}" width="14" height="30" rx="4" fill="${PAL.dim}" ${st(3)}/>` +
        `<rect x="${-s / 2 - 26}" y="${q - 7}" width="30" height="14" rx="4" fill="${PAL.dim}" ${st(3)}/><rect x="${s / 2 - 4}" y="${q - 7}" width="30" height="14" rx="4" fill="${PAL.dim}" ${st(3)}/>`; }
    return p + `<rect x="${-s / 2}" y="${-s / 2}" width="${s}" height="${s}" rx="18" fill="${PAL.ink}" ${st(6)}/><rect x="${-s / 2 + 18}" y="${-s / 2 + 18}" width="${s - 36}" height="${s - 36}" rx="10" fill="none" stroke="${PAL.pdeep}" stroke-width="4"/>` +
      `<circle cx="${-s / 2 + 34}" cy="${-s / 2 + 34}" r="7" fill="${PAL.lav}"/>` + (txt ? mono(0, 10, txt, { size: Math.min(30, (s - 40) / (txt.length * 0.56)), fill: PAL.lav, bold: true, anchor: "middle" }) : "");
  }
  // lupa (centro na lente)
  const magnifier = (r = 70) => `<path d="M${r * 0.68},${r * 0.68} L${r * 1.6},${r * 1.6}" stroke="${OL}" stroke-width="${r * 0.42}" stroke-linecap="round"/><path d="M${r * 0.72},${r * 0.72} L${r * 1.56},${r * 1.56}" stroke="${PAL.pdeep}" stroke-width="${r * 0.26}" stroke-linecap="round"/>` +
    `<circle r="${r}" fill="${PAL.lav}" fill-opacity="0.25" stroke="${OL}" stroke-width="${r * 0.2}"/><circle r="${r}" fill="none" stroke="${PAL.dim}" stroke-width="${r * 0.1}"/><path d="M${-r * 0.5},${-r * 0.3} Q${-r * 0.45},${-r * 0.55} ${-r * 0.2},${-r * 0.6}" fill="none" stroke="${PAL.white}" stroke-width="${r * 0.1}" stroke-linecap="round" opacity="0.8"/>`;
  // câmera 360 num bastão (origem = base do bastão): corpo alto com uma lente grande de cada lado
  const cam360 = (o = {}) => `<rect x="-9" y="-160" width="18" height="160" rx="6" fill="${PAL.dim}" ${st(4)}/>` +
    `<rect x="-52" y="-330" width="104" height="180" rx="44" fill="${o.fill || PAL.white}" ${st(6)}/>` +
    `<circle cx="0" cy="-270" r="36" fill="${PAL.ink}" ${st(5)}/><circle cx="0" cy="-270" r="20" fill="${PAL.pdeep}"/><circle cx="-8" cy="-278" r="7" fill="${PAL.white}" opacity="0.8"/>` +
    `<ellipse cx="-52" cy="-270" rx="10" ry="30" fill="${PAL.ink}" ${st(4)}/><ellipse cx="52" cy="-270" rx="10" ry="30" fill="${PAL.ink}" ${st(4)}/>` +
    `<circle class="led" cx="0" cy="-196" r="7" fill="${PAL.green}"/>` + (o.label ? `<g transform="translate(0,-168)">${label(0, 0, o.label, { size: 20, fill: PAL.navy })}</g>` : "");
  // foguete (origem = centro da base); chama em .fire (para pulsar)
  const rocket = (o = {}) => `<g class="fire"><path d="M-26,-6 Q0,86 26,-6Z" fill="${PAL.purple}" ${st(5)}/><path d="M-12,-6 Q0,46 12,-6Z" fill="${PAL.lav}"/></g>` +
    `<path d="M-46,-40 L-84,8 L-40,-6Z" fill="${PAL.pdeep}" ${st(5)}/><path d="M46,-40 L84,8 L40,-6Z" fill="${PAL.pdeep}" ${st(5)}/>` +
    `<path d="M-44,0 L-44,-170 Q-44,-250 0,-290 Q44,-250 44,-170 L44,0Z" fill="${o.fill || PAL.white}" ${st(6)}/>` +
    `<circle cx="0" cy="-170" r="26" fill="${PAL.lav}" ${st(5)}/><path d="M-44,-230 Q0,-210 44,-230" fill="none" stroke="${PAL.purple}" stroke-width="10"/>` +
    (o.label ? `<g transform="translate(0,-90) rotate(-90)">${label(0, 9, o.label, { size: 26, fill: PAL.navy })}</g>` : "");
  // engrenagem (centro)
  function gear(r = 60, o = {}) {
    let d = "";
    const n = o.n || 8;
    for (let i = 0; i < n * 2; i++) { const a = (i * Math.PI) / n, rr = i % 2 ? r * 0.8 : r;
      const a0 = a - Math.PI / n * 0.42, a1 = a + Math.PI / n * 0.42;
      d += `${i ? "L" : "M"}${(rr * Math.cos(a0)).toFixed(1)},${(rr * Math.sin(a0)).toFixed(1)} L${(rr * Math.cos(a1)).toFixed(1)},${(rr * Math.sin(a1)).toFixed(1)} `; }
    return `<path d="${d}Z" fill="${o.fill || PAL.lav}" ${st(6)}/><circle r="${r * 0.32}" fill="${PAL.navy}" ${st(5)}/>`;
  }
  // cartão de pull request (centro): ícone de ramo, título, linhas de diff; selos _ok (check) e _no (X) escondidos para pop
  function prcard(id, o = {}) {
    const w = o.w || 420, h = o.h || 260;
    let s = `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="18" fill="${PAL.white}" ${st(6)}/>` +
      `<g transform="translate(${-w / 2 + 46},${-h / 2 + 46})"><circle cx="-10" cy="-14" r="9" fill="none" stroke="${PAL.pdeep}" stroke-width="5"/><circle cx="-10" cy="18" r="9" fill="none" stroke="${PAL.pdeep}" stroke-width="5"/><circle cx="16" cy="18" r="9" fill="none" stroke="${PAL.pdeep}" stroke-width="5"/>` +
      `<path d="M-10,-5 L-10,9 M16,9 Q16,-14 2,-14" fill="none" stroke="${PAL.pdeep}" stroke-width="5"/></g>` +
      label(-w / 2 + 84, -h / 2 + 56, o.title || "PULL REQUEST", { size: 28, anchor: "start" });
    for (let i = 0; i < 4; i++) { const y = -h / 2 + 96 + i * 34, add = hash(i, 5) > 0.45;
      s += `<rect x="${-w / 2 + 24}" y="${y}" width="${w - 48}" height="26" rx="6" fill="${add ? PAL.green : PAL.lav}" opacity="0.28"/>` +
        mono(-w / 2 + 34, y + 20, add ? "+" : "-", { size: 22, fill: add ? PAL.gdeep : PAL.pdeep, bold: true }) +
        `<rect x="${-w / 2 + 62}" y="${y + 8}" width="${(w - 120) * (0.4 + hash(i, 9) * 0.55)}" height="10" rx="5" fill="${PAL.navy}" opacity="0.5"/>`; }
    return `<g id="${id}">${s}<g transform="translate(${w / 2 - 10},${-h / 2 + 10})"><g id="${id}_ok" class="a">${check(40)}</g></g>` +
      `<g transform="translate(${w / 2 - 10},${-h / 2 + 10})"><g id="${id}_no" class="a">${xmark(42)}</g></g></g>`;
  }
  // post-it (centro)
  function sticky(txt, o = {}) {
    const s = o.s || 150, z = o.size || Math.min(30, (s - 20) / Math.max(3, txt.length * 0.62));
    return `<path d="M${-s / 2},${-s / 2} L${s / 2},${-s / 2} L${s / 2},${s / 2 - 26} L${s / 2 - 26},${s / 2} L${-s / 2},${s / 2}Z" fill="${o.fill || PAL.lav}" ${st(5)}/>` +
      `<path d="M${s / 2},${s / 2 - 26} L${s / 2 - 26},${s / 2 - 26} L${s / 2 - 26},${s / 2}" fill="${PAL.pdeep}" opacity="0.5" ${st(4)}/>` +
      `<rect x="-20" y="${-s / 2 - 10}" width="40" height="18" rx="3" fill="${PAL.white}" opacity="0.7"/>` + label(0, z * 0.36, txt, { size: z });
  }
  // bomba (centro da bola) com pavio e faísca (.spark); rótulo opcional
  const bomb = (txt, o = {}) => `<path d="M40,-70 Q70,-120 110,-110" fill="none" stroke="${OL}" stroke-width="10" stroke-linecap="round"/><path d="M40,-70 Q70,-120 110,-110" fill="none" stroke="${PAL.dim}" stroke-width="4" stroke-linecap="round"/>` +
    `<g class="spark" transform="translate(112,-112)">${star(26, PAL.lav)}${star(13, PAL.white)}</g>` +
    `<rect x="16" y="-96" width="44" height="34" rx="6" fill="${PAL.ink}" ${st(5)} transform="rotate(35 38 -79)"/>` +
    `<circle r="${o.r || 92}" fill="${PAL.ink}" ${st(7)}/><path d="M-50,-44 Q-30,-66 -4,-70" fill="none" stroke="${PAL.white}" stroke-width="10" stroke-linecap="round" opacity="0.35"/>` +
    (txt ? label(0, 12, txt, { size: Math.min(40, 150 / (txt.length * 0.6)), fill: PAL.lav }) : "");
  // calendário (centro) com número grande e legenda
  const calendar = (big, small, o = {}) => `<rect x="-120" y="-130" width="240" height="250" rx="22" fill="${PAL.white}" ${st(6)}/>` +
    `<path d="M-120,-108 Q-120,-130 -98,-130 L98,-130 Q120,-130 120,-108 L120,-62 L-120,-62Z" fill="${PAL.pdeep}" stroke="${OL}" stroke-width="6"/>` +
    `<rect x="-70" y="-152" width="18" height="44" rx="8" fill="${PAL.dim}" ${st(4)}/><rect x="52" y="-152" width="18" height="44" rx="8" fill="${PAL.dim}" ${st(4)}/>` +
    (small ? label(0, -84, small, { size: 28, fill: PAL.white }) : "") + label(0, 70, big, { size: o.size || 120, fill: PAL.navy });
  // prancheta com itens marcáveis (centro): checks em _c{k}
  function checklist(id, items, o = {}) {
    const w = o.w || 360, z = o.size || 28, rh = z * 1.9, h = 90 + items.length * rh;
    let s = `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="20" fill="${PAL.b2}" ${st(6)}/><rect x="${-w / 2 + 16}" y="${-h / 2 + 40}" width="${w - 32}" height="${h - 56}" rx="10" fill="${PAL.white}" ${st(4)}/>` +
      `<rect x="-60" y="${-h / 2 - 16}" width="120" height="48" rx="12" fill="${PAL.dim}" ${st(5)}/>`;
    items.forEach((t, k) => { const y = -h / 2 + 64 + k * rh + rh / 2;
      s += `<rect x="${-w / 2 + 36}" y="${y - z * 0.6}" width="${z * 1.2}" height="${z * 1.2}" rx="6" fill="${PAL.white}" ${st(4)}/>` + label(-w / 2 + 50 + z * 1.4, y + z * 0.36, t, { size: z, anchor: "start" }) +
        `<g transform="translate(${-w / 2 + 36 + z * 0.6},${y})"><g id="${id}_c${k}" class="a"><path d="M${-z * 0.42},0 L${-z * 0.1},${z * 0.36} L${z * 0.6},${-z * 0.5}" fill="none" stroke="${PAL.green}" stroke-width="${z * 0.26}" stroke-linecap="round" stroke-linejoin="round"/></g></g>`; });
    return `<g id="${id}">${s}</g>`;
  }
  // moeda de token (centro)
  const coin = (txt = "T", r = 46) => `<circle r="${r}" fill="${PAL.lav}" ${st(6)}/><circle r="${r * 0.74}" fill="none" stroke="${PAL.pdeep}" stroke-width="${r * 0.08}"/>` + mono(0, r * 0.3, txt, { size: r * 0.86, fill: PAL.pdeep, bold: true, anchor: "middle" });
  // controle de videogame (centro)
  const gamepad = (o = {}) => `<path d="M-150,-50 Q-150,-90 -100,-90 L100,-90 Q150,-90 150,-50 L170,50 Q178,100 130,100 Q100,100 80,60 L-80,60 Q-100,100 -130,100 Q-178,100 -170,50Z" fill="${o.fill || PAL.b3}" ${st(7)}/>` +
    `<path d="M-100,-30 L-100,30 M-130,0 L-70,0" stroke="${PAL.white}" stroke-width="16" stroke-linecap="round"/>` +
    `<circle cx="90" cy="-24" r="14" fill="${PAL.lav}" ${st(4)}/><circle cx="120" cy="6" r="14" fill="${PAL.purple}" ${st(4)}/><circle cx="60" cy="6" r="14" fill="${PAL.green}" ${st(4)}/><circle cx="90" cy="36" r="14" fill="${PAL.white}" ${st(4)}/>`;
  // ícone de app (centro): quadrado arredondado com um glifo simples
  const appicon = (s = 120, glyph = "", fill) => `<rect x="${-s / 2}" y="${-s / 2}" width="${s}" height="${s}" rx="${s * 0.24}" fill="${fill || PAL.purple}" ${st(6)}/>` +
    (glyph ? label(0, s * 0.17, glyph, { size: s * 0.5, fill: PAL.white }) : `<circle r="${s * 0.2}" fill="${PAL.white}" opacity="0.9"/>`);
  return { PAL, OL, FT, mix, hash, at, label, mono, sky, skyline, ground, street, person, hacker, cloud, padlock, shield, wall, house, rack, router,
           browser, laptop, terminal, certificate, stamp, tag, bot, balloon, tree, arrow, st,
           star, ring, xmark, check, globe, GYS, GYC, bg, scene, building, floor, floorXs, desk, container, media, monitor, device, qpts,
           plate, tube, dome, packet, flame, envelope, idcard, incognito, dashboard, gate, cluster, apibox, backup,
           insect, phone, qcard, doc, chip, magnifier, cam360, rocket, gear, prcard, sticky, bomb, calendar, checklist, coin, gamepad, appicon,
           typed, repo };
})();

// ------------------------------------------------------------------ movimento (tudo em tempo absoluto do vídeo)
// Regra das casas de HyperFrames: visibilidade só por tl.set (opacity); entradas animam scale/x/y/rotation;
// fromTo que fala de opacity fala dela no from E no to; estados do quadro 0 vão por gsap.set.
const M = (tl) => {
  const $ = (s, root) => typeof s === "string" ? (root || document).querySelector(s.startsWith("#") || s.startsWith(".") ? s : "#" + s) : s;
  const hide = (el) => gsap.set($(el), { opacity: 0 });
  const show = (el, t) => tl.set($(el), { opacity: 1 }, t);
  const off = (el, t) => tl.set($(el), { opacity: 0 }, t);
  return {
    $, hide, show, off,
    // Ken Burns na cena inteira: escala s0→s1 e deriva dx em px do viewBox, origem (ox, oy) em px do viewBox
    kb(g, t0, t1, o = {}) {
      const e = $(g);
      gsap.set(e, { svgOrigin: `${o.ox || 540} ${o.oy || 400}`, scale: o.s0 || 1, x: 0 });
      tl.fromTo(e, { scale: o.s0 || 1, x: 0, y: 0 }, { scale: o.s1 || 1.07, x: o.dx || 0, y: o.dy || 0, duration: t1 - t0, ease: o.ease || "none", immediateRender: false }, t0);
    },
    pop(el, t, o = {}) {        // surge crescendo e passa um pouco do tamanho
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { scale: 0, rotation: o.rot || 0, transformOrigin: o.org || "50% 100%" }, { scale: 1, rotation: 0, duration: o.d || 0.34, ease: o.ease || "back.out(2.2)", immediateRender: false }, t);
    },
    drop(el, t, o = {}) {       // cai do céu e quica
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { y: -(o.h || 600), rotation: o.rot || 0 }, { y: 0, rotation: 0, duration: o.d || 0.55, ease: "bounce.out", immediateRender: false }, t);
    },
    slide(el, t, o = {}) {      // entra de um lado
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { x: o.dx || -700 }, { x: 0, duration: o.d || 0.45, ease: o.ease || "power3.out", immediateRender: false }, t);
    },
    stamp(el, t, o = {}) {      // carimbo: grande e torto → assenta; a cena treme
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { scale: 2.2, rotation: -14, transformOrigin: "50% 50%" }, { scale: 1, rotation: 0, duration: 0.16, ease: "power4.in", immediateRender: false }, t);
      if (o.shake) this.shake(o.shake, t + 0.16, 6);
    },
    shake(el, t, amp = 8, n = 6) {
      const e = $(el);
      for (let k = 0; k < n; k++) tl.set(e, { x: (C.hash(k, 7) - 0.5) * 2 * amp, y: (C.hash(7, k) - 0.5) * amp }, t + k * 0.033);
      tl.set(e, { x: 0, y: 0 }, t + n * 0.033);
    },
    out(el, t, o = {}) {        // sai encolhendo
      const e = $(el);
      tl.to(e, { scale: 0, transformOrigin: o.org || "50% 100%", duration: o.d || 0.2, ease: "back.in(2)" }, t);
      off(e, t + (o.d || 0.2));
    },
    fade(el, t, d = 0.2, to = 0) { const e = $(el); tl.fromTo(e, { opacity: to ? 0 : 1 }, { opacity: to, duration: d, ease: "none", immediateRender: false }, t); },
    move(el, t, d, vars) { tl.to($(el), Object.assign({ duration: d, ease: "power2.inOut" }, vars), t); },
    // fala: boca abre/fecha a ~7 Hz entre t0 e t1 (m0 = fechada, m1 = aberta)
    talk(ch, t0, t1, seed = 1) {
      const e = $(ch), m0 = e.querySelector(".m0"), m1 = e.querySelector(".m1");
      for (let t = t0, k = 0; t < t1; k++) { const d = 0.1 + C.hash(k, seed) * 0.08;
        tl.set(m1, { opacity: 1 }, t); tl.set(m0, { opacity: 0 }, t); tl.set(m1, { opacity: 0 }, t + d * 0.6); tl.set(m0, { opacity: 1 }, t + d * 0.6); t += d; }
    },
    blink(ch, t0, t1, seed = 2) {
      const lids = $(ch).querySelector(".lids");
      if (!lids) return;
      for (let t = t0 + 0.4 + C.hash(seed, 1) * 1.2, k = 0; t < t1 - 0.2; k++) { tl.set(lids, { opacity: 1 }, t); tl.set(lids, { opacity: 0 }, t + 0.1); t += 2 + C.hash(k, seed) * 2; }
    },
    point(ch, t, o = {}) {      // braço direito sobe para apontar
      const a = $(ch).querySelector(o.left ? ".armL" : ".armR");      // origem = ombro (canto de cima, do lado do corpo, da caixa do braço)
      tl.fromTo(a, { rotation: 0, transformOrigin: o.left ? "100% 0%" : "0% 0%" }, { rotation: o.left ? (o.deg || 70) : -(o.deg || 70), duration: 0.28, ease: "back.out(2)", immediateRender: false }, t);
      if (o.until) tl.to(a, { rotation: 0, duration: 0.25, ease: "power2.inOut" }, o.until);
    },
    hop(el, t, h = 36) { const e = $(el); tl.to(e, { y: -h, duration: 0.14, ease: "power2.out" }, t); tl.to(e, { y: 0, duration: 0.2, ease: "bounce.out" }, t + 0.14); },
    // digita as <tspan class="ch"> de um <text> (terminal) a cps caracteres/s
    type(textEl, t, cps = 22) { const chs = [...$(textEl).querySelectorAll(".ch")]; chs.forEach((c, i) => tl.set(c, { opacity: 1 }, t + i / cps)); return t + chs.length / cps; },
    draw(el, t, d = 0.45) { $(el).querySelectorAll(".draw").forEach((p) => { gsap.set(p, { drawSVG: "0%" }); tl.fromTo(p, { drawSVG: "0%" }, { drawSVG: "100%", duration: d, ease: "power2.inOut", immediateRender: false }, t); }); },
    // chuva: n cópias de um símbolo caindo de y0 até a linha de chão gy, espalhadas em x0..x1
    flyTo(el, t, from, d = 0.5, o = {}) {   // vem de (dx,dy) relativo até a posição, girando
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { x: from[0], y: from[1], rotation: o.rot || 0 }, { x: 0, y: 0, rotation: 0, duration: d, ease: o.ease || "power2.out", immediateRender: false }, t);
    },
    bounceOff(el, t, to, d = 0.5) {         // ricocheteia para (dx,dy) girando e some
      const e = $(el);
      tl.to(e, { x: to[0], y: to[1], rotation: to[2] || 200, duration: d, ease: "power2.out" }, t);
      off(e, t + d);
    },
    drawTo(el, t, d, f) {       // desenha só até a fração f do caminho (a ligação que para no bloqueio)
      $(el).querySelectorAll(".draw").forEach((p) => { gsap.set(p, { drawSVG: "0%" }); tl.fromTo(p, { drawSVG: "0%" }, { drawSVG: `0% ${f * 100}%`, duration: d, ease: "power2.out", immediateRender: false }, t); });
    },
    swap(a, b, t, o = {}) {     // troca um desenho por outro no mesmo lugar (ex.: cadeado aberto → fechado)
      off(a, t); this.stamp(b, t, o);
    },
    burst(el, t) {              // anel que cresce e some
      const e = $(el); hide(e); show(e, t);
      tl.fromTo(e, { scale: 0.3, opacity: 1, transformOrigin: "50% 50%" }, { scale: 1.8, opacity: 0, duration: 0.45, ease: "power2.out", immediateRender: false }, t);
    },
    // percorre pontos absolutos do viewBox (ex.: C.qpts) em d segundos; o elemento é posto em pts[0] (deve nascer em 0,0)
    along(el, t, d, pts, o = {}) {
      const e = $(el); hide(e); show(e, t);
      tl.set(e, { x: pts[0][0], y: pts[0][1] }, t);
      for (let i = 1; i < pts.length; i++) tl.to(e, { x: pts[i][0], y: pts[i][1], duration: d / (pts.length - 1), ease: "none" }, t + d * (i - 1) / (pts.length - 1));
      if (o.hide !== false) off(e, t + d + (o.hold || 0));
    },
    whip(g, t, o = {}) {        // zoom rápido para dentro de um ponto (ox, oy) do viewBox
      const e = $(g);
      tl.to(e, { scale: o.s || 2.6, svgOrigin: `${o.ox} ${o.oy}`, duration: o.d || 0.3, ease: "expo.in" }, t - (o.d || 0.3));
    },
  };
};
