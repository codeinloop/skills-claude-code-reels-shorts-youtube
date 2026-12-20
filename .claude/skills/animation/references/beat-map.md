# Beat map

O beat map é a decupagem da fala em planos, feita antes de escrever código. Uma linha por frase de 2–7 s:

| campo | o que pôr |
|---|---|
| palavras | o trecho do corte (`id` do `seq` ou índices de palavra) e a fala resumida |
| modo | `split` (cena em cima, câmera embaixo), `cartoon` (cena cheia) ou `cam` (câmera cheia) |
| cena | o nome da `SCN` e o clima (`dark` quando a história vira para o negativo) |
| gatilhos | as palavras que fazem algo aparecer, com o índice: "cadeado" #41 → o cadeado entra |
| título | as palavras exatas ditas, 1–3 por linha, 2 linhas no máximo, e a cor de cada uma pelo sentido |
| número | o valor dito, conferido (vira objeto: placar, pizza, barra) |

Regras de modo: gancho em split com a metáfora da tese no 1º quadro; números, mecanismo e comparação em cartoon;
opinião e emoção em cam (3–5 s, 2 ou 3 vezes no vídeo); o resto em split. Mude de cena a cada 2–7 s e ponha algo novo
na tela a cada 0,8–1,5 s.

## Exemplo (Reels de 53 s sobre risco de usar um assistente de código para engenharia reversa)

| t (s) | fala | modo | cena e gatilhos | título |
|---|---|---|---|---|
| 0,0–2,7 | "Dá para usar o assistente para fazer engenharia reversa?" | split | `pergunta`: balão com a pergunta digitada, robô com crachá, lupa em "engenharia" | — (a faixa já tem a tese) |
| 2,7–10,3 | "…uma variação… outra variação de repositório que promete…" | split | `repos`: três cartões de repositório pulam um a um, brilhos em "promete" | VARIAÇÃO DE / **REPOSITÓRIO** |
| 10,3–13,9 | opinião sobre ter olhado os termos | cam | — | — |
| 13,9–18,1 | "…os termos de uso não permitia esse tipo de estratégia" | cartoon | `termos`: documento "TERMOS DE USO" rasga, X carimbado em "não permitia" | **NÃO** / PERMITIA |
| 18,1–22,7 | "…conta suspensa e depois banida definitivamente" | cartoon | `banida`: crachá recebe carimbo SUSPENSA e depois BANIDA, cadeado | SUA **CONTA**, **DEFINITIVAMENTE** |
| 22,7–28,9 | "…engenharia reversa no firmware de uma câmera" | split | `firmware`: notebook digita hexadecimal, lupa vai até o chip | ENGENHARIA REVERSA / NO **FIRMWARE** |
| … | | | | |
| 47,9–52,7 | "…como outro assistente faz quando detecta que é coisa de segurança" | cartoon | `seguranca`: terminal digita o comando, lupa varre, escudo e X | **DETECTA** |

Resultado nesse vídeo: 13 planos, split 51 %, cartoon 38 %, cam 11 %; o maior trecho sem nada novo foi um plano cam de
3,6 s (câmera falando conta como conteúdo).

## Do beat map ao código

```python
SHOTS = [
    shot(0.0, end("pergunta"), "split", "pergunta", b=dict(eng=at(5))),
    shot(end("pergunta"), start("uso"), "split", "repos", b=dict(var=at(16), promete=at(27))),
    shot(start("uso"), at(48, -0.1), "cam", None),
    ...
]
HEADS = [
    head(at(23, -0.05), start("uso") - 0.02,
         [[("VARIAÇÃO", "", at(24)), ("DE", "", at(25))], [("REPOSITÓRIO", "p", at(26))]], name="repo", out="cut"),
    ...
]
```

Os tempos saem sempre das palavras (`at(i, d)`, `wend(i)`, `start(id)`, `end(id)`); um tempo escrito à mão fica errado
assim que o corte muda.
