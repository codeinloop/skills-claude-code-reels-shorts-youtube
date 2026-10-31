# video-editor-workflow

Workflow de edição de vídeo conduzido pelo **Claude Code**: você entrega o clipe bruto e conversa; o Claude
transcreve, propõe o corte, monta a timeline e gera os gráficos. Dois produtos:

- **Vídeo longo (YouTube)**: transcrição WhisperX → plano de corte → **timeline OTIO trimável** para o seu editor
  de vídeo (câmera na V1, tela/PIP na V2) → overlays HyperFrames com alfa em V3+ → legenda `.srt` e capítulos. O corte
  nunca é achatado num MP4: os ajustes finos você faz no editor.
- **Short vertical 9:16 (Reels / TikTok / Shorts)**: as falas escolhidas emendadas palavra a palavra, cortes encaixados
  no áudio real, legenda animada, zooms nos jump cuts, cartões, efeitos sonoros e trilha com ducking. Renderizado pelo
  HyperFrames, sem editor.

Funciona em **Windows** (Git Bash, NVENC + CUDA com GPU NVIDIA), **macOS** (VideoToolbox, WhisperX em CPU) e Linux.
Tudo que muda entre máquinas fica em `scripts/vetools.py` / `scripts/_env.sh`; o resto é igual.

## Instalação

**Use o prompt**: siga [`INSTALL_PROMPT.md`](INSTALL_PROMPT.md). Você clona o repo, abre o Claude Code na pasta, cola o
prompt, e o Claude diagnostica a máquina, instala o que falta (pedindo confirmação), cria os venvs, roda um teste de
ponta a ponta com um clipe seu e registra os fatos da máquina em `CLAUDE.local.md`.

Para conferir o ambiente a qualquer momento:

```
python scripts/doctor.py          # completo (inclui npx hyperframes@0.8.40 doctor)
python scripts/doctor.py --quick  # sem as checagens do npx
```

<details>
<summary>Instalação manual (resumo do que o prompt faz)</summary>

| Componente | Windows | macOS | Para quê |
|---|---|---|---|
| Git + Git Bash | Git for Windows | (sistema) | repo e scripts `.sh` |
| ffmpeg/ffprobe | `winget install Gyan.FFmpeg` ou `choco install ffmpeg` | `brew install ffmpeg` | tudo |
| Node 22+ | `winget install OpenJS.NodeJS.LTS` | `brew install node` | HyperFrames (`npx`) |
| uv | `winget install astral-sh.uv` | `brew install uv` | venvs Python 3.11 |
| Venv WhisperX | lock CUDA (abaixo) | `whisperx==3.8.6 torch==2.8.0 torchaudio==2.8.0` (CPU) | transcrição |
| Venv OCIO | `requirements/ocio.txt` | idem | LUT Apple Log (opcional) |

```
uv venv --python 3.11 ~/.cache/video-editor/whisperx-venv
# GPU NVIDIA (Windows/Linux): exatamente o conjunto verificado, sem resolver dependências
uv pip install --python ~/.cache/video-editor/whisperx-venv/Scripts/python.exe --no-deps \
  -r requirements/whisperx-cuda-lock.txt \
  --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match

uv venv --python 3.11 ~/.cache/video-editor/ocio-venv
uv pip install --python ~/.cache/video-editor/ocio-venv/Scripts/python.exe -r requirements/ocio.txt
~/.cache/video-editor/ocio-venv/Scripts/python.exe scripts/make_applelog2_lut.py luts/applelog2_to_709_aces2.cube

npx --yes hyperframes@0.8.40 doctor
git config core.filemode false   # Windows
```
(No Mac/Linux o python do venv é `bin/python`.)
</details>

## Modo de usar

O jeito normal é conversar com o Claude Code dentro desta pasta. A skill `editing-video-job` (em `.claude/skills/`)
carrega o runbook e as regras; você não precisa decorar comandos. Exemplos de pedido:

- *"Novo job: `D:\gravacoes\A001_C017.mov`, assunto: como hospedar um site barato. Quero um short de 45 a 60 s com o
  melhor gancho."*
- *"Mesmo job, agora o vídeo longo: tem a gravação de tela em `D:\obs\2026-11-02.mkv`. Monta a timeline, com a tela
  em PIP nos trechos de demonstração."*
- *"Exportei a timeline trimada em `projects/<job>/timeline/final.otio`. Gera a legenda e os capítulos."*
- *"A prévia ficou boa, só tira o cartão do minuto 0:32 e troca a legenda de 'Cloud' para 'Claude'. Renderiza a final."*
- *"Escreve o texto de postagem do short (título, descrição, tags)."*

O que esperar em cada job:

1. **Entrada e transcrição** — o clipe é copiado para `projects/<job>/raw/` (o original nunca é movido) e transcrito
   com tempo por palavra.
2. **Proposta de corte** — o Claude lê a transcrição e propõe o roteiro (o que fica, o que sai, retakes encontrados).
   Você aprova ou ajusta. No vídeo longo ele gera um `review.md` com as palavras removidas ~~riscadas~~ para veto.
3. **Cor** (câmera em Apple Log) — 3 LUTs candidatas lado a lado em `graphics/color_stills.png`; você escolhe.
4. **Verificação** — todo corte é encaixado no áudio real e, no short, a base é re-transcrita e comparada palavra por
   palavra com o roteiro antes de qualquer render.
5. **Prévia** — `outputs/<job>_PREVIA_540x960.mp4` (short) ou o `.otio` para importar no editor (longo).
6. **Final** — render de entrega do short / overlays ProRes 4444 para V3+, legenda `.srt`, capítulos e texto de
   postagem (sem travessão, sem emoji, só o que é dito no vídeo).

<details>
<summary>Os mesmos passos à mão</summary>

```
PY=~/.cache/video-editor/whisperx-venv/Scripts/python.exe     # bin/python no Mac/Linux

bash scripts/new_job.sh /caminho/CLIPE.mov meu-job
$PY scripts/transcribe.py meu-job
python scripts/transcript_txt.py meu-job                       # transcricao_com_tempos.txt com índices de palavra

# short
python scripts/use_template.py meu-job short                   # edite SEQ / hook em projects/meu-job/social/build_social.py
$PY projects/meu-job/social/build_social.py bake               # só com LUT (luts/meu-job_applelog2_709.cube)
$PY projects/meu-job/social/build_social.py plan
$PY projects/meu-job/social/build_social.py base
PYTHONPATH=scripts $PY scripts/verify_cut.py meu-job
$PY projects/meu-job/social/build_social.py comp
npx --yes hyperframes@0.8.40 check projects/meu-job/social/comp
$PY projects/meu-job/social/build_social.py preview
$PY projects/meu-job/social/build_social.py render

# vídeo longo
python scripts/use_template.py meu-job long                    # edite KEEP em projects/meu-job/transcript/plan_cuts.py
$PY projects/meu-job/transcript/plan_cuts.py                   # cuts.json + review.md
python scripts/build_otio.py meu-job --camera media/CAM_709.mov --screen media/tela_pip.mov \
  --out timeline/meu-job.otio --name "Título"
python scripts/otio_check.py projects/meu-job/timeline/meu-job.otio
```
Detalhes de cada etapa: `.claude/skills/editing-video-job/references/`.
</details>

### No editor de vídeo (vídeo longo)

Crie o projeto/sequência com a **mesma taxa de quadros da câmera** (timeline e reprodução; se divergirem, o áudio toca
picotado) e importe o `.otio`. Depois de trimar, exporte a timeline como OTIO: ela devolve os tempos para os scripts
(legenda, capítulos, posição dos overlays). Não há integração por script com nenhum editor; o `.otio` é a interface.

OTIO (OpenTimelineIO) é um formato aberto. Editores que não abrem `.otio` direto pedem conversão com o `otioconvert` do
OpenTimelineIO e o adaptador do formato deles (não testado aqui). No primeiro import num editor novo, confira os
quadros de origem e o áudio linkado, principalmente com arquivos de câmera sem timecode.

## Estrutura

```
.claude/skills/            skills do projeto (carregam sozinhas ao abrir o Claude Code aqui)
  editing-video-job/       runbook, regras editoriais, armadilhas (deste workflow)
  hyperframes*/            contrato de composição do HyperFrames 0.8.40
  media-use/               mídia e biblioteca de efeitos sonoros
  talking-head-recut/      sistema de cartões para overlay de talking head
scripts/                   ferramentas (vetools.py/_env.sh = tudo que é por máquina)
templates/social/          builder + composição do short 9:16 (fontes, GSAP)
templates/long/            plano de corte do vídeo longo
requirements/              lock do venv WhisperX (CUDA) e do OCIO
projects/<job>/            um job por vídeo (raw/, transcript/, media/, social/, outputs/ …)
luts/                      LUTs geradas (fora do git)
CLAUDE.md                  instruções do projeto para o Claude
CLAUDE.local.md            fatos desta máquina (fora do git; modelo em CLAUDE.local.md.example)
INSTALL_PROMPT.md          prompt de instalação
```

Um branch por job (`job/<job>`): o código e as decisões do job (roteiro, `plan_cuts.py`, `build_social.py`,
transcrição) vão para o git; a mídia nunca (é ignorada por extensão em qualquer pasta).

## Validação deste repositório

- [ ] `INSTALL_PROMPT.md` roda do começo ao fim numa máquina limpa e `python scripts/doctor.py` termina com "Tudo pronto."
- [ ] O teste de ponta a ponta da fase 6 gera a prévia do short e o `verify_cut.py` bate palavra por palavra.
- [ ] O `.otio` de teste importa no seu editor com V1/A1 linkados e os quadros de origem certos.
- [ ] Ao abrir o Claude Code na pasta, `/skills` lista `editing-video-job` e as `hyperframes*`.
- [ ] Nada pessoal: sem nomes, marcas, caminhos de outra máquina ou mídia no histórico (`git log --stat`).

## Solução de problemas

| Sintoma | Causa provável | O que fazer |
|---|---|---|
| `exit 127` ao chamar um `.sh` a partir do Python no Windows | `bash` resolveu para o WSL | use `vetools.bash()` (Git Bash por caminho) |
| Encode NVENC parado sem progresso | WhisperX usando a GPU ao mesmo tempo | não rode transcrição e encode NVENC juntos |
| Áudio picotado no editor | taxa da timeline ≠ taxa da câmera | iguale à câmera e reimporte |
| Palavra cortada / frase repetida no short | tempo do WhisperX dentro da palavra / retake colado | `cut_audit.py` + `retranscribe_window.py`, `WORD_FIX_T` |
| Recorte errado num clipe em pé | `rotation=-90` ignorada | confira a rotação; em pé não há recorte |
| Cores lavadas no editor ou player depois do bake | tags bt709 fora do bitstream | não remova os `-bsf:v *_metadata` dos scripts |
| Skill cita comando que o CLI não tem | skills do `main` instaladas por cima | restaure `.claude/skills` do git; nunca `skills update` |

Mais em `.claude/skills/editing-video-job/references/armadilhas.md`.

## Créditos e licenças

Código deste repositório (scripts, templates, docs): licença MIT, ver [`LICENSE`](LICENSE). Componentes de terceiros
(skills do HyperFrames, talking-head-recut, efeitos sonoros, GSAP, fontes) mantêm suas licenças: ver
[`THIRD_PARTY.md`](THIRD_PARTY.md).
