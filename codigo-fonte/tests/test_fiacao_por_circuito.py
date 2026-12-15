# SPDX-License-Identifier: GPL-3.0-or-later
"""Fiação por circuito, trechos antigos, migração e avisos de lançamento."""
from collections import Counter

import pytest

from eletricabim.calculo import cabos, fiacao, migracao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def dois_circuitos(obra):
    obra.sala()
    qd = obra.quadro()
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C2")
    return qd, l1, l2


def separados(obra, qd, l1, l2):
    return [obra.liga(qd, l1, "C1"), obra.liga(qd, l1, "C2"), obra.liga(l1, l2, "C2")]


def antigo_misto(obra, qd, l1, l2):
    return [ed.trecho_antigo(obra.p, obra.cat, qd.id, l1.id), ed.trecho_antigo(obra.p, obra.cat, l1.id, l2.id)]


def codigos(avisos):
    return {(a.codigo, a.local) for a in avisos}


def test_cada_trecho_so_leva_o_proprio_circuito(obra):
    tronco1, tronco2, ramo = separados(obra, *dois_circuitos(obra))
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    for d, nome in ((tronco1, "C1"), (tronco2, "C2"), (ramo, "C2")):
        assert {c.circuito for c in r.por_duto[d.id]} == {nome}
        assert Counter(c.funcao for c in r.por_duto[d.id])["PE"] == 1
    assert r.continuidade["C1"].ligado and r.continuidade["C2"].ligado
    assert r.continuidade["C2"].caminhos[obra.p.elementos[-1].id].dutos == [tronco2.id, ramo.id]


def test_circuito_nao_passa_por_eletroduto_de_outro(obra):
    qd, l1, l2 = dois_circuitos(obra)
    obra.liga(qd, l1, "C1")
    obra.liga(l1, l2, "C1")                                   # caminho físico até a luz de C2, mas é de C1
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert not r.continuidade["C2"].ligado


def test_trecho_antigo_misto_sozinho_invalida_os_dois(obra):
    antigos = antigo_misto(obra, *dois_circuitos(obra))
    r = calcular_projeto(obra.p, obra.cat)
    assert not r.circuitos["C1"].valido and not r.circuitos["C2"].valido
    assert {("trecho-antigo", "C1"), ("trecho-antigo", "C2")} <= codigos(r.avisos)
    marcados = {a.itens for a in r.avisos if a.codigo == "trecho-marcado"}
    assert marcados == {(d.id,) for d in antigos}
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert f.continuidade["C2"].ligado                         # continua entrando na fiação, como antes


def test_trechos_proprios_tiram_o_antigo_do_caminho(obra):
    qd, l1, l2 = dois_circuitos(obra)
    antigos = antigo_misto(obra, qd, l1, l2)
    separados(obra, qd, l1, l2)
    r = calcular_projeto(obra.p, obra.cat)
    assert r.circuitos["C1"].valido and r.circuitos["C2"].valido
    assert not [a for a in r.avisos if a.codigo in ("trecho-antigo", "segunda-saida")]
    assert {a.itens for a in r.avisos if a.codigo == "trecho-marcado"} == {(d.id,) for d in antigos}
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert all(not f.por_duto[d.id] for d in antigos)


def test_migracao_preenche_o_de_um_circuito_e_marca_o_misto_sem_mexer_no_desenho(obra):
    qd, l1, l2 = dois_circuitos(obra)
    misto, so_c2 = antigo_misto(obra, qd, l1, l2)
    qd2 = obra.quadro(7.8, 2.0, "QD-2")
    alim = ed.trecho_antigo(obra.p, obra.cat, qd.id, qd2.id)
    antes = {d.id: [list(v) for v in d.vertices] for d in obra.p.eletrodutos}
    obra.p.formato_origem = 3
    assert migracao.migrar(obra.p, obra.cat) == 1
    assert (obra.p.eletroduto(so_c2.id).circuito, obra.p.eletroduto(misto.id).circuito) == ("C2", "")
    assert obra.p.eletroduto(alim.id).tipo == "alimentador"
    assert {d.id: d.vertices for d in obra.p.eletrodutos} == antes
    assert all(d.curva is None for d in obra.p.eletrodutos) and obra.p.formato_origem == 4
    assert migracao.migrar(obra.p, obra.cat) == 0              # projeto já no formato novo: nada a fazer


def test_alimentador_nao_e_erro_nem_entra_na_fiacao_dos_circuitos(obra):
    qd, l1, l2 = dois_circuitos(obra)
    separados(obra, qd, l1, l2)
    qd2 = obra.quadro(7.8, 2.0, "QD-2")
    alim = obra.liga(qd, qd2)
    r = calcular_projeto(obra.p, obra.cat)
    assert not [a for a in r.avisos if alim.id in a.itens]
    assert fiacao.calcular_fiacao(obra.p, obra.cat).por_duto[alim.id] == []


def test_mudar_ou_remover_circuito_avisa_sem_quebrar(obra):
    qd, l1, l2 = dois_circuitos(obra)
    t = obra.lancar("tomada", 2.0, 0.2, "C1")
    separados(obra, qd, l1, l2)
    ramal = obra.liga(l1, t)
    el.atribuir(obra.p, obra.cat, [t.id], "C2")
    r = calcular_projeto(obra.p, obra.cat)
    assert ("ponto-de-outro-circuito", "C1") in codigos(r.avisos) and not r.circuitos["C2"].valido
    el.remover_circuito(obra.p, "C1")
    assert obra.p.eletroduto(ramal.id).circuito == ""
    r = calcular_projeto(obra.p, obra.cat)
    cabos.relacao(obra.p, obra.cat)
    assert (ramal.id,) in {a.itens for a in r.avisos if a.codigo == "trecho-marcado"}


@pytest.mark.parametrize("saidas, esperado", [(6, False), (7, True)])
def test_caixa_cheia_acima_de_seis(obra, saidas, esperado):
    obra.sala()
    caixa = obra.lancar("luz_teto", 4, 2)
    for k in range(saidas):
        t = obra.lancar("tomada", 0.6 + k, 0.2, f"C{k + 1}")
        obra.liga(caixa, t)
    achados = [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "caixa-cheia"]
    assert bool(achados) is esperado
    if esperado:
        assert achados[0].itens == (caixa.id,) and "critério" in achados[0].texto
        obra.p.eletrica["max_eletrodutos_caixa"] = 8
        assert not [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == "caixa-cheia"]


def test_metros_dos_cabos_sao_a_curva_mais_as_descidas(obra):
    qd, l1, l2 = dois_circuitos(obra)
    separados(obra, qd, l1, l2)
    t = obra.lancar("tomada", 2.0, 0.2, "C1")
    d = obra.liga(l1, t)
    pa, c1, c2, pb = ed.curva_em_planta(obra.p, d)
    pts = [tuple((1 - u) ** 3 * pa[i] + 3 * (1 - u) ** 2 * u * c1[i] + 3 * (1 - u) * u * u * c2[i] + u ** 3 * pb[i]
                 for i in (0, 1)) for u in (k / 4000 for k in range(4001))]
    curva = sum(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** 0.5 for a, b in zip(pts, pts[1:]))
    descidas = abs(2.8 - ed.z_do_ponto(obra.p, l1)) + abs(2.8 - 0.3)
    linhas = [x for x in cabos.relacao(obra.p, obra.cat).trechos if x.eletroduto == d.id]
    assert linhas and all(x.metros == pytest.approx(curva + descidas, abs=0.01) for x in linhas)


@pytest.mark.parametrize("funcoes", [["Simples"], ["Paralelo", "Paralelo"]])
def test_casos_de_fiacao_de_referencia_com_circuito_no_trecho(obra, funcoes):
    qd = obra.lancar("quadro", 0, 0, nome_qd="QD-1", fases="Bifásico")
    luz = obra.lancar("luz_teto", 3, 2, "C1")
    inter = [obra.lancar("interruptor", 3 + k, 4, funcao=f) for k, f in enumerate(funcoes)]
    obra.comando(luz, *inter)
    d_qd = obra.liga(qd, luz, "C1")
    descidas = [obra.liga(luz, s) for s in inter]
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    contar = lambda d: dict(Counter(c.funcao for c in f.por_duto[d.id]))   # noqa: E731
    assert contar(d_qd) == {"fase": 1, "neutro": 1, "PE": 1}
    if funcoes == ["Simples"]:
        assert contar(descidas[0]) == {"fase": 1, "retorno": 1, "PE": 1}
    else:
        assert contar(descidas[0]) == {"fase": 1, "paralelo": 2, "PE": 1}
        assert contar(descidas[1]) == {"paralelo": 2, "retorno": 1, "PE": 1}
