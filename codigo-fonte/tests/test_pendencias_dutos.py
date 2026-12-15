# SPDX-License-Identifier: GPL-3.0-or-later
"""Pendências de eletrodutos, traçado e lançamento (itens E1 a E19 de docs/plano-0.2.0a16-pendencias.md)."""
import math

import pytest

from eletricabim.calculo import fiacao
from eletricabim.calculo.circuitos import Config, ErroCalculo
from eletricabim.desenho import planta
from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes, regras, vagas
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def sala(obra):
    s, l, n, o = obra.sala(0, 0, 6, 4)
    return s, l, n, o


def avisos(obra, codigo):
    return [a for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if a.codigo == codigo]


# E2 e E3: trechos antigos (em segmentos) acompanham o quadro e as diferenças pequenas
def test_e2_mudar_a_altura_do_quadro_leva_o_vertice_que_estava_no_topo_dele(obra):
    sala(obra)
    qd, luz = obra.quadro(0.2, 2.0), obra.lancar("luz_teto", 3, 2, "C1")
    topo = ed.z_do_ponto(obra.p, qd)
    d = ed.trecho_antigo(obra.p, obra.cat, qd.id, luz.id, [(2.0, qd.y, topo), (3.0, 2.0, topo)])
    op.alterar_params(obra.p, obra.cat, [qd.id], {"altura_q": float(qd.params.get("altura_q", 0.5)) + 0.4})
    assert d.vertices[0][2] == pytest.approx(ed.z_do_ponto(obra.p, qd))


def test_e3_diferenca_de_altura_pequena_nao_deixa_o_trecho_inclinado(obra):
    s, *_ = sala(obra)
    a, b = obra.lancar("tomada", 1.0, 0.15, "C1", altura=0.30), obra.lancar("tomada", 3.0, 0.15, "C1", altura=0.30)
    d = ed.trecho_antigo(obra.p, obra.cat, a.id, b.id)
    assert d.vertices == []
    op.alterar_params(obra.p, obra.cat, [b.id], {"altura": 0.33})
    q = ed.pontos(obra.p, d)
    for u, v in zip(q, q[1:]):
        assert math.dist(u[:2], v[:2]) < 1e-6 or abs(u[2] - v[2]) < 1e-6, q          # só em pé ou deitado


# E5: um ponto que muda de parede não deixa um trecho «pela parede» impossível
def test_e5_ponto_levado_para_outra_parede_passa_o_trecho_para_a_laje_se_puder(obra):
    sala(obra)
    chave = obra.lancar("interruptor", 1.0, 0.15)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    t = obra.lancar("tomada", 2.5, 0.15, "C1")
    obra.liga(obra.quadro(0.15, 3.0), luz, "C1")
    d1 = obra.liga(luz, t, "C1")
    d1.via = "parede"                                   # como num projeto em que o trecho corria pela parede
    op.mover(obra.p, obra.cat, [t.id], 3.0, 2.0)        # a tomada vai para a parede leste
    assert obra.p.eletroduto(d1.id).via == "laje"
    assert not [x for x in regras.problemas(obra.p, obra.cat, d1) if x.codigo == "parede-proibida"] and chave


def test_e5_sem_ponto_de_teto_numa_ponta_o_trecho_fica_e_avisa(obra):
    sala(obra)
    a, b = obra.lancar("tomada", 1.0, 0.15, "C1"), obra.lancar("tomada", 2.5, 0.15, "C1")
    d = obra.liga(a, b, "C1")
    assert d.via == "parede"
    op.mover(obra.p, obra.cat, [b.id], 3.4, 2.0)
    assert d.via == "parede" and [x for x in regras.problemas(obra.p, obra.cat, d) if x.codigo == "parede-proibida"]


# E6: o aviso de trecho longo aponta os eletrodutos
def test_e6_aviso_de_trecho_longo_diz_quais(obra):
    obra.sala(0, 0, 30, 4)
    d = obra.liga(obra.quadro(0.2, 2.0), obra.lancar("luz_teto", 28, 2, "C1"), "C1")
    (a,) = avisos(obra, "trecho-longo")
    assert a.itens == (d.id,) and d.id in a.texto


# E7: um trecho sem comprimento em planta ainda se seleciona
def test_e7_trecho_vertical_se_escolhe_no_segundo_clique(obra):
    sala(obra)
    chave = obra.lancar("interruptor", 2.0, 0.15)
    t = obra.lancar("tomada", 2.0, 0.15, "C1", altura=0.30)
    obra.p.comandos.clear()
    d = ed.novo_eletroduto(obra.p, obra.cat, chave.id, t.id, "C1") if el.circuito(obra.p, "C1") else None
    assert d is not None and ed.comprimento_horizontal(obra.p, d) < 1e-6
    onde = planta.centro_simbolo(obra.cat, t, planta.tamanho_simbolo(50))
    primeiro = planta.escolher(obra.p, obra.cat, obra.pav, onde, 0.05, 50)
    assert primeiro in (chave.id, t.id)
    assert planta.escolher(obra.p, obra.cat, obra.pav, onde, 0.05, 50, depois_de=primeiro) == d.id


# E8: o arco pela parede continua do lado de fora da face quando um ponto passa o vizinho
def test_e8_arco_pela_parede_nao_vira_para_dentro_da_parede(obra):
    s, *_ = sala(obra)
    a, b = obra.lancar("tomada", 1.0, 0.15, "C1"), obra.lancar("tomada", 3.0, 0.15, "C1")
    d = obra.liga(a, b, "C1")

    def sobra():
        return min(y for _, y in ed.pontos_em_planta(obra.p, d)) - a.y      # negativo: entrou na parede
    assert sobra() >= -1e-6
    op.mover(obra.p, obra.cat, [b.id], -2.6, 0.0)                           # passa para o outro lado de a
    assert sobra() >= -1e-6, sobra()


# E10, E11, E12
def test_e10_arandela_nao_aceita_trecho_de_dados(obra):
    sala(obra)
    ar = obra.lancar("arandela", 1.0, 0.15, "C1")
    dado = next(e["id"] for e in obra.cat.elementos if e["categoria"] == "Dados")
    outro = obra.lancar(dado, 3.0, 0.15)
    with pytest.raises(op.ErroOperacao, match="arandela"):
        ed.novo_eletroduto(obra.p, obra.cat, ar.id, outro.id)
    assert obra.p.eletrodutos == []


@pytest.mark.parametrize("campo, valor", [("penalidade_cruzamento", -1.0), ("penalidade_cruzamento", float("nan")),
                                          ("penalidade_cruzamento", 1e9), ("limite_desequilibrio", -5.0),
                                          ("max_eletrodutos_caixa", 0)])
def test_e11_parametros_impossiveis_sao_recusados(campo, valor):
    with pytest.raises(ErroCalculo):
        Config(**{campo: valor})


def test_e12_circuito_removido_nao_e_chamado_de_trecho_antigo(obra):
    sala(obra)
    d = obra.liga(obra.quadro(0.2, 2.0), obra.lancar("luz_teto", 3, 2, "C1"), "C1")
    el.remover_circuito(obra.p, "C1")
    textos = [a.texto for a in fiacao.calcular_fiacao(obra.p, obra.cat).avisos if d.id in a.itens]
    assert textos and all("circuito dele foi removido" in t for t in textos if "trecho antigo" in t), textos


# E13: lacunas de teste das regras
def test_e13_janela_na_parte_vertical_impede_o_trecho_pela_parede(obra):
    s, *_ = sala(obra)
    baixa = obra.lancar("tomada", 1.0, 0.15, "C1", altura=0.30)
    alta = obra.lancar("tomada", 3.0, 0.15, "C1", altura=2.20)
    assert regras.trecho_parede(obra.p, obra.cat, baixa, alta) is not None
    op.nova_abertura(obra.p, s.id, "janela", 1.0, 0.8, 1.0, 1.0)             # sobre a tomada baixa
    assert regras.trecho_parede(obra.p, obra.cat, baixa, alta) == pytest.approx(0.30)
    op.nova_abertura(obra.p, s.id, "janela", 3.0, 0.8, 1.0, 1.0)             # e sob a alta: não há altura livre
    assert regras.trecho_parede(obra.p, obra.cat, baixa, alta) is None


def test_e13_medidor_e_quadro_de_costas_na_mesma_parede(obra):
    (w,) = obra.paredes(((0, 0), (4, 0)))
    medidor = obra.lancar("medidor", 1.0, -0.15)
    qd = obra.quadro(1.1, 0.15)
    longe = obra.quadro(3.0, 0.15, nome="QD-2")
    assert regras.atraves_da_parede(obra.p, medidor, qd) and not regras.atraves_da_parede(obra.p, medidor, longe)


def test_e13_trecho_marcado_nao_conta_como_ligacao_feita(obra):
    sala(obra)
    qd, luz = obra.quadro(0.2, 2.0), obra.lancar("luz_teto", 3, 2, "C1")
    ed.trecho_antigo(obra.p, obra.cat, qd.id, luz.id)
    ed.lancar_automatico(obra.p, obra.cat)
    assert [d for d in obra.p.eletrodutos if d.automatico and {d.origem, d.destino} == {qd.id, luz.id}]


def test_e13_so_paredes_do_pavimento_contam_para_o_trecho(obra):
    sala(obra)
    obra.p.pavimentos.append(type(obra.p.pavimentos[0])("pv2", "Superior", 3.0))
    outra = op.nova_parede(obra.p, "pv2", (0, 0), (6, 0))
    a, b = obra.lancar("tomada", 1.0, 0.15, "C1"), obra.lancar("tomada", 3.0, 0.15, "C1")
    assert outra.id not in (a.parede, b.parede) and regras.trecho_parede(obra.p, obra.cat, a, b) is not None


# E14: a curva chega ao símbolo, não ao lado dele
@pytest.mark.parametrize("tipo", ["interruptor", "tomada", "arandela"])
def test_e14_na_planta_o_eletroduto_chega_ao_simbolo(obra, tipo):
    sala(obra)
    ponto = obra.lancar(tipo, 3.0, 0.15, None if tipo == "interruptor" else "C1")
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    d = obra.liga(luz, ponto, "C1")
    tam = planta.tamanho_simbolo(50)
    (t,) = [x for x in planta.cena(obra.p, obra.cat, obra.pav, 50, "baixo") if x.item == d.id and x.tipo == "linha"]
    alvo = planta.centro_simbolo(obra.cat, ponto, tam)
    perto = min(math.dist(t.pontos[0], alvo), math.dist(t.pontos[-1], alvo))
    assert perto == pytest.approx(planta._raio(obra.cat, ponto, tam), abs=0.01)      # até a borda dos redondos


# E15 e E16: o aviso de caixa cheia vale também para trechos manuais, e não se repete no painel
def cheia_so_de_manuais(obra):
    obra.sala(0, 0, 8, 4)
    obra.quadro(fases="Trifásico")
    caixa = obra.lancar("caixa_passagem", 4, 2)
    for k in range(7):
        obra.liga(caixa, obra.lancar("tomada", 0.6 + k, 0.2, f"C{k + 1}"))
    return caixa


def test_e15_caixa_lotada_so_com_manuais_aparece_no_retorno_do_lancamento(obra):
    caixa = cheia_so_de_manuais(obra)
    qd = next(e for e in obra.p.elementos if e.tipo == "quadro")
    for d in list(obra.p.eletrodutos):
        obra.liga(qd, caixa, d.circuito)                       # tudo ligado à mão: nada para o automático
    retorno = ed.lancar_automatico(obra.p, obra.cat)["avisos"]
    assert any(f"({caixa.id})" in a and "acima do limite" in a for a in retorno), retorno


# E17 e E18: a caixa pedida no teto fica no teto, octogonal
def test_e17_caixa_de_teto_perto_da_parede_nao_gruda_nela(obra):
    sala(obra)
    e = obra.lancar("caixa_passagem", 3.0, 0.4, local="teto")
    assert e.parede is None and (e.x, e.y) == (3.0, 0.4) and regras.papel(obra.p, obra.cat, e) == "passagem_teto"
    assert e.params["altura"] == pytest.approx(2.8)
    de_parede = obra.lancar("caixa_passagem", 2.0, 0.4)                     # sem pedir, perto da parede: de parede
    assert de_parede.parede is not None
    op.mover(obra.p, obra.cat, [e.id], 0.1, 0.0)
    assert obra.p.elemento(e.id).parede is None


def test_e18_caixa_lancada_no_teto_nasce_octogonal(obra):
    sala(obra)
    assert obra.lancar("caixa_passagem", 3.0, 2.0).params["modelo"] == "Octogonal 4x4"
    assert obra.lancar("caixa_passagem", 3.0, 0.3, local="teto").params["modelo"] == "Octogonal 4x4"
    assert obra.lancar("caixa_passagem", 1.0, 2.0, modelo="4x4").params["modelo"] == "4x4"
    assert obra.lancar("caixa_passagem", 2.0, 0.15).params["modelo"] == "4x2"       # de parede: como era
