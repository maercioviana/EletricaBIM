# Vistas independentes e isométrico (0.2.0a12) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** vistas com nome (planta e isométrico) que vão para uma ou mais pranchas, isométrico vetorial com linhas escondidas resolvidas e os comandos de vistas e pranchas à vista no layout do programa.

**Architecture:** uma `Vista` guarda **o que** mostrar; a janela da prancha guarda **onde e em que escala** e aponta para a vista. Toda vista vira a mesma lista de `planta.Traco` em coordenadas planas (metros), então a folha, o PDF e a tela da vista usam um só caminho. O isométrico é calculado sem Qt em três camadas: sólidos das paredes, projeção com recorte do que fica atrás, e a cena (símbolos, eletrodutos e rótulos).

**Tech Stack:** Python 3.13, NumPy, Shapely, PySide6, pytest. **Nenhum download.**

**Spec:** `docs/2026-11-27-vistas-projeto.md` (A26), seções 4, 4.1, 5, 8 e 9 (etapa 1).

## Global Constraints

- **Desenho isométrico:** medidas ao longo dos três eixos na escala indicada (a projeção multiplicada por √1,5). Inclinação fixa de 35,264°. Título da janela termina em «esc. 1:N nos eixos».
- Giro: o ângulo de onde se olha, em graus, anti-horário, 0 = leste. Cantos: sudoeste 225, sudeste 315, nordeste 45, noroeste 135. Inicial: **sudoeste**. «Sul» é a parte de baixo da tela de desenho.
- Paredes: `cortadas` (inicial, **1,20 m**, editável de 0,10 a 20 m, topo do corte preenchido), `inteiras`, `transparentes`.
- Instalação atrás de parede: `tracejada` (inicial, mais fina), `escondida`, `igual`. Com `escondida`, o painel diz quantos pontos não aparecem. **Nada elétrico some sem essa escolha.**
- Folhas de portas e janelas não são desenhadas; o vão tem a altura e o peitoril de cada abertura.
- Símbolos de 5 mm e textos de 2,2 mm no papel em qualquer escala. Rótulos nunca saem cortados ao meio.
- Formato do arquivo: 7 → **8**. Projetos ≤ 7 abrem; janelas da 0.2.0a11 viram vistas **sem mudar o desenho**; só janelas com ajustes idênticos dividem uma vista.
- Excluir vista em uso: confirma, citando as pranchas, e retira as janelas. Um passo de desfazer.
- Layout do programa: nenhum comando de vistas ou pranchas depende de digitar, atalho ou clique duplo para ser achado; faixa troca de aba sozinha; barra sobre a vista e a prancha; botão direito repete comandos que também estão na faixa, na barra ou no painel; botão sem uso fica apagado com dica; em **1366 × 768** o que não couber vai para um botão «mais».
- Não há vista 3D interativa, perspectiva, sombra, edição dentro da vista nem cotas manuais. Elevações, fachadas e cortes são as etapas 2 e 3.
- Isométrico do projeto de três ambientes em menos de 2 s; medir e informar o de 150 pontos.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a11\`; diário `backup-versoes\progresso-0.2.0a12.md`. Onde o plano diz «Commit», leia «linha no diário».

## Review Focus

1. Projeto da 0.2.0a11 com várias pranchas e janelas (títulos, camadas ajustadas, pavimento excluído, fundo ligado): abre com o mesmo desenho, salva como 8, reabre; janelas diferentes não são fundidas numa vista só. Teste nas tarefas 1 e 2.
2. Geometria difícil: sem paredes; paredes cruzadas ou quase paralelas; alturas diferentes; porta até o topo; peitoril acima do corte; corte acima da parede; ângulo de giro alinhado com uma parede (face de perfil). Nada quebra nem some. Teste nas tarefas 3 e 4.
3. Linha escondida mostrada como visível, em qualquer canto ou ângulo. Conferência independente por raio, na tarefa 3.
4. Excluir vista, pavimento ou prancha com a aba aberta; desfazer e refazer; mesma vista em várias pranchas. Testes nas tarefas 1 e 5.
5. Barra ou painel refeitos enquanto um sinal deles roda; texto digitado e não confirmado ao trocar de tela, salvar ou exportar. Testes nas tarefas 5 e 6.

## Mapa de arquivos

| Arquivo | Papel |
|---|---|
| `modelo/projeto.py` | `Vista`; `Projeto.vistas`; `JanelaPrancha.vista`; migração das janelas ≤ 7 |
| `modelo/vistas.py` (novo) | operações de vistas, disciplinas, camadas e título; sem Qt |
| `modelo/pranchas.py` | janela passa a apontar para a vista |
| `modelo/carimbo.py`, `modelo/operacoes.py` | títulos e renomear camada pelas vistas |
| `arquivos/ebim.py` | versão 8 |
| `desenho/vistas.py` (novo) | `cena_da_vista`: despacha planta ou isométrico |
| `desenho/solidos.py` (novo) | paredes como faces e arestas, com vãos e corte |
| `desenho/ocultas.py` (novo) | câmera isométrica e recorte do que fica atrás |
| `desenho/isometrica.py` (novo) | a cena do isométrico |
| `desenho/folha.py` | janelas pelas vistas; `folha_da_vista` |
| `interface/papel.py` (novo) | base de zoom e deslocamento, tirada de `vista_prancha.py` |
| `interface/vista_desenho.py`, `painel_vista.py`, `vistas_ui.py` (novos) | aba, propriedades e comandos das vistas |
| `interface/barra_tela.py` (novo) | barra sobre a vista e a prancha, estado dos comandos, botão direito |
| `interface/faixa.py` | botão «mais» |
| `interface/janela.py`, `paineis.py`, `painel_prancha.py`, `pranchas_ui.py`, `vista_prancha.py`, `app.py` | ligação |

---

### Task 1: vistas no modelo, migração e arquivo 8

**Files:** Create `modelo/vistas.py`; Modify `modelo/projeto.py`, `modelo/pranchas.py`, `modelo/carimbo.py`, `modelo/operacoes.py`, `arquivos/ebim.py`; Test `tests/test_vistas_modelo.py` e ajuste dos testes das pranchas.

**Interfaces — Produces:**
- `Vista(id, nome, tipo="planta", pav="", disciplina="eletrica", camadas=dict, detalhe="médio", titulo="", fundo=False, opcoes=dict)`; `Projeto.vistas`; `p.item()` não acha vistas.
- `JanelaPrancha(id, prancha, x, y, w, h, vista="", escala=50, automatica=True, cx=None, cy=None, mostrar_titulo=True, contorno=False, norte=False, escala_grafica=False)` — saem `tipo, pav, disciplina, detalhe, camadas, titulo, fundo`.
- `vistas.TIPOS = {"planta": "Planta", "isometrica": "Isométrico"}`; `OPCOES_ISOMETRICA = {"giro": 225.0, "paredes": "cortadas", "corte": 1.2, "ocultas": "tracejada", "nomes": False, "hastes": True}`; `CANTOS = {"Sudoeste": 225.0, "Sudeste": 315.0, "Nordeste": 45.0, "Noroeste": 135.0}`.
- `vista(p, id)`; `nova(p, tipo, pav, nome="", **campos) -> Vista` (isométrica aceita `pav=""` = todos); `alterar(p, id, **campos)` (opções em `opcoes={...}`, fundidas com as atuais; tudo ou nada); `duplicar(p, id)`; `usos(p, id) -> [nomes das pranchas]`; `excluir(p, id)` (leva as janelas); `camadas(p, v) -> set`; `titulo_sugerido(p, v) -> str` (planta como hoje; isométrica «ISOMÉTRICO – TÉRREO», todos «ISOMÉTRICO – GERAL»); `opcao(v, nome)`.
- `pranchas.nova_janela(p, prancha_id, vista_id, retangulo=None, reserva_inferior=0.0)`; `pranchas.janela_de_planta(p, prancha_id, pav, disciplina="eletrica", retangulo=None, reserva_inferior=0.0) -> JanelaPrancha` (reusa a vista de planta que tenha exatamente os ajustes iniciais; senão cria).
- Migração em `Projeto.aplicar_dict`: janela sem a chave `vista` ganha uma; ids `v…` tirados de `proximo_id`; nomes «Planta – Térreo», sem repetir; chave de união = (pav, disciplina, detalhe, camadas, título, fundo).

- [ ] **Step 1: testes.** Criar, duplicar, excluir (com janelas) e `usos`; nomes sem repetir; valores recusados sem mudar nada (tipo, giro `nan`, corte 0 e 100, `paredes`/`ocultas` desconhecidas, opção inventada, planta sem pavimento); desfazer; `camadas` e `titulo_sugerido`; renomear camada atualiza `Vista.camadas`; salvar/abrir; versão 8; projeto 7 escrito à mão com 3 janelas (2 iguais, 1 diferente) vira 2 vistas com os ajustes; projeto 6 sem vistas.
- [ ] **Step 2:** rodar; esperado: falha de importação de `modelo.vistas`.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** adaptar os testes das pranchas à nova API (ajuste de conteúdo agora é na vista) e as asserções de versão 7 → 8; **cada teste adaptado mantém o que conferia**; suíte, código 0. Nesta tarefa, `folha.py` e a interface passam a ler a vista da janela, sem mudar comportamento.
- [ ] **Step 5:** diário.

### Task 2: a folha pelas vistas

**Files:** Create `desenho/vistas.py`; Modify `desenho/folha.py`; Test `tests/test_folha_vistas.py`.

**Interfaces — Produces:**
- `desenho.vistas.cena_da_vista(p, cat, vista, escala, detalhe=None, cache=None) -> list[planta.Traco]` (`detalhe=None`: o da vista; planta: `planta.cena`; isométrica: tarefa 4).
- `folha.folha_da_vista(p, cat, vista_id, medir, escala=50) -> Folha` — só o desenho, com margem de 5 mm; vista vazia ou de pavimento excluído gera o aviso correspondente.

- [ ] **Step 1: testes.** A mesma vista em duas pranchas com escalas 1:50 e 1:100 muda nas duas quando o projeto ou a vista muda; **aceitação 3**: salvar um projeto com pranchas pela `backup-versoes\0.2.0a11` (subprocesso), compor lá e aqui e comparar itens e avisos (iguais); `folha_da_vista` em 1:50 mede 60 mm numa parede de 3 m; vista vazia e pavimento excluído; chamadas de `planta.cena` por janela não aumentam em relação à a11.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** diário.

### Task 3: sólidos, câmera e linhas escondidas

**Files:** Create `desenho/solidos.py`, `desenho/ocultas.py`; Test `tests/test_ocultas.py`.

**Interfaces — Produces:**
- `solidos.Face(aneis: list[list[(x,y,z)]], normal: (x,y,z), tampa: bool = False)`.
- `solidos.paredes(p, pav, corte: float | None) -> (faces, arestas)`; `z` absoluto (cota do pavimento). Usa as junções acabadas de `juncoes`; fatia o volume nas alturas em que algo muda (peitoris, topos de vãos, alturas de parede, corte) e **funde faces coplanares vizinhas**, para não surgir risco horizontal entre fatias. `tampa=True` no topo criado pelo corte.
- `ocultas.Camera(giro)` com `projetar(ponto) -> (u, v, fundo)` (`fundo` maior = mais perto de quem olha), já multiplicado por √1,5.
- `ocultas.Anteparo(camera, faces)`: `dividir(a, b) -> (visiveis, escondidos)` (listas de segmentos 2D), `esconde(ponto) -> bool`, `area_visivel(face) -> geometria Shapely`. Só faces voltadas para quem olha (`normal · direção > 1e-9`); para cada face que cobre o segmento em planta de tela, é escondida a parte em que a profundidade da face supera a do segmento em mais de 1 mm (as duas variam linearmente ao longo dele). Pré-filtro por caixas (`shapely.STRtree`).

- [ ] **Step 1: testes.** Câmera: nos 4 cantos, um passo de 1 m em x, y ou z mede 1 m no desenho; z sobe no desenho; no canto sudoeste +x vai para a direita. Sólidos: parede 3 × 0,15 × 2,8 isolada tem as faces e 12 arestas, sem aresta no meio; com porta e janela, os vãos têm a largura, a altura e o peitoril certos; porta até o topo parte a parede; corte 1,2 gera tampa e nada acima de 1,2; corte acima da parede não gera tampa; peitoril acima do corte não abre vão; paredes em L, T e cruzadas sem face interna sobrando; sem paredes → listas vazias. Oclusão: cubo conhecido mostra 9 arestas e esconde 3; segmento atrás de uma parede sai escondido, à frente visível, atravessando é dividido no ponto certo; face de perfil não esconde nada. **Conferência independente (Review Focus 3):** em cena com três ambientes, portas e janelas, nos 4 cantos e em 10°, 90° e 200°, amostrar pontos de cada trecho visível (fora 2 mm das pontas) e lançar um raio 3D em direção a quem olha contra os triângulos dos sólidos, calculado no próprio teste: nenhum raio bate; e todo trecho dito escondido tem raio que bate.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** diário, com o tempo medido para o projeto de 150 pontos.

### Task 4: a cena do isométrico

**Files:** Create `desenho/isometrica.py`; Modify `desenho/vistas.py`, `desenho/folha.py`, `desenho/pintor_qt.py` se preciso; Test `tests/test_isometrica.py`.

**Interfaces:**
- Consumes: `solidos`, `ocultas`, `eletrodutos.pontos(p, d)` (percurso 3D), `planta.primitivas_elemento`, `planta.notacao`.
- Produces: `isometrica.cena(p, cat, vista, escala, detalhe, cache=None) -> list[Traco]` (a geometria recortada **não depende da escala** e fica no `cache`); `Traco.extra` ganha `largura` (mm), `tracejada`, `clara`; `isometrica.escondidos(p, cat, vista) -> int`.
- Regras: ponto preso a parede ancora na face (x, y, z do projeto) com 2 cm para fora, para a própria parede não o esconder quando a face está voltada para quem olha; símbolo virado para quem olha (o da planta, sem girar), com circuito e, no detalhe alto, «h=»; haste fina até o piso para ponto sem parede, se `hastes`; quadro como caixa com `largura × profundidade × altura_q`; painéis solares como na planta, no nível deles; eletrodutos pelo percurso 3D, divididos em visível e escondido; notação no meio do trecho; piso = contorno dos ambientes (recortado), nomes se `nomes`; camadas e disciplina como na planta; em `transparentes`, arestas claras e nada escondido; elétrica `escondida` não entra na lista.
- Folha: título com «nos eixos»; norte deitado no plano do piso; escala gráfica como hoje; avisos como hoje, mais `pontos-escondidos` (só tela) quando `ocultas == "escondida"` e houver.

- [ ] **Step 1: testes.** **Aceitação 1** (no PDF, 1:50: parede de 3 m no eixo x mede 60 mm ao longo do eixo; pé-direito 2,80 mede 56 mm); ponto a 0,30 e a 1,10 saem separados por 16 mm na vertical; mudar a altura muda o desenho; **aceitação 4 e 5** (3 modos de parede × 3 opções de ocultas); ponto atrás de parede é tracejado, e some só em `escondida`, com a contagem; ponto na face voltada para quem olha é visível; todos os eletrodutos aparecem (visível + escondido cobre o comprimento 3D); pavimento único e todos empilhados; disciplina dados não traz tomadas; sem paredes só com pontos; ângulo 90° (paredes de perfil); a geometria é calculada uma vez ao compor uma janela automática; três ambientes em menos de 2 s.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** exportar o isométrico do projeto de três ambientes (cópia) nos 4 cantos e nos 3 modos, **olhar as imagens** e corrigir com teste o que estiver errado ou ilegível; anotar os tempos (3 ambientes e 150 pontos).

### Task 5: vistas na tela

**Files:** Create `interface/papel.py`, `vista_desenho.py`, `painel_vista.py`, `vistas_ui.py`; Modify `janela.py`, `paineis.py`, `painel_prancha.py`, `pranchas_ui.py`, `vista_prancha.py`; Test `tests/test_interface_vistas.py`.

**Interfaces — Produces:**
- `janela.vista_aberta: str | None`, `janela.vistas_abertas: list` (não vão para o projeto); `janela.tela -> "planta" | "prancha" | "vista"`.
- Abas: pavimentos, pranchas e vistas abertas (`tabData=("vista", id)`, com botão de fechar só nelas).
- `janela.vistas` (`ControleVistas`): `nova_isometrica()`, `nova_planta()`, `abrir(id)`, `fechar(id)`, `duplicar(id=None)`, `renomear(nome=None, id=None)`, `excluir(id=None)` (confirmação cita as pranchas), `colocar(prancha_id=None, vista_id=None)` (sem prancha: pergunta; opção «prancha nova»), `inserir(vista_id=None)` (na prancha aberta: pergunta a vista).
- Navegador: «Vistas», com «Plantas» e «Isométricos».
- Painel da vista: nome, título, pavimento (isométrico: «Todos»), disciplina, camadas, detalhe, fundo; isométrico: canto, ângulo, paredes, altura do corte, instalação escondida, nomes, hastes; contagem de escondidos; pranchas em que está. Painel da janela: vista (trocável), botão «Abrir a vista», escala, posição, tamanho, título visível, contorno, norte, escala gráfica, centralizar.
- Comando de desenho ou lançamento numa vista volta à planta, como na prancha; `apagar` numa vista não apaga nada; `confirmar_pendente` vale também no painel da vista.

- [ ] **Step 1: testes:** criar isométrico abre a aba e mostra desenho; fechar a aba; reabrir pelo navegador; cada campo do painel muda a vista; valor absurdo avisa e volta; duplicar, renomear, excluir em uso (confirma citando pranchas; recusar não muda; desfazer volta); colocar em prancha existente e nova; inserir na prancha; desfazer que apaga a vista aberta; excluir pavimento da vista aberta; abrir outro projeto limpa as abas; texto digitado não se perde (Review Focus 5); comandos da planta voltam à planta.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar; a lógica nova fica nos arquivos novos.
- [ ] **Step 4:** suíte, código 0.
- [ ] **Step 5:** diário.

### Task 6: comandos no layout do programa

**Files:** Create `interface/barra_tela.py`; Modify `faixa.py`, `janela.py`, `vista_prancha.py`, `vista_desenho.py`, `paineis.py`, `app.py`; Test `tests/test_interface_layout.py`.

**Interfaces — Produces:**
- Aba «Vistas» na faixa (antes de «Pranchas»): Criar (Isométrico, Planta), Vista (Duplicar, Renomear, Excluir, Fechar), Usar (Colocar na prancha, PDF da vista). Aba «Pranchas» ganha «Inserir vista». **Faixa, barra e menus usam as mesmas `QAction`.**
- `janela.barra_tela` (`BarraTela`, um `QToolBar` por tela, com o excedente no botão do próprio Qt): vista → canto, paredes, altura, instalação escondida, detalhe, ver tudo, aproximar, afastar, colocar na prancha; prancha → inserir vista, janela de planta, enquadrar, duplicar e excluir janela, editar carimbo, ver a folha, aproximar, afastar, PDF. Na planta fica escondida.
- «PDF da vista»: pergunta o arquivo e a escala, e grava uma folha só com o desenho, com o aviso de prévia.
- Faixa troca de aba ao entrar em prancha ou vista e devolve a anterior ao voltar à planta.
- `barra_tela.atualizar_estado()`: apaga o que não vale e põe a dica do que falta.
- `janela.menu_de(alvo) -> list[QAction]` para janela da prancha, folha, vista e itens do navegador; o botão direito só mostra essa lista.
- `Faixa`: quando uma aba não cabe, botão «mais» fixo à direita com menu das ações que ficaram fora; `faixa.alcancaveis(aba) -> set[str]`.

- [ ] **Step 1: testes:** troca automática e devolução da aba; ações apagadas com dica nos casos (sem janela selecionada, sem prancha, sem vista); barra muda com a tela e não aparece na planta; cada controle da barra altera o modelo e acompanha desfazer; barra refeita dentro do próprio sinal não quebra; menus contêm só ações que existem na faixa, na barra ou no painel; **aceitação 10**: com a janela em 1366 × 768, criar isométrico, trocar o canto, colocar na prancha, enquadrar e gerar PDF acionando **apenas botões visíveis ou itens do menu «mais»**, e toda ação das abas Vistas e Pranchas está em `alcancaveis`.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar. Acrescentar ao autoteste: criar isométrico, colocar numa prancha, exportar o PDF — linha `vistas: isométrico em prancha e PDF: ok`.
- [ ] **Step 4:** suíte e autoteste fora da tela (`QT_QPA_FONTDIR`), código 0.
- [ ] **Step 5:** capturar com `QT_QPA_PLATFORM=windows`, em 1366 × 768, a vista e a prancha do projeto de três ambientes; **olhar** e corrigir com teste; medir abrir a vista e um ajuste.

### Task 7: revisão final

- [ ] Revisor independente (modelo opus) sobre o `diff` contra `backup-versoes\0.2.0a11`, com a spec, o Review Focus e as linhas `Ruling:`; só a pasta de rascunho para arquivos temporários; sem `%APPDATA%`.
- [ ] Um único passo de correções para Crítico e Importante, cada um com teste visto falhar; menores adiados; suíte verde.

### Task 8: versão 0.2.0a12

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md` (acrescentar «vistas e isométrico»), `tests/test_interface.py`.
- [ ] Cópia do projeto de três ambientes: mesmos circuitos, cabos e materiais da 0.2.0a11.
- [ ] `docs/conferencia-0.2.0a12.md`: aceitação da etapa 1, arquivo que não volta, escolhas de desenho para ele conferir, limites.
- [ ] Gerar o instalador. **Instalar só se o usuário pedir.**
