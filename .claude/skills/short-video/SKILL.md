---
name: short-video
description: Vídeo vertical 9:16 em 4K a partir de uma gravação já cortada e verificada. Stories do Instagram (só a fala, sem efeito, em partes de até 59 s) e Reels/TikTok/Shorts com legenda palavra a palavra, zoom a cada corte e cartões animados nas cores do tema, sem nada no rosto e tudo dentro da margem segura das plataformas. Use quando pedirem "stories", "reels", "tiktok", "short", "corte vertical", "resposta da caixinha", "legenda animada", ou depois da skill edit-video num job com produto stories ou reels. Para cartoon explicativo use a skill animation; para vídeo horizontal, long-video.
---

# Vídeo curto (Stories e Reels)

Antes: a skill `edit-video` (job criado, transcrição, cor, `<product>/cut.json` escrito e passado no
`retake_scan --run`). Tudo da raiz do repo com o python do venv do WhisperX (`$PY`).

## Stories: só cortes

Erros e repetições fora, cor boa, 4K. Sem cartão, legenda, zoom, efeito sonoro ou música. O `stories/cut.json` do
modelo já vem no ritmo de Stories (pausas até 0,5 s) e com `max_len` 59,5: acima disso a entrega sai em partes
(`<slug>_stories_partN_4k.mp4`), cortadas no fim de frase mais perto do meio. `split_after: [i]` força o ponto.

```
$PY -m common.cut <job> --cut stories parts        # onde as partes caem (confira o texto de cada uma)
$PY -m short.stories <job> base                         # pedaços 4K, voz tratada, -14 LUFS por parte
$PY -m common.verify_cut <job> --cut stories           # tem que bater palavra por palavra
$PY -m short.stories <job> snaps                        # folha de quadros: rosto, enquadramento, cor
$PY -m short.stories <job> preview                       # 540x960 ao lado de cada entrega
$PY -m short.stories <job> publish <pasta>             # copia entrega(s) + prévia(s), apaga variantes velhas
```

## Reels / TikTok / Shorts

O corte é `reels/cut.json` (ritmo de Reels: `gap` 0,25, `pad_in` 0, `join` 0,25; muletas e repetições fora; se a
respiração ou a sala escondem as pausas, `sil_db` -50). Pode ser o mesmo `seq` do Stories, tocado como um arquivo só.
O que aparece na tela fica em `reels/effects.py` (o modelo lista todos os tipos de evento e os campos de cada um):

- `eventos(J)` devolve a lista de eventos. Cada um entra na palavra que diz aquilo: `J.at(i)` (início da palavra i na
  base), `J.wend(i)`, `J.start("id")` / `J.end("id")` (trecho do seq). `$PY -m short.reels <job> script` lista as
  palavras mantidas com índice e tempo.
- `FIX` corrige a grafia de uma palavra na legenda (nomes que o WhisperX erra), `KEY` destaca palavras,
  `QUESTION` é o texto da caixinha que `J.ask(first, last)` digita enquanto quem fala lê.
- Uma ideia por evento, com o texto que é dito. Nada inventado na tela (ver regras na skill edit-video).

```
$PY -m short.reels <job> plan           # pedaços e eventos
$PY -m short.reels <job> base            # pedaços 4K + voz + trilha do tema (se houver) → build/comp/assets/base.mp4
$PY -m common.verify_cut <job> --cut reels
$PY -m short.reels <job> face            # rastreia a cabeça na base → reels/face.json + reels/face_sheet.jpg (confira)
$PY -m short.reels <job> comp            # monta a composição HyperFrames no tema do job
$PY -m short.reels <job> check           # valida; erro de layout bloqueia
$PY -m short.reels <job> snapshot 3.2,10.5,22    # quadros da composição sem renderizar (reels/snapshot/)
$PY -m short.reels <job> render --draft  # 1080x1920 para conferir o ritmo
$PY -m short.reels <job> render          # 4K 2160x3840 + master (bt709 no bitstream, -14 LUFS)
$PY -m short.reels <job> preview | publish <pasta>
```

### Layout: nada no rosto, tudo dentro da margem

Os eventos não têm `y`. O template ancora cada cartão na faixa abaixo do queixo, acima da legenda (y 1350), dentro da
coluna segura x 70–930 / y 240–1440 da composição 1080x1920 (a mais restrita entre Reels e TikTok: barra de cima,
legenda e @ embaixo, botões à direita). Se o cartão não cabe, a câmera sobe o necessário (até `DMAX` px, padrão 330)
com a cor de fundo por baixo. `FILL = True` põe a própria câmera desfocada nessa faixa. Enquadramento mais baixo (queixo
abaixo da linha da legenda mesmo sem cartão): o `comp` mantém a câmera erguida o vídeo inteiro e pede `DMAX` maior se
precisar. `lift=px` empilha dois cartões mostrados juntos. O `check` (e o `render`, que o roda antes) bloqueia
qualquer cartão no rosto, fora da margem ou encolhido demais, e lista quanto a câmera sobe em cada grupo.

Demonstração de app ou tela gravada: use `J.full(...)` (tela cheia em painéis), não um cartão pequeno sob o queixo.

### Zoom e ritmo

- O zoom alterna 1,0 / 1,1 a cada corte de verdade (pedaços contínuos no bruto são um plano só), com um avanço lento
  dentro do plano. `punch` (soft/shake) na palavra forte; `focus` no primeiro quadro. Zoom fraco (1,0–1,15) parece
  "sem zoom": planos fechados 1,2–1,3 contra abertos 1,0 quando precisar marcar.
- Um evento visual a cada poucos segundos segura a atenção; mais de um cartão ao mesmo tempo só com `lift`.

### Tema

Cores, fontes, marca e @ vêm de `animation/themes/<theme>.json` (`theme` no `reels/cut.json`, senão o do `job.json`,
senão `VE_THEME`, senão `neutral`). O lower third (`k="lower"`) mostra a marca e o @ do tema, ou `name`/`handle` do
evento. Trilha de fundo: `"music"` no tema (arquivo seu, com licença), com ducking sob a voz.

## 4K com HyperFrames

Composição 1080x1920 CSS renderizada em `portrait-4k`. `animation/hf.py` cuida do resto: captura em stream
(`HF_CAPTURE_PARALLEL_STREAM`, sem isso um Reels de 2 min pediria ~116 GB de quadros), temporários em `VE_TMP`,
`--gpu` quando há encoder de hardware, `VE_HF_WORKERS=3` se o sistema matar o render por memória. Não renderize com
WhisperX rodando na mesma GPU.

Problemas já vistos: `.claude/skills/edit-video/references/pitfalls.md`.
