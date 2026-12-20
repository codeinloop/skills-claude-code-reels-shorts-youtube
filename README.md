# Claude Code Skills for Reels, Shorts and YouTube

**English** · [Português (Brasil)](README.pt-BR.md)

A video editing workflow driven by **Claude Code**: project skills plus Python tools that turn a raw camera clip into
**Instagram Reels, TikTok, YouTube Shorts, Instagram Stories and long YouTube videos**, delivered in 4K. You hand over
the raw clip and talk; Claude transcribes it with WhisperX, writes the cut, checks it word by word, builds the visual
layer in HyperFrames (HTML + GSAP) and renders with ffmpeg. There is no video editor in the loop.

What one recording can become:

| Product | Format | What it has |
|---|---|---|
| **Stories** | 9:16, parts of up to 59.5 s | only the talk: mistakes and retakes cut, good color, nothing on top |
| **Reels / TikTok / Shorts** | 9:16 | dynamic cuts, word-by-word captions, zoom on cuts, cards and panels, sound effects and music with ducking |
| **Cartoon explainer** | 9:16 | a band with the thesis, split / drawing / camera shots, animated SVG scenes, titles built from the spoken words |
| **Narration only** | 9:16 | the whole video animated over a recorded narration (no synthetic voice) |
| **Long video (YouTube)** | 16:9 | camera with alternating zoom, screen recording with a round PIP, slide + camera, chapter cards, support animations on what is said, `.srt` and chapters |
| **Talk** | 16:9 | one fixed camera at the back of the room becomes several framings; slide changes and people walking past the lens are handled |
| **Covers** | 9:16 | three covers per video (catchy, SEO, neutral) from a frame of the video itself, or from a scene when there is no face |

What makes it work is not a prompt, it is verification. The cut is written as ranges of words, every edge is snapped
to the real silence in the audio, suspicious windows are transcribed again to find restarts that WhisperX swallows,
and the assembled base is transcribed once more and compared word by word with what should have stayed. Only then
does anything render.

Built and tested on **Windows 11 with an NVIDIA GPU** (Git Bash, NVENC, WhisperX on CUDA). `common/vetools.py` also
handles **macOS** (VideoToolbox, WhisperX on CPU) and **Linux**; everything that changes between machines lives in
`common/vetools.py` and `common/_env.sh`.

## Installation

**Use the prompt**: follow [`INSTALL_PROMPT.md`](INSTALL_PROMPT.md). Clone the repo, open Claude Code in the folder
and paste the prompt. Claude checks the machine, installs what is missing (asking first), creates the venvs, runs an
end-to-end test with one of your clips and records the machine facts in `CLAUDE.local.md`.

To check the environment at any time (any Python 3 works):

```
python -m common.doctor          # full (includes npx hyperframes@0.8.40 doctor)
python -m common.doctor --quick  # without the npx checks
```

<details>
<summary>Manual installation (what the prompt does)</summary>

| Component | Windows | macOS | Used for |
|---|---|---|---|
| Git + Git Bash | Git for Windows | (system) | repo and `.sh` scripts |
| ffmpeg/ffprobe | `winget install Gyan.FFmpeg` or `choco install ffmpeg` | `brew install ffmpeg` | everything |
| Node 22+ | `winget install OpenJS.NodeJS.LTS` | `brew install node` | HyperFrames (`npx`) and GSAP |
| Chrome | installed | installed | HyperFrames render, covers |
| uv | `winget install astral-sh.uv` | `brew install uv` | Python 3.11 venvs |
| WhisperX venv | CUDA lock (below) | `whisperx==3.8.6 torch==2.8.0 torchaudio==2.8.0` (CPU) | transcription and checks |
| OpenCV in the same venv | `requirements/extras.txt` | same | face, skin, talk |
| OCIO venv | `requirements/ocio.txt` | same | Apple Log LUT (optional) |

```
uv venv --python 3.11 ~/.cache/video-editor/whisperx-venv
# NVIDIA GPU (Windows/Linux): exactly the verified set, no dependency resolution
uv pip install --python ~/.cache/video-editor/whisperx-venv/Scripts/python.exe --no-deps \
  -r requirements/whisperx-cuda-lock.txt \
  --extra-index-url https://download.pytorch.org/whl/cu128 --index-strategy unsafe-best-match
uv pip install --python ~/.cache/video-editor/whisperx-venv/Scripts/python.exe --no-deps -r requirements/extras.txt

uv venv --python 3.11 ~/.cache/video-editor/ocio-venv
uv pip install --python ~/.cache/video-editor/ocio-venv/Scripts/python.exe -r requirements/ocio.txt
~/.cache/video-editor/ocio-venv/Scripts/python.exe -m common.make_applelog2_lut luts/applelog2_to_709_aces2.cube

npx --yes hyperframes@0.8.40 doctor
git config core.filemode false   # Windows
```
(On macOS/Linux the venv python is `bin/python`.)
</details>

## How to use it

The normal way is to talk to Claude Code inside this folder. The skills in `.claude/skills/` carry the steps and the
rules, so you do not need to remember commands. Example requests:

- *"New job: `D:\recordings\A001_C017.mov`, topic: cheap website hosting. I want Stories and a Reels."*
- *"In the Reels, open with the question from the question box and show a panel when I list the three sites."*
- *"Make this cut in the cartoon explainer style, with the codeinloop theme."*
- *"YouTube video for this job: the screen recording is `D:\obs\2026-11-02.mkv`. Screen with PIP during the demos and
  an animation on every explanation."*
- *"Edit the talk: fixed camera at the back, cut the questions at the end."*
- *"Make the three covers and the posting copy."*

What to expect in every job:

1. **Intake** (skill `edit-video`): the raw clip goes to `projects/<job>/raw/` (copy or link; the original is never
   moved), with a reading of the file: rotation, audio delay, ISO and white balance when the camera records them.
2. **Transcription** with per-word timing, plus the text with word indexes for writing the cut.
3. **Color** (Log cameras): three candidate LUTs side by side and the skin measured in numbers; you pick one. The graded
   camera is baked once and every product cuts from it.
4. **Cut** in `<product>/cut.json`: what stays, what goes, the last good take of each idea. Claude proposes; you
   approve.
5. **Verification**: edges in silence, suspicious windows transcribed again, assembled base compared word by word.
6. **Visual layer** (Reels, cartoon, long video) with a layout guard: nothing on the face, nothing outside the safe
   margin; the render is blocked if anything leaks.
7. A small **preview** to check on the phone, then the **4K delivery** at −14 LUFS.

<details>
<summary>The same steps by hand</summary>

```
PY=~/.cache/video-editor/whisperx-venv/Scripts/python.exe     # bin/python on macOS/Linux

# intake and transcription (common)
$PY -m common.new_job my-job /path/CLIP.mov --product stories --product reels --transcribe
#   write the "seq" of projects/my-job/<product>/cut.json from transcript/transcript_with_times.txt
$PY -m common.cut my-job --cut stories plan         # pieces, parts and timings
$PY -m common.cut my-job --cut stories bake         # graded camera, once (with "lut" in cut.json)
$PY -m common.gpu_lock --name me -- $PY -m common.retake_scan my-job --cut stories --run

# Stories
$PY -m short.stories my-job base
$PY -m common.gpu_lock --name me -- $PY -m common.verify_cut my-job --cut stories
$PY -m short.stories my-job preview

# Reels (events in projects/my-job/reels/effects.py)
$PY -m short.reels my-job base
$PY -m common.verify_cut my-job --cut reels
$PY -m short.reels my-job face
$PY -m short.reels my-job comp
$PY -m short.reels my-job check                      # layout guard: face clear, everything inside the margin
$PY -m common.gpu_lock --name me -- $PY -m short.reels my-job render
$PY -m short.reels my-job preview

# cartoon explainer (projects/my-job/cartoon/cartoon.py and scenes.js, created by new_job --product cartoon)
$PY projects/my-job/cartoon/cartoon.py base | face | wide | comp | check | snaps | render | preview
$PY -m animation.cartoon.checklist my-job            # checklist before the 4K render
$PY -m animation.covers my-job

# long video (projects/my-job/long/assembly.py)
$PY -m long.sync_screen my-job --camera raw/CAM.mov --screen raw/SCREEN.mkv
$PY -m long.assemble my-job plan | faces | base | sheet | script | check | gfx | final | contact | subs | preview

# talk (projects/my-job/talk/talk.py)
$PY -m long.talk my-job frames | track | ocl | passes | plan | sheet | base | master | preview
```
Every module documents its own usage in the docstring at the top. The full step by step is in the skills.
</details>

## Layout

```
common/                       what every product uses
  vetools.py, _env.sh          everything machine-specific (ffmpeg, encoder, venvs, bash, path escaping)
  new_job.py                   new job: folders, raw clip, file reading, a cut per product, transcription
  transcribe.py, whisper.py    WhisperX (whole file and in-process)
  cut.py                       the cut model: cut.json -> pieces -> joined base, parts, bake, contact sheets
  cut_audit.py                 edges snapped to the real audio
  retake_scan.py, retranscribe_window.py, stumble_scan.py, suggest_retakes.py   restarts WhisperX hides
  verify_cut.py, window_verify.py   the base and the delivery compared word by word
  bake_grade.sh, color_stills.sh, make_applelog2_lut.py, skin_measure.py          color
  face_track.py, face_track_wide.py   head box per frame
  gpu_lock.py                  GPU queue across sessions
  doctor.py                    machine check
short/                        vertical 9:16
  stories.py                   cut only, parts <= 59.5 s
  reels.py, reels_template.html   cards, captions, zoom, sounds, layout guard
  job_templates/               starting cut.json and effects.py
long/                         horizontal 16:9
  assemble.py, support.py      YouTube video built from layouts, with support animations
  talk/                        fixed camera at the back of the room
  sync_screen.py, make_screen_sync.py, screen_activity.py   screen recording synced to the camera by audio
  build_otio.py, otio_check.py, timeline_words.py, words_to_srt.py, chapters.py, ...   optional editor path (OTIO)
  job_templates/               long and talk
animation/                    visual layer
  theme.py, themes/            swappable theme (colors, fonts, brand); free fonts in themes/_fonts
  hf.py                        HyperFrames 0.8.40: prepare, check, snapshot, 4K render, master, preview
  sounds.py                    sound effects by name
  cartoon/                     cartoon explainer kit, job template and checklist
  support/                     support animations for the long video
  covers.py, narration.py      covers; narration-only video
  styles/                      style catalog and analysis of a reference video
.claude/skills/               project skills (loaded when Claude Code opens here)
  edit-video/                  intake: job, transcription, color, cut, verification, pitfalls
  short-video/, long-video/, animation/   one per area
  hyperframes*/, media-use/, talking-head-recut/   HyperFrames 0.8.40 skills and sound library
requirements/                 WhisperX venv lock (CUDA), extras (OpenCV), OCIO
projects/<job>/               one job per video (out of git, except the decisions you choose to version)
luts/                         generated LUTs (out of git)
CLAUDE.md                     project instructions for Claude
CLAUDE.local.md               facts about this machine (out of git; template in CLAUDE.local.md.example)
INSTALL_PROMPT.md             installation prompt
```

## Themes

No template has a color or a font in its code: everything comes from `animation/themes/<name>.json` (colors, fonts,
channel name, handle, music, brand sounds). Two ship with the repo: `neutral` (default) and `codeinloop` (an example
channel theme). For your own, copy one, change the colors and fonts and use `--theme <name>`, `VE_THEME=<name>` or
`"theme"` in `job.json`. Free fonts live in `animation/themes/_fonts/`; a commercial font of yours goes in as
`*.local.ttf`, out of git.

## Language

Code, folders, files, keys and commands are in English. The skills, code comments and messages printed by the tools
are in Brazilian Portuguese, and transcription is forced to `pt` by default (`python -m common.transcribe <job>
--language en` changes it). Claude Code follows the skills whichever language you talk to it in.

## Checking this repository

- [ ] `INSTALL_PROMPT.md` runs from start to end on a clean machine and `python -m common.doctor` ends with "Tudo pronto."
- [ ] The phase 6 end-to-end test produces Stories and Reels, and `verify_cut` matches word by word.
- [ ] The Reels `check` says "layout ok" and the draft frames have nothing on the face.
- [ ] Opening Claude Code in the folder, `/skills` lists `edit-video`, `short-video`, `long-video`, `animation` and the
      `hyperframes*` skills.
- [ ] Nothing personal: no names, paths from another machine or media in the history (`git log --stat`).

## Troubleshooting

| Symptom | Likely cause | What to do |
|---|---|---|
| NVENC encode or render stuck with no progress | WhisperX using the GPU at the same time | one task at a time: `python -m common.gpu_lock -- ...` |
| Word clipped or phrase repeated | WhisperX timing inside the word, or a swallowed restart | `retake_scan --run`, `start`/`end`/`word_fix` in `cut.json`, `verify_cut` again |
| Every cut lands early | the raw audio starts after the video | `new_job --transcribe` fixes it; check the delay it prints |
| Wrong crop on a portrait clip | `rotation=-90` ignored | in portrait the whole frame is already 9:16: no crop |
| `LAYOUT ...` and render blocked | card on the face or outside the margin | move the event or the scene; do not turn the guard off |
| 4K render refuses to start for lack of disk | disk capture keeps raw RGBA frames | `HF_CAPTURE_PARALLEL_STREAM=true` (`animation/hf.py` sets it) and `VE_TMP` on a disk with room |
| Render killed for lack of RAM | too many capture browsers | `VE_HF_WORKERS=3` |
| Washed-out colors in a player after the bake | bt709 tags missing from the bitstream | keep the `-bsf:v *_metadata` filters in the scripts |
| `exit 127` when Python calls a `.sh` on Windows | `bash` resolved to WSL | use `vetools.bash()` (Git Bash by path) |
| A skill mentions a command the CLI lacks | skills from `main` installed on top | restore `.claude/skills` from git; never `skills update` |

More in `.claude/skills/edit-video/references/pitfalls.md`.

## Credits and licenses

Code in this repository: MIT license, see [`LICENSE`](LICENSE). Third-party components (HyperFrames skills,
talking-head-recut, sound effects, fonts) keep their own licenses, and GSAP is downloaded from npm on your machine: see
[`THIRD_PARTY.md`](THIRD_PARTY.md).
