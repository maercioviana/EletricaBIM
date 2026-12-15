# SPDX-License-Identifier: GPL-3.0-or-later
"""Base dos painéis de propriedades que são refeitos a cada mudança (prancha, janela e vista)."""
from __future__ import annotations

from PySide6.QtWidgets import QApplication, QCheckBox, QComboBox, QFormLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QWidget

from ..modelo import pranchas as pr


def numero(v) -> str:
    return f"{round(float(v), 2):g}".replace(".", ",")


def ler_numero(texto) -> float:
    try:
        return float(texto.strip().replace(",", "."))
    except ValueError as e:
        raise pr.ErroPrancha(f"Número inválido: «{texto.strip()}».") from e


class Formulario(QScrollArea):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.campos: dict = {}
        self.avisos = QLabel("")
        self._geracao = 0                 # o painel é refeito a cada mudança; sinais do anterior não valem
        self.setWidgetResizable(True)

    # -- montagem (quem herda preenche) --
    def _preencher(self) -> list:
        """Monta os campos em ``self._form``. Devolve os avisos a mostrar; None: não há o que mostrar."""
        return None

    def _com_foco(self):
        """A chave do campo em que o teclado está: o painel é refeito e o foco volta para ele."""
        foco = QApplication.focusWidget()
        return next((k for k, w in self.campos.items()
                     if foco is not None and (w is foco or w.isAncestorOf(foco))), None)

    def atualizar(self):
        self._geracao += 1
        foco = self._com_foco()
        velho = self.takeWidget()
        if velho is not None:
            velho.hide()
            velho.deleteLater()
        self.campos = {}
        corpo = QWidget()
        self._form = QFormLayout(corpo)
        lista = self._preencher()
        if lista is None:
            corpo.deleteLater()
            return
        self.avisos = QLabel("\n".join(f"• {a.texto}" for a in lista) or "Nenhum aviso.")
        self.avisos.setWordWrap(True)
        self.avisos.setStyleSheet("color:#92400e")
        self._form.addRow(self.avisos)
        self.setWidget(corpo)
        if foco in self.campos:
            self.campos[foco].setFocus()

    def confirmar_pendente(self):
        """Aplica o campo que está sendo digitado, antes de trocar de tela, salvar ou exportar: o painel é refeito
        e o texto se perderia sem aviso."""
        for campo in list(self.campos.values()):
            edicao = campo.lineEdit() if isinstance(campo, QComboBox) else campo
            if isinstance(edicao, QLineEdit) and edicao.isModified():
                edicao.setModified(False)
                edicao.editingFinished.emit()
                return                                   # aplicar refaz o painel; os outros campos já saíram

    # -- peças --
    def _titulo(self, texto):
        rotulo = QLabel(texto)
        rotulo.setStyleSheet("font-weight:600")
        rotulo.setWordWrap(True)
        self._form.addRow(rotulo)

    def _sinal(self, sinal, fazer):
        geracao = self._geracao
        sinal.connect(lambda *args: self._tratar(geracao, fazer, args))

    def _tratar(self, geracao, fazer, args):
        if geracao != self._geracao:
            return
        try:
            fazer(*args)
        except pr.ErroPrancha as e:
            self.janela.mensagem.setText(str(e))
            self.atualizar()                        # o campo volta ao que vale

    def _linha(self, chave, rotulo, texto, ao_terminar, dica=""):
        campo = QLineEdit(texto)
        campo.setPlaceholderText(dica)
        self._sinal(campo.editingFinished, lambda: ao_terminar(campo.text()))
        self.campos[chave] = campo
        self._form.addRow(rotulo, campo)
        return campo

    def _escolha(self, chave, rotulo, opcoes, atual, ao_escolher):
        """``opcoes``: [(texto, valor)]."""
        campo = QComboBox()
        for texto, valor in opcoes:
            campo.addItem(texto, valor)
        campo.setCurrentIndex(max(campo.findData(atual), 0))
        self._sinal(campo.activated, lambda i: ao_escolher(campo.itemData(i)))
        self.campos[chave] = campo
        self._form.addRow(rotulo, campo)
        return campo

    def _marca(self, chave, rotulo, marcada, ao_mudar):
        campo = QCheckBox(rotulo)
        campo.setChecked(marcada)
        self._sinal(campo.toggled, ao_mudar)          # «clicked» não entrega o valor a esta ligação
        self.campos[chave] = campo
        self._form.addRow(campo)
        return campo

    def _botao(self, chave, rotulo, fazer):
        campo = QPushButton(rotulo)
        self._sinal(campo.clicked, lambda *_: fazer())
        self.campos[chave] = campo
        self._form.addRow(campo)
