# Paleta nova e pontos de Tomadas, Comandos e Iluminação (0.2.0a10) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** paleta com itens prontos, grupos, busca, favoritos, recentes e itens do usuário em todas as abas, e muito mais pontos de Tomadas, Comandos e Iluminação, com fiação e materiais corretos.

**Architecture:** o catálogo continua descrevendo **tipos de ponto** (comportamento); o que hoje se escreve à mão como «interruptor» passa a ser uma **capacidade** marcada na ficha. A paleta mostra **itens** (tipo + opções prontas) de um arquivo de dados; sua lógica fica em `modelo/paleta.py`, sem Qt, e a tela em `interface/paleta.py`.

**Tech Stack:** Python 3.13, PySide6, pytest. Nenhum download.

**Spec:** `docs/2026-11-27-biblioteca-projeto.md` (A24), seções 4, 5.1 a 5.3, 8 e 9 (etapa 1). Continuam valendo os critérios de cálculo e a lista de materiais (`docs/2026-11-27-catalogo-pecas-projeto.md`).

## Global Constraints

- Potências iniciais (VA), editáveis, não são norma nem fabricante: geladeira 300; lavadora 1000; lava-louça 1500; micro-ondas 1500; forno elétrico 2000; chuveiro 5500; torneira elétrica 5500; cooktop 6000; aquecedor 3000; ar-condicionado 1500; bomba 750; portão 500.
- Aparelhos e pontos de força: **TUE**, um circuito por ponto. 220 V: chuveiro, torneira, cooktop, aquecedor, ar-condicionado. 127 V: os demais.
- Ponto de força: saída de fio e conector; o aparelho **não** entra na lista.
- Conjunto interruptor + tomada: de fábrica 1 tecla, 1 tomada de 10 A, 100 VA.
- Sensor de presença (parede e teto), fotocélula e minuteria: comandam como interruptor simples, **levam neutro** à caixa, sem paralelo.
- Pulsador, campainha, interruptor inteligente e controle de ventilador: **fiação não calculada**, com aviso (`fiacao-nao-calculada`).
- Ventilador de teto: categoria Iluminação, comandado. Luminária de emergência: Iluminação, parede, **sem comando** e sem o aviso `luz-sem-comando`.
- Símbolos e ícones próprios, não conferidos com a NBR 5444. Nenhuma marca, código ou preço.
- Nenhum ponto pode sair na lista como «sem composição».
- Preferências da paleta em `<pasta_dados>\paleta.json`; arquivo danificado: usa-se vazio, com aviso, e **não é sobrescrito**.
- Formato do arquivo de projeto não muda.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a9\`; diário `backup-versoes\progresso-0.2.0a10.md`.

## Review Focus

1. Conjunto interruptor + tomada com comando e tomada em circuitos diferentes, no lançamento automático e no manual: continuidade, condutores, um eletroduto por circuito, sem aviso falso. Teste na tarefa 1.
2. Catálogo do usuário (cópia antiga) e projetos antigos: continuam abrindo, com os pontos novos disponíveis e o projeto de três ambientes com os mesmos circuitos, cabos e materiais. Testes nas tarefas 1 e 2.
3. Item da paleta (de fábrica ou do usuário) que aponta tipo ou opção que não existe: não aparece quebrado nem derruba a paleta. Teste na tarefa 3.
4. Arquivo de preferências danificado, ausente ou sem permissão de gravação; dois itens do usuário com o mesmo nome. Teste na tarefa 3.
5. Busca com texto vazio, sem resultado, com acento, maiúsculas e caracteres especiais; lançar a partir do resultado da busca. Testes nas tarefas 3 e 4.

## Mapa de arquivos

| Arquivo | Papel |
|---|---|
| `dados/catalogo.json` | tipos novos, opções de variação, marcas de capacidade |
| `dados/pecas.json` | peças genéricas e composições |
| `dados/paleta.json` (novo) | itens de fábrica: aba, grupo, nome, tipo, opções |
| `modelo/eletrico.py` | `comanda(cat, e)` e demais capacidades |
| `calculo/fiacao.py`, `calculo/do_projeto.py`, `modelo/eletrodutos.py`, `modelo/regras.py`, `modelo/esquadrias.py`, `interface/paineis_eletricos.py` | usar as capacidades |
| `desenho/simbolos.py`, `interface/icones.py` | símbolos e ícones por variação |
| `modelo/paleta.py` (novo) | itens, busca, favoritos, recentes, itens do usuário |
| `interface/paleta.py` (novo) | a paleta na tela (sai de `paineis.py`) |

---

### Task 0: cópia de segurança

- [ ] Copiar para `backup-versoes\0.2.0a9\`; criar o diário; suíte código 0.

### Task 1: tipos novos e comportamento

**Files:** Modify `dados/catalogo.json`, `modelo/eletrico.py`, `calculo/fiacao.py`, `calculo/do_projeto.py`, `modelo/eletrodutos.py`, `modelo/regras.py`, `modelo/esquadrias.py`, `interface/paineis_eletricos.py`. Test `tests/test_pontos_novos.py`.

**Interfaces — Produces:**
- Tipos novos: `ponto_forca`, `interruptor_tomada` (categoria Comandos), `sensor_presenca`, `sensor_presenca_teto` (montagem teto), `fotocelula`, `minuteria`, `pulsador`, `campainha`, `interruptor_inteligente`, `controle_ventilador`, `ventilador_teto`, `luz_emergencia`.
- Marcas na ficha (chaves booleanas): `comando` (interruptor, conjunto, sensores, fotocélula, minuteria), `neutro_no_comando` (sensores, fotocélula, minuteria), `sem_comando` (emergência), `fiacao_nao_calculada` (pulsador, campainha, inteligente, controle de ventilador). O catálogo do usuário recebe as marcas de fábrica dos tipos que já tinha.
- `el.comanda(cat, e) -> bool` substitui toda comparação `e.tipo == "interruptor"` ligada a comando.
- Aviso novo em `entradas`: `Aviso("fiacao-nao-calculada", "aviso", "projeto", texto, ids)`.
- `esquadrias.interruptores_atras` vale para `interruptor` e `interruptor_tomada`.

- [ ] Testes, cada um com cena montada e conferência de condutores por eletroduto: conjunto com tomada e luz no mesmo circuito e em circuitos diferentes, lançamento automático (todos os circuitos com continuidade, retorno só no circuito da luz, fase/neutro/PE da tomada no circuito dela, um circuito por eletroduto, nenhum aviso `ponto-sem-ligacao` nem de regra) e ligação manual (Review Focus 1); sensor, fotocélula e minuteria recebem neutro e retorno; dois sensores no mesmo comando dão `comando-incompleto`; pulsador sem carga, não aceita comando, gera o aviso; emergência não aceita comando e não gera `luz-sem-comando`; ventilador entra na iluminação no Auto-circuitar; cada ponto de força e aparelho TUE vira um circuito próprio, 220 V como F-F; conjunto atrás da porta avisa; catálogo do usuário antigo ganha tipos e marcas (Review Focus 2).
- [ ] Ver falhar, implementar, suíte código 0.

### Task 2: variações, peças, composições e símbolos

**Files:** Modify `dados/catalogo.json`, `dados/pecas.json`, `desenho/simbolos.py`, `interface/icones.py`. Test `tests/test_pontos_variacoes.py`.

**Interfaces — Produces:** opções novas com padrão igual ao comportamento atual: `tomada*.acessorio` (`Nenhum|USB`), `tomada*.local` (`Parede|Piso|Externa com tampa`); `luz_teto.modelo` (`Ponto de luz|Plafon|Lustre|Pendente|Tubular LED|Spot embutido|Trilho|Fita LED`); `painel_led.instalacao` (`Embutir|Sobrepor`); `arandela.modelo` (`Arandela interna|Arandela externa|Balizador|Refletor|Poste de jardim|Luminária de piso|Fita LED`); `ventilador_teto.luz` (`Com luz|Sem luz`); `ponto_forca.aparelho` (lista dos pontos de força). `simbolos` desenha forma distinta por tipo e variação.

- [ ] Testes: lançar **cada tipo em cada valor de cada opção de variação**: nenhuma linha «sem composição», toda peça existe no cadastro; padrão das opções novas dá exatamente a lista da 0.2.0a9; projeto de três ambientes: circuitos, cabos e materiais iguais aos da 0.2.0a9 (script comparando as duas versões numa cópia); cada símbolo de tipo novo difere dos demais; nenhuma descrição de peça com marca.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 3: itens da paleta sem tela

**Files:** Create `modelo/paleta.py`, `dados/paleta.json`. Test `tests/test_paleta_modelo.py`.

**Interfaces — Produces:**
- `Item(id: str, aba: str, grupo: str, nome: str, tipo: str, params: dict, do_usuario: bool = False)`.
- `Paleta.carregar(cat, arquivo_usuario=None) -> (Paleta, avisos)`; `.abas() -> list[str]`; `.grupos(aba) -> list[tuple[str, list[Item]]]`; `.item(id)`; `.buscar(texto) -> list[Item]` (sem acento nem maiúscula, em nome, grupo e aba; todas as palavras; vazio: `[]`); `.favoritos() -> list[Item]`; `.alternar_favorito(id)`; `.recentes() -> list[Item]` (até 8, o mais novo primeiro); `.usar(id)`; `.salvar_item(nome, tipo, params) -> Item` (grupo «Meus itens» da aba do tipo; `circuito` e `comanda` não são guardados); `.remover_item(id)` (só do usuário); `.gravar()`.
- `dados/paleta.json`: itens de fábrica das três abas conforme a especificação 5.1 a 5.3; as outras abas, um item por tipo existente. Grupos: Tomadas «Uso geral», «Aparelhos», «Especiais», «Pontos de força»; Comandos «Interruptores», «Conjuntos», «Automáticos», «Outros»; Iluminação «Teto», «Parede», «Externa e piso», «Especiais».

- [ ] Testes: todo tipo do catálogo tem ao menos um item; todo item de fábrica aponta tipo e valores válidos; potências, tensões e TUE da tabela, uma a uma; busca «chuveiro», «emergencia», «TOMADA 20», vazio, sem resultado, «(»; favoritos, recentes (limite e ordem) e itens do usuário sobrevivem a recarregar; item com tipo inexistente é ignorado sem erro; opção inexistente é ignorada (Review Focus 3); arquivo danificado ou pasta no lugar do arquivo: aviso, não sobrescreve; nomes repetidos ganham sufixo (Review Focus 4); nunca grava fora da pasta dada.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 4: a paleta na tela

**Files:** Create `interface/paleta.py`. Modify `interface/paineis.py` (remove `Paletas`; botão «Salvar como item da paleta» com um ponto selecionado), `interface/janela.py`, `interface/icones.py`, `interface/app.py`. Test `tests/test_interface_paleta.py`.

**Interfaces — Produces:** `PaletaTela(janela)` com `.abrir_aba(nome)`, `.abas() -> list[str]`, `.busca: QLineEdit`, `.itens_visiveis() -> list[str]` (ids), `.clicar(id)` (lança com os parâmetros do item); `janela.perguntar_nome_item(sugestao) -> str | None`.

- Busca no alto; com texto, lista única de resultados de todas as abas; Esc limpa.
- Em cada aba: «Favoritos» e «Recentes» (de todas as abas) no alto, depois os grupos, que abrem e fecham.
- Botão direito: favoritar, desfavoritar, remover (só itens seus).
- Dica: descrição do ponto e as peças que o item leva.
- Ícone do tipo e da variação, com selo curto (ex.: «2», «20A», «USB»).

- [ ] Testes por tela: cada item de fábrica clicado e lançado na planta tem o tipo e os parâmetros dele (um laço por todos); busca mostra e lança; Esc volta; grupo fecha e abre; favoritar aparece no alto e persiste ao recriar a janela; recentes; salvar como item e remover; arquivo danificado mostra aviso; botões da faixa Elétrica abrem a aba certa; autoteste lança um chuveiro pela busca e termina «OK».
- [ ] Capturas (`windows`): cada uma das três abas e uma busca; folha com todos os símbolos novos. Conferir a olho.
- [ ] Suíte código 0.

### Task 5: revisão independente

- [ ] Um revisor sem contexto, no modelo mais capaz disponível, com a especificação, este plano, o Review Focus, o diário e o diff contra `backup-versoes\0.2.0a9`. Uma única passada de correções para Críticos e Importantes (graduados pelo efeito no usuário), cada uma com teste visto falhar; menores adiados e listados.

### Task 6: versão 0.2.0a10

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`; `docs/conferencia-0.2.0a10.md` com a aceitação da etapa 1, **a tabela de potências para conferir** e a composição de cada ponto novo.
- [ ] `construir.py` código 0 e autoteste do pacote OK. **Instalar só se o usuário pedir.**
