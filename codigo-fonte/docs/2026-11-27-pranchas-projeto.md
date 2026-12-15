# EletricaBIM: desenhos, carimbo e pranchas

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). Está no documento de projeto como atualização A25. Ele detalha e amplia a parte de pranchas da fase 3.

**(minha decisão)** marca o que decidi sem você ter pedido. Confira principalmente esses pontos.

## 1. Intenção

Cuidar dos **desenhos, carimbos e pranchas** com as **mesmas diretrizes dos seus projetos no IngeTrazo**. Estas são as suas, dos pedidos de 20/11 (tubulação) e 22/11 (elétrica):

1. Pranchas em **diversos formatos**.
2. **Várias vistas** do projeto, e também desenhos e tabelas, em **janelas que não aparecem na impressão**.
3. Carimbo que **pode ser modificado**, e a possibilidade de **colocar um carimbo importado**, mesmo de outro formato, como DWG.

Você não tem um carimbo próprio: eu crio um.

**Não são objetivos:** copiar a tela do compositor do IngeTrazo; um editor de desenho de uso geral; memorial, IFC4, desenho físico do quadro, nuvem de revisão; cotas lineares sobre a planta (ficam para uma proposta própria).

**Seria fracasso:** uma planta fora da escala que o carimbo indica; contorno de janela no PDF sem você pedir; texto cortado em silêncio; prancha que mostra um projeto desatualizado; documento sem o aviso de que é prévia.

## 2. Formas consideradas

| Forma | Ganha | Perde |
|---|---|---|
| **A. Editor de pranchas no EletricaBIM (escolhida)** | Janelas arrastáveis, como nas suas diretrizes; não depende de outro programa | É a mais trabalhosa |
| B. Gerador automático de PDF | Primeiro PDF mais cedo | Sem arrastar nem redimensionar; carimbo importado preso num espaço fixo |
| C. Montar as pranchas no IngeTrazo | Reaproveitaria o compositor | Depende de outro programa, contra a decisão de o EletricaBIM ser independente |

## 3. Etapas

| Etapa | Versão | O que você passa a fazer |
|---|---|---|
| 1 | 0.2.0a11 | Criar pranchas, preencher o carimbo, pôr janelas de planta em escala e **gerar o PDF** |
| 2 | 0.2.0a12 | Pôr tabelas e desenhos elétricos nas pranchas e **gerar o conjunto automaticamente** |
| 3 | 0.2.0a13 | Importar carimbo (DXF e DWG), salvar modelos, pôr isométrica e exportar DXF |

As pranchas passam à frente da biblioteca: as linhas de produtos e os pontos das outras abas passam para a 0.2.0a14 e a 0.2.0a15 **(minha decisão)**. A etapa 3 da arquitetura continua depois deles. Cada etapa é construída, testada, revisada e instalada só se você pedir.

## 4. Como funciona (etapa 1)

```
┌ Navegador ──┐ ┌ Prancha 01 ───────────────────────────────────┐ ┌ Propriedades ──┐
│ Pavimentos  │ │ ┌┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┐                ▲N │ │ Janela 1       │
│  Térreo     │ │ ┊   planta em escala      ┊                   │ │ Pavimento      │
│ Pranchas    │ │ ┊                         ┊                   │ │ Disciplina     │
│  01 Planta  │ │ └┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┄┘                   │ │ Escala 1:50    │
│             │ │  1  PLANTA DE PONTOS – TÉRREO    esc. 1:50    │ │ Posição, tam.  │
│             │ │                                 ┌───────────┐ │ │                │
│             │ │                                 │  carimbo  │ │ │                │
└─────────────┘ └─────────────────────────────────└───────────┘─┘ └────────────────┘
        [ Térreo ] [ 01 Planta ] [ + ]      (o tracejado aparece só na tela)
```

Uma aba nova na faixa, **Pranchas**, reúne os comandos. As pranchas aparecem no navegador e em abas junto das dos pavimentos.

### 4.1 Folha

- **Formatos,** em paisagem ou retrato: A0 a A5; ANSI A a E; ARCH D e E; A0 e A1 alongadas; e personalizado (largura × altura). É a lista do plugin de tubulação.
- **Margens:** 10 mm em cada lado, como nos plugins, editáveis **uma a uma**, para você alargar a de encadernação. **Não conferi com a norma ABNT.**
- **Moldura da folha** (linha de margem) ligada, com opção de desligar.
- Criar, renomear, duplicar, reordenar e excluir pranchas. O número «01/05» acompanha a ordem.

### 4.2 Janelas de planta

- Cada janela escolhe **pavimento**, **disciplina**, **escala**, **nível de detalhe** e enquadramento.
- **Disciplinas** prontas: elétrica (pontos e eletrodutos), dados, solar, aterramento, arquitetura e tudo. Cada uma liga as camadas dela sobre a arquitetura, e você pode ajustar camada por camada. **A janela não muda quando você liga ou desliga camadas na tela de desenho.** Camadas criadas por você entram em «tudo» e podem ser ligadas nas outras. Quando a planta mostra a notação dos condutores, a legenda dela (F, N, T, R, P) sai sob o título.
- **Escala:** automática (a maior das escalas da lista que mostra o desenho inteiro), da lista (1:20 a 1:1000) ou digitada. Os símbolos e os textos mantêm o tamanho no papel em qualquer escala.
- **Mexer:** arrastar, redimensionar pelas alças, digitar posição e tamanho, alinhar nas margens e em outras janelas, duplicar e excluir. Arrastar **dentro** da janela, com o modo de enquadrar, desloca o desenho sem mudar a escala.
- **O que não cabe** é recortado no contorno, e a tela avisa «não cabe nesta escala».
- **Título** com número e escala sob a janela, editável e desligável.
- **Contorno:** aparece tracejado só na tela. Uma opção por janela permite imprimir; vem desligada.
- **Norte** e **escala gráfica** podem ser acrescentados. A escala gráfica segue a janela. O ângulo do norte é informado uma vez no projeto; começa apontando para cima.
- O fundo importado (DXF ou imagem) não sai, a menos que você ligue na janela **(minha decisão)**.
- **Sempre em dia:** a janela é desenhada a partir do projeto, sem botão «atualizar». Se o pavimento dela for excluído, ela mostra isso, e o PDF só sai depois da sua confirmação.

### 4.3 O carimbo

Fica no canto inferior direito, com **180 mm** de largura **(minha decisão, não conferida com a ABNT)**.

```
┌──────────────────────────────────────────────────────────┐
│ REV │ DESCRIÇÃO                  │ DATA     │ POR       │
│ R00 │ Emissão inicial            │          │           │
├────────────┬─────────────────────────────────────────────┤
│            │ OBRA                                        │
│  LOGOTIPO  │ CLIENTE                                     │
│            │ ENDEREÇO                                    │
├────────────┴─────────────────────────────────────────────┤
│ DISCIPLINA                                               │
│ CONTEÚDO                                                 │
├────────────────────────────┬──────────────┬──────────────┤
│ RESPONSÁVEL TÉCNICO        │ CREA/CAU     │ ART/RRT      │
├──────────────┬─────────────┼──────────────┼──────────────┤
│ DESENHO      │ VERIFICAÇÃO │ APROVAÇÃO    │ DATA         │
├──────────────┴───────┬─────┴────┬─────────┼──────────────┤
│ ESCALA               │ FORMATO  │ REVISÃO │ PRANCHA 01/05│
└──────────────────────┴──────────┴─────────┴──────────────┘
```

| Campos | Como são preenchidos |
|---|---|
| Obra, cliente, endereço, disciplina, responsável, CREA/CAU, ART/RRT, desenho, verificação, aprovação, data, logotipo | **Uma vez no projeto**; valem para todas as pranchas. Data começa com a do dia em que o projeto ganha a primeira prancha |
| Conteúdo | Por prancha; sugerido pelos títulos das janelas, editável |
| Escala | Automático: a das janelas; se forem diferentes, «indicada»; sem planta, «sem escala» |
| Formato e prancha | Automáticos |
| Tabela de revisões e revisão | Você acrescenta linhas; o campo «Revisão» mostra a última; a tabela cresce para cima |

- Você pode **renomear, ocultar e acrescentar campos**.
- O **logotipo** (PNG ou JPG) fica guardado dentro do projeto. Sem logotipo, os campos ocupam o espaço dele.
- Texto comprido **diminui** até um tamanho mínimo; se ainda não couber, a tela e a exportação avisam qual campo.
- Em folha menor que o carimbo (A5), ele é reduzido por inteiro, com aviso.
- Uma prancha pode ficar sem carimbo.

### 4.4 Aviso de prévia

Toda prancha e todo PDF levam, fora do carimbo, a linha **«PRÉVIA — parte elétrica incompleta. Não usar para obra.»** Nesta fase do programa ela **não pode ser desligada (minha decisão)**.

### 4.5 PDF

- **Vetorial**, com texto de verdade, na medida exata do papel. A escala vale imprimindo em **100%** (sem «ajustar à página»).
- Uma prancha, algumas ou todas em um único arquivo.
- A tela e o PDF usam o mesmo desenho: o que se vê é o que sai, menos os contornos das janelas e os avisos de tela.
- Para imprimir em papel, abra o PDF no seu leitor.

## 5. Tabelas e conjunto automático (etapa 2)

- **Janelas novas:** quadro de cargas (um por quadro), **diagrama unifilar** (desenhado em linhas), legenda dos símbolos usados, notas gerais, lista de materiais, relação de cabos, lista de avisos e **textos livres**.
- Elas acompanham o projeto. Uma tabela que não cabe continua em outra janela ou prancha.
- Circuito **INVÁLIDO** sai marcado como inválido, e a **capacidade de interrupção** sai como **não verificada**.
- **Notas gerais:** o texto inicial é meu e totalmente editável. Ele só repete os critérios que o programa de fato usa e diz que a norma **não foi conferida**.
- **Gerar conjunto:** uma planta por disciplina usada e por pavimento, depois quadros com unifilar, legenda com notas e materiais. Gerar de novo **acrescenta o que falta** e não apaga o que você ajustou; substituir pede confirmação.

## 6. Carimbo importado, isométrica e DXF (etapa 3)

- **Importar carimbo** de **DXF ou DWG** de qualquer tamanho, como no plugin de tubulação: você escolhe a largura na folha e entre preto ou as cores do arquivo. Marcações como `{OBRA}`, `{CLIENTE}`, `{ESCALA}` e `{PRANCHA}` são trocadas pelos campos. Também aceita imagem, sem campos.
- **DWG:** o programa usa o conversor que já vem no IngeTrazo instalado neste computador ou o ODA File Converter, se houver. Sem nenhum deles, pede que você salve como DXF. **Nada é baixado nem incluído no instalador (minha decisão).** Em outro computador sem esses programas, só o DXF funciona. Pode haver versões de DWG que o conversor não leia.
- **Modelos de carimbo:** salvar o seu, com logotipo e dados do responsável, para usar em outros projetos. Ficam no seu computador.
- **Janela isométrica:** desenho em linhas das paredes, dos pontos na altura deles e dos eletrodutos. **Linhas escondidas não são removidas** e não há sombreamento; a vista 3D continua fora **(minha decisão)**.
- **Exportar DXF** da prancha.

## 7. Arquivos

As pranchas ficam **dentro do projeto**, e **Desfazer e Refazer** valem para elas. Nos plugins isso não acontecia.

O formato do arquivo passa da versão 6 para a 7. Projetos antigos abrem normalmente. **Um projeto salvo na 0.2.0a11 não abre na versão anterior:** trabalhe numa cópia ao testar.

## 8. Aceitação

**Etapa 1**
1. Num PDF de A4 a A0 e num formato personalizado, a página sai na medida pedida, e uma parede de 3 m em 1:50 mede 60 mm.
2. Duas janelas na mesma prancha, de disciplinas e escalas diferentes, mostram cada uma as suas camadas; o carimbo indica «indicada».
3. Os contornos tracejados e os avisos de tela não aparecem no PDF; marcando «imprimir contorno», aquele aparece.
4. Mudar o projeto muda a janela sem nenhum comando; Desfazer vale para o projeto e para a prancha.
5. Os dados do projeto preenchidos uma vez aparecem em todas as pranchas; a numeração acompanha a ordem; a revisão nova aparece na tabela e no campo.
6. Um texto longo demais gera aviso em vez de ser cortado.
7. Todo PDF traz o aviso de prévia.
8. Salvar, fechar e reabrir mantém as pranchas e o logotipo; o projeto de teste de três ambientes abre com os mesmos circuitos, cabos e lista de materiais.

**Etapa 2**
1. O conjunto gerado no projeto de três ambientes traz plantas, quadro de cargas, unifilar, legenda, notas e materiais, com os mesmos valores das telas do programa.
2. Mudar um circuito muda o quadro e o unifilar na prancha.
3. Um circuito inválido sai marcado; gerar o conjunto de novo não apaga ajustes.

**Etapa 3**
1. Um carimbo DXF de teste é importado na largura pedida, com as marcações preenchidas, e um DWG é convertido neste computador.
2. Um modelo salvo é aplicado em outro projeto.
3. A isométrica mostra os pontos nas alturas certas; o DXF exportado abre com as medidas corretas.
4. Um arquivo de carimbo danificado ou grande demais é recusado sem alterar a prancha.

## 9. A cargo de quem constrói

Organização do código, formato interno das pranchas no arquivo, desenho do norte, da escala gráfica e dos ícones, tamanhos de letra e espessuras de linha (mostrados a você na conferência) e textos de ajuda.
