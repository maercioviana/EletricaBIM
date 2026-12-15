# EletricaBIM 0.2.0a7 (prévia): o que conferir

Etapa 1 do catálogo de peças (proposta `2026-11-27-catalogo-pecas-projeto.md`): cadastro de peças, composição de cada ponto, lista de materiais e Excel. **A parte elétrica continua incompleta. Não use para obra.** A lista é uma prévia de quantidades: não é orçamento.

## No projeto de teste de três ambientes (aberto, sem alterar o arquivo)

| Item | Quantidade |
|---|---|
| Caixas 4x2 / 4x4 / octogonais | 13 / 1 / 5 (o projeto salvo tem o lançamento antigo: 3 luzes e 2 caixas extras) |
| Módulos de tomada / de interruptor | 14 / 3 |
| Disjuntores | 1P 10 A ×2, 1P 16 A ×1, 2P 10 A ×1, geral 2P 25 A ×1 |
| DR 2P 25 A, 30 mA | 2 |
| Quadro | aviso: **14 posições num quadro de 12** |
| Ramal de entrada e aterramento | «não calculado», sem quantidade |

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Abrir uma **cópia** do projeto de teste; aba Materiais › Lista de materiais | As quantidades acima; avisos no alto; rodapé com soma **parcial** |
| 2 | Clicar numa linha de origem «pontos» | Os pontos dela ficam selecionados na planta |
| 3 | Cadastro de peças: digitar código e preço numa caixa e num disjuntor («do projeto, sem cadastro») | A lista mostra preço e total; fechar e reabrir o programa mantém |
| 4 | Digitar o preço `1.500` | Recusado como ambíguo; escreva `1500` ou `1,50` |
| 5 | Exportar Excel do cadastro, preencher preços e importar | O programa diz quantas peças mudam e quantas são novas, e pede confirmação |
| 6 | Composições por ponto: mudar a composição da tomada, salvar e depois restaurar | A lista acompanha |
| 7 | Regras do projeto: ligar luva, curva ou abraçadeira; depois Desfazer | A lista muda e volta |
| 8 | Exportar a lista em XLSX e CSV e abrir no Excel | Mesmas linhas; aba «Premissas e avisos» |
| 9 | Ver se as peças e composições de fábrica combinam com o que você compra | São genéricas, sem marca, código ou preço; ajuste o que for diferente |

## Limites conhecidos

- Condutores, eletroduto e disjuntor do ramal de entrada e os cabos de aterramento **não** são calculados.
- Alimentadores, entrada e dados desenhados entram como eletroduto com «diâmetro não calculado».
- Dados, solar e SPDA: só os equipamentos.
- Circuito sem nenhum ponto fica sem disjuntor na lista (há aviso). Se for reserva, acrescente à compra.
- Circuito com caminho incompleto mostra o trecho desenhado no total e a estimativa do circuito inteiro fora dele. Não some as duas.
- Os pontos novos (conjuntos de interruptores, sensor, chuveiro, ventilador, spot, emergência e outros) ficam para a 0.2.0a8.
- Escolha nova que você criar numa opção que a composição condiciona a um só valor (como a caixa de inspeção da haste) não gera aviso de peça faltando.
- Composição sua com quantidade fracionada mostra número fracionado de peças.
- Não abra o programa duas vezes para editar o cadastro: uma janela grava por cima da outra.
- «Nova peça» com identificador repetido ou sem descrição fecha a janela e perde o que foi digitado.
- Se uma versão futura retirar uma peça de fábrica que você alterou, o seu arquivo de peças seria recusado inteiro. Nesta versão nenhuma foi retirada.
