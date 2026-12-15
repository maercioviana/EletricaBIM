# Pranchas, etapa 1: folha, janelas de planta, carimbo e PDF (0.2.0a11) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** criar pranchas no EletricaBIM, com carimbo próprio, janelas de planta em escala que não imprimem o contorno e PDF vetorial.

**Architecture:** as pranchas fazem parte do `Projeto` (duas listas planas, como paredes e aberturas), então Desfazer vale para elas. `desenho/folha.py` transforma uma prancha numa lista de primitivas em **milímetros de papel**; um único pintor Qt (`desenho/pintor_qt.py`) desenha essa lista na tela e no PDF. A planta dentro da janela é a `planta.cena` que já existe, na escala da janela e com as camadas da janela.

**Tech Stack:** Python 3.13, PySide6 (`QPdfWriter`; `QtPdf` **só nos testes**), pytest. Nenhum download.

**Spec:** `docs/2026-11-27-pranchas-projeto.md` (A25), seções 4, 7 e 8 (etapa 1).

## Global Constraints

- Formatos (mm, lado menor × maior): A0 841×1189; A1 594×841; A2 420×594; A3 297×420; A4 210×297; A5 148×210; ANSI A 215,9×279,4; ANSI B 279,4×431,8; ANSI C 431,8×558,8; ANSI D 558,8×863,6; ANSI E 863,6×1117,6; ARCH D 609,6×914,4; ARCH E 914,4×1219,2; A0 alongada 841×1500; A1 alongada 594×1050; e Personalizado.
- Margens iniciais: 10 mm por lado, editáveis uma a uma. Moldura da folha ligada. Não conferido com a ABNT.
- Carimbo: 180 mm de largura, canto inferior direito; em folha mais estreita, reduzido por inteiro, com aviso.
- Escalas da lista: 1:20, 25, 50, 75, 100, 125, 150, 200, 250, 500, 1000; também digitada (1:1 a 1:5000). Símbolo de 5 mm e texto de 2,2 mm no papel em qualquer escala.
- Contorno das janelas: só na tela; opção por janela para imprimir, desligada.
- Toda prancha e todo PDF levam, fora do carimbo, **«PRÉVIA — parte elétrica incompleta. Não usar para obra.»**, sem opção de desligar.
- Texto que não cabe diminui até o mínimo; se ainda não couber, gera aviso. **Nunca cortar em silêncio.**
- Fundo importado: fora das janelas, salvo se ligado na janela.
- Formato do arquivo: 6 → **7**. Formatos ≤ 6 abrem sem pranchas. Logotipo (PNG ou JPG) guardado dentro do projeto.
- PDF vetorial, texto como texto, página na medida exata. `PySide6.QtPdf` continua excluído do instalador.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código 0. Sem `%APPDATA%`. Janelas Qt destruídas.
- Sem git: antes, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a10\`; diário `backup-versoes\progresso-0.2.0a11.md`. Onde o plano diz «Commit», leia «linha no diário».

## Review Focus

1. Arquivo: projeto de formato ≤ 6 abre sem pranchas e salva como 7; logotipo sobrevive a salvar, reabrir e à recuperação automática; arquivo que cita um logotipo que não está dentro dele é recusado como incompleto. Testes na tarefa 1.
2. Janela sem o que mostrar: pavimento excluído, pavimento vazio, desenho longe da origem. Nada quebra; aparece o aviso. Testes na tarefa 3.
3. Valores absurdos: personalizado 0, negativo, gigante ou `nan`; margens maiores que a folha; janela menor que o mínimo; escala 0. Recusa com mensagem, sem mudar nada. Testes na tarefa 1.
4. Desfazer com a prancha aberta, apagando a prancha ativa ou a janela selecionada (também durante um arrasto): a tela volta ao que existe, sem erro. Testes nas tarefas 5 e 6.
5. PDF: destino aberto em outro programa ou pasta inexistente dá mensagem e não deixa arquivo pela metade; exportar sem prancha é recusado; acentos saem como texto legível. Testes nas tarefas 4 e 6.

## Mapa de arquivos

| Arquivo | Papel |
|---|---|
| `modelo/projeto.py` | `Prancha`, `JanelaPrancha`, `Projeto.pranchas`, `Projeto.janelas`, `Projeto.carimbo` |
| `modelo/pranchas.py` (novo) | formatos, operações de pranchas e janelas, disciplinas, encaixe; sem Qt |
| `modelo/carimbo.py` (novo) | campos, revisões, logotipo, valores automáticos; sem Qt |
| `arquivos/ebim.py` | versão 7 e recurso do logotipo |
| `desenho/primitivas.py` (novo) | `Linha`, `Area`, `Texto`, `Figura`, `Grupo`, `Aviso`, `Folha` |
| `desenho/carimbo.py` (novo) | o carimbo como primitivas |
| `desenho/folha.py` (novo) | a prancha inteira como primitivas; escala automática |
| `desenho/planta.py` | `cena(..., camadas=None)` |
| `desenho/pintor_qt.py` (novo) | pinta uma `Folha`; mede texto |
| `arquivos/pdf.py` (novo) | exportação |
| `interface/vista_prancha.py` (novo) | a folha na tela: zoom, seleção, arrasto, alças, enquadramento |
| `interface/pranchas_ui.py` (novo) | criar, ordenar e excluir pranchas, trocar de vista, exportar |
| `interface/painel_prancha.py` (novo) | propriedades da prancha e da janela; diálogo do carimbo |
| `interface/janela.py`, `paineis.py`, `app.py` | abas, navegador, faixa «Pranchas», autoteste |

---

### Task 1: modelo das pranchas e arquivo 7

**Files:** Modify `modelo/projeto.py`, `arquivos/ebim.py`; Create `modelo/pranchas.py`; Test `tests/test_pranchas_modelo.py`.

**Interfaces — Produces:**
- `Prancha(id, nome, formato="A3", paisagem=True, largura=0.0, altura=0.0, margem_esq=10.0, margem_dir=10.0, margem_sup=10.0, margem_inf=10.0, moldura=True, com_carimbo=True, conteudo="", revisoes=list)`; a ordem em `Projeto.pranchas` é a numeração.
- `JanelaPrancha(id, prancha, x, y, w, h, tipo="planta", pav="", disciplina="eletrica", escala=50, automatica=True, detalhe="médio", cx=None, cy=None, camadas=dict, titulo="", mostrar_titulo=True, contorno=False, fundo=False, norte=False, escala_grafica=False)`; medidas em mm de papel, origem no canto superior esquerdo, y para baixo; `cx, cy` em metros do modelo (`None`: centro do desenho); `titulo` vazio: o sugerido.
- `Projeto.carimbo: dict`, vazio de início. `p.item()` **não** acha pranchas nem janelas.
- `pranchas.FORMATOS: dict[str, tuple[float, float]]`, `PERSONALIZADO = "Personalizado"`, `ESCALAS`, `class ErroPrancha(operacoes.ErroOperacao)`.
- `tamanho(pr) -> (w, h)`; `area_util(pr) -> (x, y, w, h)`.
- `nova_prancha(p, formato="A3", paisagem=True, nome="") -> Prancha` (nome vazio: «Prancha 01»…, sem repetir); `duplicar(p, ident) -> Prancha` (com as janelas, ids novos); `mover_ordem(p, ident, delta)`; `excluir(p, ident)`; `alterar(p, ident, **campos)`.
- `nova_janela(p, prancha, pav, disciplina="eletrica", retangulo=None) -> JanelaPrancha` (sem retângulo: a área útil menos 10 mm sob ela para o título e a altura do carimbo informada em `reserva_inferior`, parâmetro opcional em mm, padrão 0); `alterar_janela(p, ident, **campos)`; `duplicar_janela(p, ident)`; `excluir_janela(p, ident)`.
- `DISCIPLINAS: dict[chave, (rótulo, título, frozenset de camadas)]` com chaves `eletrica` (arquitetura + Elétrica, Eletrodutos), `dados`, `solar`, `aterramento` (arquitetura + a camada dela), `arquitetura` (Paredes, Eixos, Esquadrias, Ambientes), `tudo`. `camadas_da_janela(p, j) -> set` (preset, mais camadas do usuário só em `tudo`, mais o ajuste `j.camadas: {nome: bool}`; «Fundo» só com `j.fundo`).
- `titulo_sugerido(p, j) -> str`, ex.: `"PLANTA DE PONTOS E ELETRODUTOS – TÉRREO"`.
- `encaixar(pr, outras, retangulo, tol=2.0, bordas="mover") -> retangulo` — cola bordas nas margens e nas bordas das outras janelas; `bordas` diz o que se move (`"mover"` ou combinação de `"e","d","s","i"` no redimensionamento).
- Mínimo de janela: 20 × 20 mm. Personalizado: 100 a 3000 mm por lado. Margem: 0 a 100 mm, e a área útil tem de ficar com pelo menos 50 × 50 mm. Todo número tem de ser finito.

- [ ] **Step 1: testes.** Tamanhos de todos os formatos nas duas orientações; `nova_prancha`/`duplicar`/`mover_ordem`/`excluir` (excluir leva as janelas); nomes sem repetir; `alterar` e `alterar_janela` recusam campo desconhecido e os valores do Review Focus 3, com `p.para_dict()` igual ao anterior; `Documento.executar` + `desfazer` volta prancha e janela; `camadas_da_janela` por disciplina, independente de `Camada.visivel`; `encaixar` cola a 1,5 mm e não cola a 3 mm; salvar/abrir devolve pranchas, janelas e carimbo (com `camadas`, `cx`, `revisoes`); logotipo em `recursos` sobrevive; arquivo que cita logotipo ausente → `ErroArquivo`; arquivo de versão 6 abre com `pranchas == []`; `ebim.VERSAO == 7`.
- [ ] **Step 2:** rodar `tests/test_pranchas_modelo.py`; esperado: falha na importação de `modelo.pranchas`.
- [ ] **Step 3:** implementar. Em `ebim.salvar`, os recursos usados são os dos fundos **mais** `projeto.carimbo.get("logo")` quando houver.
- [ ] **Step 4:** atualizar as asserções `VERSAO == 6` / `versao == 6` / `formato_origem == 6` em `test_arquitetura_modelo.py`, `test_arquivos.py`, `test_circuitos_projeto.py`, `test_esquadrias_modelo.py` para 7 (anotar no diário); suíte inteira, código 0.
- [ ] **Step 5:** diário.

### Task 2: carimbo (dados e desenho)

**Files:** Create `modelo/carimbo.py`, `desenho/primitivas.py`, `desenho/carimbo.py`; Test `tests/test_carimbo.py`.

**Interfaces — Produces:**
- `primitivas`: `Linha(pontos, largura=0.25, cor="#111827", tracejada=False, fechada=False)`; `Area(aneis, preencher=None, contorno="#111827", largura=0.25)` (primeiro anel é o de fora, os outros são furos); `Texto(x, y, w, h, texto, altura, alinhamento="e", negrito=False, cor="#111827")` (caixa em mm; `altura` é a da fonte em mm); `Figura(recurso, matriz, largura_px, altura_px, opacidade=1.0)` (matriz afim pixel → papel); `Grupo(recorte, itens)`; `Aviso(codigo, texto, janela="")`; `Folha(largura, altura, itens, so_tela, avisos)`.
- `modelo.carimbo`: `CAMPOS_DO_PROJETO` = (`obra`, `cliente`, `endereco`, `disciplina` [inicial «Instalações elétricas»], `responsavel`, `crea`, `art`, `desenho`, `verificacao`, `aprovacao`, `data`) com rótulos; `CAMPOS_DA_PRANCHA` = (`conteudo`, `escala`, `formato`, `revisao`, `prancha`).
- `definir(p, chave, valor)`, `rotulo(p, chave)`, `renomear(p, chave, rotulo)`, `ocultar(p, chave, bool)`, `oculto(p, chave)`, `acrescentar_campo(p, rotulo) -> chave` (`extra:N`), `remover_campo(p, chave)` (só extras), `definir_logo(p, dados: bytes | None)` (assinatura PNG ou JPEG, até 2 MB; chave `logo-<sha1>.png|jpg` em `p.recursos`), `definir_norte(p, graus)`, `iniciar(p, hoje: str)` (data só se ainda não houver; chamado pela criação da primeira prancha na tarefa 5).
- Nas funções deste módulo, `prancha` é o id; `desenho.carimbo.desenhar` recebe o objeto `Prancha`.
- `acrescentar_revisao(p, prancha, descricao, data, por, todas=False)` (código `R00`, `R01`… pelo maior existente na prancha), `remover_revisao(p, prancha, indice)`. As revisões são **por prancha**.
- `valores(p, prancha, escalas: list[int]) -> dict` — `escala`: sem janela de planta «sem escala»; uma só «1:N»; diferentes «indicada»; `formato`: nome do formato (personalizado: «L × A mm»); `prancha`: «02/05»; `revisao`: última da prancha ou vazio; `conteudo`: o da prancha ou os títulos das janelas unidos por «; ».
- `desenho.carimbo.LARGURA = 180.0`, `ALTURA_MINIMA = 1.2`, `desenhar(p, pr, escalas, medir) -> (itens, retangulo | None, avisos)`, com `medir(texto, altura_mm, negrito) -> largura_mm`. Linhas do quadro como no esboço da spec, cada uma uma lista de (campo, peso); campo oculto sai e os vizinhos ocupam a largura; linha sem campo sai; extras em linhas de duas colunas antes da última; tabela de revisões no alto, crescendo para cima; logotipo numa coluna de 40 mm ao lado de obra/cliente/endereço, que ocupam tudo sem logotipo.

- [ ] **Step 1: testes** (com `medir = lambda t, a, n: len(t) * a * 0.6`): valores automáticos nos três casos de escala; numeração segue `mover_ordem`; revisão aparece na tabela e no campo; `todas=True` acrescenta em cada prancha; largura do carimbo 180 e canto em `(W − margem_dir, H − margem_inf)`; cada revisão aumenta a altura e mantém a base; ocultar remove o rótulo e todo par de textos de um mesmo campo; extra aparece; logotipo vira `Figura` dentro da coluna, sem distorcer; texto longo diminui e, no mínimo ainda sobrando, gera `Aviso("texto-nao-cabe")` com o rótulo do campo e **o texto inteiro continua na primitiva**; A5 retrato → carimbo reduzido, dentro da área útil, `Aviso("carimbo-reduzido")`; `com_carimbo=False` → `([], None, [])`; logotipo que não é PNG/JPEG ou passa de 2 MB é recusado.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** rodar o arquivo e a suíte; código 0.
- [ ] **Step 5:** diário.

### Task 3: a prancha como primitivas e a janela de planta

**Files:** Create `desenho/folha.py`; Modify `desenho/planta.py`; Test `tests/test_folha.py`.

**Interfaces:**
- Consumes: tarefas 1 e 2.
- Produces: `planta.cena(projeto, cat, pav, escala=50, detalhe="médio", camadas: set | None = None)` (`None`: as visíveis na tela, como hoje; o mesmo conjunto vale para os eletrodutos).
- `folha.AVISO_PREVIA = "PRÉVIA — parte elétrica incompleta. Não usar para obra."`
- `folha.compor(p, cat, prancha_id, medir) -> Folha`.
- `folha.escala_da_janela(p, cat, j) -> int` (automática: o **menor denominador** de `ESCALAS` em que o desenho inteiro cabe; se nenhum, o maior).
- `folha.extensao(p, cat, j, escala) -> (x0, y0, x1, y1) | None` em metros, sem fundos.
- `folha.para_papel(j, escala, centro, ponto) -> (x, y)` e `folha.para_modelo(j, escala, centro, ponto)`; `x = j.x + j.w/2 + (mx − cx)·1000/N`, `y = j.y + j.h/2 − (my − cy)·1000/N`.
- `folha.centro_da_janela(p, cat, j, escala) -> (cx, cy)`.
- Regras: planta em `Grupo(recorte=janela)`; textos da cena com `altura·1000/N` mm; paredes 0,35 mm, símbolos e eletrodutos 0,25, ambientes sem contorno; cores das camadas; ignora `so_selecao`; título (número da janela na prancha, título e «esc. 1:N») **sob** o retângulo; com notação de condutores, `planta.LEGENDA_FIOS` sob o título; norte no canto superior direito da janela, girado por `carimbo["norte"]` (graus, horário, 0 = para cima); escala gráfica no canto inferior esquerdo, com comprimento redondo em metros que ocupe no máximo 1/3 da janela; contorno da janela em `so_tela`, e também em `itens` se `contorno`; aviso de prévia em `itens`, dentro da folha, à esquerda embaixo, fora do carimbo, com margem inferior 0 incluída; avisos: `nao-cabe`, `pavimento-removido` (texto no lugar da planta), `janela-vazia`, `fora-da-margem` (janela ou título fora da área útil ou sobre o carimbo).

- [ ] **Step 1: testes** (obra com uma parede de 3 m e pontos): parede de 3 m em 1:50 mede 60,0 mm no papel; ida e volta `para_papel`/`para_modelo`; símbolo com 5 mm em 1:20 e em 1:200; escala automática escolhe o menor denominador que cabe e, em janela mínima, 1:1000 com `nao-cabe`; duas janelas com disciplinas diferentes contêm só as suas camadas, mesmo com a camada desligada na tela; `contorno` muda só `itens`; título e legenda dos fios; pavimento excluído, pavimento vazio e desenho a 10 km da origem (Review Focus 2); fundo só com `j.fundo`; todo `compor`, inclusive prancha vazia, sem carimbo, A5 e margens 0, contém `AVISO_PREVIA` em `itens`; mudar o projeto muda o resultado de `compor` sem outra chamada.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar. A escala automática usa a cena com detalhe «baixo» (sem calcular fiação).
- [ ] **Step 4:** arquivo e suíte; código 0.
- [ ] **Step 5:** diário.

### Task 4: pintor e PDF

**Files:** Create `desenho/pintor_qt.py`, `arquivos/pdf.py`; Test `tests/test_pdf.py`.

**Interfaces:**
- Produces: `pintor_qt.pintar(painter, folha, recursos, tela: bool = False)` — o painter já vem em mm; texto com fonte «Segoe UI» de 100 px e `painter.scale(altura/100)` (a fonte do Qt não aceita 2,2 px); espessura em mm, não cosmética; `so_tela` só com `tela=True`, tracejado e cosmético. `pintor_qt.medir(texto, altura_mm, negrito) -> largura_mm`.
- `pdf.exportar(folhas, recursos, caminho)`, `class ErroPdf(Exception)`: uma página por folha, cada uma no seu tamanho, margem zero (`QPdfWriter` + `QPageSize` em mm, `FullPageMode`); grava em temporário e troca com `os.replace`.

- [ ] **Step 1: testes** com `QtPdf.QPdfDocument`: A0, A4 retrato, A4 paisagem e personalizado 500 × 700 saem com `pagePointSize` a menos de 0,5 pt de `mm·72/25.4`; três folhas de tamanhos diferentes num arquivo; texto extraído contém o aviso de prévia, «Endereço» e uma obra com «ç ã é»; renderizando a página, uma `Linha` de 60 mm mede 60 mm ± 0,3; contorno de janela com `contorno=False` não deixa pixel escuro na borda dele, e com `True` deixa; lista vazia → `ErroPdf`; pasta inexistente e destino aberto com trava (`msvcrt.locking`) → `ErroPdf`, sem `.tmp` e com o arquivo antigo intacto (Review Focus 5); `medir` cresce com o texto.
- [ ] **Step 2:** rodar; esperado: falha de importação.
- [ ] **Step 3:** implementar.
- [ ] **Step 4:** arquivo e suíte; código 0.
- [ ] **Step 5:** diário.

### Task 5: pranchas na tela

**Files:** Create `interface/pranchas_ui.py`, `interface/vista_prancha.py` (só ver: zoom, mover a vista, enquadrar); Modify `interface/janela.py`, `interface/paineis.py` (navegador); Test `tests/test_interface_pranchas.py`.

**Interfaces — Produces:**
- `janela.prancha_ativa: str | None` (não vai para o projeto nem para o desfazer); `janela.pranchas` (`ControlePranchas`) com `nova(formato="A3", paisagem=True)`, `ativar(ident)`, `voltar_a_planta()`, `duplicar(ident=None)`, `mover(delta)`, `excluir(ident=None)` (pede confirmação), `renomear(nome)`.
- `janela.vista_prancha` (`VistaPrancha`): `folha()`, `enquadrar()`, `para_tela((x, y))`, `para_papel(ponto)`.
- Abas: pavimentos e depois pranchas (`tabData` = `("pav", id)` ou `("prancha", id)`); `QStackedWidget` entre planta e folha; navegador ganha «Pranchas»; faixa ganha a aba **Pranchas** (grupos «Prancha», «Janelas», «Carimbo», «Saída»); numa prancha, os controles Escala, Detalhe e Camadas de baixo e a barra de opções ficam escondidos.
- Comando de desenho ou lançamento (faixa, paleta, linha de comando) com a prancha aberta **volta à planta** e então vale. `desfazer`, `refazer`, `salvar` e `enquadrar` valem na própria prancha.
- `atualizar_tudo` com `prancha_ativa` inexistente volta à planta.

- [ ] **Step 1: testes:** criar mostra a folha e a aba; a primeira prancha grava a data (`carimbo.iniciar`); navegador abre; trocar para pavimento volta à planta; duplicar, reordenar (o número no carimbo acompanha), excluir com e sem confirmação; lançar pela paleta numa prancha volta à planta com a ferramenta certa; desfazer a criação com a prancha aberta volta à planta (Review Focus 4); abrir outro projeto limpa `prancha_ativa`; a janela pinta (`vista_prancha.grab()`) sem erro com folha vazia.
- [ ] **Step 2:** rodar; esperado: falha (`janela` sem `pranchas`).
- [ ] **Step 3:** implementar; a lógica nova fica em `pranchas_ui.py`, e `janela.py` só liga.
- [ ] **Step 4:** arquivo e suíte; código 0.
- [ ] **Step 5:** diário.

### Task 6: mexer nas janelas, propriedades, carimbo e exportação

**Files:** Modify `interface/vista_prancha.py`, `interface/pranchas_ui.py`, `interface/app.py`; Create `interface/painel_prancha.py`; Test `tests/test_interface_pranchas.py`.

**Interfaces — Produces:**
- `VistaPrancha.selecionada: str`, `selecionar(ident)`, 8 alças, arrasto com `encaixar` (Alt desliga), duplo clique entra em **enquadrar** (arrastar muda `cx, cy`, grava `automatica` como está; Esc sai), Del exclui a janela, setas movem 1 mm (Shift: 10 mm). Cada arrasto é **um** passo de desfazer, aplicado ao soltar; durante o arrasto só há prévia.
- `PainelPrancha` ocupa a doca de propriedades quando há prancha ativa: da janela (pavimento, disciplina, camadas, escala [automática, lista, digitada], detalhe, X, Y, largura, altura, título, mostrar título, contorno, fundo, norte, escala gráfica, «centralizar o desenho»); sem seleção, da prancha (nome, formato, orientação, personalizado, margens, moldura, carimbo sim/não, conteúdo). Lista os avisos da folha. Ao trocar formato ou margens, janelas ficam onde estavam e o painel oferece «ajustar à folha».
- `DialogoCarimbo`: campos do projeto, rótulos, ocultar, campos novos, logotipo (escolher e retirar), ângulo do norte, revisões da prancha com «acrescentar a todas». OK aplica tudo num único passo de desfazer; Cancelar não muda nada.
- `ControlePranchas.exportar(quais="atual"|"todas"|lista)`; o botão «Algumas…» abre uma lista com caixas de marcar (`janela.perguntar_pranchas() -> list[str] | None`). Pergunta o arquivo (`janela.perguntar_salvar`); se houver `pavimento-removido` ou `texto-nao-cabe` ou `nao-cabe`, lista e pede confirmação; erro vira `mostrar_erro`.

- [ ] **Step 1: testes** com eventos de mouse: inserir janela; mover e redimensionar (um passo de desfazer cada; encaixe na margem; mínimo respeitado); enquadrar muda `cx, cy` sem mudar escala nem retângulo; Del e setas; cada campo do painel altera o modelo; valor absurdo digitado mostra a mensagem e volta ao anterior; desfazer durante o arrasto não recria a janela nem dá erro; diálogo do carimbo OK/Cancelar; texto longo aparece nos avisos do painel; exportar atual, algumas e todas gera PDF com o número certo de páginas, na ordem das pranchas; sem prancha, mensagem; com aviso, recusar a confirmação não cria arquivo.
- [ ] **Step 2:** rodar; esperado: falha.
- [ ] **Step 3:** implementar. Acrescentar ao autoteste: criar prancha A3 com uma janela e exportar o PDF (conferir o cabeçalho `%PDF` e tamanho > 1 kB; o instalado não tem QtPdf) — linha `pranchas: janela em escala e PDF: ok`.
- [ ] **Step 4:** suíte; código 0; autoteste fora da tela com código 0.
- [ ] **Step 5:** capturar, com `QT_QPA_PLATFORM=windows`, a tela de uma prancha do projeto de três ambientes (cópia) e **olhar** o PDF renderizado em imagem; corrigir sobreposições e textos ilegíveis com teste; medir o tempo para abrir uma prancha com duas janelas e anotar no diário.

### Task 7: revisão final

- [ ] Revisor independente (modelo opus) sobre `diff` contra `backup-versoes\0.2.0a10`, com esta spec, o Review Focus e as linhas `Ruling:` do diário. O revisor usa só o diretório de rascunho para arquivos temporários e não toca em `%APPDATA%`.
- [ ] Um único passo de correções para Crítico e Importante, cada um com teste visto falhar; menores anotados como adiados; suíte verde.

### Task 8: versão 0.2.0a11

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md` (acrescentar «pranchas com carimbo e PDF»), `tests/test_interface.py`.
- [ ] Conferir numa cópia do projeto de três ambientes: mesmos circuitos, cabos e lista de materiais que na 0.2.0a10 (aceitação 8).
- [ ] `docs/conferencia-0.2.0a11.md`: aceitação da etapa 1, aviso de que o arquivo salvo não abre na versão anterior, medidas e espessuras para ele conferir, limites conhecidos.
- [ ] Gerar o instalador. **Instalar só se o usuário pedir.**
