# EletricaBIM 0.2.0a4 (prévia): o que conferir

Nova distribuição dos eletrodutos. **A parte elétrica continua incompleta. Não use para obra nem para aprovar projeto.**

## Antes de abrir projetos antigos

- Trabalhe em **cópias**. Depois de salvo nesta versão, o arquivo **não abre mais nas anteriores**. Ao salvar por cima, a versão anterior fica no `.bak`.
- Abrir não muda o desenho. Trechos antigos de um só circuito recebem esse circuito. Os que misturam circuitos ficam **marcados**: aparece uma mensagem, e cada um está no painel Avisos.
- **Lançar automático** refaz os automáticos e mantém os manuais. Um trecho marcado que ficar sem uso continua no desenho até você apagá-lo.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Sala e quarto, um quadro, luzes e interruptor num circuito, tomadas em outro. Aba Eletrodutos ▸ Lançar automático | Do quadro sai **um eletroduto por circuito**; nenhum leva dois circuitos |
| 2 | Olhar a arandela | Um só eletroduto chega nela: é fim de linha |
| 3 | Abrir Avisos | Nenhum ponto sem ligação; se houver, o aviso diz o motivo, e um clique leva até ele |
| 4 | Olhar a planta | Todos os trechos em curva |
| 5 | Contar os cruzamentos | Poucos; cada um aparece no painel, e um clique seleciona os dois |
| 6 | Duas tomadas na mesma parede com uma porta entre elas | Não são ligadas pela parede |
| 7 | Lançar automático duas vezes | O desenho não muda |
| 8 | Clicar numa curva e arrastar um dos dois quadradinhos. Lançar de novo | O trecho ajustado continua igual |
| 9 | Mover uma tomada ligada | A curva vai junto, mantendo a forma |
| 10 | Comparar o comprimento nas Propriedades com a Relação de cabos | Iguais: curva mais descidas, sem sobra |
| 11 | Abrir os condutores de vários trechos | PE em todos |
| 12 | Abrir a **cópia** de um projeto antigo, ver os marcados e lançar de novo | Os circuitos saem dos erros de "trecho antigo" |
| 13 | Interruptor de duas teclas, cada uma num circuito | Recebe um eletroduto de cada circuito |
| 14 | Eletroduto manual entre dois quadros | É criado como alimentador, sem erro |
| 15 | Eletroduto manual: clicar origem e destino | Nasce uma curva; se o circuito não estiver claro, o programa pergunta |

## O que só você pode julgar

- Se o **traçado** é o que você faria na prática: por onde sai do quadro, por quais luzes passa, quando usa a parede.
- O uso com o **mouse**: selecionar curvas próximas e arrastar os pontos de controle.
- A legibilidade das curvas e dos textos nos seus projetos.

## Limites conhecidos

- O programa **não garante o menor número de cruzamentos**. No teste grande (8 cômodos, 20 circuitos, 150 pontos, circuitos espalhados), o lançamento levou cerca de 7 s e sobraram **26 cruzamentos em 218 trechos**.
- O trecho pela parede não dobra cantos nem passa para outro cômodo.
- Trecho pela parede com mais de 15 m não recebe caixa de passagem.
- Uma arandela próxima do interruptor pode ser alimentada pela laje.
- Quando duas caixas estão no mesmo ponto em planta (tomada embaixo do interruptor), o trecho entre elas não pode ser selecionado com clique.
- Nos pontos de parede, a curva termina na face da parede, um pouco ao lado do símbolo.
- Ao mover um ponto para o outro lado do vizinho, o arco de parede pode aparecer do outro lado da parede (só no desenho).
- Todos os circuitos têm a mesma cor, e os textos de fiação podem se sobrepor.
- O motivo de uma recusa pode continuar na barra de mensagens depois do trecho seguinte.
- Os campos de cruzamento e de entradas por caixa aceitam valores sem sentido (negativo ou zero).
- Uma arandela ainda aceita um segundo trecho do tipo "dados".
- O fator de agrupamento continua sendo o que você preenche nos parâmetros.
- Continuam valendo as tabelas "de referência" e o aviso de capacidade de interrupção não verificada.
