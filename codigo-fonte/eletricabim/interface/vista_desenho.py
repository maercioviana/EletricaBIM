# SPDX-License-Identifier: GPL-3.0-or-later
"""A aba de uma vista: só o desenho dela. Aproximar, deslocar e, em 3D, orbitar; os ajustes ficam no painel e na
barra."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt

from ..desenho import folha as desenho_folha
from ..desenho import pintor_qt
from ..modelo import vistas
from .papel import Papel

ESCALA_NA_TELA = 50                # a do tamanho relativo de símbolos e textos enquanto se olha a vista


GRAUS_POR_PIXEL = 0.4              # ao orbitar


class VistaDesenho(Papel):
    def __init__(self, janela):
        super().__init__(janela)
        self.orbitando = False                     # o comando está ligado: o botão esquerdo gira o modelo
        self._orbita = None                        # (onde o arrasto começou, opções nele)
        self._previa: dict = {}                    # as opções enquanto se arrasta; o projeto muda só ao soltar
        self._fixo = None                          # onde, na tela, fica o centro do modelo

    def _vista(self):
        j = self.janela
        return next((v for v in j.doc.projeto.vistas if v.id == j.vista_aberta), None)

    def _montar(self):
        j = self.janela
        v, p = self._vista(), j.doc.projeto
        if v is None:
            return None
        if self._previa:
            v = copy.copy(v)
            v.opcoes, v.detalhe = {**v.opcoes, **self._previa}, "baixo"       # sem a fiação: só gira
            p = copy.copy(p)
            p.vistas = [v]
        return desenho_folha.folha_da_vista(p, j.catalogo, v.id, pintor_qt.medir, ESCALA_NA_TELA)

    # -- o papel tem o tamanho do desenho: sem isto o modelo pularia na tela a cada giro --
    def atualizar(self):
        if self._folha is not None and self._folha.alvo and not self._enquadrar:
            self._fixo = self.para_tela(self._folha.alvo)
        super().atualizar()

    def preparar(self):
        self._orbita, self._previa = None, {}
        super().preparar()
        self._fixo = None

    def folha(self):
        nova = self._folha is None
        folha = super().folha()
        if nova and self._fixo is not None:
            if folha is not None and folha.alvo and not self._enquadrar:
                self.origem += self._fixo - self.para_tela(folha.alvo)
            self._fixo = None
        return folha

    def ligar_orbita(self, ligada: bool):
        self.orbitando = ligada
        if not ligada:
            self._soltar_orbita(confirmar=False)
        self.setCursor(Qt.OpenHandCursor if ligada else Qt.ArrowCursor)

    def _soltar_orbita(self, confirmar=True):
        previa, self._orbita, self._previa = self._previa, None, {}
        if not previa:
            return
        self.atualizar()
        v = self._vista()
        if confirmar and v is not None:
            self.janela.aplicar("Orbitar", lambda p: vistas.alterar(p, v.id, opcoes=previa))

    def contextMenuEvent(self, ev):
        self.janela.mostrar_menu(("vista",), ev.globalPos())

    # o botão esquerdo também desloca: não há nada para selecionar aqui
    def mousePressEvent(self, ev):
        if ev.button() not in (Qt.MiddleButton, Qt.LeftButton):
            return
        v = self._vista()
        gira = self.orbitando if ev.button() == Qt.LeftButton else bool(ev.modifiers() & Qt.ShiftModifier)
        if gira and v is not None and v.tipo in vistas.EM_3D and not vistas.motivo_sem_base(self.janela.doc.projeto, v):
            self._orbita = (ev.position(), vistas.opcao(v, "giro"), vistas.opcao(v, "inclinacao"))
        else:
            self._pan = ev.position()

    def mouseMoveEvent(self, ev):
        if self._orbita is None:
            super().mouseMoveEvent(ev)
            return
        inicio, giro, inclinacao = self._orbita
        andou = ev.position() - inicio
        menor, maior = vistas.INCLINACAO
        novo = {}
        if round(andou.x()):
            novo["giro"] = round(giro - andou.x() * GRAUS_POR_PIXEL, 1) % 360.0
        if round(andou.y()):
            novo["inclinacao"] = round(min(max(inclinacao + andou.y() * GRAUS_POR_PIXEL, menor), maior), 1)
        if novo != self._previa:
            self._previa = novo
            self.atualizar()

    def mouseReleaseEvent(self, ev):
        if ev.button() in (Qt.MiddleButton, Qt.LeftButton):
            self._pan = None
            self._soltar_orbita()
