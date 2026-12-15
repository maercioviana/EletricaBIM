# Arquitetura, etapa 1 (0.2.0a8): Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** desenhar a planta com medidas exatas (tipos, faces, comprimento digitado, retângulo, eixos) e editá-la sem frestas e sem perder portas, janelas ou pontos.

**Architecture:** a geometria de edição fica em `modelo/` sem Qt, em módulos novos (`paredes.py`, `linha_parede.py`), testada por números; a interface ganha ferramentas, barra de opções e cotas temporárias em arquivos próprios, sem inchar `ferramentas.py` e `janela.py`. O modelo continua guardando o eixo das paredes.

**Tech Stack:** Python 3.13, PySide6, Shapely, NumPy, pytest. Nenhum download.

**Spec:** `docs/2026-11-27-arquitetura-projeto.md` (A22), seções 5 a 10.

## Global Constraints

- Nenhuma edição apaga porta, janela ou ponto. Esticar ou encurtar mantém o lugar na planta; deslocar de lado leva junto; remover o trecho que os contém **recusa a operação inteira, dizendo qual**.
- Item em camada travada que precisaria mudar recusa a operação inteira. Cada operação é um passo de Desfazer; operação recusada não muda nada.
- Tipos de fábrica: «Parede 15 cm» 0,15/2,80; «Parede 25 cm» 0,25/2,80; «Divisória 10 cm» 0,10/2,80. São medidas iniciais editáveis, não são norma.
- Formato do arquivo: 4 → **5**. Abre os antigos sem mudar comprimentos, áreas, portas e pontos.
- Atalhos atuais não mudam. Novos: `rec` retângulo, `ex` eixo, `tr` aparar/estender, `un` unir, `al` alinhar, `pr` paralela, `dv` dividir, `es` espelhar, `md` medir, `fi` filtrar.
- Fora: paredes curvas, em camadas, esquadrias novas (etapa 2), elementos (etapa 3), 3D, cotas impressas.
- Interface e mensagens em português. Código próprio; nada copiado das referências.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`, código de saída 0. Nunca ler nem gravar `%APPDATA%`. Janelas Qt destruídas ao fim.
- Sem git: antes de começar, copiar `eletricabim`, `tests`, `pyproject.toml`, `README.md`, `construir.py` para `backup-versoes\0.2.0a7\`; diário em `backup-versoes\progresso-0.2.0a8.md`.

## Review Focus

1. Paredes desenhadas «ao contrário» (da direita para a esquerda, de cima para baixo) e inclinadas: esquerda, direita, vão livre, paralela e espelho continuam corretos. Testes nas tarefas 4, 5 e 6.
2. Pontos e eletrodutos «pela parede» depois de dividir ou unir: mesmo percurso, mesmo comprimento, nenhum aviso novo. Teste na tarefa 2 e 3.
3. Camada travada num item atingido indiretamente (parede vizinha, porta, ponto): recusa total, sem mudança parcial. Testes nas tarefas 3 e 4.
4. Número digitado errado (vazio, texto, zero, negativo, enorme) em comprimento, retângulo, paralela e cota temporária: mensagem, nada muda, a ferramenta continua utilizável. Testes nas tarefas 7 e 8.
5. Projeto formato 4 e cópia de recuperação antiga: abrem iguais, com os três tipos disponíveis; salvar e reabrir mantém tipos, eixos e portas. Teste na tarefa 1.

## Mapa de arquivos

| Arquivo | Papel |
|---|---|
| `modelo/projeto.py`, `arquivos/ebim.py` | `TipoParede`, `Eixo`, campos novos, formato 5 |
| `modelo/operacoes.py` | tipos, eixos, porta com lado; passa a regra de «ficar no lugar» |
| `modelo/geometria.py` | `mesma_face`, guias de alinhamento |
| `modelo/paredes.py` (novo) | edição de paredes |
| `modelo/linha_parede.py` (novo) | linha de desenho, retângulo, trechos que faltam |
| `modelo/regras.py`, `modelo/eletrodutos.py` | usar `mesma_face` |
| `desenho/planta.py` | porta com lado e dobradiça; eixos |
| `interface/barra_opcoes.py` (novo) | tipo, linha de desenho, janela de tipos |
| `interface/ferramentas_parede.py` (novo) | retângulo, eixo, edição, medir |
| `interface/cotas_temporarias.py` (novo) | cotas, edição e arrasto |
| `interface/ferramentas.py`, `vista.py`, `janela.py`, `paineis.py`, `comandos.py`, `app.py` | ligações |

Convenção usada em todo o plano: **esquerda** é a do sentido `(x1,y1) → (x2,y2)`; `lado = +1` esquerda, `-1` direita.

---

### Task 0: cópia de segurança

- [ ] Copiar para `backup-versoes\0.2.0a7\`; criar o diário. Rodar a suíte: código 0.

### Task 1: tipos de parede, eixos, porta com lado e formato 5

**Files:** Modify `modelo/projeto.py`, `modelo/operacoes.py`, `arquivos/ebim.py`, `desenho/planta.py`. Test `tests/test_arquitetura_modelo.py`.

**Interfaces — Produces:**
- `TipoParede(id, nome, espessura, altura)`; `Eixo(id, nome, x1, y1, x2, y2, camada="Eixos")`; `Parede.tipo: str = ""` (vazio: personalizada); `Abertura.lado: int = 1`; `Abertura.dobradica: str = "inicio"` (`"inicio"|"fim"`).
- `Projeto.tipos_parede`, `Projeto.eixos`, `Projeto.tipo_parede(id)`, `Projeto.eixo(id)`. `item()` acha eixos; `pav_do_item(eixo)` é o pavimento ativo. Dados sem a chave `tipos_parede` recebem os três de fábrica (ids `tp15`, `tp25`, `tp10`).
- `op.nova_parede(p, pav, a, b, espessura=0.15, altura=2.80, tipo="")`; `op.novo_tipo(p, nome, espessura, altura) -> TipoParede`; `op.alterar_tipo(p, tipo_id, **campos)`; `op.excluir_tipo(p, tipo_id)`; `op.definir_tipo_parede(p, ids, tipo_id)`; `op.novo_eixo(p, a, b, nome=None) -> Eixo`; `op.renomear_eixo(p, eixo_id, nome)`; `op.mover`, `girar`, `excluir` aceitam eixos.
- `op.alterar_abertura` aceita `lado` e `dobradica`; `op.copiar` os mantém.

- [ ] Testes: projeto salvo no formato 4 (montado no teste sem as chaves novas) abre com paredes `tipo == ""`, três tipos, mesmas áreas, aberturas `lado 1`/`dobradica "inicio"` e o **mesmo desenho da porta**; salvar grava versão 5 e reabrir mantém tipos, eixos e porta; arquivo versão 6 é recusado; `alterar_tipo` muda as paredes do tipo e, com janela que deixa de caber, levanta `ErroOperacao` citando-a e nada muda; `alterar_parede` esvazia `tipo`; `excluir_tipo` idem; nomes automáticos: primeiro eixo vertical «A», segundo «B», primeiro horizontal «1»; nome repetido recusado; porta com `lado -1` desenha o arco do outro lado, `dobradica "fim"` parte da outra ponta.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 2: o que está na parede fica no lugar

**Files:** Modify `modelo/geometria.py`, `modelo/operacoes.py`, `modelo/regras.py`, `modelo/eletrodutos.py`. Test `tests/test_paredes_posicao.py`.

**Interfaces — Produces:**
- `op.redefinir_pontas(p, parede_id, a, b) -> None`: se o eixo novo é a mesma reta do antigo, portas, janelas e pontos mantêm o lugar na planta; se a parede mudou de direção, mantêm a distância até a ponta que não se moveu (as duas pontas movidas: a distância até o início). O que ficar fora levanta `ErroOperacao` com o nome de cada item. `op.mover_ponta` passa a usá-la (deixa de «empurrar» o ponto para dentro).
- `geo.mesma_face(p, a, b, oposta=False) -> tuple[float, float, list] | None`: se os elementos estão na mesma face (ou, com `oposta`, em faces opostas) da mesma parede **ou de trechos alinhados e encostados** de mesma espessura, devolve as distâncias de cada um numa coordenada comum e as aberturas nessa coordenada `[(tipo, centro, largura, altura, peitoril)]`.
- `regras.cota_livre`, `regras.atraves_da_parede(p, a, b)`, `eletrodutos.rota_padrao` e `op._acompanhar_eletrodutos` passam a usar `mesma_face`.

- [ ] Testes: parede 0→8 com porta em 5,0 e tomada em x=6: arrastar o início para x=1 mantém porta em x=5 e tomada em x=6 (hoje deslocam); encurtar o fim até x=4 é recusado citando porta e tomada, nada muda; girar a parede pela ponta final mantém a distância ao início; duas paredes alinhadas 0→4 e 4→8 com duas tomadas na mesma face: `mesma_face` devolve distâncias corretas, `cota_livre` não é `None`, e uma porta num dos trechos entre elas torna `None`; trecho com direção invertida (8→4) continua valendo; espessuras diferentes ou folga de 5 cm → `None`.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 3: dividir, aparar/estender e unir

**Files:** Create `modelo/paredes.py`. Test `tests/test_paredes_edicao.py`.

**Interfaces — Consumes:** `op.redefinir_pontas`. **Produces:**
- `paredes.dividir(p, cat, parede_id, ponto) -> tuple[str, str]`: o primeiro id é o original (do início ao corte).
- `paredes.aparar_estender(p, cat, referencia_id, parede_id, clique) -> None`: referência parede ou eixo; leva a ponta ao **eixo** da referência; `clique` marca o trecho que fica. Paralelas ou sem encontro útil: `ErroOperacao`.
- `paredes.unir(p, cat, a_id, clique_a, b_id, clique_b) -> str | None`: canto (devolve `None`) ou, se alinhadas, de mesmas medidas e se tocando, uma só parede (devolve o id que fica).

- [ ] Testes: dividir leva cada porta e ponto ao seu pedaço, no mesmo lugar; dividir no meio de vão, a menos de 5 cm da ponta ou camada travada: recusa. Um eletroduto «pela parede» entre as duas tomadas mantém comprimento e `regras.problemas` igual antes e depois (Review Focus 2). Aparar com referência no meio mantém o lado clicado, nos dois lados; estender fecha o T e a área do ambiente aparece; referência eixo funciona; aparar parte com porta ou ponto recusa citando-os; unir em L a partir de paredes que se cruzam e que não se tocam; unir alinhadas devolve uma parede com todas as aberturas no mesmo lugar e é o inverso de `dividir`; camada travada numa porta que mudaria de parede recusa tudo (Review Focus 3).
- [ ] Ver falhar, implementar, suíte código 0.

### Task 4: deslocar mantendo as ligações, vãos livres, alinhar e comprimento

**Files:** Modify `modelo/paredes.py`. Test `tests/test_paredes_ligacoes.py`.

**Interfaces — Produces:**
- `paredes.vaos_livres(p, parede_id) -> dict[int, tuple[float, str] | None]` com chaves `1` e `-1`: distância face a face até a paralela mais próxima cujo comprimento se sobrepõe, e o id dela.
- `paredes.deslocar(p, cat, parede_id, distancia) -> None` (positivo: para a esquerda): regras da seção 6.2.
- `paredes.alinhar(p, cat, parede_id, ref_a, ref_b, clique_face) -> None`: `ref_a/ref_b` definem a linha de referência; `clique_face` escolhe a face ou o eixo da parede.
- `paredes.mudar_comprimento(p, cat, parede_id, comprimento, ponta: int = 1) -> None`: move a ponta `1` (final) ou `0`; paredes ligadas nela acompanham como em `deslocar`.

«Ligadas» usa as mesmas tolerâncias de `juncoes` (`MESMO_PONTO`, face + `FOLGA_FACE`).

- [ ] Testes: a cena da aceitação 1 montada com `nova_parede` (eixos em x = 0; 3,15; 6,30; 9,45 e y = 0; 3,15) tem três áreas de 9,00; `deslocar` a primeira interna para dar vão 2,50 resulta em 7,50, 10,50 e 9,00, portas e pontos de cima e de baixo no lugar e os da deslocada junto; num retângulo isolado, deslocar um lado estica os dois vizinhos; vizinha inclinada estica no próprio alinhamento até o novo encontro; ponta em T desliza; passar do fim da atravessada, deixar vizinha com menos de 5 cm ou invertida: recusa sem mudança; vizinha, porta ou ponto em camada travada: recusa sem mudança (Review Focus 3); `vaos_livres` ignora paralela sem sobreposição e dá os mesmos valores com a parede desenhada ao contrário (Review Focus 1); alinhar face com face e eixo com eixo; não paralela recusada; `mudar_comprimento` nas duas pontas; eletrodutos acompanham os pontos movidos.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 5: paralela e espelhar

**Files:** Modify `modelo/paredes.py`, `modelo/curvas.py` se necessário. Test `tests/test_paredes_copia.py`.

**Interfaces — Produces:**
- `paredes.paralela(p, parede_id, distancia, lado: int, medida: str = "livre") -> str` (`"livre"|"eixo"`): mesma espessura, altura e tipo; sem portas, janelas ou pontos; pontas no comprimento do eixo original.
- `paredes.espelhar(p, cat, ids, a, b, manter: bool = True) -> list[str]`: com `manter`, cria cópias (portas vão com a parede, pontos sem circuito, sem eletrodutos e comandos); sem `manter`, move os itens e os eletrodutos acompanham espelhados. Em ambos, `Abertura.lado` e `Parede` ficam tais que a porta desenhada é o reflexo exato, e o ponto de parede vai para a face refletida.

- [ ] Testes: vão livre 3,00 entre faces nos dois lados, com parede em qualquer sentido e a 30° (Review Focus 1); `"eixo"` mede entre eixos; distância ≤ 0 recusada; duas paralelas sobre o retângulo `9,30 × 3` dão 3 × 9,00; espelhar: o conjunto de pontos do desenho da porta (folha e arco) espelhada é igual ao reflexo do original (tolerância 1 mm), para eixo vertical, horizontal e a 45°; ponto continua na face correspondente; sem `manter`, o comprimento de cada eletroduto não muda e a curva é o reflexo; camada travada recusa.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 6: linha de desenho, retângulo e guias

**Files:** Create `modelo/linha_parede.py`. Modify `modelo/geometria.py`. Test `tests/test_linha_parede.py`.

**Interfaces — Produces:**
- `linha_parede.eixo_da_linha(cliques: list, espessura: float, linha: str, fechado: bool = False) -> list` (`"eixo"|"esquerda"|"direita"`): pontos do eixo, com cantos no encontro das retas deslocadas.
- `linha_parede.retangulo(c1, c2, espessura, medida: str = "eixo") -> list` (`"eixo"|"interna"|"externa"`): quatro cantos do eixo, anti-horário.
- `linha_parede.trechos_que_faltam(p, pav, a, b, espessura) -> list[tuple]`: pedaços de `a→b` sem parede já existente no mesmo eixo.
- `geo.alinhar_cursor(cursor, pontas, tol) -> tuple[ponto, list[tuple]]`: encaixa X e/ou Y numa ponta e devolve as guias a desenhar.

- [ ] Testes: «face esquerda» e «direita» em sequência em L, em ângulo de 60° e fechada: cada segmento do eixo dista meia espessura da linha clicada, do lado certo, e o canto de fechamento coincide; sequência colinear não gera erro; `retangulo((0,0),(3,3),0.15,"interna")` criado dá área 9,00; `"externa"` dá face externa 3 × 3; cantos em qualquer ordem (Review Focus 1); `trechos_que_faltam` com sobreposição total devolve vazio, parcial devolve o resto, perpendicular devolve tudo; guia encaixa só dentro da tolerância e combina X de uma ponta com Y de outra.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 7: tela de desenho

**Files:** Create `interface/barra_opcoes.py`, `interface/ferramentas_parede.py` (retângulo e eixo). Modify `interface/ferramentas.py` (`DesenharParede`), `vista.py`, `janela.py`, `paineis.py`, `comandos.py`, `desenho/planta.py` (eixos com bolinha e nome, em todos os pavimentos). Test `tests/test_interface_arquitetura.py`.

**Interfaces — Consumes:** tarefas 1 e 6. **Produces:** `janela.barra_opcoes` com `.tipo()`, `.linha()` e `.definir(tipo=None, linha=None)`; `DesenharParede.valor(v)`; ferramentas `Retangulo`, `CriarEixo`; `janela.perguntar_*` substituíveis nos testes.

- Barra visível só com Parede, Retângulo ou Paralela. No Retângulo, a linha oferece «Eixo», «Medida interna», «Medida externa».
- Comprimento digitado: na direção cursor − último ponto, depois de snap e ortogonal. Cursor sobre o ponto: mensagem.
- Retângulo: dois cantos, ou `@largura;profundidade`.
- Backspace com a linha de comando vazia desfaz o último trecho; cada trecho (com o ajuste do canto anterior) é um passo.
- Durante o desenho: comprimento e ângulo no elástico.
- Aba Arquitetura nos grupos da seção 9 (botões de edição entram na tarefa 8). Propriedades da parede mostram o tipo; as da porta, lado e dobradiça.

- [ ] Testes: apontar à direita e digitar `3,5` cria 3,50; com ortogonal e cursor torto, o trecho sai reto; `@9,30;3` em «Medida interna» cria quatro paredes e área 27,90; «face esquerda» em quatro lados fecha 3 × 3 sem fresta; Backspace volta um trecho e o desenho continua dele; texto, `0`, `-2`, `1e9` e vazio mostram mensagem, nada muda e a ferramenta segue ativa (Review Focus 4); trocar o tipo na barra muda a espessura da próxima parede; janela de tipos cria, altera e exclui com desfazer; eixo criado aparece nos dois pavimentos e dá snap; barra some em outras ferramentas.
- [ ] Ver falhar, implementar, suíte código 0.

### Task 8: tela de edição, cotas temporárias, medir e filtro

**Files:** Modify `interface/ferramentas_parede.py` (aparar/estender, unir, alinhar, paralela, dividir, espelhar, medir). Create `interface/cotas_temporarias.py`. Modify `vista.py`, `janela.py`, `comandos.py`, `ferramentas.py` (`Selecionar`: cotas e arrasto pelo meio), `app.py` (autoteste desenha um retângulo, divide e confere as áreas). Test `tests/test_interface_edicao.py`.

**Interfaces — Consumes:** tarefas 3 a 5. **Produces:** `cotas_temporarias.cotas(p, parede_id) -> list[Cota]` (`Cota(tipo: "vao"|"comprimento", lado: int, a, b, valor: float)`); `janela.vista.editar_cota(indice, texto) -> bool` (o campo na tela chama este método); `janela.perguntar_filtro(contagem: dict) -> set | None`.

- Cotas só com uma parede selecionada. Editar vão desloca a selecionada; editar comprimento move a ponta final, ou a inicial se o último clique numa ponta foi nela.
- Arrastar a parede pelo meio desloca na perpendicular; arrastar a ponta continua como hoje.
- Espelhar pergunta «manter o original» por uma caixa na barra de opções, marcada.
- Cada ferramenta tem dica com a ordem dos cliques; Esc ou botão direito termina; recusa mostra mensagem e a ferramenta continua.
- Filtro: categorias Paredes, Portas e janelas, Pontos (por categoria do catálogo), Eletrodutos, Ambientes, Eixos, Fundos.

- [ ] Testes por clique na tela: cada comando uma vez, pelo botão e pelo atalho; aparar em sequência até Esc; paralela com `3` e clique no lado; vão digitado `2,50` dá 7,50/10,50/9,00; campo de cota aberto por clique no número; entradas ruins na cota e na paralela (Review Focus 4); arrasto pelo meio com Desfazer único; medir não muda a revisão do documento; filtro desmarcando uma categoria; cotas somem com duas paredes selecionadas; autoteste termina «OK».
- [ ] Capturas na plataforma `windows`: barra de opções, cotas temporárias, aba Arquitetura (destruir a janela antes de sair).
- [ ] Suíte código 0. Medir no caso grande de `test_automatico._grande` o tempo de `deslocar` e da repintura das cotas; registrar no diário.

### Task 9: revisão independente

- [ ] Um revisor sem contexto, no modelo mais capaz disponível, com a especificação, este plano, o Review Focus, o diário e o diff contra `backup-versoes\0.2.0a7`. Uma única passada de correções para Críticos e Importantes (graduados pelo efeito no usuário), cada uma com teste visto falhar; menores adiados e listados.

### Task 10: versão 0.2.0a8

- [ ] Versão em `__init__.py`, `pyproject.toml`, `README.md`, `tests/test_interface.py`; `docs/conferencia-0.2.0a8.md` com os passos da aceitação (seção 10) e os limites.
- [ ] Aceitação 1 a 11 rodada como teste ou roteiro; aceitação 9 com **cópia** de `projetos-teste\casa-3-ambientes`.
- [ ] `construir.py` com código 0 e autoteste do pacote OK. **Instalar só se o usuário pedir.**
