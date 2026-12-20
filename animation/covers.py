"""Três capas verticais por vídeo (chamativo, SEO, neutro): um quadro do próprio vídeo com o olhar na lente, uma frase em
cima, a palavra-chave num selo, uma linha em fonte mono e uma frase com destaque sublinhado embaixo. Cores e fontes vêm
do tema (animation/themes), então a mesma configuração sai neutra ou com a marca do canal.

Só texto dito no vídeo ou fato conferível (nada de slogan): a capa promete o que o vídeo entrega. Cada capa casa com um
dos 3 títulos do POST (1. Chamativo, 2. SEO, 3. Neutro).

uso (raiz do repo; python com OpenCV se o job não tiver face.json):
    python -m animation.covers <job> [--theme T] [--only catchy|seo|neutral]

Configuração em projects/<job>/covers/covers.json (a 1ª execução escreve um modelo e para):
    {"slug": "meu_video", "base": "cartoon/build/comp/assets/base.mp4", "face": "cartoon/face.json",
     "covers": [{"kind": "", "t": 3.35, "kick": ["FRASE DE CIMA", "EM 1 OU 2 LINHAS"], "badge": "PALAVRA",
                "sub": "linha em mono", "tagline": "FRASE COM <i>DESTAQUE</i>"}, {"kind": "_seo", …}, {"kind": "_neutral", …}]}
    t = segundo do vídeo (da base) com o rosto olhando para a lente; base/face são opcionais (padrão: o produto que
    tiver base.mp4). Saída: covers/<slug>_cover{,_seo,_neutral}_4k.png (2160x3840) + _1280.jpg (720x1280).
    Vídeo só de narração (sem rosto): "no_face": true e "base" = o render 4K ou um quadro dos snaps (.png/.jpg; aí t
    não conta); o miolo do quadro (a cena) fica entre a frase de cima e o selo. Sem base.mp4 no job, o padrão é o render
    4K mais novo, já sem rosto.
O guarda de cada capa confere: texto ≤ 940 px de largura, frase de cima acima da cabeça, selo abaixo do queixo, tudo
acima de y 1690 (o recorte 3:4 da grade do Instagram vai de 240 a 1690). "RUIM …" = ajuste o texto ou o t.
"""
import json, os, pathlib, platform, re, shutil, subprocess, sys, tempfile

from common import vetools
from animation import theme

KINDS = {"": "catchy", "_seo": "seo", "_neutral": "neutral"}

# a borda de cima (e as laterais, quando a foto encolhe) se dissolve no fundo desfocado
MASK_TOP = "linear-gradient(to bottom, transparent 0, #000 150px)"
MASK_SIDES = MASK_TOP + ", linear-gradient(to right, transparent 0, #000 80px, #000 calc(100% - 80px), transparent 100%)"

HTML = """<!doctype html>
<html lang="pt-BR"><head><meta charset="UTF-8"><title>Capa</title>
<style>
  __THEME_CSS__
  :root { --shadow: __SHADOW__; --hard: 0 6px 0 rgba(var(--shadow),0.92), 0 0 3px rgba(var(--shadow),0.9), 0 14px 38px rgba(0,0,0,0.6); }
  * { margin: 0; padding: 0; box-sizing: border-box; }
  html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--bg); }
  #root { position: relative; width: 1080px; height: 1920px; overflow: hidden; font-family: var(--f-title); color: var(--text); }
  #bg { position: absolute; left: -60px; top: -60px; width: 1200px; height: 2040px; object-fit: cover; filter: blur(34px) brightness(0.42) saturate(1.1); }
  #foto { position: absolute; left: __FX__px; top: __FY__px; width: __FW__px; height: __FH__px; filter: saturate(1.08) contrast(1.05);
          -webkit-mask-image: __MASK__; mask-image: __MASK__; mask-composite: intersect; -webkit-mask-composite: source-in; }
  .lay { position: absolute; inset: 0; }
  #top { background: linear-gradient(180deg, rgba(var(--shadow),0.80) 0%, rgba(var(--shadow),0.55) 16%, rgba(var(--shadow),0) __TOPZ__px); }
  #base { background: linear-gradient(0deg, rgba(var(--shadow),0.96) 0%, rgba(var(--shadow),0.86) 18%, rgba(var(--shadow),0.55) 30%, rgba(var(--shadow),0) 40%); }
  .t { position: absolute; left: 0; right: 0; text-align: center; white-space: nowrap; font-weight: var(--w-title); line-height: 1.15;
       text-shadow: var(--hard); }   /* line-height fixo: a altura da linha não muda com a fonte do tema */
  #kick { top: 262px; font-size: 76px; line-height: 1.1; letter-spacing: -0.01em; }
  #name { top: 1392px; font-size: 112px; line-height: 1.12; letter-spacing: -0.01em; }
  #name b { display: inline-block; padding: 0 26px 8px; background: var(--strong); border-radius: 14px; text-shadow: none;
            box-shadow: 0 10px 0 rgba(var(--shadow),0.85); font-weight: var(--w-title); }
  #sub { top: 1540px; font-family: var(--f-mono); font-weight: var(--w-mono); font-size: 46px; color: var(--soft);
         text-shadow: 0 0 3px #000, 0 3px 0 rgba(var(--shadow),0.9); }
  #num { top: 1604px; font-size: 64px; }
  #num i { font-style: normal; color: var(--soft); }
  svg { position: absolute; left: 0; top: 0; overflow: visible; }
  svg path { fill: none; stroke: var(--highlight); stroke-width: 9; stroke-linecap: round; }
</style></head>
<body><div id="root">
  <img id="bg" src="__IMG__" alt=""><img id="foto" src="__IMG__" alt="">
  <div class="lay" id="top"></div><div class="lay" id="base"></div>
  <div class="t" id="kick">__KICK__</div>
  <div class="t" id="name"><b>__NAME__</b></div>
  <div class="t" id="sub">__SUB__</div>
  <div class="t" id="num">__NUM__</div>
  <svg width="1080" height="1920"><path id="u" d=""/></svg>
</div>
<script>
  document.fonts.ready.then(() => {
    const is = document.querySelectorAll("#num i");
    if (is.length) {
      const r = is[is.length - 1].getBoundingClientRect(), y = r.bottom + 6;
      document.getElementById("u").setAttribute("d", "M" + (r.left + 6) + " " + (y + 4) + " C" + (r.left + r.width * 0.3) + " " + (y - 8) + " " + (r.left + r.width * 0.62) + " " + (y + 10) + " " + (r.right - 4) + " " + (y - 3));
    }
    // guarda: largura <= 940 (margem), frase de cima acima do topo da cabeça (+40 de cabelo), queixo acima do selo, tudo acima de 1690
    const HEAD_TOP = __HT__, CHIN = __CH__, bad = [];
    document.querySelectorAll(".t").forEach((e) => {
      if (!e.textContent.trim()) return;
      const range = document.createRange(); range.selectNodeContents(e); const b = range.getBoundingClientRect();
      if (b.width > 940) bad.push(e.id + ":largo" + Math.round(b.width));
      if (e.id === "kick" && b.bottom > HEAD_TOP + 40) bad.push("kick:na-cabeca" + Math.round(b.bottom) + ">" + HEAD_TOP);
      if (e.id === "name" && b.top < CHIN) bad.push("selo:no-queixo" + Math.round(b.top) + "<" + Math.round(CHIN));
      if (b.bottom > 1690) bad.push(e.id + ":fora" + Math.round(b.bottom));
    });
    document.title = bad.length ? "RUIM " + bad.join(",") : "ok";
  });
</script></body></html>
"""

TEMPLATE = {
    "_about": "3 capas (chamativo, SEO, neutro), uma por título do POST. t = segundo da base com o olhar na lente. "
              "Só palavras ditas no vídeo ou fato conferível. <i>…</i> em 'fim' = destaque sublinhado. Apague este campo.",
    "slug": "__SLUG__",
    "covers": [
        {"kind": "", "t": 1.0, "kick": ["<FRASE DE CIMA>", "<EM ATÉ 2 LINHAS>"], "badge": "<PALAVRA>", "sub": "<linha em mono>",
         "tagline": "<FRASE COM> <i>DESTAQUE</i>"},
        {"kind": "_seo", "t": 2.0, "kick": ["<O QUE A BUSCA PROCURA>"], "badge": "<TERMO>", "sub": "<o que o vídeo mostra>",
         "tagline": "<FRASE COM> <i>DESTAQUE</i>"},
        {"kind": "_neutral", "t": 3.0, "kick": ["<DESCRIÇÃO DIRETA>"], "badge": "<ASSUNTO>", "sub": "<passo, ferramenta>",
         "tagline": "<FRASE COM> <i>DESTAQUE</i>"},
    ],
}


def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def run(cmd, **kw):
    return subprocess.run([str(c) for c in cmd], check=True, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def chrome():
    """Chrome/Chromium/Edge para o screenshot (VE_CHROME manda)"""
    if os.environ.get("VE_CHROME"):
        return os.environ["VE_CHROME"]
    cands = {"Windows": [r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                         r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                         os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
                         r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"],
             "Darwin": ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                        "/Applications/Chromium.app/Contents/MacOS/Chromium"]}.get(platform.system(), [])
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    for n in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge"):
        if shutil.which(n):
            return shutil.which(n)
    raise SystemExit("Chrome não encontrado: aponte VE_CHROME para o executável")


def find_base(jdir, cfg):
    """(arquivo de onde sai a foto, sem rosto?)"""
    if cfg.get("base"):
        return jdir / cfg["base"], bool(cfg.get("no_face"))
    for p in sorted(jdir.glob("*/build/comp/assets/base.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        return p, bool(cfg.get("no_face"))
    for p in sorted(jdir.glob("*/build/*_4k*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        return p, True                                     # só narração: o render já é a animação inteira
    raise SystemExit(f"nenhum base.mp4 em {jdir}/*/build/comp/assets nem render 4K: rode o passo base (ou o render) "
                     "ou diga 'base' no covers.json")


def head_face_json(path, t, w, h):
    """caixa da cabeça (px do quadro) no tempo t, do face.json do produto (só vale para vídeo vertical)"""
    F = json.loads(path.read_text(encoding="utf-8"))
    if w > h:
        return None
    k = w / F["w"]
    i0 = round(t * F["fps"])
    for d in range(0, F["fps"] + 1):                     # até 1 s em volta, se o Haar perdeu aquele quadro
        for i in (i0 - d, i0 + d):
            if 0 <= i < len(F["heads"]) and len(F["heads"][i]) == 5 and F["heads"][i][1] is not None:
                return [v * k for v in F["heads"][i][1:]]
    return None


def head_in_frame(img):
    """caixa da cabeça (px do quadro) detectada no próprio quadro (OpenCV Haar, a mesma regra do face_track)"""
    try:
        import cv2
    except ImportError:
        raise SystemExit(f"sem face.json e sem OpenCV neste python: rode com {vetools.cv2_python()}")
    from common.face_track import head
    g = cv2.equalizeHist(cv2.cvtColor(cv2.imread(str(img)), cv2.COLOR_BGR2GRAY))
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    f = det.detectMultiScale(g, scaleFactor=1.08, minNeighbors=6, minSize=(g.shape[1] // 10,) * 2)
    if not len(f):
        return None
    x, y, w, h = max(f, key=lambda r: r[2] * r[3])
    return head([x, y, x + w, y + h])


def main():
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] not in ("--theme", "--only")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    job = args[0]
    jdir = vetools.job_dir(job)
    d = jdir / "covers"
    d.mkdir(exist_ok=True)
    cfgf = d / "covers.json"
    if not cfgf.exists():
        cfgf.write_text(json.dumps(TEMPLATE, ensure_ascii=False, indent=1).replace("__SLUG__", job.replace("-", "_")),
                        encoding="utf-8")
        raise SystemExit(f"escrevi {cfgf}: preencha as 3 capas (texto dito no vídeo, t com o olhar na lente) e rode de novo")
    cfg = json.loads(cfgf.read_text(encoding="utf-8"))
    left = sorted(set(re.findall(r"<(?!/?i>)[^<>]{2,60}>", json.dumps(cfg, ensure_ascii=False))))
    if left:
        raise SystemExit(f"{cfgf.name} ainda tem texto do modelo: {', '.join(left[:5])}")
    T = theme.load(opt("--theme"), job=job)
    T.copy_fonts(d / "fonts")
    base, no_face = find_base(jdir, cfg)
    image = base.suffix.lower() in (".png", ".jpg", ".jpeg")
    facej = (jdir / cfg["face"] if cfg.get("face") else
             None if no_face or image else next(iter(sorted(base.parents[3].glob("face.json"))), None))
    if image:                                                    # vetools.probe quer duração
        wh = run([vetools.FFPROBE, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                  "-of", "csv=p=0", base]).stdout.strip().split(",")
        W, H = int(wh[0]), int(wh[1])
    else:
        p = vetools.probe(base)
        W, H = p["w"], p["h"]
    shadow = ",".join(str(round(v * 0.7)) for v in T.rgb("bg"))
    exe, only, ruins = chrome(), opt("--only"), []
    for c in cfg["covers"]:
        if only and KINDS.get(c["kind"], c["kind"]) != only:
            continue
        name = f"{cfg['slug']}_cover{c['kind']}"
        img = d / (f"f_{base.stem}.png" if image else f"f_{c['t']:.2f}.png")
        if not img.exists() or img.stat().st_mtime < base.stat().st_mtime:
            seek = [] if image else ["-ss", f"{c['t']:.3f}"]
            run([vetools.FFMPEG, "-nostdin", "-v", "error", "-y", *seek, "-i", base, "-frames:v", "1", img])
        kick_bottom = 262 + 84 * len(c["kick"])
        top = kick_bottom + 14                                    # topo da cabeça logo abaixo da frase
        if no_face:
            # só a cena: sem a faixa de título do vídeo (y 0–428 de 1920) e sem a legenda (abaixo de 1330), que
            # bateriam na frase de cima e no selo da capa; a cena fica inteira entre os dois
            scene = d / f"{img.stem}_scene.png"
            run([vetools.FFMPEG, "-nostdin", "-v", "error", "-y", "-i", img, "-vf",
                 f"crop=iw:ih*{(1330 - 428) / 1920:.5f}:0:ih*{428 / 1920:.5f}", "-frames:v", "1", scene])
            img = scene
            ch = H * (1330 - 428) / 1920
            s = min(1.0, (1380 - top) / (ch * 1080 / W))
            fw, fh = 1080 * s, ch * 1080 / W * s
            fx, fy = 540 - fw / 2, top
            y1 = fh                                               # "queixo" = pé da cena
            y0 = 0
            photo_scale = s
            s = 1.0
        else:
            hb = (head_face_json(facej, c["t"], W, H) if facej and facej.exists() else None) or head_in_frame(img)
            if hb is None:
                raise SystemExit(f"{name}: nenhum rosto em t={c['t']} (escolha um quadro com o olhar na lente)")
            k0 = max(1080 / W, 1920 / H)                          # a foto cobre a tela 1080x1920
            x0, y0, x1, y1 = (v * k0 for v in hb)
            s = min(1.0, (1380 - top) / (y1 - y0))                # queixo acima do selo (1392)
            fw, fh = W * k0 * s, H * k0 * s
            pull = 0.5 if W < H else 1.0                          # vertical: rosto meio caminho para o centro
            fx = 540 - (fw / 2 + ((x0 + x1) / 2 - W * k0 / 2) * s * pull)
            if s >= 1:
                fx = max(1080 - fw, min(0, fx))
            fy = top - y0 * s
            photo_scale = s
        html = HTML
        for a, b in (("__THEME_CSS__", T.css("fonts")), ("__SHADOW__", shadow), ("__IMG__", img.name),
                     ("__FX__", f"{fx:.0f}"), ("__FY__", f"{fy:.0f}"), ("__FW__", f"{fw:.0f}"), ("__FH__", f"{fh:.0f}"),
                     ("__MASK__", MASK_SIDES if photo_scale < 1 or no_face else MASK_TOP), ("__TOPZ__", f"{top + 120:.0f}"),
                     ("__KICK__", "<br>".join(c["kick"])), ("__NAME__", c.get("badge", "")), ("__SUB__", c.get("sub", "")),
                     ("__NUM__", c.get("tagline", "")), ("__HT__", f"{top:.0f}"), ("__CH__", f"{fy + y1 * s:.0f}")):
            html = html.replace(a, b)
        page = d / f"{name}.html"
        page.write_text(html, encoding="utf-8")
        url = page.resolve().as_uri()
        with tempfile.TemporaryDirectory() as prof:
            common = [exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--allow-file-access-from-files",
                      f"--user-data-dir={prof}", "--window-size=1080,1920", "--virtual-time-budget=5000"]
            dom = run(common + ["--dump-dom", url]).stdout
            png = d / f"{name}_4k.png"
            run(common + ["--force-device-scale-factor=2", f"--screenshot={png}", url])
        m = re.search(r"<title>(.*?)</title>", dom)
        verdict = m.group(1) if m else "?"
        run([vetools.FFMPEG, "-nostdin", "-v", "error", "-y", "-i", png, "-vf", "scale=720:1280", "-q:v", "3", d / f"{name}_1280.jpg"])
        print(f"{name}: tema {T.NAME}, escala da foto {photo_scale:.2f}, guarda {verdict}")
        if verdict != "ok":
            ruins.append(name)
    if ruins:
        raise SystemExit(f"capa(s) com problema no guarda: {', '.join(ruins)} (ajuste texto ou t em {cfgf.name})")


if __name__ == "__main__":
    main()
