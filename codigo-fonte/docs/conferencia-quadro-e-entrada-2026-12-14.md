# Quadro de cargas e padrão de entrada: conferência de 14/12/2026 (0.2.0a19)

## Contas refeitas à mão
Quadro bifásico em 127/220 V com 600, 1.500, 1.900 e 5.500 VA (`tests/test_entrada.py`): carga total e por fase,
corrente de cada circuito, corrente de demanda por fase (44,7 A e 36,8 A), disjuntor geral (50 A), desequilíbrio e
posições. Todas conferem com o programa.

## Falhas encontradas e corrigidas
| Falha | Agora |
|---|---|
| Fases ou nome do quadro trocados na planta não chegavam ao cálculo | Planta e cálculo mudam juntos, nos dois sentidos. Arquivo antigo com diferença gera aviso |
| O total de pontos não contava os quadros alimentados, e a carga contava | Os dois contam |
| Falta de posições só aparecia na lista de materiais | Aparece nos avisos e no quadro de cargas, com a reserva da NBR 5410, 6.5.4.7 |
| Fases, tensão, disjuntor, condutor, terra e demanda do padrão não eram comparados com nada | São conferidos com o quadro; o que impede a ligação invalida o quadro |
| O alimentador era dimensionado pelo disjuntor do quadro, e não pelo do padrão, que é quem protege o cabo | Usa o disjuntor do padrão |
| O eletroduto desenhado entre padrão e quadro era ignorado | Dá o comprimento, recebe condutores, diâmetro e entra na lista de materiais. O comprimento digitado continua mandando |
| «Verificar caminho» não olhava padrão, medição e quadros | Confere e sugere a ligação |
| Projeto sem entrada, ou com ela solta, não gerava aviso | Gera |
| O catálogo citava «Dimensionar ramal», que não existe | Texto corrigido |

## Limites
- O ramal da concessionária não é dimensionado: os valores são os digitados no padrão. O programa só aponta incoerências.
- A reserva de posições foi lida em fonte secundária; a tabela de cabos é de referência. Conferir na norma.
- Quadro monofásico alimentado por outro conta sempre na fase A.
- Arandela e luz de emergência têm potência em W e somam como VA.
- O alimentador desenhado passa pela laje ou pela parede; trecho enterrado: digite o comprimento em «Quadro».
- Com vários quadros ligados à mesma entrada, o disjuntor dela é conferido com a soma das correntes.
- Curto-circuito e capacidade de interrupção não são calculados.
