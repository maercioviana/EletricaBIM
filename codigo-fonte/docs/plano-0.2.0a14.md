# Elevações das paredes internas (0.2.0a14) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** vistas de elevação de parede interna, por parede ou por ambiente, que vão para as pranchas como as outras vistas.

**Architecture:** um tipo novo de `Vista` (`elevacao`). `desenho/elevacao.py` devolve a mesma lista de `planta.Traco` das outras vistas, em coordenadas (u ao longo da face, z acima do piso), em metros. Folha, PDF, aba, prancha e autoescala já funcionam com isso. A face é plana: não há cálculo de linhas escondidas.

**Tech Stack:** Python 3.13, Shapely, PySide6, pytest. **Nenhum download.**

**Spec:** `docs/2026-11-27-vistas-projeto.md` (A26), seção 6 e aceitação da etapa 2 (seção 9). A numeração mudou: esta etapa é a 0.2.0a14.

## Global Constraints

- Vista pela face, **de dentro do ambiente**: para quem olha, u cresce para a direita. Com `n` a normal da face apontando para o ambiente, a direita é `(n_y, -n_x)`.
- Mostra: linha do piso (z = 0), linha do pé-direito do pavimento, os dois cantos, vãos de portas e janelas (largura, altura, peitoril; sem folhas) e **só os pontos daquela face**, na altura deles, com o símbolo e o circuito. Detalhe alto acrescenta «h=».
- Opções: `descidas` (ligada), `cotas` (ligada). Cotas: **altura** de cada ponto, ao lado dele, e **distância ao canto esquerdo**, em cotas sob a linha do piso (minha decisão: sempre o canto esquerdo). Distâncias e alturas em metros, duas casas, vírgula.
- Pontos iguais no mesmo u: uma cota de distância só.
- No título e no painel, nada é calculado com valor de norma: as alturas são as do projeto.
- Parede excluída: a vista e a janela mostram «Parede excluída» e avisam; nada quebra. Parede movida, dividida ou unida: a vista acompanha enquanto a parede que ela guarda existir.
- Sem norte e sem fundo importado. Escala gráfica e título «esc. 1:N» como na planta.
- Formato do arquivo: 8 → **9** (a 0.2.0a13 desenharia a elevação como planta, sem avisar).
- Comandos à vista, como na seção 4.1 da spec: botões, apagados com dica quando não valem, em 1366 × 690.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas. Não usar `QToolBar` com `QAction` da faixa.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a13\`; diário `backup-versoes\progresso-0.2.0a14.md`.

## Review Focus

1. Face formada por vários trechos de parede (dividida, alinhada) e parede que separa dois ambientes: cada lado mostra só o que é dele. Tarefa 1.
2. Ambiente em L e parede inclinada: uma elevação por face reta do contorno, com a largura certa. Tarefa 1.
3. Parede solta, sem ambiente: a elevação usa o comprimento da própria parede. Tarefa 1.
4. Ponto na outra face, no teto, no outro pavimento ou em camada desligada: não aparece. Tarefa 2.
5. Excluir ou mover a parede com a aba e a prancha abertas; desfazer. Tarefas 2 e 3.

---

### Task 1: a face e o tipo de vista

**Files:** Create `desenho/elevacao.py`; Modify `modelo/vistas.py`, `arquivos/ebim.py`; Test `tests/test_elevacao_face.py`.

**Interfaces — Produces:**
- `vistas.TIPOS["elevacao"] = "Elevação"`; `OPCOES_ELEVACAO = {"parede": "", "lado": 1, "descidas": True, "cotas": True}`; `opcao(v, nome)` vale para os dois tipos; `lado` é +1 ou −1 (o de `Elemento.lado`).
- `vistas.motivo_sem_base(p, v) -> "" | "Pavimento excluído" | "Parede excluída" | "Vista excluída"` substitui `sem_pavimento` em todos os chamadores (`folha.py`, `painel_vista.py`).
- `elevacao.Face(origem: (x, y), direita: (x, y), normal: (x, y), largura: float, paredes: frozenset[id], ambiente: str)`.
- `elevacao.face(p, parede_id, lado) -> Face | None`: o trecho reto, contínuo, do contorno do ambiente (`geometria.ambientes`) que contém a face daquela parede; sem ambiente, a face da própria parede. Havendo mais de um trecho, o mais comprido que a toca.
- `elevacao.faces_do_ambiente(p, pav, ponto) -> list[(parede_id, lado)]`: uma por trecho reto do contorno, no sentido horário a partir do trecho mais ao norte; trechos menores que 0,20 m são ignorados.
- `vistas.titulo_sugerido`: «ELEVAÇÃO – SALA – A», com a letra pela ordem da face no ambiente; sem ambiente, «ELEVAÇÃO – PAREDE – TÉRREO».
- Migração: nenhuma; só a versão do arquivo.

- [ ] **Step 1: testes.** Sala 4 × 3 com paredes de 0,15: quatro faces de larguras internas 3,85 e 2,85, cada uma com a normal para dentro e a direita certa (parede sul: direita = −x); parede dividida em duas dá uma face só, com as duas paredes; parede entre dois ambientes dá faces diferentes nos dois lados; ambiente em L dá seis faces com a soma igual ao perímetro; parede a 30°; parede solta; lado inexistente ou parede excluída → `None`; opções inválidas recusadas sem mudar nada; salvar e abrir na versão 9; arquivo 8 abre igual.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** atualizar as asserções de versão 8 → 9; suíte, código 0.
- [ ] **Step 5:** diário.

### Task 2: o desenho da elevação

**Files:** Modify `desenho/elevacao.py`, `desenho/vistas.py`, `desenho/folha.py`; Test `tests/test_elevacao_desenho.py`.

**Interfaces:**
- Consumes: Task 1; `planta.primitivas_elemento` (com o elemento copiado para (u, z), ângulo 0), `eletrodutos.pontos(p, d)`, `planta.notacao`.
- Produces: `elevacao.cena(p, cat, v, escala, detalhe, cache=None) -> list[planta.Traco]`; `elevacao.pontos_da_face(p, face) -> list[(Elemento, u, z)]` (parede em `face.paredes` ou alinhada com a face, a menos de 1 cm dela, com a normal igual à da face, 0 ≤ u ≤ largura).
- Descidas: de cada eletroduto com ponta num ponto da face, o trecho vertical junto desse ponto; trecho `via == "parede"` com as duas pontas na face sai inteiro, projetado. Notação dos condutores conforme o detalhe.

- [ ] **Step 1: testes.** Aceitação 1 e 2: sala retangular → quatro elevações com largura, pé-direito e vãos certos (vão medido: largura, altura, peitoril e distância ao canto esquerdo nas duas faces da mesma parede, espelhados); tomada a 0,30 m e a 1,00 m do canto sai em (1,00; 0,30) e só na elevação da face dela; ponto de teto, de outro pavimento, da outra face e de camada desligada não aparecem; cotas com os textos «0,30» e «1,00», ausentes com `cotas=False`; descida até o teto presente e ausente com `descidas=False`; aceitação 3: mover o ponto e a parede muda a elevação e a prancha; parede excluída → «Parede excluída», aviso, PDF só com confirmação; em 1:50 no PDF, a face de 3,85 m mede 77,0 mm; nenhum rótulo cortado em `folha_da_vista`.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** exportar as quatro elevações de uma cópia do projeto de três ambientes, **olhar as imagens** e corrigir com teste o que estiver errado ou ilegível.

### Task 3: criar e ajustar na tela

**Files:** Modify `interface/ferramentas.py`, `vistas_ui.py`, `janela.py`, `painel_vista.py`, `barra_tela.py`, `paineis.py`, `app.py`; Test `tests/test_interface_elevacao.py`.

**Interfaces — Produces:**
- Comandos «Elevação de parede» e «Elevações do ambiente» em Vistas › Criar (chaves `nova_elevacao`, `elevacoes_do_ambiente`). Cada um volta à planta e liga a ferramenta: o primeiro pede o clique junto à face da parede (o lado do clique escolhe a face); o segundo, um clique dentro do ambiente.
- `janela.vistas.elevacao(parede_id, lado) -> id` (abre a aba) e `elevacoes_do_ambiente(ponto) -> list[id]` (um passo de desfazer; abre a primeira).
- Navegador: «Elevações». Painel: nome, título, disciplina, detalhe, camadas, descidas, cotas, parede (nome do ambiente e letra, só leitura). Barra: os controles do isométrico apagados.
- Pavimento não é escolhível: é o da parede.

- [ ] **Step 1: testes:** clique dos dois lados da mesma parede cria faces diferentes; clique fora de parede ou de ambiente avisa e não cria; o ambiente retangular cria 4 vistas num passo e Desfazer tira as 4; painel muda descidas e cotas; colocar em prancha e inserir; excluir a parede com a aba aberta e desfazer; botões apagados com dica; os dois comandos alcançáveis em 1366 × 690. Autoteste ganha a linha `elevações: ambiente, prancha e PDF: ok`.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte e autoteste, código 0.
- [ ] **Step 5:** captura em 1366 × 690 da aba de uma elevação; olhar.

### Task 4: revisão final

- [ ] Revisor independente (modelo opus) sobre o `diff` contra `backup-versoes\0.2.0a13`, com a spec, o Review Focus e o diário; só a pasta de rascunho; sem `%APPDATA%`.
- [ ] Um único passo de correções para Crítico e Importante, cada um com teste visto falhar; menores adiados; suíte verde.

### Task 5: versão 0.2.0a14

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`.
- [ ] Cópia do projeto de três ambientes: mesmos circuitos, cabos e materiais da 0.2.0a13.
- [ ] `docs/conferencia-0.2.0a14.md`.
- [ ] Gerar o instalador. **Instalar só se o usuário pedir.**
