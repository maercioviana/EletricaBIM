# EletricaBIM: editar portas já lançadas e espelhar na horizontal e na vertical

Data: 28/11/2026. **Situação: aprovado em 28/11/2026** (junto com o plano da a16). Está no documento de projeto como A28. Pedido: "permitir editar portas já lançadas, espelhamento ortogonal nos dois eixos x e y". **(minha decisão)** marca o que você não pediu.

## Como está hoje

Testado numa cópia do projeto de três ambientes, clicando numa porta já lançada:

- **Já funciona:** ela é selecionada; aparecem duas setas (lado e dobradiça) e três cotas editáveis; dá para arrastar; o painel muda modelo, medidas, lado e dobradiça.
- **Falha:** **Espelhar** recusa a porta ("Selecione paredes, pontos, ambientes ou eixos"); **Copiar** também recusa; **Girar** responde que ela "não cabe".
- **Risco:** as setas **somem** quando a porta fica com menos de 50 pontos de tela. No teste ela estava com 53: afastando um pouco o zoom, não há seta nenhuma.

## Formas consideradas

| Forma | Ganha | Perde |
|---|---|---|
| **A. Dois botões, ↔ e ↕ (recomendo)** | Um clique, sem escolher eixo | Dois botões a mais |
| B. Só fazer o Espelhar de dois cliques aceitar portas | Usa o comando que existe | Uma porta não sai da parede: quase todo eixo clicado seria inválido |

## O que muda

1. **Dois botões**, em Arquitetura › Editar e no painel da porta ou janela: **Espelhar ↔** (troca esquerda e direita) e **Espelhar ↕** (troca cima e baixo), sempre **como se vê na planta**.
   - Numa porta ou janela, ela fica **no mesmo lugar**. Numa parede horizontal, ↔ troca a dobradiça e ↕ troca o lado de abrir; numa parede vertical é o contrário. Parede inclinada vale pelo sentido mais próximo.
   - Se o modelo for igual dos dois lados naquele sentido, o programa avisa e nada muda.
2. **Os mesmos botões para o restante** **(minha decisão)**: com paredes, pontos, ambientes ou eixos selecionados, espelham tudo em torno do **centro da seleção**, movendo (sem criar cópia). Para copiar espelhado continua o Espelhar de dois cliques.
3. **Setas sempre à vista:** com a porta pequena na tela, elas passam para fora do vão, afastadas uma da outra **(minha decisão)**.
4. **Copiar porta ou janela** **(minha decisão)**: clique a base e depois o destino sobre uma parede; a cópia leva modelo, medidas, lado e dobradiça. Onde não couber, nada muda.
5. **Girar** só uma porta passa a explicar que ela segue a parede e indicar os botões.

Cada ação é um Desfazer; camada travada recusa. O formato do arquivo não muda por causa disto.

**Não são objetivos:** modelos novos de porta; folha em ângulo de abertura diferente de 90°.

## Aceitação

1. Nas quatro direções de parede e numa inclinada, ↔ e ↕ produzem a imagem espelhada correta do desenho da porta, no mesmo vão.
2. Duas vezes o mesmo botão volta ao original.
3. Com o zoom afastado, as duas setas continuam clicáveis e não se sobrepõem.
4. Copiar uma porta para outra parede mantém modelo, lado e dobradiça.

Se o que você queria editar nas portas é outra coisa, diga na resposta.
