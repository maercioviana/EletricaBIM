# EletricaBIM: vistas, isométrico, elevações e cortes

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("aprovo"). No mesmo dia você corrigiu o sentido de «layout»: é o **layout do programa**, e não a folha de um CAD (seção 4.1). Está no documento de projeto como atualização A26. Ele atende a parte de elevações e cortes das atualizações A12 e A13, ainda não feitas, e substitui a isométrica prevista na etapa 3 das pranchas (A25).

**(minha decisão)** marca o que decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Você pediu a geração de **vistas, elevações e principalmente o isométrico**, cada um como **vista independente** que pode ir para **uma ou mais pranchas**. Escolheu os três tipos de elevação: **paredes internas, fachadas e cortes**.

**Não são objetivos:** vista 3D que se gira com o mouse, perspectiva, sombreamento, texturas, caixa de corte em tempo real; editar o projeto dentro de uma vista; cotas desenhadas à mão sobre a vista; laje, telhado, pilar e viga (ainda não existem no programa).

**Seria fracasso:** uma linha escondida que aparece como visível; uma medida fora da escala indicada; um ponto ou eletroduto que some do desenho sem aviso; uma vista que não acompanha o projeto.

## 2. Formas consideradas

| Forma | Ganha | Perde |
|---|---|---|
| **A. Desenho em linhas feito pelo programa, escondendo o que fica atrás (escolhida)** | PDF vetorial, em escala; tela igual ao PDF; sem download | O cálculo do que fica escondido é difícil; sem sombreamento |
| B. Vista 3D sombreada copiada para a prancha | Giro livre | Entra no PDF como imagem; depende da placa de vídeo |
| C. Todas as linhas, sem esconder | Mais rápido | Confuso com vários ambientes |

## 3. Etapas

| Etapa | Versão | Conteúdo |
|---|---|---|
| 1 | 0.2.0a12 | **Vistas independentes** e **isométrico** |
| 2 | 0.2.0a13 | **Elevações das paredes internas** |
| 3 | 0.2.0a14 | **Fachadas** e **cortes** |

Pus o isométrico antes das paredes internas porque você o destacou **(minha decisão)**. O restante passa para depois: as tabelas, o unifilar e o conjunto automático para a 0.2.0a15; o carimbo importado e o DXF para a 0.2.0a16; as linhas de produtos e os pontos das outras abas para a 0.2.0a17 e a 0.2.0a18 **(minha decisão)**. Cada etapa é construída, testada, revisada e instalada só se você pedir.

**Mudança de numeração (27/11/2026):** a 0.2.0a13 foi usada para a correção de altura da janela em telas de 768 px, pedida depois da instalação da etapa 1. As elevações das paredes internas passam para a **0.2.0a14** e as fachadas e cortes para a **0.2.0a15**; o restante anda um número.

## 4. Vistas independentes (etapa 1)

Uma **vista** é um desenho com nome, tirado do projeto. Ela não tem cópia própria dos dados: **muda sozinha quando o projeto muda**.

- Ficam no navegador, em **Vistas**, separadas por tipo. A aba nova **Vistas**, na faixa, cria, duplica, renomeia e exclui.
- Abrir uma vista cria uma **aba que pode ser fechada**, junto das abas de pavimentos e pranchas **(minha decisão: assim as abas não se enchem)**. Nela você vê o desenho, aproxima, desloca e ajusta tudo no painel de propriedades. Desenhar e lançar continua sendo na aba do pavimento.
- **Colocar em prancha:** na prancha, **Inserir vista** mostra a lista; na aba da vista, **Colocar na prancha** pergunta qual. A mesma vista pode estar em várias pranchas, e mais de uma vez na mesma.

| Fica na **vista** (vale em todas as pranchas) | Fica na **janela** (de cada prancha) |
|---|---|
| O que mostrar: pavimento, disciplina, camadas, detalhe, fundo | Escala |
| Opções do tipo: canto do isométrico, paredes, e assim por diante | Posição e tamanho |
| Título | Enquadramento |
| | Mostrar título, contorno, norte e escala gráfica |

- **Excluir** uma vista usada em prancha pede confirmação, diz em quais pranchas ela está e retira essas janelas. Desfazer traz tudo de volta.
- As janelas de planta feitas na 0.2.0a11 **viram vistas automaticamente**, sem mudar o desenho. Janelas com os mesmos ajustes passam a usar a mesma vista.
- **Janela de planta** continua na aba Pranchas: ela cria a vista e já a coloca.

### 4.1 Comandos à vista no layout

Você pediu que **os comandos estejam acessíveis no layout do programa**, isto é, na tela dele. Nenhum comando de vistas ou de pranchas pode depender de digitar, de tecla de atalho ou de clique duplo para ser encontrado.

```
 Início  Arquitetura  Elétrica  …  Pranchas  [Vistas]  Vista            ← a faixa abre na aba do que você está vendo
 [Isométrico] [Planta] │ [Duplicar] [Renomear] [Excluir] │ [Colocar na prancha] │ [PDF]
┌──────────────────────────────────────────────────────────────────────┐
│ Canto: [SO ▾]  Paredes: [cortadas ▾]  Altura: [1,20]  │ Enquadrar  + −  │  ← barra da vista
│                                                                      │
```

- **A faixa muda sozinha de aba:** abrir uma prancha mostra a aba **Pranchas**; abrir uma vista, a aba **Vistas**; voltar à planta devolve a aba em que você estava **(minha decisão)**.
- **Barra sobre o desenho,** na vista e na prancha, com o que mais se usa:
  - **Vista:** canto ou ângulo, paredes, altura do corte, instalação escondida, detalhe, enquadrar, aproximar e afastar, e **Colocar na prancha**.
  - **Prancha:** inserir vista, janela de planta, enquadrar o desenho da janela, duplicar e excluir janela, editar carimbo, ver a folha inteira, aproximar e afastar, e PDF.
- **Botão direito** na janela da prancha, na vista e no navegador abre os comandos daquele item. É um atalho: tudo o que está nele também está na faixa, na barra ou no painel de propriedades.
- Botão que não vale no momento fica **apagado**, com uma dica dizendo o que falta (por exemplo, «selecione uma janela»).
- Os comandos continuam acessíveis com a janela do programa em **1366 × 768**: o que não couber na largura passa para um botão de «mais», sem sumir.

Nas pranchas que já existem, a troca automática de aba, a barra e o botão direito entram junto com a etapa 1.

## 5. Isométrico (etapa 1)

```
              ______________________
             /|         ⊗ C1       /|
            / |       .-'  '-.    / |
           /__|______'________'__/  |
           |  |  ◒ C2    ¦       |  |      ◒  ponto na altura dele
           |  |__________¦_______|__|      ¦  descida do eletroduto
           | /           ◒ C2    | /
           |/____________________|/
        1  ISOMÉTRICO – TÉRREO    esc. 1:50 nos eixos
```

### 5.1 Geometria e escala

- **Desenho isométrico**, e não projeção: as medidas **ao longo dos três eixos saem na escala indicada**, e você pode medir com escalímetro nas direções dos eixos **(minha decisão: na projeção isométrica pura, elas sairiam reduzidas a cerca de 82 %)**. Paredes inclinadas em relação aos eixos não se medem assim. A legenda da janela diz «nos eixos».
- **Direção:** quatro cantos (sudoeste, sudeste, nordeste, noroeste) ou um **ângulo de giro** digitado. A inclinação é a do isométrico e não muda.
- Os eixos seguem a planta: «sul» é a parte de baixo da tela de desenho.
- **Pavimentos:** um só ou todos, cada um na sua cota.

### 5.2 O que aparece

- **Paredes**, em três modos:
  - **Cortadas** numa altura, com o topo do corte preenchido. É o modo inicial, com **1,20 m**, editável **(minha decisão)**.
  - **Inteiras**.
  - **Transparentes:** só as arestas, finas e claras, sem esconder nada.
- **Vãos** de portas e janelas, com a altura e o peitoril de cada um. As folhas não são desenhadas **(minha decisão)**.
- **Piso:** o contorno dos ambientes, com nome opcional.
- **Pontos** na **altura de instalação** de cada um: o mesmo símbolo da planta, **virado para quem olha**, para continuar legível, com o circuito e, no detalhe alto, a altura. Uma haste liga ao piso os pontos que não estão numa parede, para mostrar onde eles ficam; opção desligável.
- **Quadros** como caixa, na altura e no tamanho que o projeto informa.
- **Eletrodutos** pelo percurso em três dimensões que o programa já calcula, inclusive as curvas no teto e as descidas. A notação dos condutores segue o nível de detalhe.
- Disciplina e camadas funcionam como nas plantas.
- **Norte** e **escala gráfica** podem ser ligados na janela; o norte sai deitado no plano do piso.

### 5.3 O que fica atrás

- Paredes escondem o que está atrás delas.
- A **instalação elétrica nunca some por padrão**: o trecho de eletroduto ou o ponto atrás de uma parede sai **tracejado e mais fino (minha decisão)**. Cada vista permite escolher **tracejada**, **escondida** ou **igual à visível**. Na opção «escondida», o painel diz quantos pontos deixaram de aparecer.
- Rótulos nunca são cortados pela metade. Eles **podem se sobrepor**; o ajuste manual de rótulos fica para depois.

## 6. Elevações das paredes internas (etapa 2)

- Criar clicando numa parede, do lado que se quer ver, ou escolhendo um **ambiente**, o que gera uma vista para **cada parede dele**.
- Mostra a face vista de dentro: largura do ambiente, piso e linha do pé-direito, portas e janelas, e os **pontos daquela face** nas alturas deles, com símbolo e circuito.
- Descidas de eletroduto dentro da parede, ligadas ou desligadas.
- **Cotas automáticas**, desligáveis: altura de cada ponto e distância horizontal ao canto.
- Mover ou excluir a parede: a vista acompanha, ou avisa que a parede não existe mais.

## 7. Fachadas e cortes (etapa 3)

- **Fachadas:** de frente, fundos, esquerda e direita, ou por um ângulo digitado, com todos os pavimentos empilhados. Mostra paredes, vãos e os pontos externos visíveis.
- **Cortes:** você traça a **linha de corte na planta** e escolhe o lado que olha e até onde se vê. A linha, com a sua letra (A, B…), aparece na planta e nas janelas de planta. Paredes cortadas saem preenchidas.
- Sem laje e telhado, essas vistas mostram **somente paredes, vãos e instalação**, com as linhas de piso e de pé-direito.

## 8. Arquivos

As vistas ficam **dentro do projeto**, com Desfazer e Refazer. O formato passa da versão 7 para a 8. Projetos antigos abrem normalmente. **Um projeto salvo na 0.2.0a12 não abre na versão anterior:** trabalhe numa cópia ao testar.

## 9. Aceitação

**Etapa 1**
1. Num isométrico em 1:50, uma parede de 3 m alinhada a um eixo mede 60 mm no PDF, e um pé-direito de 2,80 m mede 56 mm.
2. A mesma vista em duas pranchas, com escalas diferentes, muda nas duas quando o projeto ou a vista muda.
3. Um projeto da 0.2.0a11 abre com as mesmas pranchas, e o PDF mostra o mesmo desenho.
4. Em cenas montadas para teste, nenhuma linha atrás de uma parede sai como visível, nos quatro cantos.
5. Os três modos de parede e as três opções para a instalação escondida fazem o que descrevem.
6. Pontos e eletrodutos saem nas alturas do projeto; mudar a altura de um ponto muda o isométrico.
7. Excluir vista em uso avisa onde ela está; Desfazer volta.
8. Salvar e reabrir mantém as vistas; o projeto de três ambientes fica com os mesmos circuitos, cabos e materiais.
9. No projeto de três ambientes, gerar o isométrico leva menos de 2 segundos. Meço também num projeto de 150 pontos e informo o tempo.
10. Criar um isométrico, ajustá-lo, colocá-lo numa prancha, enquadrar a janela e gerar o PDF é possível **só clicando em botões visíveis**. Em 1366 × 768, nenhum desses botões fica inacessível.

**Etapa 2**
1. Escolher um ambiente retangular gera quatro elevações com a largura, o pé-direito e os vãos corretos.
2. Cada ponto aparece só na elevação da face dele, na altura e na distância certas.
3. Mudar o projeto muda as elevações e as pranchas.

**Etapa 3**
1. As quatro fachadas de uma casa de teste mostram os vãos nos lugares certos.
2. Um corte mostra as paredes cortadas preenchidas, o que está além até a profundidade escolhida e nada do que está atrás de quem olha.
3. Mover a linha de corte muda a vista.

As etapas 2 e 3 podem ganhar ajustes depois do que você vir na etapa 1; mudanças entram como atualização.

## 10. A cargo de quem constrói

O método de calcular as linhas escondidas, a organização do código, o formato das vistas no arquivo, o desenho dos ícones, espessuras e tracejados (mostrados a você na conferência) e textos de ajuda.
