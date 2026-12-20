# Catálogo de estilos

Um **estilo** é uma linguagem visual copiada de um vídeo de referência e escrita como ficha: layout em px, tipografia e
cores (em papéis do tema), legenda, gramática de movimento, ritmo, áudio e como montar cada peça com as ferramentas do
repositório. Quando alguém pede "faz no estilo X", leia a ficha do estilo e siga o kit dele.

| Estilo | Apelidos | Ficha | Kit | Para quê |
|---|---|---|---|---|
| `cartoon-explicativo` | cartoon, desenho, explicativo com desenho | [`animation/cartoon/style.md`](../cartoon/style.md) | `animation/cartoon/` | explicar um mecanismo, número ou risco em 40–120 s vertical: faixa com a tese, split/cartoon/cam, cenas em SVG |

Os estilos de corte puro (Stories, Reels com cartões, vídeo longo, palestra) não estão aqui: são produtos, com skill
própria (`short-video`, `long-video`).

## Quero esse vídeo no estilo X

1. Ache o estilo na tabela pelo nome ou apelido. Não achou? É um estilo novo (abaixo).
2. Leia a ficha inteira, principalmente o checklist e "O que já aprendemos".
3. O corte é sempre o de `common` (corte verificado palavra por palavra); o estilo só muda a camada visual.
4. Crie o job com o produto do estilo (`python -m common.new_job <job> <raw> --product cartoon`) e siga a skill
   `animation`.
5. Na primeira vez num estilo, mostre o beat map e 3–4 quadros (`snaps`) antes do render 4K.

## Estilo novo a partir de um vídeo de referência

1. Analise a referência (vídeo de outra pessoa; nada dela vai para o git):
   ```
   python -m common.gpu_lock --name <quem> -- python -m animation.styles.ref_analyze <video> <slug>
   ```
   Saída em `animation/styles/references/<slug>/`: folhas de contato (1 quadro/s), cortes de cena, um quadro depois de
   cada corte, tiras de movimento (6 fps, 2 s) e de transição (30 fps, 0,4 s), transcrição com tempos e o volume da
   fala contra as pausas (tem trilha ou não).
2. Olhe tudo (folhas, quadros, tiras) e escreva a ficha `animation/styles/<slug>.md` com: em uma frase; como as
   animações foram feitas (inferência com a evidência: IA ou keyframe, vetor ou foto); layout em px na composição
   1080x1920 (ou 1920x1080); tipografia e cores **em papéis do tema** (`title`, `text`, `mono`; `bg`, `highlight`,
   `positive`, `warning`…), nunca a paleta da referência fixa no código; legenda; títulos; gramática de movimento (efeito
   → receita GSAP); ritmo (corte de cena a cada quantos segundos, algo novo a cada quantos); áudio; um beat map da
   referência; como produzir aqui; checklist.
3. Monte um kit só quando o estilo for usado mais de uma vez: comece copiando `animation/cartoon/` (kit, template,
   biblioteca de desenho) e troque o que muda.
4. Faça um vídeo de teste, compare com a referência lado a lado (folha de contato nos mesmos tempos) e anote as
   decisões e o que aprendeu na ficha.
5. Acrescente a linha na tabela acima.

Regras que nenhum estilo muda: corte verificado palavra por palavra; nada no rosto e tudo dentro da margem segura;
na tela só o que foi dito ou é checável; entrega 4K, −14 LUFS, bt709.
