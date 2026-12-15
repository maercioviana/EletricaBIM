# EletricaBIM 0.2.0a7, peças e lista de materiais: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** o programa levanta, com origem, as peças e quantidades do projeto, com cadastro editável de peças e composições e exportação para Excel.

**Architecture:** um pacote novo `eletricabim/materiais` sem Qt (cadastro, composição, levantamento), exportação em `arquivos/planilha.py` e a tela em `interface/materiais_ui.py`. Nada muda no cálculo elétrico nem no formato `.ebim`.

**Tech Stack:** Python 3.13, PySide6, openpyxl (já instalado e aprovado), pytest, PyInstaller, NSIS.

**Spec:** `docs/2026-11-27-catalogo-pecas-projeto.md` (aprovada; A21), só a **etapa 1**. Se o plano divergir dela, vale a especificação.

## Global Constraints

- Nenhuma marca, código ou preço preenchido de fábrica. Sem fórmulas livres.
- "Quantidade sem origem ou inventada" e "peça contada duas vezes" são fracasso. DR compartilhado conta **uma vez**.
- O que não é calculado sai **sem quantidade** (`None`), com a origem "não calculado".
- O arquivo do usuário guarda **só o que mudou**; com erro, é recusado e **não é sobrescrito**.
- Sobras: cabo `eletrica["sobra_cabos"]` (hoje 0,15); eletroduto **0,10**; tipo padrão "flexível corrugado, PVC".
- Acessórios de fábrica: bucha e arruela, 1 por ponta no quadro, ligadas; conector, luva, curva e abraçadeira com fator **0**. Só eletrodutos de circuito.
- Regras e sobras do projeto ficam em `p.eletrica["materiais"]`: versões antigas conservam o dicionário, então o formato do arquivo continua 4.
- `materiais` não importa Qt. Textos em português. Nenhum download. Sem git: suíte inteira com código 0 ao fim de cada tarefa (inicial: 500): `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`.
- Testes nunca leem nem escrevem em `%APPDATA%`: usam pasta temporária.

## Review Focus

1. Opção de um ponto com valor que a composição não prevê (catálogo do usuário com nova escolha, tipo desconhecido): vira "sem composição" ou peça sem cadastro, visível, nunca some. Teste na tarefa 2.
2. Projeto vazio, sem quadro, com circuito inválido ou com cálculo que levanta `ErroCalculo`: a lista abre, mostra o que dá e diz o motivo. Teste na tarefa 3.
3. Preço digitado com vírgula, zero, negativo ou texto: vírgula e zero aceitos; o resto recusado com mensagem, na tela e no Excel. Testes nas tarefas 1 e 4.
4. Excel salvo por outro programa: colunas em outra ordem, linhas vazias no fim, número como texto: importa; coluna obrigatória ausente: recusa dizendo qual. Teste na tarefa 4.
5. Arquivo do usuário gravado pela metade ou aberto em outro programa: o cadastro de fábrica é usado, nada é sobrescrito, o erro aparece. Teste na tarefa 1.

---

### Task 0: cópia de segurança
- [ ] Copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md` e `construir.py` para `backup-versoes\0.2.0a6\` (se existir, parar). Ledger em `backup-versoes\progresso-0.2.0a7.md`.

### Task 1: cadastro de peças

**Files:** Create `materiais/__init__.py`, `materiais/cadastro.py`, `dados/pecas.json`, `tests/test_cadastro.py`.

**Interfaces — Produces:**
- `Peca(id: str, grupo: str, descricao: str, unidade: str, codigo: str = "", preco: float | None = None)`; `GRUPOS` na ordem da seção 4.1; `UNIDADES = ("un", "m", "cj", "polo")`.
- `Cadastro.carregar(arquivo_usuario=None) -> (Cadastro, list[str])`.
- `cad.peca(id) -> Peca | None`; `cad.pecas() -> list`; `cad.salvar_peca(Peca)`; `cad.excluir_peca(id)` (só criada pelo usuário e sem uso em composição ou regra de fábrica ou do usuário; a regra do projeto é conferida por quem chama, com `extras_em_uso: set`); `cad.restaurar_peca(id)`.
- `cad.composicao(tipo) -> list[dict] | None`; `cad.definir_composicao(tipo, linhas)`; `cad.restaurar_composicao(tipo)`.
- `cad.gravar()`: grava num temporário e troca; não faz nada (e levanta `ErroCadastro`) se o arquivo do usuário foi recusado na carga.
- `ler_preco(texto) -> float | None` ("" → None; "1.234,50" → 1234.5; negativo, não número ou infinito → `ErroCadastro`).
- Linha de composição: `{"peca": "<id, pode ter {opcao}>", "qtd": 1 | {"opcao": "postos" | ["linhas","colunas"], "fator": 1}, "quando": {"caixa": "4x2"}, "descricao": "<modelo com {opcao}, para peças geradas>", "grupo": "...", "unidade": "un"}` (`quando`, `descricao`, `grupo`, `unidade` opcionais).

- [ ] Testes: fábrica carrega sem código nem preço e sem id repetido; editar preço grava só o campo mudado (conferir o JSON); recarregar mantém; peça nova de fábrica (simulada) aparece mesmo com arquivo do usuário; restaurar; excluir recusado em uso e em peça de fábrica; JSON quebrado → aviso com o motivo, cadastro de fábrica, `gravar` recusa e o arquivo fica byte a byte igual; `ler_preco` nos casos acima.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 2: composições e peças dos pontos

**Files:** Create `materiais/pontos.py`, `tests/test_materiais_pontos.py`. Modify `dados/pecas.json` (composições da seção 4.3), `dados/catalogo.json` (tomadas: opção `modulo` `10 A`|`20 A`, padrão `10 A`; `dps`: texto `quadro`, padrão vazio), `modelo/catalogo.py` (combinação item a item e opção a opção), `interface/janela.py` (texto de "Editar catálogo").

**Interfaces — Produces:** `Item(grupo, peca, descricao, codigo, unidade, quantidade: float | None, origem: str, preco: float | None = None, elementos: tuple = (), observacao: str = "")`, com `total -> float | None`. `pontos.levantar(p, cat, cad) -> list[Item]` (origem `"pontos"` ou `"sem composição"`).
- Caixas automáticas contam como `caixa_passagem`. Peça com `{opcao}` no id e sem cadastro vira peça gerada com a descrição do modelo da linha.

- [ ] Testes com a cena `tres_ambientes` de `tests/test_caixas_lotadas.py`, lançada: 13 caixas 4x2; 1 caixa 4x4; octogonais = 3 + número de caixas automáticas; 14 módulos de tomada; 13 placas 4x2 e 1 4x4; 3 módulos de interruptor simples; `elementos` de cada item aponta os pontos certos.
- [ ] Mais: `modulo = 20 A` troca a peça; interruptor paralelo com 2 teclas; arranjo 2×4 dá 8 módulos; um teste que percorre **todos os 29 tipos** do catálogo e exige composição; tipo sem composição aparece com a contagem (Review Focus 1); catálogo do usuário antigo (cópia sem a opção `modulo` e sem um item) → item aparece e a opção é acrescentada, valores do usuário mantidos.
- [ ] Suíte código 0.

### Task 3: desenho, cálculo, regras e o não calculado

**Files:** Create `materiais/lista.py`, `tests/test_materiais_lista.py`.

**Interfaces — Produces:**
- `lista.config(p) -> {"sobra_eletroduto": float, "tipo_eletroduto": str, "regras": [{"peca": str, "base": str, "fator": float}]}` (padrões da especificação); `lista.definir_config(p, **campos)` com validação (sobra 0 a 1; fator ≥ 0; base em `BASES`).
- `BASES = ("ponta_no_quadro", "ponta_em_caixa", "trecho", "metro", "circuito")`.
- `lista.levantar(p, cat, cad) -> Lista(itens: list[Item], avisos: list[str], total_com_preco: float, sem_preco: int)`.
- Ids calculados: `cabo:{secao}:{funcao}:{cor}`, `eletroduto:{dn}`, `disjuntor:{polos}P:{A}A`, `dr:{A}A:{mA}mA:{polos}P`.
- Origens: `pontos`, `traçado`, `cálculo`, `regra (critério de projeto)`, `não calculado`, `não definido`, `sem composição`, `estimado, fora do total`.
- Metros: somar e arredondar para cima no fim. Disjuntor de alimentador, DR por grupo (`ResultadoCircuito.dr.grupo` dentro do quadro) e IDR geral conforme a seção 4.4.
- Posições: aviso quando passar de `disjuntores` do ponto do quadro; DPS pelo campo `quadro` (vazio com um só quadro vale esse).

- [ ] Testes (cena `tres_ambientes`): disjuntores 1P10A ×2, 1P16A ×1, 2P10A ×1 e geral 2P25A ×1; DR 25A 30mA 2P ×2; para cada (função, cor, seção) os metros = ⌈líquido da relação de cabos × 1,15⌉ e a soma dos líquidos confere com `cabos.relacao`; eletroduto ø = ⌈soma × 1,10⌉; bucha e arruela = pontas no quadro; aviso de 14 posições em 12.
- [ ] Mais: dois circuitos num grupo de DR → um DR; subquadro → disjuntor do alimentador no quadro de cima; sem quadro acima com comprimento → cabos sim, proteção não; circuito inválido → linha "não definido" sem somar; ramal e aterramento "não calculado" com quantidade `None`; alimentador e dados em linhas "diâmetro não calculado" com os metros; circuito sem eletroduto → cabos "estimado, fora do total"; regra com fator 0 não aparece, fator 2 dobra; DPS sem quadro com dois quadros → aviso; projeto vazio e `ErroCalculo` não levantam (Review Focus 2); `total_com_preco` e `sem_preco`.
- [ ] Suíte código 0.

### Task 4: Excel e CSV

**Files:** Create `arquivos/planilha.py`, `tests/test_planilha.py`. Modify `construir.py` (tirar `openpyxl` de `FORA`; incluir `openpyxl` e `et_xmlfile` em `BIBLIOTECAS` para as licenças).

**Interfaces — Produces:** `exportar_lista(lista, p, caminho)` (XLSX: abas "Materiais" e "Premissas e avisos"); `csv_lista(lista, p) -> str`; `exportar_pecas(cad, caminho)`; `ler_pecas(caminho) -> list[Peca]` (colunas por nome: `identificador`, `grupo`, `descrição`, `unidade`, `código`, `preço`; qualquer erro → `ErroPlanilha` com a linha, sem aplicar nada); `previa(cad, pecas) -> (mudam: list, novas: list)`; `aplicar(cad, pecas)`.

- [ ] Testes: exportar e reabrir com openpyxl (mesmas linhas, números como número, "não calculado" com célula vazia); CSV com `;` e vírgula decimal; ida e volta das peças sem nenhuma mudança → prévia vazia; linha errada → nada muda; ordem de colunas trocada, linhas vazias, preço como texto "12,5" → importa; coluna ausente → mensagem com o nome (Review Focus 3 e 4); texto que começa com `=` é gravado como texto, não como fórmula.
- [ ] Suíte código 0.

### Task 5: tela

**Files:** Create `interface/materiais_ui.py`, `tests/test_interface_materiais.py`. Modify `interface/janela.py` (aba **Materiais** com Lista de materiais, Cadastro de peças e Regras do projeto; painel acoplável; cadastro carregado de `pasta_dados / "pecas.json"`), `interface/app.py` (autoteste levanta a lista e exporta um XLSX).

- Painel: colunas da seção 5; rodapé "Soma das linhas com preço (parcial): R$ X · N linha(s) sem preço"; clicar linha com `elementos` seleciona na planta; botões Exportar XLSX e CSV; atualiza com o documento só quando visível; sugestão de pasta por `pasta_de_trabalho()`.
- Cadastro: aba Peças (tabela editável de descrição, código, preço; nova, excluir, restaurar; exportar e importar Excel com confirmação mostrando quantas mudam e quantas são novas) e aba Composições (por tipo de ponto: linhas editáveis de peça, quantidade, opção e condição; restaurar).
- Regras: sobra de eletroduto, tipo, tabela de regras; grava pelo documento (desfazer funciona).
- Perguntas que abrem janela ficam em métodos `perguntar_*` da janela, substituíveis nos testes.

- [ ] Testes: painel mostra as linhas da cena; clique seleciona; preço digitado "12,50" aparece no total e persiste ao recriar a janela com a mesma pasta; preço inválido mostra mensagem e não grava; importar com confirmação recusada não muda; editar composição muda a lista; regras com desfazer; cadastro com arquivo quebrado mostra o aviso e não deixa gravar.
- [ ] Suíte código 0. Capturas (plataforma `windows`) do painel e do cadastro, destruindo a janela antes de sair.

### Task 6: versão 0.2.0a7

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`; `docs/conferencia-0.2.0a7.md` com os itens 1 a 10 da seção 8 em linguagem de tela e a lista do projeto de teste.
- [ ] `construir.py` (o autoteste do pacote precisa gerar o XLSX). Instalador em `instalador\saida`. **Instalar só com o pedido do usuário.**

## Fora deste plano

Etapa 2 (pontos novos), arquitetura, 3D, biblioteca externa, orçamento.
