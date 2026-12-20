"""Efeitos sonoros por nome, para as composições HyperFrames (Reels, cartoon, animações do longo).

A biblioteca é a da skill media-use (Pixabay, licença livre: .claude/skills/media-use/audio/assets/sfx/CREDITS.md). Um tema
pode trocar ou acrescentar sons com "sounds": {"name": "caminho/file.wav"} no JSON dele (os seus próprios sons de marca).

    from animation import sounds
    S = sounds.Sounds(T)                               # T = theme.load(...)
    html = S.audio_tags(comp, [("whoosh", 1.2, -22), ("pop", 1.6, -24)], total)

O ganho é o pico desejado em dBFS: o pico de cada arquivo é medido uma vez (volumedetect) e guardado em cache, então
"-22" soa igual com qualquer arquivo. Faixa útil nos vídeos falados: −26 a −14 dB, só nos eventos, nunca em cama.
"""
import json, pathlib, re, shutil, subprocess

from common import vetools

LIB = vetools.ROOT / ".claude" / "skills" / "media-use" / "audio" / "assets" / "sfx"
CACHE = vetools.CACHE / "sfx_peaks.json"

NAMES = {
    "whoosh": "whoosh-short.mp3", "whoosh2": "whoosh.mp3", "whoosh3": "whoosh-cinematic.mp3",
    "impact": "impact-bass-1.mp3", "impact2": "impact-bass-2.mp3",
    "glitch": "glitch-1.mp3", "glitch2": "glitch-2.mp3", "glitch3": "glitch-3.mp3",
    "pop": "pop.mp3", "ping": "ping.mp3", "click": "click.mp3", "clicks": "click-soft.mp3", "chime": "chime.mp3",
    "sparkle": "sparkle.mp3", "notif": "notification.mp3", "riser": "riser.mp3", "error": "error.mp3",
    "keystroke": "key-press.mp3", "typing": "typing.mp3",
}


def peak(f):
    """pico do arquivo em dBFS (volumedetect, em cache)"""
    return _peak(f)


def _peak(f):
    cache = json.load(open(CACHE, encoding="utf-8")) if CACHE.exists() else {}
    k = f"{pathlib.Path(f).resolve()}|{pathlib.Path(f).stat().st_mtime:.0f}"
    if k not in cache:
        r = subprocess.run([vetools.FF, "-nostdin", "-hide_banner", "-i", str(f), "-af", "volumedetect", "-f", "null", "-"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        m = re.search(r"max_volume: (-?[\d.]+) dB", r.stderr)
        cache[k] = float(m.group(1)) if m else 0.0
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        json.dump(cache, open(CACHE, "w", encoding="utf-8"), indent=0)
    return cache[k]


class Sounds:
    def __init__(self, theme=None):
        self.MAP = {k: LIB / v for k, v in NAMES.items()}
        for k, v in ((theme.D.get("sounds") or {}) if theme else {}).items():
            p = pathlib.Path(v)
            self.MAP[k] = p if p.is_absolute() else vetools.ROOT / p

    def file(self, name):
        if name not in self.MAP:
            raise SystemExit(f"som {name!r} não existe; há: {', '.join(sorted(self.MAP))}")
        return self.MAP[name]

    def keystroke(self, i):
        """o nome do som de tecla para o i-ésimo toque (o tema pode ter tecla1..tecla5 para variar)"""
        var = sorted(k for k in self.MAP if re.fullmatch(r"tecla\d", k))
        return var[i % len(var)] if var else "keystroke"

    def audio_tags(self, comp, events, total, music0=10):
        """eventos = [(nome, t, pico_dB)] → <audio> para a composição (arquivos copiados para comp/assets/sfx)"""
        d = pathlib.Path(comp) / "assets" / "sfx"
        d.mkdir(parents=True, exist_ok=True)
        out = []
        for i, (name, t, g) in enumerate(sorted(events, key=lambda e: e[1])):
            f = self.file(name)
            if t < 0 or total - t < 0.05:
                continue
            if not (d / f.name).exists():
                shutil.copy(f, d / f.name)
            dur = min(vetools.dur(f), total - t)
            vol = min(1.0, 10 ** ((g - _peak(f)) / 20))
            out.append(f'<audio id="sfx{i}" src="assets/sfx/{f.name}" data-start="{t:.3f}" data-duration="{dur:.3f}" '
                       f'data-track-index="{music0 + i}" data-volume="{vol:.4f}"></audio>')
        return "\n      ".join(out)
