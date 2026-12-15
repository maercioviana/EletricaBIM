# SPDX-License-Identifier: GPL-3.0-or-later
"""Painel de circuitos: tabela, edição em lote, teste de um circuito ou de todos, parâmetros e quadros."""
from __future__ import annotations

from dataclasses import asdict

from PySide6.QtCore import QItemSelectionModel, Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
                               QHBoxLayout, QHeaderView, QLabel, QLineEdit, QPlainTextEdit, QPushButton,
                               QScrollArea, QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ..calculo.circuitos import ESQUEMAS_PADRAO, SISTEMAS, TIPOS, ErroCalculo
from ..calculo.do_projeto import calcular_projeto, entradas
from ..calculo.fiacao import calcular_fiacao
from ..calculo.tabelas import TABELAS
from ..modelo import eletrico as el
from ..modelo.projeto import USOS

VERMELHO, AMBAR = QColor("#b91c1c"), QColor("#b45309")
GRAVIDADE = {"erro": "ERRO", "aviso": "aviso", "nota": "NOTA"}


def num(v: float, casas: int = 1) -> str:
    return f"{v:.{casas}f}".replace(".", ",")


def numero_digitado(texto: str, padrao: float = 0.0) -> float:
    texto = texto.strip().replace(",", ".")
    return float(texto) if texto else padrao


def texto_dr(dr) -> str:
    if dr is None:
        return "—"
    corrente = f"{dr.corrente} A" if dr.corrente else "INVÁLIDO"
    return f"{corrente} · {dr.sensibilidade} mA · {dr.polos}P" + (f" ({dr.grupo})" if dr.grupo else "")


def texto_avisos(avisos) -> list:
    ordem = {"erro": 0, "aviso": 1, "nota": 2}
    return [f"[{GRAVIDADE[a.gravidade]}] {a.local}: {a.texto}" for a in sorted(avisos, key=lambda a: ordem[a.gravidade])]


class PainelCircuitos(QWidget):
    COLUNAS = ["Circuito", "Quadro", "Tipo", "Lig.", "Fases", "VA", "Ib (A)", "In (A)", "mm²", "ΔV %", "m", "DR",
               "Situação"]

    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.resultado = None
        self._montando = False
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(4, 4, 4, 4)
        divisor = QSplitter(Qt.Horizontal)
        raiz.addWidget(divisor)

        esquerda = QWidget()
        v = QVBoxLayout(esquerda)
        v.setContentsMargins(0, 0, 0, 0)
        self.resumo = QLabel("")
        self.resumo.setWordWrap(True)
        v.addWidget(self.resumo)
        self.tabela = QTableWidget(0, len(self.COLUNAS))
        self.tabela.setHorizontalHeaderLabels(self.COLUNAS)
        self.tabela.verticalHeader().setVisible(False)
        self.tabela.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.tabela.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.tabela.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tabela.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tabela.itemSelectionChanged.connect(self._linha_mudou)
        v.addWidget(self.tabela, 1)
        botoes = QHBoxLayout()
        for rotulo, fn in (("Auto-circuitar", self.auto), ("Atribuir à seleção…", self.atribuir_selecao),
                           ("Testar selecionado(s)", self.testar_selecionados), ("Testar todos", self.testar_todos),
                           ("Parâmetros…", self.parametros), ("Quadro…", self.editar_quadro),
                           ("Demanda e documentos…", self.documentos), ("Remover", self.remover)):
            b = QPushButton(rotulo)
            b.clicked.connect(lambda _=False, fn=fn: fn())
            botoes.addWidget(b)
        botoes.addStretch(1)
        v.addLayout(botoes)
        divisor.addWidget(esquerda)

        divisor.addWidget(self._criar_formulario())
        self.saida = QPlainTextEdit()
        self.saida.setReadOnly(True)
        self.saida.setPlaceholderText("Use «Testar selecionado(s)» ou «Testar todos».")
        divisor.addWidget(self.saida)
        divisor.setSizes([720, 260, 420])

    # -- formulário: os campos são fixos; só os valores mudam --
    def _criar_formulario(self):
        corpo = QWidget()
        form = QFormLayout(corpo)
        form.setRowWrapPolicy(QFormLayout.WrapLongRows)
        self.campos = {}
        for chave, rotulo, opcoes in (
                ("quadro", "Quadro", None), ("tipo", "Tipo", [(t, t) for t in TIPOS]),
                ("ligacao", "Ligação", [(x, x) for x in ("F-N", "F-F", "3F")]), ("fases", "Fases", "texto"),
                ("comprimento", "Comprimento (m); 0 = estimar", "numero"),
                ("uso_declarado", "Uso declarado", [("pelo ambiente", "")] + [(u, u) for u in USOS]),
                ("dr", "DR 30 mA", [("pela regra", "auto"), ("sim", "sim"), ("não", "não")]),
                ("grupo_dr", "Grupo de DR compartilhado", "texto"),
                ("disjuntor_manual", "Disjuntor", [("automático", 0)] + [(f"{d} A", d) for d in TABELAS.disjuntores]),
                ("secao_manual", "Seção", [("automática", 0.0)] + [(f"{s:g} mm²", float(s)) for s in TABELAS.secoes])):
            if opcoes in (None, "texto", "numero"):
                w = QLineEdit()
                w.editingFinished.connect(lambda chave=chave: self._texto_mudou(chave))
            else:
                w = QComboBox()
                for texto, dado in opcoes:
                    w.addItem(texto, dado)
                w.currentIndexChanged.connect(lambda i, chave=chave: self._escolha_mudou(chave, i))
            self.campos[chave] = w
            form.addRow(rotulo, w)
        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setWidget(corpo)
        return area

    def _texto_mudou(self, chave):
        w = self.campos[chave]
        if self._montando or not w.isModified():
            return
        w.setModified(False)
        texto = w.text().strip()
        if chave == "comprimento":
            try:
                valor = numero_digitado(texto)
            except ValueError:
                self.janela.mensagem.setText("Comprimento inválido.")
                self._preencher_formulario()
                return
            self.alterar(chave, valor)
        elif texto or chave == "grupo_dr":
            self.alterar(chave, texto)

    def _escolha_mudou(self, chave, indice):
        w = self.campos[chave]
        if not self._montando and indice >= 0 and w.itemData(indice) is not None:
            self.alterar(chave, w.itemData(indice))

    def alterar(self, chave, valor):
        """Aplica o mesmo valor a todos os circuitos selecionados, num só passo de desfazer."""
        nomes = self.selecionados()
        if not nomes:
            return

        def fn(p):
            for nome in nomes:
                campos = {chave: valor}
                if chave == "ligacao":
                    campos["fases"] = None
                el.alterar_circuito(p, nome, **campos)
        if not self.janela.aplicar("Alterar circuito", fn):
            self._preencher_formulario()

    def _preencher_formulario(self):
        self._montando = True
        p = self.janela.doc.projeto
        itens = [el.circuito(p, n) for n in self.selecionados()]
        itens = [c for c in itens if c is not None]
        for chave, w in self.campos.items():
            valores = {getattr(c, chave) for c in itens}
            unico = valores.pop() if len(valores) == 1 else None
            w.setEnabled(bool(itens))
            if isinstance(w, QComboBox):
                if chave in ("disjuntor_manual", "secao_manual") and unico is not None:
                    unico = type(w.itemData(0))(unico)
                w.setCurrentIndex(w.findData(unico) if unico is not None else -1)
            else:
                if isinstance(unico, float):
                    unico = f"{unico:g}".replace(".", ",")
                w.setText("" if unico is None else str(unico))
                w.setPlaceholderText("(vários)" if itens and unico is None else "")
                w.setModified(False)
        self._montando = False

    # -- tabela --
    def selecionados(self) -> list:
        linhas = sorted({i.row() for i in self.tabela.selectionModel().selectedRows()})
        return [self.tabela.item(r, 0).text() for r in linhas if self.tabela.item(r, 0)]

    def _linha_mudou(self):
        if self._montando:
            return
        self._preencher_formulario()
        p, v = self.janela.doc.projeto, self.janela.vista
        ids = [e.id for nome in self.selecionados() for e in el.pontos_de(p, self.janela.catalogo, nome)
               if e.pav == p.pavimento_ativo]
        v.selecionar_ferramenta()
        v.selecionar(ids)
        v.realce = self._caminhos(self.selecionados())
        v.update()

    def _fiacao(self):
        return calcular_fiacao(self.janela.doc.projeto, self.janela.catalogo,
                               self.resultado.circuitos if self.resultado else None,
                               self.resultado.quadros if self.resultado else None)

    def _caminhos(self, nomes) -> list:
        """Eletrodutos por onde os circuitos chegam do quadro aos pontos."""
        if not nomes or self.resultado is None or not self.janela.doc.projeto.eletrodutos:
            return []
        f = self._fiacao()
        return list(dict.fromkeys(d for n in nomes if n in f.continuidade
                                  for c in f.continuidade[n].caminhos.values() for d in c.dutos))

    def _linhas_continuidade(self, nome, f) -> list:
        p = self.janela.doc.projeto
        cont = f.continuidade.get(nome)
        if not p.eletrodutos:
            return ["Continuidade até o quadro: não há eletrodutos lançados."]
        if cont is None or not (cont.caminhos or cont.soltos):
            return ["Continuidade até o quadro: o circuito não tem pontos."]
        total = len(cont.caminhos) + len(cont.soltos)
        linhas = [f"Continuidade até o quadro: {'OK' if cont.ligado else 'FALHOU'} — "
                  f"{len(cont.caminhos)} de {total} ponto(s) com caminho."]
        for ident, c in cont.caminhos.items():
            linhas.append(f"  {self._nome_ponto(ident)}: {num(c.metros, 2)} m por {len(c.dutos)} eletroduto(s)")
        linhas += [f"  {self._nome_ponto(i)}: SOLTO (sem caminho até o quadro)" for i in cont.soltos]
        return linhas

    def _nome_ponto(self, ident) -> str:
        e = self.janela.doc.projeto.elemento(ident)
        cat = self.janela.catalogo
        return f"{cat[e.tipo]['nome'] if e.tipo in cat else e.tipo} ({ident})"

    def atualizar(self):
        p = self.janela.doc.projeto
        marcados = set(self.selecionados())
        try:
            self.resultado = calcular_projeto(p, self.janela.catalogo)
            erro = ""
        except ErroCalculo as e:
            self.resultado, erro = None, str(e)
        self._montando = True
        circuitos = sorted(p.circuitos, key=lambda c: el.ordem(c.nome))
        self.tabela.clearSelection()
        self.tabela.setRowCount(len(circuitos))
        metros = ({x.nome: x.comprimento for x in entradas(p, self.janela.catalogo)[1]}
                  if self.resultado is not None else {})
        for r, c in enumerate(circuitos):
            res = self.resultado.circuitos.get(c.nome) if self.resultado else None
            pontos = el.pontos_de(p, self.janela.catalogo, c.nome)
            va = sum(float(e.params.get("potencia", 0)) for e in pontos)
            if res is None:
                resto = ["—"] * 7
            else:
                atencao = any(a.gravidade == "aviso" for a in res.avisos)
                resto = [num(res.ib, 2), str(res.disjuntor) if res.disjuntor else "INVÁLIDO", f"{res.secao:g}".replace(".", ","),
                         num(res.dv, 2), num(metros.get(c.nome, c.comprimento), 1), texto_dr(res.dr),
                         "INVÁLIDO" if not res.valido else ("ok, com aviso" if atencao else "ok")]
            for k, texto in enumerate([c.nome, c.quadro, c.tipo, c.ligacao, c.fases, f"{va:.0f}"] + resto):
                item = QTableWidgetItem(texto)
                if res is not None and not res.valido:
                    item.setForeground(QBrush(VERMELHO))
                elif texto == "ok, com aviso":
                    item.setForeground(QBrush(AMBAR))
                if res is not None:
                    item.setToolTip("\n".join(a.texto for a in res.avisos))
                self.tabela.setItem(r, k, item)
        selecao = self.tabela.selectionModel()
        for r, c in enumerate(circuitos):
            if c.nome in marcados:
                selecao.select(self.tabela.model().index(r, 0), QItemSelectionModel.Select | QItemSelectionModel.Rows)
        self._montando = False
        self.resumo.setText(erro or self._texto_resumo())
        self._preencher_formulario()

    def _texto_resumo(self) -> str:
        if self.resultado is None or not self.janela.doc.projeto.circuitos:
            return "Sem circuitos. Use «Auto-circuitar» ou selecione pontos na planta e «Atribuir à seleção»."
        partes = []
        for nome, q in sorted(self.resultado.quadros.items(), key=lambda kv: el.ordem(kv[0])):
            fases = " · ".join(f"{f} {num(i)} A" for f, i in q.corrente_fase.items())
            geral = f"{q.geral} A" if q.geral else "INVÁLIDO"
            texto = (f"<b>{nome}</b>: geral {geral} · demanda por fase: {fases} · desequilíbrio de corrente "
                     f"{num(q.desequilibrio)} % · {'válido' if q.valido else '<b style=color:#b91c1c>INVÁLIDO</b>'}")
            if q.idr:
                texto += f" · IDR {texto_dr(q.idr)}"
            a = q.alimentador
            if a is not None:
                texto += (f" · alimentador {a.disjuntor or 'INVÁLIDO'} A, {a.secao:g} mm² (PE {a.pe:g}), queda "
                          f"acumulada {num(a.dv_acumulada, 2)} %")
            partes.append(texto)
        return "<br>".join(partes)

    # -- ações --
    def auto(self):
        criados = []
        if self.janela.aplicar("Auto-circuitar",
                               lambda p: criados.extend(el.auto_circuitar(p, self.janela.catalogo))):
            self.janela.mensagem.setText(f"{len(criados)} circuito(s) criado(s). Confira fases, comprimentos e quadro."
                                         if criados else "Todos os pontos com carga já têm circuito.")

    def atribuir_selecao(self):
        ids = list(self.janela.vista.selecao)
        if not ids:
            self.janela.mensagem.setText("Selecione na planta os pontos do circuito.")
            return
        usados = [el.ordem(c.nome)[1] for c in self.janela.doc.projeto.circuitos]
        nome = self.janela.perguntar_circuito(f"C{max(usados, default=0) + 1}")
        if nome:
            self.janela.aplicar("Atribuir circuito", lambda p: el.atribuir(p, self.janela.catalogo, ids, nome))

    def remover(self):
        nomes = self.selecionados()
        if nomes:
            self.janela.aplicar("Remover circuito", lambda p: [el.remover_circuito(p, n) for n in nomes])

    def testar_selecionados(self):
        nomes = self.selecionados()
        if not nomes or self.resultado is None:
            self.saida.setPlainText("Selecione um ou mais circuitos na tabela.")
            return
        blocos = []
        f = self._fiacao()
        for nome in nomes:
            r = self.resultado.circuitos.get(nome)
            if r is None:
                continue
            neutro = f"{r.neutro:g} mm²" if r.neutro else "não há"
            linhas = [f"=== {nome}: {'ATENDE os critérios verificados' if r.valido else 'INVÁLIDO'} ===",
                      f"Tensão {r.tensao} V · {r.carregados} condutores carregados",
                      f"Ib {num(r.ib, 2)} A · In {r.disjuntor or 'INVÁLIDO'} A · Iz corrigida {num(r.iz, 2)} A",
                      f"Fase {r.secao:g} mm² · neutro {neutro} · PE {r.pe:g} mm²",
                      f"Queda de tensão no terminal: {num(r.dv, 2)} %",
                      f"DR: {r.dr_exigencia} · {texto_dr(r.dr)}", *self._linhas_continuidade(nome, f)]
            linhas += texto_avisos([a for a in self.resultado.avisos if a.local == nome]) or ["Sem avisos."]
            blocos.append("\n".join(linhas))
        gerais = texto_avisos([a for a in self.resultado.avisos if a.local == "projeto"])
        self.saida.setPlainText("\n\n".join(blocos + ["--- Do projeto ---\n" + "\n".join(gerais)]))
        self.janela.vista.realce = self._caminhos(nomes)
        self.janela.vista.update()

    def testar_todos(self):
        if self.resultado is None:
            self.saida.setPlainText(self.resumo.text())
            return
        r = self.resultado
        validos = sum(c.valido for c in r.circuitos.values())
        linhas = [f"{validos} de {len(r.circuitos)} circuito(s) atendem os critérios verificados.",
                  "«Válido» não quer dizer que o projeto atende a norma inteira. A continuidade conferida é a do "
                  "caminho por eletrodutos no desenho, não um ensaio na obra.", ""]
        f = self._fiacao()
        for nome in sorted(r.circuitos, key=el.ordem):
            c = r.circuitos[nome]
            cont = f.continuidade.get(nome)
            if not self.janela.doc.projeto.eletrodutos:
                ligado = "continuidade não verificada (sem eletrodutos)"
            else:
                ligado = "continuidade ok" if cont and cont.ligado else "continuidade FALHOU"
            linhas.append(f"{nome}: {'ok' if c.valido else 'INVÁLIDO'} · In {c.disjuntor or 'INVÁLIDO'} A · "
                          f"{c.secao:g} mm² · ΔV {num(c.dv, 2)} % · DR {texto_dr(c.dr)} · {ligado}")
        linhas += ["", f"Todos os avisos ({len(r.avisos)}):"] + texto_avisos(r.avisos)
        self.saida.setPlainText("\n".join(linhas))

    def parametros(self):
        p = self.janela.doc.projeto
        resposta = self.janela.perguntar_parametros(asdict(el.config(p)), asdict(el.demanda(p)))
        if resposta:
            cfg, dem = resposta

            def fn(pj):
                el.definir_config(pj, **cfg)
                el.definir_demanda(pj, **dem)
            self.janela.aplicar("Parâmetros elétricos", fn)

    def documentos(self):
        """Demanda da entrada (Light), quadro de cargas e unifilar."""
        from .documentos_ui import DialogoDocumentos
        dialogo = DialogoDocumentos(self.janela)
        dialogo.exec()
        dialogo.deleteLater()

    def editar_quadro(self):
        resposta = self.janela.perguntar_quadro(el.quadros_do_projeto(self.janela.doc.projeto))
        if resposta:
            nome, campos = resposta
            self.janela.aplicar("Quadro", lambda p: el.alterar_quadro(p, nome, **campos))


def _botoes(dialogo):
    b = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    b.accepted.connect(dialogo.accept)
    b.rejected.connect(dialogo.reject)
    return b


class DialogoParametros(QDialog):
    NUMEROS = (("temperatura", "Temperatura ambiente (°C)"), ("agrupados", "Circuitos agrupados"),
               ("fp", "Fator de potência"), ("dv_terminal", "Queda máxima no circuito terminal (%)"),
               ("dv_total", "Queda máxima acumulada (%)"),
               ("limite_desequilibrio", "Aviso de desequilíbrio acima de (%) — critério de projeto"),
               ("penalidade_cruzamento", "Evitar cruzamento aceitando até (m) a mais — critério de projeto"),
               ("max_eletrodutos_caixa", "Máximo de eletrodutos por caixa de teto (4 a 16) — critério de projeto"))
    TEXTOS = (("norma", "Norma do projeto"), ("edicao", "Edição"), ("orgao", "Órgão ou concessionária"),
              ("preenchido_por", "Preenchido por"))

    def __init__(self, cfg: dict, dem: dict, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Parâmetros elétricos do projeto")
        self.cfg, self.dem = dict(cfg), dict(dem)
        form = QFormLayout(self)
        self.escolhas = {}
        for chave, rotulo, opcoes in (("sistema", "Sistema de tensão (V)", list(SISTEMAS)),
                                      ("esquema", "Esquema de aterramento", ESQUEMAS_PADRAO),
                                      ("isolacao", "Isolação", ["PVC", "EPR/XLPE"]),
                                      ("metodo", "Método de instalação", ["B1", "C"])):
            w = QComboBox()
            w.addItems(opcoes)
            w.setCurrentText(str(cfg[chave]))
            self.escolhas[chave] = w
            form.addRow(rotulo, w)
        self.numeros = {}
        for chave, rotulo in self.NUMEROS:
            w = QLineEdit(f"{cfg[chave]:g}".replace(".", ","))
            self.numeros[chave] = w
            form.addRow(rotulo, w)
        form.addRow(QLabel("<b>Fatores de demanda</b> (maior que 0 e no máximo 1; vazio = não definido, usa 1,00)"))
        self.textos = {}
        for chave, rotulo in self.TEXTOS:
            w = QLineEdit(str(dem[chave]))
            self.textos[chave] = w
            form.addRow(rotulo, w)
        self.fatores = {}
        for tipo in TIPOS:
            v = dem["fatores"].get(tipo)
            w = QLineEdit("" if v is None else f"{v:g}".replace(".", ","))
            self.fatores[tipo] = w
            form.addRow(tipo, w)
        aviso = QLabel("Sem fonte conferida carregada, todo fator preenchido sai como «não verificável». A demanda "
                       "da entrada pela Light (RECON-BT) fica em «Demanda e documentos».")
        aviso.setWordWrap(True)
        form.addRow(aviso)
        form.addRow(_botoes(self))

    def valores(self):
        """(config, demanda). Lança ValueError se um número estiver ilegível."""
        cfg = dict(self.cfg)
        cfg.update({k: w.currentText() for k, w in self.escolhas.items()})
        for chave, _ in self.NUMEROS:
            v = numero_digitado(self.numeros[chave].text(), self.cfg[chave])
            cfg[chave] = int(v) if chave in ("agrupados", "max_eletrodutos_caixa") else v
        dem = dict(self.dem)
        dem.update({k: w.text().strip() for k, w in self.textos.items()})
        dem["fatores"] = {t: numero_digitado(w.text()) for t, w in self.fatores.items() if w.text().strip()}
        return cfg, dem


class DialogoQuadro(QDialog):
    def __init__(self, quadros, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Quadro")
        self.quadros = {q.nome: q for q in quadros}
        form = QFormLayout(self)
        self.nome = QComboBox()
        self.nome.setEditable(True)
        self.nome.addItems(list(self.quadros) or [el.QUADRO_PADRAO])
        self.fases = QComboBox()
        for n, texto in ((1, "1 fase"), (2, "2 fases"), (3, "3 fases")):
            self.fases.addItem(texto, n)
        self.alimentado_por = QComboBox()
        self.comprimento = QLineEdit()
        self.idr = QCheckBox("IDR geral de 30 mA")
        self.secao = QComboBox()
        self.secao.addItem("automática", 0.0)
        for s in TABELAS.secoes:
            self.secao.addItem(f"{s:g} mm²", float(s))
        form.addRow("Quadro (escolha ou digite um novo)", self.nome)
        form.addRow("Fases", self.fases)
        form.addRow("Alimentado por", self.alimentado_por)
        form.addRow("Comprimento do alimentador (m; 0 = medir na planta)", self.comprimento)
        form.addRow("Seção do alimentador", self.secao)
        form.addRow("", self.idr)
        form.addRow(_botoes(self))
        self.nome.currentTextChanged.connect(self._carregar)
        self._carregar(self.nome.currentText())

    def _carregar(self, nome):
        q = self.quadros.get(nome.strip())
        self.alimentado_por.clear()
        self.alimentado_por.addItem("(ponto de entrega)", "")
        for outro in self.quadros:
            if outro != nome.strip():
                self.alimentado_por.addItem(outro, outro)
        self.fases.setCurrentIndex(self.fases.findData(q.fases if q else 2))
        self.alimentado_por.setCurrentIndex(max(self.alimentado_por.findData(q.pai if q else ""), 0))
        self.comprimento.setText(f"{q.comprimento:g}".replace(".", ",") if q else "0")
        self.idr.setChecked(bool(q and q.idr_geral))
        self.secao.setCurrentIndex(max(self.secao.findData(float(q.secao_manual) if q else 0.0), 0))

    def valores(self):
        return self.nome.currentText().strip(), {
            "fases": self.fases.currentData(), "pai": self.alimentado_por.currentData(),
            "comprimento": numero_digitado(self.comprimento.text()), "idr_geral": self.idr.isChecked(),
            "secao_manual": self.secao.currentData()}
