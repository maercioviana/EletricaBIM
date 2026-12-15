# EletricaBIM 0.2.0a5 (prévia): o que conferir

Correções das falhas achadas no projeto de teste de três ambientes (`projetos-teste\casa-3-ambientes`). **A parte elétrica continua incompleta. Não use para obra.**

| # | Faça | Espere |
|---|---|---|
| 1 | Num projeto com um ambiente de uso «cozinha/serviço», usar Auto-circuitar em pontos sem circuito | As tomadas da cozinha não dividem circuito com as de outros ambientes |
| 2 | Abrir a Relação de cabos | O texto fala em curva mais descidas |
| 3 | Salvar como, Abrir e Exportar CSV num projeto ainda sem arquivo | A janela abre em Documentos; depois de salvo, na pasta do projeto |
| 4 | Lançar um ponto de luz de teto ou painel novo | Nasce com 100 VA («Carga de projeto») |
| 5 | Medidor e quadro de costas na mesma parede (até 0,5 m ao longo dela); eletroduto manual entre eles | O trecho atravessa a parede, sem subir à laje |

## O que não muda em projetos já salvos

- Circuitos já criados ficam como estão. Para reagrupar, remova-os e use Auto-circuitar.
- Luzes já lançadas mantêm a carga salva.
- Um trecho medidor–quadro já lançado pela laje continua assim: apague e trace de novo.
- Se você usa um catálogo próprio editado, ele continua valendo no lugar dos novos 100 VA.

## Não corrigido

- **Caixas de teto lotadas** (12 e 11 eletrodutos no projeto de teste): depende de uma decisão sua.
- Os 100 VA por ponto são um valor inicial. O mínimo por ambiente, que depende da área, não é calculado pelo programa; confira com a norma.
- A regra de separar a cozinha vale para o ambiente marcado como «cozinha/serviço».
- Entrada, ramal e aterramento continuam sem dimensionamento, e os cabos da entrada não entram na relação.
- O trecho entre o poste e o medidor continua calculado pela cota da laje.
