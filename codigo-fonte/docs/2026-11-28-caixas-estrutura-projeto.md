# EletricaBIM: lançamento sem criar peças, e sapatas, pilares, vigas e lajes

Data: 28/11/2026. **Situação: aprovado em 28/11/2026** ("Aprovo"). Está no documento de projeto como atualização A27.

**(minha decisão)** marca o que eu decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Seu pedido de 28/11/2026: "não crie pontos de luz ou caixas que não tenham sido criadas pelo usuário. Em arquitetura trabalhe na criação, lançamento e edição de sapatas, lajes, vigas e pilares. Verifique a criação das elevações, fachadas e cortes." Sobre a estrutura você escolheu a **forma A: lançamento à mão**.

**Objetivo:** o projeto só contém o que você colocou; e a arquitetura passa a ter as quatro peças de estrutura, que você lança, corrige e vê nos desenhos.

**Não são objetivos:** calcular, dimensionar ou verificar estrutura; armadura; quantitativo de concreto; avisar quando um eletroduto atravessa uma viga ou um pilar; desviar o traçado da estrutura.

**Seria fracasso:** aparecer no projeto uma peça que você não lançou; uma peça sua ser apagada ou movida sem você mandar; um projeto antigo abrir diferente; um desenho sugerir que a estrutura foi calculada.

## 2. Formas consideradas para a estrutura

| Forma | Ganha | Perde |
|---|---|---|
| **A. Lançamento à mão (escolhida por você)** | Você controla cada peça | Mais cliques |
| B. Geração a partir das paredes | Rápido no começo | Cria peças que você não pediu |
| C. Importar de um programa de estrutura (IFC) | Peças prontas | Não atende criar e editar |

## 3. Etapas

| Etapa | Versão **(minha decisão)** | Conteúdo |
|---|---|---|
| 1 | 0.2.0a15 | Lançamento sem criar peças (seção 4). Leva junto as elevações da a14 |
| 2 | 0.2.0a16 | Pilares e sapatas |
| 3 | 0.2.0a17 | Vigas e lajes |
| 4 | 0.2.0a18 | Fachadas e cortes (já aprovados em A26, seção 7), agora com a estrutura |

Do que estava previsto para a arquitetura (A22, etapa 3), **forro, telhado, escada e copiar entre pavimentos continuam pendentes**, para depois destas quatro. Linhas de produtos, tabelas, unifilar, carimbo importado e pontos novos também.

## 4. Etapa 1: o lançamento usa só o que você lançou

O **Lançar automático** continua criando **eletrodutos** (curvas, um circuito por eletroduto, uma saída por circuito no quadro). **Não cria mais nenhum ponto nem caixa.** Hoje ele cria caixas de passagem no teto em três casos:

| Caso | Como passa a ser |
|---|---|
| Cômodo sem ponto no teto | O lançamento liga o que as regras de ligação permitirem com os seus pontos. O que ficar sem caminho **não é ligado**, e o aviso diz o cômodo e quais pontos: "lance um ponto de luz ou uma caixa no cômodo, ou ligue à mão" |
| Caixa com mais eletrodutos que o limite | Antes de lotar, aproveita outra caixa **sua** com vaga. Sem outra, **liga mesmo assim** e avisa qual caixa passou do limite |
| Trecho de laje com mais de 15 m em planta | **Cria o trecho inteiro** e avisa que falta caixa de passagem |

- Isso **substitui a regra A20** ("Mais caixas de teto"). O limite de eletrodutos por caixa continua nos parâmetros e continua gerando aviso.
- O valor de 15 m é o que o programa já usa; não é afirmação minha sobre a norma.
- Os avisos nunca criam nada, nem oferecem um botão que crie **(minha decisão)**.
- **Projeto já salvo:** as caixas que o programa criou antes continuam lá até você usar **Lançar automático** de novo. Aí as que ficarem sem eletroduto são removidas, como hoje; as ligadas a um trecho que você editou à mão ficam. Uma caixa criada pelo programa **e mudada por você** também é removida se ficar sem uso, porque o projeto não registra essa mudança.
- Não achei no código nenhum caminho em que o programa crie **ponto de luz**. Um teste passa a garantir que nenhum comando automático acrescente elemento.

**Efeito esperado:** no projeto de três ambientes voltam caixas acima do limite, com aviso. A conferência mostra o antes e o depois (caixas, cruzamentos, metros de eletroduto e cabo, pontos sem ligar).

### Aceitação da etapa 1
1. Em qualquer cena de teste, os elementos depois do lançamento são os mesmos de antes dele (nenhum a mais).
2. Os três casos da tabela geram aviso que identifica o cômodo, a caixa ou o trecho.
3. Cômodo com ponto de luz do usuário continua servindo de passagem.
4. Continuam valendo um circuito por eletroduto, uma saída por circuito no quadro e arandela como fim de linha.
5. Trecho manual não muda. Lançar duas vezes dá o mesmo desenho.

## 5. Estrutura: regras comuns (etapas 2 e 3)

- **Só desenho.** Nenhuma medida é calculada nem conferida. As medidas iniciais são editáveis, **não são valores de norma nem indicam dimensionamento**.
- Cada peça pertence a um **pavimento**; os níveis são medidos a partir do piso dele. Não é preciso criar um pavimento de fundação **(minha decisão)**.
- Cada peça tem um **nome** que sai no desenho, numerado sozinho e editável: P1, P2… (pilares), S1… (sapatas), V1… (vigas), L1… (lajes). Um número apagado não é reaproveitado, e uma cópia ganha número novo **(minha decisão)**.
- Camadas novas: **Pilares**, **Vigas**, **Lajes** e **Fundações**.
- **Nada é criado, movido ou apagado junto:** apagar ou mover parede não mexe na estrutura; sapata e pilar são independentes (para movê-los juntos, selecione os dois) **(minha decisão)**.
- A estrutura não muda ambientes, áreas, paredes, eletrodutos nem a lista de materiais.
- **Editar:** selecionar, mover, copiar, girar, espelhar, apagar, filtrar a seleção, mudar medidas no painel (também em várias peças de uma vez). Camada travada recusa. Cada ação é um passo de Desfazer.
- Comandos num grupo **Estrutura** da aba Arquitetura, com botões à vista, cabendo em 1366 de largura (a faixa pode rolar).
- Pranchas: duas disciplinas novas de vista de planta, **Estrutura** (paredes, eixos, pilares, vigas, lajes) e **Fundações** (eixos, pilares, sapatas) **(minha decisão)**. Nas disciplinas elétrica e arquitetura aparecem os **pilares**; "Tudo" mostra tudo.
- Arquivo: versão 9 → **10** na etapa 2. Projetos antigos abrem iguais; um projeto salvo na a16 não abre nas anteriores. As vigas e lajes da etapa 3 sobem para **11**.
- Os desenhos continuam com o aviso de prévia.

## 6. Etapa 2: pilares e sapatas

### 6.1 Pilar
- **Lançar:** um clique. Na barra de opções: seção **retangular** (largura × comprimento) ou **circular** (diâmetro), rotação e **ponto de inserção** (centro, meio de cada face ou um dos cantos) para encostar em parede ou eixo **(minha decisão)**. Usa os encaixes que já existem (pontas, cruzamentos, eixos). A ferramenta continua ativa até Esc.
- **Medidas:** seção, rotação, base (0,00) e altura. Altura vazia = **até o pé-direito**, e acompanha o pavimento.
- **Iniciais:** 0,15 × 0,30 m.
- **Desenho em planta:** contorno preenchido, por cima da parede, com o nome.

### 6.2 Sapata
- **Lançar:** um clique; encaixa no **centro de um pilar**. Retangular, com rotação.
- **Medidas:** largura, comprimento, altura e **nível do topo** (negativo = abaixo do piso).
- **Iniciais:** 0,80 × 0,80 × 0,30 m, topo em −1,00 m.
- **Desenho em planta:** contorno tracejado com o nome. Um bloco prismático; sapata inclinada, corrida, radier e estacas ficam de fora **(minha decisão)**.

### 6.3 Nas vistas
- **Isométrico:** pilares em volume, cortados na mesma altura das paredes, e escondem o que está atrás. Sapatas aparecem se a camada Fundações estiver ligada; começa desligada.
- **Elevação interna:** pilar que salta para dentro do ambiente naquela face aparece com a largura e a altura dele. Um ponto atrás do pilar continua desenhado; o programa não avisa **(minha decisão)**.

### Aceitação da etapa 2
1. Pilar de 0,20 × 0,40 lançado num cruzamento de eixos, com inserção no canto, tem esse canto exatamente no cruzamento; girado 90°, as medidas trocam no desenho.
2. Em 1:50 no PDF, o lado de 0,40 m mede 8,0 mm.
3. Sapata clicada sobre um pilar fica centrada nele.
4. Mover, copiar, girar, espelhar, apagar e mudar medidas funcionam, com um Desfazer cada.
5. Apagar uma parede não muda nenhum pilar nem sapata.
6. Salvar e reabrir mantém as peças; o projeto de três ambientes abre igual e mantém circuitos, cabos e materiais.

## 7. Etapa 3: vigas e lajes

### 7.1 Viga
- **Lançar:** dois cliques (início e fim), em sequência até Esc; encaixa no centro de pilares. Opção de linha de desenho: eixo, face esquerda ou face direita, como nas paredes.
- **Medidas:** largura, altura e **nível do topo**. Topo vazio = no pé-direito.
- **Iniciais:** 0,15 × 0,40 m.
- **Editar:** arrastar as pontas, além do comum. Vigas retas; inclinada e curva ficam de fora.
- **Desenho em planta:** duas linhas **tracejadas** (está acima do corte da planta), com nome e seção, por exemplo "V1 15×40".

### 7.2 Laje
- **Lançar**, de duas formas: **contorno clicado** ponto a ponto (Enter ou clique no primeiro fecha) ou **um clique dentro de um cômodo**, que copia o contorno interno dele.
- **Medidas:** espessura e posição: **teto** (face de baixo no pé-direito), **piso** (face de cima no nível 0) ou um nível digitado.
- **Inicial:** 0,12 m, teto.
- **Editar:** arrastar um vértice, além do comum. O contorno copiado de um cômodo **não acompanha** as paredes depois **(minha decisão)**. Contorno que se cruza é recusado. Abertura na laje fica de fora.
- **Desenho em planta:** contorno em traço fino com nome e espessura, "L1 h=12". Não cobre o que está embaixo.

### 7.3 Nas vistas
- **Isométrico:** vigas em volume, respeitando a altura de corte. Lajes obedecem à camada Lajes, que **começa desligada** para não tapar a instalação; ligada com paredes inteiras, ela esconde como qualquer volume.
- **Elevação interna:** viga rente ou saliente naquela face aparece como faixa, no nível dela. Laje não aparece.

### Aceitação da etapa 3
1. Viga de 3,00 m entre dois pontos, em 1:50, mede 60 mm no PDF.
2. Laje criada por clique num cômodo de 9,00 m² tem contorno de 9,00 m².
3. Laje de contorno cruzado é recusada e nada muda.
4. Editar viga e laje funciona com um Desfazer por ação.
5. Com a camada Lajes ligada e desligada, o isométrico mostra o que a regra diz.
6. Salvar e reabrir mantém tudo; o formato é 11.

## 8. Elevações, fachadas e cortes

- **Elevações internas:** prontas na a14, com testes, autoteste e conferência de 12 desenhos. Não tiveram teste seu.
- **Fachadas e cortes:** não existem ainda. Ficam na etapa 4, pelas regras aprovadas em A26 (seção 7). Acréscimo a elas: pilares, vigas, lajes e sapatas aparecem; o que o corte atravessa sai **preenchido**, como as paredes **(minha decisão)**. Sem hachura de material.
- A etapa 4 terá plano próprio; se o que você vir nas etapas 2 e 3 pedir mudança, entra como atualização.

## 9. Entrega

Uma versão por etapa, com testes antes do código, cópia de segurança, uma revisão independente, documento de conferência e instalador. **Instalo só quando você pedir.** Paro ao fim de cada etapa. Nenhum download. A parte elétrica continua incompleta.

## 10. A cargo de quem constrói

Organização do código, ícones, atalhos, cores das camadas novas, textos de ajuda e a escolha entre estender ou não os módulos de sólidos já usados pelo isométrico.
