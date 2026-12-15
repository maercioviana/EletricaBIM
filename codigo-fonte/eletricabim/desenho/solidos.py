# SPDX-License-Identifier: GPL-3.0-or-later
"""As paredes de um pavimento como faces e arestas em três dimensões (sem Qt), com vãos e corte.

O volume é fatiado nas alturas em que algo muda (peitoril, topo de vão, altura de parede, corte). Em cada fatia a
planta é a das junções acabadas, menos os vãos abertos nela. Faces do mesmo plano são depois fundidas, para não
aparecer risco entre uma fatia e a outra. Faces voltadas para baixo não são geradas: quem olha está sempre acima."""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from ..modelo import juncoes
from . import planta

_COSTURA = 1e-4            # fecha frestas de arredondamento entre fatias
_MIOLO = 1e-5              # m²: menor que isto é sobra de conta


@dataclass
class Face:
    aneis: list            # o primeiro é o de fora; os outros são furos; pontos (x, y, z)
    normal: tuple
    tampa: bool = False    # topo criado pelo corte


def _poligonos(geom):
    for parte in getattr(geom, "geoms", [geom]):
        if parte.geom_type == "Polygon" and not parte.is_empty and parte.area > _MIOLO:
            yield parte
        elif parte.geom_type in ("MultiPolygon", "GeometryCollection"):
            yield from _poligonos(parte)


def _limpo(geom):
    return unary_union([orient(x.simplify(0.0003), 1.0) for x in _poligonos(geom)])


def _aneis(poligono):
    yield list(poligono.exterior.coords)[:-1]
    for furo in poligono.interiors:
        yield list(furo.coords)[:-1]


def _niveis(p, walls, aberturas, corte):
    alturas = {w.id: w.altura if corte is None else min(w.altura, corte) for w in walls}
    niveis = {0.0, *alturas.values()}
    for ab in aberturas:
        for z in (ab.peitoril, ab.peitoril + ab.altura):
            if 0 < z < alturas[ab.parede]:
                niveis.add(z)
    ordenados = sorted(niveis)
    saida = [ordenados[0]]
    for z in ordenados[1:]:
        if z - saida[-1] > 0.001:
            saida.append(z)
    return saida, alturas


def _fatias(p, walls, corte):
    """[(za, zb, planta da fatia)] de baixo para cima, e as alturas efetivas das paredes.

    As junções são refeitas com as paredes que chegam a cada fatia: com as de baixo na conta, a ponta de uma mureta
    continuava descontada da parede alta, abrindo um sulco nela até em cima."""
    ids = {w.id: w for w in walls}
    aberturas = [a for a in p.aberturas if a.parede in ids]
    niveis, alturas = _niveis(p, walls, aberturas, corte)
    fatias, prontas = [], {}
    for za, zb in zip(niveis, niveis[1:]):
        chegam = tuple(w.id for w in walls if alturas[w.id] >= zb - 0.001)
        if not chegam:
            continue
        if chegam not in prontas:
            prontas[chegam] = juncoes.poligonos([ids[i] for i in chegam])
        presentes = list(prontas[chegam].values())
        if not presentes:
            continue
        forma = juncoes.unir(presentes)
        vaos = [Polygon(planta.retangulo_abertura(ids[a.parede], a, 0.003)) for a in aberturas
                if a.peitoril <= za + 0.001 and a.peitoril + a.altura >= zb - 0.001]
        if vaos:
            forma = forma.difference(unary_union(vaos))
        fatias.append((za, zb, _limpo(forma)))
    return fatias, alturas


def _laterais(fatias, base):
    """Faces verticais, fundidas por plano."""
    planos: dict = {}
    for za, zb, forma in fatias:
        for poligono in _poligonos(forma):
            for anel in _aneis(orient(poligono, 1.0)):
                for (x0, y0), (x1, y1) in zip(anel, anel[1:] + anel[:1]):
                    c = math.hypot(x1 - x0, y1 - y0)
                    if c < 0.002:
                        continue
                    nx, ny = (y1 - y0) / c, -(x1 - x0) / c          # por fora, com o anel de fora anti-horário
                    d = nx * x0 + ny * y0
                    angulo = math.atan2(ny, nx)
                    chave = (round(angulo, 3), round(d, 3))
                    plano = planos.setdefault(chave, (nx, ny, d, []))
                    nx, ny, d = plano[:3]
                    s = sorted((-ny * x0 + nx * y0, -ny * x1 + nx * y1))
                    plano[3].append(box(s[0], za, s[1], zb))
    faces = []
    for nx, ny, d, retangulos in planos.values():
        unido = unary_union(retangulos).buffer(_COSTURA, join_style="mitre").buffer(-_COSTURA, join_style="mitre")
        for poligono in _poligonos(unido):
            aneis = [[(nx * d - ny * s, ny * d + nx * s, base + z) for s, z in anel]
                     for anel in _aneis(poligono.simplify(0.0005))]
            faces.append(Face(aneis, (nx, ny, 0.0)))
    return faces


def _cortadas(walls, alturas, corte):
    """A planta, na altura do corte, das paredes que continuam acima dele; None se nenhuma."""
    if corte is None:
        return None
    no_corte = [w for w in walls if alturas[w.id] >= corte - 0.001]
    juntas = juncoes.poligonos(no_corte) if no_corte else {}
    partes = [juntas[w.id] for w in no_corte if w.id in juntas and w.altura > corte + 0.001]
    return juncoes.unir(partes) if partes else None


def _topos(fatias, walls, alturas, corte, base):
    cortadas = _cortadas(walls, alturas, corte)
    faces = []
    for k, (_, zb, forma) in enumerate(fatias):
        acima = fatias[k + 1][2] if k + 1 < len(fatias) and abs(fatias[k + 1][0] - zb) < 0.001 else None
        topo = forma if acima is None else forma.difference(acima.buffer(_COSTURA, join_style="mitre"))
        partes = [(topo, False)]
        if cortadas is not None and corte is not None and abs(zb - corte) < 0.001:
            partes = [(topo.intersection(cortadas), True), (topo.difference(cortadas), False)]
        for geom, tampa in partes:
            for poligono in _poligonos(geom):
                if poligono.buffer(-0.002).is_empty:
                    continue
                poligono = orient(poligono.simplify(0.0005), 1.0)
                aneis = [[(x, y, base + zb) for x, y in anel] for anel in _aneis(poligono)]
                faces.append(Face(aneis, (0.0, 0.0, 1.0), tampa))
    return faces


def arestas_de(faces) -> list:
    """Os lados das faces, cada um uma vez."""
    vistas_: dict = {}
    for f in faces:
        for anel in f.aneis:
            for a, b in zip(anel, anel[1:] + anel[:1]):
                if math.dist(a, b) < 0.002:
                    continue
                chave = tuple(sorted((tuple(round(c, 2) for c in a), tuple(round(c, 2) for c in b))))
                vistas_.setdefault(chave, (a, b))
    return list(vistas_.values())


def paredes(p, pav, corte: float | None) -> tuple:
    """(faces, arestas) das paredes do pavimento, em coordenadas do projeto. ``corte``: altura em que se corta,
    acima do piso do pavimento; None não corta."""
    walls = p.paredes_do(pav)
    nivel = p.pavimento(pav)
    if not walls or nivel is None:
        return [], []
    fatias, alturas = _fatias(p, walls, corte)
    faces = _laterais(fatias, nivel.cota) + _topos(fatias, walls, alturas, corte, nivel.cota)
    return faces, arestas_de(faces)
