# EletricaBIM: paletas ricas e biblioteca por linhas de produtos

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). Está no documento de projeto como atualização A24. Ela **amplia e substitui** a etapa 2 do catálogo (seção 7 da A21).

**(minha decisão)** marca o que eu decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Você pediu que **todas as abas** da paleta tragam uma biblioteca mais rica e refinada, e uma biblioteca extensa de produtos para elétrica residencial, **nos moldes do AltoQi Builder**, com **WEG, Tramontina, Pial e semelhantes**. Escolheu a forma **A com cartas**: biblioteca por linhas, com os seus dados, e pedidos de autorização aos fabricantes.

**Não são objetivos:** copiar a biblioteca, os desenhos ou a tela da AltoQi; trazer fotos ou arquivos BIM de fabricantes; buscar preços na internet.

**Seria fracasso:** um código, uma potência ou uma característica de produto inventada, ou apresentada como conferida; uma paleta grande em que não se acha nada.

## 2. Formas consideradas

| Forma | Ganha | Perde |
|---|---|---|
| **A. Linhas de produtos com os seus dados (escolhida)** | Você recebe os códigos que realmente compra; não depende de ninguém | Os códigos não vêm prontos |
| B. Eu copiar os catálogos publicados | Ficaria pronto mais depressa | Os termos da Legrand não autorizam uso profissional sem permissão; os das outras marcas não conheço. Descartada |
| **C. Pedir autorização (escolhida, em paralelo)** | Uma linha autorizada pode vir junto com o programa | Depende dos fabricantes e pode não dar certo |

Isto não é parecer jurídico.

## 3. Etapas

| Etapa | Versão | Conteúdo |
|---|---|---|
| 1 | 0.2.0a10 | Paleta nova e pontos de **Tomadas, Comandos e Iluminação** |
| 2 | 0.2.0a11 | **Linhas de produtos**, escolha no projeto, lista de materiais e planilhas |
| 3 | 0.2.0a12 | Pontos de **Distribuição, Entrada, Dados, Solar e Aterramento** |

Esta ordem é **(minha decisão)**: primeiro o que mais se usa numa residência. Esta proposta vem **antes da etapa 3 da arquitetura**. As cartas ficam prontas já agora.

Cada etapa é construída, testada, revisada e instalada só se você pedir.

## 4. A paleta nova (etapa 1; vale para todas as abas)

```
┌ Paleta ───────────────────────────┐
│ [ buscar em todas as abas…      ] │
│ ★ Favoritos                       │
│   [Tomada dupla]  [Chuveiro]      │
│ ▾ Uso geral                       │
│   [Simples] [Dupla] [Tripla] …    │
│ ▸ Aparelhos                       │
│ ▸ Pontos de força                 │
└───────────────────────────────────┘
```

- **Itens prontos:** cada item já vem com altura, postos, módulo, potência e tipo de circuito preenchidos. Tudo continua editável.
- **Grupos** que abrem e fecham dentro de cada aba.
- **Busca** que procura em todas as abas, sem depender de acentos.
- **Favoritos** (botão direito) e **usados recentemente**, guardados no seu computador.
- **Salvar como item da paleta:** um ponto configurado do seu jeito vira um item seu.
- **Ícones próprios** distintos para cada variação, e uma dica com a descrição e as peças que o item leva.
- Até a etapa 3, as outras abas já usam a paleta nova, com os pontos que têm hoje.

## 5. Pontos

Os símbolos são **meus, desenhados em código, e não foram conferidos com a NBR 5444**. As potências são **valores iniciais para você conferir um a um**; não vêm de norma nem de fabricante, e nada é calculado sem que o valor apareça nas propriedades. Cada ponto leva peças genéricas na lista.

**Item** é um ponto que o programa já sabe tratar, com opções preenchidas. **Novo** é um ponto com comportamento próprio.

### 5.1 Tomadas (etapa 1)

| Grupo | Opções | Tipo |
|---|---|---|
| Uso geral | Simples, dupla e tripla de 10 A; simples e dupla de 20 A; baixa (0,30 m), média (1,10 m) e alta (2,00 m); caixa 4x4 | Item |
| Aparelhos **(TUE; valor inicial em VA)** | Geladeira 300 · lavadora 1000 · lava-louça 1500 · micro-ondas 1500 · forno elétrico 2000 | Item |
| Especiais | Tomada com USB; tomada de piso; tomada externa com tampa | Item, com peça própria |
| Pontos de força (saída de fio e conector; o aparelho não entra na lista) | Chuveiro 5500 · torneira elétrica 5500 · cooktop 6000 · aquecedor 3000 · ar-condicionado 1500 · bomba 750 · portão 500 | **Novo** |

Todos os aparelhos e pontos de força são **TUE**, um circuito por ponto. Chuveiro, torneira, cooktop, aquecedor e ar-condicionado vêm em 220 V; os demais, em 127 V **(minha decisão)**.

### 5.2 Comandos (etapa 1)

| Item ou ponto | Fiação | Tipo |
|---|---|---|
| Interruptor de 1, 2 e 3 teclas; paralelo de 1, 2 e 3; intermediário; dimmer | Como hoje; todas as teclas de um ponto têm a mesma função | Item |
| Conjunto interruptor + tomada (1+1, 2+1, paralelo+1) | Comanda luzes **e** é tomada, com carga e circuito (fase, neutro e PE). Comando e tomada em circuitos diferentes: um eletroduto de cada. De fábrica, a tomada tem 100 VA | **Novo** |
| Sensor de presença (parede ou teto); fotocélula; minuteria | Comandam como interruptor simples e levam também **neutro**. Não fazem paralelo | **Novo** |
| Pulsador; campainha; interruptor inteligente; controle de ventilador | **Fiação não calculada**: lançamento e materiais, com aviso | **Novo** |

### 5.3 Iluminação (etapa 1)

| Item ou ponto | Fiação | Tipo |
|---|---|---|
| Ponto de luz, plafon, painel LED (embutir e sobrepor), lustre, pendente, tubular LED, trilho | Como o ponto de luz | Item, com peça própria |
| Spot embutido | Como o ponto de luz; 1 caixa de ligação por spot | Item |
| Arandela interna e externa; balizador; refletor | Parede, como a arandela | Item |
| Poste de jardim; luminária de piso; fita LED com fonte | Como ponto de teto ou de parede, conforme onde são lançados | Item **(minha decisão)** |
| Ventilador de teto (com ou sem luz) | Grupo **Iluminação**: comandado por interruptor; caixa reforçada | **Novo** |
| Luminária de emergência | Parede, no circuito de iluminação, **sem comando** e sem o aviso de luz sem comando | **Novo** |

Potência de fábrica das luminárias: 100 VA nos pontos de teto, como hoje, e nos demais o valor que o ponto de origem já usa.

### 5.4 Demais abas (etapa 3)

| Aba | Opções |
|---|---|
| Distribuição | Quadros de 8, 12, 18, 24, 36 e 44 posições; caixas 4x2, 4x4, octogonal, de piso e de passagem em tamanhos comuns; condulete |
| Entrada | Medição monofásica, bifásica e trifásica; padrão em poste e em mureta |
| Dados | Tomada de dados simples e dupla, TV, telefone; câmeras; access point; vídeo porteiro; central e sensor de alarme; rack, patch panel e DG |
| Solar | O que há hoje, mais microinversor e chave seccionadora |
| Aterramento | DPS por classe e número de polos; hastes; BEP; caixa de equipotencialização; SPDA como hoje |

Os pontos novos de Dados, Solar e alarme entram **só para desenho e materiais**, sem dimensionamento.

## 6. Linhas de produtos (etapa 2)

- Uma **linha** é um conjunto de produtos seus, por exemplo «Pial Plus+ branco»: fabricante, nome e, para cada peça genérica, **código, descrição do produto, preço, fonte do dado e data**.
- No projeto, você escolhe **uma linha por família**: tomadas e interruptores; proteção; quadros; caixas e eletrodutos; cabos; iluminação. Tomadas e interruptores aceitam também escolha **ponto a ponto**, para um ambiente com outra linha.
- A lista de materiais passa a mostrar **Fabricante e linha**. Peça sem produto na linha escolhida sai genérica, marcada **«sem produto nesta linha»**.
- **Planilha da linha:** o programa gera uma planilha com todas as peças genéricas (ou só as do projeto) para você preencher e importar. A importação mostra o que muda, pede confirmação e recusa o arquivo inteiro se uma linha estiver errada, como a do cadastro atual.
- As linhas ficam **no seu computador** (`%APPDATA%\EletricaBIM\linhas.json`) e **não são distribuídas** com o programa. Você pode exportar e importar uma linha como arquivo; o uso e o compartilhamento dos dados são responsabilidade de quem os preencheu.
- Se um fabricante **autorizar por escrito**, a linha dele pode vir junto com o programa, com o crédito e as condições dele. Isso será uma atualização nova.
- **Os cálculos não mudam** com a escolha da linha: os dados do produto não são usados no dimensionamento nem conferidos. O aviso de capacidade de interrupção **não verificada** continua.

## 7. Cartas aos fabricantes

Estão em `docs\cartas\`, uma para a WEG, uma para a Tramontina e uma para a Legrand (Pial). Pedem autorização para incluir **códigos, descrições e características técnicas**, com crédito, sem fotos, arquivos BIM nem preços. **Eu não envio nada**: você completa os seus dados, escolhe o canal de cada empresa e decide se envia.

## 8. Arquivos

Os projetos continuam no mesmo formato. Um projeto com pontos novos aberto numa versão antiga mostra esses pontos como **«tipo ausente»**, sem apagá-los.

## 9. Aceitação

**Etapa 1**
1. Cada item das abas Tomadas, Comandos e Iluminação é lançado com as opções prontas, aparece com ícone e símbolo e gera peças na lista de materiais, sem linha «sem composição».
2. A busca acha «chuveiro» e «emergencia» a partir de qualquer aba; favoritos e recentes continuam depois de reabrir o programa.
3. Um item salvo por você aparece na paleta e pode ser removido.
4. Conjunto interruptor + tomada: a continuidade e os condutores saem corretos com comando e tomada no mesmo circuito e em circuitos diferentes.
5. Sensor, fotocélula e minuteria levam neutro; pulsador e campainha avisam que a fiação não é calculada; a luminária de emergência não gera aviso de luz sem comando.
6. Cada ponto de força entra no seu próprio circuito no «Auto-circuitar».
7. O projeto de teste de três ambientes abre com os mesmos circuitos, cabos e lista de materiais.

**Etapa 2**
1. Gerar a planilha de uma linha, preencher e importar faz a lista sair com os códigos, preços e o nome da linha.
2. Peça sem produto aparece marcada; trocar de linha troca os códigos; Desfazer volta.
3. Dois pontos com linhas diferentes saem em linhas separadas da lista.
4. Planilha com erro não muda nada; arquivo de linhas danificado é recusado e não é sobrescrito.

A **etapa 3** terá a própria lista de aceitação na hora de construí-la.

## 10. A cargo de quem constrói

Organização do código, desenho dos ícones e símbolos, peças genéricas de cada ponto novo (mostradas a você na conferência) e textos de ajuda.
