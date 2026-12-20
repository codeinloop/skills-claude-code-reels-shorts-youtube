---
name: animation
description: Camada de animação sobre um corte já verificado. Vídeo vertical no estilo cartoon-explicativo (faixa com a tese, planos split/cartoon/cam, cenas em SVG animadas com GSAP no HyperFrames, títulos palavra por palavra, legenda de 1–2 palavras), vídeo só de animação com narração gravada, as 3 capas (chamativo, SEO, neutro), temas trocáveis e o catálogo de estilos copiados de vídeos de referência. Use quando pedirem "faz no estilo cartoon", "explica com desenho", "anima esse corte", "vídeo só com a minha voz, sem eu aparecer", "faz as capas", "no estilo daquele vídeo", "analisa o estilo desse vídeo", ou ao mexer em projects/<job>/cartoon/. O corte vem antes, pela skill edit-video.
---

# Animação

Comece pela skill `edit-video`: entrada do job, transcrição, cor e **corte verificado** são dela. Reels e Stories sem
desenho (cards, legendas, zooms) são da skill `short-video`. Esta skill é a camada visual por cima do corte. Tudo roda da raiz do repositório com o python do venv do WhisperX
(`PY=~/.cache/video-editor/whisperx-venv/{bin/python,Scripts/python.exe}`); o que usa a GPU (WhisperX, render) vai pela
fila: `$PY -m common.gpu_lock --name <quem> -- <comando>`.

| Peça | Onde | Doc |
|---|---|---|
| Tema (cores, fontes, trilha, marca) | `animation/themes/<name>.json`, `animation/theme.py` | `neutral` é o padrão; `job.json` → `"theme"`, ou `--theme` |
| HyperFrames (preparar, check, snapshot, render 4K, master, folha, prévia) | `animation/hf.py` | sempre `hyperframes@0.8.40` |
| Sons | `animation/sounds.py` | `Sounds(T).audio_tags(...)` |
| Cartoon explicativo | `animation/cartoon/` | ficha do estilo: `animation/cartoon/style.md` |
| Capas | `animation/covers.py` | abaixo |
| Narração gravada | `animation/narration.py` | abaixo |
| Catálogo de estilos | `animation/styles/` | `animation/styles/README.md` |

Referências desta skill: `references/scenes.md` (biblioteca de desenho `C` e de movimento `M`, coordenadas, armadilhas
das cenas) e `references/beat-map.md` (como decupar a fala em planos, com exemplo).

## Cartoon explicativo, do corte ao 4K

1. **Job**: `$PY -m common.new_job <job> <raw> --product cartoon [--theme <name>] --transcribe`. Cria
   `cartoon/cut.json` no ritmo de Reels (`gap 0.25`, `pad_in 0`, `join 0.25`), `cartoon/cartoon.py` e `cartoon/scenes.js`
   que já rodam com o corte preenchido.
2. **Corte** (`cartoon/cut.json`, skill `edit-video`): o `seq` com as falas, sem muletas nem repetições, a última
   tomada boa de cada ideia. `$PY -m common.retake_scan <job> --cut cartoon --run` [GPU].
3. **Base**: `$PY projects/<job>/cartoon/cartoon.py base` [GPU] (pedaços 4K + voz tratada a −14 LUFS + trilha do tema) e
   `$PY -m common.verify_cut <job> --cut cartoon` [GPU]: tem que bater palavra por palavra.
4. **Câmera**: `cartoon.py face` (caixa da cabeça por quadro → `cartoon/face.json`, folha em `build/face_sheet.jpg`:
   olhe) e `cartoon.py wide` (a câmera da base sem crop para o template).
5. **Beat map** (`references/beat-map.md`): para cada frase de 2–7 s, o modo, a cena, os tempos das palavras que fazem
   coisas aparecerem e o título. Regras de modo:
   - **gancho em split**, com a metáfora da tese já no 1º quadro;
   - **números, mecanismo e comparação em cartoon** cheio;
   - **opinião e emoção em cam** cheio, curto (3–5 s), no máximo 2 ou 3 vezes;
   - o resto em split.
   Na primeira vez num estilo (ou com alguém novo), mostre o beat map e 3–4 quadros antes do render.
6. **Código do job** (`cartoon/cartoon.py`):
   - `SHOTS = [shot(t0, t1, "split|cartoon|cam", "scene", b=dict(name=tempo…), dark=False)]`, contínuos de 0 ao fim;
     os tempos vêm das palavras (`at(i)`, `wend(i)`, `start(id)`, `end(id)`), nunca escritos à mão.
   - `HEADS = [head(t0, t1, [[("PALAVRA", "color", at(i)), …], […]], name=…, out="cut")]`: **as palavras exatas que foram
     ditas**, 1–3 por linha, 2 linhas no máximo, cada uma no instante em que é dita; cor por sentido (`""` texto, `"l"`
     suave, `"p"` destaque, `"g"` positivo, `"a"` alerta, `"m"` mono).
   - `SFX = [("pop", t, -23), …]` (−26 a −19 dB, só nos eventos; `keys(t0, t1, n)` para texto digitado).
   - `Kit(J, slug, title=("“TESE EM 6 A 8", "PALAVRAS DITAS”"), …, fix={i: "SIGLA"}, key={i…}, jump={"cam": 1.2,
     "split": 1.2})`.
   - Cenas em `cartoon/scenes.js`: `SCN.<name> = (svg, sh, m, H) => {…}` (`references/scenes.md`).
7. **Conferir em ciclo**: `cartoon.py comp`, `cartoon.py check` (validate + guarda de layout: texto ou ator fora de
   x 70–930 / y 240–1440, ou sobre a cabeça, bloqueia) e `cartoon.py snaps [t1,t2,…]` → `build/snaps_<theme>/sheet.jpg`.
   **Leia a folha** depois de cada mudança: objeto que nasce tarde (quadro vazio no início do plano), objeto sob a
   legenda, personagem da cor do fundo, título sobre aparelho. Não rode `check` e `snaps` ao mesmo tempo.
8. **Checklist**: `$PY -m animation.cartoon.checklist <job>` (corte no ritmo, retake_scan em dia, base e verify_cut desta
   base, pedaço cortado em voz, face, comp em dia e inteiro, tese no lugar do texto do modelo, planos contínuos, câmera
   demais, tela parada > 3 s, título que não foi dito ali, sons, olhar para fora no fim do pedaço, layout, POST, capas,
   disco, GPU). Sai com 1 se houver FALHA: não renderize.
9. **Render**: `$PY -m common.gpu_lock --name <quem> -- $PY projects/<job>/cartoon/cartoon.py render` (4K
   `portrait-4k --gpu`, depois master: −14 LUFS e bt709 no bitstream). Teste de caminho sem gastar o vídeo inteiro:
   `comp --until 30` e `render` (sai `<slug>_cartoon_4k_until30s.mp4`; o `check` bloqueia o render final com comp cortado).
   Rascunho rápido: `render --draft`. Depois `cartoon.py preview` (540x960).
10. **Capas e POST**, depois `cartoon.py publish <folder>` (copia 4K, prévia, POST e capas).

Tema de outra cor sem mexer no job: `cartoon.py comp --theme <name>` (o `snaps` grava em `snaps_<theme>`). O tema do job
fica em `job.json`.

## Regras que valem sempre aqui

- **Na tela só o que foi dito ou é checável.** A tese da faixa, os títulos e as capas usam as palavras do vídeo. Nada
  de slogan, superlativo ou número que ninguém disse. Um aparte que exigiria explicação sai do corte.
- **Nada no rosto e nada fora da margem segura** (x 70–930, y 240–1440 na composição 1080x1920): é a guarda do
  template; não desligue, corrija a cena.
- **Zoom que se lê**: plano fechado 1,2–1,3 contra aberto 1,0 (o `jump` faz isso nos jump cuts); 1,0–1,15 parece "sem
  zoom".
- **Olhar para fora antes de um assunto** (ler o próximo tópico) fica no fim do pedaço: corte no fim real da fala e
  esconda a virada na última sílaba com a troca de plano.
- **Gravação real** (celular, tela) entra como b-roll dentro de um aparelho desenhado, nunca como câmera encolhida.
- **Entrega 4K** (2160x3840), −14 LUFS, bt709. Só a prévia é pequena.

## Capas (3 por vídeo)

`$PY -m animation.covers <job> [--theme T] [--only catchy|seo|neutral]`. A 1ª vez escreve `covers/covers.json` com o modelo e
para. Uma capa por título do POST: `kind` `""` (chamativo), `"_seo"`, `"_neutral"`; `t` = segundo da base com o olhar
na lente e a boca quase fechada; `kick` = frase de cima (1–2 linhas), `badge` = a palavra-chave no selo, `sub` = linha
em mono, `tagline` = frase com `<i>destaque</i>` sublinhado. Tudo dito no vídeo. A foto vem da base, a cabeça é posicionada
pela caixa do `face.json` (ou detectada no próprio quadro) entre a frase de cima e o selo; quando a pessoa está colada
na lente a foto encolhe e o resto é a mesma foto desfocada. A guarda de cada capa (largura ≤ 940, frase acima da
cabeça, selo abaixo do queixo, tudo acima de y 1690, o recorte 3:4 da grade) sai como `guarda ok` ou `RUIM …`: ajuste
o texto ou o `t`. Saída `covers/<slug>_cover{,_seo,_neutral}_4k.png` (2160x3840) e `_1280.jpg`. Chrome: o do sistema, ou
`VE_CHROME`.

## Só animação, com narração gravada

Quando a pessoa não aparece: ela grava só o áudio lendo um roteiro (texto como se fala, siglas e números com a
pronúncia, 3 s calado no começo, errou = repete a frase inteira; pode improvisar, o vídeo segue a gravação).

1. `$PY -m common.new_job <job> <recording> --product cartoon --transcribe` [GPU] e `$PY -m common.transcript_txt <job>`.
2. `$PY -m animation.narration <job> suggest` → `voice/recorded_script.json` (uma frase por trecho). Edite: de cada frase
   fica a última versão completa; `spans` = trechos da gravação; `say` = o que foi dito; `pause`; `show_map` (como a
   fala aparece na legenda: `{"trezentos e sessenta": "360"}`). Janela suspeita: `common.retranscribe_window` [GPU].
3. `$PY -m animation.narration <job> assemble` [GPU] → `voice/narration.wav` + `voice/words.json` + `voice/takes/`.
   Nota < 0,90 numa frase = repetição escondida ou `say` diferente do dito: ouça e corrija.
4. No `cartoon.py`: `J = VOJob("<job>")`, todos os planos `cartoon`, tempos por `J.w(phrase, word)`, `J.start(frase)`,
   `J.end(frase)`; o passo `voice` substitui `base`, `face` e `wide`. O resto igual.

Sem voz sintética e sem clone de voz: num teste, a voz clonada estragou um vídeo com animação aprovada. Não ofereça.

## Estilo novo ou "no estilo daquele vídeo"

`animation/styles/README.md`: o catálogo, como aplicar um estilo e como transformar um vídeo de referência num estilo
(`$PY -m animation.styles.ref_analyze <video> <slug>` [GPU, pela transcrição], ficha com layout, tipografia em papéis do
tema, movimento, ritmo, beat map da referência, e um kit quando o estilo se repetir).

## Tema novo

Copie `animation/themes/neutral.json`, troque cores (papéis: `bg`, `band`, `panel`, `line`, `text`, `muted`,
`highlight`, `strong`, `soft`, `positive`, `warning`) e fontes (`title`, `text`, `light`, `mono`: arquivos `.ttf` livres
em `animation/themes/_fonts/`, com peso), `brand`, `handle` e, se quiser, `music` (arquivo seu) e `music_gain`.
Confira os glifos da fonte de título (há fontes sem `→` ou `✓`) e rode `comp` + `snaps` com `--theme` para ver.
