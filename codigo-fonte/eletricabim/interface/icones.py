# SPDX-License-Identifier: GPL-3.0-or-later
"""Ícones próprios, desenhados em código."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetrics, QIcon, QPainter, QPen, QPixmap, QPolygonF

from ..desenho import simbolos

TINTA, ACENTO = QColor("#1f2937"), QColor("#0f766e")
# desenho em grade 0..24: ("L", pontos) linha, ("P", pontos) polígono, ("R", x, y, w, h), ("C", x, y, r)
_DESENHOS = {
    "novo": [("P", [(6, 3), (15, 3), (19, 7), (19, 21), (6, 21)])],
    "modelo": [("P", [(6, 3), (15, 3), (19, 7), (19, 21), (6, 21)]), ("L", [(9, 12), (16, 12)]),
               ("L", [(9, 16), (16, 16)])],
    "abrir": [("P", [(3, 7), (9, 7), (11, 9), (21, 9), (21, 19), (3, 19)])],
    "salvar": [("R", 4, 4, 16, 16), ("R", 8, 4, 8, 6), ("R", 7, 13, 10, 7)],
    "desfazer": [("L", [(10, 6), (5, 11), (10, 16)]), ("L", [(5, 11), (15, 11), (19, 15), (19, 19)])],
    "refazer": [("L", [(14, 6), (19, 11), (14, 16)]), ("L", [(19, 11), (9, 11), (5, 15), (5, 19)])],
    "selecionar": [("P", [(6, 3), (6, 19), (10, 15), (13, 21), (16, 19), (13, 14), (18, 14)])],
    "mover": [("L", [(12, 3), (12, 21)]), ("L", [(3, 12), (21, 12)]), ("L", [(9, 6), (12, 3), (15, 6)]),
              ("L", [(9, 18), (12, 21), (15, 18)]), ("L", [(6, 9), (3, 12), (6, 15)]),
              ("L", [(18, 9), (21, 12), (18, 15)])],
    "copiar": [("R", 4, 4, 11, 11), ("R", 9, 9, 11, 11)],
    "girar": [("L", [(18, 7), (13, 4), (7, 6), (4, 12), (7, 18), (13, 20), (19, 16)]),
              ("L", [(18, 2), (18, 7), (13, 8)])],
    "apagar": [("L", [(6, 6), (18, 18)]), ("L", [(18, 6), (6, 18)])],
    "parede": [("R", 3, 9, 18, 6), ("L", [(9, 9), (9, 15)]), ("L", [(15, 9), (15, 15)])],
    "porta": [("L", [(6, 21), (6, 5)]), ("L", [(6, 5), (13, 7), (18, 13), (19, 21)]), ("L", [(3, 21), (21, 21)])],
    "janela": [("R", 3, 8, 18, 8), ("L", [(3, 12), (21, 12)])],
    "tabela": [("R", 3, 5, 18, 14), ("L", [(3, 10), (21, 10)]), ("L", [(3, 14.5), (21, 14.5)]), ("L", [(10, 5), (10, 19)])],
    "ambiente": [("R", 4, 4, 16, 16), ("L", [(8, 12), (16, 12)])],
    "pilar": [("R", 8, 3, 8, 18), ("L", [(8, 9), (16, 3)]), ("L", [(8, 21), (16, 15)])],
    "sapata": [("R", 9, 3, 6, 11), ("R", 4, 14, 16, 7)],
    "viga": [("R", 3, 7, 18, 5), ("R", 5, 12, 3, 9), ("R", 16, 12, 3, 9)],
    "laje": [("L", [(3, 9), (9, 5), (21, 9), (15, 13), (3, 9)]), ("L", [(3, 9), (3, 13), (15, 17), (21, 13), (21, 9)])],
    "lajecomodo": [("R", 4, 4, 16, 16), ("R", 8, 8, 8, 8)],
    "pavimento": [("P", [(12, 4), (21, 9), (12, 14), (3, 9)]), ("L", [(3, 14), (12, 19), (21, 14)])],
    "importar": [("L", [(12, 3), (12, 14)]), ("L", [(8, 10), (12, 14), (16, 10)]), ("L", [(4, 16), (4, 21), (20, 21),
                                                                                       (20, 16)])],
    "calibrar": [("L", [(3, 15), (21, 15)]), ("L", [(3, 11), (3, 19)]), ("L", [(21, 11), (21, 19)]),
                 ("L", [(9, 13), (9, 17)]), ("L", [(15, 13), (15, 17)])],
    "enquadrar": [("L", [(3, 8), (3, 3), (8, 3)]), ("L", [(16, 3), (21, 3), (21, 8)]),
                  ("L", [(21, 16), (21, 21), (16, 21)]), ("L", [(8, 21), (3, 21), (3, 16)]), ("R", 9, 9, 6, 6)],
    "orbitar": [("C", 12, 12, 3), ("L", [(4, 10), (3, 13), (6, 16), (12, 17), (18, 16), (21, 13), (20, 10)]),
                ("L", [(17, 10), (20, 10), (21, 13)]), ("L", [(12, 3), (12, 6)]), ("L", [(12, 20), (12, 22)])],
    "isometrico": [("P", [(12, 3), (20, 7.5), (20, 16.5), (12, 21), (4, 16.5), (4, 7.5)]),
                   ("L", [(4, 7.5), (12, 12), (20, 7.5)]), ("L", [(12, 12), (12, 21)])],
    "perspectiva": [("P", [(3, 5), (11, 8), (11, 17), (3, 21)]), ("P", [(11, 8), (21, 6), (21, 19), (11, 17)])],
    "assistente": [("C", 6, 6, 2.4), ("C", 6, 18, 2.4), ("L", [(6, 9), (6, 15)]), ("L", [(11, 6), (20, 6)]),
                   ("L", [(11, 18), (20, 18)]), ("L", [(11, 12), (17, 12)])],
    "exportar": [("L", [(12, 14), (12, 3)]), ("L", [(8, 7), (12, 3), (16, 7)]), ("L", [(4, 16), (4, 21), (20, 21),
                                                                                     (20, 16)])],
    "camadas": [("P", [(12, 3), (21, 8), (12, 13), (3, 8)]), ("L", [(3, 12), (12, 17), (21, 12)]),
                ("L", [(3, 16), (12, 21), (21, 16)])],
    "catalogo": [("R", 4, 4, 7, 7), ("R", 13, 4, 7, 7), ("R", 4, 13, 7, 7), ("R", 13, 13, 7, 7)],
    "retangulo": [("R", 4, 6, 16, 12), ("R", 7, 9, 10, 6)],
    "eixo": [("L", [(12, 9), (12, 22)]), ("C", 12, 6, 3.2)],
    "tipos": [("R", 4, 4, 3, 16), ("R", 10, 4, 5, 16), ("R", 18, 4, 2, 16)],
    "aparar": [("L", [(15, 3), (15, 21)]), ("L", [(3, 12), (15, 12)]), ("L", [(18, 12), (21, 12)])],
    "unir": [("L", [(4, 20), (4, 5), (19, 5)]), ("L", [(8, 20), (8, 9), (19, 9)])],
    "alinhar": [("L", [(4, 3), (4, 21)]), ("R", 4, 6, 12, 4), ("R", 4, 14, 8, 4)],
    "paralela": [("L", [(7, 4), (7, 20)]), ("L", [(16, 4), (16, 20)]), ("L", [(7, 12), (16, 12)])],
    "dividir": [("L", [(3, 12), (9, 12)]), ("L", [(15, 12), (21, 12)]), ("L", [(14, 6), (10, 18)])],
    "espelhar": [("L", [(12, 3), (12, 21)]), ("P", [(9, 7), (4, 17), (9, 17)]), ("P", [(15, 7), (20, 17), (15, 17)])],
    "medir": [("R", 3, 9, 18, 6), ("L", [(7, 9), (7, 12)]), ("L", [(11, 9), (11, 13)]), ("L", [(15, 9), (15, 12)])],
    "interruptor": [("C", 17, 7, 4), ("L", [(14, 10), (8, 16)]), ("C", 5.5, 18.5, 3), ("L", [(17, 1), (17, 3)]),
                    ("L", [(21, 7), (23, 7)])],
    "caminho": [("R", 2, 4, 7, 5), ("L", [(5.5, 9), (5.5, 18), (12, 18)]), ("L", [(13, 16), (16, 20), (22, 11)])],
    "filtrar": [("P", [(3, 5), (21, 5), (14, 13), (14, 19), (10, 21), (10, 13)])],
}


def _tela(tam: int):
    pm = QPixmap(tam, tam)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    return pm, p


def icone(nome: str, tam: int = 48) -> QIcon:
    pm, p = _tela(tam)
    p.scale(tam / 24, tam / 24)
    p.setPen(QPen(ACENTO if nome in ("parede", "porta", "janela", "ambiente", "pavimento") else TINTA, 1.7,
                  Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for d in _DESENHOS.get(nome, [("R", 5, 5, 14, 14)]):
        if d[0] == "L":
            p.drawPolyline(QPolygonF([QPointF(*q) for q in d[1]]))
        elif d[0] == "P":
            p.drawPolygon(QPolygonF([QPointF(*q) for q in d[1]]))
        elif d[0] == "R":
            p.drawRect(QRectF(*d[1:]))
        else:
            p.drawEllipse(QPointF(d[1], d[2]), d[3], d[3])
    p.end()
    return QIcon(pm)


def icone_elemento(simbolo: str, params=None, tam: int = 48, selo: str = "") -> QIcon:
    pm, p = _tela(tam)
    p.setPen(QPen(TINTA, 2.2, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    s = tam * 0.82

    def pt(x, y):
        return QPointF(tam / 2 + x * s, tam / 2 - y * s)
    for prim in simbolos.primitivas(simbolo, params):
        if prim[0] == "L":
            p.drawPolyline(QPolygonF([pt(*q) for q in prim[1]]))
        elif prim[0] == "P":
            p.setBrush(TINTA if prim[2] else Qt.NoBrush)
            p.drawPolygon(QPolygonF([pt(*q) for q in prim[1]]))
        elif prim[0] == "C":
            p.setBrush(TINTA if prim[4] else Qt.NoBrush)
            p.drawEllipse(pt(prim[1], prim[2]), prim[3] * s, prim[3] * s)
        else:
            _, cx, cy, r, a0, a1 = prim
            p.setBrush(Qt.NoBrush)
            p.drawArc(QRectF(pt(cx - r, cy + r), pt(cx + r, cy - r)), int(a0 * 16), int((a1 - a0) * 16))
    if selo:                                          # marca curta no canto, sobre um fundo claro
        fonte = QFont("Segoe UI")
        fonte.setPixelSize(max(9, tam // 4))
        fonte.setBold(True)
        p.setFont(fonte)
        largura = QFontMetrics(fonte).horizontalAdvance(selo) + 6
        caixa = QRectF(tam - largura, tam - tam // 3, largura, tam // 3)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#0f766e"))
        p.drawRoundedRect(caixa, 3, 3)
        p.setPen(QColor("#ffffff"))
        p.drawText(caixa, Qt.AlignCenter, selo)
    p.end()
    return QIcon(pm)


def icone_programa(tam: int = 256) -> QPixmap:
    pm, p = _tela(tam)
    p.setPen(Qt.NoPen)
    p.setBrush(ACENTO)
    p.drawRoundedRect(QRectF(0, 0, tam, tam), tam * 0.2, tam * 0.2)
    p.setBrush(QColor("#fde68a"))
    k = tam / 24
    p.drawPolygon(QPolygonF([QPointF(x * k, y * k) for x, y in
                             ((13.5, 3), (6, 13.5), (11, 13.5), (9.5, 21), (18, 9.5), (12.5, 9.5))]))
    p.end()
    return pm
