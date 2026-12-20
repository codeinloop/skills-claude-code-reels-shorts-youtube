"""__JOB__ no estilo cartoon-explicativo (animation/cartoon/style.md; passo a passo na skill .claude/skills/animation).

A fala é o corte verificado de cartoon/cut.json; este arquivo é só a camada visual: faixa com a tese entre aspas,
planos split / cartoon / cam, cenas em SVG (scenes.js), títulos palavra a palavra e legenda de 1–2 palavras.

Fluxo (raiz do repo, python do venv do WhisperX; [GPU] = rode com python -m common.gpu_lock --name <quem> -- …):
    1. cut.json: preencha o seq (python -m common.transcript_txt __JOB__ lista as falas com o índice da 1ª palavra)
    2. python projects/__JOB__/cartoon/cartoon.py base                    [GPU]
    3. python -m common.verify_cut __JOB__ --cut cartoon                  [GPU]  tem de bater palavra a palavra
       python -m common.retake_scan __JOB__ --cut cartoon --run         [GPU]  o que a transcrição inteira esconde
    4. python projects/__JOB__/cartoon/cartoon.py face, wide, comp, check, snaps
    5. beat map → SHOTS, HEADS e SFX abaixo e as cenas em scenes.js; comp, check e snaps de novo a cada mudança
    6. python -m animation.cartoon.checklist __JOB__                            checklist antes do 4K
    7. python projects/__JOB__/cartoon/cartoon.py render                   [GPU]  4K + master; depois preview, publicar <pasta>
Tema: --theme <nome> (ou "tema" no job.json); capas: python -m animation.covers __JOB__.
"""
import pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from common.cut import Cut  # noqa: E402
from animation.cartoon import Kit, head, keys, shot  # noqa: E402

J = Cut(HERE.parent, HERE / "cut.json")
at, wend, start, end = J.at, J.wend, J.start, J.end   # at(i, d): tempo na base da palavra i (+d s); start/end(id do seq)
MAIN = J.MAIN
if not J.SEQ:
    raise SystemExit("cut.json sem seq: escolha as falas antes (python -m common.transcript_txt __JOB__)")

# planos (troque pelo beat map). Ponto de partida que já roda: um plano a cada fala do seq, partido em planos de ~5 s
# no começo de uma palavra; o gancho em split com a cena "gancho", o resto alternando cartoon e split com a cena "ideia".
# Regras: gancho em split com a metáfora da tese no 1º quadro; números, mecanismo e comparação em cartoon; opinião e
# emoção em cam (3–5 s, no máximo 2 ou 3 vezes); o resto em split. b = tempos que a cena usa (a palavra que nomeia a
# coisa → a coisa entra naquele instante).
CUTS = [0.0]
for k, s in enumerate(J.SEQ):
    a = 0.0 if k == 0 else start(s["id"])
    b = start(J.SEQ[k + 1]["id"]) if k + 1 < len(J.SEQ) else MAIN
    CUTS += [a] if k else []
    ts = [t for t in (J.otime(i) for i in range(s["w"][0], s["w"][1] + 1)) if t is not None] if "w" in s else []
    n = int((b - a) // 5.0)
    CUTS += [min(ts, key=lambda t: abs(t - (a + j * (b - a) / (n + 1)))) - 0.05 for j in range(1, n + 1) if ts]
CUTS = sorted({round(c, 3) for c in CUTS if 0 <= c < MAIN - 0.5}) + [MAIN]
SHOTS = [shot(a, b, "split" if k % 2 == 0 else "cartoon", "hook" if k == 0 else "idea", b=dict(t=a + 0.3))
         for k, (a, b) in enumerate(zip(CUTS, CUTS[1:]))]

# títulos: as palavras exatas dele, 1 a 3 por linha, no máximo 2 linhas, palavra por palavra no instante em que é dita.
# cor por sentido: "" texto · "l" suave · "p" destaque · "g" positivo · "a" alerta · "m" mono. out="cut" sai no corte.
# ex.: head(at(12, -0.05), start("seguinte") - 0.02, [[("NÃO", "a", at(12, -0.05)), ("É", "", at(13))], [("DIFÍCIL", "p", at(14))]], name="dificil", out="cut")
HEADS = []

# sons (animation.sounds; pico −26 a −19 dB, só nos eventos); keys(t0, t1, n) = teclado para texto digitado
SFX = [("whoosh2", s["t"] - 0.05, -24) for s in SHOTS[1:] if s["mode"] == "cartoon"]

KIT = Kit(J, "__SLUG__", title=("“TESE EM 6 A 8", "PALAVRAS DITAS NO VÍDEO”"),
          shots=SHOTS, heads=HEADS, sfx=SFX, scenes=HERE / "scenes.js",
          fix={},                       # {índice: "COMO APARECE"} para a legenda (sigla, nome que o WhisperX errou)
          key=set(),                    # palavras-chave: na legenda em cor suave
          face_tol=dict(cy_tol=300, cx_tol=260),
          jump={"cam": 1.2, "split": 1.2})

if __name__ == "__main__":
    KIT.main()
