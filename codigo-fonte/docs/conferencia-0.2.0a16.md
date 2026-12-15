# EletricaBIM 0.2.0a16 (prévia): o que conferir

**A parte elétrica continua incompleta. Não use para obra. A estrutura é só desenho: nada é calculado nem dimensionado, e as medidas iniciais não vêm de norma.**

Junta tudo o que veio depois da 0.2.0a13: elevações (a14), lançamento sem criar peças (a15), edição de portas, pilares, sapatas, vigas, lajes, fachadas, cortes, «Dividir caixa» e as falhas que estavam adiadas.

O formato do arquivo passa à versão **10**. Um projeto salvo aqui **não abre nas versões anteriores**. Guarde uma cópia antes de salvar por cima.

## O que há de novo

- **Elevações:** em **Vistas**, «Elevação de parede» (clique do lado que quer ver) ou «Elevações do ambiente».
- **Fachadas:** o botão **Fachadas** cria Frente, Fundos, Esquerda e Direita. No painel dá para escolher outro ângulo.
- **Corte:** botão **Corte** e três cliques na planta: começo da linha, fim da linha e o lado que se olha (na distância até onde quer ver). A linha sai na planta com a letra. No painel: alcance, «Olhar para o outro lado» e «Traçar a linha de novo».
- **Lançamento:** o «Lançar automático» não cria ponto de luz nem caixa. Se uma caixa passa do limite, ele liga tudo e avisa.
- **Dividir caixa** (aba Eletrodutos ou comando `dc`): clique onde quer a caixa nova e marque os eletrodutos que passam para ela.
- **Portas:** **Espelhar ↔** e **Espelhar ↕**, como se vê na planta. Copiar uma porta cria o **reflexo dela, como num espelho**; o resto você muda na edição.
- **Estrutura** (aba Arquitetura): **Pilar**, **Viga**, **Laje** e **Sapata**.
  - Viga: dois cliques, em sequência até Esc. Topo vazio = no pé-direito.
  - Laje: clique os cantos (Enter ou clique no primeiro fecha), ou troque na barra para «Um clique no cômodo».
  - Para corrigir, arraste a ponta da viga ou o canto da laje, ou use o painel.
  - Há duas plantas novas, **Estrutura** e **Fundações**. No isométrico, as camadas **Lajes** e **Fundações** começam desligadas.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Copiar uma porta para a parede oposta, longe | Reflexo: dobradiça do mesmo lado e folha para dentro |
| 2 | Lançar um cômodo com muitos circuitos numa luz só | Tudo ligado, aviso e pedido para dividir a caixa |
| 3 | «Dividir caixa», marcar parte dos eletrodutos | Caixa nova onde clicou, só com os marcados e a ligação entre as duas |
| 4 | «Lançar automático» de novo | A caixa nova continua; nenhum ponto de luz aparece |
| 5 | Viga de 3 m, planta de Estrutura em PDF 1:50 | 60 mm no papel, com nome e seção |
| 6 | Laje com um clique num cômodo de 9 m² | Área de 9,00 m² no painel |
| 7 | Fachadas de uma casa com portas e janelas | Cada vão no lugar; não se vê o interior |
| 8 | Corte passando por uma janela | Parede cortada preenchida, vão aberto |
| 9 | Duplicar um corte | A cópia ganha outra letra |
| 10 | Elevação da parede do quadro | Anotações sem se cobrir |

## Limites e cuidados

**Desenhos**
- Com três ou mais eletrodutos subindo juntos na elevação, a folha **não mostra qual anotação é de qual linha**.
- A **fachada** mostra só o que fica fora dos cômodos, com portas e janelas só em contorno, sem eletrodutos.
- O **corte** vai só até as pontas da linha, não anota condutores e não desenha terreno nem hachura de material. Sapatas aparecem abaixo da linha do piso.
- A linha de corte some junto com a camada **Eixos** e não se arrasta na planta.
- Paredes em **camada criada por você** só aparecem em fachada, corte e isométrico depois de ligar a camada na vista.
- No isométrico, viga e pilar que se cruzam mostram as duas bordas no encontro.

**Estrutura**
- Viga e pilar não são recortados um pelo outro; viga reta e laje sem abertura.
- A laje copiada de um cômodo **não acompanha** as paredes depois.
- Viga em sequência desenhada pela face não ajusta o canto entre os trechos.
- Na planta, com as camadas ligadas, clicar na **face** da parede pega a viga ou a laje; no meio, a parede.
- A estrutura não entra na lista de materiais, e o programa não avisa eletroduto atravessando viga ou pilar.

**Elétrica**
- Depois de dividir uma caixa, um novo lançamento pode lotá-la de novo (ele avisa).
- Eletrodutos sem circuito ou alimentador só passam para a caixa nova **todos juntos**.
- Interruptor inteligente no cômodo: a luz sem interruptor ligado gera o lembrete «confira se é ele que a comanda».
- Catálogo editado por você: as opções e faixas de fábrica que você tenha retirado **voltam a aparecer**.

**Não feito**
- Aviso de módulos que não cabem na caixa: não há capacidade de caixa cadastrada.
- Em projeto anterior à a4, vértice ou descida mexidos à mão seguem o comportamento antigo.
- A arandela ao lado do interruptor pode ser ligada pela laje.
- A página do PDF é arredondada em cerca de 0,2 mm; a escala do desenho não muda.
