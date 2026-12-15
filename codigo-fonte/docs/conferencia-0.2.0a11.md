# EletricaBIM 0.2.0a11 (prévia): o que conferir

Pranchas, etapa 1: folha, janelas de planta em escala, carimbo e PDF (proposta `2026-11-27-pranchas-projeto.md`). **A parte elétrica continua incompleta. Não use para obra.**

**Antes de testar:** trabalhe numa **cópia** dos seus projetos. **Um projeto salvo na 0.2.0a11 não abre na versão anterior.**

## Começo rápido

1. Aba **Pranchas** › **Nova prancha** (a primeira é A3 deitada).
2. **Janela de planta**: entra uma janela com a planta do pavimento aberto, em escala automática.
3. Clique na janela e use o painel **Propriedades** para disciplina, escala, título, norte e escala gráfica. Com nada selecionado, o painel mostra a folha.
4. **Editar carimbo** para os dados da obra, logotipo e revisões.
5. **PDF desta**, **de algumas** ou **de todas**.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Imprimir o PDF em **100 %** (sem «ajustar à página») e medir uma parede com a régua | Em 1:50, uma parede de 3 m mede 60 mm |
| 2 | Duas janelas na mesma folha, de disciplinas e escalas diferentes | Cada uma com as suas camadas; o carimbo diz «indicada» |
| 3 | Olhar o PDF | Sem os contornos tracejados, salvo se «Imprimir o contorno» estiver marcado |
| 4 | Arrastar a janela e as alças; setas (1 mm) e Shift+setas (10 mm); Del; Desfazer | Encaixa nas margens e em outras janelas; **Alt** desliga o encaixe; cada ação é um passo de desfazer |
| 5 | **Duplo clique** na janela e arrastar; Esc | O desenho se move dentro da janela, sem mudar a escala |
| 6 | Mudar algo na planta e voltar à prancha | A janela já está atualizada |
| 7 | Preencher o carimbo; trocar a ordem das pranchas; acrescentar revisão | Dados em todas as folhas; numeração acompanha a ordem; a revisão aparece na tabela e no campo |
| 8 | Escrever um nome de obra enorme | Aviso no painel e na exportação; o texto não é cortado |
| 9 | Salvar, fechar e reabrir | Pranchas e logotipo continuam |

O projeto de três ambientes foi conferido automaticamente: mesmos circuitos, cabos, lista de materiais e avisos da 0.2.0a10.

## Confira o desenho do carimbo e das linhas

Tudo abaixo é **escolha minha, não conferida com a ABNT**. Diga o que quer mudar.

| Item | Medida |
|---|---|
| Carimbo | 180 mm de largura, canto inferior direito; logotipo numa coluna de 40 mm |
| Margens iniciais | 10 mm em cada lado |
| Letras do carimbo | Nomes dos campos 1,6 mm; valores 2,6 mm; número da prancha 4 mm; mínimo 1,2 mm |
| Letras da planta | 2,2 mm; título da janela 3 mm; legenda dos condutores 1,8 mm; símbolos de 5 mm |
| Linhas | Paredes 0,35 mm; símbolos e eletrodutos 0,25 mm; finas 0,18 mm; moldura 0,5 mm |

- As **revisões são de cada prancha**. «Acrescentar a todas» repete a mesma descrição em todas.
- Ao digitar **largura ou altura** de uma folha personalizada, a orientação acompanha as duas medidas.

## Limites conhecidos

- Esta etapa tem **só janelas de planta**. Quadro de cargas, unifilar, legenda, notas, materiais, cabos, textos livres e o conjunto automático são a etapa 2 (0.2.0a12). Importar carimbo (DXF e DWG), modelos, isométrica e DXF são a etapa 3 (0.2.0a13).
- **Rótulos podem se sobrepor** na planta (condutores, nomes de ambientes e arcos de portas), como já acontece na tela. Confira o PDF antes de entregar.
- Em projeto grande (cerca de 150 pontos), cada ajuste de janela leva **cerca de 1 segundo**. Selecionar é imediato.
- No painel, **Tab ou Enter** não passa para o campo seguinte: clique nele.
- Um logotipo PNG **estragado** pode ser aceito e depois impedir o PDF. O programa avisa que uma imagem não pôde ser lida; retire o logotipo em «Editar carimbo».
- A linha de mensagens pode continuar mostrando um erro antigo depois de uma mudança que deu certo.
- Em A5 o carimbo é reduzido por inteiro, e algumas letras ficam muito pequenas.
- Com margem inferior 0, o aviso de prévia cobre um pedaço da moldura. Com margem direita ou inferior 0, o carimbo encosta na borda e a impressora pode não alcançar.
- O PDF arredonda a medida da página em até cerca de 0,2 mm. A escala do desenho não muda.
- Não há impressão direta: abra o PDF no seu leitor.
- Toda folha leva «PRÉVIA — parte elétrica incompleta. Não usar para obra.», sem opção de desligar.
