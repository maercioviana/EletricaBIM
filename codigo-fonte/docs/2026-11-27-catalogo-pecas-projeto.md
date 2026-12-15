# EletricaBIM: catálogo de pontos e peças (A21)

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). O que está marcado **(minha decisão)** é escolha minha, que você pode mudar. O restante veio de você ou do que você confirmou.

## 1. Intenção

Pedido: "continue a melhorar o programa como foi solicitado, enfase em arquitetura e catalogo de peças para instalação elétrica." Sobre o catálogo: **"Pontos e peças"**.

Hoje há 29 itens para lançar (só um interruptor) e nenhum cadastro das peças usadas na instalação. A lista de materiais do projeto de teste foi montada por um script à parte.

**Objetivo:** o programa dizer, com origem rastreável, que peças e que quantidades o projeto desenhado usa, e exportar isso para Excel. E ter mais tipos de ponto para lançar. A arquitetura vem depois, em outro documento.

### Não são objetivos

- Marcas, códigos de fabricante ou preços preenchidos por mim. Tabelas como SINAPI.
- Orçamento (mão de obra, BDI, composições de serviço).
- Modelos 3D e importação do `constructcraft-components` (fica para depois; nada é baixado).
- Dimensionar ramal de entrada e aterramento.
- Linhas de material avulsas digitadas no projeto. **(minha decisão)**
- Fórmulas livres criadas pelo usuário.

### O que seria fracasso

Quantidade sem origem ou inventada; peça contada duas vezes (ou um DR compartilhado contado por circuito); item que o programa não calcula aparecer com número; uma atualização apagar preços, códigos ou composições que você editou, ou esconder itens novos.

## 2. Caminhos considerados

| Caminho | A favor | Contra |
|---|---|---|
| **A. Tabela de peças e composição por ponto (escolhido: "opção A")**, com importação e exportação das peças em Excel | Cada peça é alterada uma vez; sem fórmulas; fácil de conferir | Uma regra muito diferente das previstas pede mudança no programa |
| B. Regras livres com fórmulas | A mais flexível | Curva de aprendizado; erro de fórmula passa despercebido |
| C. Planilha como cadastro | Preenchimento em massa | Frágil a mudanças na planilha; edição fora do programa |

## 3. Entrega em etapas

| Etapa | Versão **(minha decisão)** | Conteúdo |
|---|---|---|
| 1 | 0.2.0a7 | Cadastro de peças, composições dos 29 pontos atuais, regras, lista de materiais, Excel |
| 2 | 0.2.0a8 | Pontos novos, com símbolos e composições |
| 3 | outro documento | Arquitetura |

Você testa cada uma antes da seguinte. Instalo só se você pedir. Nenhum download novo (o `openpyxl`, já aprovado e instalado, passa a ir no instalador).

## 4. Peças e composições (etapa 1)

### 4.1 Peça

Identificador fixo, grupo, descrição, unidade (`un`, `m`, `cj`, `polo`), **código** e **preço unitário**, os dois opcionais e vazios de fábrica. Grupos: Caixas, Acabamentos, Módulos, Iluminação, Cabos, Eletrodutos, Acessórios, Quadro e proteção, Entrada, Aterramento, Dados, Solar. Descrições genéricas, sem marca.

### 4.2 Composição de um tipo de ponto

Lista de linhas: **peça**, **quantidade** e, se for o caso, uma **condição** ("quando a opção X for Y", uma ou mais, todas valendo). A quantidade é um número fixo **ou** o valor de uma opção numérica do ponto (postos, teclas, polos, baterias, linhas × colunas), opcionalmente multiplicado por um fator. Não há outras contas.

Um ponto cujo tipo não tenha composição aparece na lista como **"sem composição"**, com a contagem, e nunca some em silêncio.

### 4.3 Composições de fábrica **(minha decisão; confira)**

| Ponto | Peças por ponto |
|---|---|
| Tomada, média e alta | caixa de embutir conforme a opção `caixa` (4x2 ou 4x4); suporte e placa do mesmo tamanho; módulo de tomada 2P+T, quantidade = `postos`, de 10 A ou 20 A conforme a nova opção **módulo** (padrão 10 A) |
| Interruptor | caixa conforme `caixa`; suporte e placa; módulo conforme `funcao` (simples, paralelo, intermediário ou dimmer), quantidade = `teclas` |
| Ponto de luz e Painel LED | caixa octogonal 4x4 de teto; luminária (uma peça para cada um dos dois tipos) |
| Arandela | caixa 4x2; luminária arandela |
| Caixa de passagem | caixa conforme `modelo` e `local`; tampa cega. As caixas **automáticas** do lançamento entram aqui |
| Caixa de passagem grande | caixa conforme `material`, `tamanho` e `montagem`, com tampa. Cada combinação sem peça cadastrada usa uma peça cuja descrição é montada dessas opções |
| Quadro | quadro de distribuição com o número de posições `disjuntores`, com barramentos de neutro e PE |
| DPS | DPS conforme `classe`, quantidade = `polos` |
| Caixa de medição | a caixa de medição |
| Padrão de entrada | **uma** peça: padrão de entrada em poste ou em mureta, conforme `tipo`, **sem** a caixa de medição, que é um ponto próprio **(minha decisão)**. Condutores, eletroduto e disjuntor do ramal: ver 4.6 |
| Haste | haste; caixa de inspeção quando `caixa` = Sim |
| BEP, Captor Franklin | o próprio item |
| Dados | o próprio equipamento; tomada de dados leva também caixa e placa, com módulos = `postos` |
| Solar | o próprio equipamento; arranjo fotovoltaico: módulos = linhas × colunas; banco: baterias = `baterias` |

Dados, solar e SPDA ficam só com o equipamento: cabos, fixações e acessórios deles **não** são levantados, e a lista diz isso.

### 4.4 O que vem do desenho e do cálculo

| Item | Regra |
|---|---|
| Cabos | Os totais da relação de cabos atual (trechos desenhados mais alimentadores com comprimento informado no quadro), por seção, função **e cor** (fase por letra), com a sobra do projeto (hoje 15 %) |
| Cabos sem eletroduto | Comprimentos "estimados" aparecem em linha separada, **fora do total** |
| Eletrodutos | Soma do comprimento dos eletrodutos de circuito (inclusive os antigos) por diâmetro, mais **sobra editável de 10 % (minha decisão)**. Tipo do eletroduto: um texto do projeto, padrão "flexível corrugado, PVC" |
| Eletrodutos sem diâmetro calculado | **Alimentadores, entrada e dados** desenhados entram em linhas próprias, com os **metros do desenho** e a descrição "diâmetro não calculado" (o número que o programa mostra neles hoje é um padrão interno e não é usado). Trecho em que os cabos não cabem em nenhum diâmetro: "diâmetro não definido". Nada disso é somado a uma peça com diâmetro **(minha decisão)** |
| Disjuntor de circuito | 1P em F-N, 2P em F-F, 3P em 3F, com a corrente calculada |
| Disjuntor geral | Um por quadro com circuitos, com tantos polos quantas fases o quadro tem |
| Disjuntor de alimentador | Um por alimentador de subquadro, com a corrente que o programa já calcula e tantos polos quantas fases o quadro alimentado tem. Conta nas posições do quadro de cima, e o geral do subquadro continua. No quadro sem outro acima, mesmo com comprimento informado (os cabos entram, como hoje), a proteção na origem é da entrada e **não é listada** **(minha decisão)** |
| DR | Um por DR real: **o compartilhado conta uma vez**; o IDR geral do quadro, quando houver, conta uma vez. Os polos são os que o cálculo atual define (critério C9): um DR que junta fases diferentes sai com 4 polos, mesmo em quadro bifásico. A lista não muda o cálculo |
| Inválido | Disjuntor ou DR sem solução entra como linha **"não definido"**, sem quantidade somada a nenhuma peça |

Se os polos dos disjuntores de um quadro (circuitos, alimentadores e geral), somados aos dos DR e dos DPS, passarem do número de posições do quadro, aparece aviso. A contagem é de 1 posição por polo. **(minha decisão)**

O ponto DPS ganha a opção **quadro**. Vazia num projeto com um só quadro, vale esse. Vazia com mais de um, o DPS entra na lista, mas não nas posições de nenhum, com aviso. **(minha decisão)**

No projeto de teste, essa conta dá **14 posições num quadro de 12** (disjuntores e geral 7, DR 4, DPS 3). O aviso deve aparecer: é um resultado esperado do teste.

Peças calculadas (cabo por seção e função, disjuntor por polos e corrente, DR, eletroduto por diâmetro) usam identificadores previsíveis, para que código e preço preenchidos valham em outros projetos. Uma combinação ainda não cadastrada aparece sem código nem preço.

### 4.5 Regras de acessórios (por projeto)

Cada regra: peça, **base** e **fator**. Bases: por ponta de eletroduto no quadro; por ponta de eletroduto em caixa; por trecho de eletroduto; por metro de eletroduto; por circuito. O resultado é arredondado para cima no total. A origem na lista é "regra (critério de projeto)". Fator 0 desliga a regra.

As regras valem só para os eletrodutos de circuito terminal. De fábrica **(minha decisão)**: bucha e arruela, 1 por ponta no quadro, **ligada**; conector de emenda, luva, curva e abraçadeira, **desligadas** (fator 0), para você ligar conforme o seu tipo de eletroduto.

### 4.6 O que não é calculado

Quando o projeto tiver entrada ou aterramento, a lista mostra linhas **"não calculado"**, com a quantidade vazia: condutores, eletroduto e disjuntor do ramal de entrada (os valores do ponto são mostrados como "valor informado no ponto, não calculado"); trecho dos alimentadores desenhados sem comprimento informado no quadro; cabos de aterramento.

## 5. Lista de materiais (etapa 1)

- Aba nova **Materiais** na faixa **(minha decisão)**, com os botões Lista de materiais, Cadastro de peças e Regras do projeto.
- A lista é um painel como o da relação de cabos, atualizado com o desenho. Colunas: Grupo, Peça, Código, Quantidade, Unidade, Origem (pontos, traçado, cálculo, regra, não calculado), Preço unitário, Preço total.
- Selecionar uma linha vinda de pontos mostra esses pontos na planta.
- Quantidades iguais da mesma peça com a mesma origem são somadas. Metros são arredondados para cima no total.
- **Preço total só existe onde há preço.** O rodapé mostra a soma e diz quantas linhas ficaram sem preço, chamando o valor de **parcial**. Não é orçamento.
- Exportação em **XLSX** e **CSV**, com data, nome do projeto, premissas (sobras e regras) e os avisos de que há itens não calculados.

## 6. Cadastro de peças e onde fica salvo (etapa 1)

- O cadastro de fábrica vem com o programa. **Suas alterações e criações ficam num arquivo seu**, em `%APPDATA%\EletricaBIM`, que guarda **só o que você mudou**. Assim, uma atualização traz itens novos sem apagar os seus. Vale para peças e composições. **(minha decisão)**
- "Restaurar o de fábrica" age em um item por vez. Peça criada por você pode ser excluída se nenhuma composição ou regra a usar.
- Um arquivo seu com erro é recusado com a indicação do problema, usa-se o de fábrica e o arquivo **não é sobrescrito**.
- Regras de acessórios, sobras e tipo de eletroduto são **do projeto**. Preços, códigos e composições são do seu cadastro: a mesma obra aberta em outro computador usa o cadastro de lá. **(minha decisão)**
- **Excel:** exporta o cadastro de peças e importa de volta. A importação casa pelo identificador; linha com identificador novo cria peça; não exclui nada. Qualquer linha com erro recusa o arquivo inteiro, dizendo a linha. Antes de aplicar, o programa mostra quantas peças mudam e quantas são novas, e pede confirmação.
- O catálogo de **pontos** que o programa já permite copiar e editar (hoje uma cópia inteira) passa a ser combinado com o de fábrica **item a item e opção a opção (minha decisão)**: o que está no seu arquivo vale; itens de fábrica que faltam continuam aparecendo; e **opções novas** de um item (como `módulo` da tomada) são acrescentadas ao seu. Uma cópia feita antes, mesmo sem edições, mantém os valores gravados nela, inclusive os padrões antigos. Neste computador não há cópia editada hoje.

## 7. Pontos novos (etapa 2)

Símbolos próprios desenhados em código, **não conferidos com a NBR 5444**. As cargas são valores iniciais editáveis, sem conferência com norma ou fabricante.

Comportamento e composição **(minha decisão; confira)**:

| Ponto | Circuito e fiação | Peças por ponto |
|---|---|---|
| Interruptor de 1, 2 ou 3 teclas, paralelo, intermediário | O interruptor atual com as opções preenchidas. Cada tecla pode comandar um conjunto de luzes, como hoje; todas as teclas de um ponto têm a mesma função | como o interruptor |
| Conjunto interruptor + tomada | Comanda luzes como interruptor **e** é tomada, com carga e circuito (fase, neutro e PE). Comando e tomada em circuitos diferentes: um eletroduto de cada. De fábrica: 1 tecla, 1 tomada, 100 VA | caixa 4x2 ou 4x4; suporte e placa; módulo de interruptor × teclas; módulo de tomada 10 A ou 20 A × postos |
| Sensor de presença (parede ou teto) | Comanda como um interruptor simples e leva também **neutro** à caixa. Não faz paralelo | caixa 4x2 (parede) ou octogonal (teto); sensor |
| Fotocélula (parede) | Como o sensor | caixa 4x2; fotocélula |
| Pulsador | **Fiação não calculada**: só lançamento e materiais, com aviso | caixa 4x2; suporte e placa; módulo pulsador |
| Campainha | Como o pulsador | caixa 4x2; campainha |
| Chuveiro | Força, na parede, circuito próprio TUE, 220 V, 5.500 VA | caixa 4x2; placa com saída de fio; conector para ligação direta. O chuveiro **não** entra na lista |
| Ar-condicionado | Força, na parede, TUE, 220 V, 1.500 VA | caixa 4x4; placa com saída de fio; conector. O aparelho **não** entra na lista |
| Ventilador de teto | **Grupo Iluminação**: comandado por interruptor como um ponto de luz e, no Auto-circuitar, vai para a iluminação. 100 VA | caixa octogonal reforçada para ventilador; ventilador |
| Spot embutido | Como o ponto de luz | spot; caixa de teto octogonal para a ligação, 1 por spot |
| Pendente | Como o ponto de luz | caixa octogonal 4x4; luminária pendente |
| Tubular LED | Como o ponto de luz | caixa octogonal 4x4; luminária tubular com lâmpadas (uma peça) |
| Refletor | Parede, como a arandela | caixa 4x2; refletor |
| Luminária de emergência | Parede, no circuito de iluminação, **sem comando**: não se liga a interruptor e não gera o aviso de luz sem comando | caixa 4x2; luminária de emergência |

## 8. Aceitação

**Etapa 1**, no projeto de teste de três ambientes, relançado:
1. Caixas: 13 caixas 4x2; 1 caixa 4x4; caixas octogonais de teto = 3 pontos de luz mais as caixas automáticas do lançamento.
2. 14 módulos de tomada; 13 placas 4x2 e 1 placa 4x4; 3 módulos de interruptor simples.
3. Disjuntores: 2 de 1P 10 A, 1 de 1P 16 A, 1 de 2P 10 A e o geral 2P 25 A. DR 25 A, 30 mA, 2P: 2.
4. Metros de cabo iguais aos da relação de cabos; metros de eletroduto iguais à soma dos trechos, mais a sobra.
5. Dois circuitos num DR compartilhado: um DR só.
6. Ramal e aterramento aparecem como "não calculado", sem quantidade.
7. Preencher código e preço numa peça, fechar e reabrir o programa: continuam lá; o total é "parcial".
8. Exportar o XLSX e reabrir: mesmas linhas e números. Importar peças com uma linha errada: nada muda.
9. Um ponto de tipo sem composição aparece como "sem composição".
10. Um catálogo de pontos copiado por uma versão anterior não esconde os itens novos.

**Etapa 2:** cada ponto novo pode ser lançado, salvo e reaberto, e aparece na lista com as peças da seção 7; conjunto, sensor e fotocélula dão a fiação descrita, com PE em todo trecho; chuveiro e ar-condicionado criam circuito próprio no Auto-circuitar; o ventilador vai para a iluminação; a emergência não gera aviso de luz sem comando; pulsador e campainha geram o aviso de fiação não calculada.

Em ambas: testes antes do código, processo terminando com código 0, conferência da tela por capturas e revisão independente. O teste com o mouse é seu.

## 9. A cargo de quem programa

Formato dos arquivos; identificadores; descrições das peças de fábrica; desenho das telas e dos símbolos; ordem das linhas.
