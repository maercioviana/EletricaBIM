# SPDX-License-Identifier: GPL-3.0-or-later
"""Núcleo de cálculo. Valores esperados: seção 9 do documento de projeto (tabelas de REFERÊNCIA)."""
import math
from dataclasses import replace

import pytest

from eletricabim.calculo import Circuito, Config, Quadro, TabelaDemanda, calcular, dimensionar_circuito
from eletricabim.calculo.circuitos import ErroCalculo
from eletricabim.calculo.tabelas import TABELAS

CFG = Config()                                      # 127/220 V, 30 °C, B1, PVC, 2 agrupados, fp 0,95, 4 % e 5 %
SECO, BANHO, COZINHA = ("seco",), ("banheiro",), ("cozinha/serviço",)


def circ(nome, tipo, lig, fases, va, comp, usos=SECO, **k):
    return Circuito(nome, k.pop("quadro", "QD-1"), tipo, lig, fases, va, comp, usos=usos, **k)


def exemplo(**mudancas):
    base = [circ("C1", "Iluminação", "F-N", "A", 600, 15),
            circ("C2", "TUG", "F-N", "B", 1500, 18),
            circ("C3", "TUG", "F-N", "A", 1900, 12, COZINHA),
            circ("C4", "TUG", "F-N", "B", 600, 10, BANHO),
            circ("C5", "TUE", "F-F", "AB", 5500, 12, BANHO),
            circ("C6", "TUE", "F-F", "AB", 1500, 15)]
    return [replace(c, **mudancas.get(c.nome, {})) for c in base]


QD1 = Quadro("QD-1", fases=2)
FD_TESTE = TabelaDemanda(fatores={"Iluminação": 0.8, "TUG": 0.8, "TUE": 1.0})      # só para testar a conta


def projeto(circuitos=None, quadros=(QD1,), cfg=CFG, demanda=None):
    return calcular(list(quadros), circuitos or exemplo(), cfg, demanda or TabelaDemanda())


def codigos(r, local=None):
    return sorted({a.codigo for a in r.avisos if local is None or a.local == local})


# circuitos ----------------------------------------------------------------------
@pytest.mark.parametrize("nome,ib,dj,secao,pe,iz,dv,exigencia", [
    ("C1", 4.72, 10, 1.5, 1.5, 14.0, 1.54, "opcional"),
    ("C2", 11.81, 16, 2.5, 2.5, 19.2, 2.83, "recomendado"),
    ("C3", 14.96, 16, 2.5, 2.5, 19.2, 2.39, "obrigatório"),
    ("C4", 4.72, 10, 2.5, 2.5, 19.2, 0.63, "obrigatório"),
    ("C5", 25.00, 25, 4, 4, 25.6, 1.44, "obrigatório"),
    ("C6", 6.82, 10, 2.5, 2.5, 19.2, 0.79, "recomendado")])
def test_os_seis_circuitos_do_exemplo(nome, ib, dj, secao, pe, iz, dv, exigencia):
    r = dimensionar_circuito(next(c for c in exemplo() if c.nome == nome), CFG)
    assert (r.disjuntor, r.secao, r.pe, r.dr_exigencia) == (dj, secao, pe, exigencia)
    assert (r.ib, r.iz, r.dv) == pytest.approx((ib, iz, dv), abs=0.006)
    assert r.valido and (r.neutro == (None if nome in ("C5", "C6") else secao))


def test_nenhuma_tensao_fixa_rede_220_380():
    cfg = replace(CFG, sistema="220/380")
    fn = dimensionar_circuito(circ("X", "TUG", "F-N", "A", 2200, 10), cfg)
    ff = dimensionar_circuito(circ("Y", "TUE", "F-F", "AB", 3800, 10), cfg)
    tri = dimensionar_circuito(circ("Z", "TUE", "3F", "ABC", 15000, 10), cfg)
    assert (fn.ib, ff.ib, tri.ib) == pytest.approx((10.0, 10.0, 15000 / (math.sqrt(3) * 380)))
    assert (fn.tensao, ff.tensao, tri.tensao) == (220, 380, 380) and tri.carregados == 3


@pytest.mark.parametrize("va", [40000])
def test_sem_disjuntor_possivel_e_invalido_com_um_aviso(va):
    r = dimensionar_circuito(circ("X", "TUE", "F-N", "A", va, 10), CFG)
    assert not r.valido and r.disjuntor is None and r.dr is None
    assert [a.codigo for a in r.avisos if a.gravidade == "erro"] == ["circuito-sem-solucao"]


def test_so_a_queda_falha_mantem_disjuntor_de_serie_mas_invalida():
    r = dimensionar_circuito(circ("X", "TUG", "F-N", "A", 1270, 2000), CFG)
    assert not r.valido and r.disjuntor == 10 and "queda-terminal" in {a.codigo for a in r.avisos}


def test_ajuste_manual_incoerente_invalida():
    r = dimensionar_circuito(replace(exemplo()[4], disjuntor_manual=20), CFG)
    assert not r.valido and "sobrecarga" in {a.codigo for a in r.avisos}


@pytest.mark.parametrize("fase,pe", [(16, 16), (25, 16), (35, 16), (50, 25), (70, 35), (95, 50)])
def test_pe_arredonda_para_secao_comercial_acima(fase, pe):
    assert TABELAS.secao_pe(fase) == pe


# DR ------------------------------------------------------------------------------
def test_dr_individual_do_exemplo():
    r = projeto()
    for nome in ("C3", "C4", "C5"):
        d = r.circuitos[nome].dr
        assert (d.corrente, d.sensibilidade, d.polos, d.grupo) == (25, 30, 2, None)
    assert r.circuitos["C1"].dr is None and r.circuitos["C2"].dr is None


def test_dr_obrigatorio_desligado_invalida_circuito_e_quadro():
    r = projeto(exemplo(C5={"dr_pedido": False}))
    assert not r.circuitos["C5"].valido and not r.quadros["QD-1"].valido
    assert "dr-desligado" in codigos(r, "C5")


def test_ambiente_molhado_impoe_a_exigencia_e_avisa_a_divergencia():
    r = dimensionar_circuito(replace(exemplo()[1], usos=("seco", "banheiro"), uso_declarado="seco"), CFG)
    assert r.dr_exigencia == "obrigatório" and r.dr is not None
    assert "uso-divergente" in {a.codigo for a in r.avisos}


def test_dr_compartilhado_em_fases_diferentes_e_4p_e_soma_por_fase():
    r = projeto(exemplo(C3={"grupo_dr": "DR1"}, C4={"grupo_dr": "DR1"}))
    d3, d4 = r.circuitos["C3"].dr, r.circuitos["C4"].dr
    assert d3 == d4 and (d3.corrente, d3.polos, d3.sensibilidade, d3.grupo) == (25, 4, 30, "DR1")


def test_dr_compartilhado_usa_o_menor_entre_o_geral_e_a_soma_por_fase():
    muitos = [circ(f"X{k}", "TUG", "F-N", "A", 1900, 5, COZINHA, grupo_dr="G") for k in range(4)]  # 4 x 16 A = 64 A
    r = projeto(muitos)                                     # geral: 59,8 A -> 63 A; min(63, 64) = 63
    assert r.quadros["QD-1"].geral == 63 and r.circuitos["X0"].dr.corrente == 63


def test_dr_sem_valor_na_serie_e_invalido():
    r = dimensionar_circuito(circ("X", "TUE", "F-N", "A", 14000, 5, BANHO), CFG)       # 110 A -> disjuntor 125
    assert r.disjuntor == 125 and r.dr.corrente is None and not r.valido
    assert "dr-sem-serie" in {a.codigo for a in r.avisos}


def test_esquema_tt_avisa_cada_circuito_sem_protecao_diferencial():
    r = projeto(cfg=replace(CFG, esquema="TT"))
    assert sorted(a.local for a in r.avisos if a.codigo == "tt-sem-dr") == ["C1", "C2", "C6"]
    r = projeto(exemplo(C1={"dr_pedido": True}, C2={"dr_pedido": True}, C6={"dr_pedido": True}),
                cfg=replace(CFG, esquema="TT"))
    assert "tt-sem-dr" not in codigos(r)


def test_idr_geral_cobre_o_tt_e_e_dimensionado_pelo_geral():
    r = projeto(quadros=[replace(QD1, idr_geral=True)], cfg=replace(CFG, esquema="TT"), demanda=FD_TESTE)
    assert "tt-sem-dr" not in codigos(r)
    idr = r.quadros["QD-1"].idr
    assert (idr.corrente, idr.polos, idr.sensibilidade) == (63, 4, 30)               # geral 50 A -> IDR 63 A


# demanda, hierarquia, alimentadores ---------------------------------------------
@pytest.mark.parametrize("demanda,a,b,geral", [(TabelaDemanda(), 51.50, 48.35, 63), (FD_TESTE, 47.57, 45.05, 50)])
def test_correntes_por_fase_e_geral(demanda, a, b, geral):
    q = projeto(demanda=demanda).quadros["QD-1"]
    assert (q.corrente_fase["A"], q.corrente_fase["B"]) == pytest.approx((a, b), abs=0.006)
    assert q.geral == geral and q.valido


def subquadro(**k):
    quadros = [QD1, Quadro("QD-2", fases=2, pai="QD-1", comprimento=25, **k)]
    circuitos = exemplo(C3={"quadro": "QD-2"}, C4={"quadro": "QD-2"})
    return projeto(circuitos, quadros, demanda=FD_TESTE)


def test_mover_circuitos_para_subquadro_nao_muda_o_geral():
    q1, q2 = subquadro().quadros["QD-1"], subquadro().quadros["QD-2"]
    assert (q1.corrente_fase["A"], q1.corrente_fase["B"], q1.geral) == pytest.approx((47.57, 45.05, 50), abs=0.006)
    assert (q2.corrente_fase["A"], q2.corrente_fase["B"]) == pytest.approx((11.97, 3.78), abs=0.006)


def test_alimentador_e_aumentado_ate_a_queda_acumulada_caber():
    a = subquadro().quadros["QD-2"].alimentador
    assert (a.disjuntor, a.secao, a.carregados) == (16, 4, 3)
    assert (a.iz, a.dv, a.dv_acumulada) == pytest.approx((22.4, 2.48, 4.87), abs=0.006)
    assert a.valido and a.pe == 4


def test_alimentador_forcado_em_2_5_fica_invalido_por_queda_acumulada():
    r = subquadro(secao_manual=2.5)
    a = r.quadros["QD-2"].alimentador
    assert a.dv_acumulada == pytest.approx(6.37, abs=0.006) and not a.valido
    assert not r.quadros["QD-2"].valido and not r.quadros["QD-1"].valido
    assert "queda-acumulada" in codigos(r, "QD-2")


def test_geral_menor_que_um_ramo_avisa():
    r = projeto(demanda=TabelaDemanda(fatores={"Iluminação": 0.3, "TUG": 0.3, "TUE": 0.3}))
    assert r.quadros["QD-1"].geral == 16 and "geral-menor-que-ramo" in codigos(r, "QD-1")


def test_geral_acima_da_serie_invalida_o_quadro_sem_valor_substituto():
    r = projeto([circ(f"X{k}", "TUE", "F-N", "A", 7000, 5) for k in range(3)])     # 165 A
    q = r.quadros["QD-1"]
    assert q.geral is None and not q.valido and "geral-sem-serie" in codigos(r, "QD-1")


@pytest.mark.parametrize("quadros", [
    [Quadro("QD-1", pai="QD-2", comprimento=5), Quadro("QD-2", pai="QD-1", comprimento=5)],
    [Quadro("QD-1", pai="QD-9", comprimento=5)],
    [Quadro("QD-1"), Quadro("QD-1")],
    [Quadro("QD-1"), Quadro("QD-2", pai="QD-1", comprimento=0)],
])
def test_hierarquia_impossivel_e_recusada(quadros):
    with pytest.raises(ErroCalculo):
        calcular(quadros, [], CFG, TabelaDemanda())


def test_circuito_em_quadro_inexistente_ou_fase_que_o_quadro_nao_tem():
    with pytest.raises(ErroCalculo):
        projeto([circ("X", "TUG", "F-N", "A", 100, 5, quadro="QD-7")])
    with pytest.raises(ErroCalculo):
        projeto([circ("X", "TUG", "F-N", "C", 100, 5)])                 # quadro bifásico não tem fase C


# fatores de demanda ---------------------------------------------------------------
@pytest.mark.parametrize("valor", [0, -0.1, 1.01, float("nan")])
def test_fator_fora_da_definicao_e_recusado(valor):
    with pytest.raises(ErroCalculo):
        TabelaDemanda(fatores={"TUG": valor})


def test_fator_nao_definido_vale_um_e_avisa():
    r = projeto()
    assert {a.codigo for a in r.avisos} >= {"demanda-nao-definida", "tabela-referencia", "interrupcao-nao-verificada"}
    assert r.demanda_situacao == {"Iluminação": "não definido", "TUG": "não definido", "TUE": "não definido"}


def test_fator_preenchido_sem_fonte_conferida_e_nao_verificavel():
    t = TabelaDemanda(norma="Light RECON-BT", edicao="2026", fatores={"TUG": 0.5})
    r = projeto(demanda=t)
    assert r.demanda_situacao["TUG"] == "não verificável" and "demanda-nao-verificavel" in codigos(r)
    assert r.circuitos["C3"].ib == pytest.approx(14.96, abs=0.006)     # circuito terminal usa a carga instalada


# desequilíbrio e avisos ------------------------------------------------------------
def test_desequilibrio_sempre_calculado_e_avisa_acima_do_limite():
    r = projeto()
    assert r.quadros["QD-1"].desequilibrio == pytest.approx(3.15, abs=0.01) and "desequilibrio" not in codigos(r)
    r = projeto(cfg=replace(CFG, limite_desequilibrio=2.0))
    assert "desequilibrio" in codigos(r, "QD-1")


def test_aviso_de_interrupcao_sempre_presente_e_nao_afeta_a_validade():
    r = projeto()
    assert sum(a.codigo == "interrupcao-nao-verificada" for a in r.avisos) == 1 and r.quadros["QD-1"].valido
