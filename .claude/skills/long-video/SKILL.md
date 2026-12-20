---
name: long-video
description: Vídeo horizontal 16:9 em 4K para o YouTube, montado sem editor a partir de uma gravação já cortada e verificada. Câmera com zoom alternado, gravação de tela com PIP redondo, slide com a câmera em cartão, celular na tela, cartões de capítulo, animações de apoio em cada fala (rótulos, listas, régua de passos, fluxos, números) nas cores do tema, legenda .srt e capítulos. Também palestra filmada por uma câmera fixa no fundo da sala (enquadramentos por recorte, troca de slide, quem passa na frente da câmera). Use quando pedirem "vídeo do YouTube", "vídeo longo", "monta o vídeo com a tela", "tutorial", "edita a palestra/talk", "capítulos", ou depois da skill edit-video num job com produto longo ou palestra. Para vertical use short-video; para cartoon explicativo, animacao.
---

# Vídeo longo (YouTube 16:9) e palestra

Antes: a skill `edit-video` (job criado com `--product long` ou `--product talk`, transcrição, cor, o corte
escrito e passado no `retake_scan --run`). Tudo da raiz do repo com o python do venv do WhisperX (`$PY`). Toda tarefa
de GPU (render NVENC, HyperFrames, WhisperX) por `$PY -m common.gpu_lock --name <quem> -- <comando>` quando a GPU é
dividida com outra sessão.

## Vídeo longo: `python -m long.assemble`

Dois arquivos por job, criados pelo `new_job` a partir de `long/job_templates/long/`:

- `long/cut.json`: a fala (common.cut). Cada entrada do `seq` escolhe o **layout** do trecho:
  | layout | o que aparece |
  |---|---|
  | `cam` (padrão) | câmera cheia; os cortes alternam zoom 1,0 / `ZOOM` (1,12) para esconder o jump cut; `"zoom": 1.38` = soco numa frase forte |
  | `scr` | gravação de tela em tela cheia (`view` = recorte dela) + a câmera num PIP redondo no canto com menos conteúdo (`"pip": "br"`/`"tr"`/`"bl"`/`"tl"`/`"none"`) |
  | `deck` | slide/tela à esquerda num cartão arredondado + a câmera num cartão à direita, fundo do tema, `section` = rótulo em cima |
  | `phone` | câmera cheia com o rosto à esquerda + um celular desenhado à direita mostrando a fonte `phone_source` |
  | `dphone` | slide + celular |
  Clipes que não são fala (cartão de capítulo, vinheta, b-roll com som próprio) ficam em `"clips"`, ancorados
  `"before"`/`"after"` de uma entrada, para o `verify_cut` e o `retake_scan` verem só a fala.
- `long/assembly.py`: o que só código expressa: `SOURCES` (a `screen` vem sozinha do `transcript/screen_sync.json`),
  `VIEWS`, `CARDS`, `SUPPORT`, `ANIM`, `CHAPTERS`, `CAPTIONS`, `PIECE_FIX` (ajuste de um pedaço), `MUSIC`.

```
$PY -m long.sync_screen <job> --camera raw/CAM.mov --screen raw/TELA.mov   # offset tela↔câmera pelo áudio (drift < 0,05 s)
$PY -m long.assemble <job> plan       # trechos, layouts e tempos (build/plan.txt): proponha isso ao usuário
$PY -m long.assemble <job> audit      # avisos do cut_audit por entrada
$PY -m long.assemble <job> faces      # rosto por pedaço (zoom, PIP e área livre das animações)
$PY -m long.assemble <job> base       # pedaços 4K → build/base.mov e build/_segs/cat.mov (só a fala)
$PY -m common.verify_cut <job> --cut long                # tem que bater palavra por palavra
$PY -m long.assemble <job> sheet      # um quadro por pedaço: enquadramento, PIP, cor
$PY -m long.assemble <job> script     # palavras mantidas com índice e tempo → escreva SUPPORT
$PY -m long.assemble <job> check      # valida as animações (vazou da área livre = render bloqueado)
$PY -m long.assemble <job> gfx        # cartões e animações (HyperFrames 4K, ProRes com alfa; só o que mudou)
$PY -m long.assemble <job> final      # base + animações por blocos de ~1 min + mix → final/<slug>_4k.mp4 (−14 LUFS)
$PY -m long.assemble <job> contact      # folha de contato da entrega: LEIA a imagem antes de entregar
$PY -m long.assemble <job> subs       # final/<slug>.srt e chapters.txt
$PY -m long.assemble <job> preview    # 1280x720
$PY -m long.assemble <job> otio       # opcional: cuts.json para abrir o corte num editor (long/build_otio.py)
```

Tudo é refeito só onde mudou (assinatura por pedaço, por animação e por bloco). `final/` guarda só as entregas;
blocos, voz, efeitos e mix ficam em `build/final/`.

### Animações de apoio: em toda fala

B-roll e tela não bastam: **o que é dito aparece quando é dito**. Cada trecho de fala ganha uma animação de
`long/support.py`, com cada elemento entrando na palavra que o nomeia (índices do `words.json`, os do `script`):

| função | uso |
|---|---|
| `A.tag(name, start, until, "TÍTULO", sub=, sub_at=, chips=[(texto, palavra)])` | o nome do que está na tela (ferramenta, arquivo, comando) |
| `A.bullets(name, start, until, [(texto, palavra, ícone, "on"/"off")], title=)` | itens enumerados na fala |
| `A.steps(name, start, until, [(texto, palavra)], title=)` | régua de passos numerados (faixa de baixo; ótima sobre tela e deck) |
| `A.flow(name, start, until, [(texto, palavra, ícone)])` | A → B → C, caixas ligadas por setas |
| `A.number(name, start, until, value, label=, end_word=)` | número dito, contando até ele |
| `A.pop(name, word, "COMO ASSIM?")` | impacto curto numa frase forte (combine com `"zoom": 1.38`) |
| `A.highlight(name, start, until, [(x0, y0, x1, y1, texto, on, off)])` | retângulo sobre a gravação de tela |
| `A.anim(scene, beats, cfg)` em `ANIM` + `"anim": name` na entrada | tela cheia cobrindo a entrada inteira |

Ícones: check cross server cloud shield lock person house router mail code term gear folder doc chat bulb web phone
clock warn key db chart up. Cenas próprias de um job: um `.js` na pasta do produto listado em `SCENES_JS`, registrando
`SCENES.<name>(tl, B, D, cfg)` com os ajudantes de `animation/support/lib.js` (`cfg.area` é onde cabe; chame
`guard(cfg.area, name)` e ponha a classe `g` no que deve caber).

**Área livre**: o `assemble` calcula a região livre do rosto e dentro da margem pelo layout de cada pedaço (câmera: a
coluna do lado oposto à cabeça, ~450–640 px do canvas 1920; tela: a faixa de baixo sem o PIP; deck: a faixa sob o
slide) e prende a animação ao trecho do mesmo layout (não atravessa uma troca de câmera para tela). O `check` mede cada
elemento logo antes da saída e bloqueia o que vaza; a correção é texto mais curto (≤ 14 caracteres numa coluna lateral),
menos itens ou `area=[x, y, w, h]`.

### Regras editoriais do longo

- **Toda entrega 4K** (3840x2160, h264 NVENC/VideoToolbox com bt709 no bitstream); a prévia é 1280x720.
- **Na tela só o que foi dito ou é checável**: nome de ferramenta, número dito, comando que aparece na gravação. Grafia
  certa (o Whisper erra marcas: `CAPTIONS["words"]` corrige a legenda; o texto das animações você escreve certo).
  Nada de slogan, superlativo ou dado que ninguém disse.
- **Nada no rosto**: área livre automática + `check`; PIP no canto com menos conteúdo; nenhuma informação da tela
  (hostname, token, e-mail) que não deva aparecer: recorte com `VIEWS` ou mude o pedaço com `PIECE_FIX`.
- **Jump cut sempre escondido**: zoom alternado na câmera, troca de layout ou cartão. Dois pedaços seguidos no mesmo
  zoom = "começa bugado".
- **Trocas de layout com som** (whoosh curto); cartão de capítulo com whoosh + teclado. Animações com pop por item.
  Sons do tema (`animation.sounds`), nunca alto: picos de −21 a −30 dBFS sob a voz a −14 LUFS.
- **Música**: só se o tema (ou `MUSIC`) tiver uma; abaixada sob a voz (sidechain), muda nos clipes com som próprio.
- **Verificação antes de entregar**: `verify_cut` igual palavra por palavra (o aviso "cai em voz" entre duas entradas
  contíguas no bruto, como uma troca de layout no meio da frase, não é corte: o áudio segue sem fade); `contact` lida (rosto, PIP, animação dentro,
  nada cortado); loudness −14 ± 0,5 LUFS (o `final` imprime); duração do vídeo e do mix iguais ao plano (o `final` para
  se não forem).
- **Palavra fechada cedo**: quando o `audit`/`retake_scan` acusa uma palavra esticada sobre uma pausa (ex.: um domínio
  dito em duas partes) e o `verify_cut` não a ouve inteira, feche a entrada nessa palavra com `"end"` no fim real da
  voz (`Cut.A.voiced_runs`) e continue numa entrada nova.
- **Capítulos**: o primeiro em 0:00; cada um ancorado numa entrada ou clipe do plano (`CHAPTERS`).

## Palestra (câmera fixa no fundo da sala): `python -m long.talk`

A câmera não se mexe: cada "câmera" é um recorte do 4K ampliado de volta a 4K: `wide` (sala inteira), `two` (quem fala +
a tela), `spk` (quem fala; no púlpito, à esquerda da tela, para nenhum slide sair cortado ao meio), `scr` (a tela).
`talk/cut.json` = o que fica (gap 2,2 s, `pad_in` 0,4; `"end"` segura o aplauso); `talk/talk.py` = a
geometria da sala (meça `WALL`, `BAND`, `HEAD`, `AUDIENCE_Y` num quadro) e o que o conteúdo pede (`FORCE`: pergunta
para a sala e aplauso em `wide`, demo em `scr`; `ZONES`: outro ciclo num trecho, ex. o apresentador sem `spk`).

```
$PY -m long.talk <job> frames     # faixa do palco a cada 2 s
$PY -m long.talk <job> track       # cabeça de quem fala + trocas de slide → palestra/track.json
$PY -m long.talk <job> ocl         # gente passando na frente da câmera → occl.json
$PY -m long.talk <job> passes   # quando cada passagem cobre a tela → passes.json
$PY -m long.talk <job> plan        # tomadas (build/plan.txt): troca de slide abre na tela, trechos longos se
                                        # dividem em fim de frase e alternam; corte no tempo sempre troca o enquadramento
$PY -m long.talk <job> sheet       # um quadro por tomada: LEIA as folhas (cabeça cortada, slide pela metade)
$PY -m long.talk <job> base        # tomadas 4K → build/_segs/cat.mov
$PY -m common.verify_cut <job> --cut talk
$PY -m long.talk <job> master      # voz tratada, −14 LUFS → final/<slug>_4k.mp4
$PY -m long.talk <job> preview
```

Regras: quem passa na frente da câmera (≈1 s) vira 2,5 s na tela com a tela congelada enquanto a pessoa passa; alguém
parado na frente da lente por segundos não tem conserto: corte a frase. O que só vale na sala sai (QR code, "vou mandar
o link no grupo", ajuste de microfone, "calma aí", laptop que hibernou). Depois do render: `retranscribe_window` da
entrega inteira contra o corte (≥ 95 % igual; o resto é variação do Whisper) e uma folha em volta de cada passagem.
A palestra também pode ganhar animações de apoio e cartões: monte a base dela como fonte de um `long/` (SOURCES com
`base`) ou peça ao usuário antes de criar algo além do corte.

## Exportar para um editor (opcional)

Quem quiser acabar no DaVinci Resolve (ou outro editor com OTIO): `long.assemble <job> otio` escreve `build/cuts.json`
e imprime o comando do `long/build_otio.py` (câmera na V1, tela/PIP na V2). Depois de trimar e exportar o OTIO,
`long/timeline_words.py` devolve os tempos para a legenda (`long/words_to_srt.py`) e os capítulos
(`long/chapters.py`). Detalhes e armadilhas do Resolve: `references/otio-resolve.md`.
