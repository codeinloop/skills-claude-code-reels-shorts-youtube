---
name: edit-video
description: Porta de entrada para editar qualquer vídeo neste repositório. Do bruto da câmera ao corte verificado palavra por palavra, que serve a todos os produtos (Stories, Reels/TikTok/Shorts, cartoon explicativo, vídeo longo do YouTube, palestra), mais as regras editoriais e as armadilhas que valem para todos. Use ao começar qualquer vídeo novo, quando alguém mandar um bruto e disser "edita esse vídeo", "corta os erros", "faz um reels/stories/short", "monta o vídeo do YouTube", ou antes de mexer em projects/<job>/. Depois do corte, siga a skill do produto: short-video, long-video ou animacao.
---

# Editar um vídeo

O repositório tem quatro partes. Cada uma é um pacote Python, rodado da raiz com `python -m <area>.<module>`:

| Pasta | O que faz | Skill |
|---|---|---|
| `common/` | entrada do job, transcrição, cor, o corte (`cut.json`) e as verificações | esta |
| `short/` | Stories (só cortes) e Reels/TikTok/Shorts 9:16 com legenda e cartões | `short-video` |
| `long/` | vídeo horizontal do YouTube (corte, tela, PIP, b-roll, capítulos, legenda) e palestra de câmera fixa | `long-video` |
| `animation/` | HyperFrames, temas, sons, cartoon explicativo, capas, catálogo de estilos | `animation` |

Um **job** é `projects/<job>/`, com o nome do **conteúdo** em kebab-case (`como-configurar-o-tunel`), nunca o nome do
arquivo da câmera, uma data ou uma etapa. Uma gravação pode virar vários produtos. Cada produto tem a própria pasta com o
próprio `cut.json` e `build/`, e todos dividem `raw/`, `transcript/` e `media/`:

```
projects/<job>/
  job.json                 tema, bruto, origem
  raw/                     o bruto (cópia ou link; nunca editado)
  transcript/              words.json (WhisperX), audio.wav, transcript_with_times.txt
  media/cam_709.mov        a câmera já na cor (bake da LUT), de onde todos os pedaços saem
  stories/cut.json       um corte por produto ...
  reels/cut.json  reels/effects.py  reels/build/
```

Mídia nunca entra no git (o `.gitignore` cobre por extensão). Antes de tudo: `python -m common.doctor --quick` verde.
Python do venv do WhisperX para tudo que usa numpy/torch: `PY=~/.cache/video-editor/whisperx-venv/{bin/python,Scripts/python.exe}`.

## Etapas comuns (todo produto passa por elas)

1. **Entrada**: `$PY -m common.new_job <job> <raw> --product reels [--product stories ...] [--theme neutral] [--transcribe]`.
   Copia o bruto (ou `--link`), lê a rotação, o atraso do áudio e os metadados da câmera, aponta outros jobs da mesma
   sessão (mesma luz: reaproveite a LUT) e cria `<product>/cut.json` no ritmo certo de cada produto.
   Outra parte da mesma gravação: `--same-raw-as <job>` reaproveita transcrição, áudio e bake sem gastar disco.
2. **Transcrição**: `--transcribe` no new_job (ou `$PY -m common.transcribe <job>`). O idioma é forçado em `pt`.
   **O áudio da câmera pode começar 0–90 ms depois do vídeo**: o new_job mede e corrige `words.json`/`audio.wav`. Sem
   isso todo corte cai alguns quadros cedo.
3. **Leitura**: leia `transcript/transcript_with_times.txt` inteiro antes de decidir qualquer coisa (o `#N` é o índice
   da 1ª palavra da linha). `$PY -m common.suggest_retakes <job>` sugere frases recomeçadas. Procure no fim do bruto
   instruções faladas para quem edita ("corta isso", "deixa mais direto", "isso vira um Reels também"): elas valem como
   pedido e saem do vídeo.
4. **Cor** (câmera em Log): outro job da mesma sessão já tem LUT aprovada? Use a mesma. Senão,
   `bash common/color_stills.sh <job> raw/<cam>.mov t1 t2 t3` gera 3 candidatas e uma folha. Meça a pele de cada uma com
   `$PY -m common.skin_measure` contra um job aprovado e mostre ao usuário. Nunca copie a LUT de outra sessão sem medir: a
   mesma exposição que ficou boa num dia deixa o rosto pálido ou escuro em outro.
   `$PY -m common.cut <job> --cut <product> bake` grava `media/cam_709.mov` uma vez.
5. **Corte** (`<product>/cut.json`, campos em `common/cut.py`): `seq` = faixas de palavras na ordem do vídeo,
   `{"id": "opening", "w": [12, 40], "note": "o que é dito"}`. `$PY -m common.cut <job> --cut <product> plan` mostra
   os pedaços. Proponha o corte ao usuário (texto de cada trecho) antes de renderizar.
6. **Verificação**, obrigatória antes de qualquer render (o WhisperX esconde tomadas repetidas):
   - `$PY -m common.retake_scan <job> --cut <product> --run`: palavras esticadas, quedas de voz, repetições e bordas
     de corte em voz, retranscritas em janelas curtas e comparadas com o words.json;
   - depois da base: `$PY -m common.verify_cut <job> --cut <product>` retranscreve a base e compara palavra por palavra;
     tem que sair igual.
   Cada diferença: ouça a janela, ache a tomada boa com `cut_audit.Audio(...).voiced_runs(a, b)` ou
   `$PY -m common.retranscribe_window <job> raw/<cam>.mov <s> <e>`, e acerte `word_fix` / `start` / `end` / `tail`.

## Regras editoriais

- **Tomadas repetidas**: a última tomada boa vence. A mesma ideia dita duas vezes (duas aberturas, o vídeo anunciado
  duas vezes) fica só a última completa. Decida e siga; não pergunte a cada uma.
- **Escondidas do WhisperX**: uma palavra de mais de 0,75 s, ou que cobre uma pausa, costuma esconder uma tentativa
  abandonada. Janelas de 1,5–3 s acham; uma de 6 s não (é o que o `retake_scan --run` faz).
- **Bordas**: um corte com voz nos 30 ms do lado de dentro soa como "erro de pronúncia"; voz entre a borda e a 1ª
  palavra soa como sobra da tomada vizinha. O `cut_audit` encaixa os cortes no silêncio ou no quadro mais quieto.
- **Olhar para fora antes de um assunto** (ler o próximo tópico) fica no FIM dos pedaços: corte no fim real da fala.
- **Hesitação antes do gancho** ("é…", "então…") sai: o primeiro quadro é a frase.
- **Fala fora do vídeo sai**: instrução para quem filma, conversa entre tomadas, pedido dito ao assistente.
- **Na tela, só o que quem fala diz ou um fato checável** (de fonte do próprio projeto: site, README). Nada de slogan
  inventado, superlativo de site ou dado que ninguém disse.
- **Nada no rosto, nada fora da margem segura** das plataformas; os builders conferem e bloqueiam o render.
- **Toda entrega é 4K** (vertical 2160x3840, horizontal 3840x2160). Só a prévia é pequena.
- **Ritmo**: Stories mantêm pausas de até 0,5 s; Reels/Shorts cortam toda pausa acima de 0,25 s, sem respiro, sem
  muletas nem repetições (os modelos de `cut.json` já vêm assim).

## Texto de postagem

Um `<slug>_POST.txt` por entrega, escrito do corte FINAL: 3 títulos numerados (`1. Chamativo:`, `2. SEO:`,
`3. Neutro:`), 3 capas (uma por título), a descrição como material de apoio (definição na 1ª frase, o problema, passo a
passo, requisitos, perguntas frequentes, links; fatos além do vídeo só de fontes do próprio projeto), capítulos quando
houver, hashtags e tags do YouTube (descrição ≤ 5000 caracteres, tags ≤ 500). Sem travessão e sem emoji.

## GPU e disco

- Uma GPU de consumo não aguenta dois WhisperX, nem WhisperX e um encode NVENC ao mesmo tempo: o encode para por
  minutos. Os scripts recusam começar se outro trabalho estiver na GPU (`vetools.gpu_jobs()`); para enfileirar, use
  `$PY -m common.gpu_lock --name <quem> -- <comando>`.
- Pastas de build grandes podem ser links para outro disco; nunca um caminho de rede `\\servidor\...` (mapeie uma letra).
- Render 4K do HyperFrames: temporários em `VE_TMP` (padrão `~/.cache/video-editor/tmp`), ver `animation/hf.py`.

Problemas já vistos e como evitar: `references/pitfalls.md`. Leia antes do primeiro render numa máquina nova.
