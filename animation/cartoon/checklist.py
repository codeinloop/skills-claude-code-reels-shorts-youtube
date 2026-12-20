"""Checklist antes do render 4K de um vídeo cartoon-explicativo: confere de uma vez o que costuma voltar depois de gastar
5–10 min de GPU num render.

  corte    ritmo de Reels no cut.json, notas de bruto e LUT, LUT que não é cópia da de outro job, retake_scan rodado
           depois da última mudança do corte (e o que ele ainda acusa)
  base     base.mp4 mais nova que o corte e com a duração do plano; verify_cut rodado sobre esta base e batendo palavra a
           palavra; pedaços que começam ou terminam em voz; face.json desta base
  visual   wide e comp em dia; tese no lugar do texto do modelo; planos contínuos de 0 ao fim; cenas que existem; plano
           longo, câmera cheia demais, tela parada > 3 s; título que não é palavra dita perto daquele instante; sons fora de
           −30…−16 dB; rosto perdido no fim de um pedaço (olhar para fora); layout (hyperframes validate; --quick pula)
  copy     POST: 3 títulos (chamativo, SEO, neutro), legenda curta, descrição ≤ 5000, tags ≤ 500, sem texto do modelo;
           3 capas 2160x3840 + 1280
  máquina  espaço livre no disco do repo e no temporário do render, outro trabalho na GPU

uso (raiz do repo, python do venv do WhisperX):  python -m animation.cartoon.checklist <job> [--quick]
Sai com 1 se houver FALHA (não renderize); avisos não bloqueiam, mas leia cada um.
"""
import difflib, importlib.util, json, pathlib, re, shutil, struct, sys

from common import vetools
from common.cut import normalize

RES = {"FALHA": 0, "AVISO": 0, "ok": 0}
norm = lambda w: re.sub(r"[^\wà-ú]", "", w.lower())


def rep(level, msg):
    RES[level] += 1
    print(f"  {level:5s}  {msg}")


def sec(name):
    print(f"\n{name}")


def mtime(p):
    p = pathlib.Path(p)
    return p.stat().st_mtime if p.exists() else 0.0


def newer(a, *bs):
    """a existe e é mais novo que todos os bs que existem"""
    return mtime(a) > 0 and all(mtime(a) >= mtime(b) for b in bs)


def png_size(p):
    with open(p, "rb") as f:
        h = f.read(24)
    return struct.unpack(">II", h[16:24]) if h[:8] == b"\x89PNG\r\n\x1a\n" else (0, 0)


def load(job):
    jdir = vetools.job_dir(job)
    prod = jdir / "cartoon"
    if not (prod / "cartoon.py").exists():
        raise SystemExit(f"{prod / 'cartoon.py'} não existe: este checklist é para o estilo cartoon-explicativo")
    spec = importlib.util.spec_from_file_location("cartoon_job", prod / "cartoon.py")
    M = importlib.util.module_from_spec(spec)
    argv, sys.argv = sys.argv, [str(prod / "cartoon.py")]            # o Kit lê --theme do argv: aqui, o tema do job
    try:
        spec.loader.exec_module(M)
    finally:
        sys.argv = argv
    return jdir, prod, M.J, M.KIT


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        raise SystemExit(__doc__)
    JDIR, PROD, J, KIT = load(args[0])
    CUT, SPEC = J.CUT, getattr(J, "SPEC", {})
    WORDS = JDIR / "transcript" / "words.json"
    BASE, CAT = KIT.BASE, KIT.SEGS / "cat.mov"
    WIDE, INDEX = KIT.COMP / "assets" / "cam_wide.mp4", KIT.COMP / "index.html"
    print(f"== {J.NAME}  ({KIT.SLUG}, {J.MAIN:.2f} s, "
          + ("só narração" if KIT.VO else f"{len(J.PIECES)} pedaços") + f", {len(KIT.SHOTS)} planos)")

    needs_face = any(s["mode"] != "cartoon" for s in KIT.SHOTS)
    if KIT.VO:                                   # só narração: a voz é voice/narration.wav, sem corte de câmera
        BASE = KIT.COMP / "assets" / "voice.m4a"
        CUT = J.JOB / "voice" / "words.json"
        sec("narração")
        rot = J.JOB / "voice" / "recorded_script.json"
        if not J.NARR.exists() or not CUT.exists():
            rep("FALHA", f"narração não montada: python -m animation.narration {J.NAME} assemble")
        elif rot.exists() and not newer(CUT, rot):
            rep("FALHA", "voice/words.json é de antes da última mudança do recorded_script.json: monte de novo")
        else:
            rep("ok", f"narração {J.MAIN:.2f} s, {len(J.LINES)} frases, {len(J.WORDS)} palavras")
        if not newer(BASE, J.NARR):
            rep("FALHA", f"voice.m4a falta ou é de antes da narração: python projects/{J.NAME}/cartoon/cartoon.py voice")
        if needs_face:
            rep("FALHA", "plano com câmera num vídeo só de narração: todos os planos são cartoon")
    else:
        # -------------------------------------------------------------- corte
        sec("cut")
        g, pi, jo = SPEC.get("gap", 0.5), SPEC.get("pad_in", 0.07), SPEC.get("join", 0.6)
        if g <= 0.3 and pi == 0 and jo <= 0.3:
            rep("ok", f"ritmo de Reels (gap {g}, pad_in {pi}, join {jo})")
        else:
            rep("AVISO", f"ritmo de Stories no cut.json (gap {g}, pad_in {pi}, join {jo}): o cartoon pede 0.25 / 0 / 0.25")
        for k in ("_lut_note",):
            v = SPEC.get(k, "")
            if SPEC.get("lut") and (not v or re.search(r"<|\?", v)):
                rep("AVISO", f"{k} vazio ou com texto do modelo: {v[:90]!r} (diga de onde veio a LUT e como a pele ficou)")
        if SPEC.get("lut"):
            lut = vetools.ROOT / SPEC["lut"]
            if not lut.exists():
                rep("FALHA" if not (J.GRADED and J.GRADED.exists()) else "AVISO", f"LUT não existe: {SPEC['lut']}")
            else:
                data = lut.read_bytes()
                twins = [f.name for f in lut.parent.glob("*.cube") if f != lut and f.stat().st_size == len(data)
                         and f.read_bytes() == data and mtime(f) <= mtime(lut)]
                if twins and not any(t.rsplit(".", 1)[0].split("_")[0] in SPEC.get("_lut_note", "") for t in twins):
                    rep("AVISO", f"LUT idêntica a {', '.join(twins)}: só vale para a mesma gravação (diga isso na _lut_nota); "
                                 "meça a pele com python -m common.skin_measure")
                else:
                    rep("ok", f"LUT {lut.name}")
        scan = PROD / "retake_scan.json"
        if not scan.exists():
            rep("AVISO", f"retake_scan não rodou: python -m common.retake_scan {J.NAME} --cut cartoon --run")
        else:
            S = json.load(open(scan, encoding="utf-8"))
            if not newer(scan, CUT, WORDS):
                rep("AVISO", "retake_scan.json é de antes da última mudança do cut.json: rode de novo")
            strong = [d for w in S.get("windows", []) for d in w.get("diffs", []) if d.get("strong")]
            ran = any("diffs" in w for w in S.get("windows", []))
            if not ran:
                rep("AVISO", "retake_scan rodou sem --run (só listou as janelas, não retranscreveu)")
            uniq = {}                                   # janelas que se cruzam veem a mesma diferença: uma vez só
            for d in sorted(strong, key=lambda d: d["t"]):
                uniq.setdefault((d["op"], round(d["t"], 1), d["heard"].lower().strip(".,"), d["expected"].lower()), d)
            if uniq:
                sig = {"extra": "+", "missing": "-", "swapped": "~"}
                rep("AVISO", f"retake_scan: {len(uniq)} diferença(s) forte(s) entre o words.json e a retranscrição (ouça cada uma; "
                             "resolvida = anote em _out_notes): " + ", ".join(
                                 f"@{d['t']:.2f} {sig.get(d['op'], d['op'])}{(d['heard'] or d['expected']).strip()}"
                                 + (f" (era {d['expected']})" if d["op"] == "swapped" else "") for d in uniq.values()))
            for e in S.get("edges", []) + S.get("repeats", []):
                rep("AVISO", f"retake_scan: {e.get('msg', e)}")
            if ran and not strong and not S.get("edges") and not S.get("repeats"):
                rep("ok", "retake_scan limpo")

        # -------------------------------------------------------------- base
        sec("base")
        if not BASE.exists():
            rep("FALHA", f"base.mp4 não existe: python projects/{J.NAME}/cartoon/cartoon.py base")
        else:
            d = vetools.dur(BASE)
            if not newer(BASE, CUT, WORDS):
                rep("FALHA", "base.mp4 é de antes da última mudança do corte: refaça base → verify_cut → face")
            elif abs(d - J.MAIN) > 0.05:
                rep("FALHA", f"base.mp4 tem {d:.2f} s e o plano do corte {J.MAIN:.2f} s: refaça a base")
            else:
                rep("ok", f"base.mp4 {d:.2f} s, em dia com o corte")
        vj = KIT.SEGS / "_verify" / "base_words.json"          # common.verify_cut grava ao lado da base
        if not vj.exists():
            rep("FALHA", f"verify_cut não rodou: python -m common.verify_cut {J.NAME} --cut cartoon")
        elif not newer(vj, CAT):
            rep("FALHA", "verify_cut é de uma base anterior: rode de novo")
        else:
            want = [x for x in (normalize(w) for w in J.expected_text()) if x]
            got = [x for x in (normalize(w["word"]) for w in json.load(open(vj, encoding="utf-8"))) if x]
            hard, soft, spelling = [], [], []
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(a=want, b=got, autojunk=False).get_opcodes():
                if op == "equal":
                    continue
                a, b = want[i1:i2], got[j1:j2]
                d = f"'{' '.join(a)}' → '{' '.join(b)}'"
                if op == "replace" and (len(a) == len(b) and all(difflib.SequenceMatcher(a=x, b=y).ratio() >= 0.5 for x, y in zip(a, b))
                                        or difflib.SequenceMatcher(a="".join(a), b="".join(b)).ratio() >= 0.7):
                    spelling.append(d)          # a mesma palavra escrita de outro jeito (termo em inglês, sigla, nome)
                elif max(len(a), len(b)) <= 1 and all(len(x) <= 3 for x in a + b):
                    soft.append(d)
                else:
                    hard.append(d)
            if hard:
                rep("FALHA", f"verify_cut não bate: {'; '.join(hard[:6])}" + (" …" if len(hard) > 6 else ""))
            elif soft:
                rep("AVISO", f"verify_cut: só palavras curtas diferentes ({'; '.join(soft[:8])}): ouça esses pontos")
            else:
                rep("ok", f"verify_cut bate palavra a palavra ({len(want)} palavras)"
                          + (f"; só grafia diferente: {'; '.join(spelling[:6])}" if spelling else ""))
        # ponta de pedaço em voz: só nas emendas de verdade (pedaços seguidos na câmera não são corte)
        cuts = [(k, "início", p["a0"]) for k, p in enumerate(J.PIECES) if k == 0 or abs(p["a0"] - J.PIECES[k - 1]["a1"]) > 1e-3]
        cuts += [(k, "fim", p["a1"]) for k, p in enumerate(J.PIECES)
                   if k == len(J.PIECES) - 1 or abs(J.PIECES[k + 1]["a0"] - p["a1"]) > 1e-3]
        for k, tag, t in sorted(cuts, key=lambda x: x[2]):
            db = max(J.A.db[J.A.fr(t) - 1], J.A.db[J.A.fr(t)])
            if db > J.A.thr + 12:
                rep("AVISO", f"pedaço {k} ({J.PIECES[k]['seg']}) {tag} @{t:.2f}s cai em voz ({db:.0f} dB, limiar {J.A.thr:.0f}): "
                             "soa como erro de pronúncia; prenda o corte num quadro quieto com start/end no cut.json")
        if needs_face and not newer(KIT.FACEJSON, BASE):
            rep("FALHA", f"face.json é de antes da base atual: python projects/{J.NAME}/cartoon/cartoon.py face")
        elif needs_face:
            rep("ok", "face.json desta base")

    # -------------------------------------------------------------- visual
    sec("visual")
    srcs = [PROD / "cartoon.py", CUT, BASE, KIT.SCENES] + ([KIT.FACEJSON] if needs_face else [])
    if not newer(WIDE, BASE):
        rep("FALHA", f"cam_wide.mp4 falta ou é de antes da base: python projects/{J.NAME}/cartoon/cartoon.py "
                     + ("voice" if KIT.VO else "wide"))
    info = KIT._comp_info()
    if not newer(INDEX, WIDE, *srcs):
        late = [p.name for p in srcs + [WIDE] if mtime(p) > mtime(INDEX)]
        rep("FALHA", f"comp desatualizado ({', '.join(late) or 'index.html não existe'} mudou depois): comp, check e snaps de novo")
    elif info["total"] < info["main"] - 0.05:
        rep("FALHA", f"comp cortado em {info['total']:.1f} s (--until): rode comp sem --until antes do render final")
    else:
        rep("ok", f"wide e comp em dia (tema {info['theme']})")
    l1, l2 = KIT.TITLE
    if "TESE EM" in l1 or "PALAVRAS DITAS" in l2:
        rep("FALHA", f"tese da faixa ainda é o texto do modelo: {l1} {l2}")
    else:
        rep("ok", f"tese: {l1} {l2}")
    sh = sorted(KIT.SHOTS, key=lambda s: s["t"])
    holes = [(round(a["t"] + a["d"], 2), round(b["t"], 2)) for a, b in zip(sh, sh[1:]) if abs(a["t"] + a["d"] - b["t"]) > 0.02]
    if sh[0]["t"] > 0.02 or abs(sh[-1]["t"] + sh[-1]["d"] - KIT.MAIN) > 0.05 or holes:
        rep("FALHA", f"planos não cobrem 0–{KIT.MAIN:.2f} sem buraco: começo {sh[0]['t']}, fim {sh[-1]['t'] + sh[-1]['d']:.2f}, "
                     f"buracos/sobras {holes[:5]}")
    js = KIT.SCENES.read_text(encoding="utf-8") if KIT.SCENES.exists() else ""
    have = set(re.findall(r"SCN\.(\w+)\s*=", js))
    miss = sorted({s["scene"] for s in sh if s.get("scene") and s["scene"] not in have})
    if miss:
        rep("FALHA", f"cena sem SCN.<nome> em {KIT.SCENES.name}: {', '.join(miss)}")
    modes = {}
    for s in sh:
        modes[s["mode"]] = modes.get(s["mode"], 0) + s["d"]
    rep("ok", "modos: " + ", ".join(f"{k} {v / KIT.MAIN:.0%}" for k, v in sorted(modes.items())) + f" em {len(sh)} planos")
    BR = [(b["t"], b["t"] + b["d"]) for b in KIT.BROLL]                 # vídeo tocando no painel, ou plano cam (o rosto
    BR += [(s["t"], s["t"] + s["d"]) for s in KIT.SHOTS if s["mode"] == "cam"]     # falando é o conteúdo)
    moving = lambda a, b: any(x <= a + 0.1 and b - 0.1 <= y for x, y in BR)
    for s in sh:
        if s["d"] > 10.5 and not moving(s["t"], s["t"] + s["d"]):
            rep("AVISO", f"plano {s['mode']} {s.get('scene') or ''} @{s['t']:.2f} dura {s['d']:.1f} s (frase de 2–7 s, até 10 s)")
    cams = [s for s in sh if s["mode"] == "cam"]
    if len(cams) > 3 or any(s["d"] > 5.5 for s in cams):
        rep("AVISO", f"câmera cheia {len(cams)} vezes ({', '.join('%.1f+%.1fs' % (s['t'], s['d']) for s in cams)}): curta, 2 ou 3 no máximo")
    ts = sorted({round(s["t"], 2) for s in sh} | {round(w[2], 2) for h in KIT.HEADS for r in h["rows"] for w in r} |
                {round(v, 2) for s in sh for v in (s.get("b") or {}).values() if isinstance(v, (int, float))} |
                (set(KIT.cuts()) if KIT.JUMP else set()))
    gaps = sorted(((round(b - a, 2), round(a, 2)) for a, b in zip(ts, ts[1:] + [KIT.MAIN]) if not moving(a, b)), reverse=True)
    for d, a in gaps:
        if d > 3.0:
            rep("AVISO", f"nada novo na tela de {a:.2f} por {d:.1f} s (até ≈ 2,8 s): snaps nesse trecho")
    if not gaps or gaps[0][0] <= 3.0:
        rep("ok", "tela nunca parada > 3 s (maiores: " + ", ".join(f"{d:.1f} s em {a:.1f}" for d, a in gaps[:3]) + ")")
    said = [(J.otime(i), norm(KIT.FIX.get(i, J.WORDS[i]["word"]))) for s in J.SEQ for i in range(s["w"][0], s["w"][1] + 1)]
    said = [(t, w) for t, w in said if t is not None and w]
    for h in KIT.HEADS:
        for r in h["rows"]:
            for w in r:
                x = norm(w[0])
                if x and not any(abs(t - w[2]) <= 2.5 and (y == x or (len(x) > 3 and (y.startswith(x) or x.startswith(y)))
                                                          or difflib.SequenceMatcher(a=x, b=y).ratio() >= 0.8) for t, y in said):
                    rep("AVISO", f"título '{w[0]}' @{w[2]:.2f} ({h.get('name', '')}): não achei essa palavra dita até 2,5 s dali")
    for name, t, gdb in KIT.SFX:
        if not (-30 <= gdb <= -16) or not (0 <= t < KIT.MAIN):
            rep("AVISO", f"som {name} @{t:.2f} {gdb} dB (faixa −30…−16, dentro de 0–{KIT.MAIN:.1f} s)")
    if needs_face and KIT.FACEJSON.exists():
        F = json.load(open(KIT.FACEJSON, encoding="utf-8"))
        lost = {round(b[0], 2) for b in F["boxes"] if len(b) < 5 or b[1] is None}
        for k, p in enumerate(J.PIECES):
            if k + 1 < len(J.PIECES) and abs(J.PIECES[k + 1]["a0"] - p["a1"]) < 1e-3:
                continue
            t1 = p["t0"] + p["a1"] - p["a0"]
            bad = sorted(t for t in lost if t1 - 0.8 <= t < t1)
            if bad:
                rep("AVISO", f"pedaço {k} ({p['seg']}) termina em {t1:.2f}: rosto perdido em {bad} (olhou para fora, ou o Haar "
                             f"falhou: snaps {' '.join(f'{x:.2f}' for x in bad)}; se for o olhar, corte antes com 'end' no cut.json)")
    if "--quick" in sys.argv:
        rep("AVISO", "layout não conferido (--quick): o render roda o check antes de começar")
    elif INDEX.exists():
        try:
            KIT.check()
            rep("ok", "layout: rosto livre, tudo dentro da margem")
        except SystemExit as e:
            rep("FALHA", f"layout: {e}")

    # -------------------------------------------------------------- copy e capas
    sec("copy e capas")
    post = PROD / f"{KIT.SLUG}_POST.txt"
    if not post.exists():
        rep("AVISO", f"POST não existe: {post.relative_to(JDIR)} (3 títulos, capas, legenda, descrição, tags)")
    else:
        txt = post.read_text(encoding="utf-8")
        heads = ["TÍTULOS", "CAPAS", "CAPTIONS / DESCRIÇÃO", "TAGS DO YOUTUBE"]
        pos = {h: m.start() for h in heads for m in [re.search(rf"^{re.escape(h)}\s*$", txt, re.M)] if m}
        for h in heads:
            if h not in pos:
                rep("AVISO", f"POST sem a seção {h}")
        order = sorted(pos.items(), key=lambda x: x[1])
        part = {h: txt[p + len(h): (order[k + 1][1] if k + 1 < len(order) else len(txt))].strip() for k, (h, p) in enumerate(order)}
        left = sorted(set(re.findall(r"<[^<>\n]{2,60}>", txt)))
        if left:
            rep("FALHA", f"POST com texto do modelo: {', '.join(left[:5])}")
        titles = part.get("TÍTULOS", "")
        if not all(re.search(rf"^{n}\. {k}:\s*(.+)$", titles, re.M) for n, k in ((1, "Chamativo"), (2, "SEO"), (3, "Neutro"))):
            rep("AVISO", "TÍTULOS com '1. Chamativo:', '2. SEO:' e '3. Neutro:' (o mesmo das 3 capas)")
        else:
            rep("ok", "3 títulos")
        desc = part.get("CAPTIONS / DESCRIÇÃO", "")
        if len(desc) > 5000:
            rep("FALHA", f"descrição com {len(desc)} caracteres (YouTube aceita 5000)")
        elif desc:
            rep("ok", f"descrição {len(desc)} caracteres")
        tags = part.get("TAGS DO YOUTUBE", "")
        if len(tags) > 500:
            rep("FALHA", f"tags do YouTube com {len(tags)} caracteres (≤ 500)")
    cap = JDIR / "covers"
    miss, small, old = [], [], []
    for kind in ("", "_seo", "_neutral"):
        png, jpg = cap / f"{KIT.SLUG}_cover{kind}_4k.png", cap / f"{KIT.SLUG}_cover{kind}_1280.jpg"
        miss += [f.name for f in (png, jpg) if not f.exists()]
        if png.exists():
            if png_size(png) != (2160, 3840):
                small.append(f"{png.name} {png_size(png)}")
            if mtime(png) < mtime(BASE):
                old.append(png.name)
    if miss:
        rep("AVISO", f"capas faltando: {', '.join(miss)} (python -m animation.covers {J.NAME})")
    if small:
        rep("FALHA", f"capa fora de 2160x3840: {', '.join(small)}")
    if old:
        rep("AVISO", f"capas feitas antes da base atual (o quadro pode ter mudado): {', '.join(old)}")
    if not (miss or small or old):
        rep("ok", "3 capas 2160x3840 + 1280")

    # -------------------------------------------------------------- máquina
    sec("máquina")
    for d in sorted({pathlib.Path(vetools.ROOT).anchor, pathlib.Path(vetools.tmp_dir()).anchor}):
        free = shutil.disk_usage(d).free / 2 ** 30
        (rep("AVISO", f"{d} com {free:.0f} GB livres (render 4K + temporário: deixe ≥ 15 GB; aponte VE_TMP para outro disco)")
         if free < 15 else rep("ok", f"{d} {free:.0f} GB livres"))
    busy = vetools.gpu_jobs()
    if busy:
        rep("AVISO", "GPU em uso por outro trabalho (render junto com WhisperX trava): "
            + "; ".join(f"{pid} {cmd[:80]}" for pid, cmd in busy))
    else:
        rep("ok", "GPU livre")
    if KIT.OUT.exists() and newer(KIT.OUT, INDEX):
        rep("ok", f"já existe um 4K desta composição: {KIT.OUT.name} (renderize de novo só se algo mudou)")

    print(f"\n{RES['FALHA']} falha(s), {RES['AVISO']} aviso(s), {RES['ok']} ok")
    if RES["FALHA"]:
        print("não renderize: resolva as falhas")
        sys.exit(1)
    print(f"pode renderizar: python -m common.gpu_lock --name <quem> -- python projects/{J.NAME}/cartoon/cartoon.py render")


if __name__ == "__main__":
    main()
