# Vídeo longo — timeline OTIO trimável

Bruto → WhisperX → plano de corte → **timeline `.otio`** importada no editor de vídeo → overlays HyperFrames em V3+ →
acabamento no editor. A timeline nunca é achatada num MP4: os cortes ficam editáveis. Não há integração por script ou
MCP com nenhum editor: o `.otio` é a interface, nos dois sentidos.

## Layout de trilhas

**V1** câmera (+ intro/outro) · **V2** tela/PIP · **V3** cartões HyperFrames · **V4+** inserts ·
**A1** áudio da câmera · **A2** whoosh · **A3+** áudio dos inserts.

## Passo a passo

1. `bash scripts/new_job.sh <camera> <job>` (e a gravação de tela, se houver).
2. `<venv-whisperx> scripts/transcribe.py <job> --file raw/<camera>`; `python scripts/transcript_txt.py <job>`.
3. Cor (Apple Log): `bash scripts/color_stills.sh ...` → usuário escolhe → `bash scripts/bake_grade.sh <camera> <lut>
   projects/<job>/media/<CAM>_709.mov` (HEVC 10-bit Rec.709, mesmo TC e número de quadros, áudio copiado; o editor
   não precisa de LUT depois disso).
4. Tela (opcional):
   - `<venv-whisperx> scripts/sync_screen.py <job> --camera raw/CAM.mov --screen raw/TELA.mkv` → offset por
     correlação de áudio → `transcript/screen_sync.json`;
   - `python scripts/make_screen_sync.py <job>` → `media/tela_sync_30p.mov` (30p CFR 3840x2160, TC da câmera; 16:10 de
     Mac corta a barra de menu, 16:9 do OBS escala direto, outro formato pede `--force`);
   - `<venv-whisperx> scripts/screen_activity.py <job>` → `transcript/screen_act.npy` (segura pausas com demo na tela);
   - `bash scripts/render_pip.sh <camera> media/tela_sync_30p.mov <lut> media/tela_pip.mov <CX> <CY> <SQ>` → tela
     cheia + câmera num círculo no canto (mesmo TC, cai na V2 com todos os cortes trimáveis). CX/CY/SQ = centro e lado
     do quadrado do rosto no quadro da câmera, em px.
5. Plano de corte: `python scripts/use_template.py <job> long`, escreva o `KEEP` em
   `projects/<job>/transcript/plan_cuts.py` (blocos editoriais; `§` no início da nota = capítulo), palavras a remover em
   `transcript/drop_words.json` (`[{"from": i, "to": j, "why": "..."}]`, use `suggest_retakes.py` como ponto de partida),
   rode com o venv do whisperx → `cuts.json` + `review.md`. **Mande o `review.md` ao usuário para veto.**
6. `python scripts/build_otio.py <job> --camera media/CAM_709.mov --screen media/tela_pip.mov --out
   timeline/<NOME>.otio --name "Título" [--intro intro.mp4 --intro-after-block N] [--outro outro.mp4]`.
   Sem tela: passe a própria câmera em `--screen` e nenhum bloco com `screen_v2`.
   `python scripts/otio_check.py projects/<job>/timeline/<NOME>.otio` depois.
7. No editor: projeto/sequência com a **mesma taxa de quadros da câmera** (timeline e reprodução; se divergirem o áudio
   toca picotado e parece export quebrado) → importe o `.otio`.
8. O usuário trima no editor e exporta a timeline como OTIO. Então
   `python scripts/timeline_words.py <job> <export.otio> <camera-file-name>` → `overlays/words_timeline.json` (cada
   palavra em tempo de timeline) → base para os overlays e para `python scripts/words_to_srt.py <job>` →
   `transcript/legenda.srt` (≤42 caracteres/linha, ≤3,5 s por legenda).
9. Overlays: composições HyperFrames curtas renderizadas como ProRes 4444 com alfa (`--format mov`), uma por cartão,
   colocadas em V3/V4 nos tempos de `words_timeline.json`. Use `.claude/skills/talking-head-recut` como base visual.
10. Capítulos: `python scripts/chapters.py <job>` → `outputs/capitulos_youtube.txt`. Atenção: `timeline_map.json` é um
    retrato do momento do `build_otio.py`; depois de trimar no editor, refaça os tempos a partir do OTIO exportado.

## Formato do .otio (já implementado em build_otio.py)

`Clip.2` + `media_references`, `target_url` absoluto (path POSIX no Mac/Linux, `file:///C:/…` no Windows), source range
em quadros **absolutos de timecode** (com 0-based o import sai vazio), `global_start_time` 01:00:00:00. Mídia gerada
carrega o TC da câmera para partilhar os números de quadro. A mídia é hard-linkada na pasta do .otio para o editor achar
tudo num lugar só.

OTIO (OpenTimelineIO) é um formato aberto. Editor que não abre `.otio` direto pede conversão com o `otioconvert` do
OpenTimelineIO e o adaptador do formato dele (não testado aqui). No primeiro import num editor novo, confira os quadros
de origem e o áudio linkado, principalmente com arquivos de câmera sem timecode.
