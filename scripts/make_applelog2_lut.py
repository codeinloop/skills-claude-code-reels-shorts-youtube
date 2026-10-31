"""Apple Log 2 (Apple Wide Gamut) -> Rec.709 / BT.1886 display LUT (.cube), via OCIO + ACES 2.0.

Chain: APPLE_LOG curve -> linear Apple Wide Gamut -> ACES2065-1 (matrix from
OpenColorIO-Config-ACES issue #163, Bradford) -> view "ACES 2.0 - SDR 100 nits (Rec.709)"
on display "Rec.1886 Rec.709 - Display" (OCIO builtin studio config).
Optional scene-linear exposure (stops) and white-balance gains are applied in AWG linear,
before ACES, like a camera-side correction.

The SAME .cube goes into ffmpeg lut3d for the camera bake (bake_grade.sh) and for anything else that
bakes camera pixels (the PIP circle), so both match.
Run with the ocio venv's python: ~/.cache/video-editor/ocio-venv/{bin/python,Scripts/python.exe}.
usage: make_applelog2_lut.py out.cube [--exposure STOPS] [--wb R G B] [--size 65]
"""
import argparse
import numpy as np
import PyOpenColorIO as ocio

AWG_TO_AP0 = [0.694961049318096, 0.241405268785364, 0.06363368189654, 0,
              0.0473627464149325, 1.00429592505428, -0.0516586714692158, 0,
              -0.021989789359883, -0.0289891049714743, 1.05097889433136, 0,
              0, 0, 0, 1]
DISPLAY, VIEW = "Rec.1886 Rec.709 - Display", "ACES 2.0 - SDR 100 nits (Rec.709)"


def processor(cfg, exposure=0.0, wb=(1, 1, 1)):
    gain = [g * 2 ** exposure for g in wb]
    grp = ocio.GroupTransform([
        ocio.BuiltinTransform("CURVE - APPLE_LOG_to_LINEAR"),
        ocio.MatrixTransform(matrix=[gain[0], 0, 0, 0, 0, gain[1], 0, 0, 0, 0, gain[2], 0, 0, 0, 0, 1]),
        ocio.MatrixTransform(matrix=AWG_TO_AP0),
        ocio.DisplayViewTransform(src="ACES2065-1", display=DISPLAY, view=VIEW),
    ])
    return cfg.getProcessor(grp).getDefaultCPUProcessor()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--exposure", type=float, default=0.0)
    ap.add_argument("--wb", type=float, nargs=3, default=(1.0, 1.0, 1.0))
    ap.add_argument("--size", type=int, default=65)
    a = ap.parse_args()
    cfg = ocio.Config.CreateFromBuiltinConfig("studio-config-latest")
    cpu = processor(cfg, a.exposure, a.wb)
    n = a.size
    g = np.linspace(0, 1, n, dtype=np.float32)
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")          # .cube: red varies fastest
    rgb = np.ascontiguousarray(np.stack([r, gg, b], -1).reshape(-1, 3))
    cpu.applyRGB(rgb)
    rgb = np.clip(rgb, 0, 1)
    with open(a.out, "w") as f:
        f.write(f'TITLE "Apple Log 2 to Rec709 ACES2 exp{a.exposure:+.2f} wb{tuple(a.wb)}"\n')
        f.write(f"LUT_3D_SIZE {n}\nDOMAIN_MIN 0 0 0\nDOMAIN_MAX 1 1 1\n")
        np.savetxt(f, rgb, fmt="%.6f")
    print(a.out)


if __name__ == "__main__":
    main()
