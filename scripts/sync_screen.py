#!/usr/bin/env python3
"""Offset between a screen recording and the camera, by audio cross-correlation.

usage: sync_screen.py <job> --camera raw/CAM.mov --screen raw/SCREEN.mov
Writes projects/<job>/transcript/screen_sync.json with  screen_t = camera_t + screen_offset_s.

Coarse: 100 Hz RMS envelopes of both (16 kHz mono), FFT cross-correlation over the full length.
Fine: 8 kHz waveform correlation in a ±1 s window around the coarse offset, in 3 camera windows
(start / middle / end, 20 s each). offset = median of the 3, drift_s = max - min.
Exit 2 when the coarse peak is not clear (peak / median(|corr|) < 8): audio missing or unrelated.
Run with the whisperx venv's python (numpy): ~/.cache/video-editor/whisperx-venv/{bin/python,Scripts/python.exe}.
"""
import argparse, json, pathlib, subprocess, sys
import numpy as np
import vetools

FF = vetools.FFMPEG
ROOT = pathlib.Path(__file__).resolve().parent.parent
SR = 16000


def pcm(path, sr):
    raw = subprocess.run([FF, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def envelope(x, hop):
    m = len(x) // hop * hop
    e = np.sqrt((x[:m].reshape(-1, hop) ** 2).mean(1))
    return (e - e.mean()) / (e.std() + 1e-9)


def xcorr(a, b):
    """(lag, quality): b[t] ~ a[t - lag]. lag in samples, may be negative."""
    n = 1 << (len(a) + len(b) - 1).bit_length()
    c = np.fft.irfft(np.fft.rfft(b, n) * np.conj(np.fft.rfft(a, n)), n)
    k = int(np.argmax(c))
    lag = k - n if k > n // 2 else k
    return lag, float(c[k] / (np.median(np.abs(c)) + 1e-12))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("job"); ap.add_argument("--camera", required=True); ap.add_argument("--screen", required=True)
    a = ap.parse_args()
    jdir = ROOT / "projects" / a.job
    cam_p, scr_p = jdir / a.camera, jdir / a.screen
    cam, scr = pcm(cam_p, SR), pcm(scr_p, SR)
    hop = SR // 100
    lag, q = xcorr(envelope(cam, hop), envelope(scr, hop))
    coarse = lag / 100.0
    print(f"coarse offset {coarse:+.2f} s, peak quality {q:.1f}")
    if q < 8:
        sys.exit(2)
    cam8 = cam[: len(cam) // 2 * 2].reshape(-1, 2).mean(1)
    scr8 = scr[: len(scr) // 2 * 2].reshape(-1, 2).mean(1)
    cam_dur, scr_dur = len(cam8) / 8000, len(scr8) / 8000
    lo, hi = max(0, -coarse) + 5, min(cam_dur, scr_dur - coarse) - 25
    windows = []
    for t0 in (lo, (lo + hi) / 2, hi):
        aa = cam8[int(t0 * 8000): int((t0 + 20) * 8000)]
        s0 = t0 + coarse - 1
        bb = scr8[int(s0 * 8000): int((s0 + 22) * 8000)]
        l2, q2 = xcorr(aa, bb)
        off = s0 + l2 / 8000 - t0
        windows.append({"camera_t": round(t0, 2), "offset_s": round(off, 4), "quality": round(q2, 1)})
        print(f"  window @{t0:7.1f}s -> offset {off:+.4f} s (q {q2:.1f})")
    offs = [w["offset_s"] for w in windows]
    out = {"camera": a.camera, "screen": a.screen,
           "screen_offset_s": round(float(np.median(offs)), 4),
           "meaning": "screen_t = camera_t + screen_offset_s",
           "drift_s": round(max(offs) - min(offs), 4), "windows": windows,
           "method": "audio cross-correlation, 100 Hz envelope + 8 kHz waveform refine (3 windows)",
           "audio_master": "camera; screen audio unused"}
    (jdir / "transcript").mkdir(exist_ok=True)
    json.dump(out, open(jdir / "transcript" / "screen_sync.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
