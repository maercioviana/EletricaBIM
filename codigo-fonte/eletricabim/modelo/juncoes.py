# SPDX-License-Identifier: GPL-3.0-or-later
"""Acabamento das junções de paredes em qualquer ângulo.

1. Pontas que coincidem formam um **nó**. Uma ponta que chega no meio de outra parede (no eixo ou dentro da
   espessura dela, até a face) é levada ao eixo, e a parede atravessada é dividida ali: o encontro em T vira um
   nó comum.
2. Em cada nó, as paredes são ordenadas por ângulo, e cada par vizinho divide um canto: o cruzamento das duas
   faces que se olham. Os pedaços se encaixam sem fresta nem sobreposição.
3. Em ângulo muito agudo, a ponta do canto externo ficaria longa demais e é chanfrada.

As paredes do modelo não são alteradas: isto é só a forma desenhada (planta, seleção, ambientes e, depois, 3D).
"""
from __future__ import annotations

import math

from shapely import union_all
from shapely.geometry import Polygon

GRADE = 1e-7               # m: coordenadas arredondadas a 0,0001 mm na união
MESMO_PONTO = 0.01          # m: pontas a menos disto são o mesmo nó
FOLGA_FACE = 0.005          # m: tolerância para considerar a ponta "na face" da outra parede
LIMITE_MITRA = 6.0          # canto externo além de 6 meias-espessuras (ângulo < ~19°) é chanfrado
CHANFRO = 3.0               # ... e o corte fica a 3 meias-espessuras do nó
COSTURA = 0.0004            # m: fecha frestas de arredondamento ao unir os pedaços


def _unit(a, b):
    d = math.dist(a, b)
    return (b[0] - a[0]) / d, (b[1] - a[1]) / d


def _cruzar(p, u, q, v):
    """Parâmetro s tal que p + u·s está na reta q + v·t; None se paralelas."""
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-6:
        return None
    return ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den


def _pontas_no_eixo(paredes):
    """{id: [a, b]} com as pontas agrupadas em nós e as de encontro em T levadas ao eixo atravessado."""
    pontas = {w.id: [(w.x1, w.y1), (w.x2, w.y2)] for w in paredes}
    nos: list = []                                  # representantes dos nós
    for w in paredes:                               # 1) pontas coincidentes
        for i in (0, 1):
            p = pontas[w.id][i]
            q = next((n for n in nos if math.dist(n, p) <= MESMO_PONTO), None)
            if q is None:
                nos.append(p)
            else:
                pontas[w.id][i] = q
    juntas = {}
    for w in paredes:
        for p in pontas[w.id]:
            juntas[p] = juntas.get(p, 0) + 1
    novos = {}                                      # 2) pontas soltas que chegam no meio de outra parede
    for w in paredes:
        for i in (0, 1):
            p = novos.get(pontas[w.id][i], pontas[w.id][i])
            if juntas.get(pontas[w.id][i], 0) > 1:
                continue
            outro = pontas[w.id][1 - i]
            if math.dist(p, outro) < 1e-9:
                continue
            u = _unit(outro, p)                     # direção do ramo, chegando em p
            melhor = None
            for o in paredes:
                if o is w:
                    continue
                a, b = pontas[o.id]
                if math.dist(a, b) < 1e-9:
                    continue
                v = _unit(a, b)
                t = (p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]
                dist = abs((p[0] - a[0]) * v[1] - (p[1] - a[1]) * v[0])
                if dist > o.espessura / 2 + FOLGA_FACE or not MESMO_PONTO < t < math.dist(a, b) - MESMO_PONTO:
                    continue
                s = _cruzar(p, u, a, v)             # onde o eixo do ramo cruza o eixo atravessado
                if s is None:
                    continue
                q = (p[0] + u[0] * s, p[1] + u[1] * s)
                tq = (q[0] - a[0]) * v[0] + (q[1] - a[1]) * v[1]
                if not -MESMO_PONTO <= tq <= math.dist(a, b) + MESMO_PONTO or math.dist(outro, q) < MESMO_PONTO:
                    continue
                if melhor is None or dist < melhor[0]:
                    melhor = (dist, q)
            if melhor:
                q = next((n for n in list(novos.values()) + nos if math.dist(n, melhor[1]) <= MESMO_PONTO),
                         melhor[1])
                pontas[w.id][i] = q
    return pontas


def _trechos(paredes):
    """Divide cada eixo nos nós que caem no meio dele. Devolve [(parede, a, b)]."""
    pontas = _pontas_no_eixo(paredes)
    todos = list(dict.fromkeys(p for par in pontas.values() for p in par))
    saida = []
    for w in paredes:
        a, b = pontas[w.id]
        c = math.dist(a, b)
        if c < 1e-9:
            continue
        v = _unit(a, b)
        meio = []
        for p in todos:
            t = (p[0] - a[0]) * v[0] + (p[1] - a[1]) * v[1]
            if MESMO_PONTO < t < c - MESMO_PONTO and abs((p[0] - a[0]) * v[1] - (p[1] - a[1]) * v[0]) <= 1e-4:
                meio.append((t, p))
        cadeia = [a] + [p for _, p in sorted(meio)] + [b]
        saida += [(w, x, y) for x, y in zip(cadeia, cadeia[1:])]
    return saida


def _cantos(no, saindo):
    """``saindo``: [(chave, direção a partir do nó, meia espessura, comprimento)].
    Devolve {chave: (pontos do lado direito, pontos do lado esquerdo)}, do eixo para fora do nó."""
    ordem = sorted(saindo, key=lambda s: math.atan2(s[1][1], s[1][0]))
    direita = {s[0]: None for s in ordem}
    esquerda = dict(direita)
    n = len(ordem)

    def lado(d, h, sinal):                          # ponto da face junto ao nó (+1 esquerda, -1 direita)
        return no[0] - d[1] * h * sinal, no[1] + d[0] * h * sinal
    for k in range(n):
        i, j = ordem[k], ordem[(k + 1) % n]         # a esquerda de i olha para a direita de j (anti-horário)
        pi, pj = lado(i[1], i[2], 1), lado(j[1], j[2], -1)
        if n == 1:                                  # ponta livre: corte reto
            esquerda[i[0]], direita[i[0]] = [pi], [pj]
            break
        s = _cruzar(pi, i[1], pj, j[1])
        if s is None:                               # alinhadas: cada uma com a própria face (degrau)
            esquerda[i[0]], direita[j[0]] = [pi], [pj]
            continue
        canto = (pi[0] + i[1][0] * s, pi[1] + i[1][1] * s)
        tj = (canto[0] - pj[0]) * j[1][0] + (canto[1] - pj[1]) * j[1][1]
        longe = math.dist(canto, no) > LIMITE_MITRA * max(i[2], j[2])
        passa = s > i[3] or tj > j[3]               # o canto cairia além do fim de uma das paredes
        if passa or (longe and s < 0):              # só a ponta externa é chanfrada
            esquerda[i[0]], direita[j[0]] = [pi], [pj]
            if longe and s < 0:
                def cortado(p, d, h):
                    recuo = -math.sqrt(CHANFRO ** 2 - 1.0) * h
                    return p[0] + d[0] * recuo, p[1] + d[1] * recuo
                ci, cj = cortado(pi, i[1], i[2]), cortado(pj, j[1], j[2])
                # do eixo para fora: o pedaço i leva a ponta chanfrada inteira (pi → ci → cj → pj → nó)
                esquerda[i[0]], direita[j[0]] = [pj, cj, ci, pi], [pj]
        else:
            esquerda[i[0]], direita[j[0]] = [canto], [canto]
    return {k: (direita[k], esquerda[k]) for k in direita}


def poligonos(paredes) -> dict:
    """{id da parede: geometria Shapely com as junções acabadas}."""
    trechos = _trechos(paredes)
    nos: dict = {}
    for idx, (w, a, b) in enumerate(trechos):
        c = math.dist(a, b)
        nos.setdefault(a, []).append(((idx, 0), _unit(a, b), w.espessura / 2, c))
        nos.setdefault(b, []).append(((idx, 1), _unit(b, a), w.espessura / 2, c))
    cantos = {}
    for no, saindo in nos.items():
        cantos.update(_cantos(no, saindo))
    partes: dict = {w.id: [] for w in paredes}
    for idx, (w, a, b) in enumerate(trechos):
        dir_a, esq_a = cantos[(idx, 0)]
        dir_b, esq_b = cantos[(idx, 1)]
        # contorno anti-horário: lado direito de a para b, nó b, lado esquerdo de volta, nó a
        anel = (list(dir_a) + list(reversed(esq_b)) + [b] + list(dir_b) + list(reversed(esq_a)) + [a])
        poli = Polygon(anel)
        if not poli.is_valid:
            poli = poli.buffer(0)
        partes[w.id].append(poli)
    return {i: unir(ps) for i, ps in partes.items() if ps}


def unir(geoms):
    """União sem frestas de arredondamento nem vértices sobrando."""
    # a grade evita um defeito da união: com cantos quase coincidentes, uma parede inteira era descartada
    u = union_all(list(geoms), grid_size=GRADE)
    u = u.buffer(COSTURA, join_style="mitre", mitre_limit=50).buffer(-COSTURA, join_style="mitre", mitre_limit=50)
    return u.simplify(0.0002)
