# SPDX-License-Identifier: GPL-3.0-or-later
"""Linha de desenho (eixo ou face), retângulo, trechos que faltam e guias de alinhamento."""
import math

import pytest

from eletricabim.modelo import geometria as geo
from eletricabim.modelo import linha_parede
from eletricabim.modelo import operacoes as op
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def distancia_com_sinal(q, a, b):
    """Positivo à esquerda de a→b."""
    ux, uy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(ux, uy)
    return (ux * (q[1] - a[1]) - uy * (q[0] - a[0])) / n


CAMINHOS = {
    "L": ([(0, 0), (4, 0), (4, 3)], False),
    "L ao contrário": ([(4, 3), (4, 0), (0, 0)], False),
    "60 graus": ([(0, 0), (4, 0), (2, 3.4641)], False),
    "fechado": ([(0, 0), (3, 0), (3, 3), (0, 3)], True),
    "fechado horário": ([(0, 0), (0, 3), (3, 3), (3, 0)], True),
}


@pytest.mark.parametrize("nome", CAMINHOS)
@pytest.mark.parametrize("linha, sinal", [("esquerda", -1), ("direita", 1)])
def test_cada_trecho_do_eixo_fica_a_meia_espessura_da_linha_clicada(nome, linha, sinal):
    cliques, fechado = CAMINHOS[nome]
    eixo = linha_parede.eixo_da_linha(cliques, 0.2, linha, fechado)
    assert len(eixo) == len(cliques)
    n = len(cliques) if fechado else len(cliques) - 1
    for k in range(n):
        a, b = cliques[k], cliques[(k + 1) % len(cliques)]
        for q in (eixo[k], eixo[(k + 1) % len(eixo)]):
            assert distancia_com_sinal(q, a, b) == pytest.approx(0.1 * sinal, abs=1e-6)


def test_linha_no_eixo_e_sequencia_reta_nao_mudam():
    cliques = [(0, 0), (2, 0), (5, 0)]
    assert linha_parede.eixo_da_linha(cliques, 0.15, "eixo") == cliques
    assert linha_parede.eixo_da_linha(cliques, 0.2, "esquerda") == [(0, -0.1), (2, -0.1), (5, -0.1)]


def desenhar(obra, cantos, espessura=0.15):
    for a, b in zip(cantos, cantos[1:] + cantos[:1]):
        op.nova_parede(obra.p, obra.pav, a, b, espessura)
    return [round(s.area, 3) for s in geo.ambientes(obra.p.paredes, [])]


@pytest.mark.parametrize("c1, c2", [((0, 0), (3, 3)), ((3, 3), (0, 0)), ((0, 3), (3, 0)), ((3, 0), (0, 3))])
def test_retangulo_pela_medida_interna_da_9_m2(obra, c1, c2):
    assert desenhar(obra, linha_parede.retangulo(c1, c2, 0.15, "interna")) == [9.0]


def test_retangulo_pela_medida_externa_e_pelo_eixo():
    externo = linha_parede.retangulo((0, 0), (3, 3), 0.2, "externa")
    assert externo == [(0.1, 0.1), (2.9, 0.1), (2.9, 2.9), (0.1, 2.9)]
    assert linha_parede.retangulo((3, 3), (0, 0), 0.2) == [(0, 0), (3, 0), (3, 3), (0, 3)]


@pytest.mark.parametrize("c2, medida", [((0, 3), "eixo"), ((3, 0.01), "interna"), ((0.15, 3), "externa"),
                                        ((float("nan"), 3), "eixo")])
def test_retangulo_sem_tamanho_e_recusado(c2, medida):
    with pytest.raises(op.ErroOperacao):
        linha_parede.retangulo((0, 0), c2, 0.15, medida)


@pytest.mark.parametrize("existentes, esperado", [
    ([], [((0, 0), (6, 0))]),
    ([((0, 0), (6, 0))], []),
    ([((7, 0), (-1, 0))], []),
    ([((2, 0), (4, 0))], [((0, 0), (2, 0)), ((4, 0), (6, 0))]),
    ([((6, 0), (3, 0))], [((0, 0), (3, 0))]),
    ([((2, -1), (2, 1))], [((0, 0), (6, 0))]),
    ([((0, 0.3), (6, 0.3))], [((0, 0), (6, 0))]),
])
def test_so_o_trecho_que_falta_e_criado(obra, existentes, esperado):
    for a, b in existentes:
        op.nova_parede(obra.p, obra.pav, a, b)
    achado = linha_parede.trechos_que_faltam(obra.p, obra.pav, (0, 0), (6, 0), 0.15)
    assert [tuple(tuple(round(v, 6) for v in q) for q in t) for t in achado] == esperado


def test_paredes_de_outro_pavimento_nao_contam(obra):
    outro = op.novo_pavimento(obra.p, "Superior", 3.0)
    op.nova_parede(obra.p, outro.id, (0, 0), (6, 0))
    assert linha_parede.trechos_que_faltam(obra.p, obra.pav, (0, 0), (6, 0), 0.15) == [((0, 0), (6, 0))]


def test_guia_encaixa_x_de_uma_ponta_e_y_de_outra():
    ponto, guias = geo.alinhar_cursor((2.03, 4.96), [(2, 1), (7, 5), (9, 9)], 0.1)
    assert ponto == (2, 5)
    assert sorted(g[0] for g in guias) == [(2, 1), (7, 5)] and all(g[1] == (2, 5) for g in guias)


def test_guia_fora_da_tolerancia_nao_mexe():
    assert geo.alinhar_cursor((2.2, 4.0), [(2, 1), (7, 5)], 0.1) == ((2.2, 4.0), [])
    assert geo.alinhar_cursor((2.0, 4.0), [], 0.1) == ((2.0, 4.0), [])
