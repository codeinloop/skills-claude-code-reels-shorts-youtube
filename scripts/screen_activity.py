#!/usr/bin/env python3
"""media/tela_sync_30p.mov -> transcript/screen_act.npy: fraction of changed pixels per 0.5 s
(camera time, because tela_sync is already re-timed). Used by plan_cuts.py to keep pauses
where a demo is happening on screen.  usage: screen_activity.py <job>"""
import pathlib, subprocess, sys
import numpy as np
import vetools

FF = vetools.FFMPEG
ROOT = pathlib.Path(__file__).resolve().parent.parent
W, H = 192, 108

jdir = ROOT / "projects" / sys.argv[1]
raw = subprocess.run([FF, "-v", "error", "-i", str(jdir / "media" / "tela_sync_30p.mov"),
                      "-vf", f"fps=2,scale={W}:{H},format=gray", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
fr = np.frombuffer(raw, np.uint8).reshape(-1, H, W).astype(np.int16)
act = np.concatenate([[0.0], (np.abs(np.diff(fr, axis=0)) > 16).mean(axis=(1, 2))]).astype(np.float32)
np.save(jdir / "transcript" / "screen_act.npy", act)
print(f"{len(act)} samples ({len(act) / 2 / 60:.1f} min), busy(>0.002) {(act > 0.002).mean():.0%}")
