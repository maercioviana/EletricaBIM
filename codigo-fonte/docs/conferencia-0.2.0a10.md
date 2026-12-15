# EletricaBIM 0.2.0a10 (prévia): o que conferir

Biblioteca, etapa 1: paleta nova em todas as abas e pontos novos de **Tomadas, Comandos e Iluminação** (proposta `2026-11-27-biblioteca-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

**Antes de testar:** trabalhe numa **cópia** dos seus projetos. O formato do arquivo não mudou, mas um projeto com pontos novos aberto na versão anterior mostra esses pontos como **«tipo ausente»**.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Nas abas Tomadas, Comandos e Iluminação, lançar itens e ver a lista de materiais | Opções já preenchidas; ícone e símbolo próprios; peças na lista, sem linha «sem composição» |
| 2 | Buscar `chuveiro` e `emergencia` estando em qualquer aba; marcar um favorito (botão direito); fechar e reabrir | A busca acha nas outras abas, sem ligar para acento; favoritos e recentes continuam |
| 3 | Configurar um ponto e usar **Salvar como item da paleta…** nas propriedades; depois remover pelo botão direito | O item aparece em «Meus itens» da aba dele |
| 4 | Conjunto interruptor + tomada, com a luz no mesmo circuito e em outro | Condutores corretos nos dois casos |
| 5 | Sensor, fotocélula, minuteria; pulsador, campainha; luminária de emergência | Os três primeiros levam neutro; pulsador e campainha avisam **fiação não calculada**; a emergência não avisa «luz sem comando» |
| 6 | Vários pontos de força e «Auto-circuitar» | Um circuito para cada um |
| 7 | Abrir cópia do projeto de três ambientes | Mesmos circuitos, cabos e lista (conferido automaticamente: 58 linhas iguais) |

**Recentes:** o item usado só sobe para «Recentes» quando você troca de aba ou limpa a busca, para os itens não saírem de baixo do mouse.

## Itens da paleta

| Aba › grupo | Itens |
|---|---|
| Tomadas › Uso geral | Simples, dupla e tripla 10 A; simples e dupla 20 A; tripla em caixa 4x4; média simples e dupla; alta |
| Tomadas › Aparelhos | Geladeira, lavadora, lava-louça, micro-ondas, forno elétrico |
| Tomadas › Especiais | Com USB; de piso; externa com tampa |
| Tomadas › Pontos de força | Chuveiro, torneira elétrica, cooktop, aquecedor, ar-condicionado, bomba, portão |
| Comandos › Interruptores | Simples e paralelo de 1, 2 e 3 teclas; intermediário; dimmer |
| Comandos › Conjuntos | 1 tecla + tomada; 2 teclas + tomada; paralelo + tomada |
| Comandos › Automáticos | Sensor de presença (parede e teto); fotocélula; minuteria |
| Comandos › Outros | Pulsador; campainha; interruptor inteligente; controle de ventilador |
| Iluminação › Teto | Ponto de luz, plafon, lustre, pendente, spot embutido, tubular LED, trilho, fita LED, painel LED (embutir e sobrepor) |
| Iluminação › Parede | Arandela interna e externa; balizador; fita LED |
| Iluminação › Externa e piso | Refletor; poste de jardim; luminária de piso |
| Iluminação › Especiais | Ventilador de teto com e sem luz; luminária de emergência |

As outras cinco abas já usam a paleta nova, com os pontos que já tinham.

## Potências e alturas iniciais: confira uma a uma

**São valores meus de partida. Não vêm de norma nem de fabricante.** Todos aparecem nas propriedades do ponto e podem ser mudados.

| Item | VA | Tensão | Altura (m) | Caixa | Tomada ou saída |
|---|---|---|---|---|---|
| Geladeira | 300 | 127 V | 1,10 | 4x2 | Tomada 10 A |
| Lavadora | 1000 | 127 V | 1,10 | 4x2 | Tomada 10 A |
| Lava-louça | 1500 | 127 V | 1,10 | 4x2 | Tomada 20 A |
| Micro-ondas | 1500 | 127 V | 1,10 | 4x2 | Tomada 20 A |
| Forno elétrico | 2000 | 127 V | 1,10 | 4x2 | Tomada 20 A |
| Chuveiro | 5500 | 220 V | 2,20 | 4x2 | Saída de fio |
| Torneira elétrica | 5500 | 220 V | 1,10 | 4x2 | Saída de fio |
| Cooktop | 6000 | 220 V | 1,00 | 4x4 | Saída de fio |
| Aquecedor | 3000 | 220 V | 1,80 | 4x4 | Saída de fio |
| Ar-condicionado | 1500 | 220 V | 2,20 | 4x4 | Saída de fio |
| Bomba | 750 | 127 V | 0,30 | 4x2 | Saída de fio |
| Portão | 500 | 127 V | 0,50 | 4x2 | Saída de fio |

O módulo de 20 A foi escolhido quando o valor inicial dividido por 127 V passa de 10 A. É uma conta minha, não uma regra de norma. Se você mudar a potência, **confira o módulo**: ele não muda sozinho.

Também: conjunto interruptor + tomada, 100 VA na tomada; ventilador de teto, 100 VA; luminária de emergência, 9 VA.

**Luminárias:** os itens de teto vêm com 100 VA. Os de parede e os externos vêm com **9 VA, inclusive refletor, poste de jardim e luminária de piso**, porque partem da arandela. Ponha a potência real antes de conferir cargas.

## Peças de cada ponto novo (genéricas, sem código nem fabricante)

| Ponto | Peças na lista |
|---|---|
| Ponto de força | Caixa 4x2 ou 4x4; suporte e placa com saída de fio; conector para ligação direta. **O aparelho não entra** |
| Interruptor com tomada | Caixa; suporte e placa; módulo(s) de interruptor; módulo(s) de tomada |
| Sensor de presença de parede | Caixa 4x2; sensor |
| Sensor de presença de teto | Caixa octogonal 4x4; sensor |
| Fotocélula | Caixa 4x2; fotocélula |
| Campainha | Caixa 4x2; campainha |
| Minuteria, pulsador, interruptor inteligente, controle de ventilador | Caixa 4x2; suporte e placa; o aparelho (o interruptor inteligente sai como «modelo a especificar») |
| Ventilador de teto | Caixa octogonal reforçada; ventilador com ou sem luminária (modelo a especificar) |
| Luminária de emergência | Caixa 4x2; luminária de emergência |
| Tomada com USB | A tomada normal mais um módulo carregador USB |
| Tomada de piso ou externa | No lugar do suporte e placa, a tampa própria |

Sensor de parede, fotocélula e campainha saem **sem placa à parte**. Confira se é assim que você compra.

## Se você tinha mudado o catálogo ou as composições

- Tipos de ponto que **você** pôs no seu catálogo aparecem na aba deles, no grupo «Outros».
- Se você editou a composição de uma peça e usa uma opção nova (por exemplo, tomada de piso ou com USB), a lista avisa **«a sua composição não prevê»**. Ajuste a composição ou use «Restaurar a de fábrica».
- Quem tem um **catálogo próprio copiado da 0.2.0a9** continua, na arandela, com a altura mínima de 0,50 m e sem as opções novas.

## Limites conhecidos

- Os símbolos são meus, desenhados em código, e **não foram conferidos com a NBR 5444**.
- **Pulsador, campainha, interruptor inteligente e controle de ventilador não têm a fiação calculada.** Os cabos deles faltam na relação.
- Com controle de ventilador ou interruptor inteligente no lugar do interruptor, o aviso **«luz sem comando»** aparece mesmo assim.
- O ventilador de teto conta **um só retorno**. Ventilador com luz e velocidade separadas pede mais fios.
- Tomada de piso, poste de jardim e luminária de piso são alimentados **pelo caminho da parede**; o trajeto pelo piso e a metragem dele não são calculados.
- Cada spot conta **uma caixa**. A caixa do ventilador pode servir de passagem: confira a ocupação.
- As propriedades aceitam combinações que **não cabem na caixa** (3 teclas + 2 tomadas em 4x2; 3 tomadas + USB; 3 tomadas de piso numa tampa).
- O ponto de força oferece 380 V. Em projeto 220/380 V, os itens de 127 V dão **tensão incompatível**.
- A busca olha só o nome, o grupo e a aba.
- Um número escrito errado à mão no arquivo de preferências da paleta (`paleta.json`) pode fazer o clique falhar. Se o arquivo tiver outro erro, o programa avisa ao abrir e não grava por cima.
- O número interno de um item seu removido é reaproveitado.
- Linhas de produtos e planilhas são a etapa 2 (0.2.0a11). Pontos novos das outras abas são a etapa 3 (0.2.0a12).

## Cartas aos fabricantes

Estão em `docs\cartas\`. Complete os campos entre colchetes e envie, se quiser. **Eu não enviei nada.**
