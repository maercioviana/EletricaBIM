# SPDX-License-Identifier: GPL-3.0-or-later
"""A lista de «Dividir caixa»: quais eletrodutos passam para a caixa nova, com a contagem ao vivo."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, QVBoxLayout

from ..modelo import dividir_caixa as dc
from ..modelo import eletrico as el


class DialogoDividir(QDialog):
    def __init__(self, janela, caixa_id):
        super().__init__(janela)
        self.janela, self.caixa = janela, caixa_id
        self.setWindowTitle("Dividir caixa")
        self.resize(640, 460)
        v = QVBoxLayout(self)
        topo = QLabel(f"Marque os eletrodutos que passam da caixa {caixa_id} para a caixa nova.")
        topo.setWordWrap(True)
        v.addWidget(topo)
        self.lista = QListWidget()
        for x in dc.ligacoes(janela.doc.projeto, janela.catalogo, caixa_id):
            item = QListWidgetItem(x.texto)
            item.setData(Qt.UserRole, x.duto)
            item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
            item.setCheckState(Qt.Unchecked)
            self.lista.addItem(item)
        v.addWidget(self.lista)
        self.contagem = QLabel()
        self.contagem.setWordWrap(True)
        v.addWidget(self.contagem)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.confirmar = botoes.button(QDialogButtonBox.Ok)
        self.confirmar.setText("Dividir")
        botoes.button(QDialogButtonBox.Cancel).setText("Cancelar")
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)
        self.lista.itemChanged.connect(lambda _: self._contar())
        self._contar()

    def marcados(self) -> list:
        return [self.lista.item(i).data(Qt.UserRole) for i in range(self.lista.count())
                if self.lista.item(i).checkState() == Qt.Checked]

    def _contar(self):
        p = self.janela.doc.projeto
        ids = self.marcados()
        previsto = dc.previsao(p, self.janela.catalogo, self.caixa, ids)
        limite = el.config(p).max_eletrodutos_caixa
        texto = (f"Na caixa atual: {previsto.na_cheia} (limite {limite})  ·  Na caixa nova: {previsto.na_nova} "
                 f"(limite {limite})")
        if previsto.ligacoes:
            texto += ("\nSerá criado um eletroduto entre as duas caixas para: " + ", ".join(previsto.ligacoes)
                      + " (já contado).")
        self.contagem.setText(texto)
        self.confirmar.setEnabled(bool(ids))
