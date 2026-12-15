# EletricaBIM 0.2.0a3 (prévia): o que conferir

Correções sobre a 0.2.0a2. **A parte elétrica continua incompleta. Não use para obra nem para aprovar projeto.**

## Antes: projetos feitos na 0.2.0a2

- Se você **moveu** pontos ou paredes, mudou alturas ou a cota do piso com eletrodutos já lançados, pode haver descidas fora do lugar. **A correção não conserta o que já está salvo:** ajuste ou relance esses trechos e refaça a relação de cabos.
- Se **excluiu um pavimento** que tinha eletrodutos, sobraram trechos sem caixa, que impedem o cálculo. Essa correção também não limpa um projeto já salvo assim. Use o `.bak` anterior à exclusão.

Trabalhe em cópias.

## O que conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Luz com um interruptor, tudo ligado. Depois, um eletroduto direto do quadro ao interruptor | PE em todos os trechos; nenhum aviso "trecho sem PE" |
| 2 | Mover uma tomada ligada; mover juntas a tomada e a luz; arrastar a ponta da parede | A descida vai junto, sem trecho inclinado |
| 3 | Duas tomadas na mesma parede: igualar as alturas e separá-las de novo | Só trechos horizontais e verticais |
| 4 | Mudar a cota do piso | O comprimento dos cabos não muda |
| 5 | Excluir um pavimento com eletrodutos e abrir Avisos e Relação de cabos | Sem erro |
| 6 | Janela estreita, aba Eletrodutos: girar a roda do mouse sobre a faixa | A faixa rola; o painel Propriedades não corta campos |

## Limites conhecidos

- **Pé-direito:** mudá-lo não move as luzes nem os eletrodutos. Confira os trechos.
- A faixa de botões fica entre os painéis e pode precisar de rolagem.
- Mudar a altura de um ponto de teto leva junto o trecho horizontal que chega nele, mesmo com vértice posto à mão.
- Diferença de altura menor que 5 cm num trecho direto fica levemente inclinada.
- Uma descida deslocada à mão deixa de acompanhar o ponto. Travar a camada Eletrodutos não impede o acompanhamento.
- Ponto levado para outra parede não tem o percurso refeito.
- Alterar a altura do quadro pode inclinar um trecho com vértice manual na cota do topo dele.
- Em circuito 3F com luz comandada, só o PE vai à caixa do interruptor; os retornos não são lançados.
- Continuam valendo as tabelas "de referência" e o aviso de capacidade de interrupção não verificada.
