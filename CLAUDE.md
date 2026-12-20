# Video editing system: notes for Claude

Raw clip → WhisperX transcript with per-word timing → **cut written in `cut.json`** (ranges of word indexes) → cuts
snapped to the real audio → joined base → **word-by-word verification** → visual layer in HyperFrames (HTML + GSAP) →
4K delivery. No video editor; an `.otio` for anyone who wants to finish in an editor is optional.

**Start with the `edit-video` skill** (`.claude/skills/edit-video/`): job intake, transcription, color and cut. Then the
product skill: `short-video` (Stories and Reels), `long-video` (16:9 YouTube and talk), `animation` (cartoon explainer,
narration-only video, covers, styles). Known pitfalls are in `.claude/skills/edit-video/references/pitfalls.md`.

The skills, code comments and console messages are in Brazilian Portuguese; names, files, keys and commands are in
English. Answer the user in the language they write in.

## Code: four folders

| Folder | What it has | Skill |
|---|---|---|
| `common/` | what every product uses: per-machine tools, new job, transcription, color, the cut model, checks, face, GPU queue, doctor | `edit-video` |
| `short/` | vertical 9:16: Stories (cut only, parts ≤ 59.5 s) and Reels (cards, captions, zoom, sounds) | `short-video` |
| `long/` | horizontal 16:9: YouTube video built from layouts, fixed-camera talk, optional OTIO path | `long-video` |
| `animation/` | swappable theme, HyperFrames, sounds, cartoon explainer kit, support animations, covers, narration, styles | `animation` |

Everything runs **from the repo root** as a module: `python -m common.new_job …`, `python -m short.reels …`. The `.sh`
files are bash: `bash common/bake_grade.sh …` (Git Bash on Windows). Every module has its usage in the docstring at the
top; not all of them accept `-h`, read the docstring.

## This machine

Facts about this machine (OS, GPU, encoder, venvs, render times, delivery folders) live in **`CLAUDE.local.md`** (out
of git; template in `CLAUDE.local.md.example`, filled in by `INSTALL_PROMPT.md`). To check the environment:
`python -m common.doctor` (or `--quick`).

Everything machine-specific lives in **one place**: `common/vetools.py` (Python) and `common/_env.sh` (bash) resolve
ffmpeg/ffprobe, the venv python (`bin/python` or `Scripts/python.exe`), the hardware encoder (`videotoolbox` /
`nvenc` / `sw`), the right bash on Windows and path escaping inside ffmpeg filters. Never write an absolute path, a
venv python or a fixed encoder into a script.

Variables that drive the detection: `VE_FFMPEG`, `VE_FFPROBE`, `VE_HWENC`, `VE_TMP` (render temp files; default
`~/.cache/video-editor/tmp`), `VE_THEME`, `VE_HF_WORKERS` (fewer capture browsers when RAM is short), `VE_CV2_PY` (a
python with OpenCV, if not the WhisperX venv one), `VE_CHROME` (covers), `VE_GPU_LOCK`.

Venvs: `~/.cache/video-editor/whisperx-venv` (Python 3.11, whisperx 3.8.6, `large-v3`, CUDA float16 with an NVIDIA
GPU, CPU int8 without; plus OpenCV from `requirements/extras.txt`) and `~/.cache/video-editor/ocio-venv`
(OpenColorIO, only for the Apple Log LUT). Almost everything runs with the WhisperX venv python (`$PY`): numpy, OpenCV
and in-process WhisperX.

## A job

```
projects/<job>/                named after the CONTENT, kebab-case; created by python -m common.new_job
  job.json                     created, origin, raw, theme
  raw/                         the raw clip (copy or link; the original is never moved or changed)
  transcript/                  words.json (WhisperX), audio.wav, transcript_with_times.txt
  media/cam_709.mov            the camera graded once (bake); every product cuts from it
  <product>/cut.json           the talk that stays: stories, reels, cartoon, long, talk
  <product>/build/             everything generated (out of git)
```

`cut.json` (`common/cut.py` documents every key): `seq` with entries `{"id", "w": [first, last]}` (indexes into
`words.json`), `span` for a stretch with no speech, `gap`/`tail`/`start`/`end` per entry; `word_fix` corrects one
word's timing; `gap`, `pad_in`, `join`, `sil_db` set the pace (Stories 0.5 / 0.07 / 0.6; Reels and cartoon 0.25 / 0 /
0.25); `max_len` splits into parts; `loudness` −14. Each product's template lives in `<area>/job_templates/` (the
cartoon one in `animation/cartoon/job_template/`).

## Rules for every product

- **Verify the cut before any render**: cuts snapped to the audio (`common.cut_audit`), `common.retake_scan --run`
  (WhisperX hides restarts in the whole-file pass) and `common.verify_cut` on the assembled base (it must match word by
  word; read a spelling difference, do not ignore it).
- **The same idea said twice**: keep only the last complete take.
- **On screen only what is said or a checkable fact** from the project's own sources. No slogans, no invented numbers.
- **Nothing on the face and nothing outside the safe margin** in vertical videos: the templates have a guard
  (`LAYOUT …` in the console) and `check` blocks the render.
- **Deliver in 4K** (vertical 2160x3840, horizontal 3840x2160), −14 LUFS, bt709 in the bitstream. Only previews are
  small.
- **One heavy GPU task at a time**: WhisperX together with an NVENC encode or a HyperFrames render stalls both for
  minutes. Run through the queue: `$PY -m common.gpu_lock --name <who> -- <command>`; `vetools.gpu_jobs()` lists who is
  using it.
- **Media never goes into git** (ignored by extension in any folder, plus `raw/`, `media/`, `build/`, `final/`). Test
  jobs are named `test-*` and are ignored whole.
- **Never a network path `\\server\…`**: map a drive letter (`new_job` refuses such a raw clip, and a link to it makes
  every read ask for permission again).

## Themes

Colors, fonts, channel name and handle live in `animation/themes/<name>.json`; no template has a color or font in its
code. Order: `--theme` argument > `VE_THEME` > `"theme"` in `job.json` > `neutral`. `codeinloop` is an example channel
theme. Free fonts in `animation/themes/_fonts/` (OFL); a commercial font of yours goes in as `*.local.ttf` (out of git).

## HyperFrames

Pinned to **0.8.40**: always `npx hyperframes@0.8.40`, never floating (`animation/hf.py` takes care of it). The
`hyperframes*`, `media-use` and `talking-head-recut` skills in `.claude/skills/` are the 0.8.40 ones (Apache-2.0, see
`THIRD_PARTY.md`); **do not run `npx hyperframes skills update`** on top of them (it clones GitHub `main`, newer than
the CLI). GSAP is not in the repo: `animation.hf.gsap_dist()` downloads `gsap@3.15.0` from npm into
`~/.cache/video-editor`. 4K render: `HF_CAPTURE_PARALLEL_STREAM=true` and temp files in `VE_TMP` (disk capture keeps
raw RGBA frames and fills hundreds of GB); the master then sets bt709 and −14 LUFS.

## Repository

One branch per job (`job/<job>`) if you want to keep the decisions (the job's `cut.json`, `effects.py`, `cartoon.py`,
`assembly.py`); never the media. New code goes into the area's folder; what two products use goes into `common/` or
`animation/`. Names, folders, files and commit messages are in English.
