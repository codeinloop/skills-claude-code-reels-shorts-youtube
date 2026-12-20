// Cenas de __JOB__ (estilo cartoon-explicativo; arte C e movimento M em animation/cartoon/cartoon.js).
// SCN.<nome> = (svg, shot, m, H) => { ... }   H = 742 (split: painel y 428–1170) ou 1492 (cartoon: painel y 428–1920).
// Zonas do viewBox: título animado y≈120–300 (split) / 160–360 (cartoon); legenda y≈712–742 (split, na emenda) /
// 930–1010 (cartoon). Chão: C.GYS = 690 (split) / C.GYC = 1010 (cartoon). Arte dentro de x 70–930 (margem segura;
// conte o zoom do m.kb). Posicione com C.at(id, x, y, escala, desenho) e anime só pelo id, em tempo absoluto:
// m.kb (Ken Burns, sempre), m.pop, m.drop, m.slide, m.stamp, m.shake, m.out, m.talk, m.blink, m.point, m.type, m.draw…
// Cores: C.PAL (os papéis do tema: destaque, forte, suave, positivo, alerta, texto… e tons derivados). Nada de Math.random.
const P = C.PAL;

// gancho (split): a metáfora da tese já no 1º quadro
SCN.hook = (svg, sh, m, H) => {
  const g = C.scene(svg, C.bg(H, 11) +
    C.at("g_eu", 260, C.GYS, 1.15, C.person("g_p", { shirt: P.strong })) +
    C.at("g_bal", 470, 300, 1, C.balloon("?", { size: 64 })) +
    C.at("g_lap", 650, C.GYS, 0.7, C.laptop(C.mono(-200, -200, "$ _", { size: 40, fill: P.soft, bold: true }))));
  m.kb(g, sh.t, sh.t + sh.d, { s0: 1.0, s1: 1.07, ox: 520, oy: 420 });
  m.pop("g_bal", sh.b.t, { org: "0% 100%" });
  m.pop("g_lap", sh.b.t + 0.4);
  m.blink("g_p", sh.t, sh.t + sh.d);
};

// ideia (cartoon ou split): ponto de partida para as cenas do beat map
SCN.idea = (svg, sh, m, H) => {
  const gy = H > 1000 ? C.GYC : C.GYS, k = H > 1000 ? 1.5 : 1.1;
  const g = C.scene(svg, C.bg(H, 17 + Math.round(sh.t)) +
    C.at(`i_bot${Math.round(sh.t * 10)}`, 190, gy, k * 1.4, C.bot()) +      // no chão, fora do meio (a legenda fica no meio)
    C.at(`i_tag${Math.round(sh.t * 10)}`, 600, gy - 300 * k, k, C.tag("IDEIA", { size: 34 })));
  m.kb(g, sh.t, sh.t + sh.d, { s0: 1.0, s1: 1.06, ox: 540, oy: gy - 200 });
  m.pop(`i_bot${Math.round(sh.t * 10)}`, sh.b.t);
  m.pop(`i_tag${Math.round(sh.t * 10)}`, sh.b.t + 0.3, { org: "50% 50%" });
};
