# SPDX-License-Identifier: GPL-3.0-or-later
"""Escolha das curvas e contagem de cruzamentos."""
import math

import pytest
from shapely.geometry import LineString, Polygon

from eletricabim.calculo import fiacao
from eletricabim.modelo import curvas, tracado
from eletricabim.modelo import eletrodutos as ed
from obra import Obra

A, B = (0.0, 0.0), (4.0, 0.0)


def poli(escolha, a=A, b=B):
    return curvas.amostrar(a, *curvas.controles(a, b, escolha.curva), b)


def test_sem_obstaculo_usa_a_menor_curvatura_e_nunca_reta():
    e = tracado.escolher_curva(A, B, [], None, 3.0)
    assert e.curva == [[pytest.approx(1 / 3), pytest.approx(0.08)], [pytest.approx(2 / 3), pytest.approx(0.08)]]
    c1, _ = curvas.controles(A, B, e.curva)
    assert abs(c1[1]) > 0.002 and e.cruzados == ()


@pytest.mark.parametrize("lado", [1, -1])
def test_desvia_para_o_lado_livre(lado):
    obstaculo = ("d1", [(2.0, lado * 0.05), (2.0, lado * 3.0)], [(2.0, lado * 0.05), (2.0, lado * 3.0)])
    e = tracado.escolher_curva(A, B, [obstaculo], None, 3.0)
    assert e.cruzados == () and all(y * lado <= 1e-9 for _, y in poli(e))


def test_mesmas_entradas_mesmo_resultado():
    obstaculos = [("d1", [(1.0, -2.0), (1.2, 2.0)], [(1.0, -2.0), (1.2, 2.0)])]
    assert tracado.escolher_curva(A, B, obstaculos, None, 3.0) == tracado.escolher_curva(A, B, obstaculos, None, 3.0)


def test_cruzamento_inevitavel_e_informado_e_penalizado():
    muro = ("d1", [(2.0, -50.0), (2.0, 50.0)], [(2.0, -50.0), (2.0, 50.0)])
    e = tracado.escolher_curva(A, B, [muro], None, 3.0)
    assert e.cruzados == ("d1",) and e.nota == pytest.approx(3.0 + curvas.comprimento(
        A, *curvas.controles(A, B, e.curva), B))


def test_segunda_curva_entre_as_mesmas_caixas_fica_separada():
    um = tracado.escolher_curva(A, B, [], None, 3.0)
    dois = tracado.escolher_curva(A, B, [("d1", poli(um), [A, B])], None, 3.0)
    meio = [p for p in poli(dois)][24]
    assert LineString(poli(um)).distance(LineString([meio, meio])) >= 0.15 and dois.cruzados == ()


def test_nao_sai_da_area_construida():
    area = Polygon([(-0.1, -2.0), (4.1, -2.0), (4.1, 0.05), (-0.1, 0.05)])
    e = tracado.escolher_curva(A, B, [], area, 3.0)
    assert all(y <= 0.06 for _, y in poli(e))


def test_toque_na_caixa_comum_nao_e_cruzamento():
    a = [(0.0, 0.0), (2.0, 1.0)]
    b = [(0.0, 0.0), (2.0, -1.0)]
    assert not tracado.cruzam(a, b, [(0.0, 0.0)])
    assert tracado.cruzam(a, b, [])
    assert tracado.cruzam([(0, 0), (2, 2)], [(0, 2), (2, 0)], [(0.0, 0.0)])


def test_cruzamentos_do_projeto_viram_aviso(projeto, catalogo):
    obra = Obra(projeto, catalogo)
    obra.quadro(-3, -3)
    pts = [obra.lancar("luz_teto", x, y, c) for x, y, c in ((0, 0, "C1"), (4, 4, "C1"), (0, 4, "C2"), (4, 0, "C2"))]
    d1 = obra.liga(pts[0], pts[1], "C1")
    d2 = obra.liga(pts[2], pts[3], "C2")
    assert tracado.cruzamentos(obra.p, obra.pav) == [(d1.id, d2.id)]
    avisos = [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "cruzamento"]
    assert len(avisos) == 1 and avisos[0].itens == (d1.id, d2.id) and avisos[0].gravidade == "aviso"
    ed.mover_controle(obra.p, d2.id, 0, (6.0, 6.0))
    ed.mover_controle(obra.p, d2.id, 1, (6.0, 5.0))
    assert tracado.cruzamentos(obra.p, obra.pav) == []
