# SPDX-License-Identifier: GPL-3.0-or-later
"""Janela «Demanda e documentos»: demanda da entrada pela Light, quadro de cargas e unifilar, com exportação."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
                               QVBoxLayout, QWidget)

from ..arquivos import pdf, planilha
from ..calculo import demanda_light as dl
from ..calculo import quadro_cargas
from ..calculo.circuitos import ErroCalculo
from ..desenho import documentos, pintor_qt
from ..modelo import eletrico as el
from .papel import Papel

FORMATOS = {"pdf": "PDF (*.pdf)", "xlsx": "Planilha do Excel (*.xlsx)", "csv": "Planilha CSV (*.csv)"}


class _Paginas(QWidget):
    """Uma folha por vez, com zoom na roda do mouse."""

    def __init__(self, janela):
        super().__init__()
        self.folhas, self.atual = [], 0
        self.papel = Papel(janela)
        self.papel._montar = lambda: self.folhas[self.atual] if self.folhas else None
        v, barra = QVBoxLayout(self), QHBoxLayout()
        v.setContentsMargins(0, 0, 0, 0)
        self.rotulo = QLabel("")
        for texto, passo in (("◀ Anterior", -1), ("Próxima ▶", 1)):
            b = QPushButton(texto)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, passo=passo: self.ir(self.atual + passo))
            barra.addWidget(b)
        barra.addWidget(self.rotulo, 1)
        v.addLayout(barra)
        v.addWidget(self.papel, 1)

    def mostrar(self, folhas):
        self.folhas = folhas
        self.ir(self.atual)

    def ir(self, k):
        self.atual = min(max(k, 0), max(len(self.folhas) - 1, 0))
        self.rotulo.setText(f"Folha {self.atual + 1} de {len(self.folhas)}" if self.folhas else "Nada para mostrar.")
        self.papel.preparar()


class DialogoDocumentos(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.janela, self.documento, self._montando = janela, None, False
        self.setWindowTitle("Demanda da entrada, quadro de cargas e unifilar")
        self.resize(1080, 620)
        v = QVBoxLayout(self)
        self.abas = QTabWidget()
        self.cargas, self.diagrama = _Paginas(janela), _Paginas(janela)
        self.abas.addTab(self._criar_demanda(), "Demanda da entrada (Light)")
        self.abas.addTab(self.cargas, "Quadro de cargas")
        self.abas.addTab(self.diagrama, "Unifilar")
        v.addWidget(self.abas, 1)
        self.recado = QLabel("")
        self.recado.setWordWrap(True)
        v.addWidget(self.recado)
        barra = QHBoxLayout()
        self.botoes = []
        for texto, formato in (("Exportar PDF (quadro e unifilar)…", "pdf"), ("Quadro de cargas em Excel…", "xlsx"),
                               ("Quadro de cargas em CSV…", "csv")):
            b = QPushButton(texto)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, formato=formato: self.exportar(formato))
            self.botoes.append(b)
            barra.addWidget(b)
        barra.addStretch(1)
        fechar = QPushButton("Fechar")
        fechar.setAutoDefault(False)
        fechar.clicked.connect(self.accept)
        barra.addWidget(fechar)
        v.addLayout(barra)
        self.atualizar()

    # -- demanda --
    def _criar_demanda(self):
        pagina = QWidget()
        h = QHBoxLayout(pagina)
        esquerda = QWidget()
        form = QFormLayout(esquerda)
        self.atividade = QComboBox()
        self.atividade.addItems(list(dl.ATIVIDADES))
        self.atividade.currentTextChanged.connect(lambda t: self.definir(atividade=t))
        self.area = QLineEdit()
        self.area.setPlaceholderText("vazio = soma dos ambientes desenhados")
        self.area.editingFinished.connect(self._area_mudou)
        form.addRow("Atividade", self.atividade)
        form.addRow("Área útil (m²)", self.area)
        ajuda = QLabel("Diga o que cada circuito alimenta. Cada ponto do circuito conta como um aparelho. Sem classe, "
                       "a carga específica entra inteira.")
        ajuda.setWordWrap(True)
        form.addRow(ajuda)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Circuito", "Tipo", "Carga (VA)", "Classe para a Light"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(3, QHeaderView.Stretch)
        form.addRow(self.tabela)
        self.conta = QPlainTextEdit()
        self.conta.setReadOnly(True)
        h.addWidget(esquerda, 1)
        h.addWidget(self.conta, 1)
        return pagina

    def _dados(self) -> dict:
        d = self.janela.doc.projeto.demanda.get("light")
        return dict(d) if isinstance(d, dict) else {}

    def definir(self, **campos):
        if self._montando:
            return
        novo = {"atividade": dl.PADRAO, "area": 0.0, **self._dados(), **campos}
        self.janela.aplicar("Demanda da entrada", lambda p: el.definir_demanda(p, light=novo))
        self.atualizar()

    def _area_mudou(self):
        if self._montando or not self.area.isModified():
            return
        self.area.setModified(False)
        try:
            valor = float(self.area.text().strip().replace(",", ".") or 0)
            if not 0 <= valor <= 1e6:
                raise ValueError
        except ValueError:
            self.atualizar()
            self.recado.setText("Área inválida: digite um número em m², de 0 a 1 000 000.")
            return
        self.definir(area=valor)

    def classificar(self, nome, classe):
        if self._montando:
            return

        def fn(p):
            el.alterar_circuito(p, nome, classe_carga=classe)
            if not p.demanda.get("light"):                    # classificar já põe a demanda nos documentos
                el.definir_demanda(p, light={"atividade": dl.PADRAO, "area": 0.0})
        self.janela.aplicar("Classe de carga", fn)
        self.atualizar()

    def _preencher_demanda(self):
        p, cat, d = self.janela.doc.projeto, self.janela.catalogo, self._dados()
        self._montando = True
        self.atividade.setCurrentText(d.get("atividade") or dl.PADRAO)
        area = d.get("area") or 0
        self.area.setText(f"{area:g}".replace(".", ",") if area else "")
        circuitos = sorted(p.circuitos, key=lambda c: el.ordem(c.nome))
        self.tabela.setRowCount(len(circuitos))
        for r, c in enumerate(circuitos):
            va = sum(float(e.params.get("potencia", 0)) for e in el.pontos_de(p, cat, c.nome))
            for k, texto in enumerate((c.nome, c.tipo, f"{va:.0f}")):
                self.tabela.setItem(r, k, QTableWidgetItem(texto))
            escolha = QComboBox()
            for opcao in dl.OPCOES:
                vazio = "(escolha)" if c.tipo == "TUE" else f"{dl.GERAL} (automático)"
                escolha.addItem(opcao or vazio, opcao)
            escolha.setCurrentIndex(max(escolha.findData(c.classe_carga), 0))
            escolha.activated.connect(lambda i, nome=c.nome, w=escolha: self.classificar(nome, w.itemData(i)))
            antiga = self.tabela.cellWidget(r, 3)
            if antiga is not None:
                antiga.hide()                                  # o Qt só a apaga depois, e ela sobraria na tela
            self.tabela.setCellWidget(r, 3, escolha)
        self._montando = False
        try:
            self.conta.setPlainText("\n".join(dl.texto(dl.do_projeto(p, cat))))
        except ErroCalculo as e:
            self.conta.setPlainText(str(e))

    # -- documentos --
    def atualizar(self):
        self._preencher_demanda()
        self.recado.setText("")
        try:
            self.documento = quadro_cargas.montar(self.janela.doc.projeto, self.janela.catalogo)
        except ErroCalculo as e:
            self.documento = None
            self.recado.setText(f"Não foi possível calcular o projeto: {e}")
        if self.documento is not None and not self.documento.quadros:
            self.documento = None
            self.recado.setText("Não há quadro nem circuito: lance o quadro e crie os circuitos.")
        d = self.documento
        self.cargas.mostrar(documentos.quadro_de_cargas(d, pintor_qt.medir) if d else [])
        self.diagrama.mostrar(documentos.unifilar(d, pintor_qt.medir) if d else [])
        for b in self.botoes:
            b.setEnabled(d is not None)

    def exportar(self, formato):
        if self.documento is None:
            return
        j = self.janela
        nome = re.sub(r'[\\/:*?"<>|]', "-", j.doc.projeto.nome).strip() or "projeto"
        sufixo = "quadro de cargas e unifilar" if formato == "pdf" else "quadro de cargas"
        caminho = j.perguntar_salvar("Exportar", f"{nome} - {sufixo}.{formato}", FORMATOS[formato])
        if not caminho:
            return
        try:
            if formato == "pdf":
                pdf.exportar(self.cargas.folhas + self.diagrama.folhas, {}, caminho)
            elif formato == "xlsx":
                planilha.exportar_cargas(self.documento, caminho)
            else:
                Path(caminho).write_text(planilha.csv_cargas(self.documento), encoding="utf-8-sig")
        except (OSError, pdf.ErroPdf, planilha.ErroPlanilha) as e:
            self.recado.setText(f"Não foi possível gravar: {e}")
            return
        self.recado.setText(f"Exportado para {caminho}")
