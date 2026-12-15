# SPDX-License-Identifier: GPL-3.0-or-later
"""Painéis de avisos (clique leva ao item) e da relação de cabos, com exportação em CSV."""
from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import (QAbstractItemView, QHBoxLayout, QHeaderView, QLabel, QListWidget, QListWidgetItem,
                               QPushButton, QTableWidget, QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from ..calculo import cabos
from ..calculo.circuitos import Aviso, ErroCalculo
from ..calculo.do_projeto import calcular_projeto
from ..calculo.fiacao import calcular_fiacao
from ..modelo import eletrico as el
from .painel_circuitos import AMBAR, GRAVIDADE, VERMELHO, num


class PainelAvisos(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.avisos: list = []
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        self.resumo = QLabel("")
        v.addWidget(self.resumo)
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        self.lista.itemClicked.connect(
            lambda i: QTimer.singleShot(0, self, lambda linha=self.lista.row(i): self.ir_para(linha)))
        v.addWidget(self.lista)

    def atualizar(self):
        try:
            todos = calcular_projeto(self.janela.doc.projeto, self.janela.catalogo).avisos
        except ErroCalculo as e:
            self.avisos = []
            self.lista.clear()
            self.resumo.setText(str(e))
            return
        ordem = {"erro": 0, "aviso": 1, "nota": 2}
        do_lancamento = [Aviso("lancamento", "aviso", "Lançamento", x, tuple(re.findall(r"\((e\d+)\)", x)))
                         for x in self.janela.avisos_do_lancamento()]
        ditos = {i for a in do_lancamento for i in a.itens}
        longos = any("sem caixa de passagem" in a.texto for a in do_lancamento)
        todos = [a for a in todos if not (a.codigo in ("caixa-cheia", "ponto-sem-ligacao") and set(a.itens) <= ditos
                                          or a.codigo == "trecho-longo" and longos)]
        self.avisos = do_lancamento + sorted(todos, key=lambda a: ordem[a.gravidade])
        self.lista.clear()
        for a in self.avisos:
            i = QListWidgetItem(f"[{GRAVIDADE[a.gravidade]}] {a.local}: {a.texto}")
            if a.gravidade != "nota":
                i.setForeground(QBrush(VERMELHO if a.gravidade == "erro" else AMBAR))
            self.lista.addItem(i)
        contagem = {g: sum(a.gravidade == g for a in self.avisos) for g in ordem}
        self.resumo.setText(f"{contagem['erro']} erro(s), {contagem['aviso']} aviso(s), {contagem['nota']} nota(s). "
                            "Clique num aviso para ver o item na planta.")

    def itens_do_aviso(self, a) -> list:
        p, cat = self.janela.doc.projeto, self.janela.catalogo
        apontados = [i for i in a.itens if p.item(i) is not None]
        if apontados:
            return apontados
        duto = re.search(r"[Ee]letroduto (d\d+)", a.texto)
        if duto and p.eletroduto(duto.group(1)):
            return [duto.group(1)]
        if el.circuito(p, a.local) is not None:
            pontos = [e.id for e in el.pontos_de(p, cat, a.local)]
            if a.codigo == "sem-continuidade" and p.eletrodutos:
                cont = calcular_fiacao(p, cat).continuidade.get(a.local)
                if cont and cont.soltos:
                    return list(cont.soltos)
            return pontos
        quadros = [e.id for e in p.elementos if e.tipo == "quadro" and e.params.get("nome_qd") == a.local]
        if quadros:
            return quadros
        if a.codigo == "interruptor-sem-comando":
            usados = {i for c in p.comandos for i in c.interruptores}
            return [e.id for e in p.elementos if el.comanda(cat, e) and e.id not in usados]
        if a.codigo == "ponto-sem-circuito":
            return [e.id for e in p.elementos if el.tem_carga(cat, e) and not e.params["circuito"].strip()]
        return []

    def ir_para(self, linha):
        if not 0 <= linha < len(self.avisos):
            return
        ids = self.itens_do_aviso(self.avisos[linha])
        if not ids:
            self.janela.mensagem.setText("Este aviso é do projeto inteiro: não há um item específico na planta.")
            return
        p = self.janela.doc.projeto
        pav = p.pav_do_item(p.item(ids[0]))
        self.janela.ativar_pavimento(pav)
        self.janela.vista.selecionar_ferramenta()
        self.janela.vista.selecionar([i for i in ids if p.pav_do_item(p.item(i)) == pav])


def _tabela(colunas):
    t = QTableWidget(0, len(colunas))
    t.setHorizontalHeaderLabels(colunas)
    t.verticalHeader().setVisible(False)
    t.setEditTriggers(QAbstractItemView.NoEditTriggers)
    t.setSelectionBehavior(QAbstractItemView.SelectRows)
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
    return t


def _preencher(t, linhas):
    t.setRowCount(len(linhas))
    for r, linha in enumerate(linhas):
        for c, texto in enumerate(linha):
            t.setItem(r, c, QTableWidgetItem(str(texto)))
    t.resizeColumnsToContents()


class PainelCabos(QWidget):
    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.relacao = None
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 4, 4, 4)
        topo = QHBoxLayout()
        self.resumo = QLabel("")
        self.resumo.setWordWrap(True)
        topo.addWidget(self.resumo, 1)
        b = QPushButton("Exportar CSV…")
        b.clicked.connect(lambda _=False: self.exportar())
        topo.addWidget(b)
        v.addLayout(topo)
        abas = QTabWidget()
        self.totais = _tabela(["Função", "Seção (mm²)", "Tipo", "Líquido (m)", "Compra com sobra (m)"])
        self.trechos = _tabela(["Circuito", "Quadro", "Trecho", "Eletroduto", "Função", "Fase", "Seção (mm²)", "Tipo",
                                "Cor (sugestão)", "Metros", "Origem"])
        abas.addTab(self.totais, "Totais")
        abas.addTab(self.trechos, "Cabo a cabo")
        v.addWidget(abas)

    def atualizar(self):
        try:
            self.relacao = r = cabos.relacao(self.janela.doc.projeto, self.janela.catalogo)
        except ErroCalculo as e:
            self.relacao = None
            _preencher(self.totais, [])
            _preencher(self.trechos, [])
            self.resumo.setText(str(e))
            return
        _preencher(self.totais, [[t.funcao, f"{t.secao:g}".replace(".", ","), t.tipo, num(t.liquido, 2),
                                  num(t.compra, 2)] for t in r.totais])
        linhas = r.trechos + r.alimentadores + r.estimados
        _preencher(self.trechos, [[l.circuito, l.quadro, l.trecho, l.eletroduto, l.funcao, l.fase,
                                   f"{l.secao:g}".replace(".", ","), l.tipo, l.cor, num(l.metros, 2), l.origem]
                                  for l in linhas])
        texto = (f"Comprimentos pelo traçado: curva mais descidas (trecho antigo: segmentos retos), sem pontas de "
                 f"ligação; compra com "
                 f"{r.sobra * 100:.0f} % de sobra. Seções de referência: conferir com o responsável técnico.")
        if r.estimados:
            nomes = ", ".join(dict.fromkeys(l.circuito for l in r.estimados))
            texto += f" <b>Fora dos totais (sem caminho completo de eletrodutos; veja a coluna Origem): {nomes}.</b>"
        self.resumo.setText(texto)

    def exportar(self):
        if self.relacao is None:
            self.atualizar()
        if self.relacao is None:
            return
        caminho = self.janela.perguntar_arquivo_csv()
        if not caminho:
            return
        try:
            Path(caminho).write_text(cabos.csv(self.relacao), encoding="utf-8-sig")
        except OSError as e:
            self.janela.mostrar_erro(f"Não foi possível gravar o CSV: {e}")
            return
        self.janela.mensagem.setText(f"Relação de cabos exportada para {caminho}")
