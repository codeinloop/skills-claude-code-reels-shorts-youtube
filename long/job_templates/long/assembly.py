"""Montagem do vídeo longo de __JOB__ (python -m long.assemble __JOB__ …). A fala está em long/cut.json; aqui fica o
que só código expressa: de onde vem a tela, os cartões de capítulo e as animações de apoio.

Regras editoriais (skill long-video):
  - toda fala ganha apoio visual: o que ele diz aparece na tela quando ele diz (rótulo, lista, régua de passos, fluxo,
    número), cada item entrando na palavra que o nomeia. B-roll sozinho não basta.
  - na tela só o que ele disse ou fato checável (nome de ferramenta, número dito, comando). Nada de slogan.
  - nada no rosto, nada fora da margem: a área de cada animação sai do layout e do rosto (`check` bloqueia o que vaza).
`python -m long.assemble __JOB__ script` lista as palavras mantidas com índice e tempo no vídeo.
"""
from long import support as A

SLUG = "__SLUG__"

# Fontes além da câmera. "tela" vem sozinha de transcript/screen_sync.json (python -m long.sync_screen); outras:
#   arquivo + offset (s da fonte = s da câmera + offset)   gravação feita junto com a câmera
#   arquivo + base   (s da fonte = s do vídeo − base)      um vídeo que entra num ponto fixo da montagem
#   uma imagem (.png/.jpg)                                 slide parado
SOURCES = {
    # "slides": dict(arquivo="media/slides.mp4", offset=12.4),
}

# Recortes nomeados de uma fonte, em px dela: (x, y, largura) → altura 16:9; ou (x, y, largura, altura).
VIEWS = {
    # "terminal": (0, 62, 1440),
}

ZOOM = 1.12            # zoom das tomadas fechadas da câmera; os cortes alternam 1.0 / ZOOM (frase forte: "zoom": 1.38)
HUD = True             # rótulo do capítulo no canto enquanto ele fala (do último cartão)

# Cartões de capítulo (clipes {"cartao": nome} no cut.json), tela cheia no tema
CARDS = {
    # "part1": dict(kicker="PARTE 01", title=["A BORDA"], sub="o que fica na frente da sua rede", dur=2.6),
}

# Animações de apoio sobre a fala (long/support.py): tag, lista, passos, fluxo, pop, numero, destaque
SUPPORT = [
    # A.tag("t_ferramenta", 120, 131, "CLOUDFLARE", sub="DNS · WAF · túnel", sub_em=125),
    # A.bullets("l_rede", 200, 260, [("Proxmox", 210, "server"), ("OPNsense", 230, "router")], title="NA SUA REDE"),
    # A.steps("p_borda", 300, 340, [("proxy de DNS", 305), ("WAF", 312), ("DDoS", 320), ("certificados", 338)]),
    # A.pop("p_comoassim", 351, "COMO ASSIM?"),
]

# Animações de tela cheia que cobrem uma entrada inteira ("anim": "<nome>" na entrada do cut.json)
ANIM = {
    # "map": A.anim("flow", {"on": 400, "n0": 402, "n1": 410}, cfg=dict(title="O CAMINHO", nodes=[...])),
}
SCENES_JS = []          # cenas próprias deste job (arquivos .js nesta pasta, registram SCENES.<nome>)

# Capítulos do YouTube: (id da entrada ou do clipe, título). O primeiro vira 0:00.
CHAPTERS = [
    # ("e01", "Introdução"),
]

# Legenda: grafia que o Whisper errou ({"Proxmocs": "Proxmox"}), trocas de frase, texto por índice
CAPTIONS = dict(words={}, phrases=[], text={})

# Ajuste fino de um pedaço: id → (início esperado em s da câmera, mudanças). O início protege contra corte que mudou.
PIECE_FIX = {
    # "e03.1": (812.40, dict(zoom=1.0)),
}

MUSIC = None          # trilha só deste vídeo (relativa ao job); None = a do tema (animation/themes), se houver
