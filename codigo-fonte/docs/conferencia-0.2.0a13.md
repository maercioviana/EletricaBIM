# EletricaBIM 0.2.0a13 (prévia): o que conferir

Correção de **altura da janela** em telas de 768 px. Vistas, isométrico e pranchas continuam como na 0.2.0a12 (veja `conferencia-0.2.0a12.md`). **A parte elétrica continua incompleta. Não use para obra.**

O formato do arquivo **não mudou** (versão 8): projetos salvos na 0.2.0a12 abrem nas duas.

## O que mudou

- A janela cabe em 1366 × 768 com qualquer painel de baixo aberto (materiais, cabos, avisos ou circuitos), na planta, na prancha e na vista. Medido no Windows com tela, em 1366 × 690: a maior altura exigida foi **639 px** (antes chegava a 879).
- A linha de mensagens ocupa **no máximo duas linhas**. O texto inteiro aparece ao parar o mouse sobre ela.
- Em área baixa, a folha e a vista usam uma borda menor, para não virar miniatura.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Abrir a lista de materiais numa prancha e numa vista | A janela continua dentro da tela; todos os botões à vista |
| 2 | Gerar um PDF numa pasta de nome comprido | A mensagem não empurra a janela; o caminho completo aparece na dica |
| 3 | Em tela alta, redimensionar a janela | O desenho usa todo o espaço, como antes |

## Limites

- Em tela de 768 px **com um painel de baixo aberto, sobra uma faixa baixa para o desenho** (cerca de 90 px na prancha e 70 px na vista). Para trabalhar no desenho, feche o painel ou arraste a divisa dele.
- A medida supõe a barra do Windows comum e o **zoom do Windows em 100 %**. Com 125 % ou mais numa tela de 768, não conferi.
- Os demais limites da 0.2.0a12 continuam.
