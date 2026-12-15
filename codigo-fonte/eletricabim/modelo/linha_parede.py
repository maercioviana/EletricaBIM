# SPDX-License-Identifier: GPL-3.0-or-later
"""Do que se clica ao eixo guardado: linha de desenho (eixo ou face), retângulo e trechos que ainda faltam."""
from __future__ import annotations

import math

from . import geometria as geo
from .operacoes import COMPRIMENTO_MINIMO, ErroOperacao

LINHAS = ("eixo", "esquerda", "direita")
MEDIDAS = ("eixo", "interna", "externa")


def eixo_da_linha(cliques, espessura, linha: str, fechado: bool = False) -> list:
    """Pontos do eixo para os pontos clicados na ``linha`` escolhida (face esquerda ou direita no sentido do
    desenho). Nos cantos, as retas deslocadas se encontram; ``fechado`` fecha também o último com o primeiro."""
    if linha not in LINHAS:
        raise ErroOperacao("Linha de desenho desconhecida.")
    cliques = [(float(x), float(y)) for x, y in cliques]
    if linha == "eixo" or len(cliques) < 2:
        return cliques
    afastamento = -espessura / 2 if linha == "esquerda" else espessura / 2      # o eixo fica do outro lado da face
    n = len(cliques)
    retas = []                                      # (início deslocado, fim deslocado, direção)
    for k in range(n if fechado else n - 1):
        a, b = cliques[k], cliques[(k + 1) % n]
        c = math.dist(a, b)
        if c < 1e-9:
            raise ErroOperacao("Dois pontos seguidos no mesmo lugar.")
        ux, uy = (b[0] - a[0]) / c, (b[1] - a[1]) / c
        dx, dy = -uy * afastamento, ux * afastamento
        retas.append(((a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy), (ux, uy)))

    def encontro(antes, depois):
        (_, fim, (ux, uy)), (ini, _, (vx, vy)) = antes, depois
        den = ux * vy - uy * vx
        if abs(den) < 1e-6:                         # alinhadas: fica a ponta deslocada
            return fim
        s = ((ini[0] - fim[0]) * vy - (ini[1] - fim[1]) * vx) / den
        return fim[0] + ux * s, fim[1] + uy * s
    saida = []
    for k in range(n):
        if fechado:
            saida.append(encontro(retas[k - 1], retas[k]))
        elif k == 0:
            saida.append(retas[0][0])
        elif k == n - 1:
            saida.append(retas[-1][1])
        else:
            saida.append(encontro(retas[k - 1], retas[k]))
    return [(round(x, 9) + 0.0, round(y, 9) + 0.0) for x, y in saida]


def retangulo(c1, c2, espessura, medida: str = "eixo") -> list:
    """Quatro cantos do eixo, no sentido anti-horário. ``interna``/``externa``: os cantos clicados são das faces."""
    if medida not in MEDIDAS:
        raise ErroOperacao("Medida do retângulo desconhecida.")
    x0, x1 = sorted((float(c1[0]), float(c2[0])))
    y0, y1 = sorted((float(c1[1]), float(c2[1])))
    if not all(math.isfinite(v) for v in (x0, x1, y0, y1)):
        raise ErroOperacao("Canto inválido.")
    minimo = {"eixo": COMPRIMENTO_MINIMO, "interna": COMPRIMENTO_MINIMO,
              "externa": espessura + COMPRIMENTO_MINIMO}[medida]
    if x1 - x0 < minimo or y1 - y0 < minimo:
        raise ErroOperacao("Retângulo pequeno demais.")
    fora = {"eixo": 0.0, "interna": espessura / 2, "externa": -espessura / 2}[medida]
    x0, y0, x1, y1 = (round(v, 9) + 0.0 for v in (x0 - fora, y0 - fora, x1 + fora, y1 + fora))
    return [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]


def trechos_que_faltam(p, pav, a, b, espessura) -> list:
    """Pedaços de ``a``→``b`` onde ainda não há parede no mesmo eixo."""
    comprimento = math.dist(a, b)
    if comprimento < COMPRIMENTO_MINIMO:
        return []
    base = type("Reta", (), {"x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1]})
    ocupados = []
    for w in p.paredes_do(pav):
        s = geo._na_reta(base, w)
        if s is not None:
            ocupados.append(sorted(s))
    ux, uy = (b[0] - a[0]) / comprimento, (b[1] - a[1]) / comprimento
    livres, inicio = [], 0.0
    for lo, hi in sorted(ocupados):
        if min(lo, comprimento) - inicio >= COMPRIMENTO_MINIMO:
            livres.append((inicio, min(lo, comprimento)))
        inicio = max(inicio, hi)
    if comprimento - inicio >= COMPRIMENTO_MINIMO:
        livres.append((inicio, comprimento))

    def ponto(s):
        if s == 0.0:
            return a
        return b if s == comprimento else (a[0] + ux * s, a[1] + uy * s)
    return [(ponto(i), ponto(f)) for i, f in livres]
