# EletricaBIM: referências de código aberto

Data: 27/11/2026. **Situação: aprovado em 27/11/2026** ("Aprovo"). Está no documento de projeto como atualização A18. A aprovação inclui o teste da biblioteca externa; não autoriza downloads.

## 1. Intenção

Pedido: "gostei do layout, mas agora, como não podemos seguir com a autodesk, devemos extrair os exemplos das melhores ferramentas de código aberto" e dos plugins delas, para arquitetura e elétrica. Caminho escolhido: **"A: manter e adaptar"**.

O EletricaBIM, o layout e o código atual ficam. As ferramentas abertas passam a ser a referência de **como os recursos novos devem funcionar**, no lugar dos produtos da Autodesk.

**Não são objetivos:** trocar de base ou de linguagem; copiar a tela, os ícones ou o nome de outro programa; prometer paridade com qualquer um deles.

**Seria fracasso:** trazer código ou desenho sem crédito ou com licença incompatível; apresentar como conferido um cálculo só porque outro programa o faz; mudar a ordem das versões sem a sua decisão.

## 2. Caminhos considerados

| Caminho | Ganha | Perde |
|---|---|---|
| **A. Manter e adaptar (escolhido)** | Preserva layout, código e critérios de cálculo já decididos | A arquitetura demora mais |
| B. ConstructCraft como base | A arquitetura que ele anuncia | Muda a tela; elétrica reescrita em Rust ou Lua |
| C. Só elétrica, arquitetura de fora | Menos trabalho em arquitetura | Depende de importar IFC, que não existe aqui |

## 3. Regras de aproveitamento

1. **Comportamento** (o que um comando faz) é reescrito em Python, com testes antes do código.
2. **Código ou dado adaptado** só entra depois de conferida a licença daquele arquivo. Registro em `docs\creditos.md`: projeto, arquivo, versão ou commit, autor, licença e o que mudou. O crédito vai também junto com o programa instalado.
3. Nosso programa é GPL-3.0-or-later. GPL-3.0+, GPL-2.0+, LGPL-3.0+, Apache-2.0 e MIT costumam ser compatíveis, e CC BY 4.0 também, com crédito. Isto não é parecer jurídico, e há exceções dentro dos próprios repositórios (por exemplo, partes só GPL-3.0 ou com fontes de outra licença).
4. **Tabelas e critérios de cálculo** de outro programa não viram referência normativa. As regras das seções 6 e 7 do documento de projeto não mudam.
5. **Baixar** código-fonte, instalador, plugin ou biblioteca pede a sua autorização, com arquivo, tamanho e origem. Ler páginas na web não baixa nada para o projeto.

## 4. O que vem de onde, por versão

A coluna "Base" diz o que foi lido. Nenhum programa foi instalado ou testado, e o comportamento abaixo é o **descrito** por eles.

### 0.2.0, elétrica: sem escopo novo

| Referência | Uso | Base |
|---|---|---|
| ConstructCraft: eletrodutos e circuitos | Comparar a forma de usar. Os nossos eletrodutos continuam de caixa a caixa. O comando dele que liga um ponto ao eletroduto mais próximo **não** entra, a menos que passe por uma caixa | Documentação de comandos |
| ConstructCraft: alturas padrão | Nenhuma mudança. O quadro continua a 1,50 m ao centro (o dele é 1,30 m) | Documentação de comandos |
| FreeCAD Cables: o cabo acompanha o ponto movido | Criar teste que confirme o mesmo nos nossos eletrodutos | README de uma cópia do projeto, em fase alfa |

A fiação por trecho, o PE em toda a extensão, o DR e a demanda **continuam com os nossos critérios**. A documentação de comandos do ConstructCraft não mostra esses recursos.

### 0.3.0, vistas e cortes (A12 e A13)

| Referência | Comportamento a adotar | Base |
|---|---|---|
| ConstructCraft | Corte criado por uma linha na planta, com profundidade e recorte ajustáveis, guardado como vista | Documentação de comandos |
| BimCraft | Caixa de corte com as faces cortadas preenchidas | Página do produto |

### 0.4.0, pranchas e exportação

| Referência | Comportamento a adotar | Base |
|---|---|---|
| ConstructCraft | Vista de quadro que reúne unifilar e quadro de cargas e pode ir para a prancha | Documentação de comandos |
| ConstructCraft | Lista de conferência das classes IFC: `IfcCableCarrierSegment`, `IfcOutlet`, `IfcSwitchingDevice`, `IfcElectricDistributionBoard`, `IfcDistributionCircuit`. Conferir cada uma no padrão IFC4 antes de usar | README |

### 0.5.0, arquitetura e biblioteca (A16 e A17)

| Referência | Comportamento a adotar | Base |
|---|---|---|
| ConstructCraft | Unir dois cantos; aparar e estender até uma referência; dividir; parede paralela; alinhar; mover ponta; espelhar com ou sem cópia; ligar e desligar a junção de uma ponta | Documentação de comandos |

O canto arredondado dele não entra, porque paredes curvas já estavam fora da A16.

**Biblioteca (proposta minha, que muda uma regra atual):** a A17 diz "só modelos próprios". Proponho aceitar também componentes do [constructcraft-components](https://github.com/francisreboucas/constructcraft-components) (CC BY 4.0, nomes em português), com crédito. Ficam de fora os modelos de pessoas feitos por terceiros. Antes de decidir quantos usar, faço um teste descartável com poucas peças para saber se o formato `.ccomp` pode ser convertido. Ainda não sei se pode. Se não puder, a A17 continua só com modelos próprios.

### Depois da versão 1

| Referência | Ideia |
|---|---|
| QElectroTech (GPL-2.0+) | Módulo de comandos: esquemas, numeração automática, referências cruzadas e bornes |
| ConstructCraft | Aviso de enlace de dados acima de 90 m; verificação de SPDA pela esfera rolante. Os dois exigem conferir a norma |

## 5. O que ainda falta pesquisar

Feito antes de planejar a versão que usar cada item:

| Item | Situação | Antes da |
|---|---|---|
| Bonsai (Blender) | Só achei discussões sobre instalações genéricas | 0.4.0 (IFC) |
| BIM do FreeCAD | A página bloqueou o acesso | 0.3.0 |
| Archipack e Building Tools | Só resultados de busca | 0.5.0 |
| Elétrica BR para FreeCAD | Apareceu na busca; a página deu erro 404 | Sem versão marcada |
| CADCraft | Há dois projetos com esse nome; um artigo relata denúncia de repositório falso com malware | 0.5.0, se for usado |
| SolidCraft | Modelagem mecânica; sem uso previsto | — |

Não achei plugin do Blender para eletrodutos nas buscas feitas.

## 6. A meu critério

A ordem dos itens dentro de cada versão, o formato de `docs\creditos.md`, nomes, atalhos e ícones (próprios).

## Fontes

- https://github.com/francisreboucas/constructcraft
- https://raw.githubusercontent.com/francisreboucas/constructcraft/main/docs/commands.md
- https://github.com/francisreboucas/constructcraft-components
- https://getcadcraft.com/apps/bimcraft
- https://github.com/luzpaz/FreeCAD-Cables
- https://qelectrotech.org/
- https://engineeringsoftwaretrials.com/ai-built-cad-software-cadcraft-solidcraft/ (em parte por resumo automático)
- https://github.com/IfcOpenShell/IfcOpenShell/issues/8085 (só o resultado de busca)
