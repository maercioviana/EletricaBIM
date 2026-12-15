# SPDX-License-Identifier: GPL-3.0-or-later
"""A barra sobre a vista e a prancha, e o estado dos comandos de vistas e pranchas.

Os controles são criados uma vez e só têm o valor atualizado: nada é refeito enquanto um sinal deles roda."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QToolButton, QVBoxLayout, QWidget

from ..modelo import pranchas as pr
from ..modelo import vistas
from .formulario import ler_numero, numero
from .painel_vista import _OCULTAS, _OUTRO, _PAREDES, canto_da_vista, opcoes_do_canto

# fileiras fixas, todas à vista mesmo em 1366 de largura
NA_VISTA = (("colocar_vista", "pdf_vista", "fechar_vista", "ver_tudo", "aproximar", "afastar", "orbitar"),)
NA_PRANCHA = (("inserir_vista", "inserir_tabela", "janela_de_planta", "editar_carimbo", "pdf_desta", "ver_tudo", "aproximar",
               "afastar"),
              ("enquadrar_janela", "abrir_vista", "duplicar_janela", "excluir_janela"))

_NUMEROS = ("giro", "corte", "inclinacao", "abertura")

_ESTILO = """
QToolButton { border: 1px solid #d1d5db; border-radius: 4px; padding: 3px 7px; background: #ffffff; }
QToolButton:hover { background: #e6f2f1; border-color: #99c9c4; }
QToolButton:disabled { color: #9ca3af; background: #f3f4f6; }
"""

# comando -> (precisa de quê, dica quando falta)
PRECISA = {
    "vista": "Abra uma vista (aba Vistas ou navegador).",
    "em_3d": "Abra um isométrico ou uma perspectiva (aba Vistas).",
    "prancha": "Abra uma prancha (aba Pranchas ou navegador).",
    "janela": "Selecione uma janela na prancha.",
    "ha_vista": "Crie uma vista antes (aba Vistas).",
    "ha_prancha": "Crie uma prancha antes.",
    "com_base": "O que esta vista mostra foi excluído.",
    "ha_parede": "Desenhe uma parede neste pavimento.",
    "ha_ambiente": "Desenhe um ambiente fechado por paredes neste pavimento.",
}
_REGRAS = {
    **{c: ("vista",) for c in ("renomear_vista", "excluir_vista", "fechar_vista")},
    **{c: ("vista", "com_base") for c in ("duplicar_vista", "colocar_vista", "pdf_vista")},
    **{c: ("prancha",) for c in ("duplicar_prancha", "renomear_prancha", "prancha_antes", "prancha_depois",
                                 "excluir_prancha", "janela_de_planta", "editar_carimbo", "pdf_desta")},
    "orbitar": ("em_3d", "com_base"),
    "inserir_vista": ("prancha", "ha_vista"),
    "nova_elevacao": ("ha_parede",),
    "elevacoes_do_ambiente": ("ha_ambiente",),
    "fachadas": ("ha_parede",),
    "novo_corte": ("ha_parede",),
    **{c: ("janela",) for c in ("enquadrar_janela", "duplicar_janela", "excluir_janela", "abrir_vista")},
    **{c: ("ha_prancha",) for c in ("pdf_algumas", "pdf_todas")},
}


class BarraTela(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.campos: dict = {}
        self.setStyleSheet(_ESTILO)
        v = QVBoxLayout(self)
        v.setContentsMargins(6, 2, 6, 2)
        v.setSpacing(3)
        self.controles_da_vista = self._controles()
        v.addWidget(self.controles_da_vista)
        # Botões comuns, como os da faixa. Com QToolBar compartilhando os comandos o programa caía de forma
        # intermitente ao destruir a janela.
        self.barras, self._botoes = {}, {}
        for tela, fileiras in (("vista", NA_VISTA), ("prancha", NA_PRANCHA)):
            caixa = QWidget()
            linhas = QVBoxLayout(caixa)
            linhas.setContentsMargins(0, 0, 0, 0)
            linhas.setSpacing(3)
            botoes = {}
            for chaves in fileiras:
                linha = QHBoxLayout()
                linha.setSpacing(3)
                for chave in chaves:
                    b = QToolButton()
                    b.setDefaultAction(janela.acoes[chave])
                    b.setToolButtonStyle(Qt.ToolButtonTextOnly)
                    botoes[janela.acoes[chave]] = b
                    linha.addWidget(b)
                linha.addStretch(1)
                linhas.addLayout(linha)
            self.barras[tela], self._botoes[tela] = caixa, botoes
            v.addWidget(caixa)
        self.hide()

    # -- controles da vista, em duas linhas que cabem em telas estreitas --
    def _controles(self) -> QWidget:
        caixa = QWidget()
        grade = QGridLayout(caixa)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setHorizontalSpacing(12)
        grade.setVerticalSpacing(2)

        def por(linha, coluna, rotulo, widget, nome):
            par = QHBoxLayout()
            par.setSpacing(4)
            par.addWidget(QLabel(rotulo))
            par.addWidget(widget, 1)
            grade.addLayout(par, linha, coluna)
            self.campos[nome] = widget

        def lista(opcoes, ao_escolher):
            campo = QComboBox()
            for texto, valor in opcoes:
                campo.addItem(texto, valor)
            campo.activated.connect(lambda i: ao_escolher(campo.itemData(i)))
            return campo

        def linha(ao_terminar):
            campo = QLineEdit()
            campo.setMaximumWidth(70)
            campo.editingFinished.connect(lambda: ao_terminar(campo.text()))
            return campo

        por(0, 0, "Olhando do", lista([*vistas.CANTOS.items(), ("Outro ângulo", _OUTRO)], self._canto), "canto")
        por(0, 1, "Ângulo", linha(lambda t: self._numero("giro", t)), "giro")
        por(0, 2, "Detalhe", lista([(d, d) for d in pr.DETALHES], lambda x: self._mudar(detalhe=x)), "detalhe")
        por(0, 3, "Inclinação", linha(lambda t: self._numero("inclinacao", t)), "inclinacao")
        por(1, 0, "Paredes", lista(_PAREDES, lambda x: self._mudar(opcoes={"paredes": x})), "paredes")
        por(1, 1, "Corte (m)", linha(lambda t: self._numero("corte", t)), "corte")
        por(1, 2, "Atrás das paredes", lista(_OCULTAS, lambda x: self._mudar(opcoes={"ocultas": x})), "ocultas")
        por(1, 3, "Campo de visão", linha(lambda t: self._numero("abertura", t)), "abertura")
        return caixa

    def _vista(self):
        j = self.janela
        return next((v for v in j.doc.projeto.vistas if v.id == j.vista_aberta), None)

    def _mudar(self, **campos):
        v = self._vista()
        if v is not None:
            self.janela.aplicar("Mudar vista", lambda p: vistas.alterar(p, v.id, **campos))
            self.atualizar_estado()

    def _canto(self, valor):
        v = self._vista()
        if valor != _OUTRO and v is not None:
            self._mudar(opcoes=opcoes_do_canto(v, valor))

    def _numero(self, nome, texto):
        v = self._vista()
        if v is None:
            return
        try:
            valor = ler_numero(texto)
        except pr.ErroPrancha as e:
            self.janela.mensagem.setText(str(e))
            self.atualizar_estado()
            return
        if numero(valor) != numero(vistas.opcao(v, nome)):
            self._mudar(opcoes={nome: valor})
        else:
            self.campos[nome].setText(numero(valor))

    def confirmar_pendente(self):
        for nome in _NUMEROS:
            campo = self.campos[nome]
            if campo.isModified():
                campo.setModified(False)
                campo.editingFinished.emit()
                return

    def botoes_atuais(self) -> dict:
        """{ação: botão} da barra da tela."""
        return self._botoes["prancha" if self.janela.tela == "prancha" else "vista"]

    # -- estado --
    def atualizar_estado(self):
        """Mostra a barra da tela, põe os valores nos controles e apaga o que não vale, dizendo o que falta."""
        j = self.janela
        p = j.doc.projeto
        tela = j.tela
        self.setVisible(tela != "planta")
        for nome, barra in self.barras.items():
            barra.setVisible(nome == tela)
        self.controles_da_vista.setVisible(tela == "vista")
        tem = {"vista": tela == "vista", "prancha": tela == "prancha",
               "janela": tela == "prancha" and bool(j.vista_prancha.selecionada),
               "ha_vista": bool(p.vistas), "ha_prancha": bool(p.pranchas)}
        aberta = self._vista()
        tem["em_3d"] = aberta is not None and aberta.tipo in vistas.EM_3D
        tem["com_base"] = aberta is not None and not vistas.motivo_sem_base(p, aberta)
        paredes = len(p.paredes_do(p.pavimento_ativo))
        # com três paredes pode haver ambiente; se não fechar, o clique avisa (achar ambientes a cada mudança pesa)
        tem.update(ha_parede=paredes >= 1, ha_ambiente=paredes >= 3)
        for chave, regras in _REGRAS.items():
            acao = j.acoes[chave]
            falta = next((r for r in regras if not tem[r]), None)
            acao.setEnabled(falta is None)
            base = acao.property("dica") or acao.text()
            acao.setToolTip(base if falta is None else f"{base} — {PRECISA[falta]}")
        v = self._vista()
        if v is None:
            return
        em_3d = v.tipo in vistas.EM_3D
        valores = {"canto": canto_da_vista(v),
                   "paredes": vistas.opcao(v, "paredes"), "ocultas": vistas.opcao(v, "ocultas"), "detalhe": v.detalhe}
        for nome, valor in valores.items():
            campo = self.campos[nome]
            campo.setCurrentIndex(max(campo.findData(valor), 0))
        for nome in _NUMEROS:
            self.campos[nome].setText(numero(vistas.opcao(v, nome)))
        for nome in ("canto", "giro", "paredes", "inclinacao"):
            self.campos[nome].setEnabled(em_3d)
        self.campos["abertura"].setEnabled(v.tipo == "perspectiva")
        self.campos["corte"].setEnabled(em_3d and vistas.opcao(v, "paredes") == "cortadas")
        self.campos["ocultas"].setEnabled(em_3d and vistas.opcao(v, "paredes") != "transparentes")
