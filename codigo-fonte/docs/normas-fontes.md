# Fontes normativas: o que foi localizado e o que falta

Atualizado em 26/11/2026. **Três documentos oficiais foram baixados, com a sua autorização, e lidos em parte (veja abaixo). Nenhum valor foi colocado no programa ainda.** A NBR 5410 não foi consultada.

**13/12/2026:** o método Seção A da Light (Tabelas 6.3 a 6.9) foi programado em `eletricabim/calculo/demanda_light.py`. As Tabelas 6.3 e 6.9 foram conferidas na imagem da página; as outras, no texto extraído. Falta a conferência do responsável técnico.

## Regras

- Valor só entra no programa a partir de documento oficial vigente, com título, número, revisão, data, endereço e item ou tabela.
- Blog, resumo de busca e memória não são fonte de valor.
- Valor transcrito fica marcado para conferência do responsável técnico.
- Os PDFs não vão no instalador nem no pacote de código-fonte sem conferir o direito de redistribuição.

## NBR 5410 (norma do projeto)

Indicada por você para os fatores de demanda.

- **O texto oficial não foi consultado** (a ABNT o vende). Há uma cópia em site de universidade, que não usei por não ser fonte autorizada.
- **A lembrança de que a NBR 5410 não tem tabela geral de fatores de demanda não foi confirmada no texto.** Fontes secundárias vão no mesmo sentido ([A3A Engenharia](https://a3aengenharia.com.br/conteudo/artigos-tecnicos/fator-demanda-simultaneidade/)). Há também uma [página](https://eletricapredial.com/blog/levantamento-de-cargas-eletrico) que apresenta uma "tabela da NBR 5410", e materiais antigos, sobre a edição de 1997, com valores. Nada disso serve como fonte.
- **Consequência:** a NBR 5410 fica registrada como norma do projeto. Nenhum fator é marcado "conforme NBR 5410".
- **Preciso de você:** qual edição você tem (2004, versão corrigida de 2008, ou outra) e, se ela trouxer algo sobre demanda no item 4.2.1 ou em tabela, o trecho.
- Há uma revisão da norma em andamento (ver a matriz). Confirme a vigência.

## Concessionárias

Você indicou Enel e Light. As duas têm tabelas separadas, escolhidas por projeto. **Área da Enel definida por você: "Enel Rio"** (Enel Distribuição Rio). Documentos de São Paulo e do Ceará não serão usados.

Os documentos abaixo foram **localizados** por busca restrita aos sites oficiais. De cada um consultei só o cabeçalho HTTP (existência, tamanho e data do arquivo no servidor). As páginas de índice não serviram: a da Light respondeu "404", e as da Enel redirecionaram para a página inicial. **Por isso não está confirmado que sejam as versões vigentes.**

| # | Distribuidora | Documento | Versão e data indicadas | Tamanho | Data do arquivo no servidor |
|---|---|---|---|---|---|
| 1 | Light | [RECON-BT 2026](https://www.light.com.br/Documentos%20Compartilhados/Normas-Tecnicas/RECON-BT%202026.pdf) | Edição 2026 (segundo a busca, substitui as anteriores) | 19,3 MB | 30/01/2026 |
| 2 | Enel (Rio e, segundo a busca, também São Paulo) | [Especificação 1569, ligação individual (GRI-EDBR-CNC-GRI-0017)](https://www.eneldistribuicao.com.br/rj/documentos/CNC-OMBR-MAT-24-1569-EDBR%20(GRI-EDBR-CNC-GRI-0017)%20%E2%80%93%20Conex%C3%A3o%20Individual%20BT.pdf) | Versão 02, 06/03/2025 (segundo a busca) | 8,9 MB | 12/03/2025 |
| 3 | Enel Rio | [Instrução de Trabalho 263, cálculo de demanda](https://www.eneldistribuicao.com.br/rj/documentos/WKI-OMBR-MAT-18-0263-INBR_R01.pdf) | R01; a busca indica emissão em 02/03/2018 e uso exclusivo do Rio | 1,4 MB | 17/04/2024 |

Também localizados, e que não proponho baixar agora: a [versão 01 de 2024 da especificação 1569](https://www.eneldistribuicao.com.br/rj/documentos/CNC-OMBR-MAT-24-1569-EDBR.pdf) (6,0 MB) e a [especificação 0165 do Rio](https://www.eneldistribuicao.com.br/rj/documentos/CNC-OMBR-MAT-18-0165-EDRJ%20-%20Fornecimento%20de%20Energia%20El%C3%A9trica%20em%20Tens%C3%A3o%20Secund%C3%A1ria.pdf) (3,4 MB), que parecem anteriores à de número 2.

**Não localizado:** um arquivo com a **IT-R 001**, citada por documentos da Enel Rio como referência do cálculo de demanda. Os títulos citados variam entre os documentos. Segundo uma segunda busca restrita aos sites da Enel, a Instrução de Trabalho 263 (documento 3) traz critérios de cálculo de demanda e cita a IT-R 001 para edificações de uso coletivo. **Isso precisa ser confirmado no texto.** A busca também não confirmou que a versão de 2018 continua vigente. Há ainda uma [versão 01 da instrução 263](https://www.eneldistribuicao.com.br/rj/documentos/WKI-OMBR-MAT-18-0263-INBR.pdf), sem o sufixo R01.

## Documentos baixados e lidos (26/11/2026)

Autorização: "Sim, autorizo", para os três arquivos. Estão em `Documents\EletricaBIM\normas`, com os SHA-256 em `SHA256.txt`. Os três vieram dos domínios oficiais, com o tamanho informado antes. **Não vão no instalador nem no pacote de código-fonte.** Foram lidos só os trechos citados; o restante não foi revisado.

### 1. Light, RECON-BT edição 2026

- Rio de Janeiro, janeiro de 2026. A apresentação (p. 3) diz que cancela e substitui as edições anteriores. A mesma página traz o controle de revisão de janeiro de 2026. **Não confirmei no site se há revisão posterior.**
- Demanda no **Fascículo 06**, p. 86 a 100. O item 3 (p. 86) torna **obrigatória** a avaliação a partir da carga instalada, para definir a categoria de atendimento e dimensionar **a instalação de entrada**.
- **Método Seção A** (item 3.1, p. 86 a 93), para entradas individuais, entre outros casos: D = D1 + D2 + D3 + D4 + D5 + D6.

| Parcela | Cargas | Tabela (página) |
|---|---|---|
| D1 | Iluminação e tomadas de uso geral, com carga mínima por m² | 6.3 (p. 88) |
| D2 | Aquecimento | 6.4 (p. 89) |
| D3 | Ar-condicionado de janela, split e similares | 6.5 residencial e 6.6 não residencial (p. 90) |
| D4 | Ar-condicionado central e similares | 6.7 (p. 90) |
| D5 | Motores e solda com motor-gerador | 6.8 (p. 91) |
| D6 | Solda a transformador e equipamentos médicos | 6.9 (p. 92) |

- **Método Seção B** (p. 94 a 100): entradas coletivas residenciais, por área dos apartamentos (tabelas 6.11 a 6.13).
- Conferi na imagem da página a Tabela 6.3. Para unidades residenciais, as faixas vão de 80% (até 1 kVA) a 24% (acima de 10 kVA), e a carga mínima é 0,030 kVA/m².
- **As faixas são progressivas**, como mostra o exemplo oficial, caso 01 (p. 101), também conferido na imagem: C1 = 2,50 kVA dá D1 = 1,00×0,80 + 1,00×0,75 + 0,50×0,65 = 1,88 kVA, e o total é 12,22 kVA. Esse caso será o gabarito do teste.
- **Ponto a confirmar:** a nota da Tabela 6.4 manda separar o fator por tipo de aparelho em trechos coletivos. No exemplo individual, chuveiro e torneira também aparecem separados. Vou seguir o exemplo.

### 2. Enel, especificação 1569 (GRI-EDBR-CNC-GRI-0017), versão 02 de 06/03/2025

- Aplica-se às operações do Ceará, do Rio e de São Paulo. Traz o aviso "documento inválido se impresso ou gravado". **A cópia salva não é controlada, e a vigência precisa ser conferida no site da Enel.**
- **A tabela de revisões (p. 6) diz que a emissão de 29/01/2024 cancela e substitui, entre outros, a WKI-OMBR-MAT-18-0263-INBR (o documento 3) e a especificação 0165.**
- **P. 36:** "A determinação da demanda é de responsabilidade do Responsável Técnico pelo projeto, podendo ser utilizada metodologias recomendadas pelas distribuidoras em documentos específicos."
- **Não encontrei nela nenhuma tabela de fatores de demanda.** Procurei pela palavra "demanda" no texto extraído; não li as 207 páginas.
- P. 20 e seguintes: limite de 75 kW de carga instalada para tensão secundária e tipos de fornecimento. Serve ao ramal e ao padrão de entrada; ainda não transcrevi.

### 3. Enel Rio, instrução de trabalho 263, versão 01 de 02/03/2018

- **Consta como cancelada e substituída no documento 2.** O arquivo baixado tem o sufixo "R01", mas por dentro é a versão 01, com o mesmo código.
- Contém um método residencial por **módulos de demanda por cômodo**, com fator de diversidade e fator de localização por bairro (p. 6 e 7), e a regra DC = a + maior(b, c, d) + 70% das demais (p. 8). O texto diz que os módulos servem para definir o tipo de medição.
- **Não vou usá-la como norma vigente.** Posso oferecê-la como "metodologia de 2018, substituída", se você quiser, sempre com essa marca.

## O que isso significa para o programa

- **Light:** há um método completo e obrigatório para a **instalação de entrada**, com faixas e grupos de carga. Um fator por tipo não o representa. Será programado à parte, no cálculo da entrada, com D1 a D6 (a atualização A8 entra com a parte elétrica).
- **Quadros internos:** os trechos que li da Light tratam da entrada e das entradas coletivas. Para os quadros e alimentadores internos, os fatores continuam editáveis, com a situação "não verificável".
- **Enel Rio:** não há método obrigatório nos documentos lidos. Os fatores são escolha do responsável técnico. O programa dirá isso, sem atribuir valores à Enel.

## Pendências suas

1. A edição da NBR 5410 que você usa.
2. **Enel:** confirmar, com a Enel ou no site dela, se há um documento de demanda específico vigente para o Rio. Os que li não trazem um.
3. Se quiser a IT-R 001 ou outro arquivo, há nova autorização de download.
