# Installation prompt

How to use it on a new machine:

1. Install **Git** and **Claude Code** (the prompt installs the rest).
2. Clone the repository and open Claude Code inside it:
   ```
   git clone https://gitlab.com/codeinloop/ferramentas/skills-claude-code-reels-shorts-youtube.git
   cd skills-claude-code-reels-shorts-youtube
   claude
   ```
3. Paste the prompt below (everything inside the block). Keep a short test clip at hand (30 to 90 s of someone talking
   to the camera) for the end-to-end test at the end.

Claude asks before installing anything on the system. The first transcription downloads the WhisperX `large-v3` model
(3 to 5 GB) and the CUDA venv takes about 6 GB. A 4K render uses a few GB of temp files: keep about 25 GB free.

The prompt is in English; Claude answers in the language you write to it in.

---

```text
You are in a video editing repository driven by Claude Code (WhisperX + ffmpeg + HyperFrames 0.8.40). It has four
parts: common/ (intake, transcription, color, cut and checks), short/ (9:16 Stories and Reels), long/ (YouTube video
and talk) and animation/ (HyperFrames, themes, cartoon explainer, covers). I want you to install and validate this
workflow on THIS machine, from scratch, and give me a report at the end. Work in phases, showing what you found in
each one. Answer me in the language I write to you in.

First of all, read: CLAUDE.md, README.md, .claude/skills/edit-video/SKILL.md and
.claude/skills/edit-video/references/pitfalls.md.

Rules for the whole installation:
- Ask me before installing or changing anything outside this folder (system packages, environment variables, global
  settings). Inside ~/.cache/video-editor/ and this folder you may go ahead.
- Nothing machine-specific inside the scripts: ffmpeg/encoder/venv/bash detection lives in common/vetools.py and
  common/_env.sh. If something is not detected, prefer the VE_FFMPEG / VE_FFPROBE / VE_HWENC variables; only change
  vetools.py/_env.sh for a generic fix (one that would hold on other machines), and tell me what changed.
- Modules run from the repo root as `python -m <part>.<module>`; the .sh files with `bash common/x.sh`.
- Do not run `npx hyperframes skills update`: the skills in .claude/skills are the 0.8.40 ones, the pinned version.
- Always `npx --yes hyperframes@0.8.40`, never without a version.
- Media never goes into git.
- On Windows, Bash is Git Bash: absolute paths, `cygpath -m` to pass paths to native programs, and the Write tool
  instead of a heredoc for files with backslashes.

PHASE 1 - Diagnosis
Find the OS and version, CPU, RAM, free disk space, GPU (nvidia-smi if present; on a Mac, the chip), and what is
already installed: git, ffmpeg/ffprobe (version and whether it has hevc_nvenc / hevc_videotoolbox / libx265), node
(needs 22+), npm, uv, python 3.11, Git Bash (Windows). Show a table and the list of what is missing. Ask me: (a) whether
the camera records in Log (Apple Log 2 decides the color venv), (b) which products I will make (Stories, Reels, long
video, talk, cartoon), (c) which visual theme I want as default (animation/themes: neutral, or my own based on it).

PHASE 2 - System dependencies (with my confirmation)
- Windows: winget (or chocolatey if already there) for ffmpeg (full build, with nvenc), Node.js LTS 22+, uv
  (astral-sh.uv) and Git for Windows. Then run `git config core.filemode false` in this repo and confirm that
  `git config core.autocrlf` will not convert the scripts (.gitattributes forces LF). Set the user variable
  PYTHONUTF8=1 (without it Windows Python uses cp1252 and breaks accented characters in the scripts' output).
- macOS: Homebrew, then `brew install ffmpeg node uv`.
- Linux: ffmpeg from the package manager (with nvenc if there is an NVIDIA GPU), Node 22 (NodeSource or nvm), uv from
  the official installer.
Open a new shell (or fix the session PATH) and confirm the versions.

PHASE 3 - WhisperX venv (~/.cache/video-editor/whisperx-venv, Python 3.11)
- With an NVIDIA GPU (Windows or Linux): install exactly the lock, without resolving dependencies:
    uv venv --python 3.11 ~/.cache/video-editor/whisperx-venv
    uv pip install --python <venv python> --no-deps -r requirements/whisperx-cuda-lock.txt
        --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
  (the venv python is Scripts/python.exe on Windows and bin/python elsewhere). Confirm
  `torch.cuda.is_available()` = True. If the NVIDIA driver is too old for CUDA 12.8, tell me the driver version and
  stop so we can decide.
- Mac (Apple Silicon) or no NVIDIA GPU: `uv pip install whisperx==3.8.6 torch==2.8.0 torchaudio==2.8.0` and use CPU
  (int8). Do not use MPS: it fails silently with wrong results.
- Extras in the same venv (face, skin, talk):
    uv pip install --python <venv python> --no-deps -r requirements/extras.txt
  Confirm `import cv2; cv2.CascadeClassifier` (opencv 5.x from PyPI lacks it; hence the pinned version).
- Test `import whisperx, torch, numpy, cv2` with the venv python.

PHASE 4 - Color (only if the camera is Apple Log)
- uv venv --python 3.11 ~/.cache/video-editor/ocio-venv and install requirements/ocio.txt.
- Build the base LUT (from the repo root): <ocio-venv python> -m common.make_applelog2_lut luts/applelog2_to_709_aces2.cube

PHASE 5 - HyperFrames
- `npx --yes hyperframes@0.8.40 doctor` must be green on ffmpeg/ffprobe/Chrome. whisper-cpp, Kokoro, MusicGen and
  Docker may stay missing: we do not use them.
- GSAP is not in the repo: the first composition downloads `gsap@3.15.0` from npm into ~/.cache/video-editor (needs
  npm).

PHASE 6 - End-to-end test (ask me for the path of my test clip)
Follow the edit-video and short-video skills. Use <whisperx-venv python> as PY.
1. $PY -m common.new_job test-install <clip> --product stories --product reels --transcribe
   (note how long the transcription took for how many seconds of audio, and what new_job said about rotation and
   audio delay).
2. Read transcript/transcript_with_times.txt and write the "seq" of stories/cut.json with the first 2 or 3 complete
   sentences (indexes #N). Copy the same seq into reels/cut.json. If it is Apple Log, put the base LUT in the "lut"
   field of both and run $PY -m common.cut test-install --cut stories bake.
3. $PY -m common.retake_scan test-install --cut stories --run; deal with what it reports.
4. Stories: $PY -m short.stories test-install base; $PY -m common.verify_cut test-install --cut stories
   (it must match); $PY -m short.stories test-install preview.
5. Reels: in reels/effects.py add 2 events (one bpill and one big) on words of the seq; then
   $PY -m short.reels test-install base | face | comp | check | render --draft. Extract 2 frames from the draft (one
   with a card, one with a caption), look at them and show me: nothing on the face, nothing outside the margin.
6. 4K render of the Reels (render, without --draft); note the time per minute of video.
7. If I make long videos, talks or cartoons, also run the short test from the long-video / animation skill.
8. Once I approve, delete projects/test-install (nothing of it goes into git).

PHASE 7 - Record
- Create CLAUDE.local.md from CLAUDE.local.md.example with the VERIFIED facts of this machine (versions, GPU,
  encoder, WhisperX device and measured speed, 4K render time, default theme, delivery folders) and every problem
  found with its fix.
- If the automatic detection needed an override, set the variable (VE_FFMPEG etc.) the persistent way for the
  platform, with my confirmation, and record it in CLAUDE.local.md.
- Run python -m common.doctor (full) and give me: the final doctor table, what was installed, what was left out and
  why, and the next steps to edit the first real video.
```
