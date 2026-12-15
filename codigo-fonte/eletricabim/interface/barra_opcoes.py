# SPDX-License-Identifier: GPL-3.0-or-later
"""Barra de opções das ferramentas de parede e a janela dos tipos de parede."""
from __future__ import annotations

import math

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QGridLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QTableWidget,
                               QTableWidgetItem, QVBoxLayout, QWidget)

from ..modelo import esquadrias
from ..modelo import operacoes as op

PERSONALIZADA = (0.15, 2.80)
LINHAS_PAREDE = [("Eixo", "eixo"), ("Face esquerda", "esquerda"), ("Face direita", "direita")]
LINHAS_RETANGULO = [("Eixo", "eixo"), ("Medida interna", "interna"), ("Medida externa", "externa")]
MEDIDAS_PARALELA = [("Vão livre entre faces", "livre"), ("Entre eixos", "eixo")]
COLUNAS_TIPOS = ["Nome", "Espessura (m)", "Altura (m)"]
FORMAS_DE_PILAR = [("Retangular", "retangular"), ("Circular", "circular")]
INSERCOES_ROTULOS = [("Centro", "centro"), ("Meio da face esquerda", "meio_esquerda"),
                     ("Meio da face direita", "meio_direita"), ("Meio da face de baixo", "meio_baixo"),
                     ("Meio da face de cima", "meio_cima"), ("Canto de baixo, esquerda", "canto_baixo_esquerda"),
                     ("Canto de baixo, direita", "canto_baixo_direita"),
                     ("Canto de cima, esquerda", "canto_cima_esquerda"),
                     ("Canto de cima, direita", "canto_cima_direita")]
LINHAS_DE_VIGA = [("Eixo", "eixo"), ("Face esquerda", "esquerda"), ("Face direita", "direita")]
COMO_LANCAR_LAJE = [("Contorno clicado", "laje"), ("Um clique no cômodo", "lajecomodo")]
POSICOES_DE_LAJE = [("No teto", "teto"), ("No piso", "piso"), ("Nível digitado", "nivel")]
_VAZIAS = {"forma": "retangular", "insercao": "centro", "largura": "", "comprimento": "", "altura": "",
           "topo": "", "rotacao": "0", "linha_viga": "eixo", "posicao": "teto", "espessura": "", "nivel": ""}
# o que cada barra começa mostrando; são medidas iniciais, não indicam dimensionamento
INICIAIS = {tipo: {**_VAZIAS, **valores} for tipo, valores in {
    "pilar": {"largura": "0,15", "comprimento": "0,30"},
    "sapata": {"largura": "0,80", "comprimento": "0,80", "altura": "0,30", "topo": "-1,00"},
    "viga": {"largura": "0,15", "altura": "0,40"},
    "laje": {"espessura": "0,12", "nivel": "0,00"}}.items()}


def _opcoes(combo, pares, atual=None):
    combo.blockSignals(True)
    combo.clear()
    for rotulo, dado in pares:
        combo.addItem(rotulo, dado)
    combo.setCurrentIndex(max(combo.findData(atual), 0))
    combo.blockSignals(False)


class BarraOpcoes(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.modo = None
        self._linha = {"parede": "eixo", "retangulo": "eixo"}
        h = QHBoxLayout(self)
        h.setContentsMargins(6, 2, 6, 2)

        def campo(rotulo, w):
            r = QLabel(rotulo)
            h.addWidget(r)
            h.addWidget(w)
            return r, w
        self.tipos = QComboBox()
        self.tipos.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.tipos.setFocusPolicy(Qt.ClickFocus)
        self._tipo = campo("Tipo", self.tipos)
        self.editar = QPushButton("Tipos de parede…")
        self.editar.clicked.connect(lambda _=False: janela.abrir_tipos())
        h.addWidget(self.editar)
        self.linhas = QComboBox()
        self._campo_linha = campo("Linha de desenho", self.linhas)
        self.medidas = QComboBox()
        _opcoes(self.medidas, MEDIDAS_PARALELA)
        self._campo_medida = campo("Distância", self.medidas)
        self.modelos = QComboBox()
        self.modelos.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.modelos.setFocusPolicy(Qt.ClickFocus)
        self._campo_modelo = campo("Modelo", self.modelos)
        self.largura, self.altura, self.peitoril = QLineEdit(), QLineEdit(), QLineEdit()
        self._campos_medida = []
        for rotulo, w in (("Largura", self.largura), ("Altura", self.altura), ("Peitoril", self.peitoril)):
            w.setMaximumWidth(64)
            w.setFocusPolicy(Qt.ClickFocus)
            w.textEdited.connect(lambda _: self._guardar())
            w.returnPressed.connect(lambda: self.janela.linha.setFocus())
            self._campos_medida.append(campo(rotulo, w))
        self._esquadrias: dict = {}                   # tipo -> [modelo, largura, altura, peitoril] como digitados
        self.modelos.currentIndexChanged.connect(lambda _: self._trocar_modelo())
        self.modelos.activated.connect(lambda _: self.janela.linha.setFocus())
        self._pecas()
        h.addWidget(self.quadro_pecas)
        self.manter = QCheckBox("Manter o original")
        self.manter.setChecked(True)
        h.addWidget(self.manter)
        h.addStretch(1)
        self.tipos.currentIndexChanged.connect(lambda _: self._mudou())
        self.linhas.currentIndexChanged.connect(lambda _: self._mudou())
        self.medidas.currentIndexChanged.connect(lambda _: self._mudou())
        for combo in (self.tipos, self.linhas, self.medidas):     # escolhido, o teclado volta ao desenho
            combo.activated.connect(lambda _: janela.linha.setFocus())
        self.manter.clicked.connect(lambda _: janela.linha.setFocus())
        self.atualizar()
        self.mostrar(None)

    # -- peças de estrutura: duas fileiras, para caber na largura do desenho --
    def _pecas(self):
        self.quadro_pecas = QWidget()
        grade = QGridLayout(self.quadro_pecas)
        grade.setContentsMargins(0, 0, 0, 0)
        grade.setHorizontalSpacing(4)
        grade.setVerticalSpacing(2)
        self.forma, self.insercao = QComboBox(), QComboBox()
        _opcoes(self.forma, FORMAS_DE_PILAR)
        _opcoes(self.insercao, INSERCOES_ROTULOS)
        self.peca_largura, self.peca_comprimento = QLineEdit(), QLineEdit()
        self.peca_altura, self.peca_topo, self.peca_rotacao = QLineEdit(), QLineEdit(), QLineEdit()
        self.linha_viga, self.posicao = QComboBox(), QComboBox()
        _opcoes(self.linha_viga, LINHAS_DE_VIGA)
        _opcoes(self.posicao, POSICOES_DE_LAJE)
        self.peca_espessura, self.peca_nivel = QLineEdit(), QLineEdit()
        self.como_laje = QComboBox()                       # troca a ferramenta; não é medida da peça
        _opcoes(self.como_laje, COMO_LANCAR_LAJE)
        self.como_laje.activated.connect(
            lambda _: self.janela.executar_comando(self.como_laje.currentData()))
        self._de_pecas: dict = {}
        lugares = (("forma", "Seção", self.forma, 0, 0), ("largura", "Largura", self.peca_largura, 0, 1),
                   ("comprimento", "Compr.", self.peca_comprimento, 0, 2),
                   ("altura", "Altura", self.peca_altura, 0, 3), ("insercao", "Inserção", self.insercao, 1, 0),
                   ("rotacao", "Rotação", self.peca_rotacao, 1, 1), ("topo", "Topo", self.peca_topo, 1, 2),
                   # viga e laje usam os lugares dos campos que não têm
                   ("como", "Como", self.como_laje, 1, 0),
                   ("linha_viga", "Linha", self.linha_viga, 1, 0), ("posicao", "Posição", self.posicao, 0, 0),
                   ("espessura", "Espessura", self.peca_espessura, 0, 1), ("nivel", "Topo", self.peca_nivel, 0, 2))
        for chave, rotulo, w, linha, coluna in lugares:
            r = QLabel(rotulo)
            grade.addWidget(r, linha, 2 * coluna)
            grade.addWidget(w, linha, 2 * coluna + 1)
            self._de_pecas[chave] = (r, w)
            w.setFocusPolicy(Qt.ClickFocus)
            if isinstance(w, QLineEdit):
                w.setMaximumWidth(70)
                w.returnPressed.connect(lambda: self.janela.linha.setFocus())
            else:
                w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
                w.setMinimumContentsLength(10)
                w.activated.connect(lambda _: self.janela.linha.setFocus())
        for combo in (self.forma, self.posicao):
            combo.currentIndexChanged.connect(lambda _: self._visiveis_da_peca())
        self._guardado_pecas = {k: dict(v) for k, v in INICIAIS.items()}

    def _campos_da_peca(self) -> dict:
        return {"forma": self.forma, "insercao": self.insercao, "largura": self.peca_largura,
                "comprimento": self.peca_comprimento, "altura": self.peca_altura, "topo": self.peca_topo,
                "rotacao": self.peca_rotacao, "linha_viga": self.linha_viga, "posicao": self.posicao,
                "espessura": self.peca_espessura, "nivel": self.peca_nivel}

    def _guardar_peca(self):
        if self.modo in INICIAIS:
            self._guardado_pecas[self.modo] = {k: w.currentData() if isinstance(w, QComboBox) else w.text()
                                               for k, w in self._campos_da_peca().items()}

    def _mostrar_peca(self, modo):
        for chave, w in self._campos_da_peca().items():
            valor = self._guardado_pecas[modo][chave]
            if isinstance(w, QComboBox):
                w.blockSignals(True)
                w.setCurrentIndex(max(w.findData(valor), 0))
                w.blockSignals(False)
            else:
                w.setText(valor)

    def _visiveis_da_peca(self):
        pilar = self.modo == "pilar"
        circular = pilar and self.forma.currentData() == "circular"
        mostra = {"pilar": ["forma", "largura", "comprimento", "altura", "insercao", "rotacao"],
                  "sapata": ["largura", "comprimento", "altura", "rotacao", "topo"],
                  "viga": ["largura", "altura", "topo", "linha_viga"],
                  "laje": ["como", "posicao", "espessura"]}.get(self.modo, [])
        if circular:
            mostra.remove("comprimento")
        if self.modo == "laje" and self.posicao.currentData() == "nivel":
            mostra.append("nivel")
        for chave, par in self._de_pecas.items():
            for w in par:
                w.setVisible(chave in mostra)
        self.peca_altura.setPlaceholderText("pé-direito" if pilar else "")
        self.peca_topo.setPlaceholderText("pé-direito" if self.modo == "viga" else "")
        self._de_pecas["largura"][0].setText(
            "Diâmetro" if pilar and self.forma.currentData() == "circular" else "Largura")

    def peca(self):
        """(ponto de inserção ou linha de desenho, medidas) da próxima peça, como digitadas."""
        if self.modo == "laje":
            medidas = {"espessura": _ler_medida(self.peca_espessura.text(), "Espessura"),
                       "posicao": self.posicao.currentData()}
            if medidas["posicao"] == "nivel":
                medidas["nivel"] = _ler_numero(self.peca_nivel.text(), "Nível do topo")
            return None, medidas
        if self.modo == "viga":
            topo = self.peca_topo.text().strip()
            return self.linha_viga.currentData(), {
                "largura": _ler_medida(self.peca_largura.text(), "Largura"),
                "altura": _ler_medida(self.peca_altura.text(), "Altura"),
                "topo": _ler_numero(topo, "Nível do topo") if topo else None}
        medidas = {"largura": _ler_medida(self.peca_largura.text(), "Largura"),
                   "angulo": _ler_numero(self.peca_rotacao.text(), "Rotação")}
        circular = self.modo == "pilar" and self.forma.currentData() == "circular"
        if not circular:
            medidas["comprimento"] = _ler_medida(self.peca_comprimento.text(), "Comprimento")
        if self.modo == "sapata":
            medidas["altura"] = _ler_medida(self.peca_altura.text(), "Altura")
            medidas["topo"] = _ler_numero(self.peca_topo.text(), "Nível do topo")
            return "centro", medidas
        medidas["forma"] = self.forma.currentData()
        texto = self.peca_altura.text().strip()
        medidas["altura"] = _ler_medida(texto, "Altura") if texto else None
        return self.insercao.currentData(), medidas

    def atualizar(self):
        """Depois de mudar o projeto: os tipos são do projeto."""
        p = self.janela.doc.projeto
        atual = self.tipos.currentData() if self.tipos.count() else None
        _opcoes(self.tipos, [(f"{t.nome}", t.id) for t in p.tipos_parede] + [("Personalizada (15 cm)", "")], atual)

    def mostrar(self, modo):
        """``modo``: "parede", "retangulo", "paralela", "espelhar", "porta", "janela", "pilar", "sapata", "viga", "laje"
        ou None."""
        if modo != self.modo:
            self._guardar_peca()                          # cada tipo de peça guarda o que foi digitado
        anterior, self.modo = self.modo, modo
        self.quadro_pecas.setVisible(modo in INICIAIS)
        if modo in INICIAIS:
            if modo != anterior:
                self._mostrar_peca(modo)
            self._visiveis_da_peca()
        if modo == "laje":
            ferramenta = self.janela.vista.ferramenta
            self.como_laje.setCurrentIndex(self.como_laje.findData(
                "lajecomodo" if type(ferramenta).__name__ == "LajeNoComodo" else "laje"))
        self.setVisible(modo is not None)
        esquadria = modo in ("porta", "janela")
        for w in self._campo_modelo:
            w.setVisible(esquadria)
        for par in self._campos_medida:
            for w in par:
                w.setVisible(esquadria and not (modo == "porta" and par[1] is self.peitoril))
        if esquadria:
            guardado = self._esquadrias.get(modo) or self._de_fabrica(modo, esquadrias.lancaveis(modo)[0].id)
            self._esquadrias[modo] = guardado
            _opcoes(self.modelos, [(m.rotulo, m.id) for m in esquadrias.lancaveis(modo)], guardado[0])
            self._mostrar_medidas(guardado)
        for w in (*self._tipo, self.editar):
            w.setVisible(modo in ("parede", "retangulo"))
        for w in self._campo_linha:
            w.setVisible(modo in ("parede", "retangulo"))
        for w in self._campo_medida:
            w.setVisible(modo == "paralela")
        self.manter.setVisible(modo == "espelhar")
        if modo in ("parede", "retangulo"):
            _opcoes(self.linhas, LINHAS_PAREDE if modo == "parede" else LINHAS_RETANGULO, self._linha[modo])

    # -- esquadrias --
    @staticmethod
    def _de_fabrica(tipo, ident) -> list:
        m = esquadrias.modelo(tipo, ident)
        return [ident] + [f"{v:.2f}".replace(".", ",") for v in (m.largura, m.altura, m.peitoril)]

    def _mostrar_medidas(self, guardado):
        for w, texto in zip((self.largura, self.altura, self.peitoril), guardado[1:]):
            w.setText(texto)

    def _guardar(self):
        if self.modo in ("porta", "janela"):
            self._esquadrias[self.modo] = [self.modelos.currentData(), self.largura.text(), self.altura.text(),
                                           self.peitoril.text()]

    def _trocar_modelo(self):
        if self.modo in ("porta", "janela"):          # outro modelo traz as medidas dele
            self._esquadrias[self.modo] = self._de_fabrica(self.modo, self.modelos.currentData())
            self._mostrar_medidas(self._esquadrias[self.modo])

    def esquadria(self):
        """(modelo, largura, altura, peitoril) da próxima porta ou janela."""
        peitoril = 0.0
        if self.modo == "janela" and not _e_zero(self.peitoril.text()):
            peitoril = _ler_medida(self.peitoril.text(), "Peitoril")
        return (self.modelos.currentData(), _ler_medida(self.largura.text(), "Largura"),
                _ler_medida(self.altura.text(), "Altura"), peitoril)

    def definir_esquadria(self, modelo=None, largura=None, altura=None, peitoril=None):
        if modelo is not None:
            self.modelos.setCurrentIndex(self.modelos.findData(modelo))
        for w, texto in ((self.largura, largura), (self.altura, altura), (self.peitoril, peitoril)):
            if texto is not None:
                w.setText(texto)
        self._guardar()

    def _mudou(self):
        if self.modo in self._linha:
            self._linha[self.modo] = self.linhas.currentData()
        self.janela.vista.ferramenta.opcoes_mudaram()

    def tipo(self):
        return self.janela.doc.projeto.tipo_parede(self.tipos.currentData())

    def dimensoes(self):
        """(espessura, altura, id do tipo) para a próxima parede."""
        t = self.tipo()
        return (*PERSONALIZADA, "") if t is None else (t.espessura, t.altura, t.id)

    def linha(self) -> str:
        return self.linhas.currentData()

    def definir(self, tipo=None, linha=None):
        if tipo is not None:
            self.tipos.setCurrentIndex(self.tipos.findData(tipo))
        if linha is not None:
            self.linhas.setCurrentIndex(self.linhas.findData(linha))


def _ler_medida(texto, o_que) -> float:
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError as e:
        raise op.ErroOperacao(f"{o_que} ilegível: «{texto}».") from e
    if not math.isfinite(v) or not 0 < v <= 100:
        raise op.ErroOperacao(f"{o_que} fora do limite: «{texto}».")
    return v


def _e_zero(texto) -> bool:
    try:
        return float(str(texto).strip().replace(",", ".")) == 0.0
    except ValueError:
        return False


def _ler_numero(texto, o_que) -> float:
    """Um número com sinal (rotação, nível); os limites são conferidos por quem usa."""
    try:
        v = float(str(texto).strip().replace(",", "."))
    except ValueError as e:
        raise op.ErroOperacao(f"{o_que} ilegível: «{texto}».") from e
    if not math.isfinite(v):
        raise op.ErroOperacao(f"{o_que} fora do limite: «{texto}».")
    return v


def _numero(v) -> str:
    return f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")


class DialogoTipos(QDialog):
    def __init__(self, janela):
        super().__init__(janela)
        self.janela = janela
        self.setWindowTitle("Tipos de parede do projeto")
        self.resize(560, 360)
        v = QVBoxLayout(self)
        self.tabela = QTableWidget(0, len(COLUNAS_TIPOS))
        self.tabela.setHorizontalHeaderLabels(COLUNAS_TIPOS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for t in janela.doc.projeto.tipos_parede:
            self._linha(t.id, t.nome, _numero(t.espessura), _numero(t.altura))
        v.addWidget(self.tabela)
        linha = QHBoxLayout()
        for rotulo, fn in (("Novo tipo", lambda: self.novo(self._nome_novo(), "0,15", "2,8")),
                           ("Excluir", lambda: self.excluir(self._selecionado()))):
            b = QPushButton(rotulo)
            b.setAutoDefault(False)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            linha.addWidget(b)
        linha.addStretch(1)
        v.addLayout(linha)
        nota = QLabel("Alterar um tipo altera todas as paredes dele. Excluir um tipo em uso deixa as paredes como "
                      "«personalizadas», com as mesmas medidas.")
        nota.setWordWrap(True)
        v.addWidget(nota)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(lambda: self.gravar() and self.accept())
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)

    def _linha(self, ident, *textos):
        r = self.tabela.rowCount()
        self.tabela.insertRow(r)
        for c, texto in enumerate(textos):
            self.tabela.setItem(r, c, QTableWidgetItem(texto))
        self.tabela.item(r, 0).setData(Qt.UserRole, ident)

    def _nome_novo(self) -> str:
        usados = {self.tabela.item(r, 0).text() for r in range(self.tabela.rowCount())}
        k = 1
        while f"Tipo {k}" in usados:
            k += 1
        return f"Tipo {k}"

    def _linha_de(self, ident):
        return next((r for r in range(self.tabela.rowCount())
                     if self.tabela.item(r, 0).data(Qt.UserRole) == ident), None)

    def _selecionado(self):
        r = self.tabela.currentRow()
        return None if r < 0 else self.tabela.item(r, 0).data(Qt.UserRole) or r

    def definir_celula(self, ident, coluna, texto):
        self.tabela.item(self._linha_de(ident), COLUNAS_TIPOS.index(coluna)).setText(texto)

    def novo(self, nome, espessura, altura):
        self._linha("", nome, espessura, altura)

    def excluir(self, ident):
        if ident is None:
            return
        r = ident if isinstance(ident, int) else self._linha_de(ident)
        if r is not None:
            self.tabela.removeRow(r)

    def gravar(self) -> bool:
        """Aplica tudo num passo de desfazer; em qualquer recusa nada muda e a janela fica aberta."""
        self.tabela.setCurrentItem(None)
        try:
            linhas = [(self.tabela.item(r, 0).data(Qt.UserRole), self.tabela.item(r, 0).text().strip(),
                       _ler_medida(self.tabela.item(r, 1).text(), "Espessura"),
                       _ler_medida(self.tabela.item(r, 2).text(), "Altura")) for r in range(self.tabela.rowCount())]

            def aplicar(p):
                ficam = {x[0] for x in linhas if x[0]}
                for t in list(p.tipos_parede):
                    if t.id not in ficam:
                        op.excluir_tipo(p, t.id)
                # quem muda de nome larga o antigo antes: assim dois tipos podem trocar de nome entre si
                for ident, nome, _, _ in linhas:
                    t = p.tipo_parede(ident) if ident else None
                    if t is not None and t.nome != nome:
                        t.nome = f"\0{t.id}"
                for ident, nome, espessura, altura in linhas:
                    t = p.tipo_parede(ident) if ident else None
                    if t is None:
                        op.novo_tipo(p, nome, espessura, altura)
                        continue
                    mudou = {k: v for k, v in (("nome", nome), ("espessura", espessura), ("altura", altura))
                             if getattr(t, k) != v}
                    if mudou:
                        op.alterar_tipo(p, ident, **mudou)
            self.janela.doc.executar("Tipos de parede", aplicar)
        except op.ErroOperacao as e:
            self.janela.mostrar_erro(str(e))
            return False
        return True
