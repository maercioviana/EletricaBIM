# SPDX-License-Identifier: GPL-3.0-or-later
"""Lançamento automático: cena de aceitação do documento dos eletrodutos e casos difíceis."""
import math
import time

import pytest

from eletricabim.calculo import fiacao, migracao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import curvas
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import regras, tracado
from eletricabim.modelo.projeto import Projeto
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def cena_aceitacao(obra):
    baixo, *_ = obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)),
                             ((4, 0), (4, 4)))
    o = dict(qd=obra.quadro(0.2, 2.0))
    o["l1"] = obra.lancar("luz_teto", 2, 2, "C1")
    o["l2"] = obra.lancar("luz_teto", 6, 2, "C1")
    o["int"] = obra.lancar("interruptor", 1.0, 0.2)
    o["ar"] = obra.lancar("arandela", 3.0, 0.2, "C1")
    op.nova_abertura(obra.p, baixo.id, "porta", 2.0, 0.8, 2.1, 0.0)
    obra.comando(o["l1"], o["l2"], o["ar"], o["int"])
    o["tomadas"] = [obra.lancar("tomada", x, y, "C2") for x, y in ((1.5, 3.8), (2.8, 3.8), (6.5, 3.8), (7.0, 0.2))]
    return o


def lancada(obra):
    o = cena_aceitacao(obra)
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert res["avisos"] == []
    return o


def de(obra, ident):
    return [d for d in obra.p.eletrodutos if ident in (d.origem, d.destino)]


def retrato(obra):
    onde = {e.id: (round(e.x, 6), round(e.y, 6)) for e in obra.p.elementos}
    return sorted((d.circuito, onde[d.origem], onde[d.destino], d.via, str(d.curva)) for d in obra.p.eletrodutos)


def test_item_1_um_circuito_por_eletroduto_e_uma_saida_por_circuito(obra):
    o = lancada(obra)
    assert all(d.circuito in ("C1", "C2") and d.curva for d in obra.p.eletrodutos)
    assert sorted(d.circuito for d in de(obra, o["qd"].id)) == ["C1", "C2"]
    for d in de(obra, o["qd"].id):
        outra = obra.p.elemento(d.destino if d.origem == o["qd"].id else d.origem)
        assert regras.papel(obra.p, obra.cat, outra) == "passagem_teto" and d.via == "laje"


def test_item_2_arandela_e_fim_e_parede_nao_serve_outro_circuito(obra):
    o = lancada(obra)
    assert len(de(obra, o["ar"].id)) == 1
    for d in obra.p.eletrodutos:
        assert [x for x in regras.problemas(obra.p, obra.cat, d)] == [], (d.id, d.circuito)


def test_item_3_todos_os_pontos_com_caminho(obra):
    lancada(obra)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.continuidade["C1"].ligado and r.continuidade["C2"].ligado
    assert not [a for a in r.avisos if a.gravidade == "erro" or a.codigo == "comando-incompleto"]
    assert calcular_projeto(obra.p, obra.cat).circuitos["C1"].valido


def test_item_4_nenhum_trecho_reto(obra):
    lancada(obra)
    for d in obra.p.eletrodutos:
        a, c1, c2, b = ed.curva_em_planta(obra.p, d)
        corda = math.dist(a, b)
        if corda > 0.10:
            afastamento = [abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / corda
                           for c in (c1, c2)]
            assert max(afastamento) > 0.002, d.id


@pytest.mark.parametrize("limite, cruzamentos", [(8, 0), (6, 1)])
def test_item_5_cena_sem_cruzamentos(obra, limite, cruzamentos):
    # Com o limite de 6 por caixa (A20), a cena ganha um cruzamento entre dois trechos do C2: a especificação
    # manda cumprir o limite antes de evitar cruzamento. Sem o limite apertar, continua sem nenhum.
    obra.p.eletrica["max_eletrodutos_caixa"] = limite
    lancada(obra)
    assert len(tracado.cruzamentos(obra.p, obra.pav)) == cruzamentos


def test_item_6_porta_separa_pela_parede(obra):
    o = lancada(obra)
    assert not [d for d in obra.p.eletrodutos
                if d.via == "parede" and {d.origem, d.destino} == {o["int"].id, o["ar"].id}]


def test_item_7_mesmo_resultado(catalogo):
    retratos = []
    for _ in range(2):
        obra = Obra(Projeto.novo(), catalogo)
        lancada(obra)
        retratos.append(retrato(obra))
        ed.lancar_automatico(obra.p, obra.cat)
        retratos.append(retrato(obra))
    assert retratos[0] == retratos[1] == retratos[2] == retratos[3]


def test_item_8_trecho_ajustado_a_mao_permanece(obra):
    lancada(obra)
    d = next(x for x in obra.p.eletrodutos if x.circuito == "C2" and x.via == "laje")
    ed.mover_controle(obra.p, d.id, 0, (ed.curva_em_planta(obra.p, d)[1][0] + 0.2, ed.curva_em_planta(obra.p, d)[1][1]))
    guardado = (d.origem, d.destino, d.circuito, [list(c) for c in obra.p.eletroduto(d.id).curva])
    ed.lancar_automatico(obra.p, obra.cat)
    x = obra.p.eletroduto(d.id)
    assert (x.origem, x.destino, x.circuito, x.curva) == guardado and not x.automatico
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert r.continuidade["C2"].ligado and not [a for a in r.avisos if a.codigo in ("anel", "segunda-saida")]


def test_item_9_mover_a_tomada_mantem_a_forma(obra):
    o = lancada(obra)
    (d, *_) = de(obra, o["tomadas"][2].id)
    forma = [list(c) for c in d.curva]
    op.mover(obra.p, obra.cat, [o["tomadas"][2].id], 0.4, 0.0)
    assert obra.p.eletroduto(d.id).curva == forma and obra.p.eletroduto(d.id).vertices == []


def test_item_11_pe_em_todo_trecho(obra):
    lancada(obra)
    f = fiacao.calcular_fiacao(obra.p, obra.cat)
    for d in obra.p.eletrodutos:
        fios = f.por_duto[d.id]
        if fios:
            assert [c.funcao for c in fios].count("PE") == 1, d.id


def test_item_12_projeto_antigo_relancado_fica_separado(obra):
    o = cena_aceitacao(obra)
    caixa = o["l1"]
    ed.trecho_antigo(obra.p, obra.cat, o["qd"].id, caixa.id, automatico=True)
    ed.trecho_antigo(obra.p, obra.cat, caixa.id, o["tomadas"][0].id)          # manual, só C2
    ed.trecho_antigo(obra.p, obra.cat, caixa.id, o["l2"].id)                  # manual, C1
    ed.trecho_antigo(obra.p, obra.cat, o["qd"].id, o["l2"].id)                # manual, sem condutor ou misto
    obra.p.formato_origem = 3
    migracao.migrar(obra.p, obra.cat)
    ed.lancar_automatico(obra.p, obra.cat)
    r = calcular_projeto(obra.p, obra.cat)
    assert not [a for a in r.avisos if a.codigo == "trecho-antigo"]
    assert r.circuitos["C1"].valido and r.circuitos["C2"].valido


def test_item_13_interruptor_de_duas_teclas_recebe_um_eletroduto_de_cada_circuito(obra):
    obra.sala()
    obra.quadro()
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C2")
    s = obra.lancar("interruptor", 4.0, 0.2)
    obra.comando(l1, s)
    obra.comando(l2, s)
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    assert sorted(d.circuito for d in de(obra, s.id)) == ["C1", "C2"]


def test_comando_com_circuitos_misturados_nao_e_tracado_e_avisa(obra):
    obra.sala()
    obra.quadro()
    l1 = obra.lancar("luz_teto", 2, 2, "C1")
    l2 = obra.lancar("luz_teto", 6, 2, "C2")
    s = obra.lancar("interruptor", 4.0, 0.2)
    obra.comando(l1, l2, s)
    avisos = ed.lancar_automatico(obra.p, obra.cat)["avisos"]
    assert any("circuitos diferentes" in a for a in avisos) and de(obra, s.id) == []


def test_circuito_so_de_tomadas_passa_pelas_luzes_dos_outros(obra):
    obra.sala()
    obra.quadro()
    luz = obra.lancar("luz_teto", 4, 2, "C1")
    t = obra.lancar("tomada", 6.0, 3.8, "C2")
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    assert {d.origem for d in de(obra, t.id)} | {d.destino for d in de(obra, t.id)} == {t.id, luz.id}
    assert not [e for e in obra.p.elementos if e.automatico]


def test_ponto_fora_de_ambiente_e_comodo_sem_caixa(obra):
    obra.paredes(((0, 0), (4, 0)), ((4, 0), (4, 4)), ((4, 4), (0, 4)), ((0, 4), (0, 0)))
    obra.quadro(0.2, 2.0)
    dentro = obra.lancar("tomada", 2.0, 3.8, "C1")
    fora = obra.lancar("tomada", 7.0, 1.0, "C2")
    res = ed.lancar_automatico(obra.p, obra.cat)
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    for nome, e in (("C1", dentro), ("C2", fora)):
        assert r.continuidade[nome].ligado or any(nome in a for a in res["avisos"]), (nome, e.id, res)


def test_ponto_sem_quadro_no_pavimento_avisa_o_motivo(obra):
    obra.lancar("tomada", 2.0, 3.8, "C1")
    res = ed.lancar_automatico(obra.p, obra.cat)
    assert res["eletrodutos"] == 0 and any("não há o quadro QD-1" in a for a in res["avisos"])


def test_manuais_ja_na_arvore_nao_geram_anel_nem_segunda_saida(obra):
    o = cena_aceitacao(obra)
    obra.liga(o["qd"], o["l2"], "C1")
    obra.liga(o["l1"], o["tomadas"][0], "C2")                 # pedaço solto, ainda sem chegar ao quadro
    manuais = {d.id for d in obra.p.eletrodutos}
    assert ed.lancar_automatico(obra.p, obra.cat)["avisos"] == []
    assert manuais <= {d.id for d in obra.p.eletrodutos}
    r = fiacao.calcular_fiacao(obra.p, obra.cat)
    assert not [a for a in r.avisos if a.codigo in ("anel", "segunda-saida", "arandela-dupla")]
    assert r.continuidade["C1"].ligado and r.continuidade["C2"].ligado
    assert sorted(d.circuito for d in de(obra, o["qd"].id)) == ["C1", "C2"]


def test_trecho_longo_fica_inteiro(obra):
    obra.quadro(0.0, 0.0)
    obra.lancar("luz_teto", 20.0, 0.0, "C1")
    ed.lancar_automatico(obra.p, obra.cat)
    (d,) = obra.p.eletrodutos
    assert ed.comprimento_horizontal(obra.p, d) > ed.TRECHO_MAXIMO and not [e for e in obra.p.elementos
                                                                            if e.automatico]


def _grande(catalogo):
    """8 cômodos de 4x4 em duas fileiras, 20 circuitos e 150 pontos."""
    obra = Obra(Projeto.novo(), catalogo)
    for x in range(0, 17, 4):
        obra.paredes(((x, 0), (x, 4)), ((x, 4), (x, 8)))
    for y in (0, 4, 8):
        obra.paredes(((0, y), (16, y)))
    obra.quadro(0.2, 2.0, fases="Trifásico")
    total = 0
    for k in range(8):                                             # um circuito de luz por cômodo
        x0, y0 = 4 * (k % 4), 4 * (k // 4)
        for j in range(3):
            obra.lancar("luz_teto", x0 + 1 + j, y0 + 2, f"C{k + 1}")
            total += 1
    for n in range(150 - total):                                   # 12 circuitos de tomadas
        k, i = n % 8, n // 8
        x0, y0 = 4 * (k % 4), 4 * (k // 4)
        x = x0 + 0.4 + (i % 8) * 0.44
        y = y0 + (3.8 if i < 8 else 0.2)
        obra.lancar("tomada", x, y, f"C{9 + n % 12}")
    return obra


def test_vinte_circuitos_e_150_pontos_em_ate_10_segundos_e_sempre_iguais(catalogo):
    obras = [_grande(catalogo), _grande(catalogo)]
    assert len(obras[0].p.circuitos) == 20 and len([e for e in obras[0].p.elementos if e.tipo != "quadro"]) == 150
    tempos = []
    for obra in obras:
        inicio = time.perf_counter()
        res = ed.lancar_automatico(obra.p, obra.cat)
        tempos.append(time.perf_counter() - inicio)
        # sem criar caixas: ha caixas cheias e trechos longos, e mais nada a avisar
        assert all("acima do limite" in x or "sem caixa de passagem" in x for x in res["avisos"]), res["avisos"]
    print(f"tempo do lançamento: {min(tempos):.2f} s; cruzamentos: {len(tracado.cruzamentos(obras[0].p, obras[0].pav))}")
    assert min(tempos) < 10.0
    assert retrato(obras[0]) == retrato(obras[1])
    r = fiacao.calcular_fiacao(obras[0].p, obras[0].cat)
    assert all(c.ligado for c in r.continuidade.values())
