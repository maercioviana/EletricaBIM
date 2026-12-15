# SPDX-License-Identifier: GPL-3.0-or-later
"""Planta 2D: desenho, navegação, snaps e seleção. As ações ficam em ``ferramentas``."""
from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QLineF, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF, QTransform
from PySide6.QtWidgets import QLineEdit, QWidget

from ..arquivos import fundos
from ..desenho import planta
from ..modelo import esquadrias
from ..modelo import eletrodutos as ed
from ..modelo import geometria as geo
from ..modelo import operacoes as op
from . import comandos, cotas_temporarias, ferramentas

FUNDO_TELA = QColor("#fbfbf9")
DESTAQUE = QColor("#2563eb")
SNAP_PX, PICK_PX = 12, 7
ROTULOS_SNAP = {"ponta": "Ponta", "meio": "Meio", "intersecao": "Interseção", "perpendicular": "Perpendicular",
                "grade": "Grade", "alinhamento": "Alinhamento"}


class _CampoCota(QLineEdit):
    """Campo flutuante sobre o número de uma cota."""
    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            vista = self.parent()
            vista.fechar_campo_cota()
            vista.setFocus()
            return
        super().keyPressEvent(ev)

    def event(self, ev):
        if ev.type() == QEvent.ShortcutOverride and ev.key() == Qt.Key_Escape:
            ev.accept()                          # o Esc é do campo, não do atalho da janela
            return True
        return super().event(ev)


class VistaPlanta(QWidget):
    selecao_mudou = Signal()
    coordenada = Signal(float, float, str)
    mensagem = Signal(str)
    ferramenta_mudou = Signal()

    def __init__(self, janela):
        super().__init__()
        self.janela = janela
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        # pouca altura mínima: com os painéis de baixo abertos a janela tem de caber em 1366 × 768. Havendo
        # espaço, o desenho continua ocupando tudo
        self.setMinimumSize(400, 60)
        self.zoom, self.origem = 60.0, QPointF(80.0, 500.0)    # px por metro; posição do (0,0) na tela
        self.escala, self.detalhe = 50, "médio"
        self.snap_on, self.orto_on, self.grade_on, self.passo = True, False, True, 0.10
        self.selecao: list = []
        self.realce: list = []                     # destaque sem selecionar (caminho até o quadro)
        self.cursor_mundo, self.snap_atual = (0.0, 0.0), None
        self.guias: list = []                      # linhas de alinhamento a mostrar
        self.campo_cota = None                     # campo aberto sobre uma cota temporária
        self.ponta_cota = 1                        # ponta que a cota de comprimento move
        self._cursor_bruto = None                  # posição do mouse antes de snap e ortogonal
        self._pan = None
        self._cache = {}
        self._imagens = {}
        self.ferramenta = ferramentas.Selecionar(self)

    # -- acesso ao documento --
    @property
    def doc(self):
        return self.janela.doc

    @property
    def catalogo(self):
        return self.janela.catalogo

    @property
    def pav(self):
        return self.doc.projeto.pavimento_ativo

    # -- transformação --
    def para_tela(self, p) -> QPointF:
        return QPointF(self.origem.x() + p[0] * self.zoom, self.origem.y() - p[1] * self.zoom)

    def para_mundo(self, q):
        return (q.x() - self.origem.x()) / self.zoom, (self.origem.y() - q.y()) / self.zoom

    def centralizar(self, ponto, zoom=None):
        if zoom:
            self.zoom = min(max(zoom, 0.5), 5000.0)
        self.origem = QPointF(self.width() / 2 - ponto[0] * self.zoom, self.height() / 2 + ponto[1] * self.zoom)
        self.update()

    def enquadrar(self):
        pts = [q for t in self.tracos() for q in t.pontos]
        for f in self.doc.projeto.fundos:
            if f.pav == self.pav:
                pts += fundos.cantos(f) if f.tipo == "imagem" else [
                    q for s in fundos.segmentos(self.doc.projeto, f) for q in s]
        if not pts:
            self.centralizar((4.0, 3.0), 60.0)
            return
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        z = min(self.width() / max(max(xs) - min(xs), 1.0), self.height() / max(max(ys) - min(ys), 1.0)) * 0.9
        self.centralizar(((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2), z)

    # -- conteúdo --
    def _chave(self):
        p = self.doc.projeto
        return (id(p), self.doc.revisao, self.pav, self.escala, self.detalhe,
                tuple((c.nome, c.visivel, c.travada, c.cor) for c in p.camadas),
                tuple((f.id, f.x, f.y, f.escala, f.rotacao, f.travado) for f in p.fundos))

    def _dados(self):
        chave = self._chave()
        if self._cache.get("chave") != chave:
            p = self.doc.projeto
            visiveis = {c.nome for c in p.camadas if c.visivel}
            tracos = planta.cena(p, self.catalogo, self.pav, self.escala, self.detalhe)
            linhas_fundo, segmentos = {}, []
            for f in p.fundos:
                if f.pav == self.pav and f.camada in visiveis and f.tipo == "dxf":
                    segs = fundos.segmentos(p, f)
                    segmentos += segs
                    linhas_fundo[f.id] = [QLineF(a[0], a[1], b[0], b[1]) for a, b in segs]
            for w in p.paredes_do(self.pav):
                if w.camada in visiveis:
                    segmentos.append(((w.x1, w.y1), (w.x2, w.y2)))
            segmentos += [((x.x1, x.y1), (x.x2, x.y2)) for x in p.eixos if x.camada in visiveis]
            segmentos += [((x.x1, x.y1), (x.x2, x.y2)) for x in p.vigas
                          if x.pav == self.pav and x.camada in visiveis]
            for t in tracos:
                if t.preencher == "parede" and not t.extra.get("so_selecao"):
                    for anel in [t.pontos, *t.extra.get("furos", [])]:
                        segmentos += list(zip(anel, anel[1:] + anel[:1]))
            segmentos += [((e.x, e.y), (e.x, e.y)) for e in [*p.elementos, *p.pilares]
                          if e.pav == self.pav and e.camada in visiveis]         # o centro do pilar encaixa
            self._cache = {"chave": chave, "tracos": tracos, "fundo": linhas_fundo,
                           "indice": geo.IndiceSnap(segmentos)}
        return self._cache

    def tracos(self):
        return self._dados()["tracos"]

    def atualizar(self):
        """Depois de qualquer mudança no documento."""
        self.fechar_campo_cota()
        p = self.doc.projeto
        ok = {c.nome for c in p.camadas if c.visivel}
        novos = [i for i in self.selecao
                 if p.item(i) is not None and p.item(i).camada in ok and p.pav_do_item(p.item(i)) == self.pav]
        if novos != self.selecao:
            self.selecao = novos
        self.realce = [i for i in self.realce if p.item(i) is not None]
        self.selecao_mudou.emit()
        self.update()

    # -- cotas temporárias --
    def cotas(self) -> list:
        """Só com a ferramenta de seleção e exatamente uma parede selecionada."""
        if len(self.selecao) != 1 or not isinstance(self.ferramenta, ferramentas.Selecionar):
            return []
        p, ident = self.doc.projeto, self.selecao[0]
        if p.parede(ident) is not None:
            return cotas_temporarias.cotas(p, ident)
        if p.abertura(ident) is not None:
            return cotas_temporarias.cotas_abertura(p, ident)
        return []

    # -- setas da esquadria selecionada --
    def setas(self) -> list:
        """[(o que inverte, caixa na tela)] da porta ou janela selecionada."""
        if len(self.selecao) != 1 or not isinstance(self.ferramenta, ferramentas.Selecionar):
            return []
        p = self.doc.projeto
        ab = p.abertura(self.selecao[0])
        if ab is None:
            return []
        w, m = p.parede(ab.parede), esquadrias.modelo_de(ab)
        ux, uy, _ = geo.eixo(w)
        fora = ab.lado * w.espessura / 2
        face = self.para_tela((w.x1 + ux * ab.centro - uy * fora, w.y1 + uy * ab.centro + ux * fora))
        longe = QPointF(-uy * ab.lado, -ux * ab.lado) * 18          # 18 px além da face, do lado da folha
        largura = ab.largura * self.zoom
        # a da dobradiça do lado dela, a do lado de abrir do outro; com o vão pequeno na tela elas passam das
        # ombreiras, sempre separadas, e continuam fora da parede (o clique no vão não inverte nada)
        ate_a_dobradica = QPointF(ux, -uy) * max(0.22 * largura, 12.0) * (-1 if ab.dobradica == "inicio" else 1)
        com_as_duas = m.usa_lado and m.usa_dobradica
        saida = []
        for nome, usa, centro in (
                ("lado", m.usa_lado, face + longe - ate_a_dobradica if com_as_duas else face + longe),
                ("dobradica", m.usa_dobradica, face + longe + ate_a_dobradica)):
            if usa:
                saida.append((nome, QRectF(centro.x() - 8, centro.y() - 8, 16, 16)))
        return saida

    def _pintar_setas(self, p):
        for nome, caixa in self.setas():
            p.setPen(QPen(QColor("#2563eb"), 1))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(caixa)
            p.setBrush(Qt.NoBrush)
            p.drawText(caixa, Qt.AlignCenter, "⇅" if nome == "lado" else "⇆")

    def inverter(self, nome):
        ident = self.selecao[0]
        try:
            self.doc.executar("Inverter " + ("o lado" if nome == "lado" else "a dobradiça"),
                              lambda p: esquadrias.inverter(p, ident, nome))
        except op.ErroOperacao as e:
            self.mensagem.emit(str(e))

    def _rotulo_cota(self, cota):
        return f"{cota.valor:.2f}".replace(".", ",")

    def retangulo_cota(self, indice) -> QRectF:
        """Onde fica, na tela, o número da cota."""
        cota = self.cotas()[indice]
        a, b = self.para_tela(cota.a), self.para_tela(cota.b)
        largura = self.fontMetrics().horizontalAdvance(self._rotulo_cota(cota)) + 12
        altura = self.fontMetrics().height() + 4
        return QRectF((a.x() + b.x()) / 2 - largura / 2, (a.y() + b.y()) / 2 - altura / 2, largura, altura)

    def cota_sob(self, ponto_tela):
        return next((i for i in range(len(self.cotas())) if self.retangulo_cota(i).contains(ponto_tela)), None)

    def editar_cota(self, indice, texto) -> bool:
        """Aplica o valor digitado na cota. Devolve False, com a mensagem, se não for possível."""
        lista = self.cotas()
        if not 0 <= indice < len(lista):
            return False
        parede, cota, ponta = self.selecao[0], lista[indice], self.ponta_cota
        try:
            valor = comandos.numero(texto)
            self.doc.executar("Cota temporária", lambda p: cotas_temporarias.aplicar(
                p, self.catalogo, parede, cota, valor, ponta))
        except (comandos.ErroComando, op.ErroOperacao) as e:
            self.mensagem.emit(str(e))
            return False
        return True

    def abrir_campo_cota(self, indice) -> None:
        self.fechar_campo_cota()
        caixa = self.retangulo_cota(indice).toRect().adjusted(-14, -3, 14, 3)
        campo = _CampoCota(self)
        campo.setText(self._rotulo_cota(self.cotas()[indice]))
        campo.setAlignment(Qt.AlignCenter)
        campo.setGeometry(caixa)
        campo.returnPressed.connect(lambda: self._confirmar_cota(indice, campo.text()))
        self.campo_cota = campo
        campo.show()
        campo.selectAll()
        campo.setFocus()

    def _confirmar_cota(self, indice, texto):
        self.fechar_campo_cota()
        self.editar_cota(indice, texto)
        self.setFocus()

    def fechar_campo_cota(self):
        campo, self.campo_cota = self.campo_cota, None
        if campo is not None:
            campo.hide()
            campo.deleteLater()

    def _pintar_cotas(self, p):
        for i, cota in enumerate(self.cotas()):
            a, b = self.para_tela(cota.a), self.para_tela(cota.b)
            p.setPen(QPen(QColor("#2563eb"), 1))
            p.drawLine(a, b)
            for q in (a, b):
                p.drawEllipse(q, 2.5, 2.5)
            caixa = self.retangulo_cota(i)
            p.setBrush(QColor("#ffffff"))
            p.drawRoundedRect(caixa, 3, 3)
            p.setBrush(Qt.NoBrush)
            p.drawText(caixa, Qt.AlignCenter, self._rotulo_cota(cota))

    def selecionar(self, ids):
        self.fechar_campo_cota()
        if list(ids) != self.selecao:
            self.ponta_cota = 1
        self.realce = []
        self.selecao = list(dict.fromkeys(ids))
        self.selecao_mudou.emit()
        self.update()

    # -- snap --
    def _guiar(self, ponto, origem):
        """(ponto, guias): alinha com pontas de parede o que o ortogonal não prende."""
        p = self.doc.projeto
        visiveis = {c.nome for c in p.camadas if c.visivel}
        pontas = [q for w in p.paredes_do(self.pav) if w.camada in visiveis for q in ((w.x1, w.y1), (w.x2, w.y2))]
        pontas += list(self.ferramenta.pontos[:-1])
        alinhado, guias = geo.alinhar_cursor(ponto, pontas, SNAP_PX / self.zoom / 2)
        if self.orto_on and origem is not None:                  # o ortogonal manda na coordenada que ele fixa
            preso = 1 if abs(ponto[0] - origem[0]) >= abs(ponto[1] - origem[1]) else 0
            alinhado = tuple(ponto[k] if k == preso else alinhado[k] for k in (0, 1))
            guias = [(q, alinhado) for q, _ in guias if abs(q[1 - preso] - alinhado[1 - preso]) < 1e-9]
        else:
            guias = [(q, alinhado) for q, _ in guias]
        return alinhado, [g for g in guias if math.dist(*g) > 1e-9]

    def ajustar_ponto(self, bruto, origem=None, ignorar_orto=False, guias=False):
        """Aplica snap e ortogonal ao ponto do mouse."""
        modos = set()
        if self.snap_on:
            modos |= {"ponta", "meio", "intersecao", "perpendicular"}
        if self.grade_on:
            modos.add("grade")
        ponto, modo = self._dados()["indice"].snap(bruto, SNAP_PX / self.zoom, modos - {"grade"}, origem=origem)
        if modo is None and self.orto_on and origem is not None and not ignorar_orto:
            bruto = geo.orto(origem, bruto)
        if modo is None and "grade" in modos:
            ponto, modo = geo.IndiceSnap([]).snap(bruto, self.passo, {"grade"}, passo=self.passo)
            if self.orto_on and origem is not None and not ignorar_orto:
                ponto = geo.orto(origem, ponto)
        elif modo is None:
            ponto = bruto
        if guias and self.snap_on and modo in (None, "grade"):
            alinhado, linhas = self._guiar(ponto, None if ignorar_orto else origem)
            if linhas:
                ponto, modo, self.guias = alinhado, "alinhamento", linhas
        return ponto, modo

    def reajustar_cursor(self):
        """Reaplica snap e ortogonal na posição atual do mouse (depois de ligar ou desligar um modo)."""
        if self._cursor_bruto is not None:
            self.ferramenta.mover(self._cursor_bruto)
        self.update()

    # -- ferramentas --
    def usar(self, ferramenta):
        self.fechar_campo_cota()
        self.ferramenta = ferramenta
        self.guias = []
        self.mensagem.emit(ferramenta.dica)
        self.ferramenta_mudou.emit()
        self.update()

    def selecionar_ferramenta(self):
        self.usar(ferramentas.Selecionar(self))

    # -- eventos --
    def mousePressEvent(self, ev):
        self.setFocus()
        self.fechar_campo_cota()
        if ev.button() == Qt.LeftButton:
            seta = next((n for n, caixa in self.setas() if caixa.contains(ev.position())), None)
            if seta is not None:
                self.inverter(seta)
                self.update()
                return
            indice = self.cota_sob(ev.position())
            if indice is not None:
                self.abrir_campo_cota(indice)
                self.update()
                return
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position()
        elif ev.button() == Qt.LeftButton:
            self.ferramenta.pressionar(self.para_mundo(ev.position()), ev.modifiers())
        elif ev.button() == Qt.RightButton:
            self.ferramenta.concluir()
        self.update()

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            self.origem += ev.position() - self._pan
            self._pan = ev.position()
        else:
            bruto = self.para_mundo(ev.position())
            self._cursor_bruto = bruto
            self.ferramenta.mover(bruto)
            self.coordenada.emit(self.cursor_mundo[0], self.cursor_mundo[1],
                                 ROTULOS_SNAP.get(self.snap_atual, ""))
        self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = None
        elif ev.button() == Qt.LeftButton:
            self.ferramenta.soltar(self.para_mundo(ev.position()), ev.modifiers())
        self.update()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self.enquadrar()
        else:
            self.mousePressEvent(ev)

    def wheelEvent(self, ev):
        self.fechar_campo_cota()                     # o número muda de lugar com o zoom
        antes = self.para_mundo(ev.position())
        self.zoom = min(max(self.zoom * (1.0015 ** ev.angleDelta().y()), 0.5), 5000.0)
        self.origem = QPointF(ev.position().x() - antes[0] * self.zoom, ev.position().y() + antes[1] * self.zoom)
        self.update()

    def event(self, ev):
        # o Tab troca a dobradiça enquanto se lança uma porta; sem isto, o Qt o usaria para mudar o foco
        if ev.type() == QEvent.KeyPress and ev.key() == Qt.Key_Tab and self.tecla_tab():
            return True
        return super().event(ev)

    def tecla_tab(self) -> bool:
        alternar = getattr(self.ferramenta, "alternar_dobradica", None)
        if alternar is None:
            return False
        alternar()
        self.update()
        return True

    def keyPressEvent(self, ev):
        if ev.key() == Qt.Key_Escape:
            self.ferramenta.cancelar()
        elif ev.key() == Qt.Key_Delete:
            self.janela.executar_comando("apagar")
        elif ev.key() in (Qt.Key_Return, Qt.Key_Enter):
            self.ferramenta.concluir()
        elif ev.key() == Qt.Key_Backspace:
            self.ferramenta.voltar()
        elif ev.text() and ev.text().isprintable() and not ev.modifiers() & (Qt.ControlModifier | Qt.AltModifier):
            self.janela.linha.setFocus()                  # digitar na planta vai para a linha de comando
            self.janela.linha.insert(ev.text())
        else:
            super().keyPressEvent(ev)
        self.update()

    # -- desenho --
    def paintEvent(self, _ev):
        p = QPainter(self)
        p.fillRect(self.rect(), FUNDO_TELA)
        p.setRenderHint(QPainter.Antialiasing)
        dados = self._dados()
        self._pintar_grade(p)
        self._pintar_fundos(p, dados)
        projeto = self.doc.projeto
        cores = {c.nome: QColor(c.cor) for c in projeto.camadas}
        marcados = set(self.selecao)
        for t in sorted(dados["tracos"], key=lambda t: t.tipo == "texto"):     # textos por último
            if t.extra.get("so_selecao") and t.item not in marcados:
                continue
            cor = DESTAQUE if t.item in marcados else cores.get(t.camada, QColor("#374151"))
            if t.tipo == "texto":
                px = t.altura * self.zoom
                if t.extra.get("min_px") and self.zoom >= 25:
                    px = max(px, t.extra["min_px"])
                if px < 5:
                    continue
                fonte = QFont("Segoe UI")
                fonte.setPixelSize(int(min(px, 40)))
                p.setFont(fonte)
                p.setPen(cor)
                q = self.para_tela(t.pontos[0])
                p.drawText(QRectF(q.x() - 300, q.y() - px, 600, px * 2), Qt.AlignCenter, t.texto)
                continue
            poli = QPolygonF([self.para_tela(q) for q in t.pontos])
            if t.item in self.realce and t.item not in marcados:
                p.setPen(QPen(QColor(22, 163, 74, 120), 7))
                p.setBrush(Qt.NoBrush)
                p.drawPolyline(poli)
            largura = 2.2 if t.item in marcados else 1.2
            if t.extra.get("grossa"):
                largura = 3.0
            p.setPen(QPen(cor, largura, Qt.DashLine if t.extra.get("tracejada") else Qt.SolidLine))
            if t.tipo == "linha":
                p.setBrush(Qt.NoBrush)
                p.drawPolyline(poli)
                continue
            if t.preencher == "ambiente":
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(148, 163, 184, 28))
            elif t.preencher == "parede":
                p.setBrush(QColor(DESTAQUE.red(), DESTAQUE.green(), DESTAQUE.blue(), 60)
                           if t.item in marcados else QColor("#d6d9de"))
            elif t.preencher == "camada":
                p.setBrush(cor)
            else:
                p.setBrush(Qt.NoBrush)
            if t.extra.get("furos"):
                forma = QPainterPath()
                forma.setFillRule(Qt.OddEvenFill)
                forma.addPolygon(poli)
                forma.closeSubpath()
                for furo in t.extra["furos"]:
                    forma.addPolygon(QPolygonF([self.para_tela(q) for q in furo]))
                    forma.closeSubpath()
                p.drawPath(forma)
            else:
                p.drawPolygon(poli)
        self._pintar_pontas(p)
        self._pintar_alcas(p)
        self._pintar_cotas(p)
        self._pintar_setas(p)
        self.ferramenta.pintar(p)
        if self.guias:
            p.setPen(QPen(QColor("#16a34a"), 1, Qt.DashLine))
            for a, b in self.guias:
                p.drawLine(self.para_tela(a), self.para_tela(b))
        self._pintar_snap(p)
        p.end()

    def _pintar_grade(self, p):
        passo = 1.0
        while passo * self.zoom < 24:
            passo *= 5
        x0, y1 = self.para_mundo(QPointF(0, 0))
        x1, y0 = self.para_mundo(QPointF(self.width(), self.height()))
        p.setPen(QPen(QColor("#ececE6"), 1))
        k = math.floor(x0 / passo)
        while k * passo <= x1:
            x = self.para_tela((k * passo, 0)).x()
            p.drawLine(QPointF(x, 0), QPointF(x, self.height()))
            k += 1
        k = math.floor(y0 / passo)
        while k * passo <= y1:
            y = self.para_tela((0, k * passo)).y()
            p.drawLine(QPointF(0, y), QPointF(self.width(), y))
            k += 1
        o = self.para_tela((0, 0))
        p.setPen(QPen(QColor("#b9b9ae"), 1))
        p.drawLine(o + QPointF(-8, 0), o + QPointF(24, 0))
        p.drawLine(o + QPointF(0, 8), o + QPointF(0, -24))

    def _pintar_fundos(self, p, dados):
        projeto = self.doc.projeto
        visiveis = {c.nome: QColor(c.cor) for c in projeto.camadas if c.visivel}
        for f in projeto.fundos:
            if f.pav != self.pav or f.camada not in visiveis:
                continue
            p.save()
            p.setOpacity(f.opacidade)
            if f.tipo == "imagem":
                if f.recurso not in self._imagens:
                    self._imagens[f.recurso] = QImage.fromData(projeto.recursos[f.recurso])
                img = self._imagens[f.recurso]
                tl, tr, bl = (self.para_tela(fundos.transformar(f, q)) for q in
                              ((0, f.altura_px), (f.largura_px, f.altura_px), (0, 0)))
                w, h = max(img.width(), 1), max(img.height(), 1)
                p.setTransform(QTransform((tr.x() - tl.x()) / w, (tr.y() - tl.y()) / w,
                                          (bl.x() - tl.x()) / h, (bl.y() - tl.y()) / h, tl.x(), tl.y()))
                p.drawImage(0, 0, img)
            else:
                p.setTransform(QTransform(self.zoom, 0, 0, -self.zoom, self.origem.x(), self.origem.y()))
                caneta = QPen(DESTAQUE if f.id in self.selecao else visiveis[f.camada], 1)
                caneta.setCosmetic(True)
                p.setPen(caneta)
                p.drawLines(dados["fundo"].get(f.id, []))
            p.restore()

    def pontas_editaveis(self) -> tuple:
        """(id, pontos que se arrastam) da única parede, viga ou laje selecionada."""
        if len(self.selecao) == 1:
            pj = self.doc.projeto
            reta = pj.parede(self.selecao[0]) or pj.viga(self.selecao[0])
            if reta is not None:
                return reta.id, [(reta.x1, reta.y1), (reta.x2, reta.y2)]
            laje = pj.laje(self.selecao[0])
            if laje is not None:
                return laje.id, [tuple(q) for q in laje.pontos]
        return None, []

    def _pintar_pontas(self, p):
        _, pontas = self.pontas_editaveis()
        p.setPen(QPen(DESTAQUE, 1.5))
        p.setBrush(QColor("white"))
        for q in pontas:
            t = self.para_tela(q)
            p.drawRect(QRectF(t.x() - 4, t.y() - 4, 8, 8))

    def alcas(self):
        """Os dois pontos de controle da curva do único eletroduto selecionado: («c», 0 ou 1, ponto)."""
        if len(self.selecao) != 1:
            return []
        pj = self.doc.projeto
        d = pj.eletroduto(self.selecao[0])
        if d is None or d.pav != self.pav or d.curva is None:
            return []
        _, c1, c2, _ = ed.curva_em_planta(pj, d)
        return [("c", 0, c1), ("c", 1, c2)]

    def _pintar_alcas(self, p):
        p.setPen(QPen(DESTAQUE, 1.5))
        p.setBrush(QColor("white"))
        alcas = self.alcas()
        if not alcas:
            return
        a, _, _, b = ed.curva_em_planta(self.doc.projeto, self.doc.projeto.eletroduto(self.selecao[0]))
        for _, i, q in alcas:
            t = self.para_tela(q)
            p.setPen(QPen(DESTAQUE, 1, Qt.DotLine))
            p.drawLine(self.para_tela(a if i == 0 else b), t)       # linha guia até a ponta
            p.setPen(QPen(DESTAQUE, 1.5))
            p.drawRect(QRectF(t.x() - 4, t.y() - 4, 8, 8))

    def _pintar_snap(self, p):
        if not self.snap_atual or not self.ferramenta.usa_snap:
            return
        q = self.para_tela(self.cursor_mundo)
        p.setPen(QPen(QColor("#16a34a"), 1.5))
        p.setBrush(Qt.NoBrush)
        if self.snap_atual == "ponta":
            p.drawRect(QRectF(q.x() - 5, q.y() - 5, 10, 10))
        elif self.snap_atual == "meio":
            p.drawPolygon(QPolygonF([q + QPointF(-6, 5), q + QPointF(6, 5), q + QPointF(0, -6)]))
        elif self.snap_atual == "intersecao":
            p.drawLine(q + QPointF(-5, -5), q + QPointF(5, 5))
            p.drawLine(q + QPointF(-5, 5), q + QPointF(5, -5))
        else:
            p.drawEllipse(q, 4, 4)
