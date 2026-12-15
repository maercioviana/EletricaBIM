# SPDX-License-Identifier: GPL-3.0-or-later
"""Geometria em planta: ancoragem em parede, snaps, ortogonal e ambientes."""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from shapely.geometry import Point, Polygon

PRIORIDADE = ("ponta", "intersecao", "meio", "perpendicular", "grade")
RAIO_PAREDE = 0.8          # m, distância até a face para o elemento grudar
AREA_MINIMA = 0.3          # m², vazios menores não são ambientes


def comprimento(w) -> float:
    return math.hypot(w.x2 - w.x1, w.y2 - w.y1)


def eixo(w):
    """(ux, uy, comprimento) da parede, do início para o fim."""
    c = comprimento(w)
    return (w.x2 - w.x1) / c, (w.y2 - w.y1) / c, c


def ancorar(w, ponto):
    """(t, lado) do ponto em relação à parede: distância ao longo dela e face (+1 esquerda, -1 direita)."""
    ux, uy, c = eixo(w)
    dx, dy = ponto[0] - w.x1, ponto[1] - w.y1
    t = min(max(dx * ux + dy * uy, 0.0), c)
    lado = 1 if ux * dy - uy * dx >= 0 else -1
    return t, lado


def pose_na_parede(w, t, lado):
    """(x, y, ângulo) na face: o +y local do elemento aponta para fora da parede."""
    ux, uy, _ = eixo(w)
    nx, ny = -uy * lado, ux * lado
    return (w.x1 + ux * t + nx * w.espessura / 2, w.y1 + uy * t + ny * w.espessura / 2,
            math.degrees(math.atan2(-nx, ny)))


FOLGA_ALINHADO = 0.01      # m: desvio e folga aceitos entre trechos da mesma parede


def _na_reta(base, w):
    """(s_inicio, s_fim) das pontas de ``w`` ao longo do eixo de ``base``; None se não estiver na mesma reta."""
    ux, uy, _ = eixo(base)
    saida = []
    for x, y in ((w.x1, w.y1), (w.x2, w.y2)):
        dx, dy = x - base.x1, y - base.y1
        if abs(dx * uy - dy * ux) > FOLGA_ALINHADO:
            return None
        saida.append(dx * ux + dy * uy)
    return tuple(saida)


def trechos_da_parede(paredes, base) -> dict:
    """{id: (parede, s_inicio, s_fim)}: ``base`` e os trechos alinhados, encostados e de mesma espessura."""
    candidatos = {}
    for w in paredes:
        if w.pav == base.pav and abs(w.espessura - base.espessura) < 1e-3:
            s = _na_reta(base, w)
            if s is not None:
                candidatos[w.id] = (w, *s)
    juntos = {base.id: (base, 0.0, comprimento(base))}
    ini, fim = 0.0, comprimento(base)
    cresceu = True
    while cresceu:
        cresceu = False
        for ident, (w, s0, s1) in candidatos.items():
            lo, hi = sorted((s0, s1))
            if ident not in juntos and lo <= fim + FOLGA_ALINHADO and hi >= ini - FOLGA_ALINHADO:
                juntos[ident] = (w, s0, s1)
                ini, fim, cresceu = min(ini, lo), max(fim, hi), True
    return juntos


def mesma_face(p, a, b, oposta: bool = False):
    """(sa, sb, aberturas) se os dois pontos estão na mesma face (ou, com ``oposta``, em faces opostas) da mesma
    parede ou de trechos alinhados e encostados dela; senão None. ``sa`` e ``sb``: distâncias numa coordenada comum;
    ``aberturas``: [(tipo, centro, largura, altura, peitoril)] nessa coordenada."""
    if not a.parede or not b.parede:
        return None
    base = p.parede(a.parede)
    if base is None:
        return None
    if a.parede == b.parede:
        trechos = {base.id: (base, 0.0, comprimento(base))}
    else:
        outra = p.parede(b.parede)
        if outra is None or _na_reta(base, outra) is None:        # descarte barato antes de montar a cadeia
            return None
        trechos = trechos_da_parede(p.paredes, base)
        if b.parede not in trechos:
            return None

    def comum(parede_id, t):
        _, s0, s1 = trechos[parede_id]
        return s0 + (t if s1 >= s0 else -t)

    def face(e):
        _, s0, s1 = trechos[e.parede]
        return e.lado if s1 >= s0 else -e.lado
    if (face(a) == face(b)) == oposta:
        return None
    vaos = [(o.tipo, comum(o.parede, o.centro), o.largura, o.altura, o.peitoril)
            for o in p.aberturas if o.parede in trechos]
    return comum(a.parede, a.t), comum(b.parede, b.t), vaos


def distancia_segmento(p, a, b) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 < 1e-18 else min(max(((p[0] - ax) * dx + (p[1] - ay) * dy) / l2, 0.0), 1.0)
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def parede_proxima(paredes, ponto, raio: float = RAIO_PAREDE):
    melhor = None
    for w in paredes:
        d = distancia_segmento(ponto, (w.x1, w.y1), (w.x2, w.y2)) - w.espessura / 2
        if d <= raio and (melhor is None or d < melhor[0]):
            melhor = (d, w)
    return melhor[1] if melhor else None


def alinhar_cursor(cursor, pontas, tol):
    """(ponto, guias): encaixa o X e/ou o Y do cursor no de uma ponta de parede. ``guias``: [(ponta, ponto)]."""
    ponto, donos = [cursor[0], cursor[1]], []
    for eixo in (0, 1):
        perto = [(abs(q[eixo] - cursor[eixo]), q) for q in pontas if abs(q[eixo] - cursor[eixo]) <= tol]
        if perto:
            q = min(perto)[1]
            ponto[eixo] = q[eixo]
            donos.append(q)
    ponto = tuple(ponto)
    return ponto, [(q, ponto) for q in dict.fromkeys(donos)]


def orto(origem, ponto):
    dx, dy = ponto[0] - origem[0], ponto[1] - origem[1]
    return (ponto[0], origem[1]) if abs(dx) >= abs(dy) else (origem[0], ponto[1])


class IndiceSnap:
    """Segmentos candidatos a snap, filtrados por caixa envolvente (rápido mesmo com DXF grande)."""

    def __init__(self, segmentos):
        self.s = np.array([(a[0], a[1], b[0], b[1]) for a, b in segmentos], dtype=float).reshape(-1, 4)
        self.xmin = np.minimum(self.s[:, 0], self.s[:, 2])
        self.xmax = np.maximum(self.s[:, 0], self.s[:, 2])
        self.ymin = np.minimum(self.s[:, 1], self.s[:, 3])
        self.ymax = np.maximum(self.s[:, 1], self.s[:, 3])

    def perto(self, p, tol):
        m = ((self.xmin <= p[0] + tol) & (self.xmax >= p[0] - tol)
             & (self.ymin <= p[1] + tol) & (self.ymax >= p[1] - tol))
        return [((r[0], r[1]), (r[2], r[3])) for r in self.s[m].tolist()]

    def snap(self, cursor, tol, modos, origem=None, passo=0.1):
        """(ponto, modo) pela ordem de ``PRIORIDADE``; sem candidato, (cursor, None)."""
        perto = self.perto(cursor, tol)
        for modo in PRIORIDADE:
            if modo not in modos:
                continue
            cand = []
            if modo == "ponta":
                cand = [q for s in perto for q in s]
            elif modo == "meio":
                cand = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in perto]
            elif modo == "intersecao":
                for i, (a, b) in enumerate(perto[:200]):
                    for c, d in perto[i + 1:200]:
                        q = _cruzamento(a, b, c, d)
                        if q:
                            cand.append(q)
            elif modo == "perpendicular" and origem is not None:
                for a, b in perto:
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    l2 = dx * dx + dy * dy
                    if l2 > 1e-12:
                        t = ((origem[0] - a[0]) * dx + (origem[1] - a[1]) * dy) / l2
                        if 0 <= t <= 1:
                            cand.append((a[0] + t * dx, a[1] + t * dy))
            elif modo == "grade":
                return (round(round(cursor[0] / passo) * passo, 9), round(round(cursor[1] / passo) * passo, 9)), modo
            dentro = [(math.dist(q, cursor), q) for q in cand if math.dist(q, cursor) <= tol]
            if dentro:
                return min(dentro)[1], modo
        return cursor, None


def _cruzamento(a, b, c, d):
    den = (b[0] - a[0]) * (d[1] - c[1]) - (b[1] - a[1]) * (d[0] - c[0])
    if abs(den) < 1e-12:
        return None
    t = ((c[0] - a[0]) * (d[1] - c[1]) - (c[1] - a[1]) * (d[0] - c[0])) / den
    u = ((c[0] - a[0]) * (b[1] - a[1]) - (c[1] - a[1]) * (b[0] - a[0])) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
    return None


@dataclass
class Sala:
    contorno: list            # [(x, y)]
    area: float
    centro: tuple
    nome: str = ""
    uso: str = "seco"
    marca: str | None = None


def ambientes(paredes, marcas) -> list[Sala]:
    """Vazios fechados pelas paredes de um pavimento, com a área útil."""
    if len(paredes) < 3:
        return []
    from . import juncoes                       # importação tardia: junções usa só o Shapely
    uniao = juncoes.unir(juncoes.poligonos(paredes).values())
    partes = getattr(uniao, "geoms", [uniao])
    salas = []
    for parte in partes:
        for furo in parte.interiors:
            poli = Polygon(furo)
            if poli.area < AREA_MINIMA:
                continue
            c = poli.representative_point()
            sala = Sala(list(poli.exterior.coords)[:-1], poli.area, (c.x, c.y))
            for m in marcas:
                if poli.covers(Point(m.x, m.y)):
                    sala.nome, sala.uso, sala.marca = m.nome, m.uso, m.id
            salas.append(sala)
    return salas
