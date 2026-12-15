# SPDX-License-Identifier: GPL-3.0-or-later
"""Escolha da curva de cada trecho (comprimento + cruzamentos) e contagem dos cruzamentos do projeto."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from shapely.geometry import LineString, Polygon
from shapely.ops import unary_union

from . import curvas
from . import geometria as geo
from . import juncoes

FOLGA = 0.05                 # toques a menos disto de uma caixa comum não são cruzamento
AFASTAMENTO = 0.15           # duas curvas a menos disto no trecho central estão sobrepostas
PENA_FORA = 100.0            # sair da área construída
PENA_SOBREPOSTA = 100.0
IGUAL = 0.04                 # a menos disto as duas curvas são, na tela, uma só
_N = 24                      # segmentos de cada candidata
_N_DESENHO = 48
_MEIOS = [int(_N * t) for t in (0.35, 0.5, 0.65)]


def _candidatas() -> list:
    formas = [(s, s) for s in (0.08, 0.15, 0.25, 0.35)]
    for s in (0.08, 0.15):
        formas += [(s, 2 * s), (2 * s, s)]
    return [[[1 / 3, k * s1], [2 / 3, k * s2]] for s1, s2 in formas for k in (1, -1)]


CANDIDATAS = _candidatas()


def _na_corda_unitaria(curva, n: int = _N):
    """(pontos, comprimento) da candidata na corda (0,0)→(1,0); noutra corda basta girar e escalar."""
    a, b = (0.0, 0.0), (1.0, 0.0)
    c1, c2 = curvas.controles(a, b, curva)
    return np.asarray(curvas.amostrar(a, c1, c2, b, n)), curvas.comprimento(a, c1, c2, b)


_GUARDADAS: dict = {}


def amostras(a, b, curva) -> np.ndarray:
    """Pontos da curva entre ``a`` e ``b``, pela forma na corda unitária."""
    chave = (curva[0][0], curva[0][1], curva[1][0], curva[1][1])
    unit = _GUARDADAS.get(chave)
    if unit is None:
        if len(_GUARDADAS) > 500:
            _GUARDADAS.clear()
        unit = _GUARDADAS[chave] = _na_corda_unitaria(curva, _N_DESENHO)[0]
    v = np.array([b[0] - a[0], b[1] - a[1]], dtype=float)
    return np.array(a, dtype=float) + unit @ np.array([v, [-v[1], v[0]]])


def _forca(curva):
    """Desempate: menor curvatura, depois o lado positivo."""
    return (max(abs(curva[0][1]), abs(curva[1][1])), -(curva[0][1] + curva[1][1]))


def _em_ordem(formas) -> list:
    return sorted(((*_na_corda_unitaria(c), c) for c in formas), key=lambda x: (round(x[1], 9), _forca(x[2])))


_UNITARIAS = _em_ordem(CANDIDATAS)
# só testadas quando todas as comuns ficariam sobre outra curva (muitos circuitos entre as mesmas caixas)
_EXTRAS = _em_ordem([[[1 / 3, k * s], [2 / 3, k * s]] for s in (0.115, 0.2, 0.3, 0.45, 0.55, 0.65) for k in (1, -1)])


@dataclass
class Escolha:
    curva: list
    nota: float
    cruzados: tuple = ()


class Malha:
    """Eletrodutos já traçados, prontos para testar cruzamento. Itens: (id, poligonal em planta, pontas)."""

    def __init__(self, itens=()):
        self.itens: dict = {}                     # id -> (linha, aparada, pontas, limites)
        self._tabela = None
        for ident, poli, caixas in itens:
            self.por(ident, poli, caixas)

    def por(self, ident, poli, caixas) -> None:
        linha = LineString(poli)
        curta = _aparar(linha)
        shapely.prepare(linha)                    # preparadas uma vez: cada teste de toque fica barato
        shapely.prepare(curta)
        self.itens[ident] = (linha, curta, _chaves(caixas), linha.bounds)
        self._tabela = None

    def tirar(self, ident) -> None:
        if self.itens.pop(ident, None) is not None:
            self._tabela = None

    def tabela(self):
        """(ids, linhas, aparadas, limites) em vetores, refeita só quando a malha muda."""
        if self._tabela is None:
            ids = list(self.itens)
            linhas, aparadas = np.empty(len(ids), dtype=object), np.empty(len(ids), dtype=object)
            linhas[:] = [self.itens[i][0] for i in ids]
            aparadas[:] = [self.itens[i][1] for i in ids]
            limites = np.array([self.itens[i][3] for i in ids], dtype=float).reshape(len(ids), 4)
            self._tabela = (ids, linhas, aparadas, limites)
        return self._tabela

    def perto(self, x0, y0, x1, y1, folga: float = AFASTAMENTO):
        ids, linhas, aparadas, lim = self.tabela()
        if not ids:
            return ids, linhas, aparadas
        m = ((lim[:, 0] <= x1 + folga) & (lim[:, 2] >= x0 - folga) & (lim[:, 1] <= y1 + folga)
             & (lim[:, 3] >= y0 - folga))
        return [ids[i] for i in np.nonzero(m)[0]], linhas[m], aparadas[m]


def _chaves(pontas) -> frozenset:
    return frozenset((round(float(x), 6), round(float(y), 6)) for x, y in pontas)


def _aparar(linha: LineString, folga: float = FOLGA):
    """A linha sem os primeiros e os últimos ``folga`` metros: dois trechos que só se tocam na caixa em comum
    deixam de se tocar depois de aparados."""
    return _aparar_pontos(shapely.get_coordinates(linha), folga)


def _aparar_pontos(q: np.ndarray, folga: float = FOLGA):
    passos = np.hypot(*(q[1:] - q[:-1]).T)
    andado = np.concatenate(([0.0], np.cumsum(passos)))
    total = andado[-1]
    if total <= 2 * folga:
        return LineString()
    i = int(np.searchsorted(andado, folga, side="right"))         # primeiro ponto depois do corte inicial
    j = int(np.searchsorted(andado, total - folga, side="left"))   # primeiro ponto a partir do corte final

    def em(k, s):
        return q[k - 1] + (q[k] - q[k - 1]) * ((s - andado[k - 1]) / (passos[k - 1] or 1.0))
    return shapely.linestrings(np.vstack((em(i, folga), q[i:j], em(j, total - folga))))


def cruzam(a: list, b: list, comuns: list, folga: float = FOLGA) -> bool:
    la, lb = LineString(a), LineString(b)
    if comuns:
        return bool(_aparar(la, folga).intersects(_aparar(lb, folga)))
    return bool(la.intersects(lb))


def _cruzados(malha: Malha, linha, chaves, ids, linhas, aparadas) -> list:
    if not ids:
        return []
    toca = np.nonzero(shapely.intersects(linhas, linha))[0]
    juntos = [k for k in toca if chaves & malha.itens[ids[k]][2]]       # têm caixa em comum
    achados = {k for k in toca} - set(juntos)
    if juntos:
        curta = _aparar(linha)
        achados |= {k for k, sim in zip(juntos, shapely.intersects(aparadas[juntos], curta)) if sim}
    return [ids[k] for k in sorted(achados)]


def _sobreposta(meios, linhas, dist: float = AFASTAMENTO) -> bool:
    """Os três pontos centrais ficam colados na mesma curva?"""
    if not len(linhas):
        return False
    resto = linhas[shapely.dwithin(meios[1], linhas, dist)]
    for ponto in (meios[0], meios[2]):
        if not len(resto):
            return False
        resto = resto[shapely.dwithin(ponto, resto, dist)]
    return bool(len(resto))


def quantos_cruza(malha: Malha, poli: list, pontas: list) -> int:
    ids, linhas, aparadas, _ = malha.tabela()
    return len(_cruzados(malha, LineString(poli), _chaves(pontas), ids, linhas, aparadas))


def piora(malha: Malha, novos: list, poli: list, pontas: list) -> bool:
    """Algum dos itens ``novos`` cruza ou encosta na curva já escolhida? Se não, a nota dela continua valendo."""
    ids = [i for i in novos if i in malha.itens]
    if not ids:
        return False
    linhas, aparadas = np.empty(len(ids), dtype=object), np.empty(len(ids), dtype=object)
    linhas[:] = [malha.itens[i][0] for i in ids]
    aparadas[:] = [malha.itens[i][1] for i in ids]
    q = np.asarray(poli)
    meios = shapely.points(q[[int((len(q) - 1) * t) for t in (0.35, 0.5, 0.65)]])
    return (bool(_cruzados(malha, LineString(q), _chaves(pontas), ids, linhas, aparadas))
            or _sobreposta(meios, linhas))


def area_construida(p, pav):
    """Cômodos e paredes do pavimento; None quando não há ambiente fechado que defina o contorno."""
    paredes = p.paredes_do(pav)
    salas = geo.ambientes(paredes, [m for m in p.ambientes if m.pav == pav])
    if not salas:
        return None
    pecas = [Polygon(s.contorno) for s in salas] + list(juncoes.poligonos(paredes).values())
    area = unary_union([x for x in pecas if not x.is_empty]).buffer(0.01, join_style=2)
    shapely.prepare(area)
    return area


def escolher_curva(a, b, obstaculos, area, penalidade: float, descidas: float = 0.0) -> Escolha:
    """A candidata de menor nota. ``obstaculos``: :class:`Malha` ou lista de (id, poligonal, pontas)."""
    malha = obstaculos if isinstance(obstaculos, Malha) else Malha(obstaculos)
    a, b = np.array([float(a[0]), float(a[1])]), np.array([float(b[0]), float(b[1])])
    v = b - a
    corda = float(np.hypot(*v))
    base = np.array([v, [-v[1], v[0]]])
    # todas as candidatas cabem na corda alargada pelo maior afastamento
    folga = corda * 0.6 + AFASTAMENTO
    ids, linhas, aparadas = malha.perto(min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]), folga)
    chaves = _chaves((a, b))
    melhor, colada = None, False
    for grupo in (_UNITARIAS, _EXTRAS):
        if grupo is _EXTRAS and not colada:
            break
        for unit, comp_unit, curva in grupo:              # já em ordem de comprimento e desempate
            nota = comp_unit * corda + descidas
            if melhor is not None and nota >= melhor.nota - 1e-6:
                break                                      # nem sem penalidade ganharia
            q = a + unit @ base
            if area is not None and not shapely.contains_xy(area, q[1:-1, 0], q[1:-1, 1]).all():
                nota += PENA_FORA
            linha = shapely.linestrings(q)
            cruzados = _cruzados(malha, linha, chaves, ids, linhas, aparadas)
            nota += penalidade * len(cruzados)
            meios = shapely.points(q[_MEIOS])
            perto = _sobreposta(meios, linhas)
            if perto:
                nota += PENA_SOBREPOSTA
                if _sobreposta(meios, linhas, IGUAL):
                    nota += 3 * PENA_SOBREPOSTA            # em cima de outra: pior que sair um pouco da área
            if melhor is None or nota < melhor.nota - 1e-6:
                melhor, colada = Escolha([list(x) for x in curva], float(nota), tuple(cruzados)), perto
    return melhor


def cruzamentos(p, pav) -> list:
    """Pares de eletrodutos pela laje que se cortam fora de uma caixa comum. Trechos marcados não contam."""
    from . import eletrodutos as ed
    onde = {e.id: (e.x, e.y) for e in p.elementos}
    dutos = [d for d in p.eletrodutos if d.pav == pav and d.via == "laje" and d.origem in onde and d.destino in onde
             and d.curva is not None and not (d.tipo == "circuito" and not d.circuito)]
    dutos.sort(key=lambda d: (len(d.id), d.id))
    if len(dutos) < 2:
        return []
    linhas = [LineString(ed.pontos_em_planta(p, d)) for d in dutos]
    i, j = shapely.STRtree(linhas).query(linhas, predicate="intersects")
    toques = [(u, v) for u, v in sorted(zip(i.tolist(), j.tolist())) if u < v]
    # «caixa em comum» é o mesmo lugar em planta: interruptor sobre tomada conta como um só ponto
    lugares = [_chaves((onde[d.origem], onde[d.destino])) for d in dutos]
    juntos = [(u, v) for u, v in toques if lugares[u] & lugares[v]]
    soltos: set = set()
    if juntos:
        aparadas = [_aparar(x) for x in linhas]
        cortam = shapely.intersects([aparadas[u] for u, _ in juntos], [aparadas[v] for _, v in juntos])
        soltos = {par for par, sim in zip(juntos, cortam) if not sim}
    return [(dutos[u].id, dutos[v].id) for u, v in toques if (u, v) not in soltos]
