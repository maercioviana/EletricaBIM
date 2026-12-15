# Resolver as pendências antes de fechar a 0.2.0a16

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** zerar as falhas adiadas (a3 a a16), entregar vigas, lajes, fachadas e cortes e as duas decisões de 28/11/2026. **Só no fim** gerar a versão e o instalador. Nenhuma versão nova: tudo é a 0.2.0a16.

**Decisões do usuário (28/11/2026):** escopo = «falhas + seus pedidos»; porta copiada = «reflexo, como num espelho»; caixa cheia = «liga tudo e pede», com a nova caixa feita a partir da cheia e o usuário escolhendo «quantos e quais eletrodutos vão acompanhar a nova caixa»; sem versões intermediárias.

**Specs:** `2026-11-28-caixas-estrutura-projeto.md` (seções 7 e 8: vigas, lajes, fachadas, cortes), `2026-11-27-vistas-projeto.md` (seção 7) e este documento (seções A e B).

**Tech Stack:** Python 3.13, Shapely, PySide6, pytest. **Nenhum download.**

## Global Constraints

- Nenhum ponto ou caixa é criado sem a pessoa indicar onde. Nada de valor de norma, marca, código ou preço inventado. Estrutura é só desenho.
- Cada falha: teste que a reproduz, visto falhar, depois a correção. Item que ao reproduzir se mostrar já resolvido ou impossível de reproduzir vai para o diário com a evidência, e para a lista final.
- Cada ação é um Desfazer; operação recusada não muda nada; camada travada recusa.
- Formato do arquivo: continua **10** (a 10 nunca foi entregue; vigas, lajes, fachadas e cortes entram nela. Muda o que a spec previa, que era 11).
- Janela em 1366 × 690. Testes sem `%APPDATA%`, código 0; janelas Qt destruídas; sem `QToolBar` com `QAction` da faixa.
- Sem git: antes de começar, copiar o estado atual para `backup-versoes\0.2.0a16-antes-das-pendencias\`; diário `backup-versoes\progresso-0.2.0a16-pendencias.md`.
- **Não gerar instalador antes da última tarefa. Instalar só se o usuário pedir.**

## A. Porta copiada, como num espelho

A cópia de porta ou janela é o **reflexo** da original: copiada para a parede oposta, a dobradiça fica do mesmo lado da planta e a folha abre no sentido contrário (para dentro do cômodo). Meu complemento, para os outros destinos: **ao longo da mesma parede**, o espelho é perpendicular a ela (a dobradiça troca de lado); **numa parede que faz canto**, o espelho é a bissetriz do canto. Qualquer ajuste depois é pela edição (setas, ↔, ↕).

## B. Caixa cheia: você decide

1. O lançamento liga tudo, como hoje, e avisa.
2. Se houver caixa acima do limite, o programa a destaca e abre **Dividir caixa** (também disponível em qualquer momento, com uma caixa de teto selecionada).
3. Você **clica onde quer a caixa nova**. Ela é uma **caixa de passagem de teto**, do mesmo modelo da cheia se a cheia for caixa; se a cheia for um ponto de luz ou outro ponto, octogonal 4x4 (nunca um ponto de luz). Continua de teto mesmo perto de parede.
4. Uma lista mostra **cada eletroduto da caixa cheia** (circuito e para onde vai); você marca os que **passam para a nova**. A lista mostra ao vivo quantos ficam em cada caixa.
5. Quando um circuito fica **dos dois lados**, o programa cria **um eletroduto desse circuito entre as duas caixas**, para o circuito não se interromper; ele entra na contagem mostrada. Se todos os eletrodutos do circuito passarem, não é preciso.
6. Confirmar é um passo de Desfazer. Cancelar não muda nada. Eletroduto que as regras não permitam levar para a nova (por exemplo, descida para ponto de outro cômodo) é recusado, dizendo qual e por quê.
7. A caixa e os trechos mexidos passam a ser **manuais**: um novo «Lançar automático» não os desfaz.
8. Depois de confirmar, se ainda houver caixa acima do limite, o programa oferece a próxima.

## Review Focus

1. Dividir uma caixa em que o circuito vem do quadro: continua uma só saída por circuito no quadro e a continuidade não se perde, qualquer que seja a escolha marcada. Tarefa 2.
2. Porta copiada para parede desenhada em qualquer sentido, oposta, mesma parede e canto. Tarefa 1.
3. Corte que passa rente ou ao longo de uma parede, por um vão, por um pilar e por uma laje; fachada de projeto vazio ou de um só lado. Tarefa 9.
4. Laje de contorno cruzado, de área nula ou copiada de cômodo em L; viga de comprimento zero. Tarefa 8.
5. Projeto antigo (formatos 3 a 9) e o de três ambientes abrem iguais depois de tudo. Tarefa 10.

---

### Task 1: porta copiada como num espelho (seção A)
- [ ] testes dos quatro destinos, nos quatro sentidos de parede; RED; implementar em `operacoes._copiar_abertura`; suíte.

### Task 2: Dividir caixa (seção B)
- [ ] `modelo/dividir_caixa.py` (candidatos, contagem prevista, aplicar), testes de continuidade, saída única, recusa por regra e relançamento; diálogo e ferramenta; avisos do lançamento passam a oferecer o comando; captura em 1366 × 690.

### Task 3: falhas de eletrodutos, traçado e lançamento
- [ ] **E1** (a3) mudar a altura de um ponto de teto leva o trecho horizontal e o vértice manual
- [ ] **E2** (a3) a altura do quadro (`altura_q`) não é acompanhada
- [ ] **E3** (a3) diferença de altura menor que 5 cm deixa o trecho direto inclinado
- [ ] **E4** (a3) descida movida à mão deixa de acompanhar; camada Eletrodutos travada não impede o acompanhamento
- [ ] **E5** (a3) ponto que passa para outra parede não refaz a rota
- [ ] **E6** (a4) trecho de parede com mais de 15 m: avisar com os ids (não dividir: não se cria caixa)
- [ ] **E7** (a4) trecho de comprimento zero em planta não se seleciona por clique
- [ ] **E8** (a4) arco de parede pode virar para a outra face quando um ponto passa pelo vizinho
- [ ] **E9** (a4) arandela ao lado do interruptor vai pela laje
- [ ] **E10** (a4) arandela aceita trecho de dados
- [ ] **E11** (a4) penalidade negativa e máximo zero aceitos nos parâmetros
- [ ] **E12** (a4) texto «trecho antigo» também em trecho de circuito removido
- [ ] **E13** (a4) lacunas de teste: janela na parte vertical, medidor–quadro, trecho marcado como obstáculo, parede fora da contagem
- [ ] **E14** (a4) a curva termina na face da parede, ao lado do símbolo
- [ ] **E15** (a6) caixa lotada só com trechos manuais não avisa no retorno do lançamento
- [ ] **E16** (a15) o painel Avisos repete o mesmo problema
- [ ] **E17** (a15) caixa de passagem perto da parede gruda nela sem a pessoa querer: escolha «teto» ou «parede» ao lançar
- [ ] **E18** (a15) caixa lançada no teto nasce 4x2: no teto, nasce octogonal 4x4
- [ ] **E19** (a15) projeto grande perto do limite de 10 s: medir e reduzir

### Task 4: falhas de peças, cadastro e paletas
- [ ] **P1** (a7) peça de fábrica removida numa versão futura faria o arquivo do usuário ser recusado inteiro
- [ ] **P2** (a7) escolha do usuário em opção de um só valor não gera «sem peça»
- [ ] **P3** (a7) fator fracionado mostra quantidade fracionada em «un»
- [ ] **P4** (a7) dois programas abertos sobrescrevem o cadastro um do outro
- [ ] **P5** (a7) erro em «Nova peça» fecha a janela e perde o digitado
- [ ] **P6** (a10) o painel aceita módulos que não cabem na caixa (aviso, pela capacidade já cadastrada; sem inventar capacidade)
- [ ] **P7** (a10) NaN escrito à mão em `paleta.json` quebra o clique
- [ ] **P8** (a10) número de item do usuário reaproveitado após remover
- [ ] **P9** (a10) aviso falso «luz sem comando» com controle de ventilador e interruptor inteligente
- [ ] **P10** (a10) catálogo do usuário copiado na a9 mantém a arandela antiga e sem as opções novas
- [ ] **P11** (a10) ponto de força oferece 380 V e itens de 127 V acusam incompatibilidade em projeto 220/380: a mensagem passa a explicar; as tensões não mudam
- [ ] **P12** (a10) a busca da paleta olha só nome, grupo e aba

### Task 5: falhas de arquitetura
- [ ] **A1** (a8) campo de cota aberto não acompanha o zoom
- [ ] **A2** (a8) trocar entre si os nomes de dois tipos de parede é recusado
- [ ] **A3** (a9) arrastar permite soltar numa parede de camada oculta
- [ ] **A4** (a9) janela de correr muda com o Tab e o cursor, contra a spec
- [ ] **A5** (a9) peitoril «0.0» ou «0.00» é recusado
- [ ] **A6** (a16) pilar de altura vazia com base acima do pé-direito baixado some sem aviso
- [ ] **A7** (a16 e a14) arquivo mexido à mão: id repetido, pavimento desconhecido ou `opcoes` que não é dicionário

### Task 6: falhas de pranchas e telas
- [ ] **T1** (a11) Tab ou Enter num campo do painel leva o foco para as abas
- [ ] **T2** (a11) logotipo PNG estragado é aceito e impede o PDF
- [ ] **T3** (a11, a4, a12) mensagem de erro ou de ajuda antiga continua na linha
- [ ] **T4** (a11) margem inferior zero: a caixa do aviso de prévia cobre a moldura
- [ ] **T5** (a11) prancha «Personalizado» por código sem anterior dá erro
- [ ] **T6** (a11) carimbo reduzido pode ficar com letra abaixo do mínimo sem aviso
- [ ] **T7** (a11) o PDF arredonda a página para pontos inteiros
- [ ] **T8** (a12) pavimento da vista excluído: comandos continuam acesos
- [ ] **T9** (a12) duas vistas com o mesmo nome
- [ ] **T10** (a12) cada botão direito cria um menu que não é descartado
- [ ] **T11** (a11) rótulos de fiação sobrepostos na planta

### Task 7: falhas do isométrico, das elevações e de desempenho
- [ ] **V1** (a12) a caixa do quadro não esconde o que passa atrás
- [ ] **V2** (a12) rótulo do ponto passa sobre o símbolo no isométrico
- [ ] **V3** (a12) em «escondida», anotação sobre trecho invisível
- [ ] **V4** (a14) em 1:50, rótulos de tomadas próximas se sobrepõem na elevação
- [ ] **V5** (a14) em face estreita, anotação sobre o lado do vão
- [ ] **V6** (a14) o nome automático da vista não acompanha a letra nem o ambiente
- [ ] **V7** (a14) face fora de ambiente usa o comprimento do eixo e perde pontos no canto; ilha fora de «Elevações do ambiente»
- [ ] **V8** (a14) vários eletrodutos da mesma caixa sobem na mesma linha
- [ ] **D1** (a11, a12, a14, a16) desempenho: ajuste de janela, isométrico grande, prancha com várias elevações e pilares circulares. Meta: medir antes e depois e informar; sem prometer número

### Task 8: vigas e lajes (A27, seção 7)
- [ ] modelo e edição (inclui nomes V e L, arrastar pontas e vértices); desenhos (planta tracejada, isométrico, elevação); camadas e disciplinas; tela; aceitação 1 a 5 da etapa 3 (a 6 passa a ser formato 10).

### Task 9: fachadas e cortes (A26 seção 7 e A27 seção 8)
- [ ] fachadas (quatro lados e por ângulo); linha de corte na planta com letra, lado e profundidade; cortados preenchidos; paredes, vãos, instalação e estrutura; tela, navegador, painel, pranchas; aceitação 1 a 3 da etapa 3 da A26.
- [ ] exportar as vistas do projeto de três ambientes, olhar e corrigir.

### Task 10: revisão independente
- [ ] Dois revisores (modelo opus), em sequência: um sobre as correções (tarefas 1 a 7), outro sobre vigas, lajes, fachadas e cortes. Um passo de correção para Crítico e Importante. Menores que sobrarem **não são adiados em silêncio**: ou são corrigidos, ou entram na lista final para o usuário decidir antes do instalador.

### Task 11: fechamento
- [ ] Comparar o projeto de três ambientes (circuitos, cabos, materiais); conferência única `docs\conferencia-0.2.0a16.md`; suíte e autoteste; **então** gerar o instalador e testar o empacotado. Instalar só se o usuário pedir.

## Fora deste plano

- **Dependem de você:** edição da NBR 5410; documento de demanda da Enel para o Rio; enviar as cartas aos fabricantes; validar os valores de referência e a fiação (seção 9 do projeto); testar o programa. Também decidir se mudar o pé-direito deve mover os pontos de teto (pendente desde a a3).
- **Roteiro, não pedido agora:** tabelas e unifilar, conjunto automático de pranchas, carimbo importado e DXF, linhas de produtos, pontos novos das outras abas, forro, telhado, escada, cópia entre pavimentos, PDF como fundo, ajuda e manual, poder de interrupção, demanda por faixas, vista 3D.
- **Não são falhas:** cores iguais para todos os circuitos (seria recurso novo).
