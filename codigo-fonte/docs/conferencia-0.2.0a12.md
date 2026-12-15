# EletricaBIM 0.2.0a12 (prévia): o que conferir

Vistas, etapa 1: **vistas independentes** e **isométrico** (proposta `2026-11-27-vistas-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

**Antes de testar:** trabalhe numa **cópia** dos seus projetos. **Um projeto salvo na 0.2.0a12 não abre na versão anterior.** As pranchas feitas na 0.2.0a11 abrem iguais; as janelas delas viram vistas.

## Começo rápido

1. Aba **Vistas** › **Isométrico**. A vista abre numa aba própria.
2. Na barra sobre o desenho: canto, paredes, altura do corte e o que fazer com a instalação atrás das paredes.
3. **Colocar na prancha**: escolha uma prancha ou «Prancha nova».
4. Na prancha: escala da janela no painel; **Enquadrar desenho** para mover o desenho por dentro; **PDF desta**.

Para pôr uma vista já pronta noutra prancha: abra a prancha e use **Inserir vista**.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Imprimir em **100 %** um isométrico em 1:50 num dos quatro cantos e medir com a régua, **na direção dos eixos** | Parede de 3 m = 60 mm; pé-direito de 2,80 m = 56 mm |
| 2 | Digitar um ângulo que não seja um canto | O título muda para «nas verticais» e o painel explica: só as alturas saem na escala |
| 3 | Pôr a mesma vista em duas pranchas e mudar a vista ou o projeto | As duas mudam |
| 4 | Girar pelos quatro cantos; trocar paredes cortadas, inteiras e transparentes | Nada atrás de uma parede aparece como visível |
| 5 | «Atrás das paredes»: tracejada, escondida, igual | Em «escondida», o painel diz quantos pontos sumiram |
| 6 | Mureta ou parede mais baixa encostada numa alta | A parede alta continua inteira |
| 7 | Excluir uma vista que está em prancha | Pede confirmação, cita as pranchas; Desfazer volta |
| 8 | Fazer um isométrico até o PDF **só com os botões da tela** | Nada depende de digitar, de atalho ou de clique duplo |

O projeto de três ambientes foi conferido automaticamente: mesmos circuitos, cabos, lista de materiais e avisos da 0.2.0a11.

## Escolhas de desenho para você aprovar

- É **desenho isométrico**: medidas nos eixos em tamanho real (e não a projeção, que as reduziria).
- Paredes cortadas a **1,20 m** de início, com o topo do corte preenchido.
- Portas e janelas aparecem como **vãos**, sem as folhas.
- Os símbolos ficam **virados para quem olha**.
- **Hastes** finas mostram onde está o ponto solto (como a luz de teto) e, no modo cortado, o ponto de parede **acima do corte**.
- No isométrico, **tracejado quer dizer escondido**. A marca de fiação corrigida à mão, tracejada na planta, não aparece nele.
- Um rótulo na borda da janela sai **inteiro**, passando um pouco do contorno, ou não sai.
- A barra sobre a vista e a prancha tem **fileiras fixas**, sempre inteiras em 1366 × 768. O botão **Mais** fica na faixa de cima.

## Limites conhecidos

- **Telas baixas com painéis de baixo abertos:** os botões cabem em 1366 × 768 com esses painéis **fechados**. Com Lista de materiais, Relação de cabos ou Avisos abertos, a janela passa a exigir cerca de 823 px de altura na planta (816 já na 0.2.0a11), 856 na prancha e 879 na vista. Feche o painel quando precisar de altura. Isso foi achado depois da instalação; os testes da versão só mediam com os painéis fechados.
- **Elevações de paredes** são a etapa 2 (0.2.0a13); **fachadas e cortes**, a etapa 3 (0.2.0a14).
- Não há laje, telhado, pilar nem viga, nem vista 3D que se gira com o mouse.
- O isométrico **não mostra o fundo importado**.
- **Rótulos se sobrepõem** entre si e, no isométrico, passam por cima do símbolo, principalmente no detalhe alto. Confira o PDF antes de entregar.
- **Projeto grande** (cerca de 150 pontos em dois pavimentos): cada mudança no isométrico leva de **2,5 a 4 segundos**. No projeto de três ambientes, menos de meio segundo.
- A caixa do **quadro** não esconde o que passa atrás dela.
- Uma descida de eletroduto que fica exatamente na face da parede aparece como visível.
- Em «escondida», a notação de um eletroduto pode ficar sobre um trecho que não aparece.
- No canto entre paredes de alturas diferentes, a parte alta termina reta no eixo da parede baixa.
- Com o pavimento de uma vista excluído, alguns botões continuam acesos e a janela mostra «Pavimento excluído».
- Duas vistas podem ter o mesmo nome.
