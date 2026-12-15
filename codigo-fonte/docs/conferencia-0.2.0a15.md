# EletricaBIM 0.2.0a15 (prévia): o que conferir

O **Lançar automático** agora cria **somente eletrodutos**. Nenhum ponto de luz nem caixa aparece sem você lançar. Esta versão também traz as **elevações das paredes internas** (veja `conferencia-0.2.0a14.md`). **A parte elétrica continua incompleta. Não use para obra.**

O formato do arquivo é o **9**. Um projeto salvo aqui **não abre na 0.2.0a13** ou anteriores. Guarde uma cópia antes de salvar por cima.

## No projeto de três ambientes, relançado

| | Antes (a14) | Agora |
|---|---|---|
| Caixas criadas pelo programa | 2 | 0 |
| Caixas acima do limite de 6 | nenhuma | duas luzes, com **10 e 9** eletrodutos |
| Eletrodutos | 26 (88,7 m) | 24 (88,8 m) |
| Cruzamentos | 4 | 2 |
| Pontos sem ligação | nenhum | nenhum |
| Seção e disjuntor dos 4 circuitos | | **iguais** |
| Caixa octogonal 4x4 / tampa cega | 5 / 2 | 3 / 0 |
| Cabo 2,5 mm² (fase preto / neutro) | 35 m / 63 m | 36 m / 62 m |

**10 e 9 eletrodutos numa caixa de luz não são executáveis numa caixa comum.** O programa avisa; resolver é com você: lance mais caixas de teto e relance, ou ligue à mão. O limite de 6 é um critério de projeto, não é valor de norma.

## Como os avisos aparecem

Depois de **Lançar automático**, se houver algo a avisar, o painel **Avisos** abre com as linhas «Lançamento: …». Elas dizem o cômodo e os pontos sem caminho, a caixa que passou do limite ou o trecho com mais de 15 m. Clique para ver o item na planta. Elas somem quando o projeto muda (voltam com Desfazer) e não ficam salvas no arquivo.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Lançar automático num projeto seu | Os mesmos pontos e caixas de antes; só eletrodutos novos |
| 2 | Deixar um cômodo só com tomadas e lançar | O que não tiver caminho fica sem ligar, com aviso dizendo o cômodo e os pontos |
| 3 | Lançar sem nenhum ponto de luz ou caixa de teto | Nada sai do quadro; o aviso diz que ele só sai para um ponto de luz ou uma caixa de teto |
| 4 | Num projeto antigo, lançar de novo | As caixas que o programa criou e ficarem sem uso saem; as ligadas a um trecho editado à mão ficam |

## Limites e cuidados

- **Onde clicar a caixa de teto:** no **meio do cômodo**. A menos de uns 0,8 m de uma parede ela gruda na parede, vira caixa de parede e não serve de passagem.
- **Modelo da caixa:** a lançada à mão nasce como **4x2**, mesmo no teto. Se quiser octogonal 4x4, troque nas propriedades; isso muda a lista de materiais.
- **Mais caixas nem sempre ajudam.** Quando falta vaga, o programa solta o limite para o resto daquele circuito, e uma caixa pode ficar muito mais cheia que a vizinha. No teste grande (20 circuitos, 150 pontos) uma luz recebeu **18** eletrodutos e outra do mesmo cômodo, 5; pôr uma caixa por cômodo baixou a mais cheia para 14, mas aumentou o número de caixas acima do limite.
- **Projeto antigo:** uma caixa que o programa criou **e você alterou** também sai no relançamento se ficar sem uso. Cópias que você fez dela não saem.
- No projeto grande o lançamento leva cerca de 8 s (antes, 7 s).
- O painel Avisos pode mostrar o mesmo problema duas ou três vezes (o do lançamento e o da conferência).
- Os limites das elevações (a14) continuam.
