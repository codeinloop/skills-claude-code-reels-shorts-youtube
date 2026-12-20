"""Efeitos do Reels de __JOB__ (python -m short.reels __JOB__ …). A fala é reels/cut.json; aqui só o que aparece na tela.

Regras: na tela só o que ele diz ou um fato checável (nada de slogan inventado); nada no rosto e nada fora da margem (o
template posiciona sozinho, os eventos não têm y); um evento por ideia, entrando na palavra que a diz.

Tempo de cada evento = palavra dita: J.at(i) (início da palavra i do words.json, no tempo da base), J.wend(i) (fim),
J.start("id") / J.end("id") (início/fim de uma entrada do seq). `python -m short.reels __JOB__ script` lista as palavras
mantidas com o índice e o tempo.

Tipos (campos principais; t = início, d = duração; ícones: thumb play bubble ask insta tiktok x user users server bolt code
term cpu chat plus link down check send spark flask lock shield net rack layers globe cloud cal grad book calc monitor
keyboard up target briefcase news mail sun search eye doc tag coin xmark repeat clock meet):
  focus   dict(k="focus", t, d, s0=1.25, s1=1.0)                         zoom rápido de entrada
  punch   dict(k="punch", t, mode="soft"|"shake")                         ênfase na palavra forte
  glitch  dict(k="glitch", t, d=0.2, seed=n)
  ask     J.ask(first, last)                                              a pergunta da caixinha digitada (QUESTION abaixo)
  lower   dict(k="lower", t, d, dec=J.at(i), name=?, handle=?, networks=?)    nome + @ (padrão: marca e @ do tema)
  panel   dict(k="panel", t, d, title, icon, sub=?, style="rows"|"chips"|"bars",
               rows=[dict(t, icon, text, dim=?, ok=?, bar=0..1, hit=?)])  lista que aparece item a item, na palavra
  vs      dict(k="vs", t, d, title, icon, a=dict(t, icon, text, lo=?, up=?), b=dict(...), winSide="a", win=t)
  bpill   dict(k="bpill", t, d, icon, text, sm=?, hits=[t…])              pílula com uma frase curta
  big     dict(k="big", t, d, nocap=True, pre=dict(t, text), lines=[dict(t, text, size=?, cls="b2"?)])
  mline   dict(k="mline", t, d, html="texto com <b>destaque</b>")
  cta     dict(k="cta", t, d, arrow=t, note=t?, noteHtml=?, text="COMENTA AÍ", stay=True)
  media   J.media(t0, t1, shots=[dict(at, src, off=?, crop=?, label=?, phone=?)])   tela gravada num cartão
  full    J.full(t0, t1, panes=[dict(x, y, w, h, shots=[…])])             tela cheia (demo de app: prefira esta)
Comuns: nocap=True (o cartão substitui a legenda), lift=px (empilha dois cartões), stay=True (fica até o fim).
"""

QUESTION = ""          # texto da caixinha, se o vídeo responde uma pergunta (J.ask)
FIX = {}               # índice → como a legenda escreve uma palavra que o Whisper errou ({175: "P2P."})
KEY = set()            # palavras que a legenda destaca (minúsculas)
DMAX = 330             # o máximo que a câmera sobe por um cartão; enquadramento mais baixo (queixo y > 1350) pede ~450
FILL = False           # True: a faixa que a câmera erguida deixa embaixo mostra a própria câmera desfocada


def events(J):
    at, end = J.at, J.end
    span = lambda a, b: round(b - a, 3)
    return [
        # dict(k="focus", t=0.0, d=0.5, s0=1.25, s1=1.0),
        # dict(k="bpill", t=at(12, -0.1), d=span(at(12, -0.1), end("abertura")), icon="bolt", text="FRASE DELE", hits=[at(14)]),
    ]
