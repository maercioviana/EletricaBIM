# Portas, pilares e sapatas (0.2.0a16) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** corrigir portas já lançadas (espelhar na horizontal e na vertical, copiar, setas sempre à vista) e lançar e editar pilares e sapatas à mão.

**Architecture:** as portas reaproveitam `esquadrias.inverter` e `paredes.espelhar`. Pilares e sapatas são duas listas novas do projeto, com a geometria em `modelo/estrutura.py`; entram nas operações de edição existentes (`operacoes._transformar`, `copiar`, `excluir`, `paredes.espelhar`), na planta, no isométrico e nas elevações.

**Tech Stack:** Python 3.13, Shapely, PySide6, pytest. **Nenhum download.**

**Specs:** `docs/2026-11-28-portas-edicao-projeto.md` (portas) e `docs/2026-11-28-caixas-estrutura-projeto.md` (A27), seções 5 e 6.

## Global Constraints

- **Nada é criado, movido ou apagado junto:** mexer em parede não mexe na estrutura; pilar e sapata são independentes.
- **Só desenho:** nenhum cálculo ou dimensionamento. Iniciais editáveis, que não são valor de norma: pilar 0,15 × 0,30 m, base 0,00, altura vazia = pé-direito; sapata 0,80 × 0,80 × 0,30 m, topo −1,00 m.
- Nomes P1, P2… e S1, S2…, editáveis; número apagado não é reaproveitado; cópia ganha número novo.
- Camadas novas: **Pilares** e **Fundações**. Pilares aparecem nas disciplinas elétrica, dados, solar, aterramento e arquitetura; disciplinas novas **Estrutura** («PLANTA DE ESTRUTURA»: paredes, eixos, pilares) e **Fundações** («PLANTA DE FUNDAÇÕES»: eixos, pilares, sapatas).
- A estrutura não muda ambientes, áreas, paredes, eletrodutos nem a lista de materiais.
- Camada travada recusa; cada ação é um Desfazer; operação recusada não muda nada.
- Formato do arquivo 9 → **10**. Arquivo 9 abre igual; o projeto de três ambientes mantém circuitos, cabos e materiais.
- Comandos à vista (grupo **Estrutura** na aba Arquitetura), apagados com dica quando não valem; janela em 1366 × 690.
- Dado estragado no arquivo (tipo errado, medida ≤ 0 ou não finita) é recusado ao abrir, com mensagem, sem derrubar o programa.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas. Não usar `QToolBar` com `QAction` da faixa.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a15\`; diário `backup-versoes\progresso-0.2.0a16.md`.

## Review Focus

1. Porta em parede desenhada no sentido contrário, vertical ou a 45°: ↔ e ↕ continuam sendo o que se vê na tela. Tarefa 1.
2. Seleção misturada (porta + parede, porta + ponto): nenhuma porta é espelhada duas vezes nem sai da parede. Tarefa 1.
3. Girar, espelhar e copiar uma seleção com paredes e pilares juntos: tudo vai junto, e só o selecionado. Tarefa 2.
4. Dois pavimentos, pé-direito alterado depois: o pilar de altura vazia acompanha; o de altura digitada não. Tarefa 3.
5. Excluir um pilar ou pavimento com aba de isométrico ou elevação e prancha abertas; desfazer. Tarefas 3 e 4.

---

### Task 1: portas já lançadas

**Files:** Modify `modelo/esquadrias.py`, `modelo/operacoes.py` (`copiar`), `interface/vista.py` (setas), `janela.py`, `paineis.py`, `ferramentas.py`, `comandos.py`; Test `tests/test_portas_edicao.py`.

**Interfaces — Produces:**
- `esquadrias.o_que_inverte(parede, eixo) -> "dobradica" | "lado"`, `eixo` ∈ `("horizontal", "vertical")`: com `|ux| >= |uy|`, horizontal → dobradiça, vertical → lado; senão o contrário.
- `paredes.espelhar_no_lugar(p, cat, ids, eixo) -> None`: esquadrias sozinhas são invertidas no lugar (recusa, sem mudar nada, se o modelo não usa o que seria invertido); com outros itens, chama `espelhar(..., manter=False)` na reta que passa pelo centro da caixa da seleção, vertical para «horizontal» e horizontal para «vertical»; esquadria cuja parede está na seleção vai com a parede e não é invertida de novo; esquadria de parede fora da seleção, junto com outros itens, recusa dizendo qual.
- `operacoes.copiar` aceita aberturas: destino = ponto da cópia (centro + (dx, dy)) na parede mais próxima do mesmo pavimento; onde não couber, recusa.
- Comandos `espelhar_h` («Espelhar ↔») e `espelhar_v` («Espelhar ↕»).

- [ ] **Step 1: testes:** o desenho (`esquadrias.desenho`) depois de ↔/↕ é a reflexão ponto a ponto do desenho anterior, em paredes nos quatro sentidos e a 45° (nesta, compara o que foi invertido); duas vezes volta; cada modelo que não usa o eixo recusa; seleção misturada; copiar para outra parede e recusa sem espaço; setas com zoom de 20 px/m clicáveis e sem sobreposição; botões no painel e na faixa; Girar só uma porta mostra a frase que indica os botões.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0; diário.

### Task 2: pilares e sapatas no modelo

**Files:** Create `modelo/estrutura.py`; Modify `modelo/projeto.py`, `modelo/operacoes.py`, `modelo/paredes.py`, `modelo/pranchas.py`, `arquivos/ebim.py`, `interface/ferramentas_parede.py` (`categorias_da_selecao`); Test `tests/test_estrutura_modelo.py`.

**Interfaces — Produces:**
- `projeto.Pilar(id, pav, x, y, angulo=0.0, forma="retangular", largura=0.15, comprimento=0.30, base=0.0, altura=None, nome="", camada="Pilares")` (circular: `largura` é o diâmetro); `projeto.Sapata(id, pav, x, y, angulo=0.0, largura=0.80, comprimento=0.80, altura=0.30, topo=-1.00, nome="", camada="Fundações")`; `Projeto.pilares`, `Projeto.sapatas`, `Projeto.numeracao: dict`; `Projeto.pilar(i)`, `Projeto.sapata(i)`; `item()` e `pav_do_item()` os conhecem.
- `estrutura.INSERCOES`: `"centro"`, os meios das quatro faces e os quatro cantos, no referencial da peça antes de girar.
- `estrutura.novo_pilar(p, pav, ponto, insercao="centro", **campos) -> Pilar`; `nova_sapata(p, pav, ponto, **campos) -> Sapata`; `alterar(p, ids, **campos)`; `contorno(peca) -> list[(x, y)]` (circular: 32 pontos); `faixa_vertical(p, peca) -> (z0, z1)` em relação ao piso.

- [ ] **Step 1: testes:** aceitação 1 (pilar 0,20 × 0,40 com inserção no canto, canto no cruzamento; girado 90°); nomes sem reaproveitar; mover, copiar, girar, espelhar (com e sem cópia), excluir, filtro, camada travada, um Desfazer cada; apagar e mover parede não muda peça; ambientes, eletrodutos e materiais iguais com e sem estrutura; medidas inválidas recusadas sem mudar nada; salvar e abrir na 10; arquivo 9 abre igual; arquivo estragado recusado com mensagem. Atualizar as asserções de versão 9 → 10.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0; diário.

### Task 3: pilares e sapatas nos desenhos

**Files:** Modify `desenho/planta.py`, `desenho/folha.py`, `desenho/isometrica.py`, `desenho/solidos.py`, `desenho/elevacao.py`; Test `tests/test_estrutura_desenho.py`.

**Interfaces — Consumes:** Task 2.
- Planta: pilar com contorno preenchido por cima da parede e o nome; sapata tracejada com o nome; `escolher` e `na_janela` os selecionam (pilar antes da parede). Encaixe no centro do pilar (`geo.IndiceSnap`).
- Isométrico: pilar em volume, cortado como as paredes, escondendo o que está atrás; sapata só com a camada Fundações, que começa desligada.
- Elevação: pilar que passa do plano da face para dentro do ambiente, dentro da largura dela: contorno com a largura e a altura.

- [ ] **Step 1: testes:** aceitação 2 (0,40 m = 8,0 mm no PDF em 1:50); camadas por disciplina; escolher; isométrico com pilar esconde linha atrás e respeita o corte; sapata aparece e some com a camada; elevação com pilar saliente e sem pilar embutido na parede; pé-direito alterado; nenhum nome cortado na folha.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** exportar planta, planta de fundações, isométrico e uma elevação de uma cópia do projeto de três ambientes com pilares e sapatas, **olhar** e corrigir com teste o que estiver errado; diário.

### Task 4: lançar e editar na tela

**Files:** Modify `interface/ferramentas.py`, `barra_opcoes.py`, `janela.py`, `paineis.py`, `comandos.py`, `app.py`; Test `tests/test_interface_estrutura.py`.

**Interfaces — Produces:** comandos `pilar` e `sapata` (grupo Estrutura). Barra de opções: pilar com forma, largura, comprimento, rotação e ponto de inserção; sapata com largura, comprimento, altura, nível do topo e rotação. A peça acompanha o mouse; a ferramenta continua até Esc; a sapata clicada sobre um pilar fica no centro dele. Painel de propriedades para uma ou várias peças do mesmo tipo (nome só com uma).

- [ ] **Step 1: testes:** lançar clicando; aceitação 3 (sapata no centro do pilar); entrada errada na barra mostra mensagem e não lança; painel muda uma e várias; seleção, mover e apagar pela tela; camadas novas no painel de camadas; botões em 1366 × 690. Autoteste ganha a linha `estrutura: pilar, sapata, prancha de fundações e PDF: ok`.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte e autoteste, código 0.
- [ ] **Step 5:** captura em 1366 × 690; olhar; diário.

### Task 5: revisão final

- [ ] Revisor independente (modelo opus) sobre o `diff` contra `backup-versoes\0.2.0a15`, com as duas specs, o Review Focus e o diário; só a pasta de rascunho; sem `%APPDATA%`.
- [ ] Um único passo de correções para Crítico e Importante, cada um com teste visto falhar; menores adiados; suíte verde.

### Task 6: versão 0.2.0a16

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`.
- [ ] Cópia do projeto de três ambientes: circuitos, cabos e materiais iguais aos da 0.2.0a15.
- [ ] `docs/conferencia-0.2.0a16.md`.
- [ ] Gerar o instalador e rodar o autoteste do programa empacotado. **Instalar só se o usuário pedir.**
