# EletricaBIM: arquitetura, desenho e edição

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). Está no documento de projeto como atualização A22.

**(minha decisão)** marca o que eu decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Você pediu "uma aba arquitetura com mais recursos disponíveis para desenho e edição", depois disse que a arquitetura "não foi remodelada segundo solicitação" e escolheu **arquitetura primeiro**, na forma **A: desenho primeiro, em etapas**. O layout atual fica (A18); as ferramentas abertas servem de referência de comportamento.

**Objetivo:** desenhar a planta com medidas exatas e corrigi-la sem apagar e refazer.

**Não são objetivos:** projeto de arquitetura completo, cálculo estrutural, trocar a tela por outra.

**Seria fracasso:** uma edição que abra frestas, apague portas ou pontos sem avisar, ou tire do lugar o que você não mandou mover; projeto antigo que abra diferente.

## 2. Formas consideradas

| Forma | Ganha | Perde |
|---|---|---|
| **A. Desenho primeiro, em etapas (escolhida por você)** | Cada etapa melhora o uso diário e é testada | A vista 3D fica para depois |
| B. Vista 3D primeiro | Ver o volume cedo | Desenhar continua limitado; cada elemento novo mexe no 3D outra vez |
| C. Tudo numa versão | Uma instalação | Muito tempo sem testar |

## 3. As três etapas

| Etapa | Versão **(minha decisão)** | Conteúdo |
|---|---|---|
| 1 | 0.2.0a8 | Desenho preciso e edição de paredes (este documento) |
| 2 | 0.2.0a9 | Portas (uma e duas folhas, de correr, vão livre), janelas (correr, basculante, maxim-ar), cotas temporárias das esquadrias, arrastá-las entre paredes |
| 3 | 0.2.0a10 | Pilar, viga, laje ou piso por contorno, forro, telhado de duas e quatro águas, escada reta e em L, copiar entre pavimentos |

As etapas 2 e 3 estão só em linhas gerais; cada uma terá a própria proposta.

**Ordem do restante (minha decisão; confira):** os pontos novos do catálogo (que seriam a 0.2.0a8) e a ampliação de **todas as paletas** vêm depois das três etapas. Se quiser as paletas logo após a etapa 1, diga na aprovação. A vista 3D e os cortes continuam em documento próprio.

**Fora:** paredes curvas, paredes em várias camadas, editor de famílias, terreno, cálculo estrutural, RVT e RFA. Cotas que saem impressas ficam com as pranchas.

## 4. Referências

- **ConstructCraft** (GPL-3.0-or-later): a documentação descreve unir cantos, aparar, estender, dividir, alinhar, paralela, espelhar, comprimento digitado com Enter e cotas temporárias editáveis. Ela **não diz** a ordem dos cliques da maioria desses comandos na planta, nem o que acontece com portas, janelas e pontos quando a parede é aparada, dividida ou movida. Essas regras (seção 7) são **minhas**.
- **FreeCAD (Draft Trimex)**, pelo resumo de uma busca: um só comando apara ou estende até a aresta indicada. É a base de juntar os dois num comando.
- Archipack: só resultados de busca. Nada foi tirado dele.

Nada foi instalado nem baixado. Os comandos serão escritos do zero em Python; não há código copiado.

## 5. Etapa 1: desenhar

### 5.1 Barra de opções

Aparece sob a faixa durante Parede, Retângulo e Paralela **(minha decisão)**:

```
Tipo: [Parede 15 cm ▾]   Linha de desenho: [Eixo ▾]   [Tipos de parede…]
```

### 5.2 Tipos de parede

Cada tipo tem **nome, espessura e altura**. Os tipos são do projeto. De fábrica **(minha decisão; medidas iniciais editáveis, não são valores de norma)**:

| Tipo | Espessura | Altura |
|---|---|---|
| Parede 15 cm | 0,15 m | 2,80 m |
| Parede 25 cm | 0,25 m | 2,80 m |
| Divisória 10 cm | 0,10 m | 2,80 m |

- Alterar um tipo altera todas as paredes dele. Se alguma porta ou janela deixar de caber, nada muda e o programa diz qual.
- Alterar a espessura ou a altura de **uma** parede a torna "personalizada".
- Paredes de projetos antigos abrem como "personalizada", com as mesmas medidas.
- Excluir um tipo em uso transforma as paredes dele em "personalizada".

### 5.3 Linha de desenho

Os pontos que você clica podem ser o **eixo**, a **face esquerda** ou a **face direita** da parede (no sentido do desenho). Nos cantos de uma sequência, inclusive no canto que fecha o contorno, as paredes se encontram sem fresta, e o comprimento digitado vale na linha escolhida. O projeto continua guardando o eixo.

### 5.4 Comprimento digitado

Depois do primeiro ponto, aponte a direção com o mouse, digite o comprimento (ex.: `3,5`) e tecle Enter. O ortogonal (F8) e os encaixes definem a direção. As formas `X;Y`, `@dX;dY` e `@distância<ângulo` continuam.

Durante o desenho aparecem o **comprimento** e o **ângulo** do trecho. Backspace com a linha de comando vazia desfaz o último trecho e continua da ponta anterior.

### 5.5 Retângulo

Clique o primeiro canto e depois o canto oposto, ou digite `@largura;profundidade`. A linha de desenho do retângulo é **Eixo**, **Medida interna** ou **Medida externa**: com "Medida interna", `@3;3` dá um ambiente de **9,00 m²**.

Um lado que caia sobre parede já existente no mesmo eixo **não a duplica**: só é criada a parte que falta **(minha decisão)**.

### 5.6 Guias de alinhamento **(minha decisão, não estava na sua lista)**

Quando o cursor se alinha na horizontal ou na vertical com uma ponta de parede, aparece uma linha tracejada e o ponto se encaixa nela.

### 5.7 Eixos de referência

Linhas de apoio criadas por dois pontos, com nome numa bolinha. Nomes automáticos e editáveis: letras para os mais próximos da vertical, números para os mais próximos da horizontal **(minha decisão)**. Aparecem em todos os pavimentos, ficam numa camada "Eixos" e servem de encaixe e de referência para Alinhar e Aparar/estender. As paredes **não** os acompanham quando eles são movidos.

## 6. Etapa 1: editar

| Comando | Como se usa | Resultado |
|---|---|---|
| **Aparar/estender** | Clique a referência (parede ou eixo); depois cada parede, no trecho que **fica** | A parede é cortada ou prolongada até o **eixo** da referência, fechando o encontro. Segue ativo até Esc |
| **Unir cantos** | Clique duas paredes, nos trechos que ficam | As duas são aparadas ou prolongadas até se encontrarem. Duas paredes alinhadas, de mesmas medidas, que se tocam viram uma |
| **Alinhar** | Clique a linha de referência (face ou eixo); depois a face da parede a mover | A parede se desloca até alinhar. Só entre linhas paralelas **(minha decisão)** |
| **Paralela** | Digite a distância; clique a parede e depois o lado | Nova parede paralela. A distância é o **vão livre** entre faces; há opção de medir entre eixos **(minha decisão)**. Portas, janelas e pontos não são copiados |
| **Dividir** | Clique o ponto na parede | Duas paredes com as mesmas medidas |
| **Espelhar** | Selecione; clique dois pontos do eixo de espelhamento | Cópia espelhada, mantendo o original (pode ser desmarcado). Como na cópia atual, as esquadrias vão com a parede, os pontos copiados ficam sem circuito e eletrodutos e comandos não são copiados. Sem manter o original, os itens são movidos, e os eletrodutos deles acompanham, também espelhados |
| **Medir** | Clique dois pontos | Distância, diferença em X e Y e ângulo. Nada é criado |
| **Filtrar seleção** | Com itens selecionados, abra o filtro | Lista de categorias com contagem; desmarque as que não quer |

Para o espelhamento ficar correto, a porta passa a guardar o **lado** para onde abre e a **ponta da dobradiça**, que poderão ser invertidos nas propriedades **(minha decisão: essa parte da etapa 2 vem antes)**. Portas antigas continuam desenhadas como hoje.

### 6.1 Cotas temporárias

Com **uma parede selecionada**, aparecem o comprimento dela e o **vão livre** (face a face) até a parede paralela mais próxima de cada lado:

```
        ║                 ║                    ║
        ║◄──── 3,00 ─────►█◄───── 3,00 ───────►║
        ║                 █ ◄ selecionada      ║
```

- Clicar num vão livre e digitar outro valor **desloca a parede selecionada**.
- Clicar no comprimento e digitar **move a ponta final**; um clique antes na outra ponta troca qual se move **(minha decisão)**.
- Sem parede paralela de um lado, essa cota não aparece.
- Arrastar a parede pelo meio a desloca na perpendicular, mostrando as cotas **(minha decisão)**.

Essas cotas servem para editar e não saem impressas.

### 6.2 Paredes ligadas

Ao deslocar uma parede pelas cotas, pelo arrasto ou por **Alinhar**:

- as paredes que **chegam** nela (em canto ou em T) **esticam ou encolhem** no próprio alinhamento, inclusive as inclinadas, até o novo encontro;
- se a ponta dela chega no **meio** de outra parede, essa ponta **desliza** sobre a outra, que não muda;
- se, para não abrir fresta, fosse preciso passar do fim dessa outra parede, ou uma parede ligada ficasse curta demais ou invertida, a operação é **recusada**.

O vão livre considerado nas cotas é o da parede paralela que fica de frente para a selecionada (os comprimentos das duas se sobrepõem). O comando **Mover** continua como hoje: move só o que está selecionado.

## 7. O que acontece com o que está na parede **(minha decisão; é o ponto mais importante)**

| Situação | Portas e janelas | Pontos elétricos presos |
|---|---|---|
| Parede deslocada de lado | Vão junto | Vão junto |
| Parede esticada ou encurtada | **Ficam no mesmo lugar da planta** | Ficam no mesmo lugar |
| A parte removida contém um deles | **A operação é recusada**, dizendo qual | **Recusada**, dizendo qual |
| Dividir | Cada um vai para o pedaço onde está. Divisão no meio de um vão é recusada | Cada um vai para o pedaço onde está |
| Unir duas paredes alinhadas | Mantêm o lugar | Mantêm o lugar |

- **Nada é apagado por uma edição.** Para aparar um trecho que tem porta ou ponto, mova-o ou apague-o antes.
- Os eletrodutos acompanham os pontos que se movem. Depois de mudar a planta, um traçado automático pode ficar ruim: o programa não relança sozinho; use «Lançar automático».
- Hoje, pelo código, arrastar a **ponta inicial** de uma parede leva junto as portas, janelas e pontos dela, porque a posição deles é contada a partir dessa ponta. Isso passa a seguir a tabela acima.
- Os nomes dos ambientes ficam onde estão, e as áreas são recalculadas.
- Item em camada travada que precisaria mudar faz a operação inteira ser recusada.
- Cada operação é **um** passo de Desfazer. Operação recusada não muda nada.

## 8. Arquivo

O projeto passa a guardar tipos de parede, eixos e o lado das portas. O formato do arquivo sobe de 4 para **5**: a versão nova abre projetos antigos, e uma versão antiga **recusa** o arquivo novo, em vez de perder essas informações sem avisar.

## 9. Faixa da aba Arquitetura **(minha decisão)**

```
Desenhar: Parede · Retângulo · Eixo · Tipos de parede
Esquadrias: Porta · Janela · Ambiente
Editar: Aparar/estender · Unir cantos · Alinhar · Paralela · Dividir · Espelhar
Apoio: Medir · Filtrar seleção
Pavimentos e Fundo: como hoje
```

Cada comando também tem nome e atalho na linha de comando, sem mudar os atalhos atuais. Ícones próprios.

## 10. Aceitação da etapa 1

1. Retângulo em "Medida interna" `@9,30;3` e duas paralelas com vão livre de 3,00 m, com paredes de 15 cm, dão **três ambientes de 9,00 m²**, sem frestas nem paredes duplicadas.
2. Apontar para a direita e digitar `3,5` cria um trecho de 3,50 m exatos.
3. Em sequência com "Face esquerda", as faces clicadas ficam nas medidas digitadas e os cantos fecham.
4. No exemplo 1, mudar o vão do primeiro ambiente para 2,50 m dá áreas de **7,50**, **10,50** e **9,00 m²**, sem frestas. A porta e os pontos da parede deslocada vão junto; os das paredes de cima e de baixo não saem do lugar. Num retângulo isolado, deslocar um lado estica os dois lados vizinhos, e o que está preso neles também não sai do lugar.
5. Aparar um trecho com porta ou ponto é recusado, com o nome do item, e nada muda.
6. Dividir uma parede com um ponto de cada lado mantém os dois no lugar, e os eletrodutos deles não mudam.
7. Espelhar um ambiente com porta dá a porta espelhada: dobradiça e lado de abertura corretos.
8. Alterar um tipo de parede altera as paredes dele; quando uma esquadria não cabe, nada muda.
9. O projeto de teste de três ambientes abre com os mesmos comprimentos, áreas, portas e pontos.
10. Cada operação é desfeita com um único Desfazer.
11. Salvar e reabrir mantém tipos, eixos e portas; a camada travada recusa a edição.

## 11. A cargo de quem constrói

Organização do código, ícones, atalhos novos, cores das guias e cotas, e textos de ajuda.
