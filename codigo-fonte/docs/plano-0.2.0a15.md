# Lançamento sem criar peças (0.2.0a15) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o «Lançar automático» cria só eletrodutos; o que faltar vira aviso que diz onde.

**Architecture:** em `modelo/automatico.py` saem os três pontos que criam caixa (caixa por cômodo, caixa extra, divisão de trecho longo). A árvore, as curvas, a revisão de cruzamentos e o último recurso acima do limite continuam. Os avisos passam a ser montados no fim do lançamento.

**Tech Stack:** Python 3.13, Shapely, PySide6, pytest. **Nenhum download.**

**Spec:** `docs/2026-11-28-caixas-estrutura-projeto.md` (A27), seção 4.

**Medido antes de escrever** (simulação em cópia do projeto de três ambientes, sem mudar o programa):

| | Hoje | Sem criar |
|---|---|---|
| Caixas automáticas | 2 | 0 |
| Eletrodutos | 26 (88,7 m) | 24 (88,8 m) |
| Cruzamentos | 4 | 2 |
| Caixas acima de 6 | nenhuma | duas luzes, com 10 e 9 |
| Pontos sem ligação | nenhum | nenhum |

## Global Constraints

- Depois do lançamento, **nenhum elemento a mais** que antes. A única remoção é a de caixa `automatico=True` sem nenhum eletroduto.
- Continuam: um circuito por eletroduto, uma saída por circuito no quadro, curvas, arandela como fim de linha, trecho manual intocado, mesmo resultado em duas execuções.
- Antes de lotar, aproveita caixa do usuário com vaga; sem outra, liga acima do limite e avisa.
- Trecho de laje com mais de 15 m em planta é criado inteiro, com aviso. Os 15 m são `ed.TRECHO_MAXIMO`; não é afirmação sobre norma.
- Avisos só informam: não criam nada nem oferecem botão que crie.
- Projeto salvo não muda ao abrir. Formato do arquivo continua **9**.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a14\`; diário `backup-versoes\progresso-0.2.0a15.md`.
- Teste antigo que dependia de caixa criada: a cena passa a lançar a caixa como o usuário lançaria, **quando o que o teste confere é outra coisa**. Teste que só conferia a criação de caixas (regra A20) é substituído. Cada um vai para o diário, com o motivo; nenhum é apagado sem registro.

## Review Focus

1. Nenhum ponto de luz nem caixa de teto no projeto: nada é ligado a partir do quadro, o aviso diz que o quadro só sai para um ponto de luz ou caixa de teto, e nada quebra. Tarefa 2.
2. Projeto salvo com caixas automáticas, uma delas num trecho editado à mão: essa fica, as sem uso saem, e lançar de novo dá o mesmo. Tarefa 1.
3. Dois pavimentos, um sem ponto de teto: o outro é lançado normalmente e os avisos dizem o pavimento. Tarefa 2.
4. Cômodo só com tomadas: liga apenas o que a regra da parede permite; nunca uma ligação proibida para «resolver». Tarefa 1.
5. Projeto grande (20 circuitos, 150 pontos): sem as caixas extras o último recurso roda mais vezes; continua abaixo de 10 s. Tarefa 1.

---

### Task 1: o lançamento não cria elementos

**Files:** Modify `modelo/automatico.py`, `modelo/vagas.py`, `modelo/eletrodutos.py` (texto); Create `tests/test_lancar_sem_criar.py`; Modify os testes que dependiam de caixa criada (`tests/test_caixas_lotadas.py`, `test_automatico.py`, `test_fiacao.py`, `test_materiais_pontos.py` e os que a suíte apontar).

**Interfaces — Produces:** `lancar_automatico(p, cat) -> {"eletrodutos": int, "avisos": list[str]}` (assinatura igual). Saem `_Pavimento.nova_caixa`, `caixa_extra`, `descartar_sem_uso`, `_Circuito._dividir`, `_com_vagas`, `vagas.posicao_extra` e as constantes só deles; `vagas.entradas` fica.

- [ ] **Step 1: testes** em `test_lancar_sem_criar.py`:
  - `test_nenhum_elemento_a_mais`: em quatro cenas (sala com luz; cômodo sem teto; sala com 6 tomadas e uma luz; sala de 30 m com quadro numa ponta e luz na outra), `{e.id for e in depois} == {e.id for e in antes}`.
  - `test_trecho_longo_sai_inteiro`: na sala de 30 m há um eletroduto com `ed.comprimento_horizontal > 15` e nenhum elemento novo.
  - `test_aproveita_caixa_do_usuario_antes_de_passar_do_limite`: com uma caixa de teto do usuário no cômodo, o maior número de entradas é menor que sem ela.
  - `test_sem_outra_caixa_liga_acima_do_limite`: todos os pontos com circuito ligados e `max(vagas.entradas(p).values()) > 6`.
  - `test_caixa_antiga_do_programa`: caixa com `automatico=True` sem trecho manual sai; com trecho manual fica; segundo lançamento dá os mesmos `(origem, destino, circuito, curva)`.
  - `test_comodo_so_com_tomadas_nao_ganha_ligacao_proibida`: todo eletroduto passa em `regras` sem problema com `recusa=True`, e `via == "laje"` nunca liga dois pontos de parede.
  - `test_trecho_manual_nao_muda`.
- [ ] **Step 2:** rodar o arquivo. Esperado: falham os testes de «nenhum elemento a mais», trecho longo e acima do limite.
- [ ] **Step 3:** implementar. Em `_ajustar_curvas`, a curva nova só é desfeita se passar de 15 m **e** for mais longa que a anterior. O último recurso (`sem_limite`) passa a valer sempre que sobrar ponto que seria ligado sem limite.
- [ ] **Step 4:** suíte; para cada teste antigo que falhar, aplicar a regra das restrições globais e anotar no diário. Esperado ao fim: código 0.
- [ ] **Step 5:** medir o projeto grande de `test_automatico` (tempo, abaixo de 10 s) e anotar; diário.

### Task 2: avisos que dizem onde

**Files:** Modify `modelo/automatico.py`, `interface/app.py` (autoteste) e os textos da tela que falem em criar caixas; Test `tests/test_lancar_sem_criar.py`.

**Interfaces — Consumes:** Task 1. **Produces:** frases em `avisos`, com o nome do pavimento quando houver mais de um:
- sem ligação, uma por circuito e cômodo: `«C2: sem caminho a partir do quadro no cômodo «Quarto»: Tomada (e7), Tomada (e9).»`, seguida de `«Lance um ponto de luz ou uma caixa de teto no cômodo, ou ligue à mão.»` se o cômodo não tiver ponto de teto que sirva de passagem, ou `«Ligue à mão.»` se tiver. Fora de cômodo: `«fora dos cômodos»`; cômodo sem nome: `«cômodo sem nome»`.
- nenhum ponto de teto no pavimento: acrescenta `«O quadro só sai para um ponto de luz ou uma caixa de teto.»`
- caixa cheia: `«Ponto de luz (e17), no cômodo «Sala»: 10 eletrodutos, acima do limite de 6. Se quiser dividir, lance uma caixa de teto no cômodo e use «Lançar automático» de novo.»`
- trecho longo, um por eletroduto: `«C1: eletroduto d12 tem 29,4 m em planta, mais de 15 m sem caixa de passagem.»`

- [ ] **Step 1: testes** com os textos acima: um por frase, mais `test_sem_nenhum_ponto_de_teto` (zero eletrodutos que saiam do quadro, aviso do quadro, sem exceção) e `test_dois_pavimentos_um_sem_teto`.
- [ ] **Step 2:** rodar; esperado: falha nas asserções de texto.
- [ ] **Step 3:** implementar; o nome do cômodo vem de `geo.ambientes` com as marcas do pavimento.
- [ ] **Step 4:** suíte e autoteste, código 0.
- [ ] **Step 5:** capturar em 1366 × 690 a lista de avisos depois de lançar numa cena com os três casos; olhar se as frases cabem e se leem. Diário.

### Task 3: revisão final

- [ ] Revisor independente (modelo opus) sobre o `diff` contra `backup-versoes\0.2.0a14`, com a spec, o Review Focus e o diário (inclusive a lista de testes antigos mudados, para ele conferir se algum enfraqueceu); só a pasta de rascunho; sem `%APPDATA%`.
- [ ] Um único passo de correções para Crítico e Importante, cada um com teste visto falhar; menores adiados; suíte verde.

### Task 4: versão 0.2.0a15

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`.
- [ ] Cópia do projeto de três ambientes, relançada: antes e depois (caixas, caixas acima do limite, cruzamentos, metros, pontos sem ligação, circuitos, cabos e materiais). **Aqui as diferenças são esperadas**; qualquer mudança em seção de cabo ou disjuntor é explicada.
- [ ] `docs/conferencia-0.2.0a15.md`, que também aponta para a conferência das elevações (a14).
- [ ] Gerar o instalador e rodar o autoteste do programa empacotado. **Instalar só se o usuário pedir.**
