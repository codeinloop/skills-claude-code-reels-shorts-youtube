"""Tema visual trocável: cores, fontes, nome do canal e @, num arquivo JSON em animation/themes/. Todo template (Reels,
cartoon, capas, animações de apoio do longo) lê o tema daqui; nenhum tem cor ou fonte escrita no código.

Qual tema: o argumento `name`, senão a variável VE_THEME, senão "theme" no projects/<job>/job.json, senão "neutral".
Crie o seu copiando themes/neutral.json (as chaves de "colors" e "fonts" são as que os templates usam).

    from animation import theme
    T = theme.load(job="meu-job")
    T.color("highlight")           # "#3b82f6"
    T.css()                      # @font-face + :root { --bg: …; --f-title: … } para o <style> de um template
    T.copy_fonts(comp / "assets" / "fonts")
    T.pil("titulo", 96)          # ImageFont do Pillow (medir texto, capas)

No CSS: var(--bg), var(--band), var(--panel), var(--line), var(--text), var(--muted), var(--highlight),
var(--strong), var(--soft), var(--positive), var(--warning); fontes var(--f-title), var(--f-text), var(--f-light),
var(--f-mono) (com o peso certo em --w-title etc.).
"""
import json, os, pathlib, shutil

from common import vetools

DIR = pathlib.Path(__file__).resolve().parent / "themes"
FONTS = DIR / "_fonts"


class Theme:
    def __init__(self, data, file):
        self.D = data
        self.PATH = file
        self.NAME = data.get("name", file.stem)
        self.BRAND = data.get("brand", "")
        self.HANDLE = data.get("handle", "")
        self.CORES = data["colors"]
        self.FONTS = data["fonts"]

    def color(self, name):
        return self.CORES[name]

    def rgb(self, name):
        h = self.CORES[name].lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    def font_file(self, role):
        f = FONTS / self.FONTS[role]["file"]
        if not f.exists():
            raise SystemExit(f"tema {self.NAME}: fonte {f.name} não está em {FONTS}")
        return f

    def pil(self, role, size):
        from PIL import ImageFont
        return ImageFont.truetype(str(self.font_file(role)), size)

    def width(self, text, role, size):
        return self.pil(role, 100).getlength(text) * size / 100

    def copy_fonts(self, dst):
        dst = pathlib.Path(dst)
        dst.mkdir(parents=True, exist_ok=True)
        for role in self.FONTS:
            f = self.font_file(role)
            shutil.copy(f, dst / f.name)

    def css(self, fonts_dir="assets/fonts"):
        """@font-face de cada papel + variáveis no :root (cole dentro do <style> do template)"""
        faces, seen = [], set()
        for role, f in self.FONTS.items():
            key = (f["family"], f["weight"], f["file"])
            if key in seen:
                continue
            seen.add(key)
            faces.append(f'@font-face {{ font-family: "{f["family"]}"; src: url("{fonts_dir}/{f["file"]}") format("truetype"); '
                         f'font-weight: {f["weight"]}; font-display: block; }}')
        var = [f"--{k}: {v};" for k, v in self.CORES.items()]
        for role, f in self.FONTS.items():
            fallback = "monospace" if role == "mono" else "sans-serif"
            var.append(f'--f-{role}: "{f["family"]}", {fallback}; --w-{role}: {f["weight"]};')
        return "\n".join(faces) + "\n:root { " + " ".join(var) + " }\n"

    def js(self):
        """o tema como objeto JS (para cenas em SVG desenhadas em código)"""
        return "const THEME = " + json.dumps(dict(name=self.NAME, brand=self.BRAND, handle=self.HANDLE, colors=self.CORES,
                                                   fonts={k: v["family"] for k, v in self.FONTS.items()}),
                                              ensure_ascii=False) + ";\n"

    def music(self):
        """trilha de fundo do tema (arquivo seu, relativo ao repo ou absoluto) ou None"""
        m = self.D.get("music")
        if not m:
            return None
        p = pathlib.Path(m)
        p = p if p.is_absolute() else vetools.ROOT / p
        if not p.exists():
            print(f"  aviso: trilha do tema {self.NAME} não existe ({p}); sigo sem música")
            return None
        return p


def names():
    return sorted(p.stem for p in DIR.glob("*.json"))


def load(name=None, job=None):
    if not name and job:
        jj = vetools.job_dir(job) / "job.json"
        if jj.exists():
            name = json.load(open(jj, encoding="utf-8")).get("theme")
    name = name or os.environ.get("VE_THEME") or "neutral"
    path = pathlib.Path(name) if name.endswith(".json") else DIR / f"{name}.json"
    if not path.exists():
        raise SystemExit(f"tema {name!r} não existe; há: {', '.join(names())}")
    return Theme(json.load(open(path, encoding="utf-8")), path)


if __name__ == "__main__":
    import sys
    T = load(sys.argv[1] if len(sys.argv) > 1 else None)
    print(T.NAME, T.BRAND, T.HANDLE)
    print(T.css())
