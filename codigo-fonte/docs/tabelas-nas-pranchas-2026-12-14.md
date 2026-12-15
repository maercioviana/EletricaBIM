# Tabelas nas pranchas (0.2.0a20)

Aba **Tabelas** da faixa, ou «Inserir tabelas» na aba Pranchas, no botão direito da folha e nas propriedades dela.
Marque as tabelas, escolha a prancha (ou «Prancha nova») e clique em «Inserir em prancha».

| Tabela | O que traz |
|---|---|
| Quadro de cargas (uma por quadro) | circuitos, cargas por fase, Ib, proteção, condutores, queda, DR, total, resumo e notas |
| Dimensionamento dos circuitos | Ib, In, Iz, seções, comprimento, queda de tensão, DR e situação |
| Proteção e alimentadores | correntes por fase, geral, IDR, alimentador, queda total e posições |
| Demanda da entrada | parcelas D1 a D6 da Light, quando preenchida |
| Eletrodutos e ocupação | trecho, circuitos, condutores, comprimento, diâmetro e ocupação |
| Resumo de cabos, Cabos por circuito | metros por função, seção e cor, com a sobra de compra |
| Parâmetros de cálculo, Avisos do cálculo | o que foi adotado e o que o cálculo apontou |
| Lista de materiais, Orçamento de materiais | peças por grupo; no orçamento, preço, subtotal e total |
| Simbologia | cada símbolo usado, com descrição, alturas e quantidade; eletrodutos, condutores e anotações |

## Como funciona
- O projeto guarda só qual tabela vai em cada janela. O conteúdo é recalculado sempre: a prancha acompanha o projeto.
- O programa procura um lugar livre. O que não cabe vai para outra prancha, e a tabela maior que a folha é dividida.
- Se o projeto crescer e uma tabela ficar cortada, há aviso na prancha e antes do PDF, e o botão «Continuar em outra janela».
- Mudar a largura quebra o texto das células; a letra vai de 2,5 a 1,8 mm.
- O arquivo passou para o formato 12: versões anteriores recusam abrir um projeto salvo nesta.

## Limites
- Os preços do orçamento vêm do cadastro de peças deste computador; em outro, valem os preços de lá. Sem mão de obra, impostos e BDI.
- «*» na simbologia: símbolo que não está nas tabelas da NBR 5444 conferidas (ver `simbologia-abnt.md`).
- A simbologia cobre a parte elétrica; paredes, portas e estrutura ficam de fora.
- O diagrama unifilar é desenho, não tabela: continua em PDF próprio.
