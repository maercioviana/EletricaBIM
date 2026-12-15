# SPDX-License-Identifier: GPL-3.0-or-later
"""A paleta de ferramentas: busca, abas, grupos que abrem e fecham, favoritos, recentes e itens do usuário."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QSize, Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QFrame, QLabel, QLineEdit, QListView, QListWidget,
                               QListWidgetItem, QMenu, QScrollArea, QStackedWidget, QTabWidget, QToolButton,
                               QToolTip, QVBoxLayout, QWidget)

from ..desenho import simbolos
from ..materiais import pontos
from ..modelo.paleta import ErroPaleta
from ..modelo.projeto import Elemento, Projeto
from . import icones

CELULA = QSize(92, 88)
DE_TOMADA = {"Geladeira": "GEL", "Lavadora": "LAV", "Lava-louça": "LL", "Micro-ondas": "MO", "Forno elétrico": "FO"}


def selo(item) -> str:
    """Marca curta sobre o ícone, para distinguir variações de mesmo símbolo."""
    p = item.params
    if item.tipo == "ponto_forca":
        return simbolos.SIGLAS_DE_APARELHO.get(p.get("aparelho"), "")
    if item.tipo.startswith("tomada"):
        if item.nome in DE_TOMADA:
            return DE_TOMADA[item.nome]
        partes = []
        if p.get("postos", 1) > 1:
            partes.append(f"{p['postos']}x")
        if p.get("modulo") == "20 A":
            partes.append("20A")
        if p.get("acessorio") == "USB":
            partes.append("USB")
        if p.get("caixa") == "4x4":
            partes.append("4x4")
        return " ".join(partes)
    if item.tipo in ("interruptor", "interruptor_tomada"):
        funcao = {"Paralelo": "P", "Intermediário": "I", "Dimmer": "D"}.get(p.get("funcao"), "")
        teclas = p.get("teclas", 1)
        return (f"{teclas}" if teclas > 1 else "") + funcao
    if item.tipo == "sensor_presenca_teto":
        return "teto"
    return ""


class _Grade(QListWidget):
    """Itens em grade, com a altura do conteúdo: quem rola é a aba inteira."""

    def __init__(self, dica):
        super().__init__()
        self._dica = dica                     # calculada só quando o mouse para sobre o item
        self.setViewMode(QListView.IconMode)
        self.setIconSize(QSize(40, 40))
        self.setGridSize(CELULA)
        self.setResizeMode(QListView.Adjust)
        self.setMovement(QListView.Static)
        self.setWordWrap(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setSelectionMode(QAbstractItemView.NoSelection)
        self.setContextMenuPolicy(Qt.CustomContextMenu)

    def viewportEvent(self, ev):
        if ev.type() == QEvent.ToolTip:
            celula = self.itemAt(ev.pos())
            if celula is None:
                QToolTip.hideText()
            else:
                QToolTip.showText(ev.globalPos(), self._dica(celula.data(Qt.UserRole)), self)
            return True
        return super().viewportEvent(ev)

    def ajustar(self):
        """Altura até o fim do último item, depois de a grade se arrumar na largura atual."""
        if not self.count():
            self.setFixedHeight(0)
            return
        self.doItemsLayout()
        fim = max(self.visualItemRect(self.item(i)).bottom() for i in range(self.count()))
        altura = fim + self.verticalOffset() + 6
        if altura != self.height():
            self.setFixedHeight(altura)

    def resizeEvent(self, ev):
        super().resizeEvent(ev)
        self.ajustar()

    def wheelEvent(self, ev):
        ev.ignore()                                  # a roda rola a aba


class _Busca(QLineEdit):
    def event(self, ev):
        if ev.type() == QEvent.ShortcutOverride and ev.key() == Qt.Key_Escape and self.text():
            ev.accept()                              # o Esc limpa a busca antes de valer para a planta
            return True
        return super().event(ev)

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(ev)


class PaletaTela(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self._fechados: set = set()                 # (aba, grupo) fechados nesta sessão
        self._grades: dict = {}                     # aba -> [(título, grade)] das abas já montadas
        self._icones: dict = {}                     # (símbolo, opções, selo) -> ícone já desenhado
        self._velha = False                         # os recentes mudaram; remonta quando a vista mudar
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 2, 0, 0)
        v.setSpacing(2)
        self.busca = _Busca(placeholderText="Buscar em todas as abas…")
        self.busca.setClearButtonEnabled(True)
        self.busca.textChanged.connect(lambda _: self._buscar())
        self.busca.returnPressed.connect(self._lancar_primeiro)
        v.addWidget(self.busca)
        self.paginas = QStackedWidget()
        self.guias = QTabWidget()
        self.guias.setTabPosition(QTabWidget.West)
        self.guias.currentChanged.connect(lambda _: self._trocou_de_aba())
        self.paginas.addWidget(self.guias)
        resultados = QWidget()
        r = QVBoxLayout(resultados)
        r.setContentsMargins(0, 0, 0, 0)
        self.vazio = QLabel("Nada encontrado.")
        self.vazio.setAlignment(Qt.AlignCenter)
        self.resultados = self._nova_grade()
        r.addWidget(self.vazio)
        r.addWidget(self.resultados)
        r.addStretch(1)
        rolagem = QScrollArea()
        rolagem.setWidgetResizable(True)
        rolagem.setFrameShape(QFrame.NoFrame)
        rolagem.setWidget(resultados)
        self.paginas.addWidget(rolagem)
        v.addWidget(self.paginas)
        self.atualizar()

    @property
    def modelo(self):
        return self.janela.paleta

    # -- montagem --
    def abas(self) -> list:
        return [self.guias.tabText(i) for i in range(self.guias.count())]

    def _nova_grade(self):
        grade = _Grade(self.dica)
        grade.itemClicked.connect(lambda i: self.clicar(i.data(Qt.UserRole)))
        grade.customContextMenuRequested.connect(lambda pos, g=grade: self._menu(g, pos))
        return grade

    def dica(self, ident) -> str:
        item = self.modelo.item(ident)
        cat = self.janela.catalogo
        ficha = cat[item.tipo]
        p = Projeto.novo()
        p.elementos.append(Elemento("dica", item.tipo, p.pavimentos[0].id, 0.0, 0.0,
                                    params=cat.normalizar(item.tipo, item.params)))
        pecas = [f"• {int(x.quantidade) if x.quantidade == int(x.quantidade) else x.quantidade} × {x.descricao}"
                 for x in pontos.levantar(p, cat, self.janela.cadastro)]
        return "\n".join([item.nome, ficha.get("descricao", ""), "", "Peças por ponto:", *pecas])

    def _por_item(self, grade, item):
        cat = self.janela.catalogo
        simbolo, opcoes, marca = cat[item.tipo]["simbolo"], cat.normalizar(item.tipo, item.params), selo(item)
        chave = (simbolo, tuple(sorted((k, str(v)) for k, v in opcoes.items())), marca)
        if chave not in self._icones:
            self._icones[chave] = icones.icone_elemento(simbolo, opcoes, selo=marca)
        celula = QListWidgetItem(self._icones[chave], item.nome)
        celula.setData(Qt.UserRole, item.id)
        celula.setSizeHint(CELULA)
        grade.addItem(celula)

    def abas_montadas(self) -> list:
        return list(self._grades)

    def _montar_aberta(self):
        """Só a aba que está à vista é montada; as outras, quando forem abertas."""
        i = self.guias.currentIndex()
        if i < 0:
            return
        aba, rolagem = self.guias.tabText(i), self.guias.widget(i)
        if aba not in self._grades:
            rolagem.setWidget(self._pagina(aba))

    def _trocou_de_aba(self):
        self._montar_aberta()
        self._remontar_se_velha()

    def _remontar_se_velha(self):
        if self._velha:                              # fora do sinal: remontar apaga a aba que o emitiu
            QTimer.singleShot(0, self, lambda: self._velha and self.atualizar())

    def _pagina(self, aba):
        corpo = QWidget()
        v = QVBoxLayout(corpo)
        v.setContentsMargins(2, 2, 2, 2)
        v.setSpacing(0)
        secoes = [(t, itens) for t, itens in (("Favoritos", self.modelo.favoritos()),
                                              ("Recentes", self.modelo.recentes())) if itens]
        grades = []
        for titulo, itens in secoes + self.modelo.grupos(aba):
            aberto = (aba, titulo) not in self._fechados
            cabecalho = QToolButton()
            cabecalho.setText(titulo)
            cabecalho.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            cabecalho.setArrowType(Qt.DownArrow if aberto else Qt.RightArrow)
            cabecalho.setAutoRaise(True)
            cabecalho.setStyleSheet("QToolButton{font-weight:600;color:#374151}")
            cabecalho.clicked.connect(lambda _=False, a=aba, t=titulo: QTimer.singleShot(
                0, self, lambda: self.alternar_grupo(a, t)))
            v.addWidget(cabecalho)
            grade = self._nova_grade()
            for item in itens:
                self._por_item(grade, item)
            grade.setVisible(aberto)
            v.addWidget(grade)
            grades.append((titulo, grade))
        v.addStretch(1)
        self._grades[aba] = grades
        return corpo

    def atualizar(self):
        """Remonta as abas, mantendo a aba aberta e a posição da rolagem."""
        self._velha = False
        atual = self.guias.tabText(self.guias.currentIndex()) if self.guias.count() else None
        rolado = self.guias.currentWidget().verticalScrollBar().value() if self.guias.count() else 0
        antigas = [self.guias.widget(i) for i in range(self.guias.count())]
        self.guias.blockSignals(True)
        self.guias.clear()
        for w in antigas:
            w.deleteLater()
        self._grades = {}
        for aba in self.modelo.abas():
            rolagem = QScrollArea()
            rolagem.setWidgetResizable(True)
            rolagem.setFrameShape(QFrame.NoFrame)
            rolagem.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            self.guias.addTab(rolagem, aba)
        if atual in self.abas():
            self.guias.setCurrentIndex(self.abas().index(atual))
        self.guias.blockSignals(False)
        self._montar_aberta()
        if atual in self.abas():
            self.guias.currentWidget().verticalScrollBar().setValue(rolado)
        self._buscar()

    def alternar_grupo(self, aba, titulo):
        chave = (aba, titulo)
        self._fechados.symmetric_difference_update({chave})
        for nome, grade in self._grades.get(aba, []):
            if nome == titulo:
                grade.setVisible(chave not in self._fechados)
                cabecalho = grade.parentWidget().layout().itemAt(
                    grade.parentWidget().layout().indexOf(grade) - 1).widget()
                cabecalho.setArrowType(Qt.RightArrow if chave in self._fechados else Qt.DownArrow)

    def abrir_aba(self, nome):
        self.busca.clear()
        if nome in self.abas():
            self.guias.setCurrentIndex(self.abas().index(nome))
            self._montar_aberta()

    # -- busca --
    def _buscar(self):
        texto = self.busca.text()
        if not texto.strip():
            if self.paginas.currentIndex() == 1:
                self._remontar_se_velha()
            self.paginas.setCurrentIndex(0)
            return
        self.resultados.clear()
        for item in self.modelo.buscar(texto):
            self._por_item(self.resultados, item)
        self.vazio.setVisible(self.resultados.count() == 0)
        self.resultados.setVisible(self.resultados.count() > 0)
        self.paginas.setCurrentIndex(1)
        self.resultados.ajustar()

    def _lancar_primeiro(self):
        if self.busca.text().strip() and self.resultados.count():
            self.clicar(self.resultados.item(0).data(Qt.UserRole))

    # -- consulta --
    def _grades_atuais(self) -> list:
        if self.paginas.currentIndex() == 1:
            return [("", self.resultados)]
        aba = self.guias.tabText(self.guias.currentIndex())
        return self._grades.get(aba, [])

    def grades_da_aba(self) -> list:
        return [g for _, g in self._grades_atuais() if not g.isHidden() and g.count()]

    def titulos_da_aba(self) -> list:
        return [t for t, _ in self._grades_atuais()]

    def itens_visiveis(self) -> list:
        return [g.item(i).data(Qt.UserRole) for g in self.grades_da_aba() for i in range(g.count())]

    def achar(self, ident):
        """(grade, linha) do item na aba aberta (o último lugar em que ele aparece, no grupo dele)."""
        achado = None
        for grade in self.grades_da_aba():
            for i in range(grade.count()):
                if grade.item(i).data(Qt.UserRole) == ident:
                    achado = grade, i
        return achado

    # -- ações --
    def clicar(self, ident):
        item = self.modelo.item(ident)
        if item is None:
            return
        self.janela.lancar(item.tipo, item.params)
        self.modelo.recarregar()
        self.modelo.usar(ident)
        try:
            self.modelo.gravar()
        except ErroPaleta as e:
            self.janela.mensagem.setToolTip(str(e))      # usar um item não pode abrir uma janela de erro
        self._velha = True                # remontar agora faria os itens saltarem debaixo do mouse

    def _mudar(self, fazer) -> bool:
        """Aplica uma mudança nas preferências; se não gravar, volta atrás e avisa."""
        self.modelo.recarregar()
        antes = self.modelo.estado()
        try:
            fazer()
            self.modelo.gravar()
        except ErroPaleta as e:
            self.modelo.voltar(antes)
            self.janela.mostrar_erro(str(e))
            return False
        self.atualizar()
        return True

    def alternar_favorito(self, ident):
        self._mudar(lambda: self.modelo.alternar_favorito(ident))

    def remover(self, ident):
        self._mudar(lambda: self.modelo.remover_item(ident))

    def salvar_item(self, nome, tipo, params) -> bool:
        return self._mudar(lambda: self.modelo.salvar_item(nome, tipo, params))

    def _menu(self, grade, pos):
        celula = grade.itemAt(pos)
        if celula is None:
            return
        ident = celula.data(Qt.UserRole)
        item = self.modelo.item(ident)
        self.modelo.recarregar()                         # o texto do menu vale para o que está gravado
        if item is None:
            return
        menu = QMenu(self)
        favorito = menu.addAction("Tirar dos favoritos" if self.modelo.e_favorito(ident) else "Pôr nos favoritos")
        remover = menu.addAction("Remover o meu item") if item.do_usuario else None
        escolhida = menu.exec(grade.viewport().mapToGlobal(pos))
        if escolhida is favorito:
            QTimer.singleShot(0, self, lambda: self.alternar_favorito(ident))
        elif remover is not None and escolhida is remover:
            if self.janela.perguntar_confirmacao("Remover item", f"Remover «{item.nome}» da sua paleta?"):
                QTimer.singleShot(0, self, lambda: self.remover(ident))
