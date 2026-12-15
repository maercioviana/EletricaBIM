# EletricaBIM 0.1.1: como conferir a fase 1

O programa já está instalado: atalho **EletricaBIM** na área de trabalho e no menu Iniciar. O instalador está em `instalador\saida`. Os arquivos de exemplo estão em `Documents\EletricaBIM\exemplo` (`planta.dxf`, `planta.png` e `casa-exemplo.ebim`).

**Esta versão não calcula nada e não emite documentos.** Não use para obra.

## O essencial do uso

- **Navegar:** a roda do mouse aproxima, e o botão do meio arrasta (duplo clique nele enquadra).
- **Selecionar:** clique; Shift soma. Janela da esquerda para a direita pega o que está inteiro dentro; da direita para a esquerda, o que ela tocar.
- **Comandos:** botões da faixa, ou digite e tecle Enter: `parede` (`pa`), `porta` (`po`), `janela` (`ja`), `ambiente` (`am`), `mover` (`m`), `copiar` (`co`), `girar` (`gi`), `apagar` (`e`), `calibrar` (`ca`), `desfazer` (`u`), `refazer` (`rf`), `enquadrar` (`z`), `salvar` (`sv`), `orto`, `grade`, `snap`.
- **Pontos:** `2,5;3` (absoluto), `@1;0` (relativo), `@3<90` (distância e ângulo).
- **Ortogonal:** F8, o botão ORTO ou o comando `orto`, inclusive no meio de uma parede. Um snap em ponta, meio ou interseção tem prioridade sobre o ortogonal.
- **Encerrar um comando:** Esc, Enter com a linha vazia ou botão direito.
- **Mover, copiar, girar:** selecione primeiro e depois chame o comando.
- **Lançar um ponto:** clique no item da paleta. Os parâmetros, como a altura, ficam em Propriedades.

## Lista de conferência

| # | O que fazer | O que esperar |
|---|---|---|
| 1 | Instalar, abrir, salvar um projeto, desinstalar e instalar de novo | O arquivo salvo continua lá |
| 2a | Projeto novo. Arquitetura ▸ Importar `planta.dxf`. Desenhar uma parede sobre o eixo da frente, usando os snaps | Faces externas com 8,00 × 10,00 m; erro de até 1 cm |
| 2b | Importar `planta.png` (largura estimada: digite 7, de propósito) e calibrar pela porta: os dois cantos da folha/vão, distância 0,90 | A imagem passa a ter cerca de 8 m de largura. **Anote o erro** |
| 3 | Desenhar um cômodo, uma porta e uma janela; usar `ambiente` e escolher o uso | Nome e área útil aparecem |
| 4 | Lançar um interruptor e uma tomada perto de uma parede, dos dois lados | Grudam na face do lado clicado; alturas 1,10 e 0,30 m |
| 5 | Arquitetura ▸ Novo pavimento. Lançar, mover e copiar itens; desfazer e refazer | Cada pavimento mostra só o que é dele |
| 6 | Em Camadas, ocultar e travar "Elétrica" | Oculta some; travada aparece, mas não é selecionada nem aceita pontos novos |
| 7 | Fazer uma alteração, esperar **1 minuto**, encerrar pelo Gerenciador de Tarefas e abrir de novo | O programa oferece recuperar |
| 8 | Desenhar uma sala em sequência com ângulos quaisquer, um canto bem agudo, um canto com duas espessuras (altere uma em Propriedades) e uma parede inclinada terminando no meio de outra | Cantos fechados, sem bico nem fresta. Em ângulo menor que cerca de 19°, a ponta externa é chanfrada |
| 9 | Durante o comando Parede, apertar F8 várias vezes | O ortogonal liga e desliga sem encerrar o comando, e a linha de prévia acompanha na hora |

No item 2a, os cliques caem nas linhas do DXF. Para medir as faces externas, desenhe a parede de um canto externo ao outro e leia o comprimento em Propriedades.

## O que anotar

Para cada item: passou ou não, o que você fez e o que apareceu. Mensagens de erro inesperado ficam em `%LOCALAPPDATA%\EletricaBIM\erros.log`. Mudanças de comportamento que você pedir entram como atualização.

## Limites conhecidos desta versão

- PDF de fundo não é importado: converta a página em imagem.
- Sem espelhar, copiar entre pavimentos, medir distância, filtrar, alinhar, aparar ou estender.
- A cópia deslocada fica no mesmo pavimento.
- Sem ajuda dentro do programa (só as dicas na barra de mensagens e esta folha).
- Nas paredes, o acabamento cobre ponta com ponta e ponta no meio de outra parede (no eixo ou até a face). Uma ponta que só encosta de lado perto do fim de outra parede, sem tocar a ponta dela, não é unida: use o snap de ponta.
- A recuperação é gravada a cada 60 s: pode-se perder o último minuto.
- DXF grande: medido neste computador com linhas soltas. Com 10 mil segmentos, importou em 1,5 s e a edição ficou imediata. Com 100 mil, importou em 14 s e cada lançamento levou 0,5 s. O limite de 400 mil não foi medido.
- Sem assinatura digital: o Windows pode mostrar o aviso do SmartScreen.
- Antes de distribuir a terceiros, falta resolver a oferta do código-fonte do Qt e das demais bibliotecas.
