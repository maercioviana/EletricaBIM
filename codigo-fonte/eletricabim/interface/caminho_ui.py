# SPDX-License-Identifier: GPL-3.0-or-later
"""Ligar interruptor (janela de tipos) e Verificar caminho (resultado por ponto, com as ligações sugeridas)."""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QBrush
from PySide6.QtWidgets import (QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton,
                               QTableWidgetItem, QVBoxLayout)

from ..calculo import caminho, fiacao
from ..calculo.circuitos import ErroCalculo
from ..modelo import eletrodutos as ed
from . import icones
from .painel_circuitos import VERMELHO
from .paineis_eletricos import _tabela

# (rótulo, tipo do catálogo, função, teclas ou None para «as que já tem»)
_DE_PAREDE = (
    ("Simples, 1 tecla", "interruptor", "Simples", 1),
    ("Simples, 2 teclas", "interruptor", "Simples", 2),
    ("Simples, 3 teclas", "interruptor", "Simples", 3),
    ("Paralelo (three-way)", "interruptor", "Paralelo", None),
    ("Intermediário (four-way)", "interruptor", "Intermediário", None),
    ("Dimmer", "interruptor", "Dimmer", 1),
    ("Interruptor simples com tomada", "interruptor_tomada", "Simples", None),
    ("Interruptor paralelo com tomada", "interruptor_tomada", "Paralelo", None),
    ("Sensor de presença", "sensor_presenca", "Simples", None),
    ("Fotocélula", "fotocelula", "Simples", None),
    ("Minuteria", "minuteria", "Simples", None),
)


class DialogoInterruptor(QDialog):
    """O tipo do interruptor que vai comandar as luzes, com o símbolo que sai na planta."""

    def __init__(self, janela, luzes, chave):
        super().__init__(janela)
        self.setWindowTitle("Ligar interruptor")
        p, cat = janela.doc.projeto, janela.catalogo
        e = p.elemento(chave)
        outros = sum(chave in c.interruptores and not set(c.luzes) <= set(luzes) for c in p.comandos)
        precisa = min(3, max(int(e.params.get("teclas", 1)), outros + 1))
        opcoes = _DE_PAREDE if cat[e.tipo]["montagem"] == "parede" else ((cat[e.tipo]["nome"], e.tipo, "Simples", None),)
        self.opcoes = [(r, t, f, n or precisa) for r, t, f, n in opcoes if t in cat]
        v = QVBoxLayout(self)
        texto = QLabel(f"{caminho.nome(cat, e)} vai comandar: "
                       + ", ".join(caminho.nome(cat, p.elemento(i)) for i in luzes) + "."
                       + (f"\nEle já comanda outro(s) {outros} grupo(s) de luzes: cada grupo usa uma tecla." if outros else ""))
        texto.setWordWrap(True)
        v.addWidget(texto)
        self.lista = QListWidget()
        self.lista.setIconSize(QSize(32, 32))
        for rotulo, tipo, funcao, teclas in self.opcoes:
            self.lista.addItem(QListWidgetItem(icones.icone_elemento(
                cat[tipo]["simbolo"], cat.normalizar(tipo, {"funcao": funcao, "teclas": teclas})), rotulo))
        agora = (e.tipo, e.params.get("funcao", "Simples"))
        iguais = [k for k, (_, t, f, _) in enumerate(self.opcoes) if (t, f) == agora]
        self.lista.setCurrentRow(next((k for k in iguais if self.opcoes[k][3] == precisa), iguais[0] if iguais else 0))
        self.lista.itemDoubleClicked.connect(self.accept)
        self.lista.setMinimumHeight(min(len(self.opcoes), 11) * 36 + 8)
        v.addWidget(self.lista)
        ajuda = QLabel("Paralelo ou intermediário: depois deste, clique no outro interruptor do mesmo comando.")
        ajuda.setWordWrap(True)
        v.addWidget(ajuda)
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)
        self.resize(440, self.sizeHint().height())

    def escolhido(self) -> tuple:
        return self.opcoes[max(self.lista.currentRow(), 0)][1:]


class JanelaCaminho(QDialog):
    """Fica aberta ao lado da planta: clicar num ponto ou numa sugestão mostra onde é."""
    COLUNAS = ("Situação", "Circuito", "Ponto", "Caminho")

    def __init__(self, janela):
        super().__init__(janela)
        self.janela, self.ids, self.resultados, self.sugestoes = janela, None, [], []
        self.setWindowTitle("Verificar caminho")
        v = QVBoxLayout(self)
        self.resumo = QLabel()
        self.resumo.setWordWrap(True)
        v.addWidget(self.resumo)
        self.tabela = _tabela(self.COLUNAS)
        self.tabela.setWordWrap(True)
        self.tabela.horizontalHeader().setStretchLastSection(True)
        self.tabela.cellClicked.connect(lambda linha, _: self._mostrar([self.resultados[linha].ponto]))
        v.addWidget(self.tabela, 3)
        self.titulo = QLabel("Ligações sugeridas (desmarque o que não quiser):")
        v.addWidget(self.titulo)
        self.lista = QListWidget()
        self.lista.setWordWrap(True)
        self.lista.itemClicked.connect(lambda i: self._mostrar(self.sugestoes[self.lista.row(i)].itens))
        v.addWidget(self.lista, 2)
        self.motivos = QLabel()
        self.motivos.setWordWrap(True)
        v.addWidget(self.motivos)
        linha = QHBoxLayout()
        self.b_ligar = QPushButton("Ligar os marcados")
        self.b_ligar.clicked.connect(self.ligar)
        de_novo = QPushButton("Verificar de novo")
        de_novo.clicked.connect(self.verificar)
        fechar = QPushButton("Fechar")
        fechar.clicked.connect(self.close)
        for b in (self.b_ligar, de_novo, fechar):
            b.setAutoDefault(False)
            linha.addWidget(b)
        linha.insertStretch(2)
        v.addLayout(linha)
        self.resize(760, 520)

    def abrir(self, ids=None) -> None:
        """``ids``: só estes itens; None: o projeto inteiro."""
        self.ids = ids
        if self.verificar():
            self.show()
            self.raise_()

    def verificar(self) -> bool:
        p, cat = self.janela.doc.projeto, self.janela.catalogo
        try:
            self.resultados = caminho.verificar(p, cat, self.ids)
            self.sugestoes, motivos = caminho.sugerir(p, cat, self.resultados)
        except ErroCalculo as e:
            self.janela.mostrar_erro(str(e))
            return False
        falhas = sum(not r.ok for r in self.resultados)
        onde = "na seleção" if self.ids is not None else "no projeto"
        if not self.resultados:
            self.resumo.setText(f"Não há ponto de luz, tomada, interruptor ou quadro {onde}.")
        elif falhas:
            self.resumo.setText(f"{falhas} de {len(self.resultados)} item(ns) {onde} sem caminho completo. Clique numa "
                                "linha para ver na planta.")
        else:
            self.resumo.setText(f"Os {len(self.resultados)} item(ns) {onde} têm caminho completo.")
        self.tabela.setRowCount(len(self.resultados))
        for k, r in enumerate(self.resultados):
            textos = ("Completo" if r.ok else "Falha", r.circuito or ("alimentador" if p.elemento(r.ponto).tipo == "quadro" else "nenhum"),
                      caminho.nome(cat, p.elemento(r.ponto)), r.texto)
            for c, texto in enumerate(textos):
                celula = QTableWidgetItem(texto)
                if not r.ok and c == 0:
                    celula.setForeground(QBrush(VERMELHO))
                self.tabela.setItem(k, c, celula)
        for c in range(3):
            self.tabela.resizeColumnToContents(c)
        self.tabela.resizeRowsToContents()
        self.lista.clear()
        for s in self.sugestoes:
            i = QListWidgetItem(s.texto)
            i.setFlags(i.flags() | Qt.ItemIsUserCheckable)
            i.setCheckState(Qt.Checked)
            self.lista.addItem(i)
        for w in (self.titulo, self.lista):
            w.setVisible(bool(self.sugestoes))
        self.b_ligar.setEnabled(bool(self.sugestoes))
        self.motivos.setText("\n".join(motivos[:3]) + (f"\nE mais {len(motivos) - 3}; todos estão em Avisos depois de "
                                                       "ligar." if len(motivos) > 3 else ""))
        self.motivos.setVisible(bool(motivos))
        return True

    def ligar(self) -> None:
        marcadas = [s for k, s in enumerate(self.sugestoes) if self.lista.item(k).checkState() == Qt.Checked]
        j = self.janela
        if marcadas and j.aplicar("Ligar o que falta", lambda p: caminho.aplicar(p, j.catalogo, marcadas)):
            self.verificar()
            j.mensagem.setText(self.resumo.text())
        elif marcadas:                                        # o projeto mudou depois da verificação
            self.resumo.setText(j.mensagem.text() + " Clique em «Verificar de novo».")

    def _mostrar(self, ids) -> None:
        j = self.janela
        p = j.doc.projeto
        ids = [i for i in ids if p.elemento(i) is not None]
        if not ids:
            self.resumo.setText("Este item já foi apagado. Clique em «Verificar de novo».")
            return
        e = p.elemento(ids[0])
        j.ativar_pavimento(e.pav)
        j.vista.selecionar_ferramenta()
        j.vista.selecionar([i for i in ids if p.elemento(i).pav == e.pav])
        j.vista.centralizar((e.x, e.y))


class ControleCaminho:
    def __init__(self, janela):
        self.janela = janela
        self.tela = None

    def abrir(self, ids=None) -> None:
        if self.tela is None:
            self.tela = JanelaCaminho(self.janela)
        self.tela.abrir(ids)

    def escolher(self, luzes, chave):
        d = DialogoInterruptor(self.janela, luzes, chave)
        return d.escolhido() if d.exec() else None

    def ligar(self, luzes, chave) -> str:
        """Pergunta o tipo e liga. "" se nada mudou; "par" se falta o outro interruptor; "feito"."""
        j = self.janela
        escolha = self.escolher(luzes, chave)
        if escolha is None:
            return ""
        if not j.aplicar("Ligar interruptor", lambda p: ed.ligar_interruptor(p, j.catalogo, luzes, chave, *escolha)):
            return ""
        p = j.doc.projeto
        comando = next(c for c in p.comandos if luzes[0] in c.luzes)
        if fiacao._cadeia([p.elemento(i) for i in comando.interruptores]) is None:
            j.mensagem.setText("Ligado. Falta o par: clique no outro interruptor deste comando, ou Esc para deixar assim.")
            return "par"
        self._conferir(comando)
        return "feito"

    def _conferir(self, comando) -> None:
        """Com o comando pronto: a energia chega ao interruptor e dele à luz? Se não, propõe os eletrodutos."""
        j = self.janela
        p, cat = j.doc.projeto, j.catalogo
        falhas = [r for r in caminho.verificar(p, cat, comando.luzes) if not r.ok]
        if not falhas:
            j.mensagem.setText("Interruptor ligado e energizado: o caminho quadro, interruptor e luz está completo.")
            return
        sugestoes, motivos = caminho.sugerir(p, cat, falhas)
        if not sugestoes:
            self.abrir(list(comando.luzes))
            j.mensagem.setText("Interruptor ligado às luzes, mas sem energia. " + " ".join(
                dict.fromkeys(motivos or [r.texto for r in falhas])))
            return
        texto = ("\n".join(dict.fromkeys(r.texto for r in falhas)) + "\n\nLigação sugerida:\n"
                 + "\n".join(s.texto for s in sugestoes) + "\n\nCriar esses eletrodutos agora?")
        if not j.perguntar_confirmacao("O interruptor não está energizado", texto):
            j.mensagem.setText("Interruptor ligado às luzes, ainda sem energia do quadro. Use «Verificar caminho» quando "
                               "quiser completar.")
        elif j.aplicar("Energizar interruptor", lambda p: caminho.aplicar(p, cat, sugestoes)):
            sobrou = [r for r in caminho.verificar(j.doc.projeto, cat, comando.luzes) if not r.ok]
            if sobrou:
                self.abrir(list(comando.luzes))
            else:
                j.mensagem.setText("Interruptor ligado e energizado: o caminho quadro, interruptor e luz está completo.")
