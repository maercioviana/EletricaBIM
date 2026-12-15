# SPDX-License-Identifier: GPL-3.0-or-later
"""Faixa de opções: abas com grupos de botões."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMenu, QScrollArea, QStyle, QTabWidget, QToolButton,
                               QVBoxLayout, QWidget)

ESTILO = """
QTabWidget::pane { border: 0; border-bottom: 1px solid #d1d5db; background: #ffffff; }
QTabBar::tab { padding: 4px 14px; }
QTabBar::tab:selected { background: #ffffff; font-weight: 600; }
QToolButton { border: 1px solid transparent; border-radius: 4px; padding: 2px 6px; }
QToolButton:hover { background: #e6f2f1; border-color: #99c9c4; }
QLabel#grupo { color: #6b7280; font-size: 10px; }
"""


class _Rolagem(QScrollArea):
    """A roda do mouse rola a faixa de lado."""

    def wheelEvent(self, evento):
        passo = evento.angleDelta().y() or evento.angleDelta().x()
        barra = self.horizontalScrollBar()
        barra.setValue(barra.value() - passo)
        evento.accept()


class Faixa(QTabWidget):
    def __init__(self):
        super().__init__()
        self.setStyleSheet(ESTILO)
        self.setDocumentMode(True)
        # a folga embaixo é da barra de rolagem, para ela não cobrir o nome do grupo
        self.setFixedHeight(112 + self.style().pixelMetric(QStyle.PM_ScrollBarExtent))
        self._linhas = {}
        # o que não cabe na largura também fica num menu fixo à direita, sem precisar rolar
        self.botao_mais = QToolButton(self)
        self.botao_mais.setText("Mais ▾")
        self.botao_mais.setToolTip("Comandos desta aba que não couberam na largura")
        self.botao_mais.setPopupMode(QToolButton.InstantPopup)
        menu = QMenu(self.botao_mais)
        menu.aboutToShow.connect(lambda: (menu.clear(), menu.addActions(self.fora_da_vista())))
        self.botao_mais.setMenu(menu)
        self.setCornerWidget(self.botao_mais, Qt.TopRightCorner)
        self.currentChanged.connect(lambda _: self._ajustar_mais())

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self._ajustar_mais()

    def showEvent(self, ev):
        super().showEvent(ev)
        self._ajustar_mais()

    def _ajustar_mais(self):
        QTimer.singleShot(0, self, lambda: self.botao_mais.setVisible(bool(self.fora_da_vista())))

    def _botoes(self, pagina) -> list:
        return [b for b in pagina.widget().findChildren(QToolButton) if b.defaultAction()]

    def fora_da_vista(self) -> list:
        """As ações da aba aberta cujo botão não aparece inteiro, na ordem em que estão."""
        pagina = self.currentWidget()
        if pagina is None:
            return []
        largura = pagina.viewport().width()
        deslocado = pagina.horizontalScrollBar().value()
        saida = []
        for b in self._botoes(pagina):
            x = b.mapTo(pagina.widget(), b.rect().topLeft()).x() - deslocado
            if x < -1 or x + b.width() > largura + 1:
                saida.append((x, b.defaultAction()))
        return [a for _, a in sorted(saida, key=lambda par: par[0])]

    def alcancaveis(self, aba: str) -> set:
        """Os nomes das ações da aba que dá para acionar sem rolar: pelo botão ou pelo «mais»."""
        pagina = self.widget(self.abas().index(aba))
        fora = {a.text() for a in self.fora_da_vista()}
        todas = {b.defaultAction().text() for b in self._botoes(pagina)}
        return todas if self.botao_mais.isVisible() else todas - fora

    def abas(self) -> list:
        return [self.tabText(i) for i in range(self.count())]

    def grupo(self, aba: str, titulo: str, acoes, empilhado: bool = False) -> None:
        """``acoes``: lista de QAction. ``empilhado``: botões pequenos em duas fileiras, para um grupo largo."""
        if aba not in self._linhas:
            pagina = QWidget()
            linha = QHBoxLayout(pagina)
            linha.setContentsMargins(6, 2, 6, 2)
            linha.addStretch(1)
            self._linhas[aba] = linha
            rolagem = _Rolagem()                         # sem isto, a faixa impõe a largura de todos os botões
            rolagem.setFrameShape(QFrame.NoFrame)
            rolagem.setWidgetResizable(True)
            rolagem.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            rolagem.setWidget(pagina)
            self.addTab(rolagem, aba)
        caixa = QWidget()
        v = QVBoxLayout(caixa)
        v.setContentsMargins(4, 0, 4, 0)
        v.setSpacing(0)
        botoes = QGridLayout() if empilhado else QHBoxLayout()
        botoes.setSpacing(0 if empilhado else 2)
        if empilhado:
            v.setContentsMargins(0, 0, 0, 0)
        for i, a in enumerate(acoes):
            b = QToolButton()
            b.setDefaultAction(a)
            if empilhado:
                b.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
                b.setIconSize(QSize(16, 16))
                b.setStyleSheet("QToolButton { padding: 1px 2px; }")     # em duas fileiras, cada pixel conta
                botoes.addWidget(b, i % 2, i // 2)
            else:
                b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
                b.setIconSize(QSize(28, 28))
                b.setMinimumWidth(max(58, b.fontMetrics().horizontalAdvance(a.text()) + 18))
                botoes.addWidget(b)
        v.addLayout(botoes)
        rotulo = QLabel(titulo, objectName="grupo")
        rotulo.setAlignment(Qt.AlignCenter)
        v.addWidget(rotulo)
        linha = self._linhas[aba]
        pos = linha.count() - 1
        linha.insertWidget(pos, caixa)
        traco = QFrame()
        traco.setFrameShape(QFrame.VLine)
        traco.setStyleSheet("color:#e5e7eb")
        linha.insertWidget(pos + 1, traco)
