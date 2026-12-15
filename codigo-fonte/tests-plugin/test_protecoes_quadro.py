"""Disjuntor geral do plugin Elétrica: a corrente por fase usa a tensão de cada circuito.

Valores esperados calculados à mão. Executar com o Python de um ambiente com pytest.
"""
import math
import os
import sys

import pytest

PLUGIN = os.environ.get("PLUGIN_ELETRICA") or os.path.join(
    os.environ["APPDATA"], "IngeTrazo", "plugins", "eletrica")
sys.path.insert(0, PLUGIN)
import circuitos as cc  # noqa: E402


def circ(carga, ligacao, fase, tensao, nome="C1"):
    return {"nome": nome, "carga": carga, "ligacao": ligacao, "fase": fase, "tensao": tensao}


def quadro(circuitos, nf, fd=1.0):
    return cc.protecoes_quadro(circuitos, nf, fator_demanda=fd)


def test_fn_127():
    r = quadro([circ(1270, "F-N", "A", 127)], 1)
    assert r["i_fase"]["A"] == pytest.approx(10.0)


def test_fn_220():
    r = quadro([circ(2200, "F-N", "A", 220)], 1)
    assert r["i_fase"]["A"] == pytest.approx(10.0)
    assert r["disjuntor_geral"] == 10


def test_ff_220_a_corrente_passa_inteira_nas_duas_fases():
    r = quadro([circ(5500, "F-F", "AB", 220)], 2)
    assert r["i_fase"] == pytest.approx({"A": 25.0, "B": 25.0})


def test_ff_nao_subdimensiona_o_geral():
    # 7700 VA / 220 V = 35 A -> geral 40 A. Com 127 V fixos o plugin dava 30,3 A -> geral 32 A.
    r = quadro([circ(7700, "F-F", "AB", 220)], 2)
    assert r["disjuntor_geral"] == 40


@pytest.mark.parametrize("tensao", [220, 380])
def test_trifasico(tensao):
    r = quadro([circ(15000, "3F", "ABC", tensao)], 3)
    esperado = 15000 / (math.sqrt(3) * tensao)
    assert r["i_fase"] == pytest.approx({"A": esperado, "B": esperado, "C": esperado})


def test_soma_circuitos_de_tensoes_diferentes_na_mesma_fase():
    # A: 1270/127 = 10 A (F-N) + 4400/220 = 20 A (F-F AB); B: 20 A
    r = quadro([circ(1270, "F-N", "A", 127, "C1"), circ(4400, "F-F", "AB", 220, "C2")], 2)
    assert r["i_fase"] == pytest.approx({"A": 30.0, "B": 20.0})


def test_fator_de_demanda_vale_sobre_a_fase_mais_carregada():
    r = quadro([circ(8800, "F-N", "A", 220)], 1, fd=0.7)
    assert r["i_projeto"] == pytest.approx(28.0)
    assert r["disjuntor_geral"] == 32


def test_quadro_sem_circuitos():
    r = quadro([], 3)
    assert r["i_fase"] == {"A": 0.0, "B": 0.0, "C": 0.0}
    assert r["disjuntor_geral"] == 10
