#!/usr/bin/env python3
"""Snap word-based cuts to the real audio, and audit them. Used by the jobs' build scripts.

WhisperX word times sit *inside* the real onset, stretch the last word before a pause over the
pause, and can glue an abandoned take onto the next one ("o futuro … o futuro do …" became one
2.7 s "futuro"). A cut placed on those times with a fixed pad clips words. Here each cut moves to
the camera audio itself (10 ms RMS frames): into the silence before a word's voiced onset / after
its voiced offset, or — when speech runs on with no silence — to the quietest frame between the
two words, never past the neighbouring word's onset.

    import cut_audit
    A = cut_audit.Audio(job_dir / "transcript" / "audio.wav")
    sp = cut_audit.spans(A, WORDS, a, b)          # [[s, e], ...] camera seconds

    python scripts/cut_audit.py <job> <a-b> [<a-b> ...]   # snapped spans + flags for review
"""
import json, pathlib, sys, wave
import numpy as np

HOP = 0.01               # frame (s)
PRE, POST = 0.05, 0.08   # silence kept before the onset / after the offset, when there is that much
GAP = 0.25               # silence between kept words longer than this becomes a cut
MIN_SIL = 0.12           # a word has ended when this much silence follows it


class Audio:
    def __init__(self, wav):
        w = wave.open(str(wav))
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        if w.getnchannels() > 1:
            x = x.reshape(-1, w.getnchannels()).mean(1)
        f = int(sr * HOP)
        n = len(x) // f
        self.db = 20 * np.log10(np.sqrt((x[: n * f].reshape(n, f) ** 2).mean(1)) + 1e-9)
        floor, speech = np.percentile(self.db, 10), np.percentile(self.db, 95)
        self.thr = max(floor + 15, speech - 45)     # low enough to keep s/f/x tails, above room noise
        self.sil = self.db < self.thr

    def fr(self, t):
        return int(np.clip(round(t / HOP), 0, len(self.db) - 1))

    def quietest(self, t0, t1):
        a, b = self.fr(t0), max(self.fr(t1), self.fr(t0) + 1)
        return (a + int(np.argmin(self.db[a:b]))) * HOP

    def voiced_runs(self, t0, t1, min_len=0.06):
        a, b = self.fr(t0), self.fr(t1)
        out, cur = [], None
        for i in range(a, b):
            if not self.sil[i]:
                cur = [i, i + 1] if cur is None else [cur[0], i + 1]
            elif cur:
                out.append(cur); cur = None
        if cur: out.append(cur)
        return [(x * HOP, y * HOP) for x, y in out if (y - x) * HOP >= min_len]


def onset(A, W, i):
    """(cut, voice_onset, connected) before word i"""
    w = W[i]
    lo = max(W[i - 1]["start"] + 0.08 if i else 0.0, w["start"] - 0.45)
    k = A.fr(w["start"] + 0.03)
    while k > A.fr(lo) and not A.sil[k]:
        k -= 1
    if A.sil[k]:                                   # silence found: onset is the frame after it
        on = (k + 1) * HOP
        j = k
        while j > A.fr(lo) and A.sil[j - 1]:
            j -= 1
        return max(j * HOP, on - PRE), on, False
    t = A.quietest(max(lo, w["start"] - 0.15), w["start"] + 0.02)
    return t, t, True


def offset(A, W, i):
    """(cut, voice_offset, connected) after word i — ignores a WhisperX end stretched over a pause"""
    w = W[i]
    nx = W[i + 1]["start"] if i + 1 < len(W) else w["end"] + 2
    # the next word's WhisperX start can be glued to this word too ("gente" 43.56 → "e" 43.575, real "e" at 43.86):
    # look past it, but accept a silence only if at most 0.12 s of voice lies beyond that start
    hi = min(nx + 0.4, w["start"] + 2.5, max(w["end"], w["start"] + 0.1) + 0.6)
    need = int(round(MIN_SIL / HOP))
    k, run = A.fr(w["start"] + 0.06), 0
    while k < A.fr(hi):
        run = run + 1 if A.sil[k] else 0
        if run >= need or (run and k + 1 >= A.fr(hi)):
            off = (k - run + 1) * HOP
            if off > nx + 0.12:
                break
            return min(off + POST, (k + 1) * HOP if run < need else off + POST), off, False
        k += 1
    t = A.quietest(max(w["start"] + 0.06, min(w["end"], nx) - 0.06),
                   max(min(nx, max(w["end"], w["start"] + 0.12) + 0.35), w["start"] + 0.12))
    return t, t, True


def spans(A, W, a, b, gap=GAP, flags=None, end=None):
    """words a..b (inclusive) → [[s, e], ...] camera seconds, split where silence > gap"""
    out = []
    s, _, c = onset(A, W, a)
    if c and flags is not None: flags.append(f"#{a} '{W[a]['word']}' starts glued to the previous word (cut at quietest frame {s:.2f})")
    for k in range(a, b):
        e, off, c1 = offset(A, W, k)
        s2, on, c2 = onset(A, W, k + 1)
        if on - off > gap:          # also when glued: an abandoned take between two kept words leaves a long "gap"
            out.append([s, e]); s = s2
    e, _, c = offset(A, W, b)
    if c and flags is not None: flags.append(f"#{b} '{W[b]['word']}' runs into the next word (cut at quietest frame {e:.2f})")
    if end is not None:
        e = min(e, end)
    out.append([s, e])
    return [[round(x, 3), round(y, 3)] for x, y in out]


def audit(A, W, a, b, sp):
    """flags: words WhisperX stretched (a pause or a glued retake inside), voice nobody accounts for"""
    fl = []
    for i in range(a, b + 1):
        w = W[i]
        runs = A.voiced_runs(w["start"], w["end"])
        if w["end"] - w["start"] > 1.0 and len(runs) > 1 and runs[-1][0] - runs[0][1] > 0.3:
            fl.append(f"#{i} '{w['word']}' {w['start']:.2f}-{w['end']:.2f} spans separate voice {[(round(x, 2), round(y, 2)) for x, y in runs]} — retake glued on?")
    for s, e in sp:
        for x, y in A.voiced_runs(s, e, 0.08):
            if not any(W[i]["start"] - 0.2 < y and x < offset(A, W, i)[1] + 0.1 for i in range(a, b + 1)):
                fl.append(f"voice {x:.2f}-{y:.2f} in span {s:.2f}-{e:.2f} matches no kept word — stutter / dropped word?")
    return fl


if __name__ == "__main__":
    job = pathlib.Path(__file__).resolve().parent.parent / "projects" / sys.argv[1]
    W = json.load(open(job / "transcript" / "words.json", encoding="utf-8"))["words"]
    A = Audio(job / "transcript" / "audio.wav")
    print(f"threshold {A.thr:.1f} dB")
    for r in sys.argv[2:]:
        a, b = map(int, r.split("-"))
        fl = []
        sp = spans(A, W, a, b, flags=fl)
        fl += audit(A, W, a, b, sp)
        print(f"{a}-{b} {' '.join(w['word'] for w in W[a:b + 1])}")
        print("   spans", sp, " was", [round(W[a]['start'] - 0.06, 2), round(min(W[b]['end'], W[b]['start'] + 0.8) + 0.08, 2)])
        for f in fl:
            print("   !", f)
