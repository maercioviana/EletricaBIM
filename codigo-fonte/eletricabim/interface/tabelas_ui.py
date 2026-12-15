# SPDX-License-Identifier: GPL-3.0-or-later
"""Janela «Tabelas»: cálculos, materiais, orçamento e simbologia, com a opção de inserir em prancha."""
from __future__ import annotations

import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QSplitter, QVBoxLayout, QWidget)

from ..desenho import pintor_qt, tabela_folha, tabelas
from ..desenho.primitivas import Folha, Texto
from ..modelo import carimbo as mc
from ..modelo import pranchas as pr
from .documentos_ui import _Paginas

NOVA = "nova"
_ALTURA_DA_PREVIA = 277.0                  # a área útil de uma A3 deitada


def colocar(janela, prancha_id, chaves, continua="") -> list:
    """Insere na prancha (NOVA: cria uma) num só passo de desfazer e abre a folha da primeira. Devolve as janelas."""
    j, saida = janela, []
    base = next((x for x in j.doc.projeto.pranchas if x.id == (j.prancha_ativa or prancha_id)),
                j.doc.projeto.pranchas[-1] if j.doc.projeto.pranchas else None)

    def nova_folha(p):
        mc.iniciar(p, datetime.date.today().strftime("%d/%m/%Y"))
        return j.pranchas.criar_como(p, base)

    def fn(p):
        saida.extend(tabela_folha.colocar(p, j.catalogo, j.cadastro, pintor_qt.medir,
                                          None if prancha_id == NOVA else prancha_id, chaves, nova_folha, continua))
    if not j.aplicar("Inserir tabela na prancha", fn) or not saida:
        return []
    primeira = pr.janela(j.doc.projeto, saida[0])
    j.pranchas.ativar(primeira.prancha)
    j.vista_prancha.selecionar(primeira.id)
    return saida


def ajustar_altura(janela, ident) -> None:
    def fn(p):
        x = pr.janela(p, ident)
        planos = tabela_folha.Planos(p, janela.catalogo, janela.cadastro, pintor_qt.medir)
        pr.alterar_janela(p, ident, h=tabela_folha.altura_para(p, planos, x))
    janela.aplicar("Ajustar altura da tabela", fn)


class DialogoTabelas(QDialog):
    def __init__(self, janela, chave=""):
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle("Tabelas do projeto")
        self.resize(1080, 620)
        v = QVBoxLayout(self)
        self.lista = QListWidget()
        self.lista.setAccessibleName("Tabelas do projeto")
        self.lista.currentItemChanged.connect(lambda *_: self._mostrar())
        self.lista.itemChanged.connect(lambda *_: self._contar())
        self.previa = _Paginas(janela)
        esquerda = QWidget()
        e = QVBoxLayout(esquerda)
        e.setContentsMargins(0, 0, 0, 0)
        e.addWidget(QLabel("Clique para ver. Marque as que vão para a prancha."))
        e.addWidget(self.lista, 1)
        marcar = QHBoxLayout()
        for texto, estado in (("Marcar todas", Qt.Checked), ("Desmarcar", Qt.Unchecked)):
            marcar.addWidget(self._botao(texto, lambda estado=estado: self._marcar(estado)))
        e.addLayout(marcar)
        divisor = QSplitter(Qt.Horizontal)
        divisor.addWidget(esquerda)
        divisor.addWidget(self.previa)
        divisor.setStretchFactor(1, 1)
        divisor.setSizes([300, 760])
        v.addWidget(divisor, 1)
        self.recado = QLabel("")
        self.recado.setWordWrap(True)
        v.addWidget(self.recado)
        barra = QHBoxLayout()
        self.destino = QComboBox()
        self.destino.setAccessibleName("Prancha que recebe as tabelas")
        barra.addWidget(QLabel("Prancha:"))
        barra.addWidget(self.destino)
        self.inserir = self._botao("Inserir em prancha", self.inserir_marcadas)
        barra.addWidget(self.inserir)
        barra.addStretch(1)
        barra.addWidget(self._botao("Fechar", self.accept))
        v.addLayout(barra)
        self.atualizar(chave)

    @staticmethod
    def _botao(texto, fn):
        b = QPushButton(texto)
        b.setAutoDefault(False)
        b.clicked.connect(lambda _=False: fn())
        return b

    def atualizar(self, chave=""):
        """Refaz a lista e os destinos; ``chave``: a tabela a mostrar e marcar (o começo da chave basta)."""
        p = self.janela.doc.projeto
        self.planos = tabela_folha.Planos(p, self.janela.catalogo, self.janela.cadastro, pintor_qt.medir)
        self.lista.blockSignals(True)
        self.lista.clear()
        for ident, nome in tabelas.disponiveis(p):
            item = QListWidgetItem(nome)
            item.setData(Qt.UserRole, ident)
            tabela = self.planos.fonte.tabela(ident)
            if tabela.linhas:
                item.setCheckState(Qt.Checked if chave and ident.startswith(chave) else Qt.Unchecked)
            else:
                item.setFlags(item.flags() & ~Qt.ItemIsUserCheckable)          # o Qt já cria marcável
                item.setText(f"{nome} (sem dados)")
                item.setForeground(Qt.gray)
                item.setToolTip(tabela.vazia)
            self.lista.addItem(item)
        self.lista.blockSignals(False)
        linha = next((k for k in range(self.lista.count()) if chave
                      and self.lista.item(k).data(Qt.UserRole).startswith(chave)), 0)
        self.lista.setCurrentRow(linha)
        self._destinos()
        self._mostrar()
        self._contar()

    def _destinos(self):
        p = self.janela.doc.projeto
        self.destino.clear()
        for k, x in enumerate(p.pranchas, 1):
            self.destino.addItem(f"{k:02d}  {x.nome}", x.id)
        self.destino.addItem("Prancha nova", NOVA)
        self.destino.setCurrentIndex(max(self.destino.findData(self.janela.prancha_ativa or NOVA), 0))

    def _itens(self):
        return [self.lista.item(k) for k in range(self.lista.count())]

    def marcadas(self) -> list:
        return [i.data(Qt.UserRole) for i in self._itens()
                if i.flags() & Qt.ItemIsUserCheckable and i.checkState() == Qt.Checked]

    def _marcar(self, estado):
        for i in self._itens():
            if i.flags() & Qt.ItemIsUserCheckable:
                i.setCheckState(estado)

    def _contar(self):
        n = len(self.marcadas())
        self.inserir.setEnabled(n > 0)
        self.inserir.setText(f"Inserir em prancha ({n})" if n else "Inserir em prancha")

    def _mostrar(self):
        item = self.lista.currentItem()
        if item is None:
            return
        chave = item.data(Qt.UserRole)
        tabela = self.planos.fonte.tabela(chave)
        if not tabela.linhas:
            self.previa.mostrar([Folha(200.0, 60.0, [Texto(5.0, 25.0, 190.0, 6.0, tabela.vazia, 3.0, "c")])])
            return
        w = tabela_folha.largura_natural(tabela, pintor_qt.medir)
        plano, inicio, folhas = self.planos.plano(chave, w), 0, []
        while inicio < len(tabela.linhas):
            itens, fim, usada = tabela_folha.desenhar(plano, 5.0, 5.0, inicio, _ALTURA_DA_PREVIA)
            if fim == inicio:                                  # uma linha sozinha mais alta que a página
                itens, fim, usada = tabela_folha.desenhar(plano, 5.0, 5.0, inicio, float("inf"))
            folhas.append(Folha(w + 10.0, usada + 10.0, itens))
            inicio = fim
        self.previa.atual = 0
        self.previa.mostrar(folhas)

    def inserir_marcadas(self) -> list:
        chaves, pedida = self.marcadas(), self.destino.currentData()
        if not chaves:
            return []
        feitas = colocar(self.janela, pedida, chaves)
        if not feitas:                                         # a recusa fica na janela principal, atrás desta
            self.recado.setText(self.janela.mensagem.text())
            return []
        p = self.janela.doc.projeto
        usadas = list(dict.fromkeys(pr.janela(p, i).prancha for i in feitas))
        nomes = ", ".join(pr.prancha(p, i).nome for i in usadas)
        extra = " O que não coube na prancha escolhida foi para outra." if pedida != NOVA and usadas != [pedida] else ""
        self._destinos()
        self._marcar(Qt.Unchecked)
        self.recado.setText(f"{len(chaves)} tabela(s) em: {nomes}.{extra} As tabelas acompanham o projeto: mudou, elas mudam.")
        return feitas
