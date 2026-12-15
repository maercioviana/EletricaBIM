# EletricaBIM: arquitetura, etapa 2, portas e janelas

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo", com o aviso da seção 6). Está no documento de projeto como atualização A23. É a etapa 2 de `2026-11-27-arquitetura-projeto.md` (A22), versão **0.2.0a9**.

**(minha decisão)** marca o que eu decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Hoje há uma porta e uma janela, com medidas fixas na hora de lançar; para ajustar, é preciso ir às propriedades. O objetivo é escolher o tipo certo, colocar a esquadria na medida exata já no desenho e corrigi-la direto na planta.

**Não são objetivos:** catálogo de fabricantes, editor de famílias, detalhamento de caixilhos, vista 3D, quadro de esquadrias impresso.

**Seria fracasso:** esquadria que mude de lugar sem você mandar; planta antiga que abra diferente; lado de abrir que só se descubra por tentativa.

## 2. Forma de construir

| Forma | Ganha | Perde |
|---|---|---|
| **A. Porta e janela continuam como hoje, e ganham um «modelo» (escolhida)** | As regras atuais (eletroduto pela parede, cortes na parede, edição da etapa 1) continuam valendo sem mudança | Os modelos são os que eu fizer |
| B. Um tipo separado para cada esquadria | Nada de relevante | Cada regra atual teria de ser repetida para cada tipo |
| C. Editor de famílias | Você criaria os desenhos | Está fora da A22; é um programa à parte |

Só a A faz sentido aqui. Você pode contestar na aprovação.

## 3. Modelos

Medidas **iniciais, editáveis**; não são valores de norma nem de fabricante **(minha decisão)**.

| Esquadria | Modelo | Largura × altura | Peitoril | Na planta |
|---|---|---|---|---|
| Porta | 1 folha | 0,90 × 2,10 | — | Folha e arco, como hoje |
| Porta | 2 folhas | 1,60 × 2,10 | — | Duas folhas e dois arcos |
| Porta | De correr | 2,00 × 2,10 | — | Duas folhas paralelas, sobrepostas no meio, com seta |
| Porta | Vão livre | 1,00 × 2,10 | — | Só o recorte, com linhas tracejadas |
| Janela | De correr | 1,20 × 1,00 | 1,10 | Duas folhas sobrepostas |
| Janela | Basculante | 0,60 × 0,60 | 1,60 | Linhas da janela e um V para o lado de abrir |
| Janela | Maxim-ar | 0,80 × 0,60 | 1,50 | Linhas da janela e um V tracejado para fora |

- Os desenhos são **meus, feitos em código, e não foram conferidos com norma de representação**.
- As portas e janelas de projetos antigos abrem como **porta de 1 folha** e **janela «simples»**, desenhadas exatamente como hoje.
- O modelo pode ser trocado nas propriedades, mantendo posição e medidas. Se a nova escolha não couber, nada muda.
- Para os eletrodutos, o vão livre e todas as portas contam como porta; todas as janelas, como janela. As regras de hoje não mudam.

## 4. Colocar uma esquadria

A barra de opções passa a aparecer nos comandos Porta e Janela:

```
Modelo: [1 folha ▾]   Largura: [0,90]   Altura: [2,10]   Peitoril: [0,00]
```

- A esquadria acompanha o mouse sobre a parede, já desenhada como vai ficar.
- **O lado de abrir é o lado da parede em que está o cursor** **(minha decisão)**.
- A tecla **Tab** inverte a dobradiça antes de clicar **(minha decisão)**. Na porta de correr, inverte o sentido em que a folha corre. Em 2 folhas, vão livre e janelas, não muda nada.
- Na porta de correr, na basculante e na maxim-ar, o lado do cursor também define a face da seta ou do V.
- Aparecem as **distâncias livres** de cada lado do vão até o canto, a parede que chega ou a outra esquadria mais próxima.
- **Distância digitada:** com o cursor sobre a parede, digite um número e tecle Enter. A esquadria é colocada a essa distância livre do obstáculo **mais próximo do cursor** **(minha decisão)**.
- Largura, altura e peitoril ficam guardados para a próxima, até você trocar de modelo.

## 5. Corrigir na planta

Com **uma** porta ou janela selecionada:

```
      ║◄─ 0,60 ─►├──── 0,90 ────┤◄────── 2,35 ──────►║
      ║           ▲ setas para inverter lado e dobradiça
```

- **Cotas temporárias:** as duas distâncias livres e a largura. Clique num número e digite outro:
  - numa **distância**, a esquadria desliza até ficar com aquele valor;
  - na **largura**, muda a largura mantendo o centro **(minha decisão)**.
- **Arrastar** a esquadria a faz deslizar pela parede. Levada até **outra parede do mesmo pavimento**, passa para ela.
- **Setas** na planta invertem com um clique: na porta de 1 folha, o **lado de abrir** e a **dobradiça**; na de correr, a face e o sentido; na de 2 folhas, na basculante e na maxim-ar, só o lado. Assim não é preciso saber para que lado a parede foi desenhada.
- As distâncias são medidas **face a face** ao longo da parede. Em encontro inclinado, valem no eixo da parede em que está a esquadria **(minha decisão)**.

## 6. Interruptor atrás da porta **(minha sugestão; pode retirar)**

Não estava na sua lista, mas liga as portas à parte elétrica: um **aviso** quando um interruptor fica atrás da folha aberta. Considero «atrás da folha» o interruptor que está na face para onde a porta abre, **do lado da dobradiça**, a até uma largura de folha da borda do vão, na mesma parede ou num trecho alinhado dela. Interruptor na parede que faz canto não é verificado. É um critério de projeto do programa, **não uma regra de norma**. Vale para portas de 1 e de 2 folhas (nesta, dos dois lados). Clicar no aviso mostra o interruptor e a porta. Nada é movido sozinho.

## 7. Regras que continuam valendo

Tudo o que a etapa 1 definiu para o que está na parede (seção 7 da A22) continua: nada é apagado por uma edição, o que está na parede fica no lugar ou vai junto, camada travada recusa, e cada operação é um Desfazer. Além disso:

- Esquadrias não se sobrepõem nem passam do fim ou da altura da parede.
- Mover uma esquadria **não move** pontos elétricos nem relança eletrodutos. O aviso de eletroduto pela parede que passe a cruzar uma porta aparece como hoje.
- Copiar, espelhar, dividir e unir mantêm o modelo.
- As portas e janelas continuam **fora** da lista de materiais, que é elétrica.

## 8. Arquivo

O modelo da esquadria passa a ser guardado, e o formato sobe de 5 para **6**. A versão nova abre os projetos antigos; a 0.2.0a8 **recusa** o arquivo novo, em vez de perder o modelo sem avisar.

## 9. Aceitação

1. Os sete modelos podem ser lançados, trocados, copiados, espelhados e reabertos depois de salvar, com o desenho correto.
2. Um projeto da 0.2.0a8 abre com todas as portas e janelas desenhadas como antes.
3. Numa parede com o cursor do lado de dentro, a porta abre para dentro; Tab muda a dobradiça.
4. Num cômodo de 3,00 × 3,00 m livres, digitar `0,15` perto do canto deixa o vão a exatamente 15 cm da face da parede vizinha.
5. Na porta selecionada, mudar uma distância livre para 0,60 a desliza até lá; mudar a largura mantém o centro.
6. Arrastar uma janela para outra parede a transfere; num lugar onde não cabe, nada muda.
7. As setas invertem lado e dobradiça, com um Desfazer cada.
8. Um interruptor atrás da folha gera o aviso; do lado da fechadura, não.
9. Entrada errada (texto, zero, negativo, medida que não cabe) mostra mensagem, não muda nada e a ferramenta continua.

## 10. A cargo de quem constrói

Organização do código, ícones, detalhes dos desenhos e textos de ajuda.
