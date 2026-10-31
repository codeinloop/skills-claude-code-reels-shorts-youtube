# Prompt de instalação

Como usar numa máquina nova:

1. Instale o **Git** e o **Claude Code** (o resto o prompt instala).
2. Clone o repositório e abra o Claude Code dentro dele:
   ```
   git clone git@gitlab.com:codeinloop/video-editor-workflow.git
   cd video-editor-workflow
   claude
   ```
3. Cole o prompt abaixo (tudo dentro do bloco). Tenha à mão um clipe curto de teste (30 a 90 s de alguém falando
   para a câmera) para o teste de ponta a ponta no final.

O Claude vai pedir confirmação antes de instalar qualquer coisa no sistema. A primeira transcrição baixa o modelo
`large-v3` do WhisperX (3 a 5 GB) e o venv com CUDA tem uns 6 GB: reserve uns 15 GB livres.

---

```text
Você está num repositório de edição de vídeo com Claude Code (WhisperX + ffmpeg + HyperFrames 0.8.40; o vídeo
longo sai como timeline .otio para um editor de vídeo). Quero que você instale e valide este workflow NESTA máquina,
do zero, e no fim me entregue um relatório. Trabalhe em fases, mostrando o que encontrou em cada uma.

Antes de tudo, leia: CLAUDE.md, README.md, .claude/skills/editing-video-job/SKILL.md e
.claude/skills/editing-video-job/references/armadilhas.md.

Regras para a instalação inteira:
- Peça minha confirmação antes de instalar ou alterar qualquer coisa fora desta pasta (pacotes do sistema, variáveis
  de ambiente, configurações globais). Dentro de ~/.cache/video-editor/ e desta pasta pode seguir.
- Nada específico de máquina dentro dos scripts: detecção de ffmpeg/encoder/venv/bash fica em scripts/vetools.py e
  scripts/_env.sh. Se algo não for detectado, prefira as variáveis VE_FFMPEG / VE_FFPROBE / VE_HWENC; só mude
  vetools.py/_env.sh se for uma correção genérica (que valeria para outras máquinas), e me diga o que mudou.
- Não rode `npx hyperframes skills update`: as skills em .claude/skills são as da 0.8.40, que é a versão fixada.
- Sempre `npx --yes hyperframes@0.8.40`, nunca sem versão.
- Mídia nunca entra no git.
- No Windows, o Bash é Git Bash: caminhos absolutos, `cygpath -m` para passar caminhos a programas nativos, e a
  ferramenta Write em vez de heredoc para arquivos com barra invertida.

FASE 1 — Diagnóstico
Descubra SO e versão, CPU, RAM, espaço livre em disco, GPU (nvidia-smi, se existir; no Mac, o chip), e o que já está
instalado: git, ffmpeg/ffprobe (versão e se tem hevc_nvenc / hevc_videotoolbox / libx265), node (precisa 22+), uv,
python 3.11, Git Bash (Windows). Mostre uma tabela e a lista do que falta. Pergunte: (a) se a câmera grava em Apple
Log (decide o venv de cor), (b) qual editor de vídeo vou usar no vídeo longo, se for usar (só para registro: a
integração é o arquivo .otio, sem script nem MCP), (c) se existe uma pasta de entrega para os shorts (vira
VE_FINAL_DIR).

FASE 2 — Dependências do sistema (com minha confirmação)
- Windows: winget (ou chocolatey se já existir) para ffmpeg (build completo, com nvenc), Node.js LTS 22+, uv
  (astral-sh.uv) e Git for Windows. Depois rode `git config core.filemode false` neste repo e confirme que
  `git config core.autocrlf` não vai converter os scripts (o .gitattributes força LF). Defina a variável de usuário
  PYTHONUTF8=1 (sem ela o Python do Windows usa cp1252 e quebra acentos na saída dos scripts).
- macOS: Homebrew → `brew install ffmpeg node uv`.
- Linux: ffmpeg do gerenciador de pacotes (com nvenc se houver NVIDIA), Node 22 (NodeSource ou nvm), uv pelo
  instalador oficial.
Abra um shell novo (ou ajuste o PATH da sessão) e confirme as versões.

FASE 3 — Venv do WhisperX (~/.cache/video-editor/whisperx-venv, Python 3.11)
- Com GPU NVIDIA (Windows ou Linux): instale exatamente o lock, sem resolver dependências:
    uv venv --python 3.11 ~/.cache/video-editor/whisperx-venv
    uv pip install --python <python do venv> --no-deps -r requirements/whisperx-cuda-lock.txt
        --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
  (o python do venv é Scripts/python.exe no Windows e bin/python no resto). Confirme
  `torch.cuda.is_available()` = True. Se o driver NVIDIA for antigo demais para CUDA 12.8, me diga a versão do
  driver e pare para decidirmos.
- Mac (Apple Silicon) ou sem GPU NVIDIA: `uv pip install whisperx==3.8.6 torch==2.8.0 torchaudio==2.8.0` e use CPU
  (int8). Não use MPS: falha em silêncio com resultado errado.
- Teste `import whisperx, torch, numpy` com o python do venv.

FASE 4 — Cor (só se a câmera for Apple Log)
- uv venv --python 3.11 ~/.cache/video-editor/ocio-venv e instale requirements/ocio.txt.
- Gere a LUT base: <python do ocio-venv> scripts/make_applelog2_lut.py luts/applelog2_to_709_aces2.cube

FASE 5 — HyperFrames
- `npx --yes hyperframes@0.8.40 doctor` precisa ficar verde em ffmpeg/ffprobe/Chrome. whisper-cpp, Kokoro, MusicGen e
  Docker podem ficar faltando: não usamos.

FASE 6 — Teste de ponta a ponta (peça o caminho do meu clipe de teste)
1. bash scripts/new_job.sh <clipe> teste-instalacao
2. Confira a rotação do clipe (ffprobe stream_side_data=rotation).
3. <python do whisperx-venv> scripts/transcribe.py teste-instalacao  (anote quanto tempo levou para quantos segundos
   de áudio) e python scripts/transcript_txt.py teste-instalacao
4. python scripts/use_template.py teste-instalacao short; edite o SEQ em projects/teste-instalacao/social/
   build_social.py com as 2 ou 3 primeiras frases completas do clipe (índices de transcricao_com_tempos.txt) e o
   texto do hook.
5. build_social.py bake (se houver LUT), plan, base; depois
   PYTHONPATH=scripts <python do whisperx-venv> scripts/verify_cut.py teste-instalacao  → tem que bater.
6. build_social.py comp; npx --yes hyperframes@0.8.40 check projects/teste-instalacao/social/comp; build_social.py
   preview. Extraia 2 quadros da prévia (um no gancho, um com legenda), olhe-os e me mostre.
7. Se o clipe for paisagem, confira se o recorte 9:16 pegou o rosto (CROP_CX).
8. Teste também o caminho do vídeo longo até o OTIO: python scripts/use_template.py teste-instalacao long, um KEEP
   com 2 blocos, rode o plan_cuts.py (venv do whisperx) e python scripts/build_otio.py teste-instalacao --camera
   <master ou raw relativo ao job> --screen <o mesmo> --out timeline/teste.otio --name "Teste";
   python scripts/otio_check.py no resultado. Se eu tiver um editor de vídeo, me diga para importar o .otio
   (projeto com a mesma taxa de quadros da câmera) e confirmar.
9. Depois de eu aprovar, apague projects/teste-instalacao (nada dele vai para o git).

FASE 7 — Registro
- Crie CLAUDE.local.md a partir de CLAUDE.local.md.example com os fatos VERIFICADOS desta máquina (versões, GPU,
  encoder, device do WhisperX e velocidade medida, editor de vídeo, VE_FINAL_DIR) e cada problema encontrado com a solução.
- Se a detecção automática precisou de override, configure a variável (VE_FFMPEG etc.) do jeito persistente da
  plataforma, com minha confirmação, e registre no CLAUDE.local.md.
- Rode python scripts/doctor.py (completo) e me entregue: a tabela final do doctor, o que foi instalado, o que ficou
  de fora e por quê, e os próximos passos para editar o primeiro vídeo de verdade.
```
