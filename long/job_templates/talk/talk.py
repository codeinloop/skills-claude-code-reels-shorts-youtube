"""Enquadramentos da palestra de __JOB__ (python -m long.talk __JOB__ …). O que fica é palestra/cut.json; aqui, a
geometria da sala (tudo em px do quadro 4K da câmera, medido num quadro: python -m long.talk __JOB__ sheet, ou
ffmpeg -ss 600 -i <câmera> -frames:v 1 room.png) e o que o conteúdo pede.

Ordem: bake → quadros → track → ocl → passagens → plan → sheet (confira cada tomada) → base → verify_cut → master → preview.
"""
WALL = (1256, 736, 2764, 1490)     # a tela / parede de LED (x0, y0, x1, y1): MEÇA no seu quadro
BAND = (650, 1650)                  # linhas do palco (cabeças de quem anda nele + a tela)
HEAD = (730, 1050)                 # altura de uma cabeça em pé no palco
AUDIENCE_Y = 1296                     # daqui para baixo, a plateia sentada
IGNORE_X = [(0, 520)]               # gente sentada de lado (equipe, intérprete): o track ignora
DEFAULT_SPEAKER = (850, 886)          # onde quem fala costuma ficar (quando o track não vê ninguém)

# (t0, t1, enquadramento) em s da câmera: wide | two | spk | scr. Pergunta para a sala, aplauso: wide; demo: scr.
FORCE = [
    # (612.5, 622, "wide"),          # "quem já viu um agente que abriu um PR…" (pergunta para a sala)
]
# (t0, t1, ciclo): outro ciclo num trecho (apresentador chamando: sem spk, o track segue ele; demo ao vivo: tela)
ZONES = [
    # (0, 60, ["wide", "two"]),
    # (1320, 1450, ["scr", "two", "scr", "spk"]),
]
CYCLE = ["two", "spk", "two", "wide", "spk"]
MAXSHOT, MINSHOT = 14.0, 4.0
TARGETS = [9, 12, 7, 11, 8]            # durações-alvo (s) das tomadas, em rodízio
