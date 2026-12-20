# Armadilhas já vistas (e como evitar)

## Transcrição e corte
- WhisperX cola um retake abandonado na palavra seguinte: uma palavra de 2–4 s escondia uma frase inteira repetida.
  `python -m common.retake_scan <job> --cut <product> --run` antes da base, `python -m common.verify_cut` depois.
- O `verify_cut` usa o mesmo modelo da transcrição: o que ele não ouviu na passada inteira ele também não ouve na base.
  Janelas curtas (1,5–3 s) acham o que uma de 6 s esconde; por isso o `retake_scan` existe.
- O áudio da câmera pode começar 0–90 ms depois do vídeo (`start_time` do stream de áudio). Sem compensar, todo corte
  cai alguns quadros cedo. O `new_job --transcribe` mede e corrige; num words.json feito à mão, confira.
  (O `cam_709.mov` com áudio 20 ms antes é o priming do AAC: ignore.)
- Um início de palavra puxado para dentro da anterior (`word_fix` com o começo cedo demais) faz o arredondamento para
  quadro cair na palavra anterior: ponha o início um pouco DEPOIS do ataque real e deixe o `cut_audit` achar o silêncio.
- O olhar para fora do quadro antes de um assunto (ler a pauta) fica no FIM de um pedaço, em silêncio: corte no fim real
  da fala, nunca no fim do segmento do WhisperX.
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
  `large-v3` transcrevia; o mesmo comando levou 1,2 s com a GPU livre. Dois WhisperX ao mesmo tempo (duas sessões)
  também travam. `vetools.gpu_jobs()` acha os outros pela linha de comando (no Windows o `nvidia-smi` lista todo app de
  desktop e não ajuda); `python -m common.gpu_lock --name x -- <cmd>` enfileira.

## Rosto e enquadramento
- Clipe gravado em pé chega 3840x2160 com `rotation=-90`: o ffmpeg gira sozinho e o quadro inteiro já é 9:16.
  Miniatura feita com `scale=480:270` sai achatada e engana o enquadramento.
- `opencv-python` 5.x do PyPI não traz `cv2.CascadeClassifier`: use o 4.14 de `requirements/extras.txt`.
- O detector de rosto (Haar) pega mão e estampa de camisa: `face_series` descarta caixa fora da mediana e usa o pior
  queixo em ±0,5 s. Confira sempre a folha `face_sheet.jpg`.

## Cor
- Nunca copie a LUT de outra sessão sem medir a pele (`python -m common.skin_measure`): a exposição que ficou boa numa
  noite deixou o rosto pálido numa gravação mais clara.

## Windows (Git Bash)
- Nunca passe um caminho de rede `\\servidor\...` para os scripts nem crie link para ele: mapeie uma letra de drive.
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
- 4K vertical: a captura padrão em disco guarda cada quadro RGBA cru (33 MB): um Reels de 2 min pediria 116 GB e o
  render nem começa. `animation.hf.render` liga `HF_CAPTURE_PARALLEL_STREAM=true` e põe os temporários em `VE_TMP`.
- Render morto por falta de memória: `VE_HF_WORKERS=3` (menos Chrome capturando), uns 4–5 min por minuto de 4K.
- GSAP com `opacity` só no "from" de um `fromTo` fica invisível depois da passada de timeline do HyperFrames: use
  `tl.set` para visibilidade. Para depurar um quadro: seek(fim) → seek(0) → seek(t).
- `h264_nvenc` não grava primaries/transfer: o `master` reescreve bt709 no bitstream e devolve a mixagem a -14 LUFS.
- O GSAP não é redistribuído aqui: `animation.hf.gsap_dist()` baixa do npm (`npm pack gsap@3.15.0`) na primeira vez.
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
