# Matriz de recursos: projeto elétrico (26/11/2026)

Nome provisório do software proposto: **EletricaBIM**.

**Situação em 26/11/2026: instalada a prévia 0.2.0a1 (fase 1 completa, mais cálculo e aba Circuitos; ver a seção 4c e `conferencia-0.2.0a1.md`).** Estão nela, da primeira versão: catálogo de pontos (29 elementos, editável em arquivo), fundo em DXF e imagem com calibração, paredes, portas, janelas, ambientes, pavimentos, camadas, snaps, edição básica, altura de instalação, desfazer e refazer, salvamento com `.bak`, recuperação, modelos de projeto, a organização de interface da seção 5 (menos o gerenciador de dados) e o instalador. **Tudo o que é cálculo, eletrodutos, fiação, vista 3D, pranchas e exportação ainda falta** (fases 2 e 3). As colunas "Proposta" abaixo dizem o que entra na versão 1 completa, não o que já existe. O que está em teste com você: `conferencia-fase-1.md`.

## Antes de ler

- **Não haverá paridade com os produtos da Autodesk.** Revit, Plant 3D, AutoCAD Architecture e AutoCAD Electrical somam muitos anos de desenvolvimento. O que dá para fazer é um programa de projeto elétrico predial de baixa tensão, com a organização de tela que esses produtos usam.
- **A pesquisa não é exaustiva.** Não dá para afirmar que o programa usará "todos os recursos possíveis". Ela se apoia em buscas na web, em boa parte em páginas de fabricantes. Nenhum concorrente foi instalado ou testado.
- **Células vazias não significam que o produto não tem o recurso.** Significam que a pesquisa não encontrou fonte. Os números entre colchetes apontam para a lista de fontes.
- **Plant 3D e AutoCAD Architecture não são softwares de elétrica.** Plant 3D é de tubulação e AutoCAD Architecture é de arquitetura. Entram aqui como referência de organização da interface.
- **Ficaram sem confirmação:** DataCAD, MagiCAD e SIMARIS (sem resultado útil), e os símbolos da NBR 5444 e da IEC 60617.

## Legenda

Plugin hoje: **Sim**, **Parcial** ou **Não** (lido no código; nem tudo foi reexecutado agora).
Proposta: **V1** (primeira versão), **Depois** ou **Fora** (não viável ou não recomendado).

## 1. Modelagem e base de arquitetura

| Recurso | Quem tem (fonte encontrada) | Plugin hoje | Proposta |
|---|---|---|---|
| Biblioteca visual de pontos elétricos, dados, solar e SPDA | AutoCAD Electrical: 65 mil símbolos de esquema [3] | Sim (cerca de 35 elementos paramétricos) | V1 |
| Planta de fundo em DXF, com unidade e calibração de escala | DDS-CAD aceita DWG, DXF ou PDF [14] | Sim (DXF e imagem) | V1 |
| DWG nativo | AutoCAD (formato próprio) | Parcial (pelo importador do IngeTrazo) | Depois, com conversor externo |
| PDF como fundo | DDS-CAD [14]; Revit usa PDF na análise preliminar [1] | Não | V1: converter a página em imagem antes. Importação direta: atualização A5 |
| Altura de instalação dos pontos | (sem fonte pesquisada) | Sim | V1, fase 1 |
| Edição: espelhar, copiar entre pavimentos, medir distância e filtrar | (sem fonte pesquisada) | Dependem do IngeTrazo (não verificado) | Depois: atualizações A1 a A4 |
| Edição: alinhar, aparar e estender | (sem fonte pesquisada) | Não faz parte do plugin | Depois |
| Ajuda no programa e manual | (sem fonte pesquisada) | Manual ilustrado | Depois: atualização A6 |
| Importar IFC de arquitetura e ler ambientes | DDS-CAD [14]; QiBuilder importa IFC [11] | Não | Depois |
| Paredes, portas, janelas e ambientes editáveis | AutoCAD Architecture [8] | Não (vêm do modelo do IngeTrazo) | V1, versão simples |
| Pavimentos | Revit | Sim | V1 |
| Planta 2D e vista 3D ligadas | Revit; Lumine mostra eletrodutos em 3D [12] | Sim (do IngeTrazo) | V1 (3D para ver e selecionar, sem modelagem livre) |
| Editor de famílias ou componentes paramétricos | Revit | Não | Fora (V1 terá catálogo editável em arquivo) |
| Arquivos RVT/RFA | Revit (formato fechado) | Não | Fora |

## 2. Cálculo e verificação

| Recurso | Quem tem | Plugin hoje | Proposta |
|---|---|---|---|
| Circuitos, quadros e cargas ligados ao modelo | Revit [4]; AutoCAD MEP [5]; DDS-CAD [14] | Sim | V1 |
| Bitola por ampacidade, temperatura, agrupamento e queda de tensão | PRO-Elétrica [9]; QiBuilder [10]. No Revit 2026 o dimensionamento automático de fios foi removido, segundo o blog da Autodesk [4b] | Sim, com tabelas de referência | V1. As correções da seção 6 já estão no plugin e não podem se repetir |
| Balanceamento de fases | Citado para o Revit 2027 só em blogs, não confirmado [1b] | Sim | V1 |
| DR, DPS e disjuntor geral | QiBuilder (DR e DPS nos diagramas) [10] | Sim, simplificado | V1 |
| Fatores de demanda por tipo de carga e por concessionária | Revit [4]; QiBuilder (critérios da concessionária) [10] | Parcial (um fator único; tabelas editáveis só no ramal) | V1: fator por tipo de carga. Normas de cada concessionária: Depois |
| Hierarquia de quadros e alimentadores | QiBuilder [10] | Não | V1 |
| Distribuição automática de tomadas por ambiente (mínimos da NBR 5410) | QiBuilder [10]; PRO-Elétrica [9] | Não | Depois |
| Eletrodutos automáticos, de caixa a caixa | QiBuilder [10]; PRO-Elétrica [9] | Sim | V1 |
| **Fiação dentro de cada eletroduto** (fase, neutro, retorno, terra e sua notação em planta) | QiBuilder [10]; Lumine [12]; AutoCAD MEP desenha fios [5] | **Não** (só calcula a ocupação) | V1, a maior lacuna frente aos brasileiros |
| Ocupação de eletrodutos | QiBuilder [10]; DDS-CAD [14] | Sim | V1 (calculada com a fiação real) |
| Eletrocalhas e leitos | AutoCAD MEP [5]; DDS-CAD [14] | Não | Depois |
| Teste de continuidade do ponto até o quadro | DDS-CAD (rota mais curta até o quadro) [14] | Sim | V1 |
| Simulação de carga e desarme | Citada para QiBuilder [11b] | Sim, simplificada | V1 |
| Ramal de entrada | QiBuilder [10] | Sim, com tabelas de referência | V1 |
| SPDA e aterramento (pré-dimensionamento) | (sem fonte pesquisada) | Sim, sem gerenciamento de risco | V1 como está. NBR 5419-2: Depois |
| Cálculo luminotécnico pelo método dos lúmens | PRO-Elétrica [9] | Não | Depois |
| Iluminância por ponto, UGR e arquivos IES/LDT | DIALux evo [15] | Não | Fora (usar o DIALux) |
| Curto-circuito, seletividade e arco elétrico | ETAP, SKM e EasyPower [16] | Não | Fora da V1. Exige motor validado. Consequência: **o poder de interrupção dos disjuntores não é verificado**, e a V1 avisa isso nos documentos |
| Solar fotovoltaico (strings e geração) | (sem fonte pesquisada) | Parcial (elementos e soma de kWp) | V1 só os elementos. Dimensionamento: Depois |
| Média tensão e subestações | PRO-Elétrica declara não cobrir [9] | Não | Fora |

## 3. Industrial e comandos

| Recurso | Quem tem | Plugin hoje | Proposta |
|---|---|---|---|
| Esquemas de comando, numeração de fios e etiquetas automáticas | AutoCAD Electrical [3]; QElectroTech (esquemas, sem cálculo) [17] | Não | Depois, como módulo separado |
| Entradas e saídas de CLP a partir de planilha | AutoCAD Electrical [3] | Não | Depois |
| Layout de painel e planos de bornes | AutoCAD Electrical [3] | Não | Depois |
| Tubulação, especificações de peças e isométricos | Plant 3D [6] | Não (existe o seu plugin de tubulação, à parte) | Fora deste programa |

## 4. Documentação e troca de dados

| Recurso | Quem tem | Plugin hoje | Proposta |
|---|---|---|---|
| Pranchas com escala e carimbo | Revit; AutoCAD Architecture [8] | Sim (compositor do IngeTrazo) | V1 (compositor próprio e simples) |
| Quadro de cargas | AutoCAD MEP [5]; Revit [4] | Sim (CSV) | V1 (tela, prancha, CSV e XLSX) |
| Diagrama unifilar automático | QiBuilder [10] | Sim (imagem) | V1 (vetorial) |
| Desenho do quadro, legenda e notas | QiBuilder (prumadas e unifilar) [11c] | Sim (imagem) | V1 (vetorial) |
| Detalhes e prumadas | QiBuilder [11c] | Não | Depois |
| Lista de materiais | QiBuilder [11b]; OF Elétrico (quantitativos) [13] | Sim (CSV) | V1 |
| Memorial descritivo e de cálculo | AltoQi publica um modelo [11d] | Não | V1 (versão básica) |
| Exportar PDF | Produtos CAD em geral | Parcial (pelo IngeTrazo) | V1 |
| Exportar DXF | Produtos CAD em geral | Parcial (pelo IngeTrazo) | V1 |
| Exportar IFC4 com classes elétricas | QiBuilder [11] | Parcial (os grupos têm classe IFC) | V1. A conferir num visualizador IFC |
| Trabalho simultâneo em equipe e nuvem | Revit; Plant 3D (check in/out) [6] | Não | Fora |

## 4b. Recursos gerais e outras disciplinas

| Recurso | Quem tem (fonte encontrada) | Plugin hoje | Proposta |
|---|---|---|---|
| Desfazer e refazer | (sem fonte pesquisada) | Parcial: pelo IngeTrazo; pranchas, cenas e camadas geradas ficam fora | V1, cobrindo todo o projeto |
| Salvamento automático e cópia de segurança | AutoCAD: salvamento automático e arquivo `.bak` [23] | Depende do IngeTrazo (não verificado) | V1 |
| Snaps de objeto e camadas | (sem fonte pesquisada) | Pelo IngeTrazo | V1 |
| Textos e cotas | (sem fonte pesquisada) | Textos nas pranchas; cotas dependem do IngeTrazo (não verificado) | V1: textos e cotas lineares. Outros tipos de cota: Depois |
| Etiquetas automáticas na planta | Revit: etiqueta de uma vez o que está sem etiqueta [24] | Parcial: nome do circuito junto ao símbolo | V1: circuito, ponto e comando, com posição ajustável |
| Comandos paralelo e intermediário, com retornos | AltoQi Builder tem os blocos e a legenda de fiação [25]. Não achei fonte sobre cálculo automático dos retornos | Parcial: há o tipo do interruptor, sem fiação | V1 |
| Interferências com estrutura e tubulações | Revit [26]; AltoQi Builder, inclusive com IFC externo [27] | Não | Depois: exige importar o IFC das outras disciplinas |
| Revisões de prancha | (sem fonte pesquisada) | Parcial: campo de revisão no carimbo | V1: campo e tabela de revisões. Nuvem de revisão: Depois |
| Modelos de projeto | (sem fonte pesquisada) | Parcial: modelo de carimbo | V1: criar projeto a partir de um modelo |
| Cabeamento estruturado (pontos, rack, eletrodutos de dados) | AltoQi Builder, com NBR 14565, prumada e mapa de cabos [28] | Parcial | V1: o que o plugin já faz. Mapa de cabos, comprimentos por enlace e verificação pela norma: Depois |
| Telefonia | AltoQi Builder, em rede separada [28] | Não, além dos pontos genéricos | Depois |
| TV e interfone | Só menções indiretas à AltoQi [28] | Não | Depois |
| Correção do fator de potência (banco de capacitores) | ETAP, em módulo próprio [29] | Não | Depois, como estimativa de kvar. A especificação segura do banco fica fora |

## 4c. Modificações pedidas depois da fase 1

Ordem decidida: parte elétrica na 0.2.0 (seções 14 e 16 do documento de projeto). Fontes das normas: `normas-fontes.md`.

| Recurso | Situação | Versão |
|---|---|---|
| F8 para o ortogonal (A10) | Feito | 0.1.1 |
| Junções de paredes em qualquer ângulo (A11) | Feito na planta e nas áreas; 3D a testar quando existir | 0.1.1 |
| Modos de vista, 4 elevações e vista 3D (A12) | A fazer | 0.3.0 |
| Caixa de corte e cortes (A13) | A fazer | 0.3.0; em prancha na 0.4.0 |
| Eletrodutos e fiação, manual e automático, com edição (A14) | Em andamento | 0.2.0 |
| Aba Circuitos com teste geral e individual (A15) | Programada, ainda sem instalador: cadastro, edição em lote e teste de cálculo. Continuidade depende dos eletrodutos | 0.2.0 |
| Arquitetura ampliada (A16) | A fazer; inclui A1 a A4, alinhar, aparar e estender | 0.5.0 |
| Biblioteca ampliada e 3D mais realista (A17) | A fazer, só com modelos próprios | 0.5.0 |

## 4d. Decisões sobre os critérios de cálculo (a fazer, com a engenharia)

| Recurso | Plugin hoje | Versão 1 |
|---|---|---|
| PE em toda a extensão, inclusive nas caixas de interruptor | Conta um PE por circuito nos materiais; não representa a fiação | Obrigatório, com circuito inválido se faltar |
| DR: aplicação verificada e dimensionada (corrente, sensibilidade, polos) | Parcial: exige por local; permite desligar sem aviso | Verificado, dimensionado e parte da validade do circuito e do quadro. Tipo, tempo de atuação e ensaio não são verificados |
| Painel com todos os avisos e falhas | Parcial: avisos espalhados | Sim |
| Desequilíbrio de corrente entre fases e queda de tensão | Parcial | Sim. Desequilíbrio de **tensão** da rede não é calculado |
| Relação de cabos: seção, tipo e comprimento por trecho, circuito e condutor, com totais | Parcial: totais por seção e função | Sim; comprimento estimado separado do medido |
| Fatores de demanda editáveis, com origem e edição; tabelas da Enel e da Light | Um fator fixo de 0,7 | Sim. Começam sem valores de norma; sem fonte lida, saem como "não verificável". Faixas e grupos dependem da A8 |

## 5. Organização da interface

| Elemento | Referência | Proposta |
|---|---|---|
| Faixa de opções por abas e barra de acesso rápido | Revit [2] | V1 |
| Navegador de projeto (pavimentos, vistas, quadros, circuitos, tabelas, pranchas) | Revit [2]; Project Navigator [8]; Project Manager [6] | V1 |
| Painel de propriedades com seletor de tipo | Revit [2] | V1 |
| Paletas de ferramentas | AutoCAD Architecture [8]; Plant 3D [6] | V1 |
| Linha de comando com atalhos e coordenadas | AutoCAD | V1 (um conjunto de comandos, sem compatibilidade total) |
| Barra de status com snap, ortogonal e grade; barra de controle de vista | Revit [2] | V1 |
| Gerenciador de dados em tabela editável | Plant 3D Data Manager [6] | V1 |
| Gerenciador de estilos | AutoCAD Architecture [8] (a pesquisa trouxe poucos detalhes) | Depois |

Os ícones, nomes, cores e demais materiais serão próprios. Só a organização geral segue o padrão desses programas.

## 6. Problemas do plugin e correções (26/11/2026)

Todos foram reproduzidos em teste antes da correção. Os testes estão em `tests-plugin` e a cópia do plugin original em `backup-plugin`. As correções foram testadas fora do IngeTrazo, ainda não dentro dele.

| # | Problema no plugin original | Como ficou |
|---|---|---|
| 0 | Disjuntor geral calculado com 127 V fixos. F-N 220 V, 2.200 VA: 17,3 A em vez de 10,0 A. F-F 220 V, 5.500 VA: 21,7 A em vez de 25,0 A | Cada circuito usa a própria tensão |
| 1 | O formulário do circuito só oferecia 127 e 220 V; salvar um circuito de 380 V gravava 127 V | Oferece 127, 220 e 380 V |
| 2 | Disjuntor geral acima da série era cortado em 125 A sem aviso | Fica "INVÁLIDO", com um aviso |
| 3 | Circuito sem solução recebia um disjuntor (por exemplo, 125 A para 181,8 A), com o aviso repetido | Fica "INVÁLIDO", sem disjuntor e com um aviso. Se só a queda de tensão falha, o disjuntor aparece marcado como inválido |
| 4 | O ramal de entrada usava 127 V fase-neutro para todas as concessionárias | A rede (127/220 ou 220/380 V) é escolhida na tela e aparece no relatório |
| 5 | DR acima da série era cortado em 100 A (achado durante a correção) | Fica "INVÁLIDO", com aviso nas proteções e na lista de materiais |

**O que fazer:** reiniciar o IngeTrazo e conferir os projetos já feitos, inclusive pranchas e listas emitidas.

**Continua em aberto no plugin:**

- Os limites por tipo de fornecimento e os condutores do ramal são de referência e iguais para as duas redes.
- O programa não avisa quando o disjuntor geral fica menor que o maior disjuntor de um circuito.
- O programa deixa desligar um DR obrigatório (campo "DR 30 mA" em "não") sem aviso (visto na leitura de `planejar_dr`).
- O programa não verifica o poder de interrupção dos disjuntores e não avisa isso.
- As tabelas de ampacidade, ramal e SPDA continuam sendo de referência.

As tabelas de ampacidade, ramal de entrada e SPDA são de referência, como o próprio `LEIAME.md` avisa. Elas precisam ser conferidas com as normas.

## 7. Normas

- **NBR 5410:** as fontes indicam que vale a edição de 2004 (versão corrigida de 2008) e que a revisão passou por segunda consulta nacional em 2026, com publicação esperada para o fim do ano [18]. As datas divergem entre as fontes. Confira no portal da ABNT. As tabelas ficarão em arquivos de dados, com a edição identificada, para poderem ser trocadas.
- **NBR 5419** (SPDA), **NBR 5444** (símbolos) e normas das concessionárias: a situação não foi pesquisada ou não foi confirmada.
- O programa não substitui o responsável técnico.

## 8. Licenças

| Componente | Licença | Efeito |
|---|---|---|
| IngeTrazo | GPL-3.0 (o `LEEME.txt` instalado); fontes dizem "ou posterior" [19] | Programa que use o código dele precisa ser GPL |
| Plugin Elétrica | Cabeçalho GPL-3.0-or-later; importa módulos do IngeTrazo | A parte de cálculo não importa o IngeTrazo |
| PySide6 / Qt | LGPL-3.0, GPL-2.0 ou GPL-3.0 (metadados do pacote instalado) | Entregar o texto da licença, permitir trocar as bibliotecas e oferecer o código-fonte do Qt |
| IfcOpenShell | LGPL-3.0-or-later | Compatível |
| ezdxf, openpyxl | MIT | Compatíveis |
| Shapely | BSD-3-Clause (a biblioteca GEOS incluída é LGPL) | Compatível |
| NumPy, ReportLab | BSD e licenças permissivas | Compatíveis |
| PyInstaller | GPL com exceção para os programas gerados | Não obriga o programa a ser GPL |
| NSIS (instalador) | zlib/libpng; o módulo LZMA tem termos próprios [20] | Livre, também para uso comercial |
| Inno Setup 6.5 ou posterior | Pede compra de licença em uso comercial [21] | Evitar, se o uso for comercial |
| WiX 6 ou posterior | Taxa de manutenção para quem gera receita [22] | Evitar |
| ODA File Converter / LibreDWG (para DWG) | Termos do ODA não pesquisados; LibreDWG é GPL | Não embutir na V1 |

**Recomendação:** publicar o programa como GPL-3.0-or-later. Isso permite reaproveitar o plugin e trocar código com o IngeTrazo. Se a intenção for vender com código fechado, isso muda o desenho do projeto e pede orientação jurídica, inclusive sobre a autoria de código gerado por IA. Isto não é parecer jurídico.

## Fontes

1. https://www.autodesk.com/products/revit/product-details
1b. https://www.designmaster.biz/blog/revit-2027-whats-new-for-electrical-engineers e outros blogs sobre o Revit 2027
2. https://help.autodesk.com/cloudhelp/2023/ENU/Revit-GetStarted/files/GUID-7793667D-5657-4382-9BEC-F7CB6AC8F53E.htm
3. https://www.autodesk.com/products/autocad-electrical/features
4. https://help.autodesk.com/cloudhelp/2015/ENU/Revit-DocumentPresent/files/GUID-B667474A-F89F-439E-AB84-12A964E385CD.htm e https://augi.com/articles/detail/revit-electrical-panels-explained
4b. https://www.autodesk.com/blogs/aec/2025/06/23/new-conductor-capabilities-in-revit-2026/
5. https://help.autodesk.com/cloudhelp/2024/ENU/AutoCAD-MEP/files/GUID-D279670B-DEC4-4402-9CB3-EE55D3ABBFB3.htm
6. https://help.autodesk.com/cloudhelp/2026/ENU/Plant3D-UserGuide/files/GUID-B05A7C7B-A0CD-4484-813D-84C5B212C8C8.htm
8. https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-MEP/files/GUID-72B1B740-E1F2-435B-8A73-11D5C8276ED1.htm e https://www.augi.com/articles/detail/autocad-architecture-2025-project-navigator
9. https://multiplus.com/software/pro-eletrica/index.html
10. https://altoqi.com.br/produtos/builder/software-para-projetos-eletricos-em-bim e https://suporte.altoqi.com.br/hc/pt-br/articles/115009164767
11. https://revistaft.com.br/a-aplicacao-da-modelagem-da-informacao-da-construcao-bim-na-facilidade-de-instalacoes-eletricas-com-o-uso-do-altoqi-builder/
11b. https://sienge.com.br/blog/como-fazer-projeto-eletrico/
11c. Guia de boas práticas para projetos elétricos, em https://lps.altoqi.com.br
11d. Modelo de memorial descritivo (elétrico), em https://lps.altoqi.com.br
12. https://www.scribd.com/document/415449089/Lumine-Completo (material de curso, não oficial)
13. https://www.orcafascio.com/modulos-e-plugins/of-eletrico
14. https://graphisoft.com/solutions/ddscad/electrical
15. https://lumengraphix.com/uncategorized/beginners-guide-dialux-evo-lighting-design/ (fonte secundária)
16. https://industrialmonitordirect.com/blogs/knowledgebase/etap-vs-skm-vs-easypower-power-system-analysis-software-comparison (fonte secundária)
17. https://sourceforge.net/projects/qelectrotech.mirror/
18. https://www.abee-se.org.br/revisao-da-nbr-5410-devera-passar-por-segunda-consulta-publica/ e https://greengoldengenharia.com.br/blog/2026/07/09/nbr-5410-revisao-2026-instalacoes-eletricas-baixa-tensao-projeto-art/
19. https://digitalproduction.com/2026/10/08/ingetrazo-open-source-architectural-modelling/
20. https://sources.debian.org/src/nsis/3.11-1/debian/copyright
21. https://jrsoftware.org/files/is6-whatsnew.htm
22. https://docs.firegiant.com/wix/osmf/
23. https://help.autodesk.com/cloudhelp/2023/ENU/AutoCAD-Core/files/GUID-5692ECA7-091D-446B-B946-BC8FF893E296.htm
24. https://help.autodesk.com/cloudhelp/2023/ENU/Revit-DocumentPresent/files/GUID-13EA386B-E613-4126-B634-67BEC622177E.htm
25. Guia de comandos do AltoQi Builder: https://lps.altoqi.com.br/hubfs/%5BMKT%5D%20Materiais%20Ricos/Ebooks/%5BEbook%5D%20Guia%20de%20comandos.pdf
26. https://help.autodesk.com/cloudhelp/2014/ENU/Revit/files/GUID-890A9FE0-EFF4-4CFB-9E81-B0DE1A132BEC.htm
27. https://suporte.altoqi.com.br/hc/pt-br/articles/360022921893 e https://altoqi.com.br/produtos/builder
28. https://altoqi.com.br/produtos/builder/software-para-projetos-de-cabeamento ; para TV, https://dutotec.com.br/blog/projeto-eletrico/qi-builder/ (revendedor) e https://altoqi.com.br/cursos/builder
29. https://etap.com/product/optimal-capacitor-placement

Linhas que citam "Revit", "AutoCAD" ou "produtos CAD em geral" sem número vêm do meu conhecimento geral, não desta pesquisa.
