# EletricaBIM: caixas de teto extras quando a caixa lota (A20)

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). O que está marcado **(minha decisão)** você pode mudar.

## Intenção

No projeto de teste, as caixas de teto receberam 12, 11 e 6 eletrodutos. Com 12 e 11, a instalação não é executável numa caixa comum. Sua escolha: **"Mais caixas de teto"**.

**Objetivo:** depois do lançamento automático, nenhuma caixa de teto passar do limite de eletrodutos, mantendo um circuito por eletroduto.

**Não são objetivos:** mudar a regra de circuitos separados ou a do trecho pela parede; dimensionar o volume das caixas; escolher o modelo comercial.

**Seria fracasso:** perder a continuidade de um circuito; mexer num trecho ajustado à mão; sobrar caixa lotada sem aviso.

## Caminhos considerados

| Caminho | Efeito |
|---|---|
| **Mais caixas de teto (escolhido)** | Mantém suas regras; gasta caixas e pode alongar trajetos |
| Mais ligações pela parede | Muda a regra de não dobrar cantos; não alivia as saídas do quadro |
| Circuitos dividindo eletroduto | Muda a sua escolha de circuitos separados e aumenta o agrupamento |

## A conta no projeto de teste (caixa da sala)

| Circuito | Entradas | Quais |
|---|---|---|
| C1 | 3 | do quadro, para o quarto, para o interruptor |
| C2 | 5 | do quadro, três tomadas, para o quarto |
| C3 | 2 | do quadro, para o quarto |
| C4 | 2 | do quadro, para o quarto |

São 12. Se cada circuito ficar inteiro numa só caixa, não há como somar exatamente 6 e 6: a sala precisa de **duas caixas extras**, ou de uma, se o programa dividir um circuito entre as duas. Não testei qual dos dois resultados o programa vai alcançar.

## Regras

1. **Limite:** o campo que já existe nos parâmetros, hoje **6**. Passa a valer no lançamento, além de gerar o aviso. É um critério de projeto que eu propus, **não é valor de norma nem de fabricante**. Se na sua prática o número é outro, altere o campo. Aceita de **4 a 16 (minha decisão)**.
2. **O que conta:** todos os eletrodutos que chegam à caixa, de qualquer circuito ou tipo, inclusive os manuais. O quadro não conta.
3. **Quando criar:** só quando um trajeto lotaria a caixa. Antes disso, o programa aproveita outra caixa de teto que ainda tenha vaga, no mesmo cômodo.
4. **Caixa extra:** caixa de passagem de teto octogonal 4x4, automática, no mesmo cômodo, a pelo menos **0,50 m** das outras caixas e das paredes sempre que o cômodo permitir, do lado dos pontos que vai atender **(minha decisão)**. Atende qualquer circuito.
5. **A luz continua no lugar.** O circuito da própria luminária sempre chega nela; quem muda de caixa são as passagens e as descidas.
6. **Caixa sem uso** é removida.
7. **Trechos manuais** não são mexidos. Se eles sozinhos já passarem do limite, fica o aviso.
8. **Quando não der** (por exemplo, cômodo pequeno demais): o programa lança mesmo assim e avisa qual caixa passou do limite. Nenhum ponto fica sem ligação para cumprir o limite.
9. Continuam valendo: um circuito por eletroduto, uma saída por circuito no quadro, curvas, e menos cruzamentos. Cumprir o limite vem antes de evitar cruzamento **(minha decisão)**: podem aparecer cruzamentos, sempre avisados.
10. O mesmo projeto dá sempre o mesmo resultado.

## Efeito nos materiais

Mais caixas octogonais e, provavelmente, mais metros de eletroduto e de cabo. A conferência vai mostrar o antes e o depois no projeto de teste.

## Aceitação

1. No projeto de teste de três ambientes, nenhuma caixa de teto passa de 6, e os 4 circuitos continuam com continuidade e válidos.
2. A cena de teste anterior (sala e quarto) continua atendendo; informo se surgir cruzamento.
3. Nenhum trecho com dois circuitos; uma saída por circuito no quadro; arandela como fim de linha.
4. Um trecho manual permanece igual.
5. Com limite 8 saem menos caixas, ou as mesmas, que com 6.
6. Lançar duas vezes dá o mesmo desenho.
7. O projeto grande (20 circuitos, 150 pontos) continua dentro de 10 segundos. Se as caixas extras impedirem isso, paro e informo.

## Entrega

Versão **0.2.0a6**, com testes antes do código, cópia de segurança e instalador. Instalo só se você pedir. Nenhum download.

## A cargo de quem programa

Como escolher a posição exata da caixa e a ordem em que os circuitos ocupam as vagas, desde que o resultado se repita.
