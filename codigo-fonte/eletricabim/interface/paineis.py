# SPDX-License-Identifier: GPL-3.0-or-later
"""Painéis laterais: navegador de projeto, propriedades e camadas."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QInputDialog, QLabel, QLineEdit, QListView, QListWidget,
                               QListWidgetItem, QPlainTextEdit, QPushButton, QScrollArea, QSpinBox, QTableWidget,
                               QTableWidgetItem, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from ..desenho import planta
from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from ..modelo import esquadrias
from ..modelo import estrutura
from ..modelo import geometria as geo
from ..modelo import operacoes as op
from ..modelo.projeto import USOS, Abertura, Ambiente, Elemento, Eletroduto, Fundo, Laje, Parede, Pilar, Sapata, Viga
from . import ferramentas, icones

VARIOS = "(vários)"


class Navegador(QTreeWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.setHeaderHidden(True)
        self.itemClicked.connect(self._clicou)
        self.setContextMenuPolicy(Qt.CustomContextMenu)
        self.customContextMenuRequested.connect(self._pediu_menu)

    def atualizar(self):
        p = self.janela.doc.projeto
        self.clear()
        raiz = QTreeWidgetItem(self, [p.nome])
        plantas = QTreeWidgetItem(raiz, ["Plantas por pavimento"])
        for v in p.pavimentos:
            i = QTreeWidgetItem(plantas, [f"{v.nome}  (cota {v.cota:.2f} m)".replace(".", ",")])
            i.setData(0, Qt.UserRole, ("pavimento", v.id))
            if v.id == p.pavimento_ativo:
                f = i.font(0)
                f.setBold(True)
                i.setFont(0, f)
        folhas = QTreeWidgetItem(raiz, ["Pranchas"])
        for k, folha in enumerate(p.pranchas, 1):
            i = QTreeWidgetItem(folhas, [f"{k:02d}  {folha.nome}"])
            i.setData(0, Qt.UserRole, ("prancha", folha.id))
            if folha.id == self.janela.prancha_ativa:
                f = i.font(0)
                f.setBold(True)
                i.setFont(0, f)
        grupo = QTreeWidgetItem(raiz, ["Vistas"])
        for tipo, titulo in (("planta", "Plantas"), ("isometrica", "Isométricos"), ("perspectiva", "Perspectivas"),
                             ("elevacao", "Elevações"), ("fachada", "Fachadas"), ("corte", "Cortes")):
            do_tipo = [v for v in p.vistas if v.tipo == tipo]
            if not do_tipo:
                continue
            ramo = QTreeWidgetItem(grupo, [titulo])
            for v in do_tipo:
                i = QTreeWidgetItem(ramo, [v.nome])
                i.setData(0, Qt.UserRole, ("vista", v.id))
                if v.id == self.janela.vista_aberta:
                    f = i.font(0)
                    f.setBold(True)
                    i.setFont(0, f)
        fundos = QTreeWidgetItem(raiz, ["Fundos de arquitetura"])
        for f in p.fundos:
            tipo = "DXF" if f.tipo == "dxf" else "imagem"
            i = QTreeWidgetItem(fundos, [f"{f.nome} ({tipo})  ·  {p.pavimento(f.pav).nome}"
                                         + ("  (travado)" if f.travado else "")])
            i.setData(0, Qt.UserRole, ("item", f.id))
        quadros = QTreeWidgetItem(raiz, ["Quadros"])
        for e in p.elementos:
            if e.tipo == "quadro":
                i = QTreeWidgetItem(quadros, [f"{e.params.get('nome_qd') or 'sem nome'}  ·  {p.pavimento(e.pav).nome}"])
                i.setData(0, Qt.UserRole, ("item", e.id))
        self.expandAll()

    def _clicou(self, item, _col):
        dado = item.data(0, Qt.UserRole)
        if not dado:
            return
        QTimer.singleShot(0, self, lambda: self._abrir(*dado))      # a ação recria a árvore

    def _pediu_menu(self, pos):
        item = self.itemAt(pos)
        dado = item.data(0, Qt.UserRole) if item is not None else None
        if dado and dado[0] in ("vista", "prancha"):
            onde = self.viewport().mapToGlobal(pos)
            QTimer.singleShot(0, self, lambda: self.menu_do_item(dado, onde))       # abrir recria a árvore

    def menu_do_item(self, dado, onde):
        """Abre o item (a barra e a faixa passam a valer para ele) e mostra os comandos dele."""
        tipo, chave = dado
        self._abrir(tipo, chave)
        self.janela.mostrar_menu(("vista",) if tipo == "vista" else ("prancha", chave), onde)

    def _abrir(self, tipo, chave):
        if tipo == "pavimento":
            self.janela.ativar_pavimento(chave)
        elif tipo == "prancha":
            self.janela.pranchas.ativar(chave)
        elif tipo == "vista":
            self.janela.vistas.abrir(chave)
        else:
            p = self.janela.doc.projeto
            if p.item(chave) is not None:
                self.janela.ativar_pavimento(p.pav_do_item(p.item(chave)))
                self.janela.vista.selecionar([chave])


class Propriedades(QScrollArea):
    """Seletor de tipo e parâmetros da seleção (ou do que está sendo lançado)."""

    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.setWidgetResizable(True)
        self.campos = {}
        self.seletor = None
        self._montando = False

    # -- alvo --
    def _alvo(self):
        v = self.janela.vista
        if isinstance(v.ferramenta, ferramentas.LancarElemento):
            return "lancando", []
        p = self.janela.doc.projeto
        itens = [p.item(i) for i in v.selecao]
        if not itens:
            return "vista", []
        classes = {type(i) for i in itens}
        if classes == {Elemento}:
            return "elementos", itens
        if classes in ({Pilar}, {Sapata}, {Viga}, {Laje}):
            return "pecas", itens
        if len(itens) == 1:
            return type(itens[0]).__name__.lower(), itens
        return "misto", itens

    def definir(self, chave, valor):
        """Altera um parâmetro do alvo atual (usado pelos campos e pelos testes)."""
        modo, itens = self._alvo()
        cat = self.janela.catalogo
        if modo == "lancando":
            f = self.janela.vista.ferramenta
            f.params = cat.normalizar(f.tipo, dict(f.params, **{chave: valor}))
            return
        ids = [i.id for i in itens]
        self.janela.aplicar("Alterar propriedade", lambda p: op.alterar_params(p, cat, ids, {chave: valor}))

    def definir_tipo(self, tipo):
        modo, itens = self._alvo()
        if modo == "lancando":
            self.janela.lancar(tipo)
            return
        ids = [i.id for i in itens]
        self.janela.aplicar("Trocar tipo", lambda p: op.trocar_tipo(p, self.janela.catalogo, ids, tipo))

    # -- campos --
    def _numero(self, valor, minimo, maximo, passo, ao_mudar, casas=2):
        w = QDoubleSpinBox()
        w.setDecimals(casas)
        w.setRange(minimo, maximo)
        w.setSingleStep(passo)
        w.setKeyboardTracking(False)
        w.setValue(valor)
        w.valueChanged.connect(lambda v: None if self._montando else ao_mudar(v))
        return w

    def _texto(self, valor, ao_mudar):
        w = QLineEdit(valor)
        w.editingFinished.connect(lambda: None if self._montando or not w.isModified() else (
            w.setModified(False), ao_mudar(w.text())))
        return w

    def _escolha(self, opcoes, atual, ao_mudar):
        w = QComboBox()
        w.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        w.setMinimumContentsLength(14)
        for rotulo, dado in opcoes:
            w.addItem(rotulo, dado)
        if atual is None:
            w.insertItem(0, VARIOS, None)
            w.setCurrentIndex(0)
        else:
            w.setCurrentIndex(max(w.findData(atual), 0))
        w.currentIndexChanged.connect(
            lambda i: None if self._montando or w.itemData(i) is None else ao_mudar(w.itemData(i)))
        return w

    def _camada(self, form, itens):
        p = self.janela.doc.projeto
        nomes = {i.camada for i in itens}
        ids = [i.id for i in itens]
        form.addRow("Camada", self._escolha(
            [(c.nome, c.nome) for c in p.camadas], nomes.pop() if len(nomes) == 1 else None,
            lambda n: self.janela.aplicar("Mudar camada", lambda pj: op.definir_camada(pj, ids, n))))

    def _parametros(self, form, ficha_ids, valores_por_item):
        """Campos dos parâmetros comuns aos tipos."""
        cat = self.janela.catalogo
        fichas = [cat[t] for t in ficha_ids]
        comuns = [q for q in fichas[0]["params"]
                  if all(any(o["key"] == q["key"] and o["tipo"] == q["tipo"] for o in f["params"]) for f in fichas)]
        for q in comuns:
            k = q["key"]
            # ponto gravado antes de a opção existir mostra o padrão dela, como o cálculo e a lista consideram
            valores = {v.get(k, q.get("padrao")) for v in valores_por_item}
            unico = valores.pop() if len(valores) == 1 else None

            def mudar(v, k=k):
                self.definir(k, v)
            if q["tipo"] in ("float", "int"):
                if q["tipo"] == "float":
                    w = self._numero(q["min"] if unico is None else float(unico), q["min"], q["max"],
                                     q.get("passo", 0.1), mudar)
                else:
                    w = QSpinBox()
                    w.setRange(q["min"], q["max"])
                    w.setKeyboardTracking(False)
                    w.setValue(q["min"] if unico is None else int(unico))
                    w.valueChanged.connect(lambda v, mudar=mudar: None if self._montando else mudar(v))
                if unico is None:
                    w.setPrefix(VARIOS + " ")
            elif q["tipo"] == "escolha":
                w = self._escolha([(o, o) for o in q["opcoes"]], unico, mudar)
            else:
                w = self._texto("" if unico is None else str(unico), mudar)
                if unico is None:
                    w.setPlaceholderText(VARIOS)
            self.campos[k] = w
            form.addRow(q["rotulo"], w)

    def _pecas(self, form, titulo, itens):
        """Peças de estrutura de um tipo. Com várias, o campo de valores diferentes fica vazio e só muda se
        digitado."""
        classe = type(itens[0])
        pilar = classe is Pilar
        nome, varias = {Pilar: ("Pilar", "pilares selecionados"), Sapata: ("Sapata", "sapatas selecionadas"),
                        Viga: ("Viga", "vigas selecionadas"), Laje: ("Laje", "lajes selecionadas")}[classe]
        titulo.setText(nome if len(itens) == 1 else f"{len(itens)} {varias}")
        ids = [i.id for i in itens]

        def mudar(**campos):
            self.janela.aplicar(nome, lambda pj: estrutura.alterar(pj, ids, **campos))

        def campo(chave, rotulo, texto_de, valor_de, dica=""):
            textos = {texto_de(getattr(i, chave)) for i in itens}
            w = self._texto(textos.pop() if len(textos) == 1 else "",
                            lambda t: self.janela.aplicar(nome, lambda pj: estrutura.alterar(
                                pj, ids, **{chave: valor_de(t)})))
            w.setPlaceholderText(dica if len({texto_de(getattr(i, chave)) for i in itens}) == 1 else VARIOS)
            self.campos[chave] = w
            form.addRow(rotulo, w)

        def numero(v):
            return f"{v:.3f}".rstrip("0").rstrip(".").replace(".", ",")

        def ler(t):
            try:
                return float(t.strip().replace(",", "."))
            except ValueError as e:
                raise op.ErroOperacao(f"Número ilegível: «{t}».") from e
        if len(itens) == 1:
            campo("nome", "Nome", str, str)
        if classe is Viga:
            campo("largura", "Largura (m)", numero, ler)
            campo("altura", "Altura (m)", numero, ler)
            campo("topo", "Nível do topo (m)", lambda v: "" if v is None else numero(v),
                  lambda t: ler(t) if t.strip() else None, "no pé-direito")
            self._camada(form, itens)
            return
        if classe is Laje:
            campo("espessura", "Espessura (m)", numero, ler)
            posicoes = {i.posicao for i in itens}
            posicao = self._escolha([("No teto", "teto"), ("No piso", "piso"), ("Nível digitado", "nivel")],
                                    posicoes.copy().pop() if len(posicoes) == 1 else None,
                                    lambda v: mudar(posicao=v))
            self.campos["posicao"] = posicao
            form.addRow("Posição", posicao)
            if posicoes == {"nivel"}:
                campo("nivel", "Nível do topo (m)", numero, ler)
            if len(itens) == 1:
                form.addRow("Área", QLabel(f"{estrutura.area(itens[0]):.2f} m²".replace(".", ",")))
            self._camada(form, itens)
            return
        circulares = pilar and all(i.forma == "circular" for i in itens)
        if pilar:
            formas = {i.forma for i in itens}
            forma = self._escolha([("Retangular", "retangular"), ("Circular", "circular")],
                                  formas.pop() if len(formas) == 1 else None, lambda v: mudar(forma=v))
            self.campos["forma"] = forma
            form.addRow("Seção", forma)
        campo("largura", "Diâmetro (m)" if circulares else "Largura (m)", numero, ler)
        if not circulares:
            campo("comprimento", "Comprimento (m)", numero, ler)
        if pilar:
            campo("altura", "Altura (m)", lambda v: "" if v is None else numero(v),
                  lambda t: ler(t) if t.strip() else None, "até o pé-direito")
            campo("base", "Base (m)", numero, ler)
        else:
            campo("altura", "Altura (m)", numero, ler)
            campo("topo", "Nível do topo (m)", numero, ler)
        campo("angulo", "Rotação (graus)", numero, ler)
        self._camada(form, itens)

    def _eletroduto(self, form, titulo, d: Eletroduto):
        from ..calculo.fiacao import calcular_fiacao
        p, cat = self.janela.doc.projeto, self.janela.catalogo
        aplicar = self.janela.aplicar
        f = calcular_fiacao(p, cat)
        fios = f.por_duto.get(d.id, [])
        titulo.setText(f"Eletroduto {d.id}" + ("  (automático)" if d.automatico else "  (manual ou editado)"))
        nomes = [f"{cat[e.tipo]['nome'] if e.tipo in cat else e.tipo} ({e.id})"
                 for e in (p.elemento(d.origem), p.elemento(d.destino))]
        medida = f"{ed.comprimento(p, d):.2f}".replace(".", ",")
        medida += " m, sem sobra"
        passagem = {"alimentador": "alimentador ou entrada", "outro": "dados"}.get(d.tipo, "pela " + d.via)
        alimentador = " | ".join(
            f"{nome}: {funcoes.count('fase')}F + N {secoes[0]:g} mm², PE {secoes[-1]:g} mm²".replace(".", ",")
            for nome, funcoes, secoes in f.alimentadores.get(d.id, []))
        for rotulo, texto in (("De", nomes[0]), ("Até", nomes[1]), ("Passagem", passagem), ("Comprimento", medida),
                              ("Condutores", planta.notacao(fios) or alimentador or "nenhum")):
            w = QLabel(texto)
            w.setWordWrap(True)
            form.addRow(rotulo, w)
        if d.tipo == "circuito":
            opcoes = [(n, n) for n in sorted((c.nome for c in p.circuitos), key=el.ordem)]
            if not d.circuito:
                opcoes.insert(0, ("(sem circuito)", ""))
            circuito = self._escolha(opcoes, d.circuito, lambda n: aplicar(
                "Circuito do eletroduto", lambda pj: ed.definir_circuito(pj, cat, d.id, n)) if n else None)
            self.campos["circuito"] = circuito
            form.addRow("Circuito", circuito)
        if d.curva is None and (d.circuito or d.tipo != "circuito"):
            converter = QPushButton("Converter em curva")
            converter.clicked.connect(lambda _=False: QTimer.singleShot(0, self, lambda: aplicar(
                "Converter em curva", lambda pj: ed.converter_em_curva(pj, cat, d.id))))
            self.campos["converter"] = converter
            form.addRow("", converter)
        diametro = self._escolha(
            [(f"automático (ø{f.diametro[d.id]})" if not d.diametro else "automático", 0)]
            + [(f"{x} mm", x) for x in ed.DIAMETROS], d.diametro,
            lambda mm: aplicar("Diâmetro", lambda pj: ed.definir_diametro(pj, d.id, mm)))
        self.campos["diametro"] = diametro
        form.addRow("Diâmetro", diametro)
        editor = QPlainTextEdit(ed.escrever_fiacao(d.fios if d.fios is not None
                                                   else [(c.circuito, c.funcao) for c in fios]))
        editor.setFixedHeight(120)
        self.campos["fios"] = editor
        form.addRow("Fiação: uma linha por «circuito função [quantidade]»"
                    + (" — corrigida à mão" if d.fios is not None else ""), editor)

        def aplicar_fios():
            texto = editor.toPlainText()
            QTimer.singleShot(0, self, lambda: aplicar(
                "Fiação manual", lambda pj: ed.definir_fiacao(pj, d.id, ed.ler_fiacao(texto))))

        def automatica():
            QTimer.singleShot(0, self, lambda: aplicar(
                "Fiação automática", lambda pj: ed.definir_fiacao(pj, d.id, None)))
        for chave, rotulo, fn in (("aplicar_fios", "Aplicar fiação digitada", aplicar_fios),
                                  ("fios_auto", "Voltar à fiação automática", automatica)):
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            self.campos[chave] = b
            form.addRow("", b)
        legenda = QLabel(planta.LEGENDA_FIOS)
        legenda.setWordWrap(True)
        form.addRow(legenda)
        self._camada(form, [d])

    def atualizar(self):
        self._montando = True
        corpo = QWidget()
        lay = QVBoxLayout(corpo)
        titulo = QLabel()
        titulo.setStyleSheet("font-weight:600")
        lay.addWidget(titulo)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        form.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        lay.addLayout(form)
        lay.addStretch(1)
        self.campos, self.seletor = {}, None
        modo, itens = self._alvo()
        p, cat = self.janela.doc.projeto, self.janela.catalogo
        aplicar = self.janela.aplicar
        tipos = [(f"{e['categoria']} · {e['nome']}", e["id"]) for e in cat.elementos]
        if modo == "lancando":
            f = self.janela.vista.ferramenta
            titulo.setText("Lançando")
            self.seletor = self._escolha(tipos, f.tipo, self.definir_tipo)
            form.addRow("Tipo", self.seletor)
            self._parametros(form, [f.tipo], [f.params])
        elif modo == "elementos":
            conhecidos = [e for e in itens if e.tipo in cat]
            titulo.setText(f"{len(itens)} ponto(s) selecionado(s)")
            nomes = {e.tipo for e in itens}
            self.seletor = self._escolha(tipos, nomes.pop() if len(nomes) == 1 else None, self.definir_tipo)
            form.addRow("Tipo", self.seletor)
            if conhecidos:
                self._parametros(form, list(dict.fromkeys(e.tipo for e in conhecidos)),
                                 [e.params for e in conhecidos])
            self._camada(form, itens)
            if len(itens) == 1 and conhecidos:
                salvar = QPushButton("Salvar como item da paleta…")
                salvar.clicked.connect(lambda _=False: QTimer.singleShot(0, self, self.janela.salvar_item_da_selecao))
                self.campos["salvar_item"] = salvar
                form.addRow("", salvar)
        elif modo == "parede":
            w = itens[0]
            titulo.setText("Parede")
            form.addRow("Comprimento", QLabel(f"{geo.comprimento(w):.3f} m".replace(".", ",")))
            tipo = self._escolha([(t.nome, t.id) for t in p.tipos_parede] + [("Personalizada", "")],
                                 w.tipo if p.tipo_parede(w.tipo) else "",
                                 lambda t: aplicar("Tipo de parede", lambda pj: op.definir_tipo_parede(pj, [w.id], t)))
            self.campos["tipo_parede"] = tipo
            form.addRow("Tipo", tipo)
            for rotulo, k, lo, hi in (("Espessura (m)", "espessura", 0.05, 1.0), ("Altura (m)", "altura", 0.5, 20.0)):
                form.addRow(rotulo, self._numero(getattr(w, k), lo, hi, 0.05, lambda v, k=k: aplicar(
                    "Parede", lambda pj: op.alterar_parede(pj, w.id, **{k: v}))))
            self._camada(form, itens)
        elif modo == "abertura":
            a = itens[0]
            titulo.setText(a.tipo.capitalize())
            for rotulo, k in (("Largura (m)", "largura"), ("Altura (m)", "altura"), ("Peitoril (m)", "peitoril"),
                              ("Eixo a partir do início (m)", "centro")):
                form.addRow(rotulo, self._numero(getattr(a, k), 0.0, 100.0, 0.05, lambda v, k=k: aplicar(
                    "Abertura", lambda pj: op.alterar_abertura(pj, a.id, **{k: v}))))
            atual = esquadrias.modelo_de(a)
            modelos = [(m.rotulo, m.id) for m in esquadrias.lancaveis(a.tipo)]
            if not atual.lancavel:
                modelos.append((atual.rotulo, atual.id))
            campo_modelo = self._escolha(modelos, atual.id, lambda v: aplicar(
                "Modelo da esquadria", lambda pj: op.trocar_modelo(pj, a.id, v)))
            self.campos["modelo"] = campo_modelo
            form.addRow("Modelo", campo_modelo)
            if a.tipo == "porta":
                for rotulo, k, opcoes in (("Abre para", "lado", [("Esquerda da parede", 1), ("Direita da parede", -1)]),
                                          ("Dobradiça", "dobradica", [("No começo do vão", "inicio"),
                                                                      ("No fim do vão", "fim")])):
                    campo = self._escolha(opcoes, getattr(a, k), lambda v, k=k: aplicar(
                        "Porta", lambda pj: op.alterar_abertura(pj, a.id, **{k: v})))
                    self.campos[k] = campo
                    form.addRow(rotulo, campo)
            for chave, rotulo, eixo in (("espelharh", "Espelhar ↔", "horizontal"),
                                        ("espelharv", "Espelhar ↕", "vertical")):
                botao = QPushButton(rotulo)
                botao.setToolTip("Como se vê na planta, no mesmo vão")
                botao.clicked.connect(lambda _=False, e=eixo: self.janela.espelhar_no_lugar(e))
                self.campos[chave] = botao
                form.addRow(botao)
            self._camada(form, itens)
        elif modo == "pecas":
            self._pecas(form, titulo, itens)
        elif modo == "eletroduto":
            self._eletroduto(form, titulo, itens[0])
        elif modo == "eixo":
            x = itens[0]
            titulo.setText("Eixo de referência")
            nome = self._texto(x.nome, lambda v: aplicar("Nome do eixo", lambda pj: op.renomear_eixo(pj, x.id, v)))
            self.campos["nome_eixo"] = nome
            form.addRow("Nome", nome)
            self._camada(form, itens)
        elif modo == "ambiente":
            m = itens[0]
            titulo.setText("Ambiente")

            def marca(**v):
                aplicar("Ambiente", lambda pj: pj.ambiente(m.id).__dict__.update(v))
            form.addRow("Nome", self._texto(m.nome, lambda v: marca(nome=v)))
            form.addRow("Uso", self._escolha([(u, u) for u in USOS], m.uso, lambda v: marca(uso=v)))
        elif modo == "fundo":
            f = itens[0]
            titulo.setText(f"Fundo: {f.nome}")
            form.addRow("Tipo", QLabel("DXF" if f.tipo == "dxf" else "Imagem"))
            form.addRow("Opacidade", self._numero(f.opacidade, 0.05, 1.0, 0.05, lambda v: aplicar(
                "Fundo", lambda pj: setattr(pj.fundo(f.id), "opacidade", v))))
            travado = QCheckBox("Travado")
            travado.setChecked(f.travado)
            travado.toggled.connect(lambda v: None if self._montando else self.janela.travar_fundo(f.id, v))
            form.addRow("", travado)
            b = QPushButton("Calibrar por 2 pontos")
            b.clicked.connect(lambda: self.janela.executar_comando("calibrar"))
            form.addRow("", b)
        elif modo == "misto":
            titulo.setText(f"{len(itens)} itens selecionados")
            self._camada(form, itens)
        else:
            v = p.pavimento(p.pavimento_ativo)
            titulo.setText("Planta: " + v.nome)
            form.addRow("Nome do projeto", self._texto(
                p.nome, lambda t: aplicar("Nome do projeto", lambda pj: setattr(pj, "nome", t or "Sem título"))))
            for rotulo, k, lo in (("Cota do piso (m)", "cota", -100.0), ("Pé-direito (m)", "pe_direito", 2.0)):
                form.addRow(rotulo, self._numero(getattr(v, k), lo, 500.0, 0.1, lambda x, k=k: aplicar(
                    "Pavimento", lambda pj: op.alterar_cota(pj, v.id, x) if k == "cota"
                    else setattr(pj.pavimento(v.id), k, x))))
            form.addRow("Camada ativa", self._escolha(
                [("Por disciplina", "")] + [(c.nome, c.nome) for c in p.camadas], p.camada_ativa,
                lambda n: aplicar("Camada ativa", lambda pj: setattr(pj, "camada_ativa", n))))
        antigo = self.takeWidget()
        if antigo is not None:
            antigo.hide()                      # ainda com _montando: perder o foco não reaplica valores
            antigo.deleteLater()               # nunca apagar já: pode ser o campo que gerou este evento
        self.setWidget(corpo)
        self._montando = False


class Camadas(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 4, 4)
        self.tabela = QTableWidget(0, 4)
        self.tabela.setHorizontalHeaderLabels(["Camada", "Ver", "Travar", "Cor"])
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        for c in (1, 2, 3):
            self.tabela.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeToContents)
        self.tabela.itemChanged.connect(self._mudou)
        self.tabela.cellDoubleClicked.connect(self._duplo)
        lay.addWidget(self.tabela)
        linha = QHBoxLayout()
        for rotulo, fn in (("Nova…", self.nova), ("Renomear…", self.renomear), ("Ativar", self.ativar),
                           ("Excluir", self.excluir)):
            b = QPushButton(rotulo)
            b.clicked.connect(fn)
            linha.addWidget(b)
        lay.addLayout(linha)
        self._montando = False

    def atualizar(self):
        self._montando = True
        p = self.janela.doc.projeto
        atual = self.nome_atual()
        self.tabela.setRowCount(len(p.camadas))
        for r, c in enumerate(p.camadas):
            nome = QTableWidgetItem(c.nome + ("  ◀ ativa" if c.nome == p.camada_ativa else ""))
            nome.setData(Qt.UserRole, c.nome)
            self.tabela.setItem(r, 0, nome)
            for col, marcado in ((1, c.visivel), (2, c.travada)):
                i = QTableWidgetItem()
                i.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable | Qt.ItemIsSelectable)
                i.setCheckState(Qt.Checked if marcado else Qt.Unchecked)
                self.tabela.setItem(r, col, i)
            cor = QTableWidgetItem("    ")
            cor.setBackground(QBrush(QColor(c.cor)))
            self.tabela.setItem(r, 3, cor)
            if c.nome == atual:
                self.tabela.setCurrentCell(r, 0)
        self._montando = False

    def nome_atual(self):
        i = self.tabela.item(self.tabela.currentRow(), 0)
        return i.data(Qt.UserRole) if i else None

    def definir_visivel(self, nome, visivel):
        self.janela.aplicar("Visibilidade", lambda p: setattr(p.camada(nome), "visivel", bool(visivel)))

    def _mudou(self, item):
        if self._montando or item.column() not in (1, 2):
            return
        nome = self.tabela.item(item.row(), 0).data(Qt.UserRole)
        campo = "visivel" if item.column() == 1 else "travada"
        marcado = item.checkState() == Qt.Checked
        # adiado: aplicar recria as células, inclusive a que emitiu este sinal
        QTimer.singleShot(0, self, lambda: self.janela.aplicar(
            "Camada", lambda p: setattr(p.camada(nome), campo, marcado)))

    def _duplo(self, linha, coluna):
        if coluna != 3:
            return
        nome = self.tabela.item(linha, 0).data(Qt.UserRole)
        cor = QColorDialog.getColor(QColor(self.janela.doc.projeto.camada(nome).cor), self, "Cor da camada")
        if cor.isValid():
            self.janela.aplicar("Cor da camada", lambda p: setattr(p.camada(nome), "cor", cor.name()))

    def nova(self):
        nome, ok = QInputDialog.getText(self, "Nova camada", "Nome:")
        if ok:
            self.janela.aplicar("Nova camada", lambda p: op.nova_camada(p, nome))

    def renomear(self):
        antigo = self.nome_atual()
        if antigo:
            novo, ok = QInputDialog.getText(self, "Renomear camada", "Novo nome:", text=antigo)
            if ok and novo != antigo:
                self.janela.aplicar("Renomear camada", lambda p: op.renomear_camada(p, antigo, novo))

    def ativar(self):
        nome = self.nome_atual()
        if nome:
            self.janela.aplicar("Camada ativa", lambda p: setattr(
                p, "camada_ativa", "" if p.camada_ativa == nome else nome))

    def excluir(self):
        nome = self.nome_atual()
        if nome:
            self.janela.aplicar("Excluir camada", lambda p: op.excluir_camada(p, nome))
