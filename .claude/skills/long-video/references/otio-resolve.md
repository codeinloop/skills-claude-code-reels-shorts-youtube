# Exportar o corte para um editor (OTIO)

Caminho opcional: o vídeo longo sai pronto pelo `long.assemble`. Use isto quando quiser acabar o corte num editor que
importa OpenTimelineIO (DaVinci Resolve: File → Import → Timeline).

```
$PY -m long.assemble <job> otio                    # long/build/cuts.json (um corte por pedaço; screen_v2 onde o layout usa a tela)
$PY -m long.make_screen_sync <job>               # media/screen_sync_30p.mov: a tela re-temporizada com o TC da câmera
$PY -m long.build_otio <job> --camera media/cam_709.mov --screen media/screen_sync_30p.mov \
    --cuts long/build/cuts.json --out resolve-import/<slug>.otio --name "<título>"
$PY -m long.otio_check projects/<job>/resolve-import/<slug>.otio
```

O formato que o Resolve aceita (o `build_otio` já escreve assim):
- `Clip.2` + `media_references`, `target_url` absoluto (`file:///C:/…` no Windows, caminho POSIX no Mac);
- source range em frames **absolutos de timecode** (um range a partir de 0 importa vazio); `global_start_time`
  01:00:00:00; a mídia gerada carrega o TC da câmera para dividir os números de frame (o `build_otio` recusa uma tela
  com TC diferente da câmera: rode o `make_screen_sync`);
- o projeto do editor precisa de Timeline **e** Playback frame rate iguais aos da câmera; se divergirem, o áudio sai
  picotado e parece export quebrado;
- iPhone/VFR: o editor pode ler 30,00 onde o ffprobe diz 29,97. Um erro uniforme de 1,001 em toda duração = taxa de
  quadros errada no projeto: refaça o projeto, não empurre quadros.

Depois de trimar: exporte o OTIO e rode `$PY -m long.timeline_words <job> <export.otio> <arquivo-da-câmera>` (palavras
no tempo da timeline) → `long.words_to_srt` (legenda) e `long.chapters` (capítulos; usa o `timeline_map.json` do
build, que não acompanha trims feitos depois: refaça os tempos dos capítulos à mão se mudou muito).
