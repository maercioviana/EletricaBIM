# EletricaBIM 0.2.0a14 (prévia): o que conferir

**Elevações das paredes internas.** Cada elevação é uma vista independente: vai para uma ou mais pranchas e muda quando o projeto muda. **A parte elétrica continua incompleta. Não use para obra.**

O formato do arquivo mudou (versão **9**). Projetos antigos abrem na 0.2.0a14; um projeto salvo nela **não abre** nas versões anteriores. Guarde uma cópia antes de salvar por cima.

## Como criar

Na aba **Vistas**, grupo **Criar**:

- **Elevação de parede:** clique junto à parede, **do lado da face que quer ver**.
- **Elevações do ambiente:** clique dentro do ambiente. Saem todas as faces de uma vez, com letras (A, B, C, D…) em sentido horário a partir do norte. Desfazer tira todas.

Os dois botões voltam sozinhos à planta. Ficam apagados, com explicação na dica, enquanto o pavimento não tiver paredes suficientes.

## O que aparece

- Piso, pé-direito do pavimento, os dois cantos e os vãos de portas e janelas (largura, altura e peitoril, sem as folhas).
- Só os pontos presos **àquela face**, na altura deles, com o símbolo e o circuito. O quadro sai no tamanho real dele.
- Cotas: a altura ao lado de cada ponto e, sob o piso, a distância de cada um ao **canto esquerdo**.
- Descidas dos eletrodutos, com a anotação dos condutores. O trecho que vai pela própria parede entre dois pontos da face sai inteiro.
- No painel: ligar e desligar descidas e cotas, camadas, detalhe, título.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Elevações do ambiente num cômodo retangular | 4 vistas, com as larguras internas |
| 2 | Medir na planta a distância de uma tomada ao canto esquerdo (visto de dentro) | A mesma cota na elevação |
| 3 | Clicar dos dois lados de uma parede que separa dois cômodos | Cada elevação mostra só os pontos do seu lado; os vãos saem espelhados |
| 4 | Mover um ponto, ou mudar a altura dele | A aba e a prancha acompanham |
| 5 | Dividir, unir, espelhar ou esticar a parede de uma elevação | A elevação continua na mesma face |
| 6 | Apagar a parede | A vista mostra «Parede excluída»; o PDF pede confirmação; Desfazer devolve |
| 7 | Colocar na prancha em 1:50 e imprimir em 100 % | Uma face de 3,85 m mede 77 mm |

## Limites

- **Pontos próximos em 1:50:** tomadas a uns 30 cm uma da outra (bancada) ficam com o rótulo por cima do símbolo vizinho. Em **1:25** se lê.
- Numa face estreita, a anotação de uma descida pode ficar sobre o lado de uma porta ou janela.
- Vários eletrodutos da mesma caixa sobem desenhados na mesma linha; as anotações ficam uma embaixo da outra.
- O **nome** da vista é o do momento em que foi criada. Se o cômodo for girado ou renomeado, o título na prancha muda e o nome na lista não.
- **Face fora de um ambiente** (lado externo, pilar ou parede no meio do cômodo): a largura é a do eixo da parede, uns 7,5 cm a menos em cada canto numa parede de 15 cm, e um ponto bem no canto pode ficar de fora. Fachadas são a próxima versão.
- Não há cota da largura da face nem das portas e janelas; leia pela escala gráfica.
- Prancha com 8 elevações num projeto grande (20 cômodos, 200 pontos): cada mudança leva cerca de 0,65 s.
- Em tela de 1366 de largura, a faixa Vistas ganha rolagem; «Colocar na prancha» e «PDF da vista» estão também na barra sobre o desenho.
- Os demais limites da 0.2.0a13 continuam.
