# SPDX-License-Identifier: GPL-3.0-or-later
"""A prancha na tela: a mesma folha do PDF, mais os contornos das janelas, que se movem com o mouse."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPen

from ..desenho import folha as desenho_folha
from ..desenho import pintor_qt
from ..modelo import pranchas as pr
from .papel import Papel

_DESTAQUE = QColor("#2563eb")
_ENQUADRANDO = QColor("#ea580c")
_ALCA = 8                        # pixels
_CLIQUE = 3                      # até aqui o mouse não «arrastou»
# letras das bordas que a alça move -> posição na janela (fração da largura e da altura)
_ALCAS = {"es": (0, 0), "s": (0.5, 0), "ds": (1, 0), "d": (1, 0.5), "di": (1, 1), "i": (0.5, 1), "ei": (0, 1),
          "e": (0, 0.5)}
_CURSORES = {"es": Qt.SizeFDiagCursor, "di": Qt.SizeFDiagCursor, "ds": Qt.SizeBDiagCursor,
             "ei": Qt.SizeBDiagCursor, "e": Qt.SizeHorCursor, "d": Qt.SizeHorCursor, "s": Qt.SizeVerCursor,
             "i": Qt.SizeVerCursor}
_SETAS = {Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0), Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1)}


def _redimensionar(retangulo, bordas, dx, dy) -> tuple:
    """As bordas indicadas andam; as opostas ficam onde estão e a janela não passa do mínimo."""
    x, y, w, h = retangulo
    minimo = pr.MINIMO_JANELA
    if "e" in bordas:
        novo = min(x + dx, x + w - minimo)
        x, w = novo, x + w - novo
    if "d" in bordas:
        w = max(w + dx, minimo)
    if "s" in bordas:
        novo = min(y + dy, y + h - minimo)
        y, h = novo, y + h - novo
    if "i" in bordas:
        h = max(h + dy, minimo)
    return x, y, w, h


class VistaPrancha(Papel):
    def __init__(self, janela):
        super().__init__(janela)
        self.selecionada = ""                      # id da janela
        self.enquadrando = ""                      # id da janela cujo desenho se arrasta
        self._arrasto = None

    # -- conteúdo --
    def _janelas(self) -> list:
        ativa = self.janela.prancha_ativa
        return pr.janelas_de(self.janela.doc.projeto, ativa) if ativa else []

    def _montar(self):
        j = self.janela
        if not j.prancha_ativa:
            return None
        return desenho_folha.compor(j.doc.projeto, j.catalogo, j.prancha_ativa, pintor_qt.medir, j.cadastro)

    def _janela(self, ident):
        return next((x for x in self._janelas() if x.id == ident), None)

    def atualizar(self):
        """O projeto ou a prancha mudou. Um arrasto em andamento é abandonado, para não recriar o que acabou de
        ser desfeito."""
        self._arrasto = None
        if self._janela(self.selecionada) is None:
            self.selecionada = ""
        if self._janela(self.enquadrando) is None:
            self.enquadrando = ""
        super().atualizar()

    def preparar(self):
        """Outra prancha: aparece inteira, sem seleção."""
        self.selecionada = self.enquadrando = ""
        super().preparar()

    def selecionar(self, ident):
        self.selecionada = ident if self._janela(ident) else ""
        if self.enquadrando != self.selecionada:
            self.enquadrando = ""
        self.janela.painel_prancha.atualizar()
        self.janela.barra_tela.atualizar_estado()
        self.update()

    def cancelar(self):
        """Esc: larga o arrasto; senão sai do enquadramento; senão solta a seleção."""
        if self._arrasto is not None:
            self._arrasto = None
        elif self.enquadrando:
            self.enquadrando = ""
        else:
            self.selecionar("")
        self.update()

    # -- mudanças --
    def _aplicar(self, descricao, ident, **campos):
        self.janela.aplicar(descricao, lambda p: pr.alterar_janela(p, ident, **campos))

    def apagar_selecionada(self):
        ident = self.selecionada
        if not ident:
            self.janela.mensagem.setText("Selecione uma janela na prancha para apagar.")
            return
        self.selecionada = self.enquadrando = ""
        self.janela.aplicar("Excluir janela", lambda p: pr.excluir_janela(p, ident))

    def _alca_em(self, pixel: QPointF):
        j = self._janela(self.selecionada)
        if j is None:
            return None
        for bordas, (fx, fy) in _ALCAS.items():
            q = self.para_tela((j.x + j.w * fx, j.y + j.h * fy))
            if abs(q.x() - pixel.x()) <= _ALCA and abs(q.y() - pixel.y()) <= _ALCA:
                return bordas
        return None

    def _janela_em(self, mm):
        for j in reversed(self._janelas()):                  # a de cima primeiro
            if j.x <= mm[0] <= j.x + j.w and j.y <= mm[1] <= j.y + j.h:
                return j
        return None

    # -- mouse e teclado --
    def mousePressEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = ev.position()
            return
        if ev.button() != Qt.LeftButton or not self.janela.prancha_ativa:
            return
        self.setFocus()
        mm = self.para_papel(ev.position())
        dentro = self._janela_em(mm)
        if self.enquadrando and dentro is not None and dentro.id == self.enquadrando:
            alvo, modo = dentro, "enquadrar"
        else:
            modo = self._alca_em(ev.position())
            if modo:
                alvo = self._janela(self.selecionada)
            else:
                alvo, modo = dentro, "mover"
                self.selecionar(alvo.id if alvo else "")
        if alvo is None:
            return
        ret = (alvo.x, alvo.y, alvo.w, alvo.h)
        self._arrasto = {"id": alvo.id, "modo": modo, "mm": mm, "pixel": ev.position(), "antes": ret, "ret": ret,
                         "desvio": (0.0, 0.0), "andou": False}

    def mouseMoveEvent(self, ev):
        if self._pan is not None:
            self.origem += ev.position() - self._pan
            self._pan = ev.position()
            self.update()
            return
        a = self._arrasto
        if a is None:
            modo = self._alca_em(ev.position())
            self.setCursor(_CURSORES.get(modo, Qt.ArrowCursor))
            return
        if not a["andou"] and (ev.position() - a["pixel"]).manhattanLength() < _CLIQUE:
            return
        a["andou"] = True
        mm = self.para_papel(ev.position())
        dx, dy = mm[0] - a["mm"][0], mm[1] - a["mm"][1]
        if a["modo"] == "enquadrar":
            a["desvio"] = (dx, dy)
        else:
            x, y, w, h = a["antes"]
            mover = a["modo"] == "mover"
            ret = (x + dx, y + dy, w, h) if mover else _redimensionar(a["antes"], a["modo"], dx, dy)
            if not ev.modifiers() & Qt.AltModifier:
                outras = [o for o in self._janelas() if o.id != a["id"]]
                ret = pr.encaixar(pr.prancha(self.janela.doc.projeto, self.janela.prancha_ativa), outras, ret,
                                  bordas="mover" if mover else a["modo"])
                if not mover:
                    ret = _redimensionar(ret, a["modo"], 0.0, 0.0)
            a["ret"] = ret
        self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self._pan = None
            return
        a, self._arrasto = self._arrasto, None
        j = self._janela(a["id"]) if a else None
        if j is None or not a["andou"]:
            self.update()
            return
        if a["modo"] == "enquadrar":
            p, cat = self.janela.doc.projeto, self.janela.catalogo
            escala = self.folha().escalas[j.id]
            cx, cy = desenho_folha.centro_da_janela(p, cat, j, escala)
            dx, dy = a["desvio"]
            self._aplicar("Enquadrar janela", j.id, cx=cx - dx * escala / 1000.0, cy=cy + dy * escala / 1000.0)
        elif a["ret"] != a["antes"]:
            x, y, w, h = (round(v, 2) for v in a["ret"])
            self._aplicar("Mover janela" if a["modo"] == "mover" else "Redimensionar janela", j.id,
                          x=x, y=y, w=w, h=h)
        self.update()

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.MiddleButton:
            self.enquadrar()
            return
        if ev.button() != Qt.LeftButton:
            return
        j = self._janela_em(self.para_papel(ev.position()))
        self._arrasto = None
        if j is not None:
            self.selecionar(j.id)
            if j.tabela:                                     # não há desenho para arrastar dentro dela
                self.update()
                return
            self.enquadrando = j.id
            self.janela.mensagem.setText("Enquadrando: arraste o desenho dentro da janela. Esc termina.")
        self.update()

    def menu_no_ponto(self, pixel):
        j = self._janela_em(self.para_papel(QPointF(pixel)))
        if j is not None:
            self.selecionar(j.id)
        self.janela.mostrar_menu(("tabela" if j.tabela else "janela", j.id) if j is not None else ("folha",), self.mapToGlobal(pixel))

    def contextMenuEvent(self, ev):
        self.menu_no_ponto(ev.pos())

    def keyPressEvent(self, ev):
        if ev.key() in (Qt.Key_Delete, Qt.Key_Backspace):
            self.apagar_selecionada()
        elif ev.key() == Qt.Key_Escape:
            self.cancelar()
        elif ev.key() in _SETAS and self._janela(self.selecionada) is not None:
            j = self._janela(self.selecionada)
            passo = 10.0 if ev.modifiers() & Qt.ShiftModifier else 1.0
            dx, dy = _SETAS[ev.key()]
            self._aplicar("Mover janela", j.id, x=round(j.x + dx * passo, 2), y=round(j.y + dy * passo, 2))
        else:
            super().keyPressEvent(ev)

    # -- desenho --
    def pintar_por_cima(self, p):
        """Marcas só da tela (seleção, alças e prévia do arrasto); o pintor está em mm de papel."""
        def caneta(cor, largura=1.5, estilo=Qt.SolidLine):
            c = QPen(cor, largura, estilo)
            c.setCosmetic(True)
            return c
        j = self._janela(self.selecionada)
        if j is None:
            return
        p.setBrush(Qt.NoBrush)
        p.setPen(caneta(_ENQUADRANDO, 2.5) if self.enquadrando == j.id else caneta(_DESTAQUE))
        p.drawRect(QRectF(j.x, j.y, j.w, j.h))
        if self.enquadrando != j.id:
            lado = _ALCA / self.zoom
            p.setBrush(QColor("white"))
            p.setPen(caneta(_DESTAQUE))
            for fx, fy in _ALCAS.values():
                p.drawRect(QRectF(j.x + j.w * fx - lado / 2, j.y + j.h * fy - lado / 2, lado, lado))
        a = self._arrasto
        if a and a["andou"]:
            p.setBrush(Qt.NoBrush)
            if a["modo"] == "enquadrar":
                dx, dy = a["desvio"]
                p.setPen(caneta(_ENQUADRANDO, 1.5, Qt.DashLine))
                p.drawRect(QRectF(j.x + dx, j.y + dy, j.w, j.h))
                centro = QPointF(j.x + j.w / 2, j.y + j.h / 2)
                p.drawLine(centro, centro + QPointF(dx, dy))
            else:
                p.setPen(caneta(_DESTAQUE, 1.5, Qt.DashLine))
                p.drawRect(QRectF(*a["ret"]))
