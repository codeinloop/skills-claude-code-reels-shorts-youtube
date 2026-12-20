"""Narração gravada (só áudio, a pessoa não aparece) → voice/narration.wav + voice/words.json para um vídeo só de
animação (VOJob do animation/cartoon). Sem voz sintética e sem clone: a voz é a gravação, com os erros cortados.

Fluxo (raiz do repo, python do venv do WhisperX; [GPU] = rode com python -m common.gpu_lock --name <quem> -- …):
    1. ROTEIRO para ler: texto como se fala (números e siglas por extenso, com a pronúncia), 3 s calado no início,
       errou = repete a FRASE INTEIRA. Pode improvisar: o vídeo segue a gravação, não o roteiro.
    2. python -m common.new_job <job> <gravação> --product cartoon --transcribe                         [GPU]
       python -m common.transcript_txt <job>          → transcript/transcript_with_times.txt
    3. python -m animation.narration <job> suggest      → voice/recorded_script.json com uma frase por trecho do WhisperX
       Edite: de cada frase fica a ÚLTIMA versão completa; erro, repetição e começo refeito saem; `spans` = trechos da
       gravação em segundos ([[t0, t1], …], vários se a frase foi emendada); `say` = o que foi dito, palavra por palavra;
       `pause` = silêncio depois da frase; `show_map` = como aparece na legenda ({"trezentos e sessenta": "360"}).
       Janela suspeita (pausa > 0,5 s no meio da frase, palavra esticada): python -m common.retranscribe_window …  [GPU]
    4. python -m animation.narration <job> assemble       → voice/narration.wav + voice/words.json                [GPU]
       Cada frase é transcrita sozinha e comparada com o `say` (nota < 0,90 = repetição escondida ou `say` errado:
       ouça e corrija os spans), e as palavras do `say` são alinhadas no áudio (alinhamento forçado do WhisperX).
    5. cartoon.py com J = VOJob("<job>") e todos os planos em cartoon; o passo `voice` (no lugar de base/face/wide)
       trata a narração e mistura a trilha do tema.

Formato de voice/recorded_script.json:
    {"gravacao": "raw/narration.m4a", "join": 0.12, "pausa": 0.35, "trim_db": -50,
     "lines": [{"id": "gancho", "say": "…", "spans": [[3.20, 6.85]], "pause": 0.4, "show_map": {}}]}
"""
import difflib, json, pathlib, re, subprocess, sys, wave

import numpy as np

from common import vetools

SR = 48000
norm = lambda s: re.sub(r"[^\wà-ú]", "", s.lower())


def opt(name, default=None):
    a = sys.argv
    return a[a.index(name) + 1] if name in a and a.index(name) + 1 < len(a) else default


def read_audio(path, sr=SR):
    raw = subprocess.run([vetools.FFMPEG, "-nostdin", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def record(path, x, sr=SR):
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as o:
        o.setnchannels(1); o.setsampwidth(2); o.setframerate(sr); o.writeframes(pcm.tobytes())


def trim_silence(x, db):
    """tira o silêncio das pontas (janelas de 10 ms abaixo de `db` dBFS), deixando 40 ms de respiro"""
    n = int(0.01 * SR)
    if len(x) < 3 * n:
        return x
    rms = np.sqrt(np.mean(x[: len(x) // n * n].reshape(-1, n) ** 2, axis=1) + 1e-12)
    on = np.where(20 * np.log10(rms) > db)[0]
    if not len(on):
        return x
    a, b = max(0, on[0] * n - int(0.04 * SR)), min(len(x), (on[-1] + 1) * n + int(0.04 * SR))
    return x[a:b]


def suggest(J):
    W = json.loads((J / "transcript" / "words.json").read_text(encoding="utf-8"))
    out = J / "voice" / "recorded_script.json"
    if out.exists():
        raise SystemExit(f"{out} já existe (apague para sugerir de novo)")
    out.parent.mkdir(exist_ok=True)
    lines = []
    for k, s in enumerate(x for x in W.get("segments", []) if x.get("start") is not None):
        lines.append(dict(id=f"f{k + 1:02d}", say=s["text"], spans=[[round(max(0, s["start"] - 0.05), 2), round(s["end"] + 0.1, 2)]],
                          pause=0.35, show_map={}))
    src = vetools.ROOT / W.get("source", "")
    rec = src.relative_to(J).as_posix() if src.is_relative_to(J) else W.get("source", "raw/<gravação>")
    R = dict(_about="uma frase por trecho do WhisperX: apague as versões erradas/repetidas, ajuste spans e say",
             recording=rec, join=0.12, pause=0.35, trim_db=-50, lines=lines)
    out.write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{out}: {len(lines)} frases sugeridas; edite antes de montar")


def apply_show_map(ws, mapping):
    """junta a sequência de palavras faladas de cada chave numa palavra só, como deve aparecer na legenda"""
    for speech, shown in mapping.items():
        target = [norm(x) for x in speech.split() if norm(x)]
        i = 0
        while i + len(target) <= len(ws):
            if [norm(w["word"]) for w in ws[i:i + len(target)]] == target:
                ws[i:i + len(target)] = [dict(word=shown, start=ws[i]["start"], end=ws[i + len(target) - 1]["end"])]
            i += 1
    return ws


def assemble(J):
    V = J / "voice"
    R = json.loads((V / opt("--script", "recorded_script.json")).read_text(encoding="utf-8"))
    rec = J / R["recording"] if not pathlib.Path(R["recording"]).is_absolute() else pathlib.Path(R["recording"])
    vetools.gpu_free_or_exit()
    from common import whisper                       # só no venv do WhisperX
    w = read_audio(rec)
    ramp, trim = int(0.008 * SR), R.get("trim_db", -50)
    M = whisper.Models("pt")
    am, meta = M.align
    narr, words, lines, t = [], [], [], 0.0
    T = V / "takes"
    T.mkdir(exist_ok=True)
    worst = []
    for L in R["lines"]:
        parts = []
        for k, (t0, t1) in enumerate(L["spans"]):
            seg = w[int(t0 * SR):int(t1 * SR)].copy()
            seg[:ramp] *= np.linspace(0, 1, ramp)
            seg[-ramp:] *= np.linspace(1, 0, ramp)
            if k:
                parts.append(np.zeros(int(L.get("join", R.get("join", 0.12)) * SR), np.float32))
            parts.append(seg)
        x = trim_silence(np.concatenate(parts), trim)
        record(T / f"{L['id']}.wav", x)                   # a tomada da frase, para ouvir
        x16 = whisper.audio(T / f"{L['id']}.wav")
        heard = M.text(x16)
        score = difflib.SequenceMatcher(a=[norm(s) for s in L["say"].split() if norm(s)],
                                       b=[norm(s) for s in heard.split() if norm(s)], autojunk=False).ratio()
        al = M.wx.align([dict(text=L["say"], start=0.0, end=len(x) / SR)], am, meta, x16, M.dev, return_char_alignments=False)
        ws = [dict(word=v["word"], start=round(t + v["start"], 3), end=round(t + v["end"], 3))
              for v in al["word_segments"] if "start" in v]
        ws = apply_show_map(ws, L.get("show_map", {}))
        for v in ws:
            v["line"] = L["id"]
        words += ws
        lines.append(dict(id=L["id"], t0=round(t, 3), t1=round(t + len(x) / SR, 3)))
        narr.append(x)
        pause = L.get("pause", R.get("pause", 0.35))
        narr.append(np.zeros(int(pause * SR), np.float32))
        print(f"  {L['id']:12s} {len(x) / SR:5.2f} s  score {score:.2f}  {'' if score >= 0.9 else 'OUÇA: ' + heard[:90]}")
        if score < 0.9:
            worst.append(L["id"])
        t += len(x) / SR + pause
    y = np.concatenate(narr)
    record(V / "narration.wav", y)
    (V / "words.json").write_text(json.dumps(dict(dur=round(len(y) / SR, 3), recording=R["recording"], lines=lines, words=words),
                                             ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{V / 'narration.wav'}: {len(y) / SR:.1f} s, {len(lines)} frases, {len(words)} palavras")
    if worst:
        print(f"frases com score < 0,90 (repetição escondida, say diferente do dito ou corte em voz): {', '.join(worst)}")


def main():
    args = [a for i, a in enumerate(sys.argv[1:], 1) if not a.startswith("--") and sys.argv[i - 1] != "--script"]
    if len(args) != 2 or args[1] not in ("suggest", "assemble"):
        raise SystemExit(__doc__)
    J = vetools.job_dir(args[0])
    (suggest if args[1] == "suggest" else assemble)(J)


if __name__ == "__main__":
    main()
