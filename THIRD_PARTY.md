# Componentes de terceiros

| Componente | Onde | Origem | Licença |
|---|---|---|---|
| Skills do HyperFrames (`hyperframes`, `hyperframes-animation`, `hyperframes-audio`, `hyperframes-cli`, `hyperframes-core`, `hyperframes-creative`, `hyperframes-keyframes`, `hyperframes-registry`, `media-use`) | `.claude/skills/` | https://github.com/heygen-com/hyperframes — pasta `skills/` do CLI 0.8.40 (commit `e2d60cf`) | Apache-2.0 (`.claude/skills/LICENSE-hyperframes.txt`) |
| `talking-head-recut` | `.claude/skills/talking-head-recut/` | mesmo repositório; adaptado de https://github.com/notedit/vtake-skills | Apache-2.0 + MIT (ver `NOTICE.md` na pasta) |
| Efeitos sonoros | `.claude/skills/media-use/audio/assets/sfx/` | Pixabay | Pixabay Content License (ver `CREDITS.md` na pasta) |
| GSAP 3.15.0 | `templates/social/vendor/gsap.min.js` | https://gsap.com | GSAP Standard License (https://gsap.com/standard-license) |
| Inter, JetBrains Mono | `templates/social/assets/fonts/` | Google Fonts / JetBrains | SIL Open Font License 1.1 (`OFL-*.txt` na pasta) |

Ferramentas instaladas à parte (não incluídas aqui): ffmpeg, Node.js, uv, WhisperX e dependências (lista exata em
`requirements/whisperx-cuda-lock.txt`), OpenColorIO e HyperFrames CLI 0.8.40 (via `npx`).
