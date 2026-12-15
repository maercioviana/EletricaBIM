# SPDX-License-Identifier: GPL-3.0-or-later
"""Curva Bézier cúbica dos eletrodutos: forma relativa às pontas e comprimento."""
import math

import pytest

from eletricabim.modelo import curvas
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.projeto import Eletroduto

FORMA = [[1 / 3, 0.25], [2 / 3, 0.10]]


def _soma_fina(a, c1, c2, b, n=20000):
    def em(t):
        u = 1 - t
        return tuple(u ** 3 * a[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t ** 3 * b[k] for k in (0, 1))
    return sum(math.dist(em(i / n), em((i + 1) / n)) for i in range(n))


def test_curva_reta_tem_o_comprimento_da_corda():
    a, b = (0.0, 0.0), (3.0, 4.0)
    c1, c2 = curvas.controles(a, b, [[1 / 3, 0.0], [2 / 3, 0.0]])
    assert curvas.comprimento(a, c1, c2, b) == pytest.approx(5.0, abs=1e-6)


@pytest.mark.parametrize("b, forma", [((20.0, 0.0), FORMA), ((6.0, 3.0), [[0.1, 0.7], [0.9, -0.7]])])
def test_comprimento_confere_com_soma_fina(b, forma):
    c1, c2 = curvas.controles((0.0, 0.0), b, forma)
    assert curvas.comprimento((0.0, 0.0), c1, c2, b) == pytest.approx(_soma_fina((0, 0), c1, c2, b), abs=0.001)


def test_forma_acompanha_as_pontas():
    a, b = (1.0, 1.0), (5.0, 2.0)

    def f(q):                                        # girar 90° e deslocar
        return (-q[1] + 7.0, q[0] - 3.0)
    antes = curvas.controles(a, b, FORMA)
    depois = curvas.controles(f(a), f(b), FORMA)
    for u, v in zip(antes, depois):
        assert f(u) == pytest.approx(v)
    assert curvas.relativa(a, b, *antes) == [pytest.approx(x) for x in FORMA]


def test_dividir_preserva_o_comprimento():
    a, b = (0.0, 0.0), (18.0, 5.0)
    c1, c2 = curvas.controles(a, b, FORMA)
    um, dois = curvas.dividir(a, c1, c2, b, 0.37)
    assert um[3] == pytest.approx(dois[0])
    assert curvas.comprimento(*um) + curvas.comprimento(*dois) == pytest.approx(
        curvas.comprimento(a, c1, c2, b), abs=0.001)


def _par(projeto, catalogo, xy_a, xy_b, h_a=0.3, h_b=1.1):
    pav = projeto.pavimentos[0].id
    a = op.novo_elemento(projeto, catalogo, "tomada", pav, *xy_a, {"altura": h_a})
    b = op.novo_elemento(projeto, catalogo, "tomada", pav, *xy_b, {"altura": h_b})
    return pav, a, b


def test_caixas_no_mesmo_ponto_so_descem(projeto, catalogo):
    pav, a, b = _par(projeto, catalogo, (1.0, 1.0), (1.0, 1.0))
    d = Eletroduto("d1", pav, a.id, b.id, circuito="C1", curva=[[1 / 3, 0.15], [2 / 3, 0.15]], via="parede")
    projeto.eletrodutos.append(d)
    assert ed.comprimento(projeto, d) == pytest.approx(0.8)
    assert ed.comprimento_horizontal(projeto, d) == pytest.approx(0.0)


def test_comprimento_do_eletroduto_e_curva_mais_descidas(projeto, catalogo):
    pav, a, b = _par(projeto, catalogo, (0.0, 0.0), (4.0, 3.0))
    d = Eletroduto("d1", pav, a.id, b.id, circuito="C1", curva=[list(x) for x in FORMA], via="laje")
    projeto.eletrodutos.append(d)
    c1, c2 = curvas.controles((0.0, 0.0), (4.0, 3.0), FORMA)
    esperado = _soma_fina((0, 0), c1, c2, (4, 3)) + (2.8 - 0.3) + (2.8 - 1.1)
    assert ed.comprimento(projeto, d) == pytest.approx(esperado, abs=0.002)
    planta = ed.pontos_em_planta(projeto, d)
    assert planta[0] == pytest.approx((0.0, 0.0)) and planta[-1] == pytest.approx((4.0, 3.0)) and len(planta) > 20
