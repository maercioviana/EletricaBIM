# EletricaBIM: distribuição de eletrodutos (A19)

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). Está no documento principal como atualização A19. O que está marcado **(minha decisão)** é escolha minha, que você pode mudar. O restante veio de você ou das regras que você confirmou.

## 1. Intenção

Pedido: "A distribuição dos eletrodutos deve iniciar a partir do quadro e não de uma caixa ou arandela estes são passagem e termino respectivamente, cada circuito deve sair independente do quadro podendo sim utilizar os pontos de luz como passagem. a distribuição dos eletrodutos deve visar o caminho mais curto porem deve evitar o cruzamento com outro eletroduto e estes eletrodutos em nenhum momento são retas e sim curvas do tipo bezier. a ligação de arandelas e tomadas podem seguir pelas paredes vindas de tomadas ou interruptoras."

Sobre dividir eletroduto: **"A, circuitos separados no caminho todo"**.

**Hoje** o lançamento automático junta todos os pontos de um quadro numa única rede (menor distância, sem separar circuitos), não considera cruzamentos e desenha segmentos retos.

### Objetivos

Um traçado que o projetista reconheça como o dele: um caminho por circuito saindo do quadro, curto, com poucos cruzamentos, em curvas, ajustável à mão, e com comprimentos coerentes na relação de cabos e na queda de tensão.

### Não são objetivos

- Teste e análise de circuitos (próxima frente) e arquitetura (a seguinte).
- Garantir o menor número possível de cruzamentos.
- Desviar de vigas, pilares, shafts ou tubulações.
- Mudar as regras de ligação de dados, solar e aterramento (ver 3.5).
- Ligação entre pavimentos (prumadas).
- Mudar critérios de cálculo. O fator de agrupamento continua sendo o parâmetro do projeto, preenchido por você, mesmo com um circuito por eletroduto.
- Evitar sobreposição de textos de fiação entre curvas vizinhas. **(minha decisão)**

### O que seria fracasso

Um eletroduto com dois circuitos; um trajeto que passe por uma arandela; um número de cabos ou de queda de tensão que não corresponda ao desenho; perder um trecho ajustado à mão; um ponto que fique sem ligação sem aviso.

## 2. Caminhos considerados

| Caminho | A favor | Contra |
|---|---|---|
| **A. Um circuito de cada vez, escolhendo entre várias curvas (escolhido: "opção A")** | Mesmo resultado a cada vez; uma curva simples por trecho; regras testáveis | Não garante o mínimo de cruzamentos; a ordem dos circuitos influi |
| B. Todos de uma vez, por tentativa e melhoria | Pode cruzar menos | Tende a ser lento e difícil de explicar |
| C. Busca em malha, depois suavizada | Contorna obstáculos | Várias curvas por trecho, difíceis de editar |

Se sobrarem cruzamentos fáceis de resolver à mão, a melhoria geral da B pode ser acrescentada depois.

## 3. Regras de ligação

### 3.1 Um circuito por eletroduto

- Cada eletroduto pertence a **um** circuito e leva só os condutores dele.
- Duas caixas podem ter vários eletrodutos entre si, um por circuito. No mesmo circuito, no máximo um.
- Os eletrodutos de um circuito formam uma árvore ligada ao quadro dele, sem anéis no lançamento automático.
- **De cada quadro sai exatamente um eletroduto por circuito**; ramificações acontecem nas caixas. **(minha decisão)**
- O interruptor e o retorno pertencem ao circuito das luzes que comanda. Se um mesmo comando tiver luzes de circuitos diferentes, o automático não o traça e avisa. **(minha decisão)**
- Um interruptor com **comandos de circuitos diferentes** (por exemplo, duas teclas) pertence a todos eles: recebe um eletroduto de cada circuito e pode alimentar pela parede pontos de qualquer um deles, sempre com um circuito por eletroduto. **(minha decisão)**

### 3.2 O que cada ponto pode fazer

| Elemento | No trajeto de um circuito |
|---|---|
| Quadro | Só começo. Nunca passagem entre circuitos ou no meio de um |
| Ponto de luz de teto | Ponto do circuito ou passagem, **inclusive de outro circuito** |
| Caixa de passagem de teto | Passagem, de qualquer circuito |
| Outros elementos de teto de energia | Só ponto do próprio circuito **(minha decisão)** |
| Tomada, interruptor e outros pontos de parede | Ponto do próprio circuito. Podem alimentar pela parede outro ponto **do mesmo circuito** |
| Arandela | Só fim: exatamente um eletroduto |
| Caixa de passagem de parede posta à mão | Passagem, só em trecho manual **(minha decisão)** |

Passar pela caixa de uma luz de outro circuito não junta os eletrodutos: cada um continua separado e apenas entra e sai da caixa.

### 3.3 Por onde passa

- **Do quadro:** o lançamento automático sai sempre pela laje, até uma caixa de teto **de qualquer cômodo**, a que der o melhor caminho. Assim os circuitos não são obrigados a passar todos pela caixa do cômodo do quadro. O cômodo do quadro continua ganhando uma caixa automática se não tiver nenhuma. **(minha decisão)**
- **Pela laje:** entre caixas de teto; e de uma caixa de teto a um ponto de parede **do mesmo cômodo**, com descida vertical.
- **Pela parede:** entre dois pontos do mesmo circuito, **na mesma parede e na mesma face**, quando um deles é tomada ou interruptor e o outro é tomada, interruptor ou arandela. **Não dobra cantos nesta versão. (minha decisão)**
- O trecho pela parede **não atravessa vão de porta**; nesse caso a ligação vai pela laje. Vale pela largura da porta em planta, qualquer que seja a altura do trecho **(minha decisão)**. Janelas: o trecho também não atravessa o vão quando a altura do trecho cai dentro dele **(minha decisão)**.
- A arandela também pode ser alimentada pela laje, de uma caixa de teto. A parede é uma opção, não uma obrigação.
- **Altura do trecho de parede** entre pontos de alturas diferentes: ele corre na altura de uma das pontas, com o restante na vertical junto à outra. São testadas as duas opções; usa-se a que não atravessa vão e, se as duas estiverem livres, a mais baixa. O resultado não depende da ordem dos cliques. **(minha decisão)**
- Cômodo com ponto de parede e sem caixa de teto ganha uma caixa de passagem de teto automática, como hoje. Ela serve a todos os circuitos.
- Sem ambientes fechados, vale a regra atual: os pontos fora de ambientes contam como um mesmo "cômodo externo".
- Trecho com mais de 15 m horizontais, medidos **na curva**, ganha uma caixa de passagem sobre ela. Cada circuito pode reaproveitar uma caixa já criada.

### 3.4 Muitos eletrodutos na mesma caixa

Com circuitos separados, algumas caixas de teto receberão muitas entradas. O programa **avisa** quando uma caixa tiver mais de 6 eletrodutos. O limite é ajustável nos parâmetros do projeto. **É um critério que eu propus, não é valor de norma.** O automático não cria caixas extras nem desvia por causa disso. **(minha decisão)**

### 3.5 Caixas de teto à mão e eletrodutos que não são de circuito

- A **caixa de passagem** ganha a propriedade "local": teto ou parede. Posta longe de parede, nasce como teto. Em projetos salvos, a caixa solta (sem parede) na altura do pé-direito é tratada como de teto. **(minha decisão)**
- **Alimentadores e entrada** (entre quadros, ou entre medidor ou padrão de entrada e quadro) continuam possíveis, só à mão. Não têm circuito terminal, não seguem as regras de 3.1 a 3.3 e não são marcados como erro, inclusive os antigos. **(minha decisão)**
- **Dados, solar e aterramento:** sem circuito e com as regras de ligação de hoje. Como você pediu que eletroduto nunca seja reta, os trechos novos deles também nascem em curva, sem cliques intermediários. **(minha decisão)**

## 4. Forma, caminho curto e cruzamentos

- Todo trecho em planta, na laje ou na parede, é **uma curva Bézier cúbica** entre as duas caixas. Nenhum é desenhado reto, mesmo sem obstáculo: há uma curvatura mínima visível. Descidas são verticais e aparecem como um ponto. Dois pontos no mesmo lugar em planta (um acima do outro) têm só o trecho vertical.
- O trecho pela parede é um arco raso que sai da parede para o lado do ponto, para poder ser visto. Ele alonga o trecho em planta no **máximo 2%**. **(minha decisão)**
- **A curva desenhada é a curva calculada**: não há uma geometria para a tela e outra para as contas. Para separar curvas vizinhas, escolhem-se curvas diferentes, com o comprimento que cada uma tem. **(minha decisão)**
- Dois eletrodutos entre as mesmas caixas, ou quase sobrepostos, são desenhados separados, de forma que se possa clicar em cada um.
- **Cruzamento:** duas curvas pela laje, no mesmo pavimento, que se cortam fora de uma caixa comum a elas. Vale também entre trechos do mesmo circuito. Trechos pela parede e descidas não contam. **(minha decisão)**
- **Como escolhe:** para cada trecho, testa curvas abertas e fechadas, para os dois lados. Cada opção recebe uma nota: comprimento mais uma penalidade por cruzamento, **equivalente a 3 m, ajustável (minha decisão)**. Assim, o programa aceita alongar até cerca de 3 m para evitar um cruzamento.
- Quando só mudar a curva não resolve, ele também experimenta ligar o ponto a outra caixa permitida do mesmo circuito.
- A curva não deve sair da área construída, quando houver paredes que a definam.
- Depois de traçar tudo, revê os circuitos que se cruzam, e só aceita uma troca que melhore a nota total.
- Com as mesmas entradas, o resultado é **sempre igual**.
- Cada cruzamento que sobrar aparece no painel de avisos, com os dois eletrodutos; um clique leva até eles. É aviso, não invalida o circuito.
- Tempo: um projeto com 20 circuitos e 150 pontos deve ser lançado em até 10 segundos neste computador. **(minha decisão)**

## 5. Edição

- Um trecho selecionado mostra **dois pontos de controle** para arrastar. Ao arrastar, ele passa a ser manual.
- Trecho manual não é apagado nem redesenhado pelo lançamento automático. Para o circuito dele, conta como ligação já feita; para os outros, como obstáculo a não cruzar.
- Mover, girar ou arrastar caixas e paredes leva a curva junto, **mantendo a forma em relação às duas pontas**. Mudar cota do piso ou altura continua levando as descidas.
- Se uma mudança tornar um trecho proibido (por exemplo, porta criada no meio de um trecho pela parede, ou ponto levado a outra parede), o trecho não é apagado: recebe aviso até ser corrigido ou relançado. **(minha decisão)**
- **Eletroduto manual:** clica-se na caixa de origem e na de destino; nasce uma curva, que depois se ajusta. **Os cliques em pontos intermediários deixam de existir**; para mudar de direção, usa-se uma caixa de passagem. **(minha decisão)**
- **Circuito do trecho manual:** se uma das pontas for um ponto de parede ou uma arandela com circuito conhecido, vale o dele. Nos demais casos (quadro, caixas e luzes de teto, que podem ser passagem), ou quando houver mais de um possível, o programa **pergunta** antes de criar o trecho, com o circuito do destino já sugerido. A ordem dos cliques não muda o resultado sem você ver. As recusas abaixo só são avaliadas depois da escolha. O circuito pode ser trocado nas propriedades. **(minha decisão)**
- O traçado manual **recusa**, com mensagem: segundo eletroduto numa arandela; eletroduto de um circuito num ponto de parede de outro; segunda saída do mesmo circuito no quadro; quadro de outro circuito. As outras regras da seção 3 geram aviso no trecho manual, para não travar casos reais. **(minha decisão)**
- A correção manual da fiação de um trecho só aceita condutores do circuito dele. O PE continua obrigatório.

## 6. Efeito no cálculo e nos documentos

- O comprimento de um trecho é o **da curva** mais o das descidas. Relação de cabos, queda de tensão e a regra dos 15 m usam esse valor.
- Fiação e continuidade seguem **só os eletrodutos do próprio circuito**. Ponto sem caminho continua deixando o circuito inválido.
- A ocupação e o diâmetro passam a ser calculados para um circuito por eletroduto.
- Painel de avisos: cruzamentos, caixas com muitas entradas, trechos proibidos, trechos antigos com mais de um circuito e pontos que o automático não conseguiu ligar, cada um com o motivo.

## 7. Projetos já salvos

- O arquivo passa para o **formato 4**; versões anteriores o recusam com aviso. Salvar por cima mantém a versão anterior no `.bak`.
- Abrir **não altera** nem apaga trechos.
- Trecho antigo cuja fiação seja de um só circuito recebe esse circuito.
- Trecho antigo de energia com dois ou mais circuitos, ou sem nenhum (fora os de 3.5), fica **marcado** com aviso. **(minha decisão)**:
  - Um circuito usa **só os eletrodutos próprios** quando eles ligam todos os seus pontos ao quadro. Só quando não ligam é que a fiação, a continuidade e os cabos passam pelo trecho marcado, como hoje, e o circuito fica **inválido** por descumprir a separação.
  - Para o lançamento automático, o trecho marcado **não** conta como ligação feita, nem como saída do quadro, nem como obstáculo. Assim, lançar de novo cria os trechos separados e tira os circuitos do estado inválido.
  - O trecho marcado que ficar sem uso continua no desenho, com o aviso, até você apagá-lo.
- Trechos antigos continuam desenhados retos, como foram salvos, até serem relançados ou convertidos pelo comando **Converter em curva**, disponível só para trecho de um circuito. A conversão troca os pontos intermediários por uma curva e por isso muda o comprimento. **(minha decisão)**
- **Lançar automático** substitui os automáticos antigos e preserva os manuais.

## 8. Aceitação

Cena de teste: um quadro; sala e quarto vizinhos; C1 de iluminação com duas luzes de teto, um interruptor e uma arandela; C2 de tomadas com quatro pontos, dois deles na mesma parede; porta separando dois pontos de uma mesma parede.

1. Todo eletroduto tem um circuito, e cada circuito sai do quadro por exatamente um.
2. A arandela tem um só eletroduto; nenhum ponto de parede serve a outro circuito.
3. Todos os pontos têm caminho até o quadro, ou há aviso com o motivo.
4. Nenhum trecho com distância em planta maior que 10 cm é reto.
5. A cena é lançada sem cruzamentos.
6. Os dois pontos separados pela porta não são ligados pela parede.
7. Lançar duas vezes dá o mesmo resultado.
8. Um trecho ajustado à mão permanece igual depois de novo lançamento.
9. Mover uma tomada mantém a forma da curva em relação às pontas.
10. O comprimento na relação de cabos é igual ao da curva, calculado de forma independente com tolerância de 1 cm, mais as descidas.
11. Todo trecho leva o PE do seu circuito.
12. Um arquivo da 0.2.0a3 abre sem perda; um trecho antigo com dois circuitos aparece marcado, e um novo lançamento deixa os dois circuitos válidos quanto à separação.
13. Um interruptor com duas teclas de circuitos diferentes recebe um eletroduto de cada um.
14. Um alimentador entre dois quadros pode ser desenhado e não gera erro.

Valem as regras de teste do documento principal: testes antes do código e processo terminando com código 0. Também confiro a tela por capturas. **O teste com o mouse e o julgamento do desenho são seus.**

## 9. Entrega

Uma versão, **0.2.0a4** **(minha decisão)**, com instalador. Paro para o seu teste. Só instalo se você pedir. Nenhum download novo. Como a pasta não tem controle de versões, faço cópia de segurança antes.

Este documento substitui, para energia, as regras de traçado "do plugin" citadas na fase 2 do documento principal (caixa a caixa continua valendo).

## 10. A cargo de quem programa

Como guardar a curva; quantas curvas testar e com que aberturas; a ordem de traçado dos circuitos e o número de revisões, desde que o resultado seja repetível; a curvatura mínima e o arco do trecho de parede; como separar curvas sobrepostas; o desenho dos pontos de controle; a posição dos textos de fiação.
