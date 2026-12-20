# Third-party components

| Component | Where | Source | License |
|---|---|---|---|
| HyperFrames skills (`hyperframes`, `hyperframes-animation`, `hyperframes-audio`, `hyperframes-cli`, `hyperframes-core`, `hyperframes-creative`, `hyperframes-keyframes`, `hyperframes-registry`, `media-use`) | `.claude/skills/` | https://github.com/heygen-com/hyperframes, `skills/` folder of CLI 0.8.40 (commit `e2d60cf`) | Apache-2.0 (`.claude/skills/LICENSE-hyperframes.txt`) |
| `talking-head-recut` | `.claude/skills/talking-head-recut/` | same repository; adapted from https://github.com/notedit/vtake-skills | Apache-2.0 + MIT (see `NOTICE.md` in the folder) |
| Sound effects | `.claude/skills/media-use/audio/assets/sfx/` | Pixabay | Pixabay Content License (see `CREDITS.md` in the folder) |
| Inter, JetBrains Mono, Jost | `animation/themes/_fonts/` | Google Fonts | SIL Open Font License 1.1 (`OFL-*.txt` in the folder) |

**Not included** (downloaded on the user's machine):

- GSAP 3.15.0 (https://gsap.com, GSAP Standard License): `animation/hf.py` runs `npm pack gsap@3.15.0` on the first
  composition and copies `gsap.min.js` (and the plugins a template asks for) into the composition folder.
- ffmpeg, Node.js, uv, WhisperX and its dependencies (exact list in `requirements/whisperx-cuda-lock.txt`), OpenCV
  (`requirements/extras.txt`), OpenColorIO and the HyperFrames CLI 0.8.40 (via `npx`).
