# Estilo `cartoon-explicativo`

**Apelidos:** "cartoon", "desenho", "explicativo com desenho".

**Em uma frase:** vídeo vertical 9:16 em que uma faixa fixa no topo carrega a tese do vídeo entre aspas, e o corpo
alterna entre **tela dividida** (cena desenhada em cima, quem fala embaixo), **cartoon em tela cheia** e, poucas vezes,
**só a câmera**. A legenda tem 1 ou 2 palavras em caixa alta. Um título grande, montado palavra por palavra, repete as
palavras-chave que a pessoa fala, com cor que diz o sentido. Cada número ou mecanismo vira um objeto animado.

O kit deste estilo está aqui mesmo: `kit.py` (comandos), `template.html` (composição HyperFrames), `cartoon.js` (arte
`C` e movimento `M`), `checklist.py` (checklist antes do 4K) e `modelo/` (o que o `common.new_job --product cartoon` copia
para o job). Cores e fontes vêm do tema (`animation/themes/<name>.json`): o mesmo job sai neutro ou com a marca do canal.

## De onde veio

Copiado de um Reels de economia em português (98 s, 720x1280) analisado com `python -m animation.styles.ref_analyze`.
Leitura da referência, que guia o que reproduzir:

1. **Não é vídeo gerado por IA.** Os elementos se movem como camadas rígidas, o texto das placas fica perfeito durante
   o movimento, as curvas são de keyframe (pop com overshoot, queda com quique) e o placar conta dígito a dígito.
2. **Ilustração vetorial chapada com elenco fixo**: os mesmos personagens voltam em cenas diferentes, com placas em
   português correto. Cada personagem e objeto é uma camada.
3. **Animação 2,5D por keyframes**: zoom lento constante na cena (Ken Burns), pops, quedas com quique, notas empilhando,
   placar contando, carimbo, troca de expressão, fumaça, um zoom rápido para dentro de uma placa no clímax; grão e
   vinheta por cima.
4. **Legenda de auto-caption**: 1 ou 2 palavras, caixa alta, branca com contorno, sem caixa de fundo.

Aqui tudo isso é HyperFrames 0.8.40 + GSAP, com as cenas em **SVG desenhado em código** (biblioteca `C`).

## Layout (composição 1080x1920; entrega 2160x3840)

| Zona | y (px) | Conteúdo |
|---|---|---|
| Faixa do título | 0–428 | cor `band` do tema; a tese em 2 linhas centradas, linha 1 em `text`, linha 2 em `soft` |
| **split**: cena | 428–1170 | ilustração 1080x742 |
| **split**: câmera | 1170–1920 | quem fala, enquadrado pela caixa da cabeça (`face.json`) |
| **cartoon** / **cam** | 428–1920 | ilustração ou câmera em tela cheia |

- **Legenda:** no split fica centrada **na emenda** (y≈1170), metade sobre a cena e metade sobre a câmera; nos modos
  cheios em y≈1400. No enquadramento "close" (pessoa colada na lente) a legenda do split sobe para cima da emenda.
- **Título animado:** no split no terço de cima da cena; no cartoon cheio um pouco mais baixo. Sempre centrado.
- **Margem segura:** todo texto e todo ator dentro de x 70–930, y 240–1440 (a coluna da direita é dos botões das
  plataformas). Nada sobre o rosto. A guarda do `template.html` mede legenda, títulos, texto desenhado e cada ator `C.at`
  e escreve `LAYOUT …` no console; o `check` bloqueia o render.
- Distribuição típica: split ≈ 40–55 %, cartoon cheio ≈ 35–55 %, cam ≈ 5–12 % (dois ou três trechos de 3–5 s).

## Tipografia e cores (papéis do tema)

- **Faixa:** fonte `title` do tema, linha 1 em `text` e linha 2 em `soft`, entre aspas curvas.
- **Legenda:** fonte `title`, `text` com contorno na cor `bg`; palavras-chave (`key=`) em `soft`.
- **Título animado:** fonte `title` grande (medida com PIL na fonte do tema), contorno grosso em `bg` e sombra.
  Cor por sentido, por palavra: `""` texto, `"l"` suave, `"p"` destaque, `"g"` positivo, `"a"` alerta, `"m"` mono.
- **Ilustração:** `C.PAL` mistura os papéis do tema (`bg`, `band`, `panel`, `highlight`, `strong`, `soft`, `text`,
  `muted`, `positive`, `warning`) com tons derivados (céu, prédios, chão, rua). Nomes antigos (`navy`, `purple`, `lav`,
  `white`, `green`, `red`…) continuam valendo como apelidos. Contorno = `bg`.
- Confira os glifos da fonte do tema antes de usar símbolos: há fontes de título sem `→` ou `✓`; desenhe o símbolo em
  SVG (`C.check()`, `C.arrow()`).

## Legenda

1–2 palavras por vez (quebra em ≤ 14 caracteres), troca no início de cada palavra (tempo do WhisperX do corte
verificado), caixa alta, no máximo um pop curto. `fix={índice: "COMO APARECE"}` corrige sigla ou nome que o WhisperX
escreveu errado (só na legenda; o corte não muda). A legenda continua mesmo quando o título diz a mesma palavra.

## Títulos animados (`HEADS`)

- Usam as **palavras exatas que a pessoa fala**, de 1 a 3 por linha, no máximo 2 linhas.
- Entram **palavra por palavra** no instante em que a palavra é dita (−0,05 s): escala 0,35 → 1 com `back.out(2.2)`.
- A palavra que pesa vai na linha 2 e na cor do sentido.
- Saem com fade curto **antes** do corte de cena (`out="cut"`), ou no fim do beat.
- Nunca sobre um aparelho que ocupa o painel: o título fica acima dele, ou o plano não tem título.

## Cenas (`SCN.<name>` em `scenes.js`)

- Vetor chapado, contorno escuro arredondado, 1 tom de sombra, céu com estrelas/lua ou nuvens, prédios com grade de
  janelas, chão de asfalto. Elenco fixo do começo ao fim (mesmo personagem, mesma roupa).
- **Metáfora no quadro 1:** o gancho abre já com a imagem da tese.
- **Cada número é um objeto** (placar contando, cofre enchendo, pizza crescendo); o valor é o que a pessoa diz.
- Cenário reaproveitado com troca de clima (`dark` no plano escurece a vinheta) conta a virada da história.
- Gravação real (celular, tela, slides) entra como b-roll **dentro de um aparelho desenhado** na cena, nunca como câmera
  encolhida sobre fundo desfocado.

## Gramática de movimento (`M`, determinística)

| Efeito | Receita |
|---|---|
| Ken Burns (sempre) | `m.kb(g, t0, t1, {s0: 1.0, s1: 1.04–1.08, ox, oy})`: cena nunca parada; conte o zoom na margem |
| Pop | `m.pop(id, t)`: 0 → 1,15 → 1, `back.out(2.2)`, na palavra que nomeia a coisa |
| Queda | `m.drop(id, t, {h})`: cai do céu com `bounce.out` |
| Carimbo | `m.stamp(id, t, {shake})`: grande e torto → assenta, a cena treme |
| Fala e piscada | `m.talk(ch, t0, t1)`, `m.blink(ch, t0, t1)` |
| Gesto | `m.point(ch, t)` |
| Digitar | `m.type(\`${id}_l${k}\`, t, cps)` nas linhas de `C.terminal`; `keys(t0, t1, n)` no Python dá o som |
| Desenhar | `m.draw(id, t)` / `m.drawTo(id, t, d, f)` (DrawSVG) |
| Trajetória | `m.flyTo`, `m.bounceOff`, `m.along(id, t, d, pts)` |
| Troca | `m.swap(a, b, t)` (cadeado aberto → fechado), `m.burst(id, t)` |
| Zoom rápido | `m.whip(g, t, {ox, oy})`: uma vez, no clímax |
| Saída | `m.out(id, t)` dentro da margem (nunca andar para fora do quadro) |

Antes de desenhar à mão, veja o registry do HyperFrames (`npx hyperframes@0.8.40 add <name>`): `count-up`,
`number-pop-in`, `grain-overlay`, `vignette`, `zoom-through-transition`, `split-flap-board`.

## Ritmo

- Corte de cena a cada 2–7 s (mediana ≈ 4 s). No split a cena de cima troca enquanto a câmera continua.
- Algo novo na tela a cada 0,8–1,5 s; nunca mais de ~2,8 s parado (o `check` acusa acima de 3 s).
- Troca de modo em corte seco. Jump cut com câmera: `jump={"cam": 1.2, "split": 1.2}` alterna o zoom 1 ↔ 1,2.
- Corte da fala no ritmo de Reels (`gap 0.25`, `pad_in 0`, `join 0.25`): o ritmo de Stories (pausas de meio segundo)
  soa lento neste formato.

## Áudio

A voz domina. Trilha do tema (`music` em `animation/themes/<name>.json`, sua) bem baixa com ducking, e sons de
`animation.sounds` a −26…−19 dB só nos eventos (pop, whoosh, impacto, carimbo, teclas). O `check` acusa sons fora de
−30…−16 dB.

## Como produzir

Passo a passo na skill `.claude/skills/animation`. Em resumo: corte verificado (`common`) → `cartoon.py base` →
`common.verify_cut` → `face`, `wide` → beat map → `SHOTS`, `HEADS`, `SFX`, cenas → `comp`, `check`, `snaps` (repita) →
`python -m animation.cartoon.checklist <job>` → `render` → `preview` → capas (`python -m animation.covers <job>`) → `publish`.

**Só narração, sem a pessoa no quadro:** `animation/narration.py` monta `voice/narration.wav` + `voice/words.json` de uma
gravação só de áudio; no `cartoon.py`, `J = VOJob("<job>")`, todos os planos `cartoon` e o passo `voice` no lugar de
`base`/`face`/`wide`. Sem voz sintética e sem clone: num teste, a voz clonada estragou um vídeo com animação aprovada.

## Checklist antes de entregar

- [ ] Quadro 1 já tem a metáfora da tese; a faixa é a tese em 6–8 palavras ditas no vídeo, entre aspas.
- [ ] Nenhum trecho de mais de ~1,5 s sem algo novo; nenhuma cena parada (Ken Burns sempre).
- [ ] Títulos com as palavras ditas, cor por sentido, saem antes do corte.
- [ ] Todo número e afirmação na tela foi dito ou é checável.
- [ ] Legenda de 1–2 palavras, nunca sobre o rosto; tudo na margem segura (`check` limpo).
- [ ] Mesmo elenco do começo ao fim.
- [ ] 4K, −14 LUFS, bt709, `verify_cut` igual, `check` sem falha, 3 capas, POST.

## O que já aprendemos

- **Coordenadas das cenas:** split tem viewBox H 742 (títulos 120–300, legenda na emenda 712–742, chão `C.GYS` 690);
  cartoon tem H 1492 (títulos 160–360, legenda 930–1010, chão `C.GYC` 1010). Personagem no chão do cartoon fica em
  x < 260 ou > 820 para não ficar sob a legenda.
- **Coluna segura:** desenhe com centro em x ≈ 500 e até ~800 px de largura, e conte o zoom do `m.kb`: um ator em x vai
  para `ox + (x − ox)·s1`. A guarda mede o ator durante o `pop` (overshoot 1,15–1,2): deixe ~20 % de folga na
  meia-largura. Ator que sai de cena some com `m.out` dentro da margem.
- **`C.at(id, x, y, k, inner)`** escala o grupo: o x/y do GSAP nesse id anda em unidades já escaladas. Para mover em px
  absolutos use escala 1 e ponha a escala num `<g transform="scale()">` interno.
- **Pop + giro no mesmo elemento SVG** desloca o objeto (o `smoothOrigin` recalcula a origem durante a escala): aninhe
  dois grupos, o de fora faz o pop e o de dentro gira. `m.hop` grava `y` absoluto e quebra quem anda por `m.along`.
- **Ator criado e nunca animado** fica parado em (0, 0) desde o quadro 1: crie só os que usa. `C.prcard` nasce com os
  selos visíveis: esconda com `m.hide` os que não entram.
- **Cena reaproveitada duas vezes** precisa de ids diferentes (prefixo por plano): o `m.$` busca no documento inteiro.
- **Opacidade:** use `tl.set` para visibilidade; `opacity` só no "from" de um `fromTo` some depois da passada de
  timeline do HyperFrames.
- **Fontes antes da guarda:** a guarda e o registro do timeline esperam as fontes do tema carregarem; com a fonte
  reserva as medidas saem 5–15 % mais largas e o `check` acusa texto fora da margem que não existe.
- **Enquadramento close:** com a pessoa colada na lente a cabeça é maior que o painel mesmo com o vídeo na largura do
  quadro; o kit prende o queixo (cam) ou o meio do rosto (split) e sobe a legenda. Quem se inclina ou anda no quadro
  perde caixas no filtro de falsos positivos do `face_from_track`: alargue com `face_tol=dict(cy_tol=300, cx_tol=260)`.
- **Fim de pedaço:** a pessoa desvia o olhar logo depois da última palavra (lê o próximo tópico); olhe os últimos 0,5 s
  de cada pedaço e corte no fim real da fala (`end` no `cut.json`). O `check` aponta rosto perdido no fim de pedaço.
- **Não rode `check` e `snaps` ao mesmo tempo:** dois Chrome sem tela disputando a máquina deixaram o `validate` parado
  por 20 min; sozinho leva ≈ 30 s.
- **Séries:** desenhos próprios de uma série (o aparelho do episódio, um mapa) ficam num `.js` do job com namespace
  próprio, concatenado às cenas; o que for genérico sobe para o `cartoon.js`.
- **B-roll dentro do desenho:** `broll=[dict(id, src, t, d, off, box=[x, y, w, h], fit, radius, pos, push)]` põe um vídeo
  atrás das cenas; a cena abre um furo no fundo e desenha a moldura do aparelho em volta. Sem `m.kb` nesses planos (o
  furo não acompanharia o zoom): o movimento vem do `push` do b-roll.
