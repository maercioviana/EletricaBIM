# SPDX-License-Identifier: GPL-3.0-or-later
"""Câmeras do isométrico e da perspectiva e o que fica escondido atrás das faces (sem Qt).

Nas duas projeções (veja ``Perspectiva``), ao longo de um segmento tanto a posição no desenho quanto a profundidade
variam de modo linear: para cada face que o cobre, o trecho escondido é um intervalo calculado direto, sem amostragem."""
from __future__ import annotations

import math

import shapely
from shapely.geometry import LineString, Point, Polygon

INCLINACAO = math.atan(1.0 / math.sqrt(2.0))        # 35,264°: a do isométrico
AMPLIACAO = math.sqrt(1.5)                          # desenho isométrico: medidas nos eixos em tamanho real
FOLGA = 0.001                                       # m: a face precisa estar mais que isto à frente
# m: trecho menor que isto é sobra de conta. Uma aresta que termina encostando na face que a esconde deixa um
# resto de até FOLGA dividida pela inclinação; no papel, 3 mm do modelo são 0,06 mm em 1:50
_MINIMO = 0.003


class Camera:
    ampliacao = AMPLIACAO

    def __init__(self, giro: float, inclinacao: float | None = None):
        """``giro``: de onde se olha, em graus anti-horários a partir do leste. ``inclinacao``: quanto se olha de
        cima, em graus; None é a do isométrico."""
        t = math.radians(giro)
        i = INCLINACAO if inclinacao is None else math.radians(inclinacao)
        s, c = math.sin(i), math.cos(i)
        self.direcao = (c * math.cos(t), c * math.sin(t), s)          # do desenho para quem olha
        self.direita = (-math.sin(t), math.cos(t), 0.0)
        self.cima = (-s * math.cos(t), -s * math.sin(t), c)

    def projetar(self, ponto) -> tuple:
        """(u, v, profundidade): u para a direita, v para cima; profundidade maior = mais perto de quem olha."""
        x, y, z = ponto
        return (self.ampliacao * (self.direita[0] * x + self.direita[1] * y),
                self.ampliacao * (self.cima[0] * x + self.cima[1] * y + self.cima[2] * z),
                self.direcao[0] * x + self.direcao[1] * y + self.direcao[2] * z)

    def de_frente(self, face) -> bool:
        return sum(n * d for n, d in zip(face.normal, self.direcao)) > 1e-6

    def plano(self, face) -> tuple:
        """(a, b, c) com que a profundidade da face, no ponto (u, v) do desenho, é a·u + b·v + c."""
        nd = _escalar(face.normal, self.direcao)
        return (-_escalar(face.normal, self.direita) / self.ampliacao / nd,
                -_escalar(face.normal, self.cima) / self.ampliacao / nd,
                _escalar(face.normal, face.aneis[0][0]) / nd)


class Perspectiva(Camera):
    """Projeção cônica. A profundidade guardada é s·D/(D − s), com D do olho ao centro e s do centro ao ponto, na
    direção do olho: com ela uma reta continua reta e um plano continua plano no desenho, e o cálculo do que fica
    escondido é o mesmo da projeção paralela. Perto do centro ela vale o mesmo que em metros."""
    ampliacao = 1.0

    def __init__(self, giro, inclinacao, abertura, centro, raio, topo):
        """``raio``: da esfera, em torno do ``centro``, que contém tudo. ``topo``: a cota mais alta; o olho fica
        sempre acima dela, porque as faces voltadas para baixo não são geradas."""
        super().__init__(giro, inclinacao)
        self.centro = centro
        self.distancia = max(raio / math.sin(math.radians(abertura) / 2), (topo - centro[2]) / self.direcao[2] + 0.1)
        self.olho = tuple(c + d * self.distancia for c, d in zip(centro, self.direcao))

    def projetar(self, ponto) -> tuple:
        q = [a - b for a, b in zip(ponto, self.centro)]
        longe = max(self.distancia - _escalar(q, self.direcao), 0.02 * self.distancia)
        k = self.distancia / longe
        return _escalar(q, self.direita) * k, _escalar(q, self.cima) * k, self.distancia * (k - 1.0)

    def _a_frente(self, face) -> float:
        return sum(n * (o - q) for n, o, q in zip(face.normal, self.olho, face.aneis[0][0]))

    def de_frente(self, face) -> bool:
        return self._a_frente(face) > 1e-6

    def plano(self, face) -> tuple:
        d, frente = self.distancia, self._a_frente(face)
        return (-d * _escalar(face.normal, self.direita) / frente, -d * _escalar(face.normal, self.cima) / frente,
                d * d * _escalar(face.normal, self.direcao) / frente - d)


def _escalar(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))


def _unir_intervalos(intervalos) -> list:
    saida = []
    for a, b in sorted(intervalos):
        if saida and a <= saida[-1][1] + 1e-7:
            saida[-1][1] = max(saida[-1][1], b)
        else:
            saida.append([a, b])
    return saida


def _linhas(geom):
    for parte in getattr(geom, "geoms", [geom]):
        if parte.geom_type == "LineString" and not parte.is_empty:
            yield parte
        elif parte.geom_type in ("MultiLineString", "GeometryCollection"):
            yield from _linhas(parte)


class Anteparo:
    """As faces voltadas para quem olha, projetadas: respondem o que elas escondem."""

    def __init__(self, camera: Camera, faces):
        self.camera = camera
        self._planos = []                 # (polígono 2D, a, b, c): profundidade = a·u + b·v + c
        self._de = {}                     # id da face -> índice
        for f in faces:
            if not camera.de_frente(f):
                continue
            poligono = self.projecao(f)
            if poligono.area < 1e-7:
                continue
            self._de[id(f)] = len(self._planos)
            self._planos.append((poligono, *camera.plano(f)))
        self._arvore = shapely.STRtree([x[0] for x in self._planos])

    def projecao(self, face) -> Polygon:
        aneis = [[self.camera.projetar(q)[:2] for q in anel] for anel in face.aneis]
        poligono = Polygon(aneis[0], aneis[1:])
        return poligono if poligono.is_valid else poligono.buffer(0)

    def _candidatas(self, geom):
        if not self._planos:
            return []
        return (self._planos[i] for i in sorted(self._arvore.query(geom)))

    def dividir(self, a, b) -> tuple:
        """(trechos visíveis, trechos escondidos) do segmento 3D, como segmentos no desenho."""
        ua, va, pa = self.camera.projetar(a)
        ub, vb, pb = self.camera.projetar(b)
        du, dv = ub - ua, vb - va
        comprimento = math.hypot(du, dv)
        if comprimento < _MINIMO:
            return [], []                                # visto de ponta
        linha = LineString([(ua, va), (ub, vb)])
        tapados = []
        for poligono, fa, fb, fc in self._candidatas(linha):
            # quanto a face está à frente do segmento, em cada ponta
            antes = fa * ua + fb * va + fc - pa
            depois = fa * ub + fb * vb + fc - pb
            if max(antes, depois) <= FOLGA:
                continue
            de, ate = 0.0, 1.0
            if antes <= FOLGA:
                de = (FOLGA - antes) / (depois - antes)
            elif depois <= FOLGA:
                ate = (FOLGA - antes) / (depois - antes)
            for parte in _linhas(linha.intersection(poligono)):
                ts = [((x - ua) * du + (y - va) * dv) / comprimento ** 2 for x, y in parte.coords]
                t0, t1 = max(min(ts), de), min(max(ts), ate)
                if t1 > t0:
                    tapados.append((t0, t1))
        unidos = [(t0, t1) for t0, t1 in _unir_intervalos(tapados) if (t1 - t0) * comprimento >= _MINIMO]

        def trecho(t0, t1):
            return ((ua + du * t0, va + dv * t0), (ua + du * t1, va + dv * t1))
        visiveis, fim = [], 0.0
        for t0, t1 in unidos:
            if (t0 - fim) * comprimento >= _MINIMO:
                visiveis.append(trecho(fim, t0))
            fim = t1
        if (1.0 - fim) * comprimento >= _MINIMO:
            visiveis.append(trecho(fim, 1.0))
        return visiveis, [trecho(t0, t1) for t0, t1 in unidos]

    def esconde(self, ponto) -> bool:
        u, v, profundidade = self.camera.projetar(ponto)
        onde = Point(u, v)
        return any(fa * u + fb * v + fc - profundidade > FOLGA and poligono.contains(onde)
                   for poligono, fa, fb, fc in self._candidatas(onde))

    def area_visivel(self, face):
        """A parte da projeção de uma face que nenhuma outra, mais próxima, cobre."""
        indice = self._de.get(id(face))
        if indice is None:
            return Polygon()
        resto, a, b, c = self._planos[indice]
        for poligono, fa, fb, fc in self._candidatas(resto):
            if poligono is self._planos[indice][0] or resto.is_empty:
                continue
            frente = _meio_plano(fa - a, fb - b, fc - c - FOLGA, resto.bounds)
            if not frente.is_empty:
                resto = resto.difference(poligono.intersection(frente))
        return resto


def _meio_plano(a, b, c, limites):
    """A região de ``limites`` (com folga) em que a·u + b·v + c > 0, como polígono."""
    x0, y0, x1, y1 = limites[0] - 1, limites[1] - 1, limites[2] + 1, limites[3] + 1
    cantos = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    saida = []
    for (px, py), (qx, qy) in zip(cantos, cantos[1:] + cantos[:1]):
        vp, vq = a * px + b * py + c, a * qx + b * qy + c
        if vp > 0:
            saida.append((px, py))
        if (vp > 0) != (vq > 0):
            t = vp / (vp - vq)
            saida.append((px + (qx - px) * t, py + (qy - py) * t))
    return Polygon(saida) if len(saida) >= 3 else Polygon()
