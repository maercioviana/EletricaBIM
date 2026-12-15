# SPDX-License-Identifier: GPL-3.0-or-later
"""Parede paralela e espelhar."""
import math

import pytest

from eletricabim.desenho import planta
from eletricabim.modelo import curvas
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


def girado(q, graus):
    c, s = math.cos(math.radians(graus)), math.sin(math.radians(graus))
    return q[0] * c - q[1] * s, q[0] * s + q[1] * c


def refletido(a, b):
    def f(q):
        ux, uy = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ux, uy)
        ux, uy = ux / n, uy / n
        t = (q[0] - a[0]) * ux + (q[1] - a[1]) * uy
        px, py = a[0] + ux * t, a[1] + uy * t
        return 2 * px - q[0], 2 * py - q[1]
    return f


def conjunto(pontos):
    return sorted((round(x, 3) + 0.0, round(y, 3) + 0.0) for x, y in pontos)


def porta_desenhada(p, ab):
    return [q for linha in planta._esquadria(p.parede(ab.parede), ab) for q in linha]


# -- paralela ------------------------------------------------------------------

@pytest.mark.parametrize("graus", [0.0, 30.0, 180.0, 270.0])
@pytest.mark.parametrize("lado", [1, -1])
def test_paralela_com_vao_livre_em_qualquer_sentido(obra, graus, lado):
    w = nova(obra, (0, 0), girado((4, 0), graus), espessura=0.25, altura=3.0, tipo="tp25")
    op.nova_abertura(obra.p, w.id, "porta", 2.0, 0.9, 2.1, 0.0)
    obra.lancar("tomada", *girado((1.0, 0.3), graus))
    nid = paredes.paralela(obra.p, w.id, 3.0, lado)
    n = obra.p.parede(nid)
    assert (n.espessura, n.altura, n.tipo) == (0.25, 3.0, "tp25")
    assert (n.x1, n.y1) == pytest.approx(girado((0, 3.25 * lado), graus), abs=1e-9)
    assert (n.x2, n.y2) == pytest.approx(girado((4, 3.25 * lado), graus), abs=1e-9)
    assert len(obra.p.aberturas) == 1 and len(obra.p.elementos) == 1
    assert paredes.vaos_livres(obra.p, w.id)[lado] == (pytest.approx(3.0), nid)


def test_paralela_entre_eixos_e_duas_paralelas_dao_tres_de_nove(obra):
    lados = [nova(obra, a, b) for a, b in (((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)),
                                           ((9.45, 3.15), (0, 3.15)), ((0, 3.15), (0, 0)))]
    um = paredes.paralela(obra.p, lados[3].id, 3.0, 1)              # esquerda desenhada para baixo: leste
    paredes.paralela(obra.p, um, 3.0, 1)
    salas = geo.ambientes(obra.p.paredes, [])
    assert sorted(round(s.area, 2) for s in salas) == [9.0, 9.0, 9.0]
    outra = obra.p.parede(paredes.paralela(obra.p, lados[0].id, 5.0, -1, "eixo"))
    assert outra.y1 == pytest.approx(-5.0)


@pytest.mark.parametrize("distancia, lado, medida", [(0.0, 1, "livre"), (-1.0, 1, "livre"), (float("nan"), 1, "livre"),
                                                     (1e6, 1, "livre"), (1.0, 0, "livre"), (1.0, 1, "face"),
                                                     (0.001, 1, "eixo")])
def test_paralela_impossivel_e_recusada(obra, distancia, lado, medida):
    w = nova(obra, (0, 0), (4, 0))
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao):
        doc.executar("x", lambda p: paredes.paralela(p, w.id, distancia, lado, medida))
    assert obra.p.para_dict() == antes


# -- espelhar --------------------------------------------------------------------

EIXOS = [((6, -5), (6, 5)), ((-5, 6), (5, 6)), ((6, 0), (11, 5))]


@pytest.mark.parametrize("a, b", EIXOS)
@pytest.mark.parametrize("lado, dobradica", [(1, "inicio"), (-1, "fim")])
@pytest.mark.parametrize("manter", [True, False])
def test_porta_espelhada_e_o_reflexo_exato(obra, catalogo, a, b, lado, dobradica, manter):
    w = nova(obra, (0, 0), (4, 1))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0, lado=lado, dobradica=dobradica)
    esperado = conjunto(refletido(a, b)(q) for q in porta_desenhada(obra.p, porta))
    novos = paredes.espelhar(obra.p, catalogo, [w.id], a, b, manter)
    assert len(novos) == 1 and len(obra.p.paredes) == (2 if manter else 1)
    (ab,) = [o for o in obra.p.aberturas if o.parede == novos[0]]
    assert conjunto(porta_desenhada(obra.p, ab)) == esperado


@pytest.mark.parametrize("a, b", EIXOS)
@pytest.mark.parametrize("manter", [True, False])
def test_pontos_ficam_na_face_correspondente(obra, catalogo, a, b, manter):
    w = nova(obra, (0, 0), (4, 0))
    preso = obra.lancar("tomada", 1.0, 0.3, "C1")
    solto = obra.lancar("luz_teto", 2.0, 1.5, "C1")
    marca = op.novo_ambiente(obra.p, obra.pav, 2.0, 2.0, "Sala", "seco")
    f = refletido(a, b)
    quer = [conjunto([f((preso.x, preso.y))]), conjunto([f((solto.x, solto.y))]), conjunto([f((marca.x, marca.y))])]
    normal = f((preso.x, preso.y + 1.0))
    novos = paredes.espelhar(obra.p, catalogo, [w.id, preso.id, solto.id, marca.id], a, b, manter)
    parede, e, luz, m = (obra.p.item(i) for i in novos)
    assert [conjunto([(i.x, i.y)]) for i in (e, luz, m)] == quer and e.parede == parede.id
    angulo = math.radians(e.angulo)                               # o +y do símbolo sai da face refletida
    fora = (e.x - math.sin(angulo), e.y + math.cos(angulo))
    assert math.dist(fora, normal) < 1e-6
    assert e.params["circuito"] == ("" if manter else "C1")


def test_manter_nao_copia_eletrodutos_nem_comandos_e_nomeia_eixo(obra, catalogo):
    w = nova(obra, (0, 0), (4, 0))
    t1, t2 = obra.lancar("tomada", 1.0, 0.3, "C1"), obra.lancar("tomada", 3.0, 0.3, "C1")
    obra.liga(t1, t2, "C1")
    eixo = op.novo_eixo(obra.p, (0, 0), (0, 3))
    paredes.espelhar(obra.p, catalogo, [w.id, t1.id, t2.id, eixo.id], (6, 0), (6, 1))
    assert len(obra.p.eletrodutos) == 1 and len(obra.p.elementos) == 4
    assert [x.nome for x in obra.p.eixos] == ["A", "B"] and obra.p.eixos[1].x1 == pytest.approx(12.0)


def test_mover_espelhado_reflete_a_curva_do_eletroduto(obra, catalogo):
    w = nova(obra, (0, 0), (4, 0))
    luz1, luz2 = obra.lancar("luz_teto", 1.0, 2.0, "C1"), obra.lancar("luz_teto", 3.0, 2.5, "C1")
    d = obra.liga(luz1, luz2, "C1", curva=[[0.3, 0.25], [0.7, 0.1]])
    f = refletido((6, 0), (6, 1))
    antes = [f(q) for q in curvas.amostrar(*ed.curva_em_planta(obra.p, d), n=12)]
    medida = ed.comprimento(obra.p, d)
    paredes.espelhar(obra.p, catalogo, [w.id, luz1.id, luz2.id], (6, 0), (6, 1), manter=False)
    d = obra.p.eletroduto(d.id)
    assert conjunto(curvas.amostrar(*ed.curva_em_planta(obra.p, d), n=12)) == conjunto(antes)
    assert ed.comprimento(obra.p, d) == pytest.approx(medida)


@pytest.mark.parametrize("manter", [True, False])
def test_espelhar_respeita_camada_travada_e_pede_eixo_valido(obra, catalogo, manter):
    w = nova(obra, (0, 0), (4, 0))
    op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0)
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match="eixo"):
        doc.executar("x", lambda p: paredes.espelhar(p, catalogo, [w.id], (1, 1), (1, 1), manter))
    obra.p.camada("Esquadrias").travada = True
    antes = obra.p.para_dict()
    if not manter:
        with pytest.raises(op.ErroOperacao, match="travada"):
            doc.executar("x", lambda p: paredes.espelhar(p, catalogo, [w.id], (6, 0), (6, 1), manter))
    else:
        with pytest.raises(op.ErroOperacao, match="travada"):
            doc.executar("x", lambda p: paredes.espelhar(p, catalogo, [w.id], (6, 0), (6, 1), manter))
    assert obra.p.para_dict() == antes
    with pytest.raises(op.ErroOperacao, match="espelhar"):
        paredes.espelhar(obra.p, catalogo, ["nada"], (6, 0), (6, 1), manter)
