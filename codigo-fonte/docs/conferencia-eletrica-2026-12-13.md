# Parte elétrica, 13/12/2026: o que mudou e o que conferir

Código em `codigo-fonte`, ainda sem instalador novo. **A parte elétrica continua incompleta: não usar para obra.**

## Criação automática de circuitos

- Ponto de 220 V em sistema 127/220 (tomada geral ou luz) vai para circuito entre fases (F-F).
- Ponto que pede duas fases, num quadro de uma fase, fica sem circuito e gera o erro «ponto-sem-fase». Os outros circuitos são criados.
- Ponto com mais de 10 A tem circuito próprio. Se for posto à mão num circuito com outros, sai o aviso «carga-sem-circuito-proprio». O limite vem do item 9.5.3.1 da NBR 5410, **não conferido no texto da norma**.
- Circuitos que já existiam não são refeitos.

## Demanda da entrada pela Light

- Aba **Circuitos**, botão **Demanda e documentos…** Método da Seção A do RECON-BT 2026 (Fascículo 06, p. 86 a 93), para entrada individual.
- Conferido em teste com os exemplos oficiais: 12,22; 32,51; 14,94; 105,85; 11,32 e 11,86 kVA, e os dois de motores (p. 91).
- Escolha a classe de cada circuito de carga específica. Sem classe, ela entra a 100 % e o programa avisa. Cada ponto conta como um aparelho.
- Fogão, forno e cooktop: o texto da Light não diz a classe. Estão sem sugestão; confirme.
- **Não faz:** entrada coletiva (Seção B), categoria de atendimento, ramal e disjuntor da entrada. Não muda os fatores dos quadros internos.

## Quadro de cargas e unifilar

- No mesmo botão, com prévia. O PDF leva os dois (folhas A3); Excel e CSV levam o quadro de cargas.
- Circuito e quadro inválidos saem marcados. O aviso de capacidade de interrupção está em toda folha do unifilar.
- **Não faz:** entrar nas pranchas com o carimbo do projeto; DPS, que o programa não dimensiona.

## Conferir

| # | Faça | Espere |
|---|---|---|
| 1 | Tomada de 220 V e tomada de 127 V, «Auto-circuitar» | Dois circuitos: F-F e F-N |
| 2 | Quadro monofásico, luz e chuveiro de 220 V, «Auto-circuitar» | Circuito da luz criado; erro explica o chuveiro |
| 3 | Exemplo da p. 101 do RECON-BT em circuitos | 12,22 kVA |
| 4 | Quadro de cargas do seu projeto | Soma das fases igual à carga total |
| 5 | Valor de 35 mm², B1, PVC, 3 condutores, na sua NBR 5410 | O programa usa 111 A; **não foi alterado** |
