# Simbologia ABNT no EletricaBIM

Base: **ABNT NBR 5444:1989**, símbolos gráficos para instalações elétricas prediais.

- A norma está **cancelada desde 10/11/2014**. O motivo publicado aponta os bancos de dados IEC 60417 e IEC 60617. Não achei norma brasileira que a substitua; ela continua sendo a referência usual em projeto predial.
- A conferência foi feita contra as tabelas reproduzidas no [material de aula da UFV](https://gesep.ufv.br/wp-content/uploads/2021/07/Aula-2-normas-e-simbologia.pdf) (que cita Cavalin e Cervelin), em 14/12/2026. **O texto original da norma não foi consultado.**

## Condutores no eletroduto

| Condutor | Traço sobre a linha |
|---|---|
| Fase | cruza a linha |
| Neutro | cruza a linha, com um gancho na ponta |
| Retorno, e paralelo entre interruptores | só de um lado |
| Proteção (PE) | só de um lado, com uma barra na ponta |

Em cima vai o número do circuito e embaixo a seção em mm². Condutor de 1,5 mm² não leva indicação, como na norma. A norma deixa sem indicação o eletroduto de 15 mm; o menor que o programa usa é 20 mm, então é o de 20 mm que fica sem indicação, e a legenda da prancha diz isso. No detalhe «alto» todos são escritos. Linha cheia é teto ou parede; tracejada seria piso, que o programa ainda não lança.

## Pontos

| Ponto | Símbolo |
|---|---|
| Tomada baixa, média, alta | triângulo vazio, meio cheio, cheio (pela altura: 0,30, 1,30 e 2,00 m, a mais próxima) |
| Tomada fase/fase | dois traços cruzando o triângulo |
| Tomada de piso | triângulo dentro de um retângulo |
| Interruptor de 1, 2, 3 seções | círculo vazio, dividido em 2, dividido em 3 |
| Paralelo, intermediário | círculo cheio, meio cheio |
| Pulsador, minuteria, presença, fotocélula, campainha | círculo com ponto, círculo com M, retângulo IAP, relé fotoelétrico, círculo com campânula |
| Ponto de luz no teto, embutido, na parede | círculo, círculo duplo, círculo com haste |
| Tubular, refletor, emergência | retângulo com círculo, círculo cheio com vazado, círculo meio cheio |
| Quadro, medidor, caixa de telefone, caixa de passagem | retângulo cheio, retângulo «MED», retângulo hachurado, círculo com P |
| Bomba e portão | motor |

Ao lado do símbolo: letra do comando, número do circuito entre traços e potência (a tomada de 100 VA não leva). A letra sai da ordem dos comandos e muda se um comando anterior for desfeito.

## O que não está nas tabelas conferidas

USB, tampa externa, dimmer, plafon, lustre, pendente, trilho, fita LED, balizador, ventilador e seu controle, interruptor inteligente, ponto de força (exceto motor), dados, Wi-Fi, câmera, rack, energia solar, aterramento, DPS e padrão de entrada. Onde coube, o símbolo é o da norma com um acréscimo. **Explique esses na legenda do projeto.** Os eletrodutos de dados saem em linha cheia, sem o traço e ponto que a norma usa para telefone.
