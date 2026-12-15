# Versão 0.2.0, parte elétrica: plano

**Especificação:** documento de projeto, seções 5 (fase 2), 6, 7, 7A, 9, 14 (A14 e A15), 15 e 16. Execução nesta sessão, testes antes do código. A versão instalada continua sendo a 0.1.1 até a 0.2.0 ficar completa.

## Etapas

| # | Etapa | Entrega testável | Depende de você |
|---|---|---|---|
| 1 | Núcleo de cálculo: circuitos, DR, demanda, hierarquia, alimentadores, queda acumulada, desequilíbrio e avisos | Casos da seção 9 calculados em teste | Validar os valores de referência |
| 2 | Circuitos e quadros no projeto (salvar, desfazer) e aba Circuitos, com edição em lote e teste geral e individual | Cadastrar os seis circuitos na tela | |
| 3 | Eletrodutos: automáticos e manuais, com edição trecho a trecho | Continuidade até o quadro | |
| 4 | Fiação: comandos, retornos, PE em toda a extensão, automática e manual, com edição | Os dois casos da seção 9 | Validar a fiação de referência |
| 5 | Painel de avisos e relação de cabos | Soma conferida à mão | |
| 6 | Tabelas de demanda da Enel e da Light | Valores com item e página da fonte | Documentos e qual Enel |
| 7 | Ramal de entrada, aterramento, SPDA, simulação e gerenciador de dados | Lista de conferência da fase 2 | Documentos das concessionárias, para o ramal |
| 8 | Instalador 0.2.0 e parada para o seu teste | Ciclo do instalador | |

A vista 3D, antes prevista nesta fase, passa para a 0.3.0, junto com os modos de vista e os cortes.

## Situação em 26/11/2026

**Etapa 1 programada e testada** (44 testes novos; 288 no total, com código 0). Ela ainda não aparece no programa: a versão instalada é a 0.1.1. Os testes e o código foram escritos antes da primeira execução, então não os vi falhar. Em compensação, 16 sabotagens de regras numa cópia do código foram todas detectadas, e a cópia sem sabotagem passou. Os valores esperados vêm das tabelas de referência.

**Etapa 2 programada e testada** (circuitos e quadros no projeto, aba e painel Circuitos). 317 testes no total, com código 0 em 10 execuções, e a tela conferida com os seis circuitos. A versão instalada continua a 0.1.1: a 0.2.0 só será empacotada completa. Arquivos salvos pela versão em desenvolvimento têm formato 2, que a 0.1.1 recusa; os da 0.1.x abrem na nova.

Na etapa 2, o teste de um circuito confere só o cálculo. **A continuidade depende dos eletrodutos (etapa 3).** O gerenciador de dados dos pontos continua na etapa 7; a edição em lote de circuitos já funciona.

**Prévia 0.2.0a1 instalada a pedido** ("reinstale para atualizar"), por cima da 0.1.1, com as etapas 1 e 2. Conferência em `conferencia-0.2.0a1.md`. A parada de teste da 0.2.0 completa continua valendo.

## Etapa 1

Arquivos: `eletricabim/calculo/{__init__,tabelas,circuitos,quadros}.py`, `eletricabim/dados/tabelas.json`, `tests/test_calculo.py`. Sem Qt.

- `Config`, `Circuito`, `Quadro`, `TabelaDemanda`, `Aviso`.
- `dimensionar_circuito(circuito, config, tabelas) -> ResultadoCircuito` (C1 a C3 e C5 a C10).
- `calcular(quadros, circuitos, config, demanda) -> ResultadoProjeto` (C4, C8, C9, C11, C12, seção 7 e 7A).
- Testes: os seis circuitos; os três casos de geral; QD-2 com 25 m escolhendo 4 mm² e inválido com 2,5 mm²; C11; TT; DR individual, compartilhado, desligado e herdado do ambiente; sem solução; desequilíbrio; fator não definido ou inválido; ciclo na hierarquia; sistema 220/380 V.

## Situação em 27/11/2026

O programa já tinha, na 0.2.0a2, parte das etapas 3 a 5 (eletrodutos, fiação, avisos e relação de cabos). A 0.2.0a3 corrige defeitos delas (`plano-0.2.0a3.md`, `conferencia-0.2.0a3.md`). Não reconferi se essas etapas estão completas. Faltam as etapas 6 a 8.

## 27/11/2026: 0.2.0a4

Nova distribuição de eletrodutos (A19, `2026-11-27-eletrodutos-projeto.md` e `plano-0.2.0a4.md`; conferência em `conferencia-0.2.0a4.md`). Próximas frentes, nesta ordem: teste e análise de circuitos; arquitetura. As etapas 6 e 7 continuam pendentes.

27/11/2026: 0.2.0a5, correções do projeto de teste (`conferencia-0.2.0a5.md`).

27/11/2026: 0.2.0a6, caixas de teto extras (A20, `conferencia-0.2.0a6.md`).
