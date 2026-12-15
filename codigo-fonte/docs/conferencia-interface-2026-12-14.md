# Interface, troca de arquivos, suíte e assistente (13 e 14/12/2026)

Cópia anterior a tudo isto: `C:\temp\EletricaBIM\backup-codigo-fonte-20261213-212711-interface`. Instalador 0.2.0a17 gerado em 14/12/2026 (`C:\temp\EletricaBIM\instalador`); o autoteste do pacote passou, e ele ainda não foi instalado em nenhum computador.

## O que mudou

- Abas: «Vista» virou «Propriedades»; nova aba «Editar» com todos os comandos de edição; nova aba «Importar/Exportar».
- Vista em perspectiva e comando Orbitar (`orbitar` ou `ob`), no isométrico e na perspectiva. Esc encerra.
- `arquivos/formatos.py`: a lista de formatos. Um formato novo é mais um `registrar`.
- `arquivos/suite.py`: pasta de troca (`Documentos\ArchBIM\Troca`) e conversa direta com ArchBIM e TubulaçãoBIM.
- `interface/assistente.py`: 20 passos, com antecessores e sucessores. Liga e desliga em Início > Assistente.

## O que foi conferido com os programas reais

- ArchBIM e TubulaçãoBIM, sem janela, a partir do código-fonte: enviar, reenviar (troca o grupo) e receber o documento aberto.
- EstrutCALC: dois `.ecalc` gravados por ele, um do pavimento tipo e um do modelo.
- ClashBIM: leu o IFC daqui, achou duas interferências e o `.clashbim` dele voltou com os itens certos.
- DWG: gravado e relido pelo CADCraft.

Os roteiros estão em `docs\scripts-conferencia-interface`.

## Limites

- DWG depende de um conversor no computador: ODA ou CADCraft (lê e grava), ou o que vem com ArchBIM/TubulaçãoBIM (só lê).
- PDF e SVG entram como imagem, sem captura de pontos. OBJ, GLB e STL só saem.
- Sem suporte: RVT/RFA, PLN, NWD, DWF, DGN. SKP passa pelo ArchBIM.
- A conversa direta exige ligar a «Ponte de IA (MCP)» no ArchBIM ou no TubulaçãoBIM. EstrutCALC e ClashBIM trocam arquivos.
- Receber de novo não move o que mudou lá: uma parede deslocada na origem entra como nova.
- OBJ, GLB e STL não foram abertos em outro programa.

Suíte completa em 14/12/2026, com a parte elétrica junto: 2276 de 2277 passaram. O teste dos 20 circuitos em 10 s estourou o tempo na rodada completa (17 s); sozinho passa em 8,4 s, igual à cópia original.
