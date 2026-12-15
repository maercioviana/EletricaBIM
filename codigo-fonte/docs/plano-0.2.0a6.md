# EletricaBIM 0.2.0a6, caixas de teto extras: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o lançamento automático não deixa caixa de teto passar do limite de eletrodutos, criando caixas extras quando preciso.

**Architecture:** o limite vira uma capacidade que o crescimento da árvore respeita (`modelo/automatico.py`). Um laço por pavimento lança, vê o que não coube, acrescenta uma caixa no cômodo apertado e lança de novo. A posição das caixas extras fica num módulo próprio.

**Tech Stack:** Python 3.13, Shapely, PySide6, pytest. Nada novo.

**Spec:** `docs/2026-11-27-caixas-lotadas-projeto.md` (aprovada; A20). Se o plano divergir dela, vale a especificação.

## Global Constraints

- Limite: `Config.max_eletrodutos_caixa`, padrão **6**, aceita de **4 a 16**; critério de projeto, não é valor de norma.
- Contam todos os eletrodutos da caixa, de qualquer circuito ou tipo, inclusive manuais. O quadro não conta.
- Caixa extra: `caixa_passagem` automática, `local="teto"`, modelo "Octogonal 4x4", mesmo cômodo, a pelo menos **0,50 m** de caixas e paredes quando couber.
- "Nenhum ponto fica sem ligação para cumprir o limite."
- Um circuito por eletroduto; uma saída por circuito no quadro; arandela só fim; mesmas entradas, mesmo resultado.
- 20 circuitos e 150 pontos em até **10 s**. **Se as caixas extras impedirem, parar e informar.**
- Sem git. Suíte inteira com código 0 ao fim de cada tarefa: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests` (inicial: 475). Nenhum download.

## Review Focus

1. Cômodo pequeno onde não cabe outra caixa a 0,50 m: lança assim mesmo, avisa, não entra em laço sem fim. Teste na tarefa 2.
2. Um único circuito com mais pontos descendo da mesma caixa do que o limite: divide entre duas caixas ligadas, sem anel. Teste na tarefa 2.
3. Caixa já lotada só com trechos manuais: nada manual muda, fica o aviso, e o automático não acrescenta trecho nela se houver outro caminho. Teste na tarefa 2.
4. Ponto fora de qualquer ambiente (cômodo externo): sem exceção. Teste na tarefa 2.
5. Lançar de novo depois de ter criado caixas extras: não acumula caixas. Teste na tarefa 2.

---

### Task 0: cópia de segurança

- [ ] Copiar `eletricabim`, `tests`, `pyproject.toml` e `README.md` para `backup-versoes\0.2.0a5\` (se existir, parar). Ledger em `backup-versoes\progresso-0.2.0a6.md`.

### Task 1: limite validado

**Files:** Modify `calculo/circuitos.py` (`Config.__post_init__`), `interface/painel_circuitos.py` (rótulo), `calculo/fiacao.py` (texto do aviso). Test `tests/test_caixas_lotadas.py` (novo).

**Interfaces — Produces:** `Config(max_eletrodutos_caixa=n)` levanta `ErroCalculo` fora de 4..16. O rótulo do campo passa a "Máximo de eletrodutos por caixa de teto (4 a 16) — critério de projeto".

- [ ] Testes `test_limite_fora_de_4_a_16_e_recusado` (parametrizado em 0, 3, 17) e `test_limites_4_e_16_sao_aceitos`. Ver falhar, implementar. Um projeto salvo com valor fora da faixa deve abrir; o cálculo mostra a mensagem já existente de `ErroCalculo` (teste: `ebim.abrir` não levanta).

### Task 2: capacidade e caixas extras no automático

**Files:** Create `modelo/vagas.py`. Modify `modelo/automatico.py`. Test `tests/test_caixas_lotadas.py`.

**Interfaces — Produces:**
- `vagas.entradas(p) -> Counter[str]`: eletrodutos por elemento (todos os tipos, quadro excluído).
- `vagas.posicao_extra(p, cat, pav, comodo, perto_de: tuple, alvos: list[tuple]) -> tuple | None`: ponto no cômodo (`comodo` = polígono Shapely ou `None` para o externo) a ≥ 0,50 m de toda caixa de teto e das paredes; entre os candidatos numa grade de 0,25 m, o de menor `dist(perto_de) + média das distâncias aos alvos`; empate por (x, y). `None` se não couber.
- `ed.lancar_automatico` mantém a assinatura. Aviso novo na lista de retorno quando sobrar caixa acima do limite.

Algoritmo:
1. **Capacidade no crescimento** (`_Circuito._via`): aresta proibida se uma ponta de teto não tiver vaga. Entrar numa caixa que é só passagem exige **2** vagas (entrada e saída). Vagas = limite − eletrodutos já criados − arestas provisórias da árvore.
2. **Reserva da luminária:** enquanto o circuito dono de um ponto de luz não foi lançado, os outros enxergam nele 2 vagas a menos.
3. **Laço por pavimento:** lançar todos os circuitos; se algum ponto ficou sem caminho por falta de vaga, desfazer o pavimento, criar uma caixa extra com `posicao_extra` junto da caixa cheia mais pedida (cômodo dela) e repetir. No máximo 12 caixas extras por cômodo; parar também quando `posicao_extra` devolver `None`.
4. **Último recurso:** se o laço parar com ponto sem caminho, lançar esse ponto sem capacidade e avisar: "<caixa>: acima do limite de N eletrodutos; não coube outra caixa neste cômodo."
5. Revisão e reescolha de curvas respeitam a capacidade; caixas extras sem uso saem no fim.

- [ ] Testes, primeiro vermelhos. Cena `tres_ambientes(obra)` igual à do projeto de teste (coordenadas em `projetos-teste/casa-3-ambientes/casa-3-ambientes.ebim`; copiar como fixture, sem ler o arquivo).
  - `test_tres_ambientes_nenhuma_caixa_passa_de_6`: `max(vagas.entradas(p)[caixa de teto]) <= 6`; 4 circuitos com continuidade; `avisos == []`; sem `caixa-cheia`.
  - `test_regras_continuam`: um circuito por trecho; uma saída por circuito; `regras.problemas` vazio em todos.
  - `test_caixas_extras_no_comodo_e_afastadas`: cada automática a ≥ 0,50 m de outra caixa de teto e das faces de parede, e dentro de um cômodo.
  - `test_limite_8_nao_cria_mais_caixas_que_6`.
  - `test_lancar_duas_vezes_igual_e_sem_acumular` (Review Focus 5).
  - `test_manual_nao_muda` e `test_lotada_so_com_manuais_avisa` (Review Focus 3).
  - `test_um_circuito_com_mais_descidas_que_o_limite`: 8 tomadas de C1 numa sala com uma luz → duas ou mais caixas, sem `anel` (Review Focus 2).
  - `test_comodo_pequeno_lanca_e_avisa`: cômodo de 1,2 × 1,2 m, 6 circuitos; todos ligados e há aviso; termina em menos de 10 s (Review Focus 1).
  - `test_ponto_fora_de_ambiente_nao_quebra` (Review Focus 4).
- [ ] Suíte inteira, inclusive `test_automatico.py`. **A cena de aceitação antiga pode ganhar cruzamento; se `test_item_5_cena_sem_cruzamentos` falhar, não afrouxar o teste em silêncio: registrar o número no ledger e informar o usuário** (a especificação permite cruzamento por causa do limite).
- [ ] Medir o teste grande. Se passar de 10 s, tentar reduzir sem mudar regra; se não der, parar e informar.

### Task 3: conferência e versão 0.2.0a6

**Files:** versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`; Create `docs/conferencia-0.2.0a6.md`.

- [ ] Numa cópia em memória do projeto de teste, comparar antes e depois: entradas por caixa, número de caixas, metros de eletroduto, metros de cabo, cruzamentos. Colocar a tabela na conferência.
- [ ] Captura da tela (plataforma `windows`) do projeto de teste relançado, e olhar: caixas dentro dos cômodos, curvas legíveis.
- [ ] `construir.py` → instalador `0.2.0a6`. **Instalar só com o pedido do usuário.**
