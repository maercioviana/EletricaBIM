# SPDX-License-Identifier: GPL-3.0-or-later
"""Um papel na tela: mostra uma ``Folha``, com zoom e deslocamento. Base da prancha e da vista."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget

from ..desenho import pintor_qt

_FUNDO = QColor("#9ca3af")
_SOMBRA = QColor(0, 0, 0, 50)
_BORDA = 24                      # pixels em volta da folha ao enquadrar


class Papel(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.zoom = 2.0                            # pixels por mm
        self.origem = QPointF(_BORDA, _BORDA)      # pixel do canto superior esquerdo da folha
        self._folha = None
        self._imagens: dict = {}
        self._enquadrar = True
        self._pan = None
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)

    # -- conteúdo (quem herda diz o que montar) --
    def _montar(self):
        return None

    def atualizar(self):
        """O projeto mudou: a folha é montada de novo na próxima vez que for pedida."""
        self._folha = None
        self.update()

    def preparar(self):
        """Outra folha: aparece inteira."""
        self._enquadrar = True
        self.atualizar()

    def folha(self):
        if self._folha is None:
            self._folha = self._montar()
        return self._folha

    # -- coordenadas --
    def para_tela(self, ponto) -> QPointF:
        return QPointF(self.origem.x() + ponto[0] * self.zoom, self.origem.y() + ponto[1] * self.zoom)

    def para_papel(self, ponto) -> tuple:
        return (ponto.x() - self.origem.x()) / self.zoom, (ponto.y() - self.origem.y()) / self.zoom

    def enquadrar(self):
        folha = self.folha()
        if folha is None or self.width() < 3 * _BORDA or self.height() < _BORDA:
            return
        borda = min(_BORDA, self.height() / 12)       # em área baixa, borda fixa reduzia a folha a uma miniatura
        self.zoom = min((self.width() - 2 * borda) / folha.largura, (self.height() - 2 * borda) / folha.altura)
        self.origem = QPointF((self.width() - folha.largura * self.zoom) / 2,
                              (self.height() - folha.altura * self.zoom) / 2)
        self._enquadrar = False
        self.update()

    def aproximar(self, onde: QPointF, fator: float):
        antes = self.para_papel(onde)
        self.zoom = min(max(self.zoom * fator, 0.05), 80.0)
        self.origem = QPointF(onde.x() - antes[0] * self.zoom, onde.y() - antes[1] * self.zoom)
        self.update()

    def aproximar_no_meio(self, fator: float):
        self.aproximar(QPointF(self.width() / 2, self.height() / 2), fator)

    # -- mouse: a roda aproxima; o botão do meio desloca --
    def wheelEvent(self, ev):
        self.aproximar(ev.position(), 1.0015 ** ev.angleDelta().y())

    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position()

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            self.origem += ev.position() - self._pan
            self._pan = ev.position()
            self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = None

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self.enquadrar()

    # -- desenho --
    def paintEvent(self, _ev):
        folha = self.folha()
        if self._enquadrar:
            self.enquadrar()
        p = QPainter(self)
        p.fillRect(self.rect(), _FUNDO)
        if folha is not None:
            p.setRenderHint(QPainter.Antialiasing)
            papel = QRectF(self.origem.x(), self.origem.y(), folha.largura * self.zoom, folha.altura * self.zoom)
            p.fillRect(papel.translated(4, 4), _SOMBRA)
            p.fillRect(papel, QColor("white"))
            p.translate(self.origem)
            p.scale(self.zoom, self.zoom)
            pintor_qt.pintar(p, folha, self.janela.doc.projeto.recursos, tela=True, imagens=self._imagens)
            self.pintar_por_cima(p)
        p.end()

    def pintar_por_cima(self, p):
        """Marcas só da tela; o pintor está em mm de papel."""
