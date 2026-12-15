# EletricaBIM

Projeto elétrico predial de baixa tensão para Windows. Versão 0.2.0a21 (prévia: base pronta; parte elétrica incompleta, com circuitos, eletrodutos, fiação, relação de cabos, avisos, cadastro de peças, lista de materiais e desenho e edição de paredes, portas e janelas paleta com busca, favoritos e itens prontos e pranchas com carimbo e PDF, vistas, isométrico e elevações de parede, pilares e sapatas (só desenho), calculados com tabelas de referência). GPL-3.0-or-later.

- Importação, exportação, suíte, assistente, perspectiva e aba Editar: `docs/conferencia-interface-2026-12-14.md`.
- Tabelas nas pranchas: `docs/tabelas-nas-pranchas-2026-12-14.md`.
- Quadro de cargas e padrão de entrada: `docs/conferencia-quadro-e-entrada-2026-12-14.md`.
- Simbologia ABNT, fios no eletroduto e o que ficou fora da norma: `docs/simbologia-abnt.md`.
- Documento de projeto, plano, matriz de recursos e conferência: pasta `docs`.
- Testes: `.venv\Scripts\python.exe -B -m pytest -q -p no:cacheprovider tests`
- Gerar o instalador (precisa do NSIS): `.venv\Scripts\python.exe construir.py`
