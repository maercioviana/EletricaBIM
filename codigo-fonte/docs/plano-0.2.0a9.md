# Arquitetura, etapa 2: portas e janelas (0.2.0a9) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** escolher o modelo da porta ou janela, colocá-la na medida e corrigi-la direto na planta.

**Architecture:** a esquadria continua sendo uma `Abertura` com `tipo` «porta» ou «janela» e ganha `modelo`; tudo que é geometria (desenhos, distâncias livres, deslizar, interruptor atrás da folha) fica em um módulo novo sem Qt, `modelo/esquadrias.py`; a tela reaproveita a barra de opções e as cotas temporárias da etapa 1.

**Tech Stack:** Python 3.13, PySide6, Shapely, pytest. Nenhum download.

**Spec:** `docs/2026-11-27-portas-janelas-projeto.md` (A23). Continuam valendo as regras da seção 7 de `docs/2026-11-27-arquitetura-projeto.md`.

## Global Constraints

- Medidas iniciais (largura × altura / peitoril), editáveis, não são norma: porta `1_folha` 0,90×2,10; `2_folhas` 1,60×2,10; `correr` 2,00×2,10; `vao` 1,00×2,10. Janela `correr` 1,20×1,00/1,10; `basculante` 0,60×0,60/1,60; `maxim_ar` 0,80×0,60/1,50.
- Esquadrias antigas: porta `1_folha`, janela `simples`, **desenhadas exatamente como na 0.2.0a8**. `simples` não é oferecida para lançar.
- Para eletrodutos pela parede, as regras não mudam: toda porta (inclusive vão livre) é porta; toda janela é janela.
- Nada é apagado por uma edição; camada travada recusa; cada operação é um Desfazer; recusa não muda nada.
- Formato do arquivo 5 → **6**.
- Aviso de interruptor: código `interruptor-atras-da-porta`, gravidade `aviso`; o texto diz que é critério de projeto, não norma.
- Portas e janelas continuam fora da lista de materiais.
- Interface em português. Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a8\`; diário `backup-versoes\progresso-0.2.0a9.md`.

## Review Focus

1. Paredes desenhadas ao contrário e inclinadas: o lado do cursor, as setas, as distâncias e o aviso do interruptor continuam corretos. Testes nas tarefas 2, 3, 4 e 5.
2. Parede com divisórias chegando no meio, cantos inclinados e várias esquadrias: a distância livre vai à **face** do que está mais perto; sem obstáculo, à ponta. Teste na tarefa 2.
3. Arrastar para outra parede onde não cabe, para outro pavimento, para o vazio ou em camada travada: nada muda. Testes nas tarefas 2 e 5.
4. Digitação errada na barra, na distância e na cota (vazio, texto, zero, negativo, enorme): mensagem, nada muda, a ferramenta continua. Testes nas tarefas 4 e 5.
5. Desfazer, trocar de projeto ou de ferramenta com o campo de cota aberto ou com a esquadria selecionada: sem erro e sem aplicar em item que sumiu. Teste na tarefa 5.

## Convenções

`lado = +1` é a esquerda do sentido `(x1,y1) → (x2,y2)` da parede. «Antes» é o lado do vão voltado para o começo da parede; «depois», para o fim.

---

### Task 0: cópia de segurança

- [ ] Copiar para `backup-versoes\0.2.0a8\`; criar o diário; suíte código 0.

### Task 1: modelos, desenho e formato 6

**Files:** Create `modelo/esquadrias.py`, `tests/test_esquadrias_modelo.py`. Modify `modelo/projeto.py` (`Abertura.modelo: str = ""`), `modelo/operacoes.py`, `modelo/paredes.py` (cópia, espelho e união mantêm o modelo), `desenho/planta.py`, `arquivos/ebim.py`.

**Interfaces — Produces:**
- `esquadrias.Modelo(id, tipo, rotulo, largura, altura, peitoril, usa_lado: bool, usa_dobradica: bool)`; `esquadrias.MODELOS: tuple` (os 7 lançáveis mais `simples`); `esquadrias.lancaveis(tipo) -> list[Modelo]`; `esquadrias.modelo_de(ab) -> Modelo` (vazio ou desconhecido: `1_folha`/`simples`).
- `esquadrias.desenho(w, ab) -> list[tuple[list[ponto], bool]]` (linha, tracejada). `planta._esquadria(w, ab)` devolve só as linhas; a planta marca `tracejada`.
- `op.nova_abertura(..., modelo="")` e `op.trocar_modelo(p, abertura_id, modelo)` recusam modelo de outro tipo.

- [ ] Testes: arquivo formato 5 (montado sem a chave) abre e o desenho de porta e janela é **igual ponto a ponto** ao da 0.2.0a8, nas quatro combinações de lado e dobradiça; formato 6 guarda o modelo; 7 recusado. Para cada modelo: o desenho fica dentro da faixa do vão ao longo da parede (folhas e arcos podem sair de lado); `2_folhas` tem dois arcos de raio `largura/2` com pivôs nas duas ombreiras; `correr` tem duas folhas sobrepostas no meio e uma seta que inverte com `dobradica` e muda de face com `lado`; `vao` só linhas tracejadas; `basculante` e `maxim_ar` têm o V do lado `lado`, o de `maxim_ar` tracejado. `trocar_modelo` mantém posição e medidas; porta→janela recusado. `copiar`, `espelhar` (reflexo exato do desenho para todos os modelos, em eixo a 45°), `dividir` e `unir` mantêm o modelo.
- [ ] Ver falhar, implementar, suíte código 0 (testes que esperavam formato 5 passam a 6).

### Task 2: distâncias livres, colocar na medida, deslizar e inverter

**Files:** Modify `modelo/esquadrias.py`. Test `tests/test_esquadrias_distancias.py`.

**Interfaces — Produces:**
- `esquadrias.ocupados(p, parede_id, ignorar=None) -> list[tuple[float, float]]`: faixas ao longo do eixo tomadas por pontas da parede, faces das paredes que chegam ou cruzam (em encontro inclinado: `meia espessura / |seno|` a partir do cruzamento dos eixos) e outras esquadrias.
- `esquadrias.distancias(p, parede_id, centro, largura, ignorar=None) -> tuple[float, float]` (antes, depois), face a face.
- `esquadrias.centro_a_distancia(p, parede_id, s_cursor, largura, valor, ignorar=None) -> float`: a `valor` livre do obstáculo mais próximo do cursor.
- `op`-style, em `esquadrias`: `mudar_distancia(p, abertura_id, lado: "antes"|"depois", valor)`; `deslizar(p, abertura_id, parede_id, centro, lado=None)` (mesmo pavimento; `lado` novo só ao trocar de parede); `inverter(p, abertura_id, o_que: "lado"|"dobradica")`.
- Todos recusam com `ErroOperacao` (não cabe, sobrepõe, outro pavimento, camada travada, valor inválido) usando `op._validar_abertura`.

- [ ] Testes: sala 3×3 livres com paredes de 15 cm: `centro_a_distancia` com 0,15 junto a cada canto dá ombreira a 0,15 da face; divisória chegando no meio (nas duas faces, parando na face ou no eixo) limita a distância nos dois lados; parede que cruza; parede a 60° (distância ao ponto em que a face dela corta o eixo); outra esquadria como obstáculo; ponta livre; resultados iguais com a parede desenhada ao contrário, trocando antes/depois (Review Focus 1 e 2); `mudar_distancia` 0,60 desliza e só ela muda; `deslizar` para outra parede e para onde não cabe, outro pavimento e camada travada: sem mudança (Review Focus 3); `inverter` duas vezes volta.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 3: aviso de interruptor atrás da porta

**Files:** Modify `modelo/esquadrias.py`, `calculo/do_projeto.py`. Test `tests/test_esquadrias_aviso.py`.

**Interfaces — Produces:** `esquadrias.interruptores_atras(p) -> list[tuple[str, str]]` (id do interruptor, id da porta). `do_projeto.entradas` acrescenta um `Aviso("interruptor-atras-da-porta", "aviso", "projeto", texto, (interruptor, porta))` por par — aparece mesmo sem eletrodutos.

Regra: porta `1_folha` ou `2_folhas`; interruptor preso na mesma parede ou trecho alinhado, na face para onde a porta abre, além da ombreira da dobradiça, a até uma largura de folha dela (`2_folhas`: folha = `largura/2`, dos dois lados).

- [ ] Testes: do lado da dobradiça avisa; do lado da fechadura, na outra face, além de uma folha, em porta de correr ou vão livre, em janela ou em parede de canto: não; vale com `dobradica "fim"`, com `lado -1`, com a parede ao contrário e com o interruptor num trecho dividido (Review Focus 1); `2_folhas` avisa dos dois lados; `calcular_projeto` traz o aviso com os dois ids e o texto contém «critério de projeto»; o painel de avisos seleciona os dois.
- [ ] Ver falhar, implementar, suíte código 0 (conferir testes existentes que contam avisos).

### Task 4: tela, colocar esquadria

**Files:** Modify `interface/barra_opcoes.py`, `interface/ferramentas.py` (`InserirAbertura`), `interface/vista.py`, `interface/janela.py`, `interface/icones.py` se preciso. Test `tests/test_interface_esquadrias.py`.

**Interfaces — Produces:** barra nos modos `"porta"` e `"janela"`: `barra.esquadria() -> tuple[str, float, float, float]` (modelo, largura, altura, peitoril; `ErroOperacao` se ilegível), `barra.definir_esquadria(modelo=None, largura=None, altura=None, peitoril=None)` (textos). `InserirAbertura.valor(v)`, `InserirAbertura.alternar_dobradica()`, `InserirAbertura.previa() -> dict | None` (parede, centro, lado, dobradica, antes, depois).

- Porta esconde Peitoril. Trocar de modelo repõe as medidas dele; senão ficam como foram digitadas.
- Lado = lado da parede em que está o cursor. Tab alterna a dobradiça, com o foco na planta ou na linha de comando, só enquanto a ferramenta está ativa.
- Prévia: o desenho do modelo, em azul, e as duas distâncias livres. Número digitado com o cursor sobre uma parede coloca a essa distância; fora de parede, mensagem.

- [ ] Testes por tela: cada um dos 7 modelos é lançado pela barra; cursor de cada face define `lado`, com a parede nos dois sentidos; Tab muda a dobradiça nos dois focos e não faz nada fora da ferramenta; digitar `0,15` perto do canto; barra com texto, `0`, `-1`, `900`, vazio, e distância que não cabe: mensagem, nada muda, ferramenta ativa (Review Focus 4); medidas lembradas até trocar de modelo.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 5: tela, corrigir na planta

**Files:** Modify `interface/cotas_temporarias.py`, `interface/vista.py`, `interface/ferramentas.py` (`Selecionar`), `interface/paineis.py`, `interface/app.py` (autoteste lança uma porta de 2 folhas, edita a distância e inverte). Test `tests/test_interface_esquadrias.py`.

**Interfaces — Produces:** `cotas_temporarias.cotas_abertura(p, abertura_id) -> list[Cota]` (`tipo`: `"antes"|"depois"|"largura"`; distância negativa não é mostrada); `vista.setas() -> list[tuple[str, QRectF]]` (`"lado"`, `"dobradica"`, conforme o modelo); `vista.editar_cota` passa a servir aos dois.

- Com uma esquadria selecionada: cotas e setas. Arrastar a esquadria desliza; soltar sobre outra parede do pavimento a transfere, abrindo para o lado em que foi solta; soltar no vazio não muda.
- Propriedades: campo Modelo (inclui «simples» só quando a janela já é simples). Os campos «Abre para» e «Dobradiça» continuam.
- O campo de cota fecha ao girar a roda (correção do menor adiado da 0.2.0a8).

- [ ] Testes: cota `0,60` antes e depois; largura mantém o centro; setas por clique, um Desfazer cada, e as setas certas por modelo; arrasto na mesma parede, para outra, para onde não cabe e para o vazio (Review Focus 3); cota com entrada errada (Review Focus 4); campo aberto + Desfazer, troca de projeto, troca de ferramenta e roda do mouse sem erro (Review Focus 5); trocar o modelo nas propriedades; autoteste termina «OK».
- [ ] Capturas (`windows`): barra com prévia, porta selecionada com cotas e setas, os sete desenhos lado a lado. Conferir a olho cada desenho.
- [ ] Suíte código 0.

### Task 6: revisão independente

- [ ] Um revisor sem contexto, no modelo mais capaz disponível, com a especificação, este plano, o Review Focus, o diário e o diff contra `backup-versoes\0.2.0a8`. Uma única passada de correções para Críticos e Importantes (graduados pelo efeito no usuário), cada uma com teste visto falhar; menores adiados e listados.

### Task 7: versão 0.2.0a9

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`; `docs/conferencia-0.2.0a9.md` com a aceitação (seção 9) e os limites.
- [ ] Aceitação 2 com **cópia** de `projetos-teste\casa-3-ambientes`: desenho das portas e janelas igual ao da 0.2.0a8.
- [ ] `construir.py` código 0 e autoteste do pacote OK. **Instalar só se o usuário pedir.**
