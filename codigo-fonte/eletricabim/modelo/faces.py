# SPDX-License-Identifier: GPL-3.0-or-later
"""As faces das paredes vistas de frente: cada trecho reto do contorno de um ambiente ou, fora deles, do contorno
das paredes (sem Qt).

Uma face é escolhida pela parede, pelo lado dela e, quando a mesma face passa diante de mais de um ambiente, pela
posição ``t`` ao longo da parede."""
from __future__ import annotations

import math
from dataclasses import dataclass

from shapely.geometry import Point, Polygon
from shapely.geometry.polygon import orient

from . import geometria as geo
from . import juncoes

MENOR_FACE = 0.20          # m: degraus menores que isto não viram elevação
_SOBRA = 0.05              # m: encontro mínimo para a parede contar como parte de um trecho


@dataclass(frozen=True)
class Face:
    origem: tuple          # canto esquerdo de quem olha, no piso (planta)
    direita: tuple         # para onde cresce a distância ao longo da face
    normal: tuple          # da parede para dentro do ambiente
    largura: float
    paredes: frozenset
    ambiente: str = ""     # nome do ambiente; vazio se não tiver nome ou não houver ambiente
    letra: str = ""        # ordem da face no ambiente (horário, a partir do norte); vazia sem ambiente


def _normal_da_parede(w, lado):
    ux, uy, _ = geo.eixo(w)
    return -uy * lado, ux * lado


def _retas(contorno, de_fora: bool = False) -> list:
    """O contorno com o lado visto sempre à esquerda (anti-horário num ambiente; horário no contorno de fora das
    paredes), com os pontos em linha reta unidos."""
    anel = list(orient(Polygon(contorno).simplify(0.002), 1.0).exterior.coords)[:-1]
    if de_fora:
        anel.reverse()
    mudou = True
    while mudou and len(anel) > 3:
        mudou = False
        for i, b in enumerate(anel):
            a, c = anel[i - 1], anel[(i + 1) % len(anel)]
            segue = (b[0] - a[0]) * (c[0] - b[0]) + (b[1] - a[1]) * (c[1] - b[1]) > 0
            if segue and geo.distancia_segmento(b, a, c) <= geo.FOLGA_ALINHADO:
                del anel[i]
                mudou = True
                break
    return anel


def _trechos(paredes, aneis, nome: str = "") -> list:
    """[(Face, {(parede, lado): (t0, t1)}, {(parede, lado): comprimento encostado})] dos contornos dados, cada um no
    sentido horário a partir do trecho mais ao norte; sem letras."""
    saida = []
    for contorno, de_fora in aneis:
        anel = _retas(contorno, de_fora)
        deste = []
        for a, b in zip(anel, anel[1:] + anel[:1]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            largura = (dx * dx + dy * dy) ** 0.5
            if largura < MENOR_FACE:
                continue
            dx, dy = dx / largura, dy / largura
            normal, direita = (-dy, dx), (-dx, -dy)
            faixas, encosto = {}, {}
            for w in paredes:
                ux, uy, comp = geo.eixo(w)
                for lado in (1, -1):
                    n = _normal_da_parede(w, lado)
                    if n[0] * normal[0] + n[1] * normal[1] < 0.999:
                        continue
                    pontas = [(x + n[0] * w.espessura / 2, y + n[1] * w.espessura / 2)
                              for x, y in ((w.x1, w.y1), (w.x2, w.y2))]
                    if any(abs((x - b[0]) * normal[0] + (y - b[1]) * normal[1]) > geo.FOLGA_ALINHADO
                           for x, y in pontas):
                        continue
                    us = sorted((x - b[0]) * direita[0] + (y - b[1]) * direita[1] for x, y in pontas)
                    u0, u1 = max(us[0], 0.0), min(us[1], largura)
                    if u1 - u0 <= _SOBRA:
                        continue
                    ts = sorted((b[0] + direita[0] * u - w.x1) * ux + (b[1] + direita[1] * u - w.y1) * uy
                                for u in (u0, u1))
                    faixas[(w.id, lado)] = (ts[0], ts[1])
                    encosto[(w.id, lado)] = u1 - u0
            if faixas:
                face_ = Face((b[0], b[1]), direita, normal, largura, frozenset(w for w, _ in faixas), nome)
                deste.append((face_, faixas, encosto))
        deste.reverse()                                                 # horário
        if deste:
            def altura(k):
                f = deste[k][0]
                meio_x = f.origem[0] + f.direita[0] * f.largura / 2
                return round(f.origem[1] + f.direita[1] * f.largura / 2, 3), -meio_x
            primeiro = max(range(len(deste)), key=altura)
            saida += deste[primeiro:] + deste[:primeiro]
    return saida


def _com_letras(trechos) -> list:
    return [(Face(f.origem, f.direita, f.normal, f.largura, f.paredes, f.ambiente,
                  chr(65 + i) if i < 26 else str(i + 1)), faixas, encosto)
            for i, (f, faixas, encosto) in enumerate(trechos)]


_GUARDADOS: dict = {}           # assinatura das paredes e nomes -> (ambientes com as faces, faces de fora)
_MAXIMO_GUARDADO = 8


def _do_pavimento(p, pav) -> tuple:
    """([(polígono do ambiente, faces com letra, ilhas incluídas)], faces do contorno de fora). Guardado enquanto
    paredes e nomes de ambiente não mudarem: uma prancha com várias elevações pede isto muitas vezes."""
    paredes = [w for w in p.paredes if w.pav == pav]
    marcas = [m for m in p.ambientes if m.pav == pav]
    chave = (tuple((w.id, w.x1, w.y1, w.x2, w.y2, w.espessura) for w in paredes),
             tuple((m.id, m.x, m.y, m.nome) for m in marcas))
    if chave not in _GUARDADOS:
        salas = geo.ambientes(paredes, marcas)
        uniao = juncoes.unir(juncoes.poligonos(paredes).values()) if paredes else None
        partes = [x for x in getattr(uniao, "geoms", [uniao]) if x is not None and not x.is_empty]
        poligonos = [Polygon(s.contorno) for s in salas]
        ilhas: dict = {}
        de_fora = []
        for parte in partes:
            ponto = parte.representative_point()
            dono = next((k for k, s in enumerate(poligonos) if s.contains(ponto)), None)
            anel = (list(parte.exterior.coords)[:-1], True)
            if dono is None:
                de_fora.append(anel)
            else:
                ilhas.setdefault(dono, []).append(anel)          # parede solta ou pilar de alvenaria no cômodo
        ambientes_ = [(poligonos[k], _com_letras(_trechos(paredes, [(s.contorno, False), *ilhas.get(k, [])],
                                                          s.nome)))
                      for k, s in enumerate(salas)]
        _GUARDADOS[chave] = (ambientes_, _trechos(paredes, de_fora))
        while len(_GUARDADOS) > _MAXIMO_GUARDADO:
            del _GUARDADOS[next(iter(_GUARDADOS))]
    return _GUARDADOS[chave]


def _face_propria(w, lado) -> Face:
    normal = _normal_da_parede(w, lado)
    direita = (-normal[1], normal[0])
    pontas = [(x + normal[0] * w.espessura / 2, y + normal[1] * w.espessura / 2)
              for x, y in ((w.x1, w.y1), (w.x2, w.y2))]
    origem = min(pontas, key=lambda q: q[0] * direita[0] + q[1] * direita[1])
    return Face(origem, direita, normal, geo.comprimento(w), frozenset((w.id,)))


def face(p, parede_id, lado, t=None):
    """A face reta e contínua que contém aquele lado da parede; None se a parede não existir."""
    w = p.parede(parede_id)
    if w is None or lado not in (1, -1) or geo.comprimento(w) < 1e-9:
        return None
    ambientes_, de_fora = _do_pavimento(p, w.pav)
    chave = (w.id, lado)
    em_ambiente = [(f, faixas[chave]) for _, trechos in ambientes_ for f, faixas, _ in trechos if chave in faixas]
    fora = [(f, faixas[chave]) for f, faixas, _ in de_fora if chave in faixas]
    achadas = em_ambiente + fora
    if not achadas:
        return _face_propria(w, lado)
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
        t = None                                             # sem posição, ou estragada no arquivo
    if t is None:
        return max(em_ambiente or fora, key=lambda x: x[0].largura)[0]
    t = min(max(t, 0.0), geo.comprimento(w))
    return min(achadas, key=lambda x: (max(x[1][0] - t, t - x[1][1], 0.0), -x[0].largura))[0]


def faces_do_ambiente(p, pav, ponto) -> list:
    """[(parede_id, lado, t)]: uma por trecho reto do ambiente que contém o ponto (as paredes soltas dentro dele
    inclusive), no sentido horário a partir do norte; ``t`` é o meio da parede que mais encosta no trecho."""
    dentro = [(s, trechos) for s, trechos in _do_pavimento(p, pav)[0] if s.contains(Point(ponto))]
    if not dentro:
        return []
    saida = []
    for _, faixas, encosto in min(dentro, key=lambda x: x[0].area)[1]:
        chave = max(encosto, key=encosto.get)
        saida.append((*chave, round(sum(faixas[chave]) / 2, 3)))
    return saida
