# SPDX-License-Identifier: GPL-3.0-or-later
"""Ferramentas da planta. Cada alteração é um passo de desfazer."""
from __future__ import annotations

import math
from dataclasses import replace

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen, QPolygonF

from ..arquivos import fundos
from ..desenho import planta
from ..modelo import eletrico as el
from ..modelo import eletrodutos as ed
from ..modelo import esquadrias
from ..modelo import estrutura
from ..modelo import regras, tracado, vistas
from ..modelo import geometria as geo
from ..modelo import linha_parede, paredes
from ..modelo import operacoes as op
from ..modelo.projeto import Abertura
from . import comandos

AZUL = QColor("#2563eb")


class Ferramenta:
    dica = ""
    usa_snap = True
    usa_guias = False          # guias de alinhamento com as pontas das paredes
    opcoes = None              # modo da barra de opções, se a ferramenta a usa

    def __init__(self, vista):
        self.vista = vista
        self.pontos: list = []

    @property
    def doc(self):
        return self.vista.doc

    @property
    def cat(self):
        return self.vista.catalogo

    @property
    def anterior(self):
        return self.pontos[-1] if self.pontos else None

    def executar(self, descricao, fn):
        """Executa no documento; recusas viram mensagem. Devolve True se deu certo."""
        try:
            self.doc.executar(descricao, fn)
            self.vista.janela.limpar_recusa()
            return True
        except (op.ErroOperacao, fundos.ErroFundo) as e:
            self.vista.janela.recusar(str(e))
            return False

    def voltar(self):
        """Backspace com a linha de comando vazia."""

    def opcoes_mudaram(self):
        """O usuário mexeu na barra de opções."""

    def mover(self, bruto):
        self.vista.guias = []
        self.vista.cursor_mundo, self.vista.snap_atual = (
            self.vista.ajustar_ponto(bruto, self.anterior, guias=self.usa_guias) if self.usa_snap
            else (bruto, None))

    def pressionar(self, bruto, modificadores):
        self.mover(bruto)
        self.ponto(self.vista.cursor_mundo)

    def soltar(self, bruto, modificadores):
        pass

    def ponto(self, p):
        """Ponto confirmado, por clique ou digitado."""

    def valor(self, v: float) -> bool:
        """Número digitado sozinho. True se a ferramenta usa."""
        return False

    def concluir(self):
        self.vista.selecionar_ferramenta()

    def cancelar(self):
        self.vista.selecionar_ferramenta()

    def pintar(self, p):
        pass

    def _elastico(self, p, a, b, rotulo=None):
        p.setPen(QPen(AZUL, 1.5, Qt.DashLine))
        qa, qb = self.vista.para_tela(a), self.vista.para_tela(b)
        p.drawLine(qa, qb)
        p.drawText(QPointF((qa.x() + qb.x()) / 2 + 8, (qa.y() + qb.y()) / 2 - 8),
                   rotulo or f"{math.dist(a, b):.2f} m".replace(".", ","))


class Selecionar(Ferramenta):
    dica = ("Selecione: clique, Shift soma; arraste uma janela. Numa parede selecionada, clique nos números para mudar "
            "as medidas, arraste o meio para deslocá-la ou uma ponta para movê-la.")
    usa_snap = False

    def __init__(self, vista):
        super().__init__(vista)
        self.inicio = self.atual = None
        self.ponta = None                    # (parede, índice) sendo arrastada
        self.alca = None                     # (eletroduto, tipo, índice, ponto) sendo arrastada
        self.corpo = None                    # id da parede selecionada sendo arrastada pelo meio
        self.vao = None                      # (id da esquadria arrastada, distância do clique ao centro dela)

    def _ponta_sob(self, p):
        ident, pontas = self.vista.pontas_editaveis()
        for i, q in enumerate(pontas):
            if math.dist(p, q) <= 8 / self.vista.zoom:
                return ident, i
        return None

    def _vizinhas(self) -> list:
        """Os pontos que ficam parados e ligados à ponta arrastada: a outra ponta, ou os cantos vizinhos."""
        _, pontas = self.vista.pontas_editaveis()
        if not self.ponta or self.ponta[1] >= len(pontas):
            return []
        i = self.ponta[1]
        if len(pontas) == 2:
            return [pontas[1 - i]]
        return [pontas[i - 1], pontas[(i + 1) % len(pontas)]]

    def _alca_sob(self, p):
        for tipo, i, q in self.vista.alcas():
            if math.dist(p, q) <= 8 / self.vista.zoom:
                return self.vista.selecao[0], tipo, i, q
        return None

    def pressionar(self, bruto, modificadores):
        self.ponta = self._ponta_sob(bruto)
        self.alca = self._alca_sob(bruto)
        if self.ponta:
            self.vista.ponta_cota = self.ponta[1]          # a cota de comprimento passa a mover esta ponta
        self.corpo = None if self.ponta or self.alca or modificadores & Qt.ShiftModifier else self._corpo_sob(bruto)
        self.vao = None if modificadores & Qt.ShiftModifier else self._vao_sob(bruto)
        self.inicio = self.atual = bruto

    def _vao_sob(self, q):
        """A esquadria selecionada, se o clique caiu no vão dela."""
        if len(self.vista.selecao) != 1:
            return None
        p = self.doc.projeto
        ab = p.abertura(self.vista.selecao[0])
        if ab is None:
            return None
        w = p.parede(ab.parede)
        t, _ = geo.ancorar(w, q)
        folga = 5 / self.vista.zoom
        if (abs(t - ab.centro) > ab.largura / 2 + folga
                or geo.distancia_segmento(q, (w.x1, w.y1), (w.x2, w.y2)) > w.espessura / 2 + folga):
            return None
        return ab.id, t - ab.centro

    def _destino_do_vao(self, q):
        """(parede, centro, lado) para onde a esquadria arrastada iria, ou None."""
        p = self.doc.projeto
        ident, pega = self.vao
        ab = p.abertura(ident)
        a_vista = {c.nome for c in p.camadas if c.visivel}
        w = geo.parede_proxima([x for x in p.paredes_do(self.vista.pav) if x.camada in a_vista], q,
                               raio=10 / self.vista.zoom) if ab else None
        if w is None:
            return None
        t, lado = geo.ancorar(w, q)
        centro = t - pega if w.id == ab.parede else t       # na mesma parede ela não pula para o cursor
        if self.vista.grade_on:
            centro = round(centro / 0.05) * 0.05
        return w, centro, lado

    def previa_vao(self):
        """Como a esquadria arrastada ficaria se solta agora, ou None fora de parede."""
        if not self.vao or self.atual is None:
            return None
        destino = self._destino_do_vao(self.atual)
        if destino is None:
            return None
        w, centro, lado = destino
        p = self.doc.projeto
        ab = p.abertura(self.vao[0])
        falsa = replace(ab, parede=w.id, centro=centro, lado=ab.lado if w.id == ab.parede else lado)
        comprimento = geo.comprimento(w)
        cabe = (ab.largura / 2 - 1e-6 <= centro <= comprimento - ab.largura / 2 + 1e-6
                and esquadrias.cabe(p, w.id, centro, ab.largura, ab.id))
        return {"parede": w, "abertura": falsa, "cabe": cabe}

    def _soltar_vao(self, bruto):
        destino = self._destino_do_vao(bruto)
        ident = self.vao[0]
        self.vao = None
        if destino is None:
            self.vista.mensagem.emit("Solte a porta ou janela sobre uma parede.")
            return
        w, centro, lado = destino
        self.executar("Mover esquadria", lambda p: esquadrias.deslizar(p, ident, w.id, centro, lado))

    def _corpo_sob(self, p):
        if len(self.vista.selecao) != 1:
            return None
        w = self.doc.projeto.parede(self.vista.selecao[0])
        if w is None or geo.distancia_segmento(p, (w.x1, w.y1), (w.x2, w.y2)) > w.espessura / 2 + 3 / self.vista.zoom:
            return None
        return w.id

    def _afastamento(self, w, ate) -> float:
        """Quanto a parede anda de lado ao ser arrastada de ``self.inicio`` até ``ate``."""
        ux, uy, _ = geo.eixo(w)
        d = (ate[0] - self.inicio[0]) * -uy + (ate[1] - self.inicio[1]) * ux
        if self.vista.grade_on:
            d = round(d / 0.05) * 0.05
        return d

    def mover(self, bruto):
        self.vista.cursor_mundo, self.vista.snap_atual = bruto, None
        if self.ponta:
            vizinhas = self._vizinhas()
            self.vista.cursor_mundo, self.vista.snap_atual = self.vista.ajustar_ponto(
                bruto, vizinhas[0] if len(vizinhas) == 1 else None)
        if self.inicio is not None:
            self.atual = self.vista.cursor_mundo

    def soltar(self, bruto, modificadores):
        if self.inicio is None:
            return
        if self.vao:
            if math.dist(self.inicio, bruto) * self.vista.zoom > 4:
                self.inicio = None
                self._soltar_vao(bruto)
                return
            self.vao = None
        corpo, self.corpo = self.corpo, None
        if corpo and math.dist(self.inicio, bruto) * self.vista.zoom > 4:
            w = self.doc.projeto.parede(corpo)
            d = self._afastamento(w, bruto)
            self.inicio = None
            if abs(d) > 1e-6:
                self.executar("Deslocar parede", lambda p: paredes.deslocar(p, self.cat, corpo, d))
            return
        ini, self.inicio = self.inicio, None
        arrastou = math.dist(ini, bruto) * self.vista.zoom > 4
        if self.alca:
            (did, tipo, indice, q), self.alca = self.alca, None
            if arrastou:
                destino, _ = self.vista.ajustar_ponto(bruto, None)
                self._mover_alca(did, indice, destino)
            return
        if self.ponta:
            vizinhas = self._vizinhas()
            (ident, indice), self.ponta = self.ponta, None
            if arrastou:
                destino, _ = self.vista.ajustar_ponto(bruto, vizinhas[0] if len(vizinhas) == 1 else None)
                pj_ = self.doc.projeto
                if pj_.parede(ident):
                    self.executar("Mover ponta", lambda p: op.mover_ponta(p, ident, indice, destino))
                elif pj_.viga(ident):
                    self.executar("Mover ponta", lambda p: estrutura.mover_ponta_viga(p, ident, indice, destino))
                else:
                    self.executar("Mover canto", lambda p: estrutura.mover_vertice(p, ident, indice, destino))
            return
        somar = bool(modificadores & Qt.ShiftModifier)
        pj, v = self.doc.projeto, self.vista
        if arrastou:
            ids = planta.na_janela(v.tracos(), ini, bruto, cruzando=bruto[0] < ini[0])
            ok = {c.nome for c in pj.camadas if not c.travada}
            ids = [i for i in ids if pj.item(i).camada in ok]
        else:
            tol = 7 / v.zoom
            i = (planta.escolher(pj, self.cat, v.pav, bruto, tol, v.escala,
                                 v.selecao[0] if len(v.selecao) == 1 else None)
                 or planta.escolher_fundo(pj, v.pav, bruto, tol))
            ids = [i] if i else []
        if somar:
            atual = list(v.selecao)
            for i in ids:
                atual.remove(i) if i in atual else atual.append(i)
            ids = atual
        v.selecionar(ids)

    def _mover_alca(self, did, indice, destino):
        self.executar("Ajustar curva", lambda p: ed.mover_controle(p, did, indice, destino))

    def concluir(self):
        pass

    def cancelar(self):
        self.alca = self.corpo = self.vao = None
        self.inicio = self.ponta = None
        self.vista.selecionar([])

    def pintar(self, p):
        if self.inicio is None or self.atual is None:
            return
        if self.alca:
            self._elastico(p, self.alca[3], self.atual)
            return
        if self.ponta:
            for vizinha in self._vizinhas():
                self._elastico(p, vizinha, self.atual)
            return
        if self.vao:
            previa = self.previa_vao()
            if previa is not None:
                w, falsa = previa["parede"], previa["abertura"]
                cor = AZUL if previa["cabe"] else QColor("#dc2626")
                p.setPen(QPen(cor, 1.5, Qt.DashLine))
                p.setBrush(QColor(cor.red(), cor.green(), cor.blue(), 40))
                p.drawPolygon(QPolygonF([self.vista.para_tela(q) for q in planta.retangulo_abertura(w, falsa)]))
                for linha, _ in esquadrias.desenho(w, falsa):
                    p.drawPolyline(QPolygonF([self.vista.para_tela(q) for q in linha]))
            return
        if self.corpo:
            w = self.doc.projeto.parede(self.corpo)
            d = self._afastamento(w, self.atual)
            if abs(d) > 1e-6:
                ux, uy, _ = geo.eixo(w)
                a, b = ((x - uy * d, y + ux * d) for x, y in ((w.x1, w.y1), (w.x2, w.y2)))
                self._elastico(p, a, b, f"deslocar {abs(d):.2f} m".replace(".", ","))
            return
        cruzando = self.atual[0] < self.inicio[0]
        p.setPen(QPen(QColor("#16a34a") if cruzando else AZUL, 1, Qt.DashLine if cruzando else Qt.SolidLine))
        p.setBrush(QColor(22, 163, 74, 25) if cruzando else QColor(37, 99, 235, 25))
        p.drawRect(QRectF(self.vista.para_tela(self.inicio), self.vista.para_tela(self.atual)).normalized())


class DesenharParede(Ferramenta):
    dica = ("Parede: clique os pontos em sequência, ou aponte a direção e digite o comprimento. Backspace volta um "
            "trecho. F8 liga e desliga o ortogonal. Botão direito, Enter ou Esc termina.")
    opcoes = "parede"
    usa_guias = True
    MAXIMO = 200.0

    def __init__(self, vista):
        super().__init__(vista)
        self.feitos: list = []                 # (id da parede, revisão do documento logo depois de criá-la)

    def opcoes_mudaram(self):
        self.pontos, self.feitos = [], []      # tipo ou linha novos começam outra sequência

    def valor(self, v):
        if not self.pontos:
            return False
        a, cursor = self.pontos[-1], self.vista.cursor_mundo
        d = math.dist(a, cursor)
        if not 0 < v <= self.MAXIMO:
            self.vista.mensagem.emit("O comprimento vai de 5 cm a 200 m.")
        elif d < 1e-6:
            self.vista.mensagem.emit("Aponte a direção com o mouse antes de digitar o comprimento.")
        else:
            self.ponto((a[0] + (cursor[0] - a[0]) * v / d, a[1] + (cursor[1] - a[1]) * v / d))
        return True

    def ponto(self, q):
        if not self.pontos:
            self.pontos, self.feitos = [q], []
            return
        barra = self.vista.janela.barra_opcoes
        (espessura, altura, tipo), linha = barra.dimensoes(), barra.linha()
        fechado = len(self.pontos) >= 3 and math.dist(q, self.pontos[0]) < 0.01
        cliques = self.pontos if fechado else self.pontos + [q]
        pav, anteriores = self.vista.pav, [i for i, _ in self.feitos]
        criada = []

        def fn(p):
            eixo = linha_parede.eixo_da_linha(cliques, espessura, linha, fechado)
            a, b = (eixo[-1], eixo[0]) if fechado else (eixo[-2], eixo[-1])
            if linha != "eixo" and anteriores:              # o canto anterior se ajusta ao trecho novo
                ultima = p.parede(anteriores[-1])
                if ultima is not None:
                    op.redefinir_pontas(p, ultima.id, (ultima.x1, ultima.y1), a)
                primeira = p.parede(anteriores[0]) if fechado else None
                if primeira is not None:
                    op.redefinir_pontas(p, primeira.id, b, (primeira.x2, primeira.y2))
            criada.append(op.nova_parede(p, pav, a, b, espessura, altura, tipo).id)
        if not self.executar("Parede", fn):
            return
        if fechado:
            self.pontos, self.feitos = [], []
        else:
            self.pontos.append(q)
            self.feitos.append((criada[0], self.doc.revisao))

    def voltar(self):
        if len(self.pontos) < 2:
            self.pontos, self.feitos = [], []
            return
        if not self.feitos or self.feitos[-1][1] != self.doc.revisao:
            self.vista.mensagem.emit("Houve outra alteração depois do último trecho: use Desfazer.")
            return
        self.feitos.pop()
        self.pontos.pop()
        self.doc.desfazer()

    def rotulo(self) -> str:
        if not self.pontos:
            return ""
        a, b = self.pontos[-1], self.vista.cursor_mundo
        angulo = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360
        return f"{math.dist(a, b):.2f} m  ·  {angulo:.0f}°".replace(".", ",")

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[-1], self.vista.cursor_mundo, self.rotulo())


class InserirAbertura(Ferramenta):
    usa_snap = False

    def __init__(self, vista, tipo):
        super().__init__(vista)
        self.tipo = self.opcoes = tipo
        self.dobradica = "inicio"
        abre = "a porta abre para o lado do cursor; Tab troca a dobradiça" if tipo == "porta" else \
            "o lado do cursor define para onde ela abre"
        self.dica = (f"{tipo.capitalize()}: aponte a parede ({abre}). Clique, ou digite a distância até o canto "
                     "mais próximo. Botão direito ou Esc termina.")

    def alternar_dobradica(self):
        self.dobradica = "fim" if self.dobradica == "inicio" else "inicio"

    def _alvo(self, q):
        """(parede, posição ao longo dela, lado do cursor) ou (None, None, None)."""
        w = geo.parede_proxima(self.doc.projeto.paredes_do(self.vista.pav), q, raio=10 / self.vista.zoom)
        if w is None:
            return None, None, None
        t, lado = geo.ancorar(w, q)
        if self.vista.grade_on:
            t = round(t / 0.05) * 0.05
        return w, t, lado

    def _barra(self):
        return self.vista.janela.barra_opcoes.esquadria()

    def _lados(self, modelo, lado) -> tuple:
        """(lado, dobradiça) da próxima esquadria: o que o modelo não usa não muda com o cursor nem com o Tab. Um
        modelo sem nenhum dos dois (janela de correr, vão livre) sai sempre igual."""
        m = esquadrias.modelo(self.tipo, modelo)
        return lado if m.usa_lado else 1, self.dobradica if m.usa_dobradica else "inicio"

    def previa(self):
        """O que seria lançado onde está o cursor, com as distâncias livres; None fora de parede."""
        w, t, lado = self._alvo(self.vista.cursor_mundo)
        if w is None:
            return None
        try:
            modelo, largura, altura, peitoril = self._barra()
        except op.ErroOperacao:
            return None
        antes, depois = esquadrias.distancias(self.doc.projeto, w.id, t, largura)
        lado, dobradica = self._lados(modelo, lado)
        return {"parede": w.id, "centro": t, "lado": lado, "dobradica": dobradica, "modelo": modelo,
                "largura": largura, "altura": altura, "peitoril": peitoril, "antes": antes, "depois": depois,
                "cabe": min(antes, depois) >= -1e-6}

    def _lancar(self, w, lado, centro_de):
        """``centro_de(largura)`` dá o centro do vão; recusas viram mensagem."""
        try:
            modelo, largura, altura, peitoril = self._barra()
            centro = centro_de(largura)
        except op.ErroOperacao as e:
            self.vista.mensagem.emit(str(e))
            return
        if not esquadrias.cabe(self.doc.projeto, w.id, centro, largura):
            self.vista.mensagem.emit("Ali o vão não cabe: invadiria uma parede, outra esquadria ou a ponta.")
            return
        peca = esquadrias.na_peca(self.doc.projeto, w.id, centro, largura)
        if peca is None:
            self.vista.mensagem.emit("O vão cairia na emenda entre dois trechos: junte-os antes com «Unir cantos».")
            return
        ident, centro, invertido = peca
        tipo = self.tipo
        lado, dobradica = self._lados(modelo, lado)
        if invertido:                                      # o trecho corre ao contrário: o desenho fica o da prévia
            lado, dobradica = -lado, "fim" if dobradica == "inicio" else "inicio"
        self.executar(tipo.capitalize(), lambda p: op.nova_abertura(
            p, ident, tipo, centro, largura, altura, peitoril, lado, dobradica, modelo))

    def ponto(self, q):
        w, t, lado = self._alvo(q)
        if w is None:
            self.vista.mensagem.emit("Clique sobre uma parede.")
            return
        self._lancar(w, lado, lambda largura: t)

    def valor(self, v):
        w, t, lado = self._alvo(self.vista.cursor_mundo)
        if w is None:
            self.vista.mensagem.emit("Deixe o cursor sobre a parede e digite a distância.")
        else:
            self._lancar(w, lado, lambda largura: esquadrias.centro_a_distancia(
                self.doc.projeto, w.id, t, largura, v))
        return True

    def pintar(self, p):
        v = self.previa()
        if v is None:
            return
        w = self.doc.projeto.parede(v["parede"])
        falsa = Abertura("", w.id, self.tipo, v["centro"], v["largura"], v["altura"], v["peitoril"],
                         lado=v["lado"], dobradica=v["dobradica"], modelo=v["modelo"])
        cor = AZUL if v["cabe"] else QColor("#dc2626")           # vermelho: ali não cabe
        p.setPen(QPen(cor, 1.5))
        p.setBrush(QColor(cor.red(), cor.green(), cor.blue(), 40))
        p.drawPolygon(QPolygonF([self.vista.para_tela(q) for q in planta.retangulo_abertura(w, falsa)]))
        for linha, tracejada in esquadrias.desenho(w, falsa):
            p.setPen(QPen(cor, 1.5, Qt.DashLine if tracejada else Qt.SolidLine))
            p.drawPolyline(QPolygonF([self.vista.para_tela(q) for q in linha]))
        ux, uy, _ = geo.eixo(w)
        p.setPen(QPen(AZUL, 1))
        fora = -v["lado"] * (w.espessura / 2 + 14 / self.vista.zoom)       # do lado oposto ao da folha
        for livre, de in ((v["antes"], v["centro"] - v["largura"] / 2 - v["antes"]),
                          (v["depois"], v["centro"] + v["largura"] / 2)):
            if livre < 0:
                continue
            a, b = ((w.x1 + ux * s - uy * fora, w.y1 + uy * s + ux * fora) for s in (de, de + livre))
            qa, qb = self.vista.para_tela(a), self.vista.para_tela(b)
            p.drawLine(qa, qb)
            p.drawText((qa + qb) / 2 + QPointF(-14, -3), f"{livre:.2f}".replace(".", ","))


class LancarElemento(Ferramenta):
    def __init__(self, vista, tipo, params=None):
        super().__init__(vista)
        self.tipo = tipo
        self.params = self.cat.normalizar(tipo, params or {})
        self.dica = f"{self.cat[tipo]['nome']}: clique para lançar (parâmetros no painel Propriedades). Esc termina."

    def ponto(self, q):
        pav = self.vista.pav
        self.executar(self.cat[self.tipo]["nome"],
                      lambda p: op.novo_elemento(p, self.cat, self.tipo, pav, q[0], q[1], dict(self.params)))

    def pintar(self, p):
        e = type("E", (), {"tipo": self.tipo, "params": self.params, "parede": None, "angulo": 0.0,
                           "x": self.vista.cursor_mundo[0], "y": self.vista.cursor_mundo[1], "pav": self.vista.pav})()
        if self.cat[self.tipo]["montagem"] == "parede":
            w = geo.parede_proxima(self.doc.projeto.paredes_do(self.vista.pav), (e.x, e.y))
            if w is not None:
                t, lado = geo.ancorar(w, (e.x, e.y))
                e.x, e.y, e.angulo = geo.pose_na_parede(w, t, lado)
                e.parede = w.id
        p.setPen(QPen(AZUL, 1.5))
        p.setBrush(Qt.NoBrush)
        for tipo, pts, _ in planta.primitivas_elemento(self.cat, e, planta.tamanho_simbolo(self.vista.escala)):
            poli = QPolygonF([self.vista.para_tela(q) for q in pts])
            p.drawPolygon(poli) if tipo == "poligono" else p.drawPolyline(poli)


class LancarEletroduto(Ferramenta):
    dica = ("Eletroduto: clique na caixa de origem e depois na de destino. A curva pode ser ajustada depois, "
            "selecionando o trecho. Continua a partir do destino; Esc termina.")
    usa_snap = False

    def __init__(self, vista):
        super().__init__(vista)
        self.origem = None

    def _caixa_sob(self, q):
        pj, v = self.doc.projeto, self.vista
        i = planta.escolher(pj, self.cat, v.pav, q, 9 / v.zoom, v.escala)
        return pj.elemento(i) if i else None

    def mover(self, bruto):
        self.vista.cursor_mundo, self.vista.snap_atual = bruto, None

    def ponto(self, q):
        e = self._caixa_sob(q)
        if e is None:
            self.vista.mensagem.emit("Comece clicando numa caixa (ponto, interruptor ou quadro)." if self.origem is None
                                     else "O eletroduto vai de caixa a caixa: clique na caixa de destino. Para mudar "
                                          "de direção, lance uma caixa de passagem.")
            return
        if self.origem is None:
            self.origem, self.pontos = e.id, [(e.x, e.y)]
            return
        origem, destino = self.origem, e.id
        pj = self.doc.projeto
        a, b = pj.elemento(origem), pj.elemento(destino)
        if a is None or a.id == b.id:
            self.vista.mensagem.emit("O eletroduto precisa de duas caixas diferentes.")
            return
        circuito = ""
        if regras.tipo_de_trecho(self.cat, a, b) == "circuito":
            circuito, certa = regras.circuito_sugerido(pj, self.cat, a, b)
            if not certa:
                nomes = sorted((c.nome for c in pj.circuitos), key=el.ordem)
                circuito = self.vista.janela.perguntar_circuito_trecho(nomes, circuito)
                if circuito is None:
                    return

        def fn(p):
            ed.novo_eletroduto(p, self.cat, origem, destino, circuito, curva=self._curva(p, origem, destino, circuito))
        if self.executar("Eletroduto", fn):
            self.origem, self.pontos = destino, [(e.x, e.y)]

    def _curva(self, p, origem, destino, circuito):
        """Na laje, a melhor curva contra o que já existe; na parede (ou sem escolha), a padrão."""
        a, b = p.elemento(origem), p.elemento(destino)
        tipo = regras.tipo_de_trecho(self.cat, a, b)
        if (tipo == "circuito" and regras.trecho_parede(p, self.cat, a, b) is not None
                or tipo == "alimentador" and regras.atraves_da_parede(p, a, b)):
            return None
        malha = tracado.Malha()
        for d in p.eletrodutos:
            if d.pav == a.pav and d.via == "laje" and not (d.tipo == "circuito" and not d.circuito):
                u, v = p.elemento(d.origem), p.elemento(d.destino)
                malha.por(d.id, ed.pontos_em_planta(p, d), [(u.x, u.y), (v.x, v.y)])
        return tracado.escolher_curva((a.x, a.y), (b.x, b.y), malha, tracado.area_construida(p, a.pav),
                                      el.config(p).penalidade_cruzamento).curva

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[-1], self.vista.cursor_mundo)


class LigarInterruptor(Ferramenta):
    """Um clique em cada luz e, por fim, no interruptor: a janela de tipos abre na hora."""
    dica = ("Ligar interruptor: clique nos pontos de luz (de novo tira) e depois no interruptor que vai comandá-los. "
            "Esc termina.")
    usa_snap = False

    def __init__(self, vista, luzes=()):
        super().__init__(vista)
        self.luzes = [i for i in luzes if self._e_luz(self.doc.projeto.elemento(i))]

    def _e_luz(self, e) -> bool:
        return (e is not None and e.tipo in self.cat and self.cat[e.tipo]["categoria"] == "Iluminação"
                and not el.marca(self.cat, e, "sem_comando"))

    def mover(self, bruto):
        self.vista.cursor_mundo, self.vista.snap_atual = bruto, None

    def ponto(self, q):
        pj, v = self.doc.projeto, self.vista
        i = planta.escolher(pj, self.cat, v.pav, q, 9 / v.zoom, v.escala)
        e = pj.elemento(i) if i else None
        self.luzes = [x for x in self.luzes if pj.elemento(x) is not None]      # um desfazer pode ter tirado alguma
        if self._e_luz(e):
            self.luzes.remove(e.id) if e.id in self.luzes else self.luzes.append(e.id)
            v.mensagem.emit(f"{len(self.luzes)} ponto(s) de luz. Clique em mais um ou no interruptor que vai comandar."
                            if self.luzes else self.dica)
        elif e is None or not el.comanda(self.cat, e):
            v.mensagem.emit("Clique num ponto de luz que aceite comando ou, no fim, no interruptor.")
        elif not self.luzes:
            v.mensagem.emit("Primeiro clique nos pontos de luz; o interruptor é o último clique.")
        elif v.janela.caminho.ligar(list(self.luzes), e.id) == "feito":
            self.luzes = []                              # pronta para o próximo grupo
        v.update()

    def pintar(self, p):
        for i in self.luzes:
            e = self.doc.projeto.elemento(i)
            if e is None or e.pav != self.vista.pav:
                continue
            centro = self.vista.para_tela((e.x, e.y))
            p.setPen(QPen(AZUL, 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(centro, 16.0, 16.0)
            p.setPen(QPen(AZUL, 1, Qt.DashLine))
            p.drawLine(centro, self.vista.para_tela(self.vista.cursor_mundo))


class NomearAmbiente(Ferramenta):
    dica = "Ambiente: clique dentro de um ambiente fechado por paredes."
    usa_snap = False

    def ponto(self, q):
        from shapely.geometry import Point, Polygon
        pj, pav = self.doc.projeto, self.vista.pav
        salas = geo.ambientes(pj.paredes_do(pav), [m for m in pj.ambientes if m.pav == pav])
        sala = next((s for s in salas if Polygon(s.contorno).covers(Point(q))), None)
        if sala is None:
            self.vista.mensagem.emit("Não há ambiente fechado por paredes nesse ponto.")
            return
        resposta = self.vista.janela.perguntar_ambiente(sala.nome, sala.uso)
        if not resposta:
            return
        nome, uso = resposta

        def fn(p):
            if sala.marca:
                m = p.ambiente(sala.marca)
                m.nome, m.uso = nome, uso
            else:
                op.novo_ambiente(p, pav, q[0], q[1], nome, uso)
        self.executar("Ambiente", fn)


class LancarPeca(Ferramenta):
    """Pilar ou sapata, um por clique; continua até Esc."""

    def __init__(self, vista, tipo):
        super().__init__(vista)
        self.tipo = self.opcoes = tipo
        extra = " Sobre um pilar, fica no centro dele." if tipo == "sapata" else ""
        self.dica = f"{tipo.capitalize()}: ajuste a barra de opções e clique.{extra} Botão direito ou Esc termina."

    def _no_ponto(self, q) -> tuple:
        if self.tipo == "sapata":
            from shapely.geometry import Point, Polygon
            for x in self.doc.projeto.pilares:
                if x.pav == self.vista.pav and Polygon(estrutura.contorno(x)).covers(Point(q)):
                    return x.x, x.y
        return q

    def ponto(self, q):
        try:
            insercao, medidas = self.vista.janela.barra_opcoes.peca()
        except op.ErroOperacao as e:
            self.vista.mensagem.emit(str(e))
            return
        onde, pav, feita = self._no_ponto(q), self.vista.pav, []

        def fn(p):
            if self.tipo == "pilar":
                feita.append(estrutura.novo_pilar(p, pav, onde, insercao, **medidas).nome)
            else:
                feita.append(estrutura.nova_sapata(p, pav, onde, **medidas).nome)
        if self.executar(self.tipo.capitalize(), fn):
            self.vista.mensagem.emit(f"{feita[0]} lançado. Clique outro ponto, ou Esc." if self.tipo == "pilar"
                                     else f"{feita[0]} lançada. Clique outro ponto, ou Esc.")

    def pintar(self, p):
        try:
            insercao, medidas = self.vista.janela.barra_opcoes.peca()
            peca = estrutura.provisoria(self.doc.projeto, self.tipo, self.vista.pav,
                                        self._no_ponto(self.vista.cursor_mundo), insercao, medidas)
        except op.ErroOperacao:
            return
        p.setPen(QPen(AZUL, 1.5, Qt.DashLine if self.tipo == "sapata" else Qt.SolidLine))
        p.setBrush(QColor(AZUL.red(), AZUL.green(), AZUL.blue(), 40))
        p.drawPolygon(QPolygonF([self.vista.para_tela(q) for q in estrutura.contorno(peca)]))


class LancarViga(Ferramenta):
    """Dois cliques por viga; a seguinte começa onde a anterior terminou, até Esc."""
    opcoes = "viga"
    usa_guias = True
    MAXIMO = DesenharParede.MAXIMO
    valor = DesenharParede.valor
    rotulo = DesenharParede.rotulo
    dica = ("Viga: clique o começo e o fim, ou aponte a direção e digite o comprimento. A próxima continua dali. "
            "Botão direito, Enter ou Esc termina.")

    def ponto(self, q):
        if not self.pontos:
            self.pontos = [q]
            return
        try:
            linha, medidas = self.vista.janela.barra_opcoes.peca()
        except op.ErroOperacao as e:
            self.vista.mensagem.emit(str(e))
            return
        a, pav, feita = self.pontos[-1], self.vista.pav, []
        if self.executar("Viga", lambda p: feita.append(
                estrutura.nova_viga(p, pav, a, q, linha, **medidas).nome)):
            self.pontos = [q]
            self.vista.mensagem.emit(f"{feita[0]} lançada. Clique o fim da próxima, ou Esc.")

    def voltar(self):
        self.pontos = []

    def opcoes_mudaram(self):
        self.pontos = []

    def pintar(self, p):
        if not self.pontos:
            return
        try:
            linha, medidas = self.vista.janela.barra_opcoes.peca()
            peca = estrutura.viga_provisoria(self.vista.pav, self.pontos[-1], self.vista.cursor_mundo, linha, medidas)
        except op.ErroOperacao:
            return
        p.setPen(QPen(AZUL, 1.5, Qt.DashLine))
        p.setBrush(QColor(AZUL.red(), AZUL.green(), AZUL.blue(), 40))
        p.drawPolygon(QPolygonF([self.vista.para_tela(q) for q in estrutura.contorno(peca)]))
        self._elastico(p, self.pontos[-1], self.vista.cursor_mundo, self.rotulo())


class DesenharLaje(Ferramenta):
    """O contorno clicado canto a canto; fecha no primeiro ponto, no Enter ou no botão direito."""
    opcoes = "laje"
    usa_guias = True
    dica = ("Laje: clique os cantos. Clique no primeiro, Enter ou botão direito fecha; Backspace volta um canto; "
            "Esc desiste.")

    def ponto(self, q):
        if len(self.pontos) >= 3 and math.dist(q, self.pontos[0]) * self.vista.zoom <= 8:
            self._fechar()
        elif not self.pontos or math.dist(q, self.pontos[-1]) > 0.001:
            self.pontos.append(q)

    def _fechar(self):
        try:
            _, medidas = self.vista.janela.barra_opcoes.peca()
        except op.ErroOperacao as e:
            self.vista.mensagem.emit(str(e))
            return
        pontos, pav, feita = list(self.pontos), self.vista.pav, []
        if self.executar("Laje", lambda p: feita.append(estrutura.nova_laje(p, pav, pontos, **medidas).nome)):
            self.pontos = []                          # recusado, os cantos ficam para corrigir
            self.vista.mensagem.emit(f"{feita[0]} lançada. Clique o contorno da próxima, ou Esc.")

    def concluir(self):
        if len(self.pontos) >= 3:
            self._fechar()
        else:
            super().concluir()

    def voltar(self):
        del self.pontos[-1:]

    def pintar(self, p):
        if not self.pontos:
            return
        p.setPen(QPen(AZUL, 1.5))
        p.drawPolyline(QPolygonF([self.vista.para_tela(q) for q in self.pontos]))
        self._elastico(p, self.pontos[-1], self.vista.cursor_mundo)


class LajeNoComodo(Ferramenta):
    """Um clique copia o contorno interno do cômodo."""
    opcoes = "laje"
    usa_snap = False
    dica = "Laje no cômodo: clique dentro de um cômodo fechado. Botão direito ou Esc termina."

    def ponto(self, q):
        try:
            _, medidas = self.vista.janela.barra_opcoes.peca()
        except op.ErroOperacao as e:
            self.vista.mensagem.emit(str(e))
            return
        pav, feita = self.vista.pav, []
        if self.executar("Laje", lambda p: feita.append(
                estrutura.laje_no_ambiente(p, pav, q, **medidas).nome)):
            self.vista.mensagem.emit(f"{feita[0]} lançada. Clique outro cômodo, ou Esc.")


class DividirCaixa(Ferramenta):
    """A caixa cheia fica destacada; o clique diz onde entra a caixa nova e a lista, o que passa para ela."""
    usa_snap = False

    def __init__(self, vista, caixa):
        super().__init__(vista)
        self.caixa = caixa
        self.dica = f"Dividir a caixa {caixa}: clique onde quer a caixa nova. Esc deixa como está."

    def ponto(self, q):
        self.vista.janela.dividir_aqui(self.caixa, q)

    def pintar(self, p):
        e = self.doc.projeto.elemento(self.caixa)
        if e is None:
            return
        centro = self.vista.para_tela((e.x, e.y))
        p.setPen(QPen(QColor("#dc2626"), 2.5))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(centro, 16.0, 16.0)
        p.setPen(QPen(AZUL, 1, Qt.DashLine))
        p.drawLine(centro, self.vista.para_tela(self.vista.cursor_mundo))


class ElevacaoDeParede(Ferramenta):
    dica = "Elevação de parede: clique junto à parede, do lado da face que quer ver."
    usa_snap = False

    def ponto(self, q):
        pj, camadas = self.doc.projeto, {c.nome for c in self.doc.projeto.camadas if c.visivel}
        w = geo.parede_proxima([w for w in pj.paredes_do(self.vista.pav) if w.camada in camadas], q)
        if w is None:
            self.vista.mensagem.emit("Clique junto a uma parede, do lado da face que quer ver.")
            return
        t, lado = geo.ancorar(w, q)
        self.vista.janela.vistas.elevacao(w.id, lado, round(t, 3))


class ElevacoesDoAmbiente(Ferramenta):
    dica = "Elevações do ambiente: clique dentro de um ambiente fechado por paredes."
    usa_snap = False

    def ponto(self, q):
        self.vista.janela.vistas.elevacoes_do_ambiente(q)


class CortePorCliques(Ferramenta):
    """Três cliques: o começo e o fim da linha e o lado que se olha, que também diz até onde se vê."""
    usa_guias = True
    dica = "Corte: clique o começo da linha."
    _PASSOS = ("Clique o fim da linha de corte.", "Clique do lado que quer olhar, na distância até onde quer ver.")

    def __init__(self, vista, corte=None):
        super().__init__(vista)
        self.corte = corte                           # id do corte que está sendo traçado de novo

    def ponto(self, q):
        if len(self.pontos) < 2:
            if self.pontos and math.dist(q, self.pontos[0]) < vistas.CORTE_MINIMO:
                self.vista.mensagem.emit("A linha de corte precisa de ao menos 20 cm.")
                return
            self.pontos.append(q)
            self.vista.mensagem.emit(self._PASSOS[len(self.pontos) - 1])
            return
        self.vista.janela.vistas.corte(self.pontos[0], self.pontos[1], q, self.corte)

    @property
    def anterior(self):
        return self.pontos[0] if len(self.pontos) == 1 else None      # o ortogonal vale só para a linha

    def voltar(self):
        del self.pontos[-1:]

    def pintar(self, p):
        if not self.pontos:
            return
        a, b = self.pontos[0], self.pontos[-1]
        if len(self.pontos) == 1:
            self._elastico(p, a, self.vista.cursor_mundo)
            return
        self._elastico(p, a, b)
        c = math.dist(a, b)
        nx, ny = -(b[1] - a[1]) / c, (b[0] - a[0]) / c
        longe = (self.vista.cursor_mundo[0] - a[0]) * nx + (self.vista.cursor_mundo[1] - a[1]) * ny
        cantos = [a, b, (b[0] + nx * longe, b[1] + ny * longe), (a[0] + nx * longe, a[1] + ny * longe)]
        p.setBrush(QColor(AZUL.red(), AZUL.green(), AZUL.blue(), 30))
        p.drawPolygon(QPolygonF([self.vista.para_tela(q) for q in cantos]))


class MoverCopiar(Ferramenta):
    def __init__(self, vista, copiar=False):
        super().__init__(vista)
        self.copia = copiar
        nome = "Copiar" if copiar else "Mover"
        self.dica = f"{nome}: indique o ponto base e depois o destino (clique ou coordenadas)."

    def ponto(self, q):
        if not self.pontos:
            self.pontos = [q]
            return
        dx, dy = q[0] - self.pontos[0][0], q[1] - self.pontos[0][1]
        ids = list(self.vista.selecao)
        novos = []

        def fn(p):
            if self.copia:
                novos.extend(op.copiar(p, self.cat, ids, dx, dy))
            else:
                op.mover(p, self.cat, ids, dx, dy)
        if self.executar("Copiar" if self.copia else "Mover", fn):
            if novos:
                self.vista.selecionar(novos)
            self.vista.selecionar_ferramenta()
        else:
            self.pontos = []

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.vista.cursor_mundo)


class Girar(Ferramenta):
    dica = "Girar: indique o centro; depois digite o ângulo em graus, ou clique a referência e a nova direção."

    def ponto(self, q):
        self.pontos.append(q)
        if len(self.pontos) == 3:
            c, a, b = self.pontos
            graus = math.degrees(math.atan2(b[1] - c[1], b[0] - c[0]) - math.atan2(a[1] - c[1], a[0] - c[0]))
            self._girar(graus)

    def valor(self, v):
        if not self.pontos:
            return False
        self._girar(v)
        return True

    def _girar(self, graus):
        centro, ids = self.pontos[0], list(self.vista.selecao)
        if self.executar("Girar", lambda p: op.girar(p, self.cat, ids, centro, graus)):
            self.vista.selecionar_ferramenta()
        else:
            self.pontos = []

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.vista.cursor_mundo)


class Calibrar(Ferramenta):
    dica = "Calibrar: clique os dois pontos de uma medida conhecida e informe a distância real."

    def __init__(self, vista, fundo_id):
        super().__init__(vista)
        self.fundo_id = fundo_id

    def mover(self, bruto):
        grade, self.vista.grade_on = self.vista.grade_on, False      # a grade falsearia a medida do fundo
        try:
            super().mover(bruto)
        finally:
            self.vista.grade_on = grade

    def ponto(self, q):
        self.pontos.append(q)
        if len(self.pontos) < 2:
            return
        a, b = self.pontos
        self.pontos = []
        if math.dist(a, b) < 1e-9:
            self.vista.mensagem.emit("Os dois pontos são iguais.")
            return
        real = self.vista.janela.perguntar_distancia(math.dist(a, b))
        if real and self.executar("Calibrar fundo", lambda p: fundos.calibrar(p, self.fundo_id, a, b, real)):
            self.vista.selecionar_ferramenta()
            self.vista.mensagem.emit("Fundo calibrado. Trave-o nas propriedades para não movê-lo sem querer.")

    def pintar(self, p):
        if self.pontos:
            self._elastico(p, self.pontos[0], self.vista.cursor_mundo)


def digitar(vista, texto: str) -> None:
    """Ponto ou valor digitado na linha de comando, entregue à ferramenta ativa."""
    f = vista.ferramenta
    if comandos.parece_ponto(texto):
        p = comandos.interpretar_ponto(texto, f.anterior)
        if isinstance(f, Selecionar):
            raise comandos.ErroComando("Nenhum comando está pedindo um ponto.")
        vista.cursor_mundo = p
        f.ponto(p)
        return
    v = comandos.numero(texto)
    if not f.valor(v):
        raise comandos.ErroComando("Nenhum comando está pedindo um número. Para um ponto, use X;Y.")
