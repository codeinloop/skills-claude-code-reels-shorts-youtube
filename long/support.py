"""Especificações das animações de apoio do vídeo longo: o que o `projects/<job>/long/assembly.py` declara em SUPPORT.

Cada animação acompanha o que ele está DIZENDO: entra na palavra, cada elemento entra na palavra que o nomeia, e sai
depois da última palavra do assunto. As palavras são índices do transcript/words.json (os mesmos do cut.json); o
`python -m long.assemble <job> script` lista as palavras mantidas com o tempo de cada uma no vídeo.

    from long import apoio as A
    SUPPORT = [
        A.tag("t_borda", 213, 227, "A BORDA", sub="servidor de borda", sub_at=223),
        A.bullets("l_roda", 144, 200, [("TrueNAS", 147, "server"), ("laboratórios", 190, "code")], title="NO SERVIDOR"),
        A.steps("p_borda", 236, 250, [("proxy de DNS", 237), ("WAF", 241), ("DDoS", 243), ("certificados", 250)]),
        A.pop("comoassim", 262, "COMO ASSIM?"),
    ]

Janela: aparece 0,32 s antes da palavra `start` e some `after` segundos depois do fim da palavra `until`, presa ao trecho do
mesmo layout (não atravessa uma troca de câmera para tela). Área: o assemble calcula a parte do quadro livre do rosto e
dentro da margem segura pelo layout do trecho (câmera: a coluna do lado oposto ao rosto; tela, deck, celular: a faixa
livre) e a cena cabe nela; `area=[x, y, w, h]` (canvas 1920x1080) força outra.
Sons: [(som, chave, deslocamento_s, pico_dB)], nomes de animation.sounds (whoosh, pop, ping, chime, click, tecla, ...).

Regra editorial: na tela só o que ele disse ou fato checável (nome de ferramenta, número dito). Nada de slogan.
"""


def _spec(name, scene, start, until, after, beats, cfg, sounds, area=None, **kw):
    cfg = {k: v for k, v in cfg.items() if v is not None}
    if area:
        cfg["area"] = list(area)
    return dict(name=name, scene=scene, start=start, until=until, after=after, beats=beats, cfg=cfg, sounds=list(sounds), **kw)


def tag(name, start, until, title, sub=None, sub_at=None, chips=(), after=0.4, anchor=None, area=None, sounds=None):
    """rótulo (título que se decodifica + subtítulo digitado + chips): o nome do que está na tela, um arquivo, um comando"""
    B = {"on": start}
    if sub_at is not None:
        B["sub"] = sub_at
    ch = []
    for k, (text, word) in enumerate(chips):
        B[f"c{k}"] = word
        ch.append([text, f"c{k}"])
    if sounds is None:
        sounds = [("whoosh", "on", -0.05, -26)] + [("pop", f"c{k}", -0.1, -28) for k in range(len(ch))]
    return _spec(name, "tag", start, until, after, B, dict(title=title, sub=sub, chips=ch or None, anchor=anchor), sounds, area)


def bullets(name, start, until, entries, title=None, after=0.5, area=None, sounds=None):
    """itens [(texto, palavra, ícone?, "on"|"off"?)] que entram um a um quando ele os diz (ícones: animation/support/lib.js I)"""
    B = {"on": start}
    its = []
    for k, it in enumerate(entries):
        text, word = it[0], it[1]
        B[f"i{k}"] = word
        its.append([text, f"i{k}", it[2] if len(it) > 2 else None, it[3] if len(it) > 3 else None])
    if sounds is None:
        sounds = [("pop", f"i{k}", -0.12, -27) for k in range(len(its))]
    return _spec(name, "bullets", start, until, after, B, dict(title=title, entries=its), sounds, area)


def steps(name, start, until, steps, title=None, after=0.5, area=None, sounds=None):
    """régua de passos numerados (faixa de baixo; bom sobre gravação de tela e deck): [(texto, palavra)]"""
    B, ps = {}, []
    for k, (text, word) in enumerate(steps):
        B[f"p{k}"] = word
        ps.append([text, f"p{k}"])
    if sounds is None:
        sounds = [("pop", f"p{k}", -0.12, -27) for k in range(len(ps))]
    return _spec(name, "steps", start, until, after, B, dict(title=title, steps=ps), sounds, area)


def flow(name, start, until, nodes, title=None, direction=None, after=0.5, area=None, sounds=None):
    """caixas ligadas por setas, cada uma na palavra que a nomeia: [(texto, palavra, ícone?)]"""
    B, ns = {"on": start}, []
    for k, it in enumerate(nodes):
        B[f"n{k}"] = it[1]
        ns.append([it[0], f"n{k}", it[2] if len(it) > 2 else None])
    if sounds is None:
        sounds = [("pop", f"n{k}", -0.1, -27) for k in range(len(ns))] + [("whoosh", f"n{k}", -0.35, -30) for k in range(1, len(ns))]
    return _spec(name, "flow", start, until, after, B, dict(title=title, nodes=ns, direction=direction), sounds, area)


def pop(name, word, text, dur=1.8, color=None, r=None, area=None, sounds=None):
    """texto de impacto curto na palavra (ex.: "COMO ASSIM?"); `<br>` quebra a linha"""
    if sounds is None:
        sounds = [("impact", "on", 0.0, -22)]
    return _spec(name, "pop", word, word, None, {"on": word}, dict(text=text, color=color, r=r), sounds, area, dur=dur)


def number(name, start, until, value, label=None, end_word=None, start_at=0, prefix=None, suffix=None, after=0.6, area=None, sounds=None):
    """número que conta de `start_at` até `value`, chegando na palavra `end_word` (o número dito)"""
    B = {"on": start}
    if end_word is not None:
        B["end"] = end_word
    if sounds is None:
        sounds = [("pop", "on", -0.1, -27)] + ([("chime", "end", 0.0, -26)] if end_word is not None else [])
    return _spec(name, "number", start, until, after, B, dict(value=value, start=start_at, label=label, prefix=prefix, suffix=suffix),
                 sounds, area)


def highlight(name, start, until, boxes, after=0.3, sounds=None):
    """retângulos sobre a gravação de tela (px do quadro 1920x1080 do vídeo): [(x0, y0, x1, y1, texto|None, palavra_on,
    palavra_off|None)]"""
    B, cx = {"on": start}, []
    for k, (x0, y0, x1, y1, txt, on, off) in enumerate(boxes):
        B[f"on{k}"] = on
        if off is not None:
            B[f"off{k}"] = off
        cx.append([x0, y0, x1, y1, txt, f"on{k}", f"off{k}" if off is not None else None])
    if sounds is None:
        sounds = [("pop", f"on{k}", 0.0, -27) for k in range(len(cx))]
    return _spec(name, "highlight", start, until, after, B, dict(boxes=cx), sounds, area=[0, 0, 1920, 1080])


def anim(scene, beats, cfg=None, sounds=()):
    """animação de tela cheia que cobre uma entrada inteira do corte ("anim": "<nome>" na entrada do cut.json):
    scene = uma das genéricas (bullets, flow, number …) ou uma cena própria do job (SCENES_JS); batidas {chave: palavra}"""
    return dict(scene=scene, beats=dict(beats), cfg=dict(cfg or {}), sounds=list(sounds))
