# EletricaBIM 0.2.0a4, distribuição de eletrodutos: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** um eletroduto por circuito saindo do quadro, em curvas Bézier, com menos cruzamentos, ligação pela parede e edição por pontos de controle.

**Architecture:** o `Eletroduto` passa a ter circuito e curva (trechos antigos continuam como poligonal). Três módulos novos sem Qt separam geometria (`modelo/curvas.py`), regras de ligação (`modelo/regras.py`) e escolha do traçado (`modelo/tracado.py`). A fiação passa a usar um grafo por circuito.

**Tech Stack:** Python 3.13, Shapely e PySide6 já instalados; pytest; PyInstaller e NSIS.

**Spec:** `docs/2026-11-27-eletrodutos-projeto.md` (aprovado; A19). Onde o plano e a especificação divergirem, vale a especificação.

## Global Constraints

- "Cada eletroduto pertence a **um** circuito e leva só os condutores dele."
- "De cada quadro sai exatamente um eletroduto por circuito."
- Arandela: "Só fim: exatamente um eletroduto."
- "A curva desenhada é a curva calculada." Comprimento = curva + descidas.
- Trecho de parede alonga em planta **no máximo 2%**; não dobra cantos; não atravessa porta; não atravessa janela quando a altura do trecho cai dentro dela.
- Penalidade por cruzamento **3 m**; aviso com **mais de 6** eletrodutos numa caixa; os dois ajustáveis e marcados como critério de projeto.
- Mesmas entradas, mesmo resultado. 20 circuitos e 150 pontos em até **10 s** neste computador.
- Trecho com distância em planta maior que **10 cm** nunca é reto (exceto o antigo, não convertido).
- PE em todo trecho (C13). `modelo` e `calculo` sem Qt. Textos em português.
- Nenhum download. Sem git: no lugar de commit, suíte inteira ao fim de cada tarefa: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests` com código 0. Situação inicial: 389 aprovados.
- Testes que dependem do traçado antigo (trecho com dois circuitos, vértices intermediários) passam a montar um trecho **antigo** direto, com `Eletroduto(...)` sem `circuito` nem `curva`. Nenhum teste é apagado sem um substituto; cada troca é registrada no ledger com o motivo.

## Review Focus

1. Cômodo sem caixa de teto, ou ponto fora de qualquer ambiente: todo ponto é ligado, ou há aviso com o motivo. Teste na tarefa 5.
2. Circuito só de tomadas, sem nenhuma luz própria: usa caixas de teto de outros como passagem. Teste na tarefa 5.
3. Trocar o circuito de um ponto já ligado, ou remover o circuito: nada é apagado; o trecho é avisado e o cálculo não quebra. Teste na tarefa 3.
4. Duas caixas no mesmo ponto em planta (tomada sobre interruptor): sem divisão por zero, comprimento igual à diferença de altura mais o que houver. Teste na tarefa 1.
5. Lançar de novo com trechos manuais já formando parte da árvore: não cria anel nem segunda saída do quadro. Teste na tarefa 5.

---

### Task 0: cópia de segurança

- [ ] Copiar `eletricabim`, `tests`, `pyproject.toml` e `README.md` para `backup-versoes\0.2.0a3\` (se existir, parar) e conferir a lista de arquivos `.py`.
- [ ] Criar `backup-versoes\progresso-0.2.0a4.md` (ledger).

### Task 1: curva no modelo e no arquivo

**Files:** Create `eletricabim/modelo/curvas.py`, `tests/test_curvas.py`. Modify `modelo/projeto.py` (`Eletroduto`), `modelo/eletrodutos.py` (`pontos`, `comprimento`, `comprimento_horizontal`), `arquivos/ebim.py`, `tests/test_arquivos.py`.

**Interfaces — Produces:**
- `Eletroduto` ganha `circuito: str = ""`, `curva: list | None = None` (`[[t1, s1], [t2, s2]]`), `via: str = "laje"` (`"laje"`|`"parede"`), `tipo: str = "circuito"` (`"circuito"`|`"alimentador"`|`"outro"`; `"outro"` = dados, solar e aterramento).
- Controle em coordenadas relativas à corda A→B: `C = A + t·(B−A) + s·perp(B−A)`, com `perp(x, y) = (−y, x)`. Assim a forma acompanha as caixas sem código extra.
- `curvas.controles(a, b, curva) -> (c1, c2)`; `curvas.relativa(a, b, c1, c2) -> list`; `curvas.amostrar(a, c1, c2, b, n=48) -> list`; `curvas.comprimento(a, c1, c2, b) -> float` (erro < 1 mm em corda de até 20 m); `curvas.dividir(a, c1, c2, b, t) -> (quatro_pontos, quatro_pontos)` (de Casteljau).
- `ed.pontos(p, d)`: com `curva`, devolve a poligonal 3D descida → curva na cota do trecho → descida; sem `curva`, o comportamento atual. Cota do trecho: `laje` = piso + pé-direito; `parede` = `ed.cota_do_trecho(p, d) -> float` (tarefa 2; até lá, a menor das duas pontas).
- `ed.pontos_em_planta(p, d) -> list[(x, y)]`.
- `ebim.VERSAO = 4`; `abrir` grava em `projeto.formato_origem: int` (atributo fora de `para_dict`).

- [ ] Testes primeiro, com estas asserções:
  - `test_curva_reta_tem_o_comprimento_da_corda`: `s=0` → 5.0 para (0,0)–(3,4).
  - `test_comprimento_confere_com_soma_fina`: contra 20000 segmentos, tolerância 0.001.
  - `test_forma_acompanha_as_pontas`: girar e mover A e B leva os controles pela mesma transformação.
  - `test_dividir_preserva_o_comprimento`: soma das partes = todo (±0.001).
  - `test_caixas_no_mesmo_ponto_so_descem`: A=B em planta, alturas 0.3 e 1.1 → comprimento 0.8, sem exceção.
  - `test_comprimento_do_eletroduto_e_curva_mais_descidas`.
  - arquivo: ida e volta dos campos novos; `VERSAO == 4`; um corpo com `versao` 3 abre com `curva is None` e `formato_origem == 3`.
- [ ] Ver falhar, implementar, suíte com código 0.

### Task 2: regras de ligação

**Files:** Create `modelo/regras.py`, `tests/test_regras.py`. Modify `modelo/eletrodutos.py` (`eh_teto`, `novo_eletroduto`, novos comandos), `dados/catalogo.json` (`caixa_passagem` e `caixa_passagem_maior`: parâmetro `local`, opções `parede`|`teto`, padrão `parede`), `modelo/operacoes.py` (`novo_elemento`: caixa a mais de 0,8 m de qualquer parede nasce `local="teto"` e solta, com altura do pé-direito).

**Interfaces — Produces:**
- `regras.papel(p, cat, e) -> str`: `"quadro"`, `"passagem_teto"` (luz de teto e caixa de teto, inclusive automática e solta na altura do pé-direito de arquivo antigo), `"teto_proprio"`, `"parede"`, `"arandela"`, `"caixa_parede"`.
- `regras.circuitos_do_ponto(p, cat, e) -> set[str]`: o `circuito` do ponto; interruptor: os circuitos das luzes de **todos** os comandos em que está.
- `regras.trecho_parede(p, cat, a, b) -> float | None`: a cota absoluta em que o trecho de parede pode correr (a mais baixa livre das duas) ou `None` se não for permitido (paredes ou faces diferentes, papéis, porta no intervalo, janela na cota). Independe da ordem de `a` e `b`.
- `regras.tipo_de_trecho(cat, a, b) -> str`: `alimentador` (quadro–quadro, ou medidor/padrão de entrada–quadro), `outro` (qualquer ponta de Dados, Solar ou Aterramento), senão `circuito`.
- `regras.circuito_sugerido(p, cat, a, b) -> tuple[str, bool]`: `(sugestão, é_certo)`. Certo só quando uma ponta `parede` ou `arandela` tem exatamente um circuito (se as duas tiverem, a interseção de um só). Sugestão incerta: o do destino, senão o da origem, senão `""`.
- `regras.problemas(p, cat, d) -> list[Problema]`, com `Problema(codigo: str, texto: str, recusa: bool)`. `recusa=True` só para: `arandela-dupla`, `ponto-de-outro-circuito`, `segunda-saida`, `quadro-de-outro-circuito`. Avisos: `parede-proibida`, `laje-outro-comodo`, `anel`, `caixa-parede`, `teto-de-outro-circuito`.
- `ed.novo_eletroduto(p, cat, origem, destino, circuito=None, via=None, curva=None, automatico=False) -> Eletroduto`: define `tipo`; para `circuito`, usa a sugestão certa ou levanta `ErroOperacao` pedindo o circuito; `via` padrão `parede` se `trecho_parede` aceitar, senão `laje`; `curva` padrão `[[1/3, 0.15], [2/3, 0.15]]` na laje e arco de parede (`|s| = 0.10`, para o lado da face) na parede; recusa o mesmo par **no mesmo circuito** e os problemas com `recusa=True`.
- `ed.definir_circuito(p, cat, did, nome)`, `ed.mover_controle(p, did, indice, xy)`, `ed.converter_em_curva(p, cat, did)` (só trecho com um circuito). Os três marcam `automatico=False`.
- `ed.definir_fiacao` recusa condutor de outro circuito num trecho com circuito.
- Remover `inserir_vertice`, `mover_vertice` e `excluir_vertice` só se nada mais usar; trecho antigo não é editável vértice a vértice (converter ou apagar). Registrar no ledger.

- [ ] Testes: um por recusa e por aviso; `trecho_parede` com tomada 0.30 e arandela 2.00 e janela (peitoril 1.0, altura 1.0) no meio: devolve a cota 0.30; com porta no meio: `None`; trocar a ordem dá o mesmo; dois eletrodutos entre as mesmas caixas com C1 e C2 aceitos, o terceiro com C1 recusado; interruptor em dois comandos (C1 e C2) devolve `{"C1","C2"}`; alimentador QD-1–QD-2 criado sem circuito; arco de parede com comprimento em planta ≤ 1,02 × corda.
- [ ] Suíte com código 0.

### Task 3: fiação, continuidade, trechos antigos e avisos

**Files:** Modify `calculo/fiacao.py`, `calculo/cabos.py`, `calculo/do_projeto.py`, `calculo/circuitos.py` (`Aviso.itens: tuple = ()`; `Config.penalidade_cruzamento = 3.0`, `Config.max_eletrodutos_caixa = 6`, se `Config` for o lugar usado por `el.config`), `modelo/eletrico.py` (`remover_circuito` limpa o `circuito` dos trechos). Create `calculo/migracao.py`, `tests/test_fiacao_por_circuito.py`.

**Interfaces — Consumes:** tarefas 1 e 2. **Produces:**
- `fiacao.grafo_do_circuito(p, cat, nome) -> (grafo, usa_antigo: bool)`: só os trechos `tipo="circuito"` com `circuito == nome`. Se eles não ligarem ao quadro todos os pontos e os interruptores dos comandos do circuito, acrescenta os **marcados** (trecho de circuito com `circuito == ""`) e devolve `usa_antigo=True` se algum for usado.
- Circuito que usa trecho marcado: aviso `trecho-antigo` com gravidade `erro` (invalida).
- Avisos novos, todos gravidade `aviso`, com `itens` = ids: `cruzamento` (dois ids; usa `tracado.cruzamentos`, tarefa 4 — nesta tarefa, deixar o ponto de chamada e o teste para a 4), `caixa-cheia`, os de `regras.problemas` (em trecho com circuito, inclusive os de recusa que surgirem por mudança posterior, como `trecho-proibido`), `trecho-marcado`.
- Trechos `alimentador` e `outro`: fora da fiação de circuitos e sem aviso de erro; alimentador continua entrando em cabos pelo comprimento informado no quadro, como hoje.
- `migracao.migrar(p, cat) -> int`: para `formato_origem < 4`, calcula a fiação **pelo método antigo** (grafo único; manter essa função privada no módulo) e preenche `circuito` onde houver exatamente um; classifica `tipo`. Não altera vértices. Devolve quantos ficaram marcados.

- [ ] Testes: dois circuitos entre as mesmas caixas, cada trecho só com os seus condutores e um PE; trecho antigo misto sozinho → os dois circuitos inválidos com `trecho-antigo`; acrescentar trechos próprios → válidos quanto a isso e o antigo vira `trecho-marcado`; migração preenche o de um circuito e marca o misto, sem mudar vértices; trocar o circuito de um ponto ligado e remover um circuito não quebram `calcular_projeto` nem `cabos.relacao` e geram aviso; os dois casos de fiação da seção 9 do documento principal continuam iguais; metros da relação = curva (soma fina independente, ±0.01) + descidas; caixa com 7 eletrodutos gera `caixa-cheia`, com 6 não.
- [ ] Suíte com código 0.

### Task 4: escolha das curvas

**Files:** Create `modelo/tracado.py`, `tests/test_tracado.py`. Modify `calculo/fiacao.py` (aviso `cruzamento`).

**Interfaces — Produces:**
- `tracado.cruzam(a: list, b: list, comuns: list, folga: float = 0.05) -> bool`: poligonais em planta; ignora toques a menos de `folga` de uma caixa comum.
- `tracado.cruzamentos(p, pav) -> list[tuple[str, str]]`: só `via="laje"` (e antigos pela laje), ordenados.
- `tracado.Escolha(curva: list, nota: float, cruzados: tuple)`.
- `tracado.escolher_curva(a, b, obstaculos: list, area, penalidade: float, descidas: float = 0.0) -> Escolha`: `obstaculos` = `[(id, poligonal, caixas)]`; `area` = polígono Shapely da área construída ou `None`. Candidatas: `s ∈ ±{0.08, 0.15, 0.25, 0.35}` simétricas, mais as assimétricas `(s, 2s)` e `(2s, s)` para `0.08` e `0.15`. Nota = comprimento + descidas + `penalidade` × cruzamentos + 100 × (curva fora da área) + 100 × (a menos de 0,15 m de outra curva no meio do trecho). Empate: menor `|s|`, depois `s` positivo.

- [ ] Testes: sem obstáculo, escolhe `|s| = 0.08` e a curva não é reta (controle a mais de 2 mm da corda quando a corda passa de 0,10 m); obstáculo cruzando um lado, escolhe o outro; duas chamadas iguais dão o mesmo resultado; curva já ocupada entre as mesmas caixas: a segunda fica separada; área construída em L: não sai dela; toque numa caixa comum não é cruzamento.
- [ ] Suíte com código 0.

### Task 5: lançamento automático novo

**Files:** Modify `modelo/eletrodutos.py` (substituir `_custo` e `lancar_automatico`; se o arquivo passar de ~450 linhas, mover o automático para `modelo/automatico.py` mantendo `ed.lancar_automatico`). Test `tests/test_automatico.py`.

**Interfaces — Produces:** `ed.lancar_automatico(p, cat) -> {"eletrodutos": int, "avisos": [str]}` (assinatura atual).

Algoritmo (as regras vêm da seção 3 e 4 da especificação):
1. Apagar automáticos. Trechos marcados (antigos mistos) são ignorados por completo.
2. Por pavimento e quadro: caixas automáticas de teto nos cômodos com ponto de parede e no do quadro, como hoje.
3. Circuitos em ordem `el.ordem`. Para cada um, árvore a partir do quadro: manuais do circuito entram de graça; arestas permitidas: quadro → teto (qualquer cômodo, **um só** por circuito); teto ↔ teto; teto → parede/arandela do mesmo cômodo; parede → parede/arandela por `trecho_parede`; arandela nunca é origem. Custo de cada aresta = nota de `escolher_curva` contra tudo que já foi traçado.
4. A saída do quadro é escolhida construindo a árvore para cada uma das 4 saídas candidatas mais baratas e ficando com a menor nota total. Passagem de outro circuito sem uso como caminho é podada (nenhuma folha que não seja ponto do circuito).
5. Comando com luzes de circuitos diferentes: não traçar e avisar. Interruptor de vários circuitos entra na árvore de cada um.
6. Trecho com curva em planta > 15 m: dividir com `curvas.dividir` e caixa de teto sobre a curva, reaproveitando caixa a menos de 0,30 m. Só na laje.
7. Revisão: até 3 voltas; refazer cada circuito que tenha cruzamento, na ordem, e aceitar só se a soma das notas do projeto diminuir.
8. Ponto não ligado: aviso com o motivo (sem quadro no pavimento, quadro não lançado, comando misto, sem caminho permitido).
Empates sempre por ordem numérica dos ids.

- [ ] Cena de aceitação como fixture `cena_aceitacao(obra)`: sala (0,0)–(4,4) e quarto (4,0)–(8,4); quadro em (0.2, 2.0); C1: luzes em (2,2) e (6,2), interruptor na parede de baixo da sala em x=1.0 comandando as duas e uma arandela na mesma parede e face em x=3.0; C2: tomadas na parede de cima em x=1.5 e 2.8 (sala), outra em x=6.5 (quarto) e uma na parede de baixo do quarto em x=7.0; porta de 0,80 centrada em x=2.0 na parede de baixo, entre interruptor e arandela. Um teste por item 1 a 7, 11 e 13 da seção 8; item 6 = nenhum trecho `parede` entre interruptor e arandela. A cena é fixada assim; **se não sair sem cruzamentos, corrigir o algoritmo, não a cena** (se for geometricamente impossível, parar e avisar o usuário).
- [ ] Mais testes: Review Focus 1, 2 e 5; trecho de 20 m ganha caixa sobre a curva e a soma dos comprimentos se conserva (±0.01); manual ajustado idêntico após relançar (item 8); mover tomada mantém `curva` (item 9); projeto antigo misto relançado fica válido quanto à separação (item 12); gerador com 20 circuitos e 150 pontos em 8 cômodos lançado em < 10 s e igual em duas execuções.
- [ ] Suíte com código 0. Registrar no ledger o tempo medido.

### Task 6: desenho e edição na tela

**Files:** Modify `desenho/planta.py` (`percurso_em_planta`, `escolher`, textos), `interface/vista.py` (`alcas`), `interface/ferramentas.py` (`Selecionar`, `TracarEletroduto`), `interface/paineis.py` (`_eletroduto`), `interface/paineis_eletricos.py` (clique no aviso seleciona `itens`), `interface/painel_circuitos.py` (`DialogoParametros`: penalidade e máximo por caixa, rotulados "critério de projeto"), `interface/janela.py` (`perguntar_circuito_trecho(opcoes: list, sugestao: str) -> str | None`; chamar `migracao.migrar` ao abrir e na recuperação, com mensagem quando houver marcados). Test `tests/test_interface_eletrodutos.py`.

- Curva desenhada = `ed.pontos_em_planta` (pontas na posição das caixas, não no centro do símbolo).
- Alças: `("c", 0|1, ponto)` para os dois controles, ligadas à ponta por linha guia. Trecho antigo: sem alças.
- Ferramenta: dois cliques (origem, destino); clique no vazio avisa que é preciso uma caixa. Para `tipo="circuito"` sem circuito certo, perguntar com a lista de circuitos e a sugestão; cancelar não cria. Depois de criar, a origem seguinte é o destino. A curva do manual novo vem de `escolher_curva`.
- Propriedades: circuito (seletor), passagem "laje/parede" (só leitura), comprimento "curva + descidas, sem sobra", botão **Converter em curva** só no antigo de um circuito.

- [ ] Testes: dois cliques criam curva com circuito; destino em luz pergunta e cancelar não cria; arrastar alça muda a curva e marca manual; clique sobre o meio da curva (não sobre a corda) seleciona; duas curvas entre as mesmas caixas são selecionáveis cada uma; recusa mostra mensagem; trocar circuito nas propriedades; converter em curva; clique em aviso de cruzamento seleciona os dois; abrir arquivo formato 3 com misto mostra a mensagem e não muda vértices.
- [ ] Suíte com código 0.
- [ ] Capturas em 1360×800 (plataforma `windows`, destruindo a janela antes de sair): a cena de aceitação lançada, a mesma com um trecho selecionado e o painel Avisos. Olhar: curvas visíveis e separadas, nenhuma passando por arandela, textos legíveis. Anotar no ledger o que estiver ruim.

### Task 7: versão 0.2.0a4

**Files:** `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py` (versão no título), `interface/app.py` (autoteste: conferir que todo eletroduto de circuito tem `curva` e um circuito), `docs/plano-0.2.0.md`; Create `docs/conferencia-0.2.0a4.md`.

- [ ] Suíte com código 0; versão trocada; autoteste atualizado.
- [ ] Conferência para o usuário: os 14 itens da seção 8 em linguagem de tela, o que só ele pode julgar (desenho e mouse), e os limites: formato 4 não abre em versões antigas; parede não dobra cantos; textos podem se sobrepor; mínimo de cruzamentos não é garantido.
- [ ] `construir.py` → `instalador\saida\EletricaBIM-0.2.0a4-instalador.exe`, sem apagar os anteriores. Parar. **Instalar só com o pedido do usuário.**

## Fora deste plano

Teste e análise de circuitos, arquitetura, prumadas, dobra de canto na parede e a melhoria geral dos cruzamentos (caminho B).
