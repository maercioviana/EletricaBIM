# SPDX-License-Identifier: GPL-3.0-or-later
"""Aba Materiais: o painel da lista, o cadastro de peças com as composições e as regras do projeto.

Toda mudança no cadastro é gravada na hora; se a gravação falhar, a tela volta ao que estava, para não parecer
que ficou salvo o que não ficou."""
from __future__ import annotations

import math
import re
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from ..arquivos import planilha
from ..materiais import lista as listagem
from ..materiais.cadastro import GRUPOS, UNIDADES, ErroCadastro, Peca, ler_preco
from ..materiais.cadastro import _conferir_peca

COLUNAS_LISTA = ["Grupo", "Peça", "Código", "Quantidade", "Unidade", "Origem", "Preço unitário", "Preço total"]
COLUNAS_CADASTRO = ["Identificador", "Grupo", "Descrição", "Unidade", "Código", "Preço", "Situação"]
CAMPOS_EDITAVEIS = {"Descrição": "descricao", "Código": "codigo", "Preço": "preco"}
COLUNAS_COMPOSICAO = ["Peça", "Quantidade", "Multiplica pela opção", "Só quando"]
ROTULOS_DAS_BASES = dict(listagem.NOMES_DAS_BASES)
FILTRO_XLSX = "Planilha do Excel (*.xlsx)"


def _tabela(colunas, editavel=False):
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.verticalHeader().setDefaultSectionSize(max(22, t.fontMetrics().height() + 6))
    t.setEditTriggers(QAbstractItemView.AllEditTriggers if editavel else QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.setSelectionMode(QAbstractItemView.SingleSelection)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    t.horizontalHeader().setStretchLastSection(True)
    return t


def _celula(texto, editavel=False):
    i = QTableWidgetItem(str(texto))
    if not editavel:
        i.setFlags(i.flags() & ~Qt.ItemIsEditable)
    return i


def _botao(rotulo, fn):
    b = QPushButton(rotulo)
    b.setAutoDefault(False)                     # Enter numa célula não aperta um botão
    b.clicked.connect(lambda _=False: fn())
    return b


def _dinheiro(v) -> str:
    return "" if v is None else planilha.dinheiro(v)


def _numero(v) -> str:
    return "" if v is None else f"{v:g}".replace(".", ",")


def _ler_numero(texto, o_que) -> float:
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError as e:
        raise ErroCadastro(f"{o_que} ilegível: «{texto}».") from e
    if not math.isfinite(v):
        raise ErroCadastro(f"{o_que} ilegível: «{texto}».")
    return int(v) if v == int(v) else v


def alterar_cadastro(janela, fn) -> bool:
    """Aplica ``fn(cadastro)`` e grava; em qualquer erro o cadastro volta ao que era."""
    cad = janela.cadastro
    cad.recarregar()                    # outra janela do programa pode ter gravado
    antes = cad.estado()
    try:
        fn(cad)
        cad.gravar()
    except ErroCadastro as e:
        cad.voltar(antes)
        janela.mostrar_erro(str(e))
        return False
    janela.atualizar_materiais()
    janela.vista_prancha.atualizar()            # a tabela de orçamento da prancha usa os preços do cadastro
    return True


class PainelMateriais(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.lista = None
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        topo = QHBoxLayout()
        self.avisos = QPlainTextEdit()
        self.avisos.setReadOnly(True)
        self.avisos.setMaximumHeight(64)
        topo.addWidget(self.avisos, 1)
        botoes = QVBoxLayout()
        botoes.addWidget(_botao("Exportar XLSX…", lambda: self.exportar("xlsx")))
        botoes.addWidget(_botao("Exportar CSV…", lambda: self.exportar("csv")))
        topo.addLayout(botoes)
        v.addLayout(topo)
        self.tabela = _tabela(COLUNAS_LISTA)
        self.tabela.horizontalHeader().setStretchLastSection(False)
        self.tabela.itemClicked.connect(                 # adiado: trocar de pavimento reconstrói o painel
            lambda i: QTimer.singleShot(0, self, lambda linha=i.row(): self.ir_para(linha)))
        v.addWidget(self.tabela, 1)
        self.rodape = QLabel("")
        self.rodape.setWordWrap(True)
        v.addWidget(self.rodape)

    def atualizar(self):
        j = self.janela
        self.lista = listagem.levantar(j.doc.projeto, j.catalogo, j.cadastro)
        self.tabela.setRowCount(len(self.lista.itens))
        for r, i in enumerate(self.lista.itens):
            textos = [i.grupo, i.descricao, i.codigo, _numero(i.quantidade), i.unidade, i.origem, _dinheiro(i.preco),
                      _dinheiro(i.total)]
            dica = "\n".join(x for x in (i.peca, i.observacao,
                                         "Clique para ver os pontos na planta." if i.elementos else "") if x)
            for c, texto in enumerate(textos):
                celula = _celula(texto)
                celula.setToolTip(dica)
                self.tabela.setItem(r, c, celula)
        self.tabela.resizeColumnsToContents()
        self.tabela.setColumnWidth(1, min(self.tabela.columnWidth(1), 460))
        self.avisos.setPlainText("\n".join(self.lista.avisos) or "Sem avisos.")
        self.rodape.setText(planilha.rodape(self.lista))

    def ir_para(self, linha):
        if self.lista is None or not 0 <= linha < len(self.lista.itens):
            return
        p = self.janela.doc.projeto
        ids = [i for i in self.lista.itens[linha].elementos if p.item(i) is not None]
        if not ids:
            self.janela.mensagem.setText("Esta linha não vem de pontos da planta: não há o que selecionar.")
            return
        pav = p.pav_do_item(p.item(ids[0]))
        self.janela.ativar_pavimento(pav)
        self.janela.vista.selecionar_ferramenta()
        aqui = [i for i in ids if p.pav_do_item(p.item(i)) == pav]
        self.janela.vista.selecionar(aqui)
        if len(aqui) < len(ids):
            self.janela.mensagem.setText(f"{len(ids) - len(aqui)} ponto(s) desta linha estão em outro pavimento.")

    def exportar(self, formato):
        self.atualizar()
        j = self.janela
        nome = re.sub(r'[\\/:*?"<>|]', "-", j.doc.projeto.nome).strip() or "projeto"
        filtro = FILTRO_XLSX if formato == "xlsx" else "Planilha CSV (*.csv)"
        caminho = j.perguntar_salvar("Exportar lista de materiais", f"{nome} - materiais.{formato}", filtro)
        if not caminho:
            return
        try:
            if formato == "xlsx":
                planilha.exportar_lista(self.lista, j.doc.projeto, caminho)
            else:
                Path(caminho).write_text(planilha.csv_lista(self.lista, j.doc.projeto), encoding="utf-8-sig")
        except (OSError, planilha.ErroPlanilha) as e:
            j.mostrar_erro(f"Não foi possível gravar a lista: {e}")
            return
        j.mensagem.setText(f"Lista de materiais exportada para {caminho}")


class DialogoNovaPeca(QDialog):
    def __init__(self, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Nova peça")
        form = QFormLayout(self)
        self.ident = QLineEdit(placeholderText="ex.: fita_isolante (não muda depois)")
        self.grupo = QComboBox()
        self.grupo.addItems(GRUPOS)
        self.grupo.setCurrentText("Acessórios")
        self.descricao = QLineEdit()
        self.unidade = QComboBox()
        self.unidade.addItems(UNIDADES)
        self.codigo = QLineEdit()
        self.preco = QLineEdit(placeholderText="vazio: sem preço")
        for rotulo, w in (("Identificador", self.ident), ("Grupo", self.grupo), ("Descrição", self.descricao),
                          ("Unidade", self.unidade), ("Código", self.codigo), ("Preço", self.preco)):
            form.addRow(rotulo, w)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        self.erro = QLabel("")
        self.erro.setWordWrap(True)
        self.erro.setStyleSheet("color:#b91c1c")
        form.addRow(self.erro)
        form.addRow(botoes)
        self.setMinimumWidth(460)

    def accept(self):
        """Com erro a janela fica aberta, com o que foi digitado."""
        try:
            peca = self.valores()
            cad = getattr(self.parent(), "cadastro", None) or getattr(getattr(self.parent(), "janela", None),
                                                                      "cadastro", None)
            if cad is not None and cad.peca(peca.id) is not None:
                raise ErroCadastro(f"Já existe uma peça com o identificador «{peca.id}».")
            _conferir_peca(peca)
        except ErroCadastro as e:
            self.erro.setText(str(e))
            return
        super().accept()

    def valores(self) -> Peca:
        return Peca(self.ident.text().strip(), self.grupo.currentText(), self.descricao.text().strip(),
                    self.unidade.currentText(), self.codigo.text().strip(), ler_preco(self.preco.text()))


class DialogoCadastro(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle("Cadastro de peças")
        self.resize(1100, 640)
        v = QVBoxLayout(self)
        abas = QTabWidget()
        abas.addTab(self._aba_pecas(), "Peças")
        abas.addTab(self._aba_composicoes(), "Composições por ponto")
        v.addWidget(abas)
        fechar = QDialogButtonBox()
        fechar.addButton("Fechar", QDialogButtonBox.RejectRole)
        fechar.rejected.connect(self.reject)
        v.addWidget(fechar)
        self._preencher_pecas()
        self._carregar_composicao()

    def reject(self):
        if self._pode_descartar():
            super().reject()

    # -- peças --
    def _aba_pecas(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self.filtro = QLineEdit(placeholderText="Filtrar por identificador, grupo, descrição ou código")
        self.filtro.textChanged.connect(lambda _: self._filtrar())
        v.addWidget(self.filtro)
        self.pecas = _tabela(COLUNAS_CADASTRO, editavel=True)
        self.pecas.itemChanged.connect(self._celula_mudou)
        v.addWidget(self.pecas)
        linha = QHBoxLayout()
        for rotulo, fn in (("Nova peça…", self.nova), ("Excluir", self.excluir),
                           ("Restaurar o de fábrica", self.restaurar), ("Exportar Excel…", self.exportar),
                           ("Importar Excel…", self.importar)):
            linha.addWidget(_botao(rotulo, fn))
        linha.addStretch(1)
        v.addLayout(linha)
        nota = QLabel("Altere descrição, código e preço direto na tabela. As suas mudanças ficam no seu arquivo de "
                      "peças; as de fábrica continuam sendo atualizadas junto com o programa. Cabos, disjuntores, DR "
                      "e eletrodutos usados neste projeto aparecem como «do projeto, sem cadastro»: entram no seu "
                      "cadastro quando você preenche algo neles.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        return w

    def _do_projeto(self) -> list:
        j = self.janela
        return listagem.sem_cadastro(listagem.levantar(j.doc.projeto, j.catalogo, j.cadastro), j.cadastro)

    def _peca(self, ident):
        """A do cadastro ou, se ainda não estiver nele, a que o projeto usa."""
        return self.janela.cadastro.peca(ident) or self._extras.get(ident)

    def _textos(self, peca) -> list:
        cad = self.janela.cadastro
        if cad.peca(peca.id) is None:
            situacao = "do projeto, sem cadastro"
        else:
            situacao = "sua" if not cad.de_fabrica(peca.id) else ("alterada" if cad.mudada(peca.id) else "fábrica")
        return [peca.id, peca.grupo, peca.descricao, peca.unidade, peca.codigo, _dinheiro(peca.preco), situacao]

    def _preencher_pecas(self):
        self._extras = {x.id: x for x in self._do_projeto()}
        todas = sorted(self.janela.cadastro.pecas() + list(self._extras.values()),
                       key=lambda x: GRUPOS.index(x.grupo))
        self.pecas.blockSignals(True)
        self.pecas.setRowCount(len(todas))
        for r, peca in enumerate(todas):
            for c, texto in enumerate(self._textos(peca)):
                self.pecas.setItem(r, c, _celula(texto, COLUNAS_CADASTRO[c] in CAMPOS_EDITAVEIS))
        self.pecas.blockSignals(False)
        self.pecas.resizeColumnsToContents()
        self.pecas.setColumnWidth(2, min(max(self.pecas.columnWidth(2), 300), 440))
        self.pecas.setColumnWidth(4, max(self.pecas.columnWidth(4), 130))
        self.pecas.setColumnWidth(5, max(self.pecas.columnWidth(5), 100))
        self._filtrar()
        self._opcoes_de_peca()

    def _filtrar(self):
        procurado = self.filtro.text().strip().lower()
        for r in range(self.pecas.rowCount()):
            texto = " ".join(self.pecas.item(r, c).text() for c in (0, 1, 2, 4)).lower()
            self.pecas.setRowHidden(r, procurado not in texto)

    def _celula_mudou(self, item):
        coluna = COLUNAS_CADASTRO[item.column()]
        if coluna not in CAMPOS_EDITAVEIS:
            return
        ident = self.pecas.item(item.row(), 0).text()
        texto = item.text().strip()

        def mudar(cad):
            atual = self._peca(ident)
            campos = {k: getattr(atual, k) for k in ("id", "grupo", "descricao", "unidade", "codigo", "preco")}
            campos[CAMPOS_EDITAVEIS[coluna]] = ler_preco(texto) if coluna == "Preço" else texto
            cad.salvar_peca(Peca(**campos))

        alterar_cadastro(self.janela, mudar)
        self.pecas.blockSignals(True)                    # reescreve a linha sem trocar os itens
        for c, valor in enumerate(self._textos(self._peca(ident))):
            self.pecas.item(item.row(), c).setText(valor)
        self.pecas.blockSignals(False)
        self._opcoes_de_peca()

    def peca_selecionada(self):
        r = self.pecas.currentRow()
        return self.pecas.item(r, 0).text() if r >= 0 else None

    def selecionar_peca(self, ident):
        for r in range(self.pecas.rowCount()):
            if self.pecas.item(r, 0).text() == ident:
                self.pecas.setCurrentCell(r, 0)
                self.pecas.scrollToItem(self.pecas.item(r, 0))

    def nova(self):
        try:
            peca = self.janela.perguntar_nova_peca()
        except ErroCadastro as e:
            self.janela.mostrar_erro(str(e))
            return
        if peca is None:
            return

        def criar(cad):
            if cad.peca(peca.id) is not None:
                raise ErroCadastro(f"Já existe uma peça com o identificador «{peca.id}».")
            cad.salvar_peca(peca)

        if alterar_cadastro(self.janela, criar):
            self.filtro.clear()
            self._preencher_pecas()
            self.selecionar_peca(peca.id)

    def excluir(self):
        ident = self.peca_selecionada()
        if ident is None:
            return
        em_uso = {r["peca"] for r in listagem.config(self.janela.doc.projeto)["regras"]}
        cad = self.janela.cadastro
        if cad.peca(ident) is None:
            self.janela.mostrar_erro("Esta peça vem do projeto e ainda não está no seu cadastro: não há o que "
                                     "excluir.")
            return
        if not cad.de_fabrica(ident) and not self.janela.perguntar_confirmacao(
                "Excluir peça", f"Excluir a peça «{cad.peca(ident).descricao}» do seu cadastro?"):
            return
        if alterar_cadastro(self.janela, lambda c: c.excluir_peca(ident, em_uso)):
            self._preencher_pecas()

    def restaurar(self):
        ident = self.peca_selecionada()
        if ident is None:
            return
        cad = self.janela.cadastro
        if not cad.de_fabrica(ident) or not cad.mudada(ident):
            self.janela.mostrar_erro("Só há o que restaurar numa peça de fábrica que você alterou.")
            return
        if self.janela.perguntar_confirmacao("Restaurar", "Voltar esta peça ao de fábrica? O seu código e o seu "
                                                          "preço dela serão apagados."):
            if alterar_cadastro(self.janela, lambda c: c.restaurar_peca(ident)):
                self._preencher_pecas()
                self.selecionar_peca(ident)

    def exportar(self):
        caminho = self.janela.perguntar_salvar("Exportar cadastro de peças", "pecas.xlsx", FILTRO_XLSX)
        if not caminho:
            return
        try:
            planilha.exportar_pecas(self.janela.cadastro, caminho, self._do_projeto())
        except planilha.ErroPlanilha as e:
            self.janela.mostrar_erro(str(e))
            return
        self.janela.mensagem.setText(f"Cadastro exportado para {caminho}")

    def importar(self, caminho=None):
        caminho = caminho or self.janela.perguntar_abrir_planilha()
        if not caminho:
            return
        try:
            novas_pecas = planilha.ler_pecas(caminho)
        except planilha.ErroPlanilha as e:
            self.janela.mostrar_erro(str(e))
            return
        extras = self._do_projeto()
        mudam, novas = planilha.previa(self.janela.cadastro, novas_pecas, extras)
        if not mudam and not novas:
            self.janela.mensagem.setText("A planilha é igual ao cadastro: nada a mudar.")
            return
        texto = f"A planilha muda {len(mudam)} peça(s) e cria {len(novas)} nova(s). Nada é excluído. Aplicar?"
        if self.janela.perguntar_confirmacao("Importar cadastro de peças", texto):
            if alterar_cadastro(self.janela, lambda c: planilha.aplicar(c, novas_pecas, extras)):
                self._preencher_pecas()

    # -- composições --
    def _aba_composicoes(self):
        w = QWidget()
        v = QVBoxLayout(w)
        self._sujo = False
        self._tipo = None
        self.tipos = QComboBox()
        for ficha in self.janela.catalogo.elementos:
            self.tipos.addItem(f"{ficha['categoria']} · {ficha['nome']}", ficha["id"])
        self.tipos.currentIndexChanged.connect(lambda _: self._trocar_tipo())
        v.addWidget(self.tipos)
        self.opcoes = QLabel("")
        self.opcoes.setWordWrap(True)
        self.opcoes.setTextInteractionFlags(Qt.TextSelectableByMouse)
        v.addWidget(self.opcoes)
        self.composicao = _tabela(COLUNAS_COMPOSICAO, editavel=True)
        self.composicao.itemChanged.connect(lambda _: setattr(self, "_sujo", True))
        v.addWidget(self.composicao)
        linha = QHBoxLayout()
        self.inserir = QComboBox()
        self.inserir.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.inserir.setMinimumContentsLength(40)
        linha.addWidget(self.inserir)
        for rotulo, fn in (("Adicionar linha", self.adicionar_linha), ("Remover linha", self.remover_linha),
                           ("Salvar composição", self.salvar_composicao),
                           ("Restaurar a de fábrica", self.restaurar_composicao)):
            linha.addWidget(_botao(rotulo, fn))
        linha.addStretch(1)
        v.addLayout(linha)
        nota = QLabel("«Quantidade» é por ponto; com uma opção em «Multiplica pela opção», é o fator dela (duas "
                      "opções separadas por vírgula se multiplicam). «Só quando»: opção=valor; várias separadas "
                      "por ponto e vírgula.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        return w

    def _opcoes_de_peca(self):
        atual = self.inserir.currentData()
        self.inserir.clear()
        for peca in self.janela.cadastro.pecas():
            self.inserir.addItem(f"{peca.descricao}  [{peca.id}]", peca.id)
        self.inserir.setCurrentIndex(max(self.inserir.findData(atual), 0))

    def tipo_atual(self):
        return self.tipos.currentData()

    def escolher_tipo(self, tipo):
        self.tipos.setCurrentIndex(self.tipos.findData(tipo))

    def _pode_descartar(self) -> bool:
        return not self._sujo or self.janela.perguntar_confirmacao(
            "Composição não salva", "A composição tem mudanças que não foram salvas. Descartar?")

    def _trocar_tipo(self):
        if self.tipo_atual() == self._tipo:
            return
        if not self._pode_descartar():
            self.tipos.blockSignals(True)
            self.escolher_tipo(self._tipo)
            self.tipos.blockSignals(False)
            return
        self._carregar_composicao()

    @staticmethod
    def _como_texto(x) -> list:
        q = x.get("qtd", 1)
        quantidade, opcao = q, ""
        if isinstance(q, dict):
            nomes = q.get("opcao")
            opcao = nomes if isinstance(nomes, str) else ", ".join(nomes)
            quantidade = q.get("fator", 1)
        quando = "; ".join(f"{k}={v}" for k, v in x.get("quando", {}).items())
        return [x.get("peca", ""), _numero(quantidade), opcao, quando]

    def _linha(self, x, original):
        r = self.composicao.rowCount()
        self.composicao.insertRow(r)
        for c, texto in enumerate(self._como_texto(x)):
            self.composicao.setItem(r, c, _celula(texto, True))
        self.composicao.item(r, 0).setData(Qt.UserRole, original)

    def _carregar_composicao(self):
        self._tipo = self.tipo_atual()
        self.composicao.blockSignals(True)
        self.composicao.setRowCount(0)
        for x in self.janela.cadastro.composicao(self._tipo) or []:
            self._linha(x, x)
        self.composicao.blockSignals(False)
        self.composicao.resizeColumnsToContents()
        self.composicao.setColumnWidth(0, max(self.composicao.columnWidth(0), 360))
        ficha = self.janela.catalogo[self._tipo]
        self.opcoes.setText("Opções deste ponto: " + (", ".join(
            f"{q['key']} ({q['rotulo']})" for q in ficha["params"]) or "nenhuma"))
        self._sujo = False

    def definir_celula(self, linha, coluna, texto):
        self.composicao.item(linha, COLUNAS_COMPOSICAO.index(coluna)).setText(texto)

    def adicionar_linha(self):
        self.composicao.blockSignals(True)
        self._linha({"peca": self.inserir.currentData() or "", "qtd": 1}, None)
        self.composicao.blockSignals(False)
        self.composicao.setCurrentCell(self.composicao.rowCount() - 1, 0)
        self._sujo = True

    def remover_linha(self):
        r = self.composicao.currentRow()
        if r >= 0:
            self.composicao.removeRow(r)
            self._sujo = True

    def linhas_da_composicao(self) -> list:
        """As linhas da tabela; ``ErroCadastro`` se alguma estiver mal escrita."""
        ficha = self.janela.catalogo[self._tipo]
        chaves = {q["key"] for q in ficha["params"]}
        exemplo = self.janela.catalogo.padroes(self._tipo)
        saida = []
        for r in range(self.composicao.rowCount()):
            textos = [self.composicao.item(r, c).text().strip() for c in range(len(COLUNAS_COMPOSICAO))]
            original = self.composicao.item(r, 0).data(Qt.UserRole)
            if original is not None and textos == self._como_texto(original):
                saida.append(dict(original))                 # linha intocada: nada se perde na ida e volta
                continue
            peca, quantidade, opcao, quando = textos
            aqui = f"Linha {r + 1}"
            x = {k: v for k, v in (original or {}).items() if k not in ("peca", "qtd", "quando")}
            if "{" in peca:
                try:
                    peca.format_map(exemplo)
                except (KeyError, ValueError, IndexError) as e:
                    raise ErroCadastro(f"{aqui}: o modelo de peça «{peca}» usa uma opção que o ponto não tem.") from e
            elif self.janela.cadastro.peca(peca) is None and not x.get("descricao"):
                raise ErroCadastro(f"{aqui}: a peça «{peca}» não está no cadastro (crie-a na aba Peças).")
            fator = _ler_numero(quantidade, f"{aqui}: quantidade")
            if fator <= 0:
                raise ErroCadastro(f"{aqui}: a quantidade deve ser maior que zero.")
            nomes = [n.strip() for n in opcao.split(",") if n.strip()]
            condicao = {}
            for parte in (t for t in quando.split(";") if t.strip()):
                chave, igual, valor = parte.partition("=")
                if not igual:
                    raise ErroCadastro(f"{aqui}: escreva a condição como opção=valor.")
                condicao[chave.strip()] = valor.strip()
            for chave in nomes + list(condicao):
                if chave not in chaves:
                    raise ErroCadastro(f"{aqui}: este ponto não tem a opção «{chave}».")
            x["peca"] = peca
            if nomes:
                x["qtd"] = {"opcao": nomes[0] if len(nomes) == 1 else nomes}
                if fator != 1:
                    x["qtd"]["fator"] = fator
            else:
                x["qtd"] = fator
            if condicao:
                x["quando"] = condicao
            saida.append(x)
        return saida

    def salvar_composicao(self):
        try:
            linhas = self.linhas_da_composicao()
        except ErroCadastro as e:
            self.janela.mostrar_erro(str(e))
            return
        tipo = self._tipo
        if alterar_cadastro(self.janela, lambda c: c.definir_composicao(tipo, linhas)):
            self._carregar_composicao()

    def restaurar_composicao(self):
        tipo = self._tipo
        if not self.janela.cadastro.composicao_mudada(tipo):
            if self._pode_descartar():
                self._carregar_composicao()
            return
        if self.janela.perguntar_confirmacao("Restaurar", "Voltar a composição deste ponto à de fábrica?"):
            if alterar_cadastro(self.janela, lambda c: c.restaurar_composicao(tipo)):
                self._carregar_composicao()


class DialogoRegras(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle("Regras de materiais do projeto")
        self.resize(820, 460)
        cfg = listagem.config(janela.doc.projeto)
        self._antes = cfg
        v = QVBoxLayout(self)
        form = QFormLayout()
        self.sobra = QDoubleSpinBox()
        self.sobra.setRange(0, 100)
        self.sobra.setDecimals(1)
        self.sobra.setSuffix(" %")
        self.sobra.setValue(cfg["sobra_eletroduto"] * 100)
        self._sobra_mostrada = self.sobra.value()
        self.tipo = QLineEdit(cfg["tipo_eletroduto"])
        form.addRow("Sobra de eletroduto", self.sobra)
        form.addRow("Tipo de eletroduto", self.tipo)
        v.addLayout(form)
        self.regras = _tabela(["Peça", "Base", "Fator"], editavel=True)
        for r in cfg["regras"]:
            self._linha(r["peca"], r["base"], _numero(r["fator"]))
        self.regras.setColumnWidth(0, 420)
        self.regras.setColumnWidth(1, 240)
        v.addWidget(self.regras)
        linha = QHBoxLayout()
        linha.addWidget(_botao("Adicionar regra", lambda: self._linha("acess:bucha_arruela", "trecho", "0")))
        linha.addWidget(_botao("Remover regra", self._remover))
        linha.addStretch(1)
        v.addLayout(linha)
        nota = QLabel("As regras contam só os eletrodutos de circuito e são critério de projeto, não de norma. "
                      "Fator 0 desliga a regra. O total é arredondado para cima.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(lambda: self.gravar() and self.accept())
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)

    def _linha(self, peca, base, fator):
        r = self.regras.rowCount()
        self.regras.insertRow(r)
        pecas = QComboBox()
        for x in self.janela.cadastro.pecas():
            pecas.addItem(x.descricao, x.id)
        if pecas.findData(peca) < 0:
            pecas.addItem(f"{peca} (não está no cadastro)", peca)
        pecas.setCurrentIndex(pecas.findData(peca))
        bases = QComboBox()
        for chave in listagem.BASES:
            bases.addItem("por " + ROTULOS_DAS_BASES[chave], chave)
        bases.setCurrentIndex(bases.findData(base))
        self.regras.setCellWidget(r, 0, pecas)
        self.regras.setCellWidget(r, 1, bases)
        self.regras.setItem(r, 2, _celula(fator, True))

    def _remover(self):
        if self.regras.currentRow() >= 0:
            self.regras.removeRow(self.regras.currentRow())

    def definir_fator(self, peca, texto):
        for r in range(self.regras.rowCount()):
            if self.regras.cellWidget(r, 0).currentData() == peca:
                self.regras.item(r, 2).setText(texto)

    def gravar(self) -> bool:
        self.regras.setCurrentItem(None)                  # fecha a célula que estiver em edição
        try:
            regras = [{"peca": self.regras.cellWidget(r, 0).currentData(),
                       "base": self.regras.cellWidget(r, 1).currentData(),
                       "fator": _ler_numero(self.regras.item(r, 2).text(), "Fator")}
                      for r in range(self.regras.rowCount())]
            sobra = (self._antes["sobra_eletroduto"] if self.sobra.value() == self._sobra_mostrada
                     else self.sobra.value() / 100)
            campos = {"sobra_eletroduto": sobra, "tipo_eletroduto": self.tipo.text().strip(), "regras": regras}
            if campos != self._antes:
                self.janela.doc.executar("Regras de materiais", lambda p: listagem.definir_config(p, **campos))
        except ErroCadastro as e:
            self.janela.mostrar_erro(str(e))
            return False
        return True
