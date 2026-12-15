# EletricaBIM 0.2.0a6 (prévia): o que conferir

O lançamento automático cria caixas de teto extras para nenhuma passar do limite de eletrodutos (proposta `2026-11-27-caixas-lotadas-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

## No projeto de teste de três ambientes (relançado em memória; o arquivo salvo não foi alterado)

| Item | Antes | Depois (limite 6) |
|---|---|---|
| Entradas por caixa de teto | 12 / 11 / 6 | 6 / 6 / 6 / 5 / 6 |
| Caixas de teto | 3 | 5 (2 extras) |
| Trechos de eletroduto dos circuitos | 24 | 24 |
| Eletroduto, sem sobra | 81,2 m | 80,9 m |
| Cabo, sem sobra | 243,5 m | 242,8 m |
| Cruzamentos | 0 | **4** |
| Circuitos válidos | 4 de 4 | 4 de 4 |
| Queda de tensão C1 / C2 / C3 / C4 | 0,79 / 0,65 / 2,98 / 0,47 % | 0,80 / 0,63 / 2,94 / 0,40 % |

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Abrir uma **cópia** do projeto de teste e usar Lançar automático | Nenhuma caixa de teto com mais de 6 eletrodutos; caixas extras nos cômodos |
| 2 | Abrir Avisos | Sem aviso de caixa cheia; os cruzamentos aparecem, e um clique mostra cada par |
| 3 | Olhar a posição das caixas extras | Veja se você as poria ali na prática |
| 4 | Parâmetros: trocar o máximo para 8 e relançar | Saem menos caixas, ou as mesmas |
| 5 | Lançar duas vezes | O desenho não muda, e as caixas não se acumulam |
| 6 | Parâmetros: tentar 3 ou 20 | O valor é recusado |

## Limites conhecidos

- **Mais cruzamentos.** Cumprir o limite vem antes de evitar cruzamento. No teste grande (20 circuitos, 150 pontos), foram de 26 para **182**, com 11 caixas extras e 6,5 s de lançamento. Na cena antiga de sala e quarto, surgiu 1 com limite 6 e nenhum com 8.
- Quando não houver como cumprir o limite, o lançamento liga todos os pontos e avisa qual caixa passou.
- O limite de 6 é critério de projeto, não valor de norma nem de fabricante. O volume da caixa não é calculado.
- Caixa lotada só por trechos manuais aparece no painel Avisos, não na mensagem do lançamento.
- Caixas criadas para dividir trechos com mais de 15 m ficam sobre a curva, sem o afastamento de 0,50 m.
- A caixa extra pode ficar a apenas 0,50 m da luz, com os textos de fiação apertados.
- Com limite fora de 4 a 16 salvo num projeto antigo, o cálculo e o lançamento pedem a correção em Parâmetros.
