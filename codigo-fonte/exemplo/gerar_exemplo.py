# SPDX-License-Identifier: GPL-3.0-or-later
"""Gera o material do projeto de exemplo (seção 9 do documento): planta.dxf, planta.png e casa-exemplo.ebim.

Casa térrea 8,00 x 10,00 m pelas faces externas, paredes de 0,15 m, porta de entrada de 0,90 m.
Uso: .venv\\Scripts\\python.exe exemplo\\gerar_exemplo.py [captura.png]
"""
import sys
from pathlib import Path

import ezdxf
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ.parent))
from eletricabim.arquivos import ebim  # noqa: E402
from eletricabim.modelo import operacoes as op  # noqa: E402
from eletricabim.modelo.catalogo import Catalogo  # noqa: E402
from eletricabim.modelo.projeto import Projeto  # noqa: E402

E = 0.15                       # espessura
M = E / 2                      # eixo das paredes externas recuado meia espessura da face
EXTERNAS = [((M, M), (8 - M, M)), ((8 - M, M), (8 - M, 10 - M)), ((8 - M, 10 - M), (M, 10 - M)),
            ((M, 10 - M), (M, M))]
INTERNAS = [((M, 4.6), (8 - M, 4.6)),          # divide a área social da íntima
            ((4.2, M), (4.2, 4.6)),            # sala | cozinha
            ((M, 7.6), (8 - M, 7.6)),          # dormitórios | banheiro e serviço
            ((4.0, 4.6), (4.0, 10 - M))]       # dormitório 1 | 2, banheiro | serviço
AMBIENTES = [((2.0, 2.3), "Sala", "seco"), ((6.0, 2.3), "Cozinha", "cozinha/serviço"),
             ((2.0, 6.1), "Dormitório 1", "seco"), ((6.0, 6.1), "Dormitório 2", "seco"),
             ((2.0, 8.8), "Banheiro", "banheiro"), ((6.0, 8.8), "Área de serviço", "cozinha/serviço")]
# (índice da parede, tipo, distância do início ao eixo, largura, altura, peitoril)
ABERTURAS = [(0, "porta", 1.2, 0.90, 2.10, 0.0), (0, "janela", 2.9, 1.40, 1.20, 1.00),
             (0, "janela", 6.0, 1.20, 1.00, 1.10), (1, "janela", 6.0, 1.50, 1.20, 1.00),
             (3, "janela", 3.9, 1.50, 1.20, 1.00), (2, "janela", 6.0, 0.60, 0.60, 1.60),
             (4, "porta", 3.5, 0.80, 2.10, 0.0), (4, "porta", 4.6, 0.80, 2.10, 0.0),
             (5, "porta", 3.2, 0.90, 2.10, 0.0), (6, "porta", 3.2, 0.70, 2.10, 0.0),
             (6, "porta", 4.8, 0.80, 2.10, 0.0)]
PONTOS = [("quadro", 4.3, 3.9), ("interruptor", 1.95, 0.25), ("tomada", 0.25, 1.2), ("tomada", 3.0, 4.45),
          ("tomada_media", 7.75, 1.2), ("tomada_media", 7.75, 2.6), ("tomada", 0.25, 5.4),
          ("tomada", 7.75, 5.4), ("tomada_media", 0.25, 8.4), ("tomada_alta", 1.2, 9.75),
          ("tomada_alta", 4.15, 6.8), ("luz_teto", 2.1, 2.3), ("luz_teto", 6.1, 2.3), ("luz_teto", 2.0, 6.1),
          ("luz_teto", 6.0, 6.1), ("luz_teto", 2.0, 8.8), ("luz_teto", 6.0, 8.8), ("tomada_rj45", 4.05, 1.0)]


def projeto_exemplo() -> Projeto:
    cat, _ = Catalogo.carregar()
    p = Projeto.novo()
    p.nome = "Casa de exemplo"
    pav = p.pavimentos[0].id
    paredes = [op.nova_parede(p, pav, a, b, E) for a, b in EXTERNAS + INTERNAS]
    for i, tipo, centro, largura, altura, peitoril in ABERTURAS:
        op.nova_abertura(p, paredes[i].id, tipo, centro, largura, altura, peitoril)
    for (x, y), nome, uso in AMBIENTES:
        op.novo_ambiente(p, pav, x, y, nome, uso)
    for tipo, x, y in PONTOS:
        op.novo_elemento(p, cat, tipo, pav, x, y)
    return p


def gerar_dxf(destino: Path):
    """Planta em milímetros, com as duas faces de cada parede externa e os eixos das internas."""
    doc = ezdxf.new("R2010")
    doc.header["$INSUNITS"] = 4
    m = doc.modelspace()
    for camada in ("PAREDES", "PORTA"):
        doc.layers.add(camada)
    for x0, y0, x1, y1 in ((0, 0, 8000, 10000), (150, 150, 7850, 9850)):
        m.add_lwpolyline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], close=True, dxfattribs={"layer": "PAREDES"})
    for a, b in INTERNAS:
        for d in (-75, 75):
            vertical = a[0] == b[0]
            p = [(q[0] * 1000 + (d if vertical else 0), q[1] * 1000 + (0 if vertical else d)) for q in (a, b)]
            m.add_line(*p, dxfattribs={"layer": "PAREDES"})
    # porta de entrada de 0,90 m (eixo a 1,20 m do início da parede da frente)
    x0, x1 = 75 + 1200 - 450, 75 + 1200 + 450
    for x in (x0, x1):
        m.add_line((x, 0), (x, 150), dxfattribs={"layer": "PORTA"})
    m.add_line((x0, 150), (x0, 1050), dxfattribs={"layer": "PORTA"})
    m.add_arc((x0, 150), 900, 0, 90, dxfattribs={"layer": "PORTA"})
    doc.saveas(destino)


def gerar_png(destino: Path, px_por_m: int = 100):
    img = Image.new("RGB", (8 * px_por_m + 1, 10 * px_por_m + 1), "white")
    d = ImageDraw.Draw(img)

    def pt(x, y):
        return x * px_por_m, (10 - y) * px_por_m
    for x0, y0, x1, y1 in ((0, 0, 8, 10), (E, E, 8 - E, 10 - E)):
        d.rectangle([pt(x0, y1), pt(x1, y0)], outline="black", width=3)
    for a, b in INTERNAS:
        d.line([pt(*a), pt(*b)], fill="black", width=int(E * px_por_m))
    x0, x1 = M + 1.2 - 0.45, M + 1.2 + 0.45
    d.rectangle([pt(x0, E), pt(x1, 0)], fill="white")
    d.line([pt(x0, E), pt(x0, E + 0.9)], fill="black", width=3)
    d.text(pt(x0, E + 1.1), "porta 0,90", fill="black")
    img.save(destino)


if __name__ == "__main__":
    gerar_dxf(RAIZ / "planta.dxf")
    gerar_png(RAIZ / "planta.png")
    ebim.salvar(projeto_exemplo(), RAIZ / "casa-exemplo.ebim", copia_anterior=False)
    print("gerados planta.dxf, planta.png e casa-exemplo.ebim em", RAIZ)
    if len(sys.argv) > 1:
        import tempfile

        from PySide6.QtWidgets import QApplication

        from eletricabim.interface.janela import JanelaPrincipal
        app = QApplication([])
        app.setStyle("Fusion")
        with tempfile.TemporaryDirectory() as tmp:
            j = JanelaPrincipal(pasta_dados=Path(tmp) / "d", pasta_local=Path(tmp) / "l")
            j.resize(1440, 900)
            j.show()
            app.processEvents()
            j.abrir_arquivo(RAIZ / "casa-exemplo.ebim")
            app.processEvents()
            j.vista.enquadrar()
            if len(sys.argv) > 2:
                alvo = next(e for e in j.doc.projeto.elementos if e.tipo == "interruptor")
                j.vista.selecionar([alvo.id])
                j.faixa.setCurrentIndex(int(sys.argv[2]))
            app.processEvents()
            j.grab().save(sys.argv[1])
            j.doc.marcar_salvo()
            j.fechar_sessao()
            import shiboken6
            shiboken6.delete(j)
