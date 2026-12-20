#!/usr/bin/env python3
"""Re-transcreve janelas curtas do áudio com o WhisperX para mostrar o que a passada do arquivo inteiro engoliu.

uso: python -m common.retranscribe_window <job> <arquivo> <ini_s> <fim_s> [<ini_s> <fim_s> ...] [--json out.json]

<arquivo> relativo ao job (transcript/audio.wav, raw/CAM.mov, stories/build/_segs/cat.mov) ou absoluto.
A passada longa tende a juntar uma repetição ("fazer gov… fazer governança") numa palavra só, com o tempo esticado por
cima da gagueira. Uma passada de poucos segundos transcreve cada tentativa. O tamanho importa: janelas de 1,5 a 3 s
mostram tomadas que uma de 6 s ainda esconde. Imprime as palavras de cada janela no tempo do arquivo. Venv do WhisperX.
"""
import json, pathlib, sys

from common import vetools, whisper


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    out_json = sys.argv[sys.argv.index("--json") + 1] if "--json" in sys.argv else None
    if out_json:
        args.remove(out_json)
    if len(args) < 4 or len(args) % 2:
        sys.exit(__doc__)
    job, src, nums = args[0], pathlib.Path(args[1]), [float(x) for x in args[2:]]
    if not src.is_absolute():
        src = vetools.job_dir(job) / src
    M = whisper.Models("pt")
    res = []
    for s, e in zip(nums[0::2], nums[1::2]):
        words = M.words(whisper.audio(src, s, e), offset=s)
        print(f"== {s:.2f}–{e:.2f}")
        for w in words:
            print(f'   {w["start"]:8.2f}-{w["end"]:8.2f}  {w["score"]:.2f}  {w["word"]}')
        res.append(dict(start=s, end=e, words=words))
    if out_json:
        json.dump(res, open(out_json, "w", encoding="utf-8"), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
