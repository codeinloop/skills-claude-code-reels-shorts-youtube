# Skills do Claude Code para Reels, Shorts e YouTube

[English](README.md) · **Português (Brasil)**

Um workflow de edição de vídeo conduzido pelo **Claude Code**: skills de projeto e ferramentas em Python que transformam
um clipe bruto da câmera em **Reels do Instagram, TikTok, YouTube Shorts, Stories do Instagram e vídeos longos do
YouTube**, entregues em 4K. Você entrega o bruto e conversa; o Claude transcreve com o WhisperX, escreve o corte,
confere palavra por palavra, monta a camada visual no HyperFrames (HTML + GSAP) e renderiza com o ffmpeg. Sem editor
de vídeo no meio.

O que sai de uma gravação:

| Produto | Formato | O que tem |
|---|---|---|
| **Stories** | 9:16, partes de até 59,5 s | só a fala: erros e retakes cortados, cor boa, nada por cima |
| **Reels / TikTok / Shorts** | 9:16 | corte dinâmico, legenda palavra a palavra, zoom nos cortes, cartões e painéis, sons e trilha com ducking |
| **Cartoon explicativo** | 9:16 | faixa com a tese, planos split / desenho / câmera, cenas em SVG animadas, títulos com as palavras ditas |
| **Só narração** | 9:16 | vídeo todo em animação sobre uma narração gravada (sem voz sintética) |
| **Vídeo longo (YouTube)** | 16:9 | câmera com zoom alternado, tela com PIP redondo, slide + câmera, cartões de capítulo, animações de apoio em cada fala, `.srt` e capítulos |
| **Palestra** | 16:9 | uma câmera fixa no fundo da sala vira vários enquadramentos; troca de slide e quem passa na frente da câmera tratados |
| **Capas** | 9:16 | três capas por vídeo (chamativa, SEO, neutra) a partir de um quadro do próprio vídeo, ou de uma cena quando não há rosto |

O que faz isso funcionar não é um prompt, é a verificação: o corte é escrito como faixas de palavras, cada borda é
encaixada no silêncio real do áudio, as janelas suspeitas são retranscritas para achar recomeços que o WhisperX engole,
e a base montada é transcrita de novo e comparada palavra por palavra com o que devia ter ficado. Só então vem o
render.

Feito e testado no **Windows 11 com GPU NVIDIA** (Git Bash, NVENC, WhisperX em CUDA). O `common/vetools.py` também
trata **macOS** (VideoToolbox, WhisperX em CPU) e **Linux**; tudo que muda de máquina fica em `common/vetools.py` e
`common/_env.sh`.

## Instalação

**Use o prompt**: siga o [`INSTALL_PROMPT.md`](INSTALL_PROMPT.md). Você clona o repo, abre o Claude Code na pasta e
cola o prompt. O Claude diagnostica a máquina, instala o que falta (pedindo confirmação), cria os venvs, roda um teste
de ponta a ponta com um clipe seu e registra os fatos da máquina em `CLAUDE.local.md`. O prompt está em inglês, mas o
Claude responde na língua em que você falar com ele.

Para conferir o ambiente a qualquer momento (qualquer python 3 serve):

```
python -m common.doctor          # completo (inclui npx hyperframes@0.8.40 doctor)
python -m common.doctor --quick  # sem as checagens do npx
```

<details>
<summary>Instalação manual (resumo do que o prompt faz)</summary>

| Componente | Windows | macOS | Para quê |
|---|---|---|---|
| Git + Git Bash | Git for Windows | (sistema) | repo e scripts `.sh` |
| ffmpeg/ffprobe | `winget install Gyan.FFmpeg` ou `choco install ffmpeg` | `brew install ffmpeg` | tudo |
| Node 22+ | `winget install OpenJS.NodeJS.LTS` | `brew install node` | HyperFrames (`npx`) e GSAP |
| Chrome | instalado | instalado | render do HyperFrames, capas |
| uv | `winget install astral-sh.uv` | `brew install uv` | venvs Python 3.11 |
| Venv WhisperX | lock CUDA (abaixo) | `whisperx==3.8.6 torch==2.8.0 torchaudio==2.8.0` (CPU) | transcrição e verificações |
| OpenCV no mesmo venv | `requirements/extras.txt` | idem | rosto, pele, palestra |
| Venv OCIO | `requirements/ocio.txt` | idem | LUT de Apple Log (opcional) |

```
uv venv --python 3.11 ~/.cache/video-editor/whisperx-venv
# GPU NVIDIA (Windows/Linux): exatamente o conjunto verificado, sem resolver dependências
uv pip install --python ~/.cache/video-editor/whisperx-venv/Scripts/python.exe --no-deps \
  -r requirements/whisperx-cuda-lock.txt \
  --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
uv pip install --python ~/.cache/video-editor/whisperx-venv/Scripts/python.exe --no-deps -r requirements/extras.txt

uv venv --python 3.11 ~/.cache/video-editor/ocio-venv
uv pip install --python ~/.cache/video-editor/ocio-venv/Scripts/python.exe -r requirements/ocio.txt
~/.cache/video-editor/ocio-venv/Scripts/python.exe -m common.make_applelog2_lut luts/applelog2_to_709_aces2.cube

npx --yes hyperframes@0.8.40 doctor
git config core.filemode false   # Windows
```
(No Mac/Linux o python do venv é `bin/python`.)
</details>

## Modo de usar

O jeito normal é conversar com o Claude Code dentro desta pasta. As skills em `.claude/skills/` carregam o passo a
passo e as regras; você não precisa decorar comandos. Exemplos de pedido:

- *"Novo job: `D:\gravacoes\A001_C017.mov`, assunto: como hospedar um site barato. Quero Stories e um Reels."*
- *"No Reels, abre com a pergunta da caixinha e põe um painel quando eu listar os três sites."*
- *"Faz esse corte no estilo cartoon explicativo, com o tema codeinloop."*
- *"Vídeo do YouTube desse job: a gravação de tela está em `D:\obs\2026-11-02.mkv`. Tela com PIP nas demonstrações e
  uma animação em cada explicação."*
- *"Edita a palestra: câmera fixa no fundo, quero cortar as perguntas do fim."*
- *"Faz as três capas e o texto de postagem."*

O que esperar em cada job:

1. **Entrada** (skill `edit-video`): o bruto vai para `projects/<job>/raw/` (cópia ou link; o original nunca é
   movido), com a leitura do arquivo: rotação, atraso do áudio, ISO e balanço de branco quando a câmera grava.
2. **Transcrição** com tempo por palavra e o texto com índices para escrever o corte.
3. **Cor** (câmera em Log): três LUTs candidatas lado a lado e a pele medida em números; você escolhe. A câmera
   graduada é gravada uma vez e todo produto corta dela.
4. **Corte** em `<product>/cut.json`: o que fica, o que sai, a última tomada boa de cada ideia. O Claude propõe; você
   aprova.
5. **Verificação**: bordas no silêncio, janelas suspeitas retranscritas, base montada comparada palavra por palavra.
6. **Camada visual** (Reels, cartoon, longo) com guarda de layout: nada sobre o rosto, nada fora da margem segura; o
   render é bloqueado se algo vazar.
7. **Prévia** pequena para conferir no celular, depois a **entrega 4K** a −14 LUFS.

<details>
<summary>Os mesmos passos à mão</summary>

```
PY=~/.cache/video-editor/whisperx-venv/Scripts/python.exe     # bin/python no Mac/Linux

# entrada e transcrição (comum)
$PY -m common.new_job meu-job /caminho/CLIPE.mov --product stories --product reels --transcribe
#   escreva o "seq" de projects/meu-job/<product>/cut.json a partir de transcript/transcript_with_times.txt
$PY -m common.cut meu-job --cut stories plan         # pedaços, partes e tempos
$PY -m common.cut meu-job --cut stories bake         # câmera graduada uma vez (com "lut" no cut.json)
$PY -m common.gpu_lock --name eu -- $PY -m common.retake_scan meu-job --cut stories --run

# Stories
$PY -m short.stories meu-job base
$PY -m common.gpu_lock --name eu -- $PY -m common.verify_cut meu-job --cut stories
$PY -m short.stories meu-job preview

# Reels (eventos em projects/meu-job/reels/effects.py)
$PY -m short.reels meu-job base
$PY -m common.verify_cut meu-job --cut reels
$PY -m short.reels meu-job face
$PY -m short.reels meu-job comp
$PY -m short.reels meu-job check                     # guarda de layout: rosto livre, tudo na margem
$PY -m common.gpu_lock --name eu -- $PY -m short.reels meu-job render
$PY -m short.reels meu-job preview

# cartoon explicativo (projects/meu-job/cartoon/cartoon.py e scenes.js, criados pelo new_job --product cartoon)
$PY projects/meu-job/cartoon/cartoon.py base | face | wide | comp | check | snaps | render | preview
$PY -m animation.cartoon.checklist meu-job           # checklist antes do render 4K
$PY -m animation.covers meu-job

# vídeo longo (projects/meu-job/long/assembly.py)
$PY -m long.sync_screen meu-job --camera raw/CAM.mov --screen raw/TELA.mkv
$PY -m long.assemble meu-job plan | faces | base | sheet | script | check | gfx | final | contact | subs | preview

# palestra (projects/meu-job/talk/talk.py)
$PY -m long.talk meu-job frames | track | ocl | passes | plan | sheet | base | master | preview
```
Cada módulo explica o próprio uso na docstring do topo. O passo a passo completo está nas skills.
</details>

## Estrutura

```
common/                       o que todo produto usa
  vetools.py, _env.sh          tudo que muda de máquina (ffmpeg, encoder, venvs, bash, escape de caminhos)
  new_job.py                   job novo: pastas, bruto, leitura do arquivo, corte de cada produto, transcrição
  transcribe.py, whisper.py    WhisperX (arquivo inteiro e em processo)
  cut.py                       o modelo de corte: cut.json -> pedaços -> base emendada, partes, bake, folhas
  cut_audit.py                 bordas encaixadas no áudio real
  retake_scan.py, retranscribe_window.py, stumble_scan.py, suggest_retakes.py   recomeços que o WhisperX esconde
  verify_cut.py, window_verify.py   a base e a entrega comparadas palavra por palavra
  bake_grade.sh, color_stills.sh, make_applelog2_lut.py, skin_measure.py          cor
  face_track.py, face_track_wide.py   caixa da cabeça por quadro
  gpu_lock.py                  fila da GPU entre sessões
  doctor.py                    diagnóstico da máquina
short/                        vertical 9:16
  stories.py                   só corte, partes <= 59,5 s
  reels.py, reels_template.html   cartões, legenda, zoom, sons, guarda de layout
  job_templates/               cut.json e effects.py de partida
long/                         horizontal 16:9
  assemble.py, support.py      vídeo do YouTube por layouts, com animações de apoio
  talk/                        palestra: câmera fixa no fundo da sala
  sync_screen.py, make_screen_sync.py, screen_activity.py   gravação de tela sincronizada com a câmera pelo áudio
  build_otio.py, otio_check.py, timeline_words.py, words_to_srt.py, chapters.py, ...   caminho opcional por editor (OTIO)
  job_templates/               longo e palestra
animation/                    camada visual
  theme.py, themes/            tema trocável (cores, fontes, marca); fontes livres em themes/_fonts
  hf.py                        HyperFrames 0.8.40: preparar, check, snapshot, render 4K, master, prévia
  sounds.py                    efeitos sonoros por nome
  cartoon/                     kit cartoon-explicativo, modelo de job e checklist
  support/                     animações de apoio do vídeo longo
  covers.py, narration.py      capas; vídeo só de narração
  styles/                      catálogo de estilos e análise de um vídeo de referência
.claude/skills/               skills do projeto (carregam ao abrir o Claude Code aqui)
  edit-video/                  entrada: job, transcrição, cor, corte, verificação, armadilhas
  short-video/, long-video/, animation/   uma por área
  hyperframes*/, media-use/, talking-head-recut/   skills do HyperFrames 0.8.40 e biblioteca de sons
requirements/                 lock do venv WhisperX (CUDA), extras (OpenCV), OCIO
projects/<job>/               um job por vídeo (fora do git, menos as decisões que você quiser versionar)
luts/                         LUTs geradas (fora do git)
CLAUDE.md                     instruções do projeto para o Claude
CLAUDE.local.md               fatos desta máquina (fora do git; modelo em CLAUDE.local.md.example)
INSTALL_PROMPT.md             prompt de instalação
```

## Temas

Nenhum template tem cor ou fonte escrita no código: tudo vem de `animation/themes/<name>.json` (cores, fontes, nome do
canal, @, trilha, sons de marca). Dois vêm no repo: `neutral` (padrão) e `codeinloop` (exemplo de tema de canal). Para
o seu, copie um deles, troque as cores e as fontes e use `--theme <nome>`, `VE_THEME=<nome>` ou `"theme"` no
`job.json`. Fontes livres ficam em `animation/themes/_fonts/`; uma fonte comercial sua entra como `*.local.ttf`, fora
do git.

## Idioma

Código, pastas, arquivos, chaves e comandos estão em inglês. As skills, os comentários do código e as mensagens que as
ferramentas imprimem estão em português, e a transcrição sai em `pt` por padrão (`python -m common.transcribe <job>
--language en` muda).

## Validação deste repositório

- [ ] O `INSTALL_PROMPT.md` roda do começo ao fim numa máquina limpa e `python -m common.doctor` termina com "Tudo pronto."
- [ ] O teste de ponta a ponta da fase 6 gera Stories e Reels, e o `verify_cut` bate palavra por palavra.
- [ ] O `check` do Reels diz "layout ok" e os quadros do rascunho não têm nada sobre o rosto.
- [ ] Ao abrir o Claude Code na pasta, `/skills` lista `edit-video`, `short-video`, `long-video`, `animation` e as
      `hyperframes*`.
- [ ] Nada pessoal: sem nomes, caminhos de outra máquina ou mídia no histórico (`git log --stat`).

## Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| Encode NVENC ou render parado sem progresso | WhisperX usando a GPU ao mesmo tempo | uma tarefa por vez: `python -m common.gpu_lock -- ...` |
| Palavra cortada ou frase repetida | tempo do WhisperX dentro da palavra, ou recomeço engolido | `retake_scan --run`, `start`/`end`/`word_fix` no `cut.json`, `verify_cut` de novo |
| Cortes caem cedo em todo o vídeo | o áudio do bruto começa depois do vídeo | `new_job --transcribe` corrige; confira o atraso que ele mostra |
| Recorte errado num clipe em pé | `rotation=-90` ignorada | em pé o quadro inteiro já é 9:16: sem recorte |
| `LAYOUT ...` e render bloqueado | cartão sobre o rosto ou fora da margem | ajuste o evento ou a cena; não desligue a guarda |
| Render 4K recusa começar por falta de disco | captura em disco guarda RGBA cru | `HF_CAPTURE_PARALLEL_STREAM=true` (o `animation/hf.py` já põe) e `VE_TMP` num disco com espaço |
| Render morto por falta de RAM | muitos navegadores capturando | `VE_HF_WORKERS=3` |
| Cores lavadas no player depois do bake | tags bt709 fora do bitstream | não remova os `-bsf:v *_metadata` dos scripts |
| `exit 127` ao chamar um `.sh` a partir do Python no Windows | `bash` resolveu para o WSL | use `vetools.bash()` (Git Bash por caminho) |
| Skill cita comando que o CLI não tem | skills do `main` instaladas por cima | restaure `.claude/skills` do git; nunca `skills update` |

Mais em `.claude/skills/edit-video/references/pitfalls.md`.

## Créditos e licenças

Código deste repositório: licença MIT, ver [`LICENSE`](LICENSE). Componentes de terceiros (skills do HyperFrames,
talking-head-recut, efeitos sonoros, fontes) mantêm suas licenças, e o GSAP é baixado do npm na sua máquina: ver
[`THIRD_PARTY.md`](THIRD_PARTY.md).
