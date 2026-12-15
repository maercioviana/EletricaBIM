# SPDX-License-Identifier: GPL-3.0-or-later
"""Lista de materiais: pontos, traçado, cálculo, regras e o que não é calculado."""
import math
from collections import Counter
from dataclasses import replace

import pytest

from eletricabim.calculo import cabos
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro, ErroCadastro
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from obra import Obra
from test_caixas_lotadas import tres_ambientes


@pytest.fixture
def cad():
    return Cadastro.carregar(None)[0]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def casa(obra):
    """O projeto de teste: três ambientes com entrada, aterramento e DPS, lançado."""
    tres_ambientes(obra)
    obra.lancar("dps", 0.2, 1.7)
    obra.lancar("medidor", -0.2, 2.2)
    obra.lancar("padrao_entrada", -1.2, 2.2)
    obra.lancar("haste_terra", -0.8, 2.9)
    obra.lancar("bep", 0.2, 2.7)
    el.alterar_circuito(obra.p, "C1", fases="A")
    el.alterar_circuito(obra.p, "C2", fases="A")
    el.alterar_circuito(obra.p, "C3", fases="B")
    el.alterar_circuito(obra.p, "C4", ligacao="F-F", fases="AB")
    ed.lancar_automatico(obra.p, obra.cat)


def levantar(obra, cad):
    return lista.levantar(obra.p, obra.cat, cad)


def qtd(l, ident, origem=None):
    achados = [i for i in l.itens if i.peca == ident and (origem is None or i.origem == origem)]
    return sum(i.quantidade or 0 for i in achados)


def da_origem(l, origem):
    return [i for i in l.itens if i.origem == origem]


def test_protecoes_do_projeto_de_teste(obra, cad):
    casa(obra)
    l = levantar(obra, cad)
    protecoes = {i.peca: i.quantidade for i in l.itens if i.peca.startswith(("disjuntor:", "dr:"))}
    assert protecoes == {"disjuntor:1P:10A": 2, "disjuntor:1P:16A": 1, "disjuntor:2P:10A": 1, "disjuntor:2P:25A": 1,
                         "dr:25A:30mA:2P": 2}
    assert all(i.origem == "cálculo" for i in l.itens if i.peca.startswith(("disjuntor:", "dr:")))
    assert any("14 posições" in a and "12" in a for a in l.avisos), l.avisos


def test_cabos_sao_a_relacao_de_cabos_mais_a_sobra(obra, cad):
    casa(obra)
    r = cabos.relacao(obra.p, obra.cat)
    liquido = Counter()
    for x in r.trechos + r.alimentadores:
        liquido[f"cabo:{x.secao:g}:{x.funcao}:{x.cor}"] += x.metros
    l = levantar(obra, cad)
    itens = {i.peca: i for i in da_origem(l, "traçado") if i.peca.startswith("cabo:")}
    assert set(itens) == set(liquido)
    for ident, metros in liquido.items():
        assert itens[ident].quantidade == math.ceil(metros * 1.15 - 1e-9) and itens[ident].unidade == "m"
    assert sum(liquido.values()) == pytest.approx(sum(t.liquido for t in r.totais))
    assert len({i.peca for i in itens.values() if ":fase:" in i.peca and i.peca.startswith("cabo:2.5")}) == 2


def test_eletrodutos_por_diametro_com_sobra_e_os_outros_sem_diametro(obra, cad):
    casa(obra)
    medidor, padrao = (next(e for e in obra.p.elementos if e.tipo == t) for t in ("medidor", "padrao_entrada"))
    alim = obra.liga(padrao, medidor)
    l = levantar(obra, cad)
    circuitos = sum(ed.comprimento(obra.p, d) for d in obra.p.eletrodutos if d.tipo == "circuito")
    assert qtd(l, "eletroduto:20") == math.ceil(circuitos * 1.10 - 1e-9)
    (sem,) = [i for i in l.itens if "diâmetro não calculado" in i.descricao]
    assert sem.quantidade == math.ceil(ed.comprimento(obra.p, alim)) and sem.peca == "" and sem.grupo == "Eletrodutos"


def test_bucha_e_arruela_por_ponta_no_quadro_e_demais_regras_desligadas(obra, cad):
    casa(obra)
    quadro = next(e for e in obra.p.elementos if e.tipo == "quadro")
    pontas = sum((d.origem == quadro.id) + (d.destino == quadro.id) for d in obra.p.eletrodutos
                 if d.tipo == "circuito")
    l = levantar(obra, cad)
    assert pontas == 4 and qtd(l, "acess:bucha_arruela", "regra (critério de projeto)") == 4
    assert [i.peca for i in da_origem(l, "regra (critério de projeto)")] == ["acess:bucha_arruela"]
    regras = lista.config(obra.p)["regras"]
    for r in regras:
        if r["peca"] == "acess:bucha_arruela":
            r["fator"] = 2
        if r["peca"] == "acess:abracadeira":
            r["fator"] = 0.5
    lista.definir_config(obra.p, regras=regras)
    l = levantar(obra, cad)
    metros = sum(ed.comprimento(obra.p, d) for d in obra.p.eletrodutos if d.tipo == "circuito")
    assert qtd(l, "acess:bucha_arruela") == 8 and qtd(l, "acess:abracadeira") == math.ceil(metros * 0.5 - 1e-9)


@pytest.mark.parametrize("campos", [{"sobra_eletroduto": -0.1}, {"sobra_eletroduto": 2},
                                    {"regras": [{"peca": "x", "base": "por_metro_quadrado", "fator": 1}]},
                                    {"regras": [{"peca": "x", "base": "metro", "fator": -1}]},
                                    {"regras": [{"peca": "", "base": "metro", "fator": 1}]}])
def test_configuracao_invalida_e_recusada(obra, campos):
    with pytest.raises(ErroCadastro):
        lista.definir_config(obra.p, **campos)
    assert "materiais" not in obra.p.eletrica


def test_o_que_nao_e_calculado_sai_sem_quantidade(obra, cad):
    casa(obra)
    nao = da_origem(levantar(obra, cad), "não calculado")
    assert all(i.quantidade is None and i.peca == "" for i in nao)
    texto = " | ".join(i.descricao for i in nao)
    for trecho in ("condutores do ramal", "eletroduto do ramal", "disjuntor do ramal", "cabos de aterramento"):
        assert trecho in texto.lower(), trecho
    assert any("não calculado" in i.observacao and "63" in i.observacao for i in nao)


def test_dr_compartilhado_conta_uma_vez(obra, cad):
    casa(obra)
    for nome in ("C1", "C3"):
        el.alterar_circuito(obra.p, nome, grupo_dr="G1")
    drs = [i for i in levantar(obra, cad).itens if i.peca.startswith("dr:")]
    assert sum(i.quantidade for i in drs) == 1


def test_subquadro_leva_disjuntor_de_alimentador_e_entrada_sem_quadro_acima_nao(obra, cad):
    casa(obra)
    el.alterar_quadro(obra.p, "QD-1", comprimento=10.0)
    base = levantar(obra, cad)
    assert sum(i.quantidade for i in base.itens if i.peca.startswith("disjuntor:")) == 5   # origem não é listada
    assert qtd(base, "cabo:6:PE:verde-amarelo") + sum(
        i.quantidade for i in base.itens if i.peca.startswith("cabo:") and "alimentador" in i.observacao) > 0
    obra.quadro(8.0, 1.6, "QD-2")
    t = obra.lancar("tomada", 9.0, 0.2, "C9")
    el.alterar_circuito(obra.p, "C9", quadro="QD-2")
    el.alterar_quadro(obra.p, "QD-2", pai="QD-1", comprimento=8.0, fases=2)
    l = levantar(obra, cad)
    alimentadores = [i for i in l.itens if "alimentador" in i.observacao and i.peca.startswith("disjuntor:2P:")]
    assert alimentadores, [(i.peca, i.observacao) for i in l.itens if i.peca.startswith("disjuntor:")]


def test_alimentador_desenhado_entra_na_lista_com_cabo_e_eletroduto(obra, cad):
    casa(obra)
    antes = levantar(obra, cad)
    assert not any("alimentador" in i.observacao for i in antes.itens)
    medidor, quadro = (next(e for e in obra.p.elementos if e.tipo == t) for t in ("medidor", "quadro"))
    assert obra.liga(medidor, quadro).tipo == "alimentador"
    l = levantar(obra, cad)
    assert qtd(l, "cabo:25:neutro:azul-claro") > 0 and qtd(l, "eletroduto:40") > 0      # disjuntor de 63 A na medição
    assert any("medido no eletroduto" in i.observacao for i in l.itens)
    el.alterar_quadro(obra.p, "QD-1", comprimento=10.0)
    assert any("comprimento informado" in i.observacao for i in levantar(obra, cad).itens)


def test_circuito_sem_solucao_vira_linha_nao_definido(obra, cad):
    obra.sala()
    obra.quadro()
    t = obra.lancar("tomada", 2, 0.2, "C1", potencia=40000.0, tensao="127")
    l = levantar(obra, cad)
    nao = da_origem(l, "não definido")
    assert any("C1" in i.descricao for i in nao) and all(i.quantidade is None and i.peca == "" for i in nao)


def test_circuito_sem_eletroduto_fica_estimado_fora_do_total(obra, cad):
    obra.sala()
    obra.quadro()
    obra.lancar("tomada", 2, 0.2, "C1")
    l = levantar(obra, cad)
    assert da_origem(l, "estimado, fora do total")
    assert not [i for i in l.itens if i.peca.startswith("cabo:") and i.origem == "traçado"]


def test_dps_sem_quadro_com_dois_quadros_avisa(obra, cad):
    casa(obra)
    obra.quadro(8.0, 1.6, "QD-2")
    assert any("DPS" in a and "quadro" in a for a in levantar(obra, cad).avisos)
    dps = next(e for e in obra.p.elementos if e.tipo == "dps")
    dps.params = dict(dps.params, quadro="QD-1")
    assert not any(a.startswith("DPS") for a in levantar(obra, cad).avisos)


def test_projeto_vazio_e_calculo_impossivel_nao_quebram(obra, cad):
    vazia = levantar(obra, cad)
    assert vazia.itens == [] and vazia.total_com_preco == 0 and vazia.sem_preco == 0
    casa(obra)
    obra.p.eletrica["max_eletrodutos_caixa"] = 99               # configuração que o cálculo recusa
    l = levantar(obra, cad)
    assert any("Cálculo indisponível" in a for a in l.avisos)
    assert qtd(l, "caixa:4x2") == 13 and not [i for i in l.itens if i.peca.startswith(("cabo:", "disjuntor:"))]
    assert any("diâmetro não definido" in i.descricao for i in l.itens)


def test_totais_de_preco_sao_parciais(obra, cad):
    casa(obra)
    cad.salvar_peca(replace(cad.peca("caixa:4x2"), preco=2.0))
    l = levantar(obra, cad)
    assert l.total_com_preco == pytest.approx(26.0)
    com_quantidade = [i for i in l.itens if i.quantidade is not None
                      and i.origem in ("pontos", "traçado", "cálculo", "regra (critério de projeto)")]
    assert l.sem_preco == len(com_quantidade) - 1


def test_regras_e_sobras_ficam_no_projeto(tmp_path, obra, cad):
    from eletricabim.arquivos import ebim
    lista.definir_config(obra.p, sobra_eletroduto=0.2, tipo_eletroduto="rígido, PVC")
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert lista.config(lido)["sobra_eletroduto"] == 0.2 and lista.config(lido)["tipo_eletroduto"] == "rígido, PVC"
    el.definir_config(lido, temperatura=35.0)                    # os parâmetros elétricos não apagam os materiais
    assert lista.config(lido)["sobra_eletroduto"] == 0.2
