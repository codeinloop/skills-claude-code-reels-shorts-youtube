"""Animações de apoio do vídeo longo (ícones, chips, rótulos, régua de passos, fluxos, números, cartões de capítulo)
desenhadas em HTML + GSAP e renderizadas pelo HyperFrames, sempre no tema do job.

Cada animação é uma composição curta (1920x1080 em CSS, render em 4K): uma cena de scenes.js com as batidas em segundos
(cada uma é o instante de uma palavra dita) e o que mostrar. Sobre a fala ela sai com alfa (ProRes 4444) e o long.assemble
a põe por cima da base; um cartão de capítulo sai opaco (mp4) e entra no lugar de um trecho.

    from animation import support, theme
    T = theme.load(job="meu-job")
    d = support.compose(folder, "bullets", 6.2, {"on": 0.1, "a": 1.4, "b": 2.9},
                     {"title": "O QUE MUDA", "entries": [["sem porta aberta", "a", "lock"], ["login antes", "b", "key"]],
                      "area": [1300, 240, 560, 560]}, T)
    hf.render(d, "bullets.mov", vertical=False, alpha=True)

Cenas: tag, lista, passos, fluxo, pop, numero, destaque, cartao (ver scenes.js). Um job acrescenta as suas com js_extra
(arquivos .js que usam os ajudantes de lib.js e registram SCENES.<nome>).
"""
import hashlib, json, pathlib, shutil

from animation import hf

DIR = pathlib.Path(__file__).resolve().parent
SCENES = ("tag", "bullets", "steps", "flow", "pop", "number", "highlight", "card")

HTML = """<!doctype html>
<html lang="pt-BR"><head><meta charset="UTF-8" />
<meta name="viewport" content="width=1920, height=1080" />
<script src="vendor/gsap.min.js"></script>
<style>
%(theme_css)s
</style>
<link rel="stylesheet" href="style.css" />
</head><body>
<div id="root" class="%(cls)s" data-composition-id="main" data-start="0" data-duration="%(D)s" data-width="1920" data-height="1080" data-fps="%(fps)s"></div>
<script>
%(theme_js)s
window.SCENE = %(scene)s;
%(code)s
  window.__timelines = window.__timelines || {};
  const tl = gsap.timeline({ paused: true });
  SCENES[SCENE.kind](tl, SCENE.B, SCENE.D, SCENE.cfg);
  tl.set({}, {}, SCENE.D);
  window.__timelines["main"] = tl;
</script>
</body></html>
"""


def code(js_extra=()):
    return "\n".join(pathlib.Path(f).read_text(encoding="utf-8") for f in [DIR / "lib.js", DIR / "scenes.js", *js_extra])


def compose(dst, scene_name, D, B, cfg, theme, opaque=False, js_extra=(), fps=30):
    """escreve a composição em dst (index.html, style.css, fontes do tema, GSAP) e devolve dst. Só reescreve o que mudou."""
    dst = pathlib.Path(dst)
    (dst / "assets" / "fonts").mkdir(parents=True, exist_ok=True)
    if not any((dst / "assets" / "fonts").iterdir()):
        theme.copy_fonts(dst / "assets" / "fonts")
    if not (dst / "vendor" / "gsap.min.js").exists():
        hf.prepare(dst)
    shutil.copy(DIR / "style.css", dst / "style.css")
    scene = json.dumps(dict(kind=scene_name, D=round(D, 4), B=B, cfg=cfg), ensure_ascii=False)
    html = HTML % dict(theme_css=theme.css("assets/fonts"), theme_js=theme.js(), cls="opaque" if opaque else "", D=round(D, 4),
                       fps=fps, scene=scene, code=code(js_extra))
    f = dst / "index.html"
    if not f.exists() or f.read_text(encoding="utf-8") != html:
        f.write_text(html, encoding="utf-8")
    return dst


def signature(dst):
    """hash do que define o vídeo da composição (html + css): mudou = renderizar de novo"""
    h = hashlib.sha1()
    for n in ("index.html", "style.css"):
        h.update((pathlib.Path(dst) / n).read_bytes())
    return h.hexdigest()[:12]
