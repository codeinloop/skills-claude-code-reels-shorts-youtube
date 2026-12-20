"""WhisperX dentro do processo, para as verificações (retranscrição de janelas, verify_cut, window_verify).
Roda só com o python do venv do WhisperX. Dispositivo: CUDA float16 quando o torch vê uma GPU, senão CPU int8.

    from common import whisper
    M = whisper.Modelos("pt")
    ws = M.words(whisper.audio("base.wav", 10.0, 13.0), offset=10.0)   # [{word, start, end, score}]
"""
import subprocess

import numpy as np

from common import vetools

SR = 16000


def audio(path, s=None, e=None):
    """áudio mono 16 kHz float32 de qualquer arquivo (trecho s..e em segundos, ou inteiro)"""
    cmd = [vetools.FFMPEG, "-nostdin", "-v", "error"]
    if s is not None:
        cmd += ["-ss", f"{s}"]
    if e is not None:
        cmd += ["-t", f"{e - (s or 0)}"]
    cmd += ["-i", str(path), "-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    return np.frombuffer(subprocess.run(cmd, capture_output=True, check=True).stdout, np.float32).copy()


class Models:
    def __init__(self, lang="pt", model="large-v3", align=True):
        dev, ct = vetools.whisper_device()
        import whisperx
        self.wx, self.dev, self.lang = whisperx, dev, lang
        self.model = whisperx.load_model(model, dev, compute_type=ct, language=lang)
        self.align = whisperx.load_align_model(language_code=lang, device=dev) if align else None

    def text(self, a):
        """só o texto (sem alinhar): o que o modelo ouviu num trecho curto"""
        return " ".join(x["text"].strip() for x in self.model.transcribe(a, batch_size=8, language=self.lang)["segments"])

    def words(self, a, offset=0.0):
        """palavras alinhadas, em segundos + offset. Sem initial_prompt: um exemplo literal no prompt é alucinado na saída."""
        seg = self.model.transcribe(a, batch_size=8, language=self.lang)["segments"]
        if not seg:
            return []
        am, meta = self.align
        al = self.wx.align(seg, am, meta, a, self.dev, return_char_alignments=False)
        return [dict(word=w["word"], start=round(offset + w["start"], 3), end=round(offset + w["end"], 3),
                     score=round(w.get("score", 0), 3)) for w in al["word_segments"] if "start" in w]
