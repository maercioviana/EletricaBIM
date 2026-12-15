# EletricaBIM 0.2.0a9 (prévia): o que conferir

Arquitetura, etapa 2: portas e janelas (proposta `2026-11-27-portas-janelas-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

**Antes de testar:** trabalhe numa **cópia** dos seus projetos. Um projeto salvo na 0.2.0a9 **não abre** na versão anterior.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Aba Arquitetura › Porta ou Janela: escolher cada modelo na barra | Sete modelos; medidas iniciais editáveis; confira se os **desenhos** servem para você |
| 2 | Mover o mouse por cima e por baixo de uma parede; tecla Tab | A porta abre para o lado do cursor; Tab troca a dobradiça; vermelha quando não cabe |
| 3 | Com o cursor perto de um canto, digitar `0,15` e Enter | Vão a 15 cm da face da parede vizinha |
| 4 | Selecionar uma porta; clicar nos números | A distância desliza a porta; a largura mantém o centro |
| 5 | Clicar nas setas ⇅ e ⇆ | Invertem o lado de abrir e a dobradiça; Desfazer volta |
| 6 | Arrastar a porta na parede e para outra parede | A prévia mostra como vai ficar antes de soltar; onde não cabe, nada muda |
| 7 | Pôr um interruptor atrás da folha | Aviso no painel Avisos; clicar mostra o interruptor e a porta. Num interruptor do lado da fechadura, sem aviso |
| 8 | Abrir uma cópia de um projeto antigo | Portas e janelas desenhadas como antes (conferido automaticamente numa cópia do projeto de três ambientes) |

## Como as distâncias são contadas

- Vão até a **face** da parede que chega ou cruza, ou até outra porta ou janela; sem isso, até a ponta.
- Paredes divididas, alinhadas e encostadas contam como uma só. Um vão que cairia exatamente na emenda é recusado: use **Unir cantos**.
- Uma parede que continua com pouco desvio (até 45°) quase não ocupa espaço na emenda.

## Limites conhecidos

- O aviso de interruptor é **critério do programa, não regra de norma**. Não verifica interruptor em parede que faz canto.
- Os desenhos são próprios e não foram conferidos com norma de representação.
- Nas propriedades, mudar a largura ou o «eixo a partir do início» ainda deixa o vão passar por cima de uma divisória, como antes. As cotas, o arrasto e o lançamento recusam.
- Uma porta antiga que já está sobre uma divisória não mostra a cota desse lado e só se move para onde caiba inteira.
- A distância `0` (encostada) não é aceita.
- As setas somem quando o vão fica muito pequeno na tela: aproxime o zoom. As cotas ficam do lado oposto à folha e podem sair da área visível perto da borda.
- É possível arrastar uma porta para uma parede de **camada oculta**.
- Na janela de correr, o desenho muda conforme o lado do cursor e o Tab.
- Na barra, escreva o peitoril zero como `0` ou `0,00` (`0.0` é recusado).
- Pilar, viga, laje, forro, telhado, escada e cópia entre pavimentos são a etapa 3. Não há vista 3D.
