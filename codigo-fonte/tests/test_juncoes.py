# SPDX-License-Identifier: GPL-3.0-or-later
"""Acabamento das junções de paredes. A referência é o contorno com meia-esquadria calculado pelo Shapely
(para espessuras iguais) ou pontos calculados à mão."""
import math
import random

import pytest
from shapely.geometry import LinearRing, LineString, Point, Polygon, box
from shapely.ops import unary_union

from eletricabim.desenho import planta
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op

E, H = 0.15, 0.075
TOL = 2e-3                      # m² de diferença admitida entre o desenhado e a referência


def paredes(projeto, trechos, espessuras=None):
    pav = projeto.pavimentos[0].id
    for k, (a, b) in enumerate(trechos):
        op.nova_parede(projeto, pav, a, b, (espessuras or {}).get(k, E))
    return projeto.paredes


def desenhado(projeto, catalogo):
    """O que a planta realmente pinta."""
    tr = [t for t in planta.cena(projeto, catalogo, projeto.pavimentos[0].id)
          if t.preencher == "parede" and not t.extra.get("so_selecao")]
    return unary_union([Polygon(t.pontos, t.extra.get("furos", [])) for t in tr]), tr


def mitra(linha, h=H):
    return linha.buffer(h, join_style="mitre", cap_style="flat", mitre_limit=50)


def vertices(tracos):
    return sum(len(t.pontos) + sum(len(f) for f in t.extra.get("furos", [])) for t in tracos)


def igual(forma, referencia):
    assert forma.symmetric_difference(referencia).area < TOL


def polar(p, d, graus):
    return p[0] + d * math.cos(math.radians(graus)), p[1] + d * math.sin(math.radians(graus))


@pytest.mark.parametrize("angulo", [20, 30, 45, 60, 75, 90, 105, 120, 135, 150, 165, 175])
@pytest.mark.parametrize("giro", [0, 17, 198])
def test_canto_em_qualquer_angulo_sem_fresta_nem_sobra(projeto, catalogo, angulo, giro):
    p = (1.0, 2.0)
    a, b = polar(p, 3.0, giro), polar(p, 3.0, giro + angulo)
    paredes(projeto, [(a, p), (p, b)])
    forma, tracos = desenhado(projeto, catalogo)
    igual(forma, mitra(LineString([a, p, b])))
    assert len(tracos) == 1 and vertices(tracos) == 6          # sem dentes nem vértices sobrando


@pytest.mark.parametrize("ordem", [("ab", "ab"), ("ba", "ab"), ("ab", "ba"), ("ba", "ba")])
def test_o_sentido_do_desenho_nao_muda_o_acabamento(projeto, catalogo, ordem):
    p, a, b = (0, 0), (-3, 0), (2, 1.5)
    t1 = (a, p) if ordem[0] == "ab" else (p, a)
    t2 = (p, b) if ordem[1] == "ab" else (b, p)
    paredes(projeto, [t1, t2])
    igual(desenhado(projeto, catalogo)[0], mitra(LineString([a, p, b])))


@pytest.mark.parametrize("semente", range(8))
def test_sequencia_fechada_em_angulos_quaisquer(projeto, catalogo, semente):
    r = random.Random(semente)
    n = r.randint(3, 7)
    pts = [polar((0, 0), r.uniform(3.0, 6.0), (k + r.uniform(-0.25, 0.25)) * 360 / n) for k in range(n)]
    paredes(projeto, [(pts[k], pts[(k + 1) % n]) for k in range(n)])
    forma, tracos = desenhado(projeto, catalogo)
    igual(forma, LinearRing(pts).buffer(H, join_style="mitre", mitre_limit=50))
    assert len(tracos) == 1 and vertices(tracos) == 2 * n
    (sala,) = geo.ambientes(projeto.paredes, [])
    assert sala.area == pytest.approx(Polygon(pts).buffer(-H, join_style="mitre", mitre_limit=50).area, abs=1e-3)


def test_angulo_muito_agudo_e_chanfrado_sem_bico_longo(projeto, catalogo):
    p, a, b = (0.0, 0.0), (3.0, 0.0), polar((0, 0), 3.0, 8)
    paredes(projeto, [(a, p), (p, b)])
    forma, tracos = desenhado(projeto, catalogo)
    assert forma.geom_type == "Polygon" and not list(forma.interiors)
    assert forma.bounds[0] > -0.30                              # a ponta viva teria mais de 1 m
    assert forma.covers(Point(0.0, 0.0).buffer(0.01))
    assert LineString([a, p, b]).buffer(0.01, cap_style="flat").difference(forma).area < 1e-9


def test_espessuras_diferentes_no_canto(projeto, catalogo):
    paredes(projeto, [((-3, 0), (0, 0)), ((0, 0), (0, 3))], {0: 0.20, 1: 0.10})
    forma, tracos = desenhado(projeto, catalogo)
    esperado = Polygon([(-3, -0.1), (0.05, -0.1), (0.05, 3), (-0.05, 3), (-0.05, 0.1), (-3, 0.1)])
    igual(forma, esperado)
    assert vertices(tracos) == 6


def test_espessuras_diferentes_em_angulo(projeto, catalogo):
    b = polar((0, 0), 3.0, 60)
    paredes(projeto, [((-3, 0), (0, 0)), ((0, 0), b)], {0: 0.25, 1: 0.10})
    forma, tracos = desenhado(projeto, catalogo)
    assert forma.geom_type == "Polygon" and vertices(tracos) == 6
    # faces de fora e de dentro se encontram em pontos exatos: y = -0,125 e y = +0,125 cruzam as faces de B
    ux, uy = math.cos(math.radians(60)), math.sin(math.radians(60))
    nx, ny = -uy, ux
    for lado_a, lado_b in ((-0.125, -0.05), (0.125, 0.05)):
        s = (lado_a - ny * lado_b) / uy
        canto = Point(nx * lado_b + ux * s, lado_a)
        assert forma.exterior.distance(canto) < 1e-3
        assert min(Point(q).distance(canto) for q in forma.exterior.coords) < 2e-3


def test_paredes_alinhadas_com_espessuras_diferentes_formam_degrau(projeto, catalogo):
    paredes(projeto, [((0, 0), (2, 0)), ((2, 0), (4, 0))], {0: 0.20, 1: 0.10})
    igual(desenhado(projeto, catalogo)[0], unary_union([box(0, -0.1, 2, 0.1), box(2, -0.05, 4, 0.05)]))


@pytest.mark.parametrize("angulo", [30, 45, 60, 90, 120, 150])
@pytest.mark.parametrize("onde", [0.0, 0.075, -0.0], ids=["no_eixo", "na_face", "no_eixo_2"])
def test_encontro_em_t_em_angulo(projeto, catalogo, angulo, onde):
    """A parede que chega termina rente à face da outra, tanto se clicada no eixo quanto na face."""
    ux, uy = math.cos(math.radians(angulo)), math.sin(math.radians(angulo))
    pe = (2.0 + onde * ux / uy, onde)                           # ponto da reta do ramo na altura y = onde
    fim = (2.0 + 2.5 * ux / uy, 2.5)
    paredes(projeto, [((0, 0), (4, 0)), (pe, fim)])
    forma, tracos = desenhado(projeto, catalogo)
    reta = LineString([(2.0 - ux / uy, -1.0), fim])             # o ramo prolongado, cortado na face y = +0,075
    corte = box(-20, H, 20, 2.5 + 1)
    referencia = unary_union([box(0, -H, 4, H), mitra(reta).intersection(corte)])
    # a ponta livre do ramo é perpendicular a ele
    igual(forma, referencia)
    assert len(tracos) == 1 and forma.geom_type == "Polygon"
    assert forma.bounds[1] == pytest.approx(-H, abs=1e-3)       # nada atravessa a parede


def test_duas_paredes_chegando_no_mesmo_ponto_do_meio_de_outra(projeto, catalogo):
    p = (2.0, 0.0)
    a, b = polar(p, 2.0, 50), polar(p, 2.0, 120)
    paredes(projeto, [((0, 0), (4, 0)), (p, a), (p, b)])
    forma, _ = desenhado(projeto, catalogo)
    assert forma.geom_type == "Polygon" and all(Polygon(f).area > 0.05 for f in forma.interiors)
    assert forma.bounds[1] == pytest.approx(-H, abs=1e-3)
    for fim in (a, b):                       # até 1 cm antes da ponta livre
        quase = LineString([p, fim]).interpolate(1.99)
        assert forma.covers(LineString([p, quase]).buffer(0.03, cap_style="flat"))


def test_t_obliquo_divide_a_sala_sem_sobra_na_area(projeto):
    paredes(projeto, [((0, 0), (6, 0)), ((6, 0), (6, 4)), ((6, 4), (0, 4)), ((0, 4), (0, 0)),
                      ((2, 0), (4, 4))])
    salas = geo.ambientes(projeto.paredes, [])
    faixa = LineString([(1.0, -2.0), (5.0, 6.0)]).buffer(H, cap_style="flat")
    livre = box(H, H, 6 - H, 4 - H).difference(faixa)
    assert sorted(s.area for s in salas) == pytest.approx(sorted(g.area for g in livre.geoms), abs=2e-3)


def test_porta_em_parede_inclinada_continua_aberta(projeto, catalogo):
    paredes(projeto, [((0, 0), (3, 2)), ((3, 2), (6, 0))])
    w = projeto.paredes[0]
    op.nova_abertura(projeto, w.id, "porta", geo.comprimento(w) / 2, 0.9, 2.1, 0.0)
    forma, _ = desenhado(projeto, catalogo)
    assert not forma.covers(Point(1.5, 1.0))


def test_selecao_por_parede_usa_o_mesmo_acabamento(projeto, catalogo):
    paredes(projeto, [((0, 0), (3, 0)), ((3, 0), (4, 2))])
    tr = [t for t in planta.cena(projeto, catalogo, projeto.pavimentos[0].id) if t.extra.get("so_selecao")]
    assert {t.item for t in tr} == {w.id for w in projeto.paredes}
    a, b = (unary_union([Polygon(t.pontos) for t in tr if t.item == w.id]) for w in projeto.paredes)
    assert a.intersection(b).area < 1e-5
    igual(unary_union([a, b]), mitra(LineString([(0, 0), (3, 0), (4, 2)])))


# casos que quebram geometria: nada de exceção, buraco falso ou pedaço solto ---------------------------------
@pytest.mark.parametrize("angulo", [1, 3, 8, 15, 18])
def test_angulos_agudissimos_continuam_uma_peca_inteira(projeto, catalogo, angulo):
    p, a, b = (0.0, 0.0), (3.0, 0.0), polar((0, 0), 3.0, angulo)
    paredes(projeto, [(a, p), (p, b)])
    forma, _ = desenhado(projeto, catalogo)
    assert forma.geom_type == "Polygon" and forma.is_valid and forma.bounds[0] > -0.30
    assert all(Polygon(f).area < 0.2 or angulo > 1 for f in forma.interiors) and not list(forma.interiors)
    faixa = unary_union([LineString([p, q]).buffer(H - 0.01, cap_style="flat") for q in
                         (LineString([p, a]).interpolate(2.9), LineString([p, b]).interpolate(2.9))])
    assert faixa.difference(forma).area < TOL


@pytest.mark.parametrize("semente", range(60))
def test_emaranhados_aleatorios_nao_quebram_e_cobrem_as_paredes(projeto, catalogo, semente):
    """Paredes encadeadas ao acaso, com espessuras diferentes e algumas muito curtas."""
    r = random.Random(1000 + semente)
    atual, trechos = (0.0, 0.0), []
    for _ in range(r.randint(2, 7)):
        prox = polar(atual, r.choice([0.08, 0.2, 0.6, 1.5, 3.0]), r.uniform(0, 360))
        trechos.append((atual, prox))
        atual = prox
    esp = {k: r.choice([0.10, 0.15, 0.25]) for k in range(len(trechos))}
    paredes(projeto, trechos, esp)
    forma, _ = desenhado(projeto, catalogo)
    assert forma.is_valid and not forma.is_empty
    for k, (a, b) in enumerate(trechos):
        if math.dist(a, b) < 0.6:
            continue
        miolo = LineString([LineString([a, b]).interpolate(0.3), LineString([a, b]).interpolate(math.dist(a, b) - 0.3)])
        if miolo.length > 0.01:
            assert miolo.difference(forma.buffer(0.001)).length < 0.01, k
    envelope = unary_union([LineString([a, b]).buffer(0.8) for a, b in trechos])
    assert forma.difference(envelope).area < TOL                 # nenhum bico disparado para longe


@pytest.mark.parametrize("graus", [0.0, 30.0])
def test_nenhum_ambiente_some_conforme_a_posicao_da_parede_interna(graus):
    """A união das paredes descartava uma parede inteira em algumas coordenadas (ex.: x = 2,65)."""
    import math

    from eletricabim.modelo import geometria as geo
    from eletricabim.modelo.projeto import Parede
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))

    def parede(i, a, b):
        return Parede(f"w{i}", "p", a[0] * c - a[1] * s, a[0] * s + a[1] * c, b[0] * c - b[1] * s,
                      b[0] * s + b[1] * c, 0.15)
    falhas = []
    for mm in range(1000, 5000, 25):
        x = mm / 1000
        trechos = (((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)), ((9.45, 3.15), (0, 3.15)), ((0, 3.15), (0, 0)),
                   ((x, 0), (x, 3.15)), ((6.3, 0), (6.3, 3.15)))
        salas = geo.ambientes([parede(i, a, b) for i, (a, b) in enumerate(trechos)], [])
        esperado = sorted([(x - 0.15) * 3.0, (6.3 - x - 0.15) * 3.0, 9.0])
        if sorted(round(q.area, 2) for q in salas) != pytest.approx(esperado, abs=0.02):
            falhas.append(x)
    assert falhas == []
