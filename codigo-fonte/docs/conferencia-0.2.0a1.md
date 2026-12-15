# EletricaBIM 0.2.0a1 (prévia): o que conferir

Instalada por cima da 0.1.1 em 26/11/2026. **É uma prévia da 0.2.0: a parte elétrica está incompleta. Não use para obra nem para aprovar projeto.**

**Antes de começar:** use cópias dos seus projetos. Um arquivo salvo nesta versão não abre mais na 0.1.1; ao salvar por cima, a versão anterior fica no `.bak`. Abrir sem salvar não altera o arquivo.

## O que há de novo

Aba **Circuitos**. O painel abre pelo botão **Painel** (ou por qualquer outro botão da aba) e aparece embaixo da planta.

- **Auto-circuitar** ou **Atribuir à seleção** criam os circuitos.
- Selecione uma ou várias linhas para editar todas de uma vez. Os pontos do circuito ficam destacados na planta.
- **Testar selecionado(s)** e **Testar todos**.
- **Quadro…** (subquadro e alimentador) e **Parâmetros…** (rede, esquema, cabos e fatores de demanda).

## Parcial ou ainda não existe

| Item | Situação |
|---|---|
| Teste de circuito | Só o cálculo. **Continuidade até o quadro não é verificada** |
| Eletrodutos e fiação (manual e automática), terra desenhado trecho a trecho | Não existem. O PE é dimensionado, mas não há fiação |
| Painel único de avisos e relação de cabos | Não existem. Os avisos aparecem em "Testar todos" e nas dicas da tabela |
| Comprimento dos circuitos | Estimado pela posição dos pontos quando você não informa. O estimado é avisado |
| Ramal de entrada, aterramento, SPDA, simulação, gerenciador de dados | Não existem |
| Vista 3D, cortes, pranchas, relatórios e exportação | Não existem |
| Arquitetura ampliada e biblioteca nova | Não existem |

## Situação das tabelas e normas

| Fonte | Situação no programa |
|---|---|
| Cabos, correções, disjuntores, DR, queda de tensão | **"Referência"**: copiadas do plugin, não conferidas com nenhuma norma |
| Regras de DR, seções mínimas, PE, queda máxima | Do plugin e de decisões do projeto. **Não conferidas** no texto da NBR 5410 |
| NBR 5410 | **Não consultada.** Falta a edição que você usa |
| Fatores de demanda | Nenhum valor de norma. Começam "não definidos" (1,00). O que você preencher sai "não verificável" |
| Light RECON-BT 2026 | Lida em parte. O método de demanda da **entrada não está programado** |
| Enel 1569, versão 02 | Lida em parte. Nenhum valor usado |
| Enel Rio, instrução 263 (2018) | **Cancelada**, segundo a tabela de revisões da Enel 1569. **Não é usada** |
| Símbolos (estilo NBR 5444) e catálogo | Não conferidos |
| Capacidade de interrupção e curto-circuito | **Não verificados**, com aviso obrigatório |
| Limite de 10% para o aviso de desequilíbrio | Critério proposto por mim, ajustável. Não é de norma |

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Abrir o programa e ler o título da janela | "0.2.0a1 (prévia: parte elétrica incompleta)" |
| 2 | Abrir uma **cópia** de um projeto seu feito na 0.1.x | Paredes e pontos como antes, sem circuitos cadastrados |
| 3 | Com tomadas e luzes lançadas, aba Circuitos ▸ Auto-circuitar | Circuitos separados por iluminação, uso geral e específicos, com fases distribuídas |
| 4 | Num projeto novo, cadastrar os seis circuitos da seção 9 do documento, informando os comprimentos e usando um quadro bifásico | In 10, 16, 16, 10, 25, 10 A; seções 1,5; 2,5; 2,5; 2,5; 4; 2,5 mm²; geral 63 A com fatores não definidos |
| 5 | Pôr um ponto num ambiente nomeado como banheiro | O circuito passa a exigir DR |
| 6 | Num circuito com DR obrigatório, escolher "não" | Fica INVÁLIDO, e o quadro também |
| 7 | Selecionar dois circuitos, mudar um campo e desfazer (`u`) | Os dois mudam e voltam juntos |
| 8 | Quadro… ▸ QD-2 alimentado pelo QD-1, 25 m; passar C3 e C4 para ele; em Parâmetros, fatores de **teste** 0,8 para iluminação e uso geral e 1 para específicos | Geral do QD-1 50 A; alimentador de 4 mm², queda acumulada 4,87% |
| 9 | Testar todos | Lista todos os avisos, inclusive "capacidade de interrupção NÃO VERIFICADA" |
| 10 | Salvar, fechar e reabrir a cópia | Circuitos, quadros e parâmetros preservados |

Os valores dos itens 4 e 8 vêm das tabelas de referência: **confira-os também com o seu cálculo ou com a norma.** Os fatores 0,8 não são de norma.

Para voltar à versão anterior, rode `instalador\saida\EletricaBIM-0.1.1-instalador.exe`. Ela não abre arquivos salvos pela 0.2.0a1; use o `.bak` ou a sua cópia. Essa volta não foi testada.
