# EletricaBIM 0.2.0a3: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** corrigir três defeitos da 0.2.0a2 (PE, eletroduto que não acompanha o ponto e largura da faixa) e gerar o instalador 0.2.0a3.

**Architecture:** correções locais em `calculo`, `modelo` e `interface`, sem mudar o formato do arquivo `.ebim`.

**Tech Stack:** Python 3.13, PySide6, pytest (QtTest, `offscreen`), PyInstaller e NSIS já instalados.

**Spec:** `docs/2026-11-26-eletricabim-projeto.md` (C13 e seção 8) e `docs/2026-11-27-referencias-abertas.md` (seção 4, 0.2.0: o eletroduto acompanha o ponto movido).

## Global Constraints

- "Todo circuito de energia e todo alimentador leva PE do quadro até cada ponto, inclusive às caixas de interruptor, sem opção de omitir." (C13)
- `modelo` e `calculo` não usam Qt.
- A suíte só é aprovada se todos os testes passarem **e o processo terminar com 0**.
- Nenhum download. Nada de scripts `.ps1`.
- A pasta não tem git: não criar repositório. No lugar de commit, cada tarefa termina com a suíte inteira.
- Textos do programa em português.

Comando da suíte, na pasta do projeto: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`. Situação inicial: 371 aprovados, 2 falhas.

## Review Focus

1. Mover a **parede** em que o ponto está presa (arrastar a ponta): a descida do eletroduto acompanha. Teste na tarefa 2.
2. Mudar a **altura** de um ponto ligado por trecho na mesma parede: o trecho continua horizontal e vertical, sem diagonal. Teste na tarefa 2.
3. Vértice colocado **à mão** longe das caixas: não se mexe. Teste na tarefa 2.
4. Desfazer depois de mover: o percurso volta exatamente. Teste na tarefa 2.
5. Faixa em janela estreita: os botões continuam alcançáveis pela rolagem, não só cortados. Teste na tarefa 3.

---

### Task 0: cópia de segurança

- [ ] Copiar `eletricabim`, `tests`, `pyproject.toml` e `README.md` para `backup-versoes\0.2.0a2\` (pasta nova; se já existir, parar e avisar).
- [ ] Conferir que a cópia tem os mesmos arquivos `.py` da origem.

### Task 1: PE em todo trecho que leva o circuito

**Causa:** em `calcular_fiacao`, o PE segue o menor caminho do quadro até cada caixa. Com um eletroduto direto do quadro ao interruptor, o PE vai pelo atalho, e o retorno continua pelo trecho luz–interruptor, que fica sem PE.

**Files:**
- Modify: `eletricabim/calculo/fiacao.py` (`calcular_fiacao`, função interna `passar`)
- Test: `tests/test_fiacao.py`

**Interfaces:** nenhuma assinatura pública muda.

- [ ] **Step 1:** o teste `test_atalho_novo_nao_deixa_trecho_sem_pe` já existe. Acrescentar o caso com paralelos:

```python
def test_atalho_ate_um_paralelo_mantem_pe_nos_outros_trechos(obra):
    qd, luz, (s1, s2), d_qd, (d1, d2) = uma_lampada(obra, ["Paralelo", "Paralelo"])
    obra.duto(qd, s1)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    for duto, fios in r.por_duto.items():
        for nome in {c.circuito for c in fios}:
            assert [c.funcao for c in fios if c.circuito == nome].count("PE") == 1, duto
    assert "trecho-sem-pe" not in {a.codigo for a in r.avisos}
```

- [ ] **Step 2:** rodar os dois testes. Esperado: FAIL, com PE ausente em `d_s` ou em `d1`.
- [ ] **Step 3:** em `passar`, todo eletroduto que recebe um condutor do circuito recebe também o `pe` desse circuito. O conjunto `fios[duto]` já impede PE repetido. A fiação manual não muda e continua só avisando.
- [ ] **Step 4:** rodar a suíte inteira. Esperado: resta só a falha da faixa. Se algum caso de referência da seção 9 mudar, parar e avisar.

### Task 2: o eletroduto acompanha o ponto movido

**Reproduzido em 27/11/2026:** luz em (0, 0), tomada em (3, 2); depois de mover a tomada 1 m, o percurso fica `(0,0,2.8) (3,2,2.8) (4,2,0.3)`. A descida fica no lugar antigo e vira uma diagonal. Isso altera o desenho e o comprimento dos cabos.

**Files:**
- Modify: `eletricabim/modelo/operacoes.py` (`_transformar`, `mover_ponta`, `alterar_params` e qualquer outra função dali que chame `_assentar` ou `_reancorar`)
- Test: `tests/test_fiacao.py`

**Interfaces:** produzir em `operacoes.py` `_acompanhar_eletrodutos(p: Projeto, antes: dict[str, tuple[float, float, float]], ignorar: set[str] = frozenset()) -> None`. `antes` guarda `(x, y, altura)` de cada elemento antes da operação; `ignorar` são os eletrodutos já transformados por inteiro. Fica em `operacoes.py` porque `eletrodutos.py` já importa esse módulo.

Regra, para cada ponta cuja caixa mudou:
- XY: a partir dessa ponta, os vértices **seguidos** que estavam sobre o XY antigo da caixa (tolerância 1e-6) vão para o XY novo.
- Z: se a altura mudou, o vértice vizinho da ponta que estava na cota antiga da caixa passa para a nova. A cota absoluta é a do pavimento mais `altura` (no quadro, mais `altura_q / 2`, como em `ed.z_do_ponto`).

- [ ] **Step 1:** escrever os testes:

```python
def _luz_e_tomada(obra):
    a = obra.lancar("luz_teto", 0, 0)
    b = obra.lancar("tomada", 3, 2)
    return a, b, obra.duto(a, b)


def test_descida_acompanha_o_ponto_movido(obra):
    a, b, d = _luz_e_tomada(obra)
    antes = ed.comprimento(obra.p, d)
    op.mover(obra.p, obra.cat, [b.id], 1, 0)
    assert d.vertices == [[4.0, 2.0, 2.8]]
    assert ed.comprimento(obra.p, d) == pytest.approx(antes + (20 ** 0.5 - 13 ** 0.5))


def test_vertice_manual_longe_das_caixas_nao_se_mexe(obra):
    a = obra.lancar("luz_teto", 0, 0)
    b = obra.lancar("tomada", 3, 2)
    d = obra.duto(a, b, meio=[(1, 1, 2.8), (3, 2, 2.8)])
    op.mover(obra.p, obra.cat, [b.id], 1, 0)
    assert d.vertices == [[1.0, 1.0, 2.8], [4.0, 2.0, 2.8]]
```

Mais três testes, no mesmo estilo:
- `test_descida_acompanha_a_parede_arrastada`: parede de (0,0) a (5,0), tomada presa nela, eletroduto vindo de uma luz; `op.mover_ponta(...)` leva a ponta para (5,1). O XY do vértice de descida é igual ao XY novo da tomada.
- `test_mudar_altura_nao_cria_diagonal`: duas tomadas na mesma parede e do mesmo lado, em alturas 0.3 e 1.1; mudar a segunda para 2.0 com `op.alterar_params(p, cat, [id], {"altura": 2.0})`. Cada segmento de `ed.pontos(p, d)` mantém XY igual **ou** Z igual.
- `test_desfazer_devolve_o_percurso`: fazer a movimentação pelo `Documento` (mesmo uso dos testes de `tests/test_modelo.py`), desfazer e comparar `d.vertices` com a cópia anterior.

- [ ] **Step 2:** rodar os testes novos. Esperado: FAIL nos que movem ou mudam altura; o de desfazer pode já passar.
- [ ] **Step 3:** implementar `_acompanhar_eletrodutos` e chamá-la nas funções listadas.
- [ ] **Step 4:** rodar a suíte inteira. Esperado: resta só a falha da faixa.

### Task 3: faixa de opções com rolagem

**Causa medida:** o `minimumSizeHint` da `Faixa` é 1449 px, e é ele que alarga a área central; os outros itens pedem 180 px ou menos cada um.

**Files:**
- Modify: `eletricabim/interface/faixa.py` (`Faixa.grupo`)
- Test: `tests/test_interface_eletrodutos.py`

**Interfaces:** `Faixa.abas()` e `Faixa.grupo(aba, titulo, acoes)` não mudam.

- [ ] **Step 1:** o teste `test_painel_de_propriedades_nao_fica_espremido_pela_faixa` já existe. Acrescentar:

```python
def test_faixa_estreita_rola_ate_o_ultimo_botao(janela, qapp):
    from PySide6.QtWidgets import QScrollArea
    janela.resize(1100, 800)
    janela.faixa.setCurrentIndex(janela.faixa.abas().index("Eletrodutos"))
    esperar(qapp)
    pagina = janela.faixa.currentWidget()
    assert isinstance(pagina, QScrollArea)
    barra = pagina.horizontalScrollBar()
    assert barra.maximum() > 0
```

- [ ] **Step 2:** rodar os dois. Esperado: FAIL (largura 1449; a página não é `QScrollArea`).
- [ ] **Step 3:** cada página da faixa passa a ficar numa `QScrollArea` sem moldura, redimensionável, com barra horizontal só quando preciso. Ajustar a altura fixa (hoje 112) para a barra não cobrir o rótulo do grupo.
- [ ] **Step 4:** suíte inteira. Esperado: todos aprovados, código 0.
- [ ] **Step 5:** capturar a janela em 1360×800 nas abas Início e Eletrodutos, com a plataforma Qt normal do Windows, e olhar as imagens: rótulos dos grupos inteiros e painel Propriedades sem corte. Destruir a janela antes de encerrar.

### Task 4: versão 0.2.0a3

**Files:**
- Modify: `eletricabim/__init__.py`, `pyproject.toml`, `README.md`, `docs/plano-0.2.0.md` (situação real)
- Create: `docs/conferencia-0.2.0a3.md`

- [ ] Trocar a versão para `0.2.0a3` e rodar a suíte inteira (código 0).
- [ ] Escrever a conferência com os três roteiros: atalho do quadro ao interruptor mostra PE em todos os trechos; mover uma tomada leva a descida junto; a faixa rola numa janela estreita. Dizer que **projetos com eletrodutos feitos na a2 podem ter descidas fora do lugar**, que a correção não as conserta, e que é preciso relançar ou ajustar os trechos e refazer a relação de cabos.
- [ ] `.venv\Scripts\python.exe construir.py`. Esperado: `instalador\saida\EletricaBIM-0.2.0a3-instalador.exe`, sem apagar os anteriores.
- [ ] Parar. **Instalar só com o pedido do usuário.**

## Fora deste plano

Etapas 6 e 7 da 0.2.0 (demanda da Enel e da Light, ramal, aterramento, SPDA, simulação e gerenciador de dados), as versões 0.3.0 a 0.5.0 e o teste da biblioteca externa.
