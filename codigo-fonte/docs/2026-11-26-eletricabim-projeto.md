# EletricaBIM: documento de projeto da versão 1

Data: 26/11/2026. **Revisão 3, aprovada.** Resposta do usuário, repassada pela sessão que iniciou esta: "aprovado e liberado, qualquer alteração entrará como atualização do software". A resposta foi dada sem ver a revisão 2. Por isso, os itens dela que ampliavam o escopo passaram para a seção 13, como atualizações futuras. O nome é provisório e não foi pesquisado como marca.

## 1. Intenção

Um programa para Windows, instalado por um instalador próprio, para projeto elétrico **predial de baixa tensão**. Ele parte do plugin Elétrica do IngeTrazo e usa a organização de tela do Revit, do Plant 3D e do AutoCAD Architecture.

O pedido não disse quem vai usar o programa, nem se será distribuído ou vendido. Suposição: você e outros projetistas brasileiros, com distribuição como software livre.

**A versão 1 está pronta quando:** o instalador instala e abre o programa neste computador; o projeto de exemplo (seção 9) vai da planta de fundo até as pranchas; as três listas de conferência foram aceitas por você; os testes passam e terminam com código 0; e a matriz de recursos diz o que falta.

### Não são objetivos

- Paridade com produtos da Autodesk.
- Comandos industriais, CLP, tubulação, média tensão, curto-circuito, seletividade, arco elétrico e iluminância por ponto.
- DWG, RVT e RFA nativos; editor de famílias; trabalho em equipe ou em nuvem.
- Abrir projetos `.igz` feitos com o plugin.

### O que seria fracasso

Mostrar um número de dimensionamento errado ou sem origem; apresentar como verificado o que não foi verificado; perder um projeto salvo; copiar ícones, marcas ou outros materiais da Autodesk.

## 2. Decisões já aprovadas

Sua resposta: "prossiga com a aprovação dos pontos e faça as correções necessarias" (repassada pela sessão que iniciou esta).

| Ponto | Decisão |
|---|---|
| Arquitetura | Programa independente, Python e PySide6, planta 2D própria e vista 3D |
| Escopo | Predial de baixa tensão, entregue em 3 fases |
| Licença | GPL-3.0-or-later |
| Formatos de troca | DXF e IFC4 |
| Downloads | NSIS (`NSIS.NSIS`, pelo winget) e, do PyPI, PySide6, ezdxf, IfcOpenShell, Shapely, NumPy, ReportLab, openpyxl, PyInstaller e pytest, com dependências. Qualquer outro pede nova autorização |

### Alternativas consideradas

| Opção | Prós | Contras |
|---|---|---|
| **A. Independente (escolhida)** | Controle da interface e do modelo de dados; testável sem o IngeTrazo | É preciso criar editor 2D, paredes e pranchas |
| B. IngeTrazo com o plugin num instalador | Menos trabalho e 3D completo | A interface dependeria de partes internas de um programa na versão 0.x |
| C. Cópia modificada do IngeTrazo | Aproveita o 3D | Manutenção pesada; modelo de faces e arestas |

## 3. Como o programa é dividido

Pasta do projeto: `Documents\EletricaBIM`, com ambiente Python 3.13 próprio.

| Parte | O que faz | Depende de |
|---|---|---|
| `modelo` | Projeto, pavimentos, paredes, aberturas, ambientes, elementos, eletrodutos, condutores, quadros, circuitos, pranchas. Também os comandos com desfazer e refazer | Só Python e Shapely |
| `calculo` | Circuitos, proteções, demanda, fiação, ocupação, rotas, ramal, aterramento | `modelo` |
| `arquivos` | Arquivo de projeto, DXF, PDF, imagem, IFC, CSV, XLSX | `modelo`, `calculo` |
| `desenho` | Gera a representação 2D (símbolos, notação, pranchas) como primitivas, usada na tela, no PDF e no DXF | `modelo` |
| `interface` | Janelas, painéis e vistas em Qt | Todas as anteriores |

`modelo` e `calculo` não usam Qt. Assim podem ser testados sozinhos.

**Do plugin:** `circuitos.py`, `aterramento.py`, `entrada.py` e as regras de `conduites.py` são adaptados, com testes. O catálogo e os símbolos são reaproveitados como dados. As telas são refeitas, porque as do plugin dependem do IngeTrazo.

**Arquivo de projeto (`.ebim`):** um ZIP com o JSON do projeto, com número de versão, e os fundos embutidos. A gravação é feita num arquivo temporário e depois substitui o anterior, que fica como `.bak`. Há salvamento automático de recuperação. Um arquivo de versão mais nova é recusado com aviso.

**Unidades:** metros, com Z para cima.

## 4. Interface

```
┌ Arquivo ▾ │ salvar  desfazer  refazer ───────────────────────────────────┐
│ Início │ Arquitetura │ Elétrica │ Circuitos │ Anotar │ Vista │ Saída    │
│ [botões do grupo da aba ativa]                                          │
├───────────────┬──────────────────────────────────────────┬──────────────┤
│ Navegador     │  Térreo ×  │  Vista 3D ×  │  Prancha 01 × │ Paletas de  │
│  Pavimentos   │                                          │ ferramentas  │
│  Vistas       │              área de desenho             │  Tomadas     │
│  Quadros      │                                          │  Comandos    │
│  Tabelas      │                                          │  Iluminação  │
│  Pranchas     │                                          │  ...         │
├───────────────┤                                          │              │
│ Propriedades  │ escala │ nível de detalhe │ camadas      │              │
│  [tipo ▾]     ├──────────────────────────────────────────┤              │
│  parâmetros   │ Comando: _                               │              │
├───────────────┴──────────────────────────────────────────┴──────────────┤
│ coordenadas │ SNAP │ ORTO │ GRADE │ pavimento ativo │ mensagens         │
└─────────────────────────────────────────────────────────────────────────┘
```

- Painéis podem ser movidos e ocultados, e a disposição é lembrada.
- Abas, itens do navegador e paletas só mostram o que já funciona na fase entregue.
- A linha de comando aceita nomes e atalhos em português, coordenadas absolutas (`2,5;3`), relativas (`@1;0`) e polares (`@3<90`). O separador entre X e Y é `;`, e vírgula ou ponto servem como decimal.
- Ícones desenhados em código, próprios.

## 5. Fases

O tamanho relativo é uma estimativa minha, não uma medida, e não é um prazo. Cada fase termina com instalador gerado, instalado e testado. Eu paro ao fim de cada uma para você conferir.

| Fase | Tamanho estimado | Ao fim dela dá para | Ainda não dá para |
|---|---|---|---|
| 1. Base | cerca de 35% | Montar a base de arquitetura, lançar os pontos nas alturas certas, editar, salvar e reabrir | Calcular ou emitir documentos |
| 2. Engenharia | cerca de 40% (a de maior risco) | Dimensionar circuitos e quadros, lançar eletrodutos e fiação e conferir os resultados na tela | Emitir pranchas ou exportar |
| 3. Documentação | cerca de 25% | Emitir e exportar o projeto. Só aqui a versão 1 fica completa | O que a matriz marca como Depois ou Fora |

Os resultados das fases 1 e 2 não servem para obra: não há documentos completos.

### Fase 1: base

- Interface da seção 4.
- Planta 2D com zoom, seleção, mover, copiar, girar, apagar, snaps (ponta, meio, interseção, perpendicular, grade) e ortogonal.
- **Altura de instalação** em cada ponto: padrão por tipo, editável nas propriedades, inclusive em vários de uma vez.
- Paredes, portas, janelas e pavimentos. As pontas das paredes podem ser arrastadas com snap. Ambientes calculados a partir das paredes, com nome e uso (seco, cozinha ou serviço, banheiro, externo).
- Elementos de parede ficam encostados e voltados para fora dela, também depois de girar a parede ou mover o ponto.
- **Gerenciador de camadas:** criar, renomear, cor, mostrar, ocultar, travar e definir a camada ativa.
- **Fundo em DXF ou imagem**, com calibração por dois pontos e travamento. **PDF:** na versão 1, converta a página em imagem antes de importar. A importação direta é a atualização A5.
- **Catálogo do plugin completo** (pontos, comandos, quadros, caixas, dados, solar, entrada e aterramento), lido de um **arquivo editável** para nomes, parâmetros e valores padrão. Um arquivo com erro é recusado com a indicação do problema. Criar um desenho 3D novo continua exigindo programação.
- **Dados e solar como no plugin:** tomada de dados, patch panel, rack, access point, câmera, caixa de telecomunicações, arranjo fotovoltaico, inversores, baterias, controlador, string box e medidor.
- Salvar, abrir, desfazer e refazer (cobrindo todo o projeto), salvamento automático e recuperação.
- Criar um projeto a partir de um modelo.
- Instalador.

### Fase 2: engenharia

- **Sistema de tensão do projeto** (127/220 V ou 220/380 V), usado em todos os cálculos, inclusive no ramal, e mostrado nos relatórios. Nenhuma tensão fixa no código. Outros sistemas, como o de três fios a 180°, ficam fora.
- Circuitos automáticos e manuais, pelos critérios da seção 6, com balanceamento, DR e DPS.
- Fatores de demanda e hierarquia de quadros (seção 7).
- **Gerenciador de dados:** tabela de elementos e circuitos, com filtro e edição em lote.
- Quadro de cargas na tela.
- Eletrodutos automáticos (regras do plugin: caixa a caixa, curvas de até 45°, caixas em trechos longos), inclusive os de dados, edição trecho a trecho e traçados manuais (cabos, descidas e anel).
- **Fiação:** cada interruptor é ligado aos pontos que comanda. O programa calcula, em cada eletroduto, os condutores por circuito e função: fase, neutro, terra e retornos, em comando simples, paralelo e intermediário. A planta mostra a notação com legenda, e a ocupação usa esses condutores. A contagem pode ser corrigida à mão, e o trecho corrigido fica marcado. Onde o comando estiver incompleto, há aviso em vez de suposição.
- Teste de continuidade até o quadro, simulação, ramal de entrada, aterramento e SPDA (pré-dimensionamento), e soma da potência fotovoltaica instalada.
- **Condutor de proteção (PE) em toda a extensão** de todos os circuitos de energia (C13).
- **Verificação e dimensionamento do DR** (C8 e C9).
- **Painel de avisos e falhas** e **relação de cabos** (seção 7A).
- **Tabelas de demanda editáveis** com origem e edição (seção 7).
- Vista 3D para girar, aproximar, filtrar e selecionar. Não edita geometria. Se o OpenGL falhar, o resto do programa continua funcionando.

### Fase 3: documentação

- Pranchas A4 a A0 com janelas em escala, carimbo editável, tabela de revisões, norte e escala gráfica.
- Textos, cotas lineares e etiquetas automáticas (circuito, ponto e comando), com posição ajustável.
- Quadro de cargas, unifilar vetorial, desenho do quadro, legenda e notas.
- Lista de materiais, com condutores calculados pela fiação.
- Relação completa de cabos e lista de todos os avisos e falhas (seção 7A), em PDF, CSV e XLSX; os avisos também entram no memorial.
- Memorial descritivo e de cálculo básico, em PDF, com os critérios usados e os avisos.
- Exportação: PDF vetorial, DXF, CSV, XLSX e IFC4.

### Edição que fica para depois

Alinhar, aparar e estender, além dos itens da seção 13. Na versão 1, paredes se ajustam arrastando as pontas, e eletrodutos pela edição trecho a trecho. Se fizerem falta na conferência da fase 1, reavaliamos.

### Onde está cada item "V1" da matriz

| Fase | Itens da matriz |
|---|---|
| 1 | Biblioteca e catálogo editável; DXF e imagem como fundo (PDF convertido antes); paredes e ambientes; pavimentos; camadas e snaps; desfazer; salvamento automático; modelos de projeto; elementos solares e de cabeamento de dados; faixa de opções, navegador, propriedades, paletas, linha de comando e barras |
| 2 | Circuitos e cargas; bitola; balanceamento; DR, DPS e geral; demanda; hierarquia; quadro de cargas na tela; eletrodutos; fiação, comandos e retornos; ocupação; continuidade; simulação; ramal; SPDA; vista 3D; gerenciador de dados |
| 3 | Pranchas e revisões; textos, cotas e etiquetas; quadro de cargas em prancha, CSV e XLSX; unifilar; desenho do quadro; legenda e notas; materiais; memorial; PDF, DXF e IFC4 |

## 6. Critérios de cálculo e aceitação

"Plugin" quer dizer que é a regra que o plugin aplica hoje. **Nenhum item foi conferido no texto da NBR 5410.** Os números de itens da norma abaixo vêm da minha memória, salvo os citados no código do plugin, e todos precisam ser conferidos na edição em vigor.

| # | Critério | Regra da versão 1 | Origem |
|---|---|---|---|
| C1 | Sobrecarga | Ib ≤ In ≤ Iz corrigida, com Iz corrigida = Iz de tabela × fator de temperatura × fator de agrupamento. In só da série 10, 16, 20, 25, 32, 40, 50, 63, 70, 80, 90, 100 e 125 A. A condição I2 ≤ 1,45·Iz é considerada atendida por disjuntor com I2 = 1,45·In; outro tipo de proteção fica fora | Plugin; NBR 5410, 5.3.4 (memória) |
| C2 | Ampacidade e correções | Cobre; métodos B1 e C; PVC ou EPR/XLPE; 2 ou 3 condutores carregados. Padrão: 30 °C, B1, PVC, 2 circuitos agrupados. Três condutores no circuito 3F; harmônicas que carreguem o neutro não são consideradas, e o relatório diz isso | Tabelas do plugin, marcadas "referência" |
| C3 | Queda de tensão, circuito terminal | Máximo de 4%, ajustável para menos. Cálculo com resistência na temperatura de serviço e reatância de 0,09 Ω/km, fator de potência padrão 0,95 | Plugin; NBR 5410, 6.2.7 (memória) |
| C4 | Queda de tensão acumulada (**novo**) | Soma dos alimentadores com o terminal. Limite padrão de 5% a partir do ponto de entrega, ajustável; com transformador próprio o limite é outro e deve ser informado. O alimentador é aumentado até o pior circuito abaixo dele caber no limite. Cálculo do alimentador, a favor da segurança: corrente da fase mais carregada, ida e volta, sobre a tensão fase-neutro, com 3 condutores carregados na capacidade de corrente quando houver 2 ou 3 fases com neutro | NBR 5410, 6.2.7 (memória); método é escolha minha |
| C5 | Seção mínima | Iluminação 1,5 mm²; tomadas e força 2,5 mm². Alimentadores seguem C1 a C4 | Plugin; NBR 5410, 6.2.6 (memória) |
| C6 | Neutro | Igual à fase. A versão 1 não reduz o neutro. Circuito F-F não tem neutro | Plugin; NBR 5410, 6.2.6.2 (memória) |
| C7 | Condutor de proteção | Fase até 16 mm²: PE igual à fase. De 16 a 35 mm²: 16 mm². Acima: metade da fase. Se a metade não for seção comercial, usar a imediatamente acima (**novo**) | Plugin, que cita a tabela 58 |
| C8 | DR: onde se aplica | O programa verifica cada circuito pelo uso do ambiente e pelo tipo. Obrigatório em cozinha ou serviço, banheiro, área externa ou garagem e piscina. Recomendado nas demais tomadas e cargas específicas. Opcional na iluminação em local seco. Circuito com ponto em ambiente que exige DR herda a exigência, mesmo que o circuito tenha sido marcado como "seco", e a divergência gera aviso. No esquema TT, aviso para cada circuito sem proteção diferencial. Piscinas têm exigências próprias que o programa não verifica. Desligar um DR obrigatório deixa o circuito inválido (hoje o plugin permite desligar sem avisar) | Plugin, que cita 5.1.3.2; decisão do usuário. A herança pelo ambiente é regra nova |
| C9 | DR: dimensionamento | Para cada DR: **corrente nominal** (25, 40, 63, 80 ou 100 A), **sensibilidade** (30 mA onde C8 se aplica) e **polos** (2P em F-N e F-F; 4P em 3F). DR de um só circuito: In maior ou igual ao disjuntor do circuito. DR compartilhado ou geral: In maior ou igual ao **menor** entre o disjuntor que o protege a montante e a soma, **por fase** (a da fase mais carregada), dos disjuntores a jusante. Grupo com circuitos em fases diferentes usa DR de 4P; sem proteção a montante identificada, vale a soma (**novo**: o plugin compara com a soma das correntes de projeto, o que pode deixar o DR sujeito a sobrecarga). DR compartilhado exige neutros separados por grupo, e a fiação confere. Sem valor na série: INVÁLIDO. **Não são verificados:** o tipo (AC, A ou F), o tempo de atuação, o ensaio, o curto-circuito e, no TT, a relação com a resistência de aterramento; os documentos dizem isso. A coordenação deve ser confirmada no catálogo do fabricante | Plugin e decisão do usuário; norma não conferida |
| C10 | Sem solução | Circuito, disjuntor geral ou DR sem solução fica **INVÁLIDO**, sem valor substituto e com um aviso. Se só a queda de tensão falha, o disjuntor aparece marcado como inválido. A marca vai para todos os documentos | Correções feitas no plugin |
| C11 | Geral menor que um ramo (**novo**) | Aviso quando o disjuntor geral é menor que o maior disjuntor de um circuito ou alimentador do quadro. Não é verificação de seletividade | Esta proposta |
| C12 | Disjuntor geral e IDR | Disjuntor: menor valor da série maior ou igual à corrente de demanda da fase mais carregada. IDR geral: C9 | Plugin |
| C13 | **PE em toda a extensão** | Todo circuito de energia e todo alimentador leva PE do quadro até cada ponto, **inclusive às caixas de interruptor**, sem opção de omitir. Um PE por circuito em cada eletroduto, na seção de C7. Trecho sem PE, mesmo depois de correção manual, deixa o circuito inválido. Compartilhar um PE entre circuitos no mesmo eletroduto fica para depois | Decisão do usuário: "aterrar em toda a extensão \"geral\"". Um PE por circuito é escolha minha |

**Aceitação:** um circuito só é "válido" se atender C1, C3, C5, **C8, C9** e **C13**. Um quadro só é válido se todos os seus circuitos, o disjuntor geral, o IDR geral (quando houver), o alimentador, o PE e a queda acumulada (C4) forem válidos. "Válido" significa que atende esses critérios, não que o projeto atende a norma inteira.

### Capacidade de interrupção: não é verificada

**O programa não calcula a corrente de curto-circuito e, por isso, não verifica o poder de interrupção dos disjuntores**, nem de outros dispositivos. Também não verifica o cabo contra curto-circuito, a seletividade nem a atuação por curto no fim da linha. A norma exige que o poder de interrupção seja compatível com a corrente de curto no ponto (NBR 5410, 5.3.5, de memória).

Este aviso é obrigatório, sem opção de ocultar, **nas proteções (tela e relatório), no unifilar e no memorial**, e também no desenho do quadro e na lista de materiais:

> Capacidade de interrupção NÃO VERIFICADA. O curto-circuito não foi calculado. O responsável técnico deve obter a corrente de curto-circuito presumida e especificar dispositivos com poder de interrupção compatível.

Os testes conferem se o aviso aparece em cada um desses documentos.

### Tabelas

Ampacidade, fatores de correção, demanda, ramal e SPDA ficam em arquivos de dados, cada um com origem, edição e a marca "conferida" ou "referência". Os valores iniciais são os do plugin, **todos como "referência"**. Telas e documentos avisam quando um resultado usa tabela de referência. Cada projeto grava a versão das tabelas usadas, e trocar de tabela mostra o aviso de recálculo.

## 7. Demanda, hierarquia e soma por fase

### O fator por tipo substitui o 0,7

- O plugin aplica um fator único, **0,7**, sobre a corrente instalada da fase mais carregada. No programa novo **esse 0,7 deixa de existir**: não há fator global, nem escondido.
- Cada circuito terminal tem um tipo (iluminação, tomadas de uso geral, cargas específicas), e cada tipo tem um fator na tabela de demanda.
- Corrente de demanda de uma fase = soma, nos circuitos daquela fase, de corrente instalada × fator do tipo. **Cada circuito recebe um único fator, uma única vez.**
- **O circuito terminal é dimensionado pela carga instalada**, sem fator de demanda.
- **Os fatores são editáveis.** Cada tabela de demanda registra **nome da norma, edição, órgão ou concessionária e quem a preencheu**. Cada valor aparece como **conferido com a fonte** (dentro ou fora do que ela permite) ou **não verificável**. Só há validação quando existir uma fonte conferida carregada. **Hoje não há nenhuma:** tudo sai como "não verificável", com aviso nos relatórios. O único limite fixo é o da própria definição (maior que 0 e no máximo 1). O programa não inventa faixas "de norma". Pelo que me lembro, a NBR 5410 não traz uma tabela geral de fatores de demanda, que costumam vir das normas das concessionárias. **Não conferi isso.**
- **Falta saber qual norma aplicar.** Muitas tabelas de concessionária variam por faixa de potência. Se a sua for assim, um fator único por tipo não a representa, e a atualização A8 precisa entrar junto com a engenharia.
- **Padrão de projeto novo: 1,00 em todos os tipos**, marcado "não definido", com aviso nos relatórios até você preencher. Não inventei fatores e não copiei o 0,7. Efeito: antes de preencher, o geral fica maior que no plugin.

### Hierarquia de quadros

- Para cada quadro, a demanda é calculada sobre **todos os circuitos terminais abaixo dele**, a partir da carga instalada de cada um. Um quadro de cima **nunca aplica fator sobre a demanda já calculada** de um quadro de baixo.
- Na versão 1 há um fator por tipo. Fatores por faixas de potência são a atualização A8; quando entrarem, a faixa será escolhida pela soma instalada do tipo em todos os circuitos abaixo do quadro.
- Não há fator de diversidade entre quadros, nem reserva automática.
- O alimentador e o disjuntor que o protege são dimensionados pela fase mais carregada do quadro alimentado.
- Ciclos na hierarquia são recusados.
- **Teste obrigatório:** com fatores fixos por tipo, mover circuitos para um subquadro não pode mudar a corrente do quadro geral.

### A soma por fase é aritmética

As correntes de cada fase são somadas em módulo, **sem considerar a defasagem**. Um circuito F-N soma sua corrente numa fase. Um F-F ou 3F soma a corrente inteira em cada fase que ocupa. O resultado é igual ou maior que a soma fasorial. Exemplo: três cargas F-F iguais, em AB, BC e CA, dão pela soma aritmética 2·I por fase, quando o valor real é √3·I, ou seja, cerca de 15% a mais. O relatório informa o método. Isso pode levar a um disjuntor ou alimentador um degrau acima. A corrente de neutro da simulação é uma estimativa à parte, feita só com os circuitos F-N, e não é usada no dimensionamento.

## 7A. Avisos, falhas e relação de cabos

### Avisos e falhas

Um painel lista **todos** os avisos do projeto, com gravidade, local e o item afetado (um clique leva até ele). Não há opção de ocultar um aviso; o filtro da tela não altera os documentos, que listam todos.

- **Cálculo:** circuito, disjuntor ou DR inválido; queda no terminal e acumulada; DR ausente, desligado ou subdimensionado; geral menor que um ramo; circuito sem proteção diferencial no TT; trecho sem PE; ocupação de eletroduto acima do limite; fator de demanda não definido ou não verificável; tabela de referência; capacidade de interrupção não verificada.
- **Lançamento:** ponto sem circuito ou sem caminho até o quadro; ponta de eletroduto fora de caixa; interruptor sem ponto comandado; comando incompleto; fiação corrigida à mão; trecho longo sem caixa de passagem; comprimento estimado.
- **Equilíbrio entre fases:** para cada quadro, a corrente de cada fase e o desequilíbrio, (maior corrente − média) ÷ média, **sempre mostrados**. Há aviso quando passa do limite do projeto, ajustável, com padrão de 10%. **Esse limite é um critério de projeto que eu propus, não é valor de norma.**

**O que isto não é:** o "desequilíbrio" calculado é de **corrente (carga instalada ou de demanda) entre fases**, pela soma aritmética. A **queda de tensão** é calculada por circuito e alimentador. O programa **não mede nem calcula o desequilíbrio de tensão da rede**, que depende da fonte, das impedâncias e de medição, e não simula falhas elétricas: "falhas" aqui são não conformidades de cálculo e de lançamento. Curto-circuito continua fora, com o aviso da seção 6.

### Relação de cabos

Todos os cabos aplicados no projeto: terminais, alimentadores, ramal de entrada, dados, solar, descidas e anéis de aterramento.

| Informação | Conteúdo |
|---|---|
| Identificação | Quadro, circuito, trecho (de qual caixa a qual caixa) e eletroduto |
| Condutor | Função: fase A, B ou C; neutro; PE; retorno (numerado); par de paralelos; ou o tipo de cabo de dados, solar ou aterramento |
| Dimensão | Seção em mm² (e o diâmetro externo usado na ocupação, marcado como referência) |
| Tipo | Material, isolação, classe de tensão e flexibilidade, definidos no projeto e alteráveis por circuito; cor da identificação |
| Extensão | Comprimento do trecho pelo traçado do eletroduto, com subidas e descidas |
| Totais | Por trecho, por circuito, por quadro e do projeto, agrupados por tipo, seção e função |

- O comprimento **líquido** (do traçado) e a **sobra** para compra aparecem separados. A sobra é um percentual editável; o plugin usa 15% para cabos.
- Onde não houver eletroduto lançado, o comprimento sai marcado **estimado** e fica fora do total medido, num total à parte.
- Cabos desenhados à mão contam pelo próprio traçado.
- Na tela entra com a engenharia; em PDF, CSV e XLSX, com a documentação.

## 8. Testes e distribuição

- `calculo` e `modelo`: testes escritos antes do código, com valores calculados à mão. Para o que vem do plugin, os resultados são comparados, e cada diferença intencional é registrada.
- Arquivos: salvar e reabrir sem perda; DXF reaberto pelo ezdxf; IFC reaberto e validado pelo IfcOpenShell e importado no IngeTrazo como conferência visual.
- Interface: testes com o QtTest, que vem no PySide6, e conferência por capturas de tela.
- **Código de saída:** a suíte só é considerada aprovada se todos os testes passarem **e o processo terminar com 0**. Os testes de interface destroem as janelas antes do encerramento do Qt (seção 11).
- Programa empacotado: autoteste executado depois da instalação, com a mesma exigência.
- Instalador: instalar, abrir, salvar, reinstalar por cima e desinstalar. A desinstalação não apaga projetos.
- PyInstaller em modo pasta, que permite trocar as bibliotecas do Qt (LGPL), e instalador NSIS. Componentes do Qt que não forem usados, como o WebEngine, ficam fora do pacote.
- Instalação por usuário, sem senha de administrador, com atalhos, desinstalador e abertura de arquivos `.ebim`.
- Vão junto a GPL, as licenças das bibliotecas e o código-fonte do EletricaBIM. A forma de entregar o código-fonte do Qt e das demais bibliotecas precisa ser resolvida antes de distribuir a terceiros.
- Sem assinatura digital: o Windows poderá mostrar o aviso do SmartScreen.
- Não são usados scripts `.ps1`, e a configuração de execução do PowerShell não é alterada.

## 9. Projeto de exemplo

Casa térrea de 8,00 × 10,00 m (medida pelas faces externas), com paredes de 0,15 m: sala, 2 dormitórios, cozinha, banheiro e área de serviço. Porta de entrada de 0,90 m. Rede 127/220 V, bifásica, esquema TN-S. Um quadro, QD-1. Fundo: a planta em DXF e em imagem, que eu preparo para o teste. As alturas são: piso a 0,00; interruptores a 1,10 m; tomadas baixas a 0,30 m, médias a 1,10 m e altas a 2,00 m; quadro a 1,50 m ao centro; teto a 2,80 m.

### Valores de referência propostos (para você validar)

Premissas: 30 °C, B1, PVC, 2 circuitos agrupados, fator de potência 0,95, queda máxima de 4%. Os comprimentos são fixados à mão, para o resultado não depender do desenho. Os valores saíram das funções do plugin já corrigido; conferi à mão as correntes por fase e a queda do C2. Como vêm das tabelas de referência, **não são um gabarito independente**. Confira com a norma ou com o seu cálculo.

| Circ. | Uso e local | Lig. e fase | VA | m | Ib (A) | In (A) | Fase (mm²) | PE (mm²) | Iz corr. (A) | ΔV (%) | DR |
|---|---|---|---|---|---|---|---|---|---|---|---|
| C1 | Iluminação, seco | F-N 127, A | 600 | 15 | 4,72 | 10 | 1,5 | 1,5 | 14,0 | 1,54 | opcional |
| C2 | Tomadas, sala e quartos | F-N 127, B | 1500 | 18 | 11,81 | 16 | 2,5 | 2,5 | 19,2 | 2,83 | recomendado |
| C3 | Tomadas, cozinha e serviço | F-N 127, A | 1900 | 12 | 14,96 | 16 | 2,5 | 2,5 | 19,2 | 2,39 | obrigatório |
| C4 | Tomadas, banheiro | F-N 127, B | 600 | 10 | 4,72 | 10 | 2,5 | 2,5 | 19,2 | 0,63 | obrigatório |
| C5 | Chuveiro, banheiro | F-F 220, AB | 5500 | 12 | 25,00 | 25 | 4 | 4 | 25,6 | 1,44 | obrigatório |
| C6 | Ar-condicionado, quarto | F-F 220, AB | 1500 | 15 | 6,82 | 10 | 2,5 | 2,5 | 19,2 | 0,79 | recomendado |

Carga instalada: 11.600 VA. As fases são fixas neste teste; o balanceamento automático é testado à parte.

| Caso | Fase A (A) | Fase B (A) | Disjuntor geral (A) |
|---|---|---|---|
| Fatores 1,00 | 51,50 | 48,35 | 63 |
| Fatores de **teste**: iluminação e tomadas 0,80; cargas específicas 1,00 | 47,57 | 45,05 | 50 |
| Os mesmos de teste, com C3 e C4 num subquadro QD-2, alimentador de **25 m** | iguais no quadro geral: 47,57 | 45,05 | 50 |

Os fatores 0,80 servem só para testar a conta. **Não são valores de norma.**

**Alimentador do QD-2** (F-F-N, 25 m, B1, PVC, 3 condutores carregados, 2 agrupados; fatores de teste): fase A 11,97 A e fase B 3,78 A; disjuntor 16 A. Com 2,5 mm² a capacidade atende (16,8 A), a queda do alimentador é 3,98% e a acumulada com o C3 chega a **6,37%**, acima de 5%. O esperado é **4 mm²**: Iz 22,4 A, queda 2,48% e acumulada **4,87%**.

**DR do exemplo:** C3, C4 e C5, cada um com DR próprio de 25 A, 30 mA, 2 polos.

**Desequilíbrio com fatores 1,00:** 3,15% (51,50 e 48,35 A); o valor aparece sem aviso, com o limite de 10%.

### Fiação de referência (para você validar)

| Caso | Do quadro ou caixa até a luz | Da luz até o interruptor |
|---|---|---|
| Uma lâmpada, interruptor simples | fase, neutro, PE | fase, 1 retorno e **PE** |
| Uma lâmpada, dois paralelos, cada um com descida própria da mesma caixa de luz | fase, neutro, PE | 1º paralelo: fase, 2 retornos e **PE**; 2º paralelo: 2 retornos entre os paralelos (passando pela caixa), 1 retorno até a lâmpada e **PE** |

**Decidido:** o PE vai a todas as caixas, inclusive às de interruptor (C13). O neutro não vai à caixa do interruptor, salvo quando o dispositivo precisar dele (por exemplo, sensor ou conjunto com tomada). Onde a sua prática for outra, o neutro e os retornos do trecho podem ser corrigidos à mão; o PE não pode ser retirado. A regra vale para circuitos de energia. **Entendi "geral" assim.** Cabos de dados e solar e o SPDA não ganham PE no eletroduto por esta regra; se você quis incluir também a equipotencialização deles ou das partes metálicas, diga.

### O que você confere em cada fase

**Fase 1**
1. Instalar, abrir e desinstalar sem perder o arquivo salvo.
2. Importar o DXF e a imagem e calibrar pela porta. Desenhando uma parede sobre o DXF, o comprimento deve dar 8,00 ou 10,00 m, com erro de até 1 cm. Na imagem, anote o erro obtido; ele depende dos pontos clicados.
3. Desenhar uma parede, uma porta e uma janela e ver o ambiente com o uso certo.
4. Lançar um interruptor e uma tomada e conferir as alturas e o lado da parede.
5. Criar um segundo pavimento, mover e copiar elementos, desfazer e refazer.
6. Ocultar e travar uma camada.
7. Fechar pelo Gerenciador de Tarefas e recuperar o trabalho.

**Fase 2**
1. Cadastrar os seis circuitos e comparar com a tabela.
2. Conferir os três casos de disjuntor geral.
3. Colocar 40.000 VA em 220 V num circuito F-N de teste e ver "INVÁLIDO".
4. Desligar o DR do C5 e ver o aviso e a marca de inválido.
5. Conferir a fiação dos dois casos em desenho.
6. Conferir o aviso de capacidade de interrupção nas proteções.
7. Alterar vários pontos pelo gerenciador de dados e desfazer.
8. **Queda acumulada (C4):** montar o QD-2 com 25 m e ver o programa escolher 4 mm². Forçar 2,5 mm² e ver o quadro inválido, com 6,37%.
9. **Geral menor que um ramo (C11):** pôr fator de teste 0,30 em todos os tipos. O geral calculado fica em 16 A, e deve aparecer o aviso, porque o C5 usa 25 A.
10. **Esquema TT:** mudar o esquema e ver o aviso para C1, C2 e C6, que estão sem DR. Ligar o DR em cada um e ver o aviso sumir.
11. **DR:** conferir corrente, sensibilidade e polos dos três DR. Agrupar C3 (fase A) e C4 (fase B) num DR compartilhado: o esperado é 4P, 30 mA, e In de 25 A (soma por fase: 16 e 10 A). Marcar o ambiente de um circuito "seco" como banheiro e ver a exigência aparecer.
12. **PE:** abrir a fiação de todos os eletrodutos, inclusive os de interruptor, e ver o PE em todos. Tentar retirá-lo à mão.
13. **Cabos:** somar à mão os trechos de um circuito e comparar com a relação (seção, tipo, função e comprimento).
14. **Avisos:** conferir o painel de avisos, o desequilíbrio de cada quadro e se um clique leva ao item.
15. **Demanda:** editar um fator, informar a origem da tabela e ver "não verificável" nos relatórios.

**Fase 3**
1. Imprimir em PDF uma planta 1:50 em tamanho real e medir uma parede com a régua.
2. Ler o unifilar, o quadro de cargas e o desenho do quadro contra a tabela.
3. Conferir o aviso de capacidade de interrupção no unifilar, no desenho do quadro, no memorial e na lista. Exportar a relação de cabos e a lista de avisos e comparar com a tela.
4. Contar à mão os pontos e caixas de um cômodo e comparar com a lista de materiais.
5. Abrir o DXF num programa de CAD e o IFC no IngeTrazo.
6. Gerar documentos com um circuito inválido e confirmar que ele aparece marcado.

**Os valores de referência só valem depois que você validar.** Se discordar de algum, corrigimos antes de programar a fase que o usa. A validação das tabelas e da fiação pode ficar para o início da fase 2.

## 10. Riscos

- **Tamanho:** a versão 1 é um trabalho de várias sessões. A engenharia cresceu com o painel de avisos, a relação de cabos, a verificação do DR, o PE em toda a extensão e, depois, o lançamento manual de condutores (A14). Os percentuais da seção 5 são anteriores a isso e à seção 14 e não valem mais como estimativa.
- **Fiação** e **eletrodutos automáticos** têm muitos casos especiais. Os testes começam por casos pequenos desenhados à mão.
- **Desempenho** com DXF grande no Qt: o limite inicial é o do plugin, 400 mil segmentos, a medir.
- **Normas:** os critérios e as tabelas ainda não foram conferidos, e a NBR 5410 está em revisão.

## 11. Situação dos testes do plugin

Os 25 testes passam, mas o processo pode terminar com erro **depois** deles, durante o encerramento: violação de acesso, sem nenhum quadro Python na pilha. O código varia (0xC0000409 na outra sessão; 0xC0000005 aqui no PowerShell; falha de segmentação no Git Bash) e algumas execuções terminam com 0.

- **Causa:** os testes criam o painel de circuitos sem janela-mãe, e ele é destruído em momento incerto, com o Qt já se encerrando. O mecanismo interno do PySide6 não foi investigado.
- **Evidência:** fora do pytest, selecionar uma linha, salvar e soltar o painel falhou 14 em 30 execuções. Destruí-lo antes do fim: 0 em 30. Com janela-mãe, como no IngeTrazo, destruída antes de sair: 0 em 30. O plugin original falha do mesmo modo (6 em 20), então as correções não criaram o problema. O `pytest-qt` não é a causa.
- **Solução testada numa cópia:** destruir as janelas ao fim de cada teste. Resultado: 30 execuções, todas com 25 aprovados e código 0.
- **Estado:** aplicada em `tests-plugin/conftest.py` depois da aprovação. 30 execuções seguidas, com 25 aprovados e código 0.
- **Limite:** isso não prova o comportamento ao fechar o IngeTrazo. Não há sinal de que afete o uso, mas não foi testado dentro dele.

## 12. O que fica a meu critério

Nomes internos, desenho dos ícones e símbolos, formato do JSON, técnica de desenho da vista 3D, textos de ajuda e atalhos.

**Decisões minhas incluídas na aprovação (mudanças entram como atualização):** não abrir `.igz`; X e Y separados por `;`; instalação por usuário; parada ao fim de cada fase; alinhar, aparar e estender para depois; fatores de demanda iniciais em 1,00; queda acumulada de 5%; DR obrigatório desligado torna o circuito inválido; PE no interruptor (substituída depois pela regra C13, seção 15); projeto de exemplo da seção 9.

## 13. Atualizações futuras

Itens que ficam fora da versão 1. Toda mudança pedida depois da aprovação entra aqui.

| Nº | Atualização |
|---|---|
| A1 | Espelhar |
| A2 | Copiar para outros pavimentos |
| A3 | Medir distância |
| A4 | Seleção por filtro |
| A5 | Importar PDF diretamente como fundo (o QtPdf, já aprovado, converteu uma página em teste) |
| A6 | Ajuda no programa, manual ilustrado em PDF e ajuda por assunto do comando |
| A7 | Campo para o projetista informar o poder de interrupção (kA) de cada quadro |
| A8 | Tipos de carga criados pelo usuário e fatores de demanda por faixas de potência |
| A9 | ~~Opção de levar o PE à caixa do interruptor~~ **Encerrada:** virou regra obrigatória da versão 1 (C13), sem opção |
| A18 | Ferramentas de código aberto como referência de arquitetura e elétrica, no lugar da Autodesk, mantendo o layout. Aprovada em 27/11/2026: `2026-11-27-referencias-abertas.md`. Muda a regra da A17 só para permitir **testar** componentes do constructcraft-components |
| A19 | Nova distribuição de eletrodutos: um circuito por eletroduto a partir do quadro, curvas Bézier, menos cruzamentos e ligação pela parede. Aprovada em 27/11/2026: `2026-11-27-eletrodutos-projeto.md` (versão 0.2.0a4). Depois dela vêm o teste e análise de circuitos e então a arquitetura |
| A20 | Caixas de teto extras quando a caixa passa do limite de eletrodutos (padrão 6, critério de projeto). Aprovada em 27/11/2026: `2026-11-27-caixas-lotadas-projeto.md` (versão 0.2.0a6) |
| A21 | Catálogo de pontos e peças com lista de materiais no programa. Aprovada em 27/11/2026: `2026-11-27-catalogo-pecas-projeto.md` (etapa 1 = 0.2.0a7; etapa 2 = 0.2.0a8). A arquitetura vem depois, em outro documento |
| A22 | Arquitetura em três etapas, desenho e edição primeiro. Aprovada em 27/11/2026: `2026-11-27-arquitetura-projeto.md` (etapa 1 = 0.2.0a8). Paletas e pontos novos do catálogo passam para depois das três etapas |
| A23 | Portas e janelas (arquitetura, etapa 2): modelos, colocação na medida, correção na planta e aviso de interruptor atrás da porta. Aprovada em 27/11/2026: `2026-11-27-portas-janelas-projeto.md` (0.2.0a9) |
| A24 | Paletas ricas em todas as abas e biblioteca por linhas de produtos com dados do usuário, com cartas de autorização aos fabricantes. Aprovada em 27/11/2026: `2026-11-27-biblioteca-projeto.md` (0.2.0a10 a 0.2.0a12), antes da etapa 3 da arquitetura. Substitui a etapa 2 da A21 |
| A25 | Desenhos, carimbo e pranchas com as diretrizes dos projetos IngeTrazo: editor de pranchas no programa, carimbo próprio e importável, PDF vetorial. Aprovada em 27/11/2026: `2026-11-27-pranchas-projeto.md` (etapas 0.2.0a11 a a13). Passa à frente da A24, cujas etapas 2 e 3 vão para a 0.2.0a14 e a 0.2.0a15 |
| A26 | Vistas independentes que vão para uma ou mais pranchas, isométrico, elevações das paredes internas, fachadas e cortes; comandos à vista no layout do programa. Aprovada em 27/11/2026: `2026-11-27-vistas-projeto.md` (0.2.0a12 a a14). Atende os cortes e elevações da A12 e A13. As etapas restantes da A25 e da A24 vão para a 0.2.0a15 em diante |
| A27 | O lançamento automático cria só eletrodutos, nenhum ponto ou caixa (substitui a A20); arquitetura ganha pilares, sapatas, vigas e lajes lançados à mão, só desenho; depois fachadas e cortes com a estrutura. Aprovada em 28/11/2026: `2026-11-28-caixas-estrutura-projeto.md` (0.2.0a15 a a18). Forro, telhado, escada, cópia entre pavimentos e as etapas restantes da A24 e da A25 vêm depois |
| A28 | Portas e janelas já lançadas: Espelhar ↔ e ↕ como se vê na planta (e o mesmo no restante da seleção), copiar esquadria e setas sempre à vista. Aprovada em 28/11/2026: `2026-11-28-portas-edicao-projeto.md` (0.2.0a16) |

O aviso de capacidade de interrupção não verificada, os critérios de cálculo e a regra de não aplicar demanda em dobro **continuam na versão 1**.

## 14. Modificações pedidas depois da fase 1

Pedido do usuário, repassado pela sessão que iniciou esta: "modificações desejadas: em arquitetura no comando parede usar a tecla f8 para ligar e desligar ortogonal. a geração das paredes em sequencia e em angulos diferentes de 0, 90, 180 e 270 esta falhando em fazer o acabamento deixando quinas vivas ou frestas, avaliar e aplicar solução. um botão para alterar os modos de vista, planta, perspectiva, ortogonal e as 4 elevações. criar um modo box para recortes em tempo real e poder gerar cortes para colocação nas pranchas. falta lançamento de eletrodutos e lançamento de fiação de forma manual e automatica com suporte para edição dos dois. espaço para criação e teste de circuitos de forma geral e individual. uma aba arquitetura com mais recursos didponiveis para desenho e edição. criar uma biblioteca de elementos mais extensa e com visualização de modelos mais realistas."

**Situação das versões:** a 0.1.1 está feita. **Ordem decidida por você: "Elétrica primeiro"** (ver a seção 16). O conteúdo das listas A16 e A17 continua sendo proposta.

| Nº | Item | Versão | Situação |
|---|---|---|---|
| A10 | F8 liga e desliga o ortogonal, inclusive no meio do comando Parede | 0.1.1 | Feito |
| A11 | Acabamento das paredes em qualquer ângulo, com espessuras diferentes e encontros em T; mesma geometria nas áreas | 0.1.1 | Feito na planta. No 3D, que ainda não existe, será usado e testado na versão que o criar |
| A12 | Botão de modos de vista: planta, perspectiva, ortogonal e 4 elevações (com a vista 3D que estava na fase 2) | 0.3.0 | A fazer |
| A13 | Caixa de corte com recorte em tempo real; linhas de corte na planta que geram vistas de corte salvas | 0.3.0 | A fazer. Colocar os cortes em prancha depende das pranchas (0.4.0) |
| A14 | Eletrodutos e fiação, lançamento **manual e automático**, com edição dos dois | 0.2.0 | Eletrodutos já estavam na fase 2. Novo: lançar condutores à mão, por trecho, e não só corrigir a contagem |
| A15 | Aba Circuitos: criar, editar e testar todos de uma vez ou um a um | 0.2.0 | Já estava na fase 2; o pedido confirma o teste geral e o individual |
| — | Pranchas, documentos e exportação (fase 3), com os cortes da A13 | 0.4.0 | Já aprovado |
| A16 | Aba Arquitetura ampliada (lista abaixo) | 0.5.0 | Proposta |
| A17 | Biblioteca ampliada e modelos 3D mais realistas (lista abaixo) | 0.5.0 | Proposta |

"Ortogonal", na A12, é a minha leitura de uma vista 3D em projeção paralela (sem perspectiva).

### Ordem

| Versão | Conteúdo |
|---|---|
| 0.2.0 | Parte elétrica: circuitos, quadros, DR, demanda, eletrodutos, fiação, avisos, cabos, ramal e aterramento (plano em `plano-0.2.0.md`) |
| 0.3.0 | Vista 3D, modos de vista, caixa de corte e cortes |
| 0.4.0 | Pranchas, documentos e exportação, com os cortes |
| 0.5.0 | Arquitetura ampliada e biblioteca |

### A16: o que entra na aba Arquitetura

- **Editar:** aparar, estender, alinhar, parede paralela (deslocamento), dividir parede, unir cantos, espelhar (A1), copiar entre pavimentos (A2), medir (A3) e filtrar (A4).
- **Desenhar:** retângulo de paredes, tipos de parede com nome, espessura e altura, e eixos de referência.
- **Esquadrias:** porta de uma folha com lado e sentido de abrir, porta de duas folhas, de correr e vão livre; janelas de correr, basculante e maxim-ar.
- **Elementos:** pilar, viga, laje ou piso por contorno, forro, telhado de duas e de quatro águas, escada reta e em L. São volumes de referência, sem cálculo estrutural.
- Cotas e textos continuam na 0.4.0, com as pranchas.
- **Não entra:** paredes curvas, paredes em várias camadas, editor de famílias, terreno, cálculo estrutural, RVT e RFA.

### A17: o que entra na biblioteca

- **Iluminação:** spot embutido, pendente, trilho, tubular LED, refletor, luminária de emergência e balizador.
- **Comandos e pontos:** conjunto de interruptor com tomada, sensor de presença, fotocélula, pulsador, campainha, ventilador de teto, chuveiro e ar-condicionado split.
- **Quadros:** disjuntores, DR e DPS visíveis dentro do quadro.
- **Referência de ambiente** (para escala e posição dos pontos): cama, sofá, mesa, cadeira, armário, pia, tanque, vaso, box, fogão, geladeira e lavadora.
- **"Mais realista"** quer dizer: modelos 3D próprios, gerados em código, com formas mais fiéis (espelhos, teclas, furos das tomadas), cores e sombreamento. Parte das formas vem do plugin.
- **Não entra:** fotorrealismo, texturas, renderização, catálogos de fabricantes e modelos de terceiros. Qualquer um deles exigiria conferir a licença e pedir autorização para baixar.

Não prevejo download novo: o 3D usa o OpenGL que já vem no PySide6, e o NumPy. Se surgir a necessidade, peço antes.

## 15. Decisões sobre os critérios de cálculo

Resposta do usuário às ressalvas da revisão 3, repassada pela sessão que iniciou esta: "resalvas parte 3 : 1-aterrar em toda a extensão \"geral\". 2-o DR deve ser validado sua aplicação verificada e dimensionada. 3- todos os avisos de supostos desequilibrios de tensã e falhas. informar dimensão, tipo e extensão de todos os cabos aplicados no projeto. 4- fatores de demanda editaveis dentro da norma aplicada."

| Nº | Decisão | Onde está | O que é interpretação minha |
|---|---|---|---|
| 1 | PE em toda a extensão | C13, seção 9, A9 encerrada | Vale para circuitos de energia e alimentadores; um PE por circuito |
| 2 | DR verificado e dimensionado, e validade dependente dele | C8, C9, aceitação | Herança pela exigência do ambiente; regra de In do DR compartilhado ou geral |
| 3 | Todos os avisos; relação de todos os cabos | Seção 7A | Desequilíbrio é de corrente entre fases, não de tensão da rede; limite de aviso de 10% |
| 4 | Fatores de demanda editáveis, dentro da norma aplicada | Seção 7 | Sem fonte conferida, o valor é "não verificável"; nenhum limite inventado |

Estas decisões entram na 0.2.0 (parte elétrica).

As perguntas que estavam aqui foram respondidas na seção 16.

## 16. Ordem e normas

Respostas do usuário, repassadas pela sessão que iniciou esta:

- Ordem da 0.2.0: **"Elétrica primeiro"**.
- Fatores de demanda: **"nbr 5410"** e **"use normas enel e light"**.

Como isso entra:

- A norma do projeto é a NBR 5410, com a edição registrada. Ela, sozinha, **não fornece valores** que o programa possa usar: o texto não foi consultado. Nenhum fator sai como "conforme NBR 5410".
- A área da Enel é o Rio de Janeiro (resposta: **"Enel Rio"**).
- Haverá tabelas separadas para **Enel Rio** e **Light**, escolhidas por projeto, para demanda e, onde a norma tratar, ramal e padrão de entrada. Elas começam **vazias** e só recebem valores de documento oficial lido, com item ou tabela.
- A vista 3D sai da 0.2.0 e vai para a 0.3.0.

A situação das fontes e o que falta de você estão em `normas-fontes.md`.
