---
name: editing-video-job
description: Runbook de ponta a ponta para editar um vídeo neste workspace — do clipe bruto ao vídeo longo (timeline OTIO trimável para o editor de vídeo, overlays HyperFrames, legenda, capítulos) e ao short vertical 9:16 (Reels/TikTok/Shorts, só HyperFrames). Use ao começar qualquer job novo, ao cortar por transcrição, montar timeline, gerar short, legendar ou escrever o texto de postagem. Leia antes de mexer em projects/<job>/.
---

# Editar um job de vídeo

Um **job** é uma pasta `projects/<job>/` com o nome do **conteúdo** em kebab-case (`como-hospedar-um-site`), nunca o
nome do arquivo da câmera, uma data ou uma etapa. Um branch git por job (`job/<job>`). Mídia nunca entra no git.

Dois produtos saem de um job, e você pode fazer um, outro ou os dois:

| Produto | Onde termina | Referência |
|---|---|---|
| Vídeo longo (YouTube) | timeline **trimável** (`.otio`) no editor de vídeo + overlays HyperFrames em V3+ | `references/video-longo.md` |
| Short vertical 9:16 | MP4 renderizado pelo HyperFrames, sem editor | `references/short-vertical.md` |

Antes de qualquer coisa: `python scripts/doctor.py --quick` precisa estar verde (o detalhe por máquina está no
`CLAUDE.local.md`, se existir).

## Etapas comuns

1. **Entrada** — `bash scripts/new_job.sh <arquivo-bruto> <job>` copia (nunca move) para `projects/<job>/raw/` e roda o
   ffprobe. Vários arquivos (câmera + gravação de tela): copie cada um. A câmera é o mestre de áudio.
2. **Orientação** — antes de planejar qualquer recorte:
   `ffprobe -v error -select_streams v:0 -show_entries stream=width,height:stream_side_data=rotation <raw>`.
   `rotation=-90`/`90` = gravado em pé: o quadro inteiro já é 9:16 depois do auto-rotate, nada de recorte. Miniaturas
   `scale=480:270` de um clipe assim saem achatadas e enganam o enquadramento: extraia um PNG sem filtro.
3. **Transcrição** — `<venv-whisperx> scripts/transcribe.py <job> [--file raw/<camera>]` → `transcript/words.json`
   (cache; `--force` para refazer). Idioma forçado `pt` (mude com `--language`). Depois
   `python scripts/transcript_txt.py <job>` → `transcript/transcricao_com_tempos.txt` com o índice da 1ª palavra de cada
   segmento: é com esses índices que se escreve o corte.
4. **Cor** (só câmera em Apple Log 2) — `bash scripts/color_stills.sh <job> <raw> <t1> <t2> <t3>` gera 3 LUTs candidatas e
   `graphics/color_stills.png`; mostre ao usuário, ele escolhe; copie a escolhida para `luts/<job>_applelog2_709.cube`.
   Footage já em Rec.709: pule esta etapa (sem LUT, os builders usam o raw direto).
5. **Roteiro do corte** — leia a transcrição inteira e proponha o corte ao usuário antes de renderizar (ver regras abaixo).
6. **Verificação** — todo corte por palavra passa por `scripts/cut_audit.py` (encaixa no áudio real) e, no short, por
   `scripts/verify_cut.py <job>` (re-transcreve a base e compara palavra por palavra). Não entregue sem isso.

## Regras editoriais

- **Retakes**: o apresentador repete a frase até sair; a última tomada boa vence. `scripts/suggest_retakes.py <job>`
  sugere (frase que recomeça com as mesmas 4+ palavras em 30 s) — revise à mão.
- **O WhisperX esconde retakes**: cola uma tentativa abandonada na palavra seguinte (uma palavra de 2–4 s é suspeita).
  Rode `<venv-whisperx> scripts/cut_audit.py <job> <a-b> ...` nos trechos mantidos; para cada flag "spans separate
  voice" ou "matches no kept word", re-transcreva só aquela janela: `scripts/retranscribe_window.py <job> <raw> <s> <e>`.
  Corrija os tempos (`WORD_FIX_T` no short, `OVERRIDES` no longo).
- **Falas fora do vídeo saem**: instruções para quem opera a câmera ("pode descer aqui", "volta pra mim"), conversa entre
  tomadas, pedidos ditos ao assistente que não fazem parte do conteúdo. Uma frase dirigida ao público pode ficar.
- **Hesitações antes do gancho** ("é…", "então…") saem: o primeiro quadro tem que ser a frase.
- **Quando o apresentador se inclina para mostrar um objeto** e a cabeça sai do quadro, não corte: mova o cartão e dê
  um push-in na mão.
- **Nunca achate o vídeo longo num MP4**: a entrega é a timeline trimável; os ajustes finos de corte são feitos no editor.
- Os tempos do WhisperX ficam um pouco *dentro* do início real da palavra: cortes com pad fixo comem sílabas. Use
  sempre `cut_audit.spans` (corta no silêncio ou no quadro mais quieto entre as palavras).

## Texto de postagem (título, descrição, tags, comentário fixado)

Escreva em `outputs/POSTAGEM_<job>.md`, a partir do corte **final** (SEQ/KEEP), não do bruto:
- sem travessão (— –), sem emoji, sem setas; confira com uma busca por qualquer caractere acima de U+024F;
- nada que o apresentador não diga no vídeo final: sem títulos inventados, sem "editado por…" se não foi dito;
- hashtags e tags só com termos ouvidos no vídeo; ferramentas citadas pelo nome que ele usou;
- o que ele prometeu "na descrição" mas não nomeou vai numa seção de notas internas pedindo os nomes a ele.

## Onde está cada coisa

- `scripts/` — ferramentas; todas importam `scripts/vetools.py` (ou `scripts/_env.sh`) para ffmpeg/encoder/venv da
  máquina. Lista completa no `CLAUDE.md`.
- `templates/social/` — builder + composição do short. `templates/long/plan_cuts.py` — plano de corte do longo.
  Copie para o job com `python scripts/use_template.py <job> short|long`.
- `.claude/skills/hyperframes*` — contrato de composição do HyperFrames **0.8.40** (sempre `npx hyperframes@0.8.40`).
- `.claude/skills/media-use/audio/assets/sfx` — biblioteca de efeitos sonoros usada pelo short.
- `references/armadilhas.md` — problemas já vistos e como evitar. Leia antes do primeiro render numa máquina nova.
