"""Mede a pele por LUT em quadros do bruto, para escolher a cor de uma gravação nova em números, não no olho.

uso (python com opencv: o venv do WhisperX com requirements/extras.txt):
    python -m common.skin_measure <raw.mov> <t1,t2,t3> <lut1.cube> [lut2.cube ...]
Imprime a mediana de Y / saturação / matiz da pele por LUT e grava skin_sheet.jpg (lado a lado) na pasta atual.

Por que medir: reaproveitar a LUT de outra gravação (mesma câmera, mesmo ISO) deixou o apresentador pálido numa sessão
com mais luz no rosto; três quadros olhados no olho não pegaram. Compare os números com os de um vídeo que você já
aprovou (mesmo rosto). Referência de um caso real: pele aprovada em Y 0,58–0,62, saturação >= 0,23, matiz 17–22 graus;
a reprovada ("branco demais") tinha Y 0,66 e saturação 0,18.
Rosto: Haar do OpenCV no maior rosto; pele: máscara YCrCb no miolo da caixa.
"""
import colorsys, os, subprocess, sys
import cv2
import numpy as np

from common import vetools

if len(sys.argv) < 4:
    raise SystemExit(__doc__)
raw, ts, luts = sys.argv[1], [float(x) for x in sys.argv[2].split(",")], sys.argv[3:]
casc = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")


_p = vetools.probe(raw)                      # já com a rotação: um retrato (rotation -90) sai 2160x3840
MW, MH = (1080, 1920) if _p["h"] > _p["w"] else (1920, 1080)


def grab(t, lut):
    cmd = [vetools.FFMPEG, "-nostdin", "-v", "error", "-ss", str(t), "-i", raw, "-frames:v", "1",
           "-vf", f"lut3d=file='{vetools.filter_path(lut)}',scale={MW}:{MH},format=bgr24", "-f", "rawvideo", "-"]
    b = subprocess.run(cmd, capture_output=True).stdout
    return np.frombuffer(b, np.uint8).reshape(MH, MW, 3)


rows = []
for lut in luts:
    stats, tiles = [], []
    for t in ts:
        im = grab(t, lut)
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        f = casc.detectMultiScale(g, 1.1, 6, minSize=(200, 200))
        if len(f):
            x, y, w, h = max(f, key=lambda r: r[2] * r[3])
            roi = im[y + h // 4: y + 3 * h // 4, x + w // 5: x + 4 * w // 5]
            ycc = cv2.cvtColor(roi, cv2.COLOR_BGR2YCrCb)
            m = (ycc[..., 1] > 135) & (ycc[..., 1] < 180) & (ycc[..., 2] > 85) & (ycc[..., 2] < 135)
            r, gg, b = np.median(roi[m][:, ::-1] / 255.0, axis=0)
            Y = 0.2126 * r + 0.7152 * gg + 0.0722 * b
            hsv = colorsys.rgb_to_hsv(r, gg, b)
            stats.append((Y, hsv[1], hsv[0] * 360))
            crop = im[max(0, y - h // 3): y + h + h // 3, max(0, x - w // 3): x + w + w // 3]
        else:
            crop = im[300:1100, 200:880]
        tiles.append(cv2.resize(crop, (300, 360)))
    a = np.array(stats) if stats else np.zeros((1, 3))
    print(f"{os.path.basename(lut):55s} Y {a[:, 0].mean():.3f}  sat {a[:, 1].mean():.3f}  matiz {a[:, 2].mean():5.1f}  (n={len(stats)})")
    row = np.hstack(tiles)
    cv2.putText(row, os.path.basename(lut)[:40], (8, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (60, 220, 255), 2)
    rows.append(row)
cv2.imwrite("skin_sheet.jpg", np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])
print("skin_sheet.jpg")
