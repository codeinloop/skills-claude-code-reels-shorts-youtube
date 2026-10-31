# Short vertical 9:16 (Reels / TikTok / Shorts) — renderizado direto, sem editor

Tudo vive em `projects/<job>/social/`:

- `build_social.py` — CONFIG, `SEQ` (faixas de palavras), `FIX`/`KEY` (legenda), `events()` (cartões e efeitos), SFX.
- `template.html` — composição HyperFrames 0.8.40 com uma timeline GSAP pausada.
- `comp/` — gerado (base, composição, assets). Nunca edite à mão; mude o builder e rode de novo.

Rode tudo da raiz do repo com o python do venv do whisperx (precisa de numpy):

```
python scripts/use_template.py <job> short
PY=<venv-whisperx>            # ~/.cache/video-editor/whisperx-venv/{bin/python,Scripts/python.exe}
$PY projects/<job>/social/build_social.py bake      # câmera → media/cam_709.mov pela LUT (uma vez; sem LUT, pula)
$PY projects/<job>/social/build_social.py plan      # confira pedaços e eventos
$PY projects/<job>/social/build_social.py base      # comp/assets/base.mp4
PYTHONPATH=scripts $PY scripts/verify_cut.py <job>  # TEM que bater palavra por palavra
$PY projects/<job>/social/build_social.py comp
npx hyperframes@0.8.40 check projects/<job>/social/comp
$PY projects/<job>/social/build_social.py preview   # draft + outputs/<job>_PREVIA_540x960.mp4 → mande ao usuário
$PY projects/<job>/social/build_social.py render    # entrega (quality delivery)
$PY projects/<job>/social/build_social.py publish   # copia para VE_FINAL_DIR (ou outputs/final)
```

## Escrevendo o SEQ

1. Leia `transcript/transcricao_com_tempos.txt` (o `#N` é o índice da 1ª palavra do segmento) e `words.json`.
2. Escolha as falas: gancho primeiro (a frase mais forte, mesmo que dita no meio), depois uma ideia por bloco, CTA no fim.
   Alvo típico: 30–90 s.
3. Cada bloco: `dict(id="nome", w=(primeira, última))`, índices **inclusivos**. Um retake = deixar a 1ª tentativa fora
   do intervalo. Para congelar o quadro num gesto: `vf=<s câmera>` (o vídeo para ali, o áudio segue) + `hold=<s>`.
4. Rode `plan` e confira as durações; rode `cut_audit.py` nos intervalos e trate as flags (ver SKILL.md).
5. `FIX = {índice: "Texto"}` corrige nomes que o WhisperX erra na legenda; `KEY` destaca palavras.

## Layout do canvas 1080x1920 (safe zones das plataformas)

- UI das plataformas: topo ~250 px, base ~420 px (tudo abaixo de y≈1500), coluna direita ~140 px (botões).
  Por isso cartões são centrados em x=480 e nada passa de y=1480 (o template avisa no console do preview).
- Rosto: depende do enquadramento. Câmera em pé com o apresentador perto: rosto em y≈60–660, legenda logo abaixo do
  queixo (`CAP_TOP` ≈ 700–760), cartões em y≈880–1440 (sobre o peito). Ajuste `CAP_TOP` olhando um quadro real.
- `track_face.py` (OpenCV YuNet, num venv com `opencv-python`) gera `transcript/face_track.json` para os zooms saírem do
  rosto. Sem ele, a origem é o centro (540, 560).

## Eventos disponíveis no template

`focus` (snap-zoom inicial), `hook` (título em duas batidas, legenda escondida enquanto ele está na tela), `chip`
(ícone + texto, com `strike` opcional), `slam` (rótulo grande), `list` (itens com check entrando quando ditos), `punch`
(`soft`/`shake`), `redflash`, `progress` (pulso na barra), `follow` (botão seguir com cursor), `jump` (gerado: zoom
alternado a cada jump cut). Tempos sempre via `at(i)`/`oend(i)` (palavra i na base) ou `SEG[id]["t0"/"t1"]`.
Para um efeito novo: acrescente um `else if (e.k === "...")` no `template.html` do job e o som em `sounds()`.
Antes de inventar animação, veja `.claude/skills/hyperframes-animation` e `.claude/skills/hyperframes-registry`.

## Detalhes que o builder já resolve (não reverta)

- `q1()` usa `math.ceil` — `int()` trunca para zero e cortava os últimos 33 ms de cada pedaço.
- Cada pedaço é extraído `LEAD=0.01` s antes e forçado a `round(dur*fps)` quadros (o `-ss` no quadro exato perde o 1º
  quadro e o vídeo escorrega 33 ms por pedaço em relação ao áudio).
- Emendas contínuas (fala corrida no original) não levam fade de áudio — seria um buraco no meio da voz.
- Música (`MUSIC`) entra com sidechain sob a voz; voz com highpass + compressor + loudnorm −15 LUFS.
