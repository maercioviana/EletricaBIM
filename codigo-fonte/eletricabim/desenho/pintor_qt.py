# SPDX-License-Identifier: GPL-3.0-or-later
"""Pinta uma ``Folha`` com o Qt, na tela ou no PDF. O pintor já chega na escala de 1 unidade = 1 mm."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainterPath, QPen, QPolygonF, QTransform

from .primitivas import Area, Figura, Grupo, Linha, Texto

_BASE = 100                      # tamanho em que a letra é pedida ao Qt: ele não aceita 2,2 px; depois se reduz
_FAMILIA = "Segoe UI"
_ALINHAMENTO = {"e": Qt.AlignLeft, "c": Qt.AlignHCenter, "d": Qt.AlignRight}


def _fonte(negrito: bool) -> QFont:
    f = QFont(_FAMILIA)
    f.setPixelSize(_BASE)
    f.setBold(negrito)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def medir(texto: str, altura: float, negrito: bool = False) -> float:
    """Largura em mm de um texto com letra de ``altura`` mm. Precisa de um QGuiApplication."""
    return QFontMetricsF(_fonte(negrito)).horizontalAdvance(texto) * altura / _BASE


def _caneta(cor, largura, tracejada=False, cosmetica=False) -> QPen:
    caneta = QPen(QColor(cor), largura, Qt.DashLine if tracejada else Qt.SolidLine, Qt.FlatCap, Qt.MiterJoin)
    caneta.setCosmetic(cosmetica)
    return caneta


def _poligono(pontos) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in pontos])


def _linha(p, i, cosmetica=False):
    p.setPen(_caneta(i.cor, 1 if cosmetica else i.largura, i.tracejada, cosmetica))
    p.setBrush(Qt.NoBrush)
    (p.drawPolygon if i.fechada else p.drawPolyline)(_poligono(i.pontos))


def _um(p, i, recursos, imagens):
    if isinstance(i, Linha):
        _linha(p, i)
    elif isinstance(i, Area):
        forma = QPainterPath()
        forma.setFillRule(Qt.OddEvenFill)
        for anel in i.aneis:
            forma.addPolygon(_poligono(anel))
            forma.closeSubpath()
        p.setPen(_caneta(i.contorno, i.largura) if i.contorno else Qt.NoPen)
        p.setBrush(QColor(i.preencher) if i.preencher else Qt.NoBrush)
        p.drawPath(forma)
    elif isinstance(i, Texto):
        s = i.altura / _BASE
        p.save()
        p.translate(i.x, i.y)
        p.scale(s, s)
        p.setFont(_fonte(i.negrito))
        p.setPen(QColor(i.cor))
        p.drawText(QRectF(0, 0, i.w / s, i.h / s),
                   int(_ALINHAMENTO[i.alinhamento] | Qt.AlignVCenter | Qt.TextSingleLine | Qt.TextDontClip), i.texto)
        p.restore()
    elif isinstance(i, Grupo):
        p.save()
        p.setClipRect(QRectF(*i.recorte), Qt.IntersectClip)
        for filho in i.itens:
            _um(p, filho, recursos, imagens)
        p.restore()
    elif isinstance(i, Figura):
        if i.recurso not in imagens:
            imagens[i.recurso] = QImage.fromData(recursos.get(i.recurso, b""))
        if imagens[i.recurso].isNull():
            return
        p.save()
        p.setTransform(QTransform(*i.matriz), True)
        p.setOpacity(i.opacidade)
        p.setRenderHint(p.RenderHint.SmoothPixmapTransform)
        p.drawImage(QRectF(0, 0, i.largura_px, i.altura_px), imagens[i.recurso])
        p.restore()


def pintar(p, folha, recursos, tela: bool = False, imagens: dict | None = None) -> None:
    """``tela``: também os contornos das janelas, que nunca vão para o PDF. ``imagens``: cache de quem repinta."""
    imagens = {} if imagens is None else imagens
    p.save()
    for item in folha.itens:
        _um(p, item, recursos, imagens)
    if tela:
        for item in folha.so_tela:
            _linha(p, item, cosmetica=True)
    p.restore()
