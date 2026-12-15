# SPDX-License-Identifier: GPL-3.0-or-later
"""«Dividir caixa»: a pessoa diz onde entra a caixa nova e quais eletrodutos passam para ela."""
import itertools

import pytest

from eletricabim.calculo import fiacao
from eletricabim.calculo.do_projeto import calcular_projeto
from eletricabim.modelo import dividir_caixa as dc
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import regras, vagas
from eletricabim.modelo.documento import Documento
from eletricabim.modelo.projeto import Projeto
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def cheia(obra):
    """Sala 4 × 4 com uma luz só e sete circuitos de tomada: tudo desce da luz."""
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0, fases="Trifásico")
    luz = obra.lancar("luz_teto", 2, 2, "C1")
    for k in range(2, 9):
        obra.lancar("tomada", 0.4 * k, 3.8, f"C{k}")
    ed.lancar_automatico(obra.p, obra.cat)
    return luz


def conferir_sadio(obra):
    r = calcular_projeto(obra.p, obra.cat)
    f = fiacao.calcular_fiacao(obra.p, obra.cat, r.circuitos)
    assert all(c.ligado for c in f.continuidade.values()), {k: c.soltos for k, c in f.continuidade.items()}
    assert not [a for a in f.avisos if a.codigo in ("anel", "segunda-saida", "trecho-sem-pe")]
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    saidas = [d.circuito for d in obra.p.eletrodutos if qd.id in (d.origem, d.destino)]
    assert len(saidas) == len(set(saidas)), saidas
    for d in obra.p.eletrodutos:
        assert not [x for x in regras.problemas(obra.p, obra.cat, d) if x.recusa], d.id


def outro(d, ident):
    return d.destino if d.origem == ident else d.origem


def test_as_caixas_acima_do_limite_da_mais_cheia_para_a_menos(obra):
    luz = cheia(obra)
    assert dc.cheias(obra.p, obra.cat) == [luz.id]
    obra.p.eletrica["max_eletrodutos_caixa"] = 16
    assert dc.cheias(obra.p, obra.cat) == []


def test_a_lista_mostra_cada_eletroduto_e_para_onde_vai(obra):
    luz = cheia(obra)
    lista = dc.ligacoes(obra.p, obra.cat, luz.id)
    assert len(lista) == vagas.entradas(obra.p)[luz.id] and len({x.duto for x in lista}) == len(lista)
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    for x in lista:
        d = obra.p.eletroduto(x.duto)
        assert x.circuito == d.circuito and x.outro == outro(d, luz.id) and x.outro in x.texto and x.circuito in x.texto
    assert any(x.outro == qd.id and "Quadro" in x.texto for x in lista)


def test_dividir_leva_os_escolhidos_cria_caixa_nunca_luz(obra):
    luz = cheia(obra)
    lista = dc.ligacoes(obra.p, obra.cat, luz.id)
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    escolhidos = [x.duto for x in lista if x.outro != qd.id][:4]
    antes = {e.id for e in obra.p.elementos}
    previsto = dc.previsao(obra.p, obra.cat, luz.id, escolhidos)
    nova = dc.aplicar(obra.p, obra.cat, luz.id, (2.0, 3.0), escolhidos)
    caixa = obra.p.elemento(nova)
    assert {e.id for e in obra.p.elementos} == antes | {nova}                  # só a caixa que a pessoa pediu
    assert caixa.tipo == "caixa_passagem" and caixa.parede is None and (caixa.x, caixa.y) == (2.0, 3.0)
    assert (caixa.params["local"], caixa.params["modelo"], caixa.automatico) == ("teto", "Octogonal 4x4", False)
    assert caixa.params["altura"] == pytest.approx(2.8)
    for ident in escolhidos:
        d = obra.p.eletroduto(ident)
        assert nova in (d.origem, d.destino) and luz.id not in (d.origem, d.destino) and not d.automatico
    ligacao = [d for d in obra.p.eletrodutos if {d.origem, d.destino} == {luz.id, nova}]
    assert sorted(d.circuito for d in ligacao) == sorted(previsto.ligacoes) and not any(d.automatico for d in ligacao)
    n = vagas.entradas(obra.p)
    assert (n[luz.id], n[nova]) == (previsto.na_cheia, previsto.na_nova)
    conferir_sadio(obra)


def test_circuito_que_passa_inteiro_nao_ganha_ligacao_e_o_da_propria_luz_ganha(obra):
    luz = cheia(obra)
    lista = dc.ligacoes(obra.p, obra.cat, luz.id)
    por_circuito = {c: [x.duto for x in lista if x.circuito == c] for c in {x.circuito for x in lista}}
    um = next(c for c in sorted(por_circuito) if c != "C1")
    assert dc.previsao(obra.p, obra.cat, luz.id, por_circuito[um]).ligacoes == []          # vai inteiro
    assert dc.previsao(obra.p, obra.cat, luz.id, por_circuito[um][:1]).ligacoes == [um]    # fica dividido
    assert dc.previsao(obra.p, obra.cat, luz.id, por_circuito["C1"]).ligacoes == ["C1"]    # a luz é do C1
    dc.aplicar(obra.p, obra.cat, luz.id, (2.0, 3.0), por_circuito["C1"])
    conferir_sadio(obra)


def test_qualquer_escolha_mantem_a_continuidade_e_uma_saida_por_circuito(catalogo):
    base = Obra(Projeto.novo(), catalogo)
    luz = cheia(base)
    lista = [x.duto for x in dc.ligacoes(base.p, base.cat, luz.id)]
    foto = base.p.para_dict()
    escolhas = [[d] for d in lista] + [list(c) for c in itertools.combinations(lista[:6], 3)] + [lista]
    feitas = 0
    for escolha in escolhas:
        base.p.aplicar_dict(foto)
        try:
            dc.aplicar(base.p, base.cat, luz.id, (2.0, 3.0), escolha)
        except op.ErroOperacao:
            continue
        conferir_sadio(base)
        feitas += 1
    assert feitas >= len(escolhas) - 2, (feitas, len(escolhas))


def test_lancar_de_novo_nao_desfaz_a_escolha(obra):
    luz = cheia(obra)
    escolhidos = [x.duto for x in dc.ligacoes(obra.p, obra.cat, luz.id)][:4]
    nova = dc.aplicar(obra.p, obra.cat, luz.id, (2.0, 3.0), escolhidos)

    def manuais():
        return sorted((d.id, d.origem, d.destino, d.circuito, str(d.curva))
                      for d in obra.p.eletrodutos if not d.automatico)
    antes = manuais()
    ed.lancar_automatico(obra.p, obra.cat)
    assert manuais() == antes and obra.p.elemento(nova) is not None
    conferir_sadio(obra)


def test_um_desfazer_volta_tudo(obra):
    luz = cheia(obra)
    doc = Documento(obra.p)
    foto = obra.p.para_dict()
    escolhidos = [x.duto for x in dc.ligacoes(obra.p, obra.cat, luz.id)][:3]
    doc.executar("Dividir caixa", lambda p: dc.aplicar(p, obra.cat, luz.id, (2.0, 3.0), escolhidos))
    doc.desfazer()
    assert doc.projeto.para_dict() == foto


def test_eletroduto_que_as_regras_nao_deixam_levar_e_recusado_com_o_motivo(obra):
    """Descida para tomada de outro cômodo: a caixa nova do lado de lá não pode recebê-la."""
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))
    obra.quadro(0.2, 2.0)
    a = obra.lancar("luz_teto", 2, 2, "C1")
    t = obra.lancar("tomada", 2.0, 3.8, "C1")
    ed.lancar_automatico(obra.p, obra.cat)
    descida = next(x.duto for x in dc.ligacoes(obra.p, obra.cat, a.id) if x.outro == t.id)
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=descida):
        dc.aplicar(obra.p, obra.cat, a.id, (6.0, 2.0), [descida])
    assert obra.p.para_dict() == antes


def test_caixa_cheia_que_ja_e_caixa_passa_o_modelo(obra):
    obra.sala(0, 0, 4, 4)
    obra.quadro(0.2, 2.0, fases="Trifásico")
    caixa = obra.lancar("caixa_passagem", 2, 2, modelo="4x4")
    for k in range(1, 5):
        obra.lancar("tomada", 0.6 * k, 3.8, f"C{k}")
    ed.lancar_automatico(obra.p, obra.cat)
    nova = dc.aplicar(obra.p, obra.cat, caixa.id, (3.0, 2.5), [dc.ligacoes(obra.p, obra.cat, caixa.id)[0].duto])
    assert obra.p.elemento(nova).params["modelo"] == "4x4"


def test_perto_da_parede_a_caixa_nova_continua_de_teto(obra):
    luz = cheia(obra)
    nova = dc.aplicar(obra.p, obra.cat, luz.id, (2.0, 3.7), [dc.ligacoes(obra.p, obra.cat, luz.id)[0].duto])
    e = obra.p.elemento(nova)
    assert e.parede is None and (e.x, e.y) == (2.0, 3.7) and regras.papel(obra.p, obra.cat, e) == "passagem_teto"


@pytest.mark.parametrize("onde, escolha, parte", [
    ((2.0, 2.0), 1, "mesmo lugar"), ((2.0, 3.0), 0, "ao menos um"), ((2.0, 3.0), -1, "não chega")])
def test_pedidos_impossiveis(obra, onde, escolha, parte):
    luz = cheia(obra)
    lista = [x.duto for x in dc.ligacoes(obra.p, obra.cat, luz.id)]
    ids = lista[:1] if escolha == 1 else [] if escolha == 0 else ["d999"]
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=parte):
        dc.aplicar(obra.p, obra.cat, luz.id, onde, ids)
    assert obra.p.para_dict() == antes


def test_so_se_divide_caixa_ou_ponto_de_teto(obra):
    cheia(obra)
    tomada = next(e for e in obra.p.elementos if e.tipo == "tomada")
    with pytest.raises(op.ErroOperacao, match="teto"):
        dc.aplicar(obra.p, obra.cat, tomada.id, (2.0, 3.0), ["d1"])
    assert not dc.pode_dividir(obra.p, obra.cat, tomada.id)


def test_camada_travada_recusa(obra):
    luz = cheia(obra)
    obra.p.camada("Eletrodutos").travada = True
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match="travada"):
        dc.aplicar(obra.p, obra.cat, luz.id, (2.0, 3.0), [dc.ligacoes(obra.p, obra.cat, luz.id)[0].duto])
    assert obra.p.para_dict() == antes
