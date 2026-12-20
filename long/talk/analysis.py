"""Leituras do vídeo de uma palestra filmada por uma câmera fixa no fundo da sala (todas em px do quadro 4K):

  quadros    um quadro da faixa do palco a cada PASSO s → build/faixa/NNNN.jpg (1920 de largura, metade da escala)
  track      cabeça de quem fala (Haar frontal + perfil) e troca de slide (diferença na tela/parede de LED)
             → palestra/track.json {"step", "x": [x|null], "y": [...], "slide": [0..255]}
  ocl        gente passando na frente da câmera: 2 qps em 320x180, contra a mediana da sala (±20 s), acima das cabeças da
             plateia e fora da tela → palestra/occl.json {"fps", "bins", "mask": [bits por coluna]}
  passagens  o intervalo exato em que quem passa cobre o enquadramento da tela (15 qps em volta de cada passagem, contra um
             quadro limpo 2,5 s antes) → palestra/passes.json [{"t0", "t1", "wall": [a, b] | null}]

Os limites saem da config (talk.py): WALL (a tela), BAND (as linhas do palco), HEAD (altura de uma cabeça em
pé), AUDIENCE_Y (onde começam as cabeças da plateia sentada), IGNORE_X (equipe sentada na lateral) e FACE_PX.
"""
import json, pathlib, subprocess

from common import vetools

S = 12                       # 4K → 320x180


def _hw():
    return ["-hwaccel", "cuda"] if vetools.hwenc() == "nvenc" else vetools.hwdec_args()


def frames(P):
    d = P.BUILD / "band"
    d.mkdir(parents=True, exist_ok=True)
    y0, y1 = P.CFG["BAND"]
    step = P.CFG["STEP"]
    if any(d.glob("*.jpg")):
        print(f"{d}: já existe ({len(list(d.glob('*.jpg')))} quadros); apague para refazer")
        return
    vetools.run([vetools.FF, "-nostdin", "-v", "error", "-y"] + _hw() + ["-i", P.CAM, "-an", "-vf",
                 f"fps=1/{step},crop=3840:{y1 - y0}:0:{y0},scale=1920:{(y1 - y0) // 2}", "-q:v", "3",
                 "-start_number", "0", d / "%04d.jpg"])
    print(f"{len(list(d.glob('*.jpg')))} quadros da faixa do palco (1 a cada {step} s) → {d}")


def track(P):
    import cv2
    import numpy as np
    C = P.CFG
    y0 = C["BAND"][0]
    wx0, wy0, wx1, wy1 = C["WALL"]
    # tudo na meia escala da faixa (x/2, (y − y0)/2)
    SX0, SX1, SY0, SY1 = wx0 // 2 + 4, wx1 // 2 - 4, max(0, (wy0 - y0) // 2 + 3), (wy1 - y0) // 2 - 4
    cy_min, cy_max = (C["HEAD"][0] - y0) / 2, (C["HEAD"][1] - y0) / 2
    top_y = int(cy_max + 60)
    det = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    prof = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_profileface.xml")
    fr = sorted((P.BUILD / "band").glob("*.jpg"))
    if not fr:
        raise SystemExit("rode quadros antes")
    xs, ys, slide, prev = [], [], [], None
    mn, mx = C["FACE_PX"]
    for f in fr:
        g = cv2.cvtColor(cv2.imread(str(f)), cv2.COLOR_BGR2GRAY)
        scr = cv2.resize(g[SY0:SY1, SX0:SX1], (186, 92)).astype(np.float32)
        slide.append(0.0 if prev is None else round(float(np.abs(scr - prev).mean()), 2))
        prev = scr
        top = cv2.resize(g[0:top_y], None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)   # escala 4K: cabeças em pé
        cands = []
        for d in (det, prof):
            for (x, y, w, h) in d.detectMultiScale(top, scaleFactor=1.06, minNeighbors=5, minSize=(mn, mn), maxSize=(mx, mx)):
                cx, cy = (x + w / 2) / 2, (y + h / 2) / 2
                if any(a <= cx * 2 < b for a, b in C["IGNORE_X"]) or not cy_min <= cy <= cy_max:
                    continue
                if SX0 + 10 < cx < SX1 - 10 and SY0 < cy:        # um rosto num slide
                    continue
                cands.append((w * h, cx, cy))
            if cands:
                break
        if cands:
            _, cx, cy = max(cands)
            xs.append(round(cx * 2)); ys.append(round(cy * 2 + y0))
        else:
            xs.append(None); ys.append(None)
    json.dump({"step": C["STEP"], "x": xs, "y": ys, "slide": slide}, open(P.PROD / "track.json", "w"))
    hit = sum(v is not None for v in xs)
    switches = sum(1 for v in slide if v > C["SLIDE_THRESHOLD"])
    print(f"{len(fr)} quadros, quem fala achado em {hit} ({100 * hit // max(1, len(fr))} %), {switches} trocas de slide → track.json")


def _wall_mask(P):
    wx0, wy0, wx1, wy1 = P.CFG["WALL"]
    return (max(0, wy0 - 40) // S, (wx0 - 20) // S, (wx1 + 20) // S)


def ocl(P):
    import numpy as np
    W, H, FPS_S, BINS = 320, 180, 2, 16
    ROWS = P.CFG["AUDIENCE_Y"] // S
    p = subprocess.Popen([str(vetools.FF), "-nostdin", "-v", "error"] + _hw() + ["-i", str(P.CAM), "-an", "-vf",
                         f"fps={FPS_S},scale={W}:{H},format=gray", "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    fr = []
    while True:
        b = p.stdout.read(W * H)
        if len(b) < W * H:
            break
        fr.append(np.frombuffer(b, np.uint8).reshape(H, W)[:ROWS].copy())
    fr = np.stack(fr).astype(np.int16)
    valid = np.ones((ROWS, W), bool)
    r0, c0, c1 = _wall_mask(P)
    valid[r0:ROWS, c0:c1] = False                       # a tela (os slides mudam)
    mask, R = [], 20 * FPS_S
    for i in range(len(fr)):
        ref = np.median(fr[max(0, i - R): i + R + 1: 4], axis=0)
        d = (np.abs(fr[i] - ref) > 32) & valid
        m = 0
        for k in range(BINS):
            sl = slice(k * W // BINS, (k + 1) * W // BINS)
            if d[:, sl].sum() > 0.33 * valid[:, sl].sum():
                m |= 1 << k
        mask.append(m)
    json.dump({"fps": FPS_S, "bins": BINS, "mask": mask}, open(P.PROD / "occl.json", "w"))
    runs, cur = [], None
    for i, m in enumerate(mask + [0]):
        if m and cur is None:
            cur = i
        if not m and cur is not None:
            runs.append((cur / FPS_S, i / FPS_S)); cur = None
    print(f"{len(fr)} quadros; {len(runs)} passagens: {[(round(a), round(b - a, 1)) for a, b in runs]}")


def passes(P):
    import numpy as np
    O = json.load(open(P.PROD / "occl.json"))
    W, H, F = 320, 180, 15
    w, h, x, y = P.crop("scr")
    X0, X1 = x // S, (x + w) // S + 1
    ROWS = max(4, (P.CFG["WALL"][1] - 64) // S)          # a faixa de parede acima da tela (clara e parada)

    def grab(t, n):
        r = subprocess.run([str(vetools.FF), "-nostdin", "-v", "error"] + _hw() + ["-ss", f"{max(0, t):.3f}", "-i", str(P.CAM), "-an",
                            "-frames:v", str(n), "-vf", f"fps={F},scale={W}:{H},format=gray", "-f", "rawvideo", "-"],
                           capture_output=True).stdout
        return np.frombuffer(r, np.uint8).reshape(-1, H, W).astype(np.int16)
    runs, cur = [], None
    for t in [i / O["fps"] for i, m in enumerate(O["mask"]) if m]:
        if cur and t - cur[1] <= 1.0:
            cur[1] = t
        else:
            cur = [t, t]; runs.append(cur)
    out = []
    for a, b in runs:
        t0 = a - 1.5
        fr = grab(t0, int((b - a + 3.0) * F))
        ref = grab(a - 4.0, 1)[0]
        blk = [k for k, f in enumerate(fr) if (np.abs(f[:ROWS, X0:X1] - ref[:ROWS, X0:X1]) > 32).mean(0).max() > 0.5]
        wall = [round(t0 + blk[0] / F - 0.12, 3), round(t0 + (blk[-1] + 1) / F + 0.12, 3)] if blk else None
        out.append(dict(t0=a, t1=b, wall=wall))
        print(f"{a:7.1f}-{b:7.1f}  tela {wall}")
    json.dump(out, open(P.PROD / "passes.json", "w"), indent=0)
    print(f"{len(out)} passagens, {sum(1 for o in out if o['wall'])} cobrem a tela → passes.json")
