# EletricaBIM 0.2.0a8 (prévia): o que conferir

Arquitetura, etapa 1: desenho preciso e edição de paredes (proposta `2026-11-27-arquitetura-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

**Antes de testar:** trabalhe numa **cópia** dos seus projetos. Um projeto salvo na 0.2.0a8 **não abre** na versão anterior.

## Correções no que já existia

- **Um ambiente podia sumir** conforme a posição de uma parede (área e nome deixavam de aparecer). Num teste com a parede interna em 800 posições, acontecia em 165, por exemplo em x = 2,65 m. Isso também podia afetar o agrupamento de circuitos por cômodo e o lançamento de eletrodutos. Se algum projeto seu mostrou isso, abra-o nesta versão e confira.
- Arrastar a ponta de uma parede não leva mais portas, janelas e pontos: eles ficam no lugar, e o programa recusa se o trecho que sobra não os comporta.

## O que conferir (aba Arquitetura)

| # | Faça | Espere |
|---|---|---|
| 1 | Retângulo, «Medida interna», `0;0`, Enter, `@9,30;3`; depois Paralela (`pr`): digite `3`, clique o lado esquerdo e o lado de dentro; repita a partir da parede nova | Três ambientes de **9,00 m²** |
| 2 | Parede: clique um ponto, aponte a direção, digite `3,5` e Enter | Trecho de 3,50 m; Backspace volta um trecho |
| 3 | Linha de desenho «Face esquerda» ou «Face direita», em sequência fechada | Cantos sem fresta; a face fica nas medidas digitadas |
| 4 | No exemplo 1, selecione a primeira parede interna, clique no vão `3,00` do lado do primeiro cômodo e digite `2,50` | Áreas **7,50**, **10,50** e **9,00**; um Desfazer volta |
| 5 | Arraste a parede selecionada pelo meio; depois mude o comprimento pela cota | As ligadas esticam, sem fresta |
| 6 | Apare um trecho que tenha porta ou ponto | Recusado, dizendo qual item |
| 7 | Dividir uma parede com um ponto de cada lado | Os pontos não saem do lugar |
| 8 | Espelhar um cômodo com porta, pelo eixo de uma das paredes | Porta espelhada; a parede do eixo não é duplicada |
| 9 | Tipos de parede: mudar a espessura de um tipo usado | Todas as paredes dele mudam; divisórias encostadas continuam encostadas |
| 10 | Criar eixos, usar Aparar/estender e Alinhar com eles, medir e filtrar a seleção | Eixos aparecem em todos os pavimentos; Medir não cria nada |
| 11 | Abrir uma cópia do projeto de três ambientes | Mesmos comprimentos, áreas, portas e pontos (conferido automaticamente numa cópia) |

## Atalhos novos

`rec` retângulo · `ex` eixo · `tr` aparar/estender · `un` unir cantos · `al` alinhar · `pr` paralela · `dv` dividir · `es` espelhar · `md` medir · `fi` filtrar

## Quando o programa recusa

- Deslocar ou encurtar de modo que outra parede apoiada ficaria solta: ele diz qual.
- Deslocar um pedaço que tem outro alinhado encostado: use **Unir cantos** nos dois antes.
- Mudar o comprimento de uma ponta que chega no meio de outra parede: desloque aquela.
- Qualquer item em camada travada que precisaria mudar.

## Limites conhecidos

- Portas e janelas continuam com um tipo cada; os novos vêm na etapa 2. «Abre para esquerda/direita» é em relação ao sentido em que a parede foi desenhada.
- Pilar, viga, laje, forro, telhado, escada e cópia entre pavimentos são a etapa 3. Não há vista 3D.
- As cotas azuis servem para editar e não são impressas.
- Na aba Arquitetura, numa janela estreita, os grupos «Editar» e «Apoio» ficam à direita: role a faixa com a roda do mouse.
- Com o retângulo «Medida interna» encostado numa parede de outra espessura, a parede existente é aproveitada, e a medida daquele lado difere da digitada.
- Com uma parede selecionada, arrastar sobre ela a desloca. Para fazer uma janela de seleção, comece o arrasto fora dela. Com a grade desligada, um clique tremido pode movê-la poucos centímetros.
- Depois de mudar a planta, o programa não relança os eletrodutos; use «Lançar automático».
- No projeto grande de teste (162 pontos), a tela leva cerca de 0,8 s para se atualizar após cada edição.
- Com o campo de uma cota aberto, girar a roda do mouse deixa o campo no lugar antigo.
- Não é possível trocar entre si os nomes de dois tipos de parede de uma só vez.
