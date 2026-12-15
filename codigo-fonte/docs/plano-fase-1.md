# EletricaBIM, fase 1: plano de implementação

> Execução nesta sessão, sem subagentes. Testes escritos antes do código no modelo e nos arquivos.

**Objetivo:** programa instalável em que se monta a base de arquitetura, lançam-se os pontos, edita-se, salva-se e reabre-se.
**Arquitetura:** `modelo` e `arquivos` sem Qt; `desenho` gera primitivas; `interface` em PySide6. Desfazer por fotografias do projeto; os bytes dos fundos ficam fora delas.
**Especificação:** `docs/2026-11-26-eletricabim-projeto.md` (revisão 3), seções 3, 4, 5 (fase 1), 8, 9 e 13.

## Regras globais

- Python 3.13 em `.venv`. Só os pacotes aprovados e suas dependências. Sem `pytest-qt`.
- Metros, Z para cima. Ângulos do modelo em graus, anti-horário.
- Textos da interface em português. Ícones desenhados em código.
- GPL-3.0-or-later; cabeçalho SPDX em cada arquivo.
- Sem scripts `.ps1`. Sem commits (não foram pedidos).
- A suíte só vale com código de saída 0.
- Nada das atualizações A1 a A9.

## O que mais pode dar errado (cada item tem teste)

1. Arquivo corrompido ou de versão mais nova: recusar com mensagem e manter o projeto aberto (tarefa 4).
2. Falha no meio da gravação: o arquivo anterior fica intacto (tarefa 4).
3. `catalogo.json` do usuário com erro: dizer qual é o erro e usar o catálogo de fábrica (tarefa 3).
4. Excluir parede ou pavimento com dependentes: nenhum item órfão; o último pavimento não pode ser excluído (tarefas 1 e 2).
5. Entrada ruim na linha de comando (`2,5;`, `abc`, `@1<`): mensagem, sem alterar o modelo (tarefa 5).

## Arquivos

```
eletricabim/__init__.py            versão "0.1.0"
eletricabim/__main__.py
eletricabim/modelo/projeto.py      dados e serialização
eletricabim/modelo/documento.py    histórico, desfazer, refazer
eletricabim/modelo/operacoes.py    paredes, aberturas, elementos, pavimentos, camadas
eletricabim/modelo/geometria.py    snaps, ancoragem em parede, ambientes
eletricabim/modelo/catalogo.py     carga e validação do catálogo
eletricabim/dados/catalogo.json    catálogo de fábrica
eletricabim/desenho/simbolos.py    primitivas dos símbolos
eletricabim/arquivos/ebim.py       salvar, abrir, recuperação, modelos de projeto
eletricabim/arquivos/fundos.py     DXF e imagem, calibração
eletricabim/interface/comandos.py  interpretação da linha de comando (sem Qt)
eletricabim/interface/vista.py     planta 2D
eletricabim/interface/ferramentas.py
eletricabim/interface/faixa.py  paineis.py  janela.py  icones.py  app.py
tests/                             um arquivo por módulo
instalador/eletricabim.nsi
construir.py                       testes, PyInstaller, autoteste, NSIS
```

## Tarefas

### 1. Projeto, histórico e operações
**Produz:** `Projeto.novo()`, `Projeto.para_dict()`, `Projeto.de_dict(d, recursos)`; `Documento(projeto).executar(descricao, fn) -> resultado`, `.desfazer()`, `.refazer()`, `.modificado`, `.marcar_salvo()`; `operacoes.nova_parede(p, pav, a, b, espessura=0.15, altura=2.80)`, `nova_abertura(p, parede_id, tipo, t, largura, altura, peitoril)`, `novo_elemento(p, cat, tipo, pav, x, y)`, `mover(p, ids, dx, dy)`, `girar(p, ids, centro, graus)`, `copiar(p, ids, dx, dy)`, `excluir(p, ids)`, `mover_ponta(p, parede_id, indice, ponto)`, `novo_pavimento`, `excluir_pavimento`, `nova_camada`, `renomear_camada`, `excluir_camada`.
- [x] Testes: ida e volta do dicionário; desfazer e refazer restauram exatamente; operação que lança exceção não deixa mudança; excluir parede remove aberturas e solta elementos; excluir pavimento remove o que é dele; último pavimento e camada em uso recusados; item em camada travada não muda; copiar não leva circuito.
- [x] Ver falhar; implementar; ver passar.

### 2. Geometria
**Produz:** `ancorar(parede, ponto) -> (t, lado)`, `pose_na_parede(parede, t, lado) -> (x, y, angulo)`, `parede_proxima(paredes, ponto, raio=0.8)`, `snap(candidatos, ponto, tolerancia, modos, origem=None) -> (ponto, modo)` com modos `ponta, meio, intersecao, perpendicular, grade`; `orto(origem, ponto)`; `ambientes(paredes, marcas) -> [(poligono, area, nome, uso)]`.
- [x] Testes: interruptor fica na face do lado clicado e volta-se para fora; girar a parede leva o ponto junto; cada modo de snap com coordenadas conhecidas; sala 4×3 com paredes de 0,15 (eixos) tem área útil 3,85 × 2,85; paredes em T geram dois ambientes; contorno aberto não gera ambiente.

### 3. Catálogo e símbolos
**Produz:** `Catalogo.carregar(caminho_usuario=None) -> (catalogo, avisos)`; `catalogo[id]`; `catalogo.normalizar(id, params)`; `catalogo.categorias`; `simbolos.primitivas(nome, params)`.
- [x] `catalogo.json` exportado do plugin (sem traçados).
- [x] Testes: as sete categorias do plugin presentes; alturas padrão 0,30 / 1,10 / 2,00 / 1,10 / 2,80; JSON inválido e campo ausente geram aviso com o motivo e usam o de fábrica; valor fora do limite é limitado.

### 4. Arquivo de projeto
**Produz:** `ebim.salvar(projeto, caminho)`, `ebim.abrir(caminho) -> Projeto`, `ErroArquivo`; `Recuperacao(pasta)` com `.gravar(projeto, origem)`, `.pendentes()`, `.descartar()`; `salvar_modelo`, `listar_modelos`, `de_modelo`.
- [x] Testes: ida e volta com fundo; `.bak` guarda a versão anterior; falha simulada na gravação mantém o original; versão 99, arquivo truncado e ZIP sem `projeto.json` dão `ErroArquivo`; recuperação de processo vivo não é oferecida; novo a partir de modelo não herda o caminho.

### 5. Fundos e linha de comando
**Produz:** `fundos.ler_dxf(bytes) -> {"unidade", "camadas", "bbox", "segmentos"}` (limite 400.000), `importar_dxf(p, caminho, pav, unidade)`, `importar_imagem(p, caminho, pav, largura_m)`, `calibrar(p, fundo_id, a, b, distancia_real)`, `transformar(fundo, ponto)`; `comandos.interpretar_ponto(texto, anterior) -> (x, y)`, `comandos.resolver(texto) -> nome_do_comando`, `ErroComando`.
- [x] Testes: DXF de 8000×10000 mm vira 8×10 m; calibração faz a distância medida igualar a real e mantém o primeiro ponto; fundo travado recusa calibração; `2,5;3`, `@1;0`, `@3<90`; entradas ruins dão `ErroComando`.

### 6. Planta 2D e ferramentas
**Produz:** `VistaPlanta(QGraphicsView)` ligada ao `Documento`; ferramentas: selecionar (clique, janela, arrastar pontas), parede, porta, janela, elemento, ambiente, mover, copiar, girar, calibrar.
- [x] Testes com QtTest, destruindo as janelas ao fim: desenhar parede por cliques e por coordenadas; lançar interruptor junto à parede; arrastar ponta; camada oculta não é desenhada nem selecionável; desfazer atualiza a vista.

### 7. Janela principal
**Produz:** `JanelaPrincipal`: barra de acesso rápido, faixa (Início, Arquitetura, Elétrica, Vista), navegador (pavimentos, fundos, quadros), propriedades com seletor de tipo (vários de uma vez), paletas, camadas, barra de controle de vista (escala, detalhe, camadas), linha de comando, barra de status (coordenadas, SNAP, ORTO, GRADE, pavimento); novo, novo de modelo, abrir, salvar, recuperação a cada 60 s, disposição lembrada.
- [x] Testes: altura alterada em dois pontos de uma vez e desfeita; fluxo desenhar, salvar, reabrir; arquivo ruim não troca o projeto aberto.
- [x] Conferência visual por captura de tela.

### 8. Empacotamento e instalação
- [x] `app.py --autoteste <saida>`: cria projeto, desenha, salva, reabre e abre a janela; grava o resultado e sai com 0.
- [x] `construir.py`: pytest, PyInstaller em modo pasta sem WebEngine, autoteste do pacote, zip do código-fonte, licenças, NSIS.
- [x] NSIS por usuário em `%LOCALAPPDATA%\Programs\EletricaBIM`, atalhos, associação `.ebim`, desinstalador.
- [x] Instalar em silêncio, rodar o autoteste instalado, abrir o programa, reinstalar por cima, desinstalar mantendo um projeto salvo, e instalar de novo para você testar.
- [x] Preparar o fundo do exemplo (DXF e PNG) e a lista de conferência da fase 1.

## Resultado (26/11/2026)

Todas as tarefas concluídas. Desvios do plano:
- A planta é um `QWidget` com desenho próprio, e não um `QGraphicsView`: clique, snap e desenho ficam num lugar só.
- A representação 2D ficou em `desenho/planta.py`, usada pela tela e pela escolha de itens.
- Corrigidos durante a execução, com teste: dentes nos cantos de parede; queda do programa ao editar um campo do painel de propriedades; Esc sem efeito com o foco na linha de comando; calibração arredondada pela grade.
- Sem commits (não foram pedidos). Sem revisão por um segundo agente (não foi pedido).
