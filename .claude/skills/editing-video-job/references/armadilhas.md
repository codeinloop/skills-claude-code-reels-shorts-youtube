# Armadilhas já vistas (e como evitar)

## Transcrição e corte
- WhisperX cola um retake abandonado na palavra seguinte: uma palavra de 2–4 s escondia uma frase inteira repetida.
  Sempre `cut_audit.py` + `retranscribe_window.py` nas palavras esticadas; `verify_cut.py` antes de qualquer render.
- O tempo de fim da última palavra antes de uma pausa é esticado sobre a pausa; o início fica *dentro* da palavra.
- Auto-detecção de idioma só ouve os primeiros 30 s: cabeça em silêncio vira "en" → alinhador errado. Por isso
  `transcribe.py` força `--language pt`.
- Não use `initial_prompt` com texto literal na re-transcrição: o modelo alucina o exemplo na saída.

## ffmpeg / cor
- `hevc_videotoolbox` (Mac) e `nvenc` descartam as tags bt709 do bitstream quando a fonte é Apple Log sem tags; os
  editores leem o bitstream. Os scripts forçam com `-bsf:v hevc_metadata=...` / `h264_metadata=...` — não remova.
- `-ss` no quadro exato de um HEVC perde o primeiro quadro: busque 10 ms antes e force a contagem de quadros.
- O `crop` do ffmpeg prende um x fora do quadro em silêncio: um recorte planejado para paisagem num quadro em pé não
  dá erro, só mostra a janela errada.
- Filtros com path no Windows: `lut3d=file='C\:/…'` (aspas para o parser do grafo, barra para o de opções) — use
  `vetools.filter_path()` / `ve_fpath`.
- Sem decodificação por hardware de HEVC 4:2:2 10-bit em GPUs NVIDIA Ampere (RTX 30): decode em software, ≈10 fps em 4K.
  Grave o master graduado uma vez (`bake`) e corte dele.
- Passe `-nostdin` ao ffmpeg em shells não interativos (os scripts já passam).

## GPU
- Não rode WhisperX na GPU e um encode NVENC ao mesmo tempo: um encode de 3 s ficou parado 5 min enquanto o
  `large-v3` transcrevia; o mesmo comando levou 1,2 s com a GPU livre.

## Windows (Git Bash)
- `subprocess.run(["bash", ...])` de um python nativo chama o launcher do WSL (exit 127): use `vetools.bash()`
  (Git Bash por caminho completo).
- `$TEMP` aparece como `/tmp` dentro do Git Bash; um python/ffmpeg nativo não entende. Converta com `cygpath -m`.
- Heredoc com barras invertidas é mutilado (`\b` vira backspace): escreva arquivos com a ferramenta Write.
- `cd X && …` composto às vezes não é respeitado pelo agente: use caminhos absolutos e `git -C`.
- `cmd | tail` em segundo plano devolve exit 0 mesmo se `cmd` falhou: leia a saída.
- `core.autocrlf=true` + checkout transformaria os shebangs em CRLF: o `.gitattributes` força LF; use também
  `git config core.filemode false` (NTFS não tem bit de execução).

## HyperFrames
- Sempre `npx hyperframes@0.8.40` — nunca a versão flutuante; um bump muda como um gráfico renderiza.
- `npx hyperframes skills update` clona o `main` do GitHub, não a 0.8.40: as skills deste repo já são as da 0.8.40;
  não atualize por cima.
- Composição determinística: nada de `Math.random`/`Date.now`; use o `hash()` do template.
- Rode `npx hyperframes@0.8.40 check <comp>` antes de renderizar.

## Editor (timeline .otio do vídeo longo)
- O projeto/sequência no editor precisa estar na mesma taxa de quadros da câmera (timeline e reprodução), senão o
  áudio toca picotado e parece export quebrado.
- iPhone `.MOV` é VFR: o ffprobe diz 29.97 e o editor pode ingerir a 30.00. A taxa que o editor mostra depois do
  import é a que vale.
- Um erro uniforme de 1.001 em todas as durações = modelo de frame rate errado: refaça o projeto na taxa certa, nunca
  empurre quadros um a um.
