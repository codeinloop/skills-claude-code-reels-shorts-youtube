# Escrever cenas (`cartoon/scenes.js`)

Cada cena é uma função registrada em `SCN`, chamada uma vez por plano que a usa:

```js
const P = C.PAL;
SCN.trava = (svg, sh, m, H) => {          // svg: o <svg> do plano · sh: o plano (t, d, mode, b, dark…) · m: movimento · H: altura
  const b = sh.b;                          // tempos que o cartoon.py passou: b=dict(cadeado=at(41), fecha=at(44, -0.05))
  const gy = H > 1000 ? C.GYC : C.GYS;     // chão do cartoon (1010) ou do split (690)
  const g = C.scene(svg, C.bg(H, 23, { dark: sh.dark, moon: [880, 110, 30] }) +
    C.at("tr_p", 280, gy, 1.1, C.person("tr_pc", { expr: "worried", shirt: P.strong })) +
    C.at("tr_lk", 700, gy - 200, 1.4, C.padlock(P.highlight)));
  m.kb(g, sh.t, sh.t + sh.d, { s0: 1.0, s1: 1.06, ox: 540, oy: gy - 200 });   // Ken Burns: cena nunca parada
  m.pop("tr_lk", b.cadeado, { org: "50% 50%" });                              // aparece na palavra que o nomeia
  m.stamp("tr_lk", b.fecha, { shake: "tr_p" });
  m.blink("tr_pc", sh.t, sh.t + sh.d);
};
```

## Coordenadas

| | split | cartoon |
|---|---|---|
| viewBox (H) | 1080 x 742 (painel y 428–1170) | 1080 x 1492 (painel y 428–1920) |
| título animado | y ≈ 120–300 | y ≈ 160–360 |
| legenda | na emenda, y ≈ 712–742 | y ≈ 930–1010, centrada |
| chão | `C.GYS` = 690 | `C.GYC` = 1010 |

- Tudo dentro de x 70–930 (a guarda mede cada ator `C.at` e o texto desenhado e bloqueia o render se passar por 0,5 s).
  Conte o zoom do Ken Burns: um ator em x vai para `ox + (x − ox)·s1`. Deixe ~20 % de folga na meia-largura (o `pop`
  passa de 1,15).
- Personagem no chão do cartoon em x < 260 ou > 820 (a legenda ocupa o meio de 930 a 1010).
- Título de cena e aparelho grande não dividem o painel: título acima do aparelho, ou plano sem título.

## Biblioteca de desenho `C`

Posicione sempre com `C.at(id, x, y, escala, desenho)`: um grupo externo com o transform e um interno com o `id` que o
GSAP anima. Ids únicos no vídeo inteiro (a mesma cena em dois planos: prefixe os ids pelo plano).

- **Cenário:** `bg(H, seed, {dark, moon:[x,y,r], stars})` (céu + skyline + chão/rua), `sky`, `skyline`, `ground`,
  `street`, `building`, `floor`, `tree`, `cloud`.
- **Elenco:** `person(id, {expr: happy|neutral|worried|angry, hair, glasses, beard, shirt, pants, skin})` com partes
  animáveis (`.armL/.armR/.head/.eyes/.lids/.brows/.m0/.m1`), `hacker`, `bot`, `insect`.
- **Objetos:** `padlock`, `shield`, `wall`, `house`, `rack`, `router`, `laptop(inner)`, `phone(inner)`, `monitor`,
  `device`, `terminal(id, linhas)` (digitável: linhas `${id}_l${k}`), `browser(id, url)`, `dashboard`, `certificate`,
  `idcard`, `doc(id, título)`, `repo`, `chip`, `prcard`, `sticky`, `checklist(id, itens)`, `calendar`, `coin`, `gear`,
  `rocket`, `bomb`, `gate`, `cluster`, `apibox`, `backup`, `container`, `envelope`, `magnifier`, `cam360`, `gamepad`,
  `appicon`, `qcard(linhas)`.
- **Rótulos e marcas:** `label(x, y, txt, {size, fill})` (fonte de título do tema), `mono(...)`, `plate(txt, size)`,
  `tag(txt)`, `stamp(txt)`, `balloon(txt)`, `typed(id, x, y, txt)`, `arrow(id, d)` (desenhável), `star`, `ring`,
  `xmark`, `check`, `globe`.
- **Cores:** `C.PAL` (papéis do tema + tons derivados de céu, prédios, chão), `C.mix(a, b, t)`, `C.OL` (contorno),
  `C.FT.title` / `C.FT.mono` (famílias do tema). Nada de cor fixa no código da cena: o mesmo job troca de tema.
- Determinismo: nada de `Math.random`; use `C.hash(i, k)` com seed fixa.

## Movimento `m` (sempre em tempo absoluto do vídeo)

`kb` (Ken Burns), `pop`, `drop`, `slide`, `stamp`, `shake`, `out`, `fade`, `move`, `talk`, `blink`, `point`, `hop`,
`type`, `draw`, `drawTo`, `flyTo`, `bounceOff`, `swap`, `burst`, `along`, `whip`, mais `hide`, `show`, `off` e `$`
(querySelector por id). Assinaturas e opções no topo de `M` em `animation/cartoon/cartoon.js`.

## Armadilhas

- `pop` (escala a partir de 0) e um giro no mesmo elemento deslocam o objeto: aninhe dois grupos (fora o pop, dentro o
  giro). `hop` grava `y` absoluto e quebra quem anda por `along`: para "clicar", anime a escala.
- Ator criado e nunca animado fica visível parado desde o quadro 1. Crie só o que usa; esconda com `m.hide` partes que
  nascem visíveis.
- Visibilidade com `tl.set`; `opacity` só no "from" de um `fromTo` some depois da passada de timeline do HyperFrames.
- Objeto que nasce depois do início do plano deixa o quadro vazio: o snapshot no início de cada plano mostra.
- Personagem com camisa da cor do fundo desaparece: use `P.strong`, `P.highlight` ou `P.text`.
- Símbolos de texto (`→`, `✓`) podem não existir na fonte do tema: desenhe (`C.arrow`, `C.check`).
- B-roll dentro de um aparelho: o kit põe o vídeo atrás das cenas (`broll=[dict(id, src, t, d, off, box=[x,y,w,h], fit,
  radius, push)]`); a cena desenha a moldura com fundo transparente no `box` e não usa `m.kb` (o furo não acompanharia o
  zoom).
