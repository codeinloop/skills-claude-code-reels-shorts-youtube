# Sistema de edição de vídeo — notas para o Claude

Clipe bruto → transcrição WhisperX → lista de cortes → **timeline trimável** (`.otio`, importada no editor de vídeo)
→ overlays HyperFrames em V3+ → acabamento no editor.
Ou: clipe bruto → **short vertical 9:16** renderizado só com HyperFrames.
Nunca achate o corte do vídeo longo num MP4 renderizado.

**Antes de editar qualquer job, leia a skill `editing-video-job`** (`.claude/skills/editing-video-job/`): runbook,
regras editoriais e armadilhas conhecidas.

## Esta máquina

Os fatos desta máquina (SO, GPU, encoder, venvs, editor de vídeo, pastas de entrega) ficam em **`CLAUDE.local.md`**
(fora do git; modelo em `CLAUDE.local.md.example`, preenchido pelo `INSTALL_PROMPT.md`). Para conferir o ambiente:
`python scripts/doctor.py` (ou `--quick`).

Tudo que é específico de máquina vive em **um lugar**: `scripts/vetools.py` (importado pelos scripts Python) e
`scripts/_env.sh` (sourced pelos `.sh`) resolvem ffmpeg/ffprobe, o python dos venvs (`bin/python` ou
`Scripts/python.exe`), o encoder de hardware (`videotoolbox` / `nvenc` / `sw`), o bash certo no Windows e o escape de
caminhos do Windows dentro de filtros do ffmpeg. Sobrescreva com `VE_FFMPEG`, `VE_FFPROBE`, `VE_HWENC` quando a
detecção errar. Nunca coloque um caminho absoluto, um python de venv ou um encoder fixo num script.

- Venvs: `~/.cache/video-editor/whisperx-venv` (Python 3.11, whisperx 3.8.6, `large-v3`, CUDA float16 com GPU NVIDIA,
  CPU int8 sem) e `~/.cache/video-editor/ocio-venv` (OpenColorIO, só para LUT de Apple Log).
- Scripts que usam numpy (`sync_screen.py`, `screen_activity.py`, `cut_audit.py`, `verify_cut.py`,
  `retranscribe_window.py`, `plan_cuts.py` e `build_social.py` dos jobs) rodam com o python do venv do whisperx.
- `.sh` são bash: `bash scripts/x.sh` em qualquer máquina (Git Bash no Windows).

## Repositório

Um branch por job (`job/<job>`). Mídia é ignorada **por extensão em qualquer lugar** (`*.mov`, `*.mp4`, `*.wav`,
`*.mp3`, `*.png`, `*.jpg`, `*.npy`, `*.otio`, …) além das pastas `raw/`, `media/`, `timeline/`, `outputs/` —
exceto dentro de `.claude/skills/`, que é versionado inteiro. Jobs em `projects/<job>/`, nome pelo **conteúdo** em
kebab-case.

## HyperFrames

Fixado em **0.8.40** — sempre `npx hyperframes@0.8.40`, nunca flutuante. As skills `hyperframes*`, `media-use` e
`talking-head-recut` em `.claude/skills/` são as da 0.8.40 (Apache-2.0, ver `THIRD_PARTY.md`); **não rode
`npx hyperframes skills update`** por cima (clona o `main` do GitHub, mais novo que o CLI). Não usamos TTS, BGM gerada,
whisper-cpp nem render em Docker do HyperFrames. Overlays do vídeo longo: ProRes 4444 `--format mov`, em pedaços
curtos, em V3 (cartões) / V4+ (inserts).

## Timeline do vídeo longo (OTIO)

`scripts/build_otio.py` gera o `.otio`, importado à mão no editor de vídeo num projeto com a **mesma taxa de quadros da
câmera** (timeline e reprodução). Depois de trimar, a timeline exportada como OTIO devolve os tempos para
`scripts/timeline_words.py`. Trilhas: **V1** câmera (+ intro/outro) · **V2** tela/PIP · **V3** cartões ·
**V4+** inserts · **A1** áudio da câmera · **A2** whoosh · **A3+** áudio dos inserts.
Não há integração por script ou MCP com nenhum editor: o `.otio` é a interface.

## Scripts

- `scripts/doctor.py [--quick]` — confere ffmpeg, encoder, bash, venvs, node, HyperFrames, skills.
- `scripts/new_job.sh <arquivo-bruto> <job>` — copia (nunca move) para `projects/<job>/raw/` e roda ffprobe.
- `scripts/use_template.py <job> short|long` — copia `templates/social/` para `projects/<job>/social/` ou
  `templates/long/plan_cuts.py` para `projects/<job>/transcript/`.
- `scripts/transcribe.py <job> [--force] [--language pt] [--file raw/<camera>] [--device cpu|cuda]` — WhisperX com
  tempo por palavra → `transcript/words.json` (cache; idioma forçado porque a auto-detecção só ouve 30 s).
- `scripts/transcript_txt.py <job>` — `transcricao_com_tempos.txt`, um segmento por linha com o índice da 1ª palavra.
- `scripts/suggest_retakes.py <job>` — sugere retakes → `transcript/retakes_suggested.json` (revise à mão).
- `scripts/cut_audit.py <job> <a-b> …` — encaixa cortes no áudio real + flags de palavras esticadas/retakes colados.
- `scripts/retranscribe_window.py <job> <camera> <s> <e> …` — re-transcreve janelas curtas para achar gaguejadas.
- `scripts/verify_cut.py <job>` — re-transcreve a base de um short e compara palavra por palavra com o roteiro.
- `scripts/make_applelog2_lut.py out.cube [--exposure STOPS] [--wb R G B]` — LUT Apple Log 2 → Rec.709 (OCIO + ACES 2.0;
  venv ocio).
- `scripts/color_stills.sh <job> <camera> <t1> <t2> <t3>` — 3 LUTs candidatas + `graphics/color_stills.png`.
- `scripts/bake_grade.sh <camera> <lut> <out.mov> [seek dur]` — câmera Log → Rec.709 HEVC 10-bit, mesmo TC/quadros.
- `scripts/sync_screen.py <job> --camera raw/CAM --screen raw/TELA` — offset da gravação de tela por correlação.
- `scripts/make_screen_sync.py <job>` — tela → `media/tela_sync_30p.mov` (30p, 3840x2160, TC da câmera).
- `scripts/screen_activity.py <job>` — atividade da tela por 0,5 s → `transcript/screen_act.npy`.
- `scripts/render_pip.sh <camera> <tela> <lut> <out> <CX> <CY> <SQ>` — tela cheia + câmera em círculo, para a V2.
- `scripts/build_otio.py <job> --camera … --screen … --out timeline/X.otio --name "Título"` — `cuts.json` → OTIO.
- `scripts/otio_check.py <file.otio>` — duração por trilha, sobreposições, mídia ausente.
- `scripts/timeline_words.py <job> <file.otio> <camera-file-name>` — palavras em tempo de timeline.
- `scripts/words_to_srt.py <job>` — `transcript/legenda.srt`.
- `scripts/chapters.py <job>` — capítulos do YouTube a partir das notas `§` do `plan_cuts.py`.
