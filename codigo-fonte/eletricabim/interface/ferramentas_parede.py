# SPDX-License-Identifier: GPL-3.0-or-later
"""Ferramentas de parede: desenho (retângulo, eixo), edição, medir e o filtro da seleção."""
from __future__ import annotations

import math

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QPen
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QVBoxLayout

from ..modelo import geometria as geo
from ..modelo import linha_parede, paredes
from ..modelo import operacoes as op
from ..modelo.projeto import Abertura, Ambiente, Eixo, Elemento, Eletroduto, Fundo, Laje, Parede, Pilar, Sapata, Viga
from .ferramentas import AZUL, Ferramenta


class Retangulo(Ferramenta):
    dica = ("Retângulo: clique o primeiro canto e o canto oposto, ou digite @largura;profundidade. Botão direito "
            "ou Esc termina.")
    opcoes = "retangulo"
    usa_guias = True

    def valor(self, v):
        self.vista.mensagem.emit("No retângulo, digite o canto oposto como @largura;profundidade.")
        return True

    def ponto(self, q):
        if not self.pontos:
            self.pontos = [q]
            return
        espessura, altura, tipo = self.vista.janela.barra_opcoes.dimensoes()
        medida = self.vista.janela.barra_opcoes.linha()
        c1, pav = self.pontos[0], self.vista.pav

        def criar(p):
            cantos = linha_parede.retangulo(c1, q, espessura, medida)
            feitas = 0
            for a, b in zip(cantos, cantos[1:] + cantos[:1]):
                for ini, fim in linha_parede.trechos_que_faltam(p, pav, a, b, espessura):
                    op.nova_parede(p, pav, ini, fim, espessura, altura, tipo)
                    feitas += 1
            if not feitas:
                raise op.ErroOperacao("Esse retângulo já está todo desenhado.")
        if self.executar("Retângulo de paredes", criar):
            self.pontos = []

    def voltar(self):
        self.pontos = []

    def pintar(self, p):
        if self.pontos:
            a, b = self.pontos[0], self.vista.cursor_mundo
            p.setPen(QPen(AZUL, 1.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            caixa = QRectF(self.vista.para_tela(a), self.vista.para_tela(b)).normalized()
            p.drawRect(caixa)
            largura, altura = abs(b[0] - a[0]), abs(b[1] - a[1])
            p.drawText(caixa.center(), f"{largura:.2f} × {altura:.2f} m".replace(".", ","))


class CriarEixo(Ferramenta):
    dica = "Eixo de referência: clique ou digite os dois pontos. O nome é automático e muda nas propriedades."
    usa_guias = True

    def ponto(self, q):
        if not self.pontos:
            self.pontos = [q]
            return
        a = self.pontos[0]
        if self.executar("Eixo", lambda p: op.novo_eixo(p, a, q)):
            self.pontos = []

    def voltar(self):
        self.pontos = []

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.vista.cursor_mundo)


# -- edição ------------------------------------------------------------------------

class _PorCliques(Ferramenta):
    """Ferramentas que escolhem paredes pelo clique, sem encaixe."""
    usa_snap = False

    def _parede_sob(self, q):
        p, v = self.doc.projeto, self.vista
        livres = {c.nome for c in p.camadas if c.visivel and not c.travada}
        achados = [(geo.distancia_segmento(q, (w.x1, w.y1), (w.x2, w.y2)), w) for w in p.paredes_do(v.pav)
                   if w.camada in livres]
        achados = [(d, w) for d, w in achados if d <= w.espessura / 2 + 7 / v.zoom]
        return min(achados, key=lambda x: x[0])[1] if achados else None

    def _linha_sob(self, q):
        """Parede ou eixo sob o ponto."""
        w = self._parede_sob(q)
        if w is not None:
            return w
        return next((e for e in self.doc.projeto.eixos
                     if geo.distancia_segmento(q, (e.x1, e.y1), (e.x2, e.y2)) <= 7 / self.vista.zoom), None)

    def _avisar(self, texto):
        self.vista.mensagem.emit(texto)

    def _marcar(self, p, ident):
        item = self.doc.projeto.item(ident) if ident else None
        if item is not None:
            p.setPen(QPen(QColor(22, 163, 74, 150), 5))
            p.drawLine(self.vista.para_tela((item.x1, item.y1)), self.vista.para_tela((item.x2, item.y2)))


class Aparar(_PorCliques):
    dica = ("Aparar/estender: clique a referência (parede ou eixo); depois cada parede, no trecho que fica. Botão "
            "direito ou Esc termina.")
    referencia = None

    def ponto(self, q):
        if self.referencia is None or self.doc.projeto.item(self.referencia) is None:
            item = self._linha_sob(q)
            if item is None:
                self._avisar("Clique numa parede ou num eixo para servir de referência.")
            else:
                self.referencia = item.id
                self._avisar("Agora clique em cada parede, no trecho que deve ficar. Esc termina.")
            return
        w = self._parede_sob(q)
        if w is None:
            self._avisar("Clique numa parede.")
            return
        ref, alvo = self.referencia, w.id
        self.executar("Aparar/estender", lambda p: paredes.aparar_estender(p, self.cat, ref, alvo, q))

    def pintar(self, p):
        self._marcar(p, self.referencia)


class Unir(_PorCliques):
    dica = "Unir cantos: clique duas paredes, nos trechos que ficam. Botão direito ou Esc termina."
    primeira = None

    def ponto(self, q):
        w = self._parede_sob(q)
        if w is None:
            self._avisar("Clique numa parede.")
            return
        if self.primeira is None or self.doc.projeto.parede(self.primeira[0]) is None:
            self.primeira = (w.id, q)
            self._avisar("Clique na outra parede, no trecho que deve ficar.")
            return
        (a, clique_a), b = self.primeira, w.id
        self.primeira = None
        self.executar("Unir cantos", lambda p: paredes.unir(p, self.cat, a, clique_a, b, q))

    def pintar(self, p):
        self._marcar(p, self.primeira and self.primeira[0])


class Alinhar(_PorCliques):
    dica = ("Alinhar: clique a linha de referência (face ou eixo); depois a face da parede a mover. Botão direito "
            "ou Esc termina.")
    referencia = None                       # (a, b) da linha escolhida

    def ponto(self, q):
        if self.referencia is None:
            item = self._linha_sob(q)
            if item is None:
                self._avisar("Clique numa face, no eixo de uma parede ou num eixo de referência.")
                return
            a, b = (item.x1, item.y1), (item.x2, item.y2)
            if hasattr(item, "espessura"):                  # a face ou o eixo mais perto do clique
                ux, uy, _ = geo.eixo(item)
                desvio = (q[0] - item.x1) * -uy + (q[1] - item.y1) * ux
                fora = min((-item.espessura / 2, 0.0, item.espessura / 2), key=lambda c: abs(desvio - c))
                a, b = ((x - uy * fora, y + ux * fora) for x, y in (a, b))
            self.referencia = (a, b)
            self._avisar("Agora clique na face (ou no eixo) da parede que deve se mover.")
            return
        w = self._parede_sob(q)
        if w is None:
            self._avisar("Clique numa parede.")
            return
        (a, b), alvo = self.referencia, w.id
        if self.executar("Alinhar", lambda p: paredes.alinhar(p, self.cat, alvo, a, b, q)):
            self.referencia = None

    def pintar(self, p):
        if self.referencia:
            p.setPen(QPen(QColor(22, 163, 74, 200), 1.5, Qt.DashLine))
            p.drawLine(*(self.vista.para_tela(x) for x in self.referencia))


class Paralela(_PorCliques):
    dica = "Paralela: digite a distância; clique a parede e depois o lado. Botão direito ou Esc termina."
    opcoes = "paralela"
    distancia = None
    escolhida = None

    def valor(self, v):
        if not 0 < v <= paredes.MAXIMO:
            self._avisar("A distância vai de pouco mais que zero a 200 m.")
        else:
            self.distancia = v
            self._avisar(f"Distância {v:.2f} m. Clique a parede e depois o lado.".replace(".", ",", 1))
        return True

    def ponto(self, q):
        if self.distancia is None:
            self._avisar("Digite primeiro a distância e tecle Enter.")
            return
        if self.escolhida is None or self.doc.projeto.parede(self.escolhida) is None:
            w = self._parede_sob(q)
            if w is None:
                self._avisar("Clique numa parede.")
            else:
                self.escolhida = w.id
                self._avisar("Clique do lado em que a nova parede deve ficar.")
            return
        w = self.doc.projeto.parede(self.escolhida)
        ux, uy, _ = geo.eixo(w)
        lado = 1 if ux * (q[1] - w.y1) - uy * (q[0] - w.x1) >= 0 else -1
        alvo, d = w.id, self.distancia
        medida = self.vista.janela.barra_opcoes.medidas.currentData()
        self.escolhida = None
        self.executar("Parede paralela", lambda p: paredes.paralela(p, alvo, d, lado, medida))

    def pintar(self, p):
        self._marcar(p, self.escolhida)


class Dividir(_PorCliques):
    dica = "Dividir: clique o ponto da parede onde ela deve ser cortada. Botão direito ou Esc termina."
    usa_snap = True

    def pressionar(self, bruto, modificadores):
        self.mover(bruto)
        w = self._parede_sob(bruto)
        if w is None:
            self._avisar("Clique numa parede.")
            return
        alvo, onde = w.id, self.vista.cursor_mundo
        self.executar("Dividir parede", lambda p: paredes.dividir(p, self.cat, alvo, onde))


class Espelhar(Ferramenta):
    dica = "Espelhar: indique dois pontos do eixo de espelhamento. Botão direito ou Esc cancela."
    opcoes = "espelhar"
    usa_guias = True

    def ponto(self, q):
        if not self.pontos:
            self.pontos = [q]
            return
        a, ids, novos = self.pontos[0], list(self.vista.selecao), []
        manter = self.vista.janela.barra_opcoes.manter.isChecked()
        if self.executar("Espelhar", lambda p: novos.extend(paredes.espelhar(p, self.cat, ids, a, q, manter))):
            self.vista.selecionar_ferramenta()
            self.vista.selecionar(novos)
        else:
            self.pontos = []

    def voltar(self):
        self.pontos = []

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.vista.cursor_mundo)


class Medir(Ferramenta):
    dica = "Medir: clique dois pontos. Nada é criado. Botão direito ou Esc termina."

    def ponto(self, q):
        if len(self.pontos) != 1:
            self.pontos = [q]
            self.vista.mensagem.emit("Clique o segundo ponto.")
            return
        a = self.pontos[0]
        self.pontos = [a, q]
        dx, dy = q[0] - a[0], q[1] - a[1]
        angulo = math.degrees(math.atan2(dy, dx)) % 360
        texto = f"Distância {math.dist(a, q):.2f} m  ·  ΔX {dx:.2f} m  ·  ΔY {dy:.2f} m".replace(".", ",")
        self.vista.mensagem.emit(f"{texto}  ·  ângulo {angulo:.0f}°")

    @property
    def anterior(self):
        return self.pontos[0] if self.pontos else None

    def voltar(self):
        self.pontos = []

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.pontos[1] if len(self.pontos) == 2 else self.vista.cursor_mundo)


# -- filtro da seleção --------------------------------------------------------------

def categorias_da_selecao(projeto, cat, ids) -> dict:
    """{categoria: [ids]} dos itens selecionados."""
    nomes = {Parede: "Paredes", Abertura: "Portas e janelas", Eletroduto: "Eletrodutos", Ambiente: "Ambientes",
             Eixo: "Eixos", Fundo: "Fundos", Pilar: "Pilares", Sapata: "Sapatas",
             Viga: "Vigas", Laje: "Lajes"}
    saida: dict = {}
    for ident in ids:
        item = projeto.item(ident)
        if item is None:
            continue
        if isinstance(item, Elemento):
            nome = "Pontos: " + (cat[item.tipo]["categoria"] if item.tipo in cat else "outros")
        else:
            nome = nomes[type(item)]
        saida.setdefault(nome, []).append(ident)
    return saida


class DialogoFiltro(QDialog):
    def __init__(self, contagem: dict, pai=None):
        super().__init__(pai)
        self.setWindowTitle("Filtrar seleção")
        v = QVBoxLayout(self)
        self.caixas = {}
        for nome, quantos in contagem.items():
            c = QCheckBox(f"{nome}  ({quantos})")
            c.setChecked(True)
            v.addWidget(c)
            self.caixas[nome] = c
        botoes = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        botoes.accepted.connect(self.accept)
        botoes.rejected.connect(self.reject)
        v.addWidget(botoes)
        self.setMinimumWidth(320)

    def marcados(self) -> set:
        return {nome for nome, c in self.caixas.items() if c.isChecked()}
