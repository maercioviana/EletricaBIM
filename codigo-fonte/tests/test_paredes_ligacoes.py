# SPDX-License-Identifier: GPL-3.0-or-later
"""Deslocar mantendo as ligações, vãos livres, alinhar e comprimento."""
import math

import pytest

from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


def tres_de_nove(obra):
    """Três ambientes de 9 m²: baixo, direita, cima, esquerda e as duas internas."""
    return [nova(obra, a, b) for a, b in (((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)), ((9.45, 3.15), (0, 3.15)),
                                          ((0, 3.15), (0, 0)), ((3.15, 0), (3.15, 3.15)), ((6.3, 0), (6.3, 3.15)))]


def areas(obra):
    salas = geo.ambientes(obra.p.paredes_do(obra.pav), [])
    return [round(s.area, 2) for s in sorted(salas, key=lambda s: s.centro[0])]


def pontas(w):
    return [(round(w.x1, 4), round(w.y1, 4)), (round(w.x2, 4), round(w.y2, 4))]


def lugar(e):
    return round(e.x, 4), round(e.y, 4)


def recusa(obra, fn, trecho):
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=trecho):
        doc.executar("x", fn)
    assert obra.p.para_dict() == antes


def test_vao_digitado_da_7_50_10_50_e_9_sem_mexer_no_que_nao_se_move(obra, catalogo):
    baixo, direita, cima, esquerda, d1, d2 = tres_de_nove(obra)
    assert areas(obra) == [9.0, 9.0, 9.0]
    fixos = [obra.lancar("tomada", 1.0, 0.2), obra.lancar("tomada", 5.0, 2.9)]
    junto = obra.lancar("tomada", 3.0, 1.5)                         # face esquerda da primeira interna
    porta = op.nova_abertura(obra.p, d1.id, "porta", 0.8, 0.9, 2.1, 0.0)
    outra = op.nova_abertura(obra.p, baixo.id, "porta", 3.9, 0.9, 2.1, 0.0)
    antes = [lugar(e) for e in fixos]
    vaos = paredes.vaos_livres(obra.p, d1.id)
    assert vaos[1][0] == pytest.approx(3.0) and vaos[-1][0] == pytest.approx(3.0)
    assert (vaos[1][1], vaos[-1][1]) == (esquerda.id, d2.id)
    paredes.deslocar(obra.p, catalogo, d1.id, 0.5)                  # d1 sobe: esquerda é o oeste
    assert areas(obra) == [7.5, 10.5, 9.0]
    assert pontas(obra.p.parede(d1.id)) == [(2.65, 0), (2.65, 3.15)]
    assert [lugar(obra.p.elemento(e.id)) for e in fixos] == antes
    assert obra.p.elemento(junto.id).x == pytest.approx(2.575)
    assert obra.p.abertura(porta.id).centro == pytest.approx(0.8)
    assert obra.p.abertura(outra.id).centro == pytest.approx(3.9)
    assert [pontas(obra.p.parede(w.id)) for w in (baixo, cima)] == [[(0, 0), (9.45, 0)], [(9.45, 3.15), (0, 3.15)]]


def test_deslocar_um_lado_do_retangulo_estica_os_vizinhos(obra, catalogo):
    baixo, direita, cima, esquerda = obra.sala(0, 0, 4, 3)
    porta = op.nova_abertura(obra.p, baixo.id, "porta", 1.0, 0.9, 2.1, 0.0)
    tomada = obra.lancar("tomada", 3.0, 2.8)
    na_movida = obra.lancar("tomada", 3.8, 1.5)
    antes = lugar(tomada)
    paredes.deslocar(obra.p, catalogo, direita.id, -1.0)            # direita sobe: negativo é o leste
    assert pontas(obra.p.parede(direita.id)) == [(5, 0), (5, 3)]
    assert pontas(obra.p.parede(baixo.id)) == [(0, 0), (5, 0)] and pontas(obra.p.parede(cima.id)) == [(5, 3), (0, 3)]
    assert lugar(obra.p.elemento(tomada.id)) == antes and obra.p.abertura(porta.id).centro == pytest.approx(1.0)
    assert obra.p.elemento(na_movida.id).x == pytest.approx(4.925) and areas(obra) == [round(4.85 * 2.85, 2)]


def test_vizinha_inclinada_estica_no_proprio_alinhamento(obra, catalogo):
    base, topo = nova(obra, (0, 0), (4, 0)), nova(obra, (4, 0), (6, 2))
    paredes.deslocar(obra.p, catalogo, base.id, 1.0)                # sobe 1 m
    assert pontas(obra.p.parede(base.id)) == [(0, 1), (5, 1)]
    assert pontas(obra.p.parede(topo.id)) == [(5, 1), (6, 2)]


def test_item_da_parede_deslocada_vai_junto_sem_escorregar(obra, catalogo):
    inclinada, base = nova(obra, (0, 0), (2, 2)), nova(obra, (0, 0), (6, 0))
    topo = nova(obra, (2, 2), (6, 2))
    e = obra.lancar("tomada", 4.0, 2.2)
    paredes.deslocar(obra.p, catalogo, topo.id, 1.0)
    assert pontas(obra.p.parede(topo.id)) == [(3, 3), (6, 3)]
    assert lugar(obra.p.elemento(e.id)) == (4.0, 3.075)


@pytest.mark.parametrize("distancia, trecho", [(-6.5, "curta|invert"), (3.5, "curta|invert")])
def test_deslocar_alem_do_fim_e_recusado(obra, catalogo, distancia, trecho):
    w = tres_de_nove(obra)
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, w[4].id, distancia), "fim|" + trecho)


def test_ponta_em_t_nao_passa_do_fim_da_atravessada(obra, catalogo):
    nova(obra, (0, 0), (4, 0))
    ramo = nova(obra, (2, 0), (2, 3))
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, ramo.id, -2.5), "fim")
    paredes.deslocar(obra.p, catalogo, ramo.id, -1.5)
    assert pontas(obra.p.parede(ramo.id)) == [(3.5, 0), (3.5, 3)]


def test_trecho_alinhado_encostado_impede_abrir_degrau(obra, catalogo):
    a, _ = nova(obra, (0, 0), (4, 0)), nova(obra, (4, 0), (8, 0))
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, a.id, 1.0), "alinhad")


@pytest.mark.parametrize("camada", ["Paredes", "Esquadrias", "Elétrica"])
def test_camada_travada_em_algo_que_mudaria_recusa_tudo(obra, catalogo, camada):
    w = tres_de_nove(obra)
    op.nova_abertura(obra.p, w[4].id, "porta", 0.8, 0.9, 2.1, 0.0)
    obra.lancar("tomada", 3.0, 1.5)
    obra.p.camada(camada).travada = True
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, w[4].id, 0.5), "travada")


def test_vizinha_travada_recusa(obra, catalogo):
    lados = obra.sala(0, 0, 4, 3)
    op.nova_camada(obra.p, "Fixa")
    obra.p.parede(lados[0].id).camada = "Fixa"
    obra.p.camada("Fixa").travada = True
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, lados[1].id, -1.0), "travada")


@pytest.mark.parametrize("pontos_da_parede", [((3, 0), (3, 3)), ((3, 3), (3, 0))])
def test_vaos_livres_nao_dependem_do_sentido_e_ignoram_quem_nao_fica_de_frente(obra, pontos_da_parede):
    w = nova(obra, *pontos_da_parede)
    oeste, leste = nova(obra, (0, 0), (0, 3)), nova(obra, (5, 1), (5, 2), espessura=0.25)
    nova(obra, (4, 5), (4, 8))                                      # não fica de frente
    nova(obra, (0, 1), (2, 1))                                      # não é paralela
    vaos = paredes.vaos_livres(obra.p, w.id)
    achados = {v[1]: round(v[0], 3) for v in vaos.values()}
    assert achados == {oeste.id: 2.85, leste.id: 1.8}
    lado_oeste = 1 if pontos_da_parede[0] == (3, 0) else -1
    assert vaos[lado_oeste][1] == oeste.id


def test_sem_paralela_de_um_lado(obra):
    w = nova(obra, (0, 0), (4, 0))
    assert paredes.vaos_livres(obra.p, w.id) == {1: None, -1: None}


@pytest.mark.parametrize("clique, esperado_y", [((1.0, 2.08), 2.925), ((1.0, 1.92), 3.075), ((1.0, 2.0), 3.0)])
def test_alinhar_face_ou_eixo_com_a_referencia(obra, catalogo, clique, esperado_y):
    w = nova(obra, (0, 2), (4, 2))
    paredes.alinhar(obra.p, catalogo, w.id, (6, 3), (9, 3), clique)
    assert obra.p.parede(w.id).y1 == pytest.approx(esperado_y)


def test_alinhar_so_entre_paralelas(obra, catalogo):
    w = nova(obra, (0, 2), (4, 2))
    recusa(obra, lambda p: paredes.alinhar(p, catalogo, w.id, (6, 3), (9, 4), (1, 2)), "paralel")


def test_comprimento_do_retangulo_leva_o_lado_vizinho(obra, catalogo):
    baixo, direita, cima, esquerda = obra.sala(0, 0, 4, 3)
    paredes.mudar_comprimento(obra.p, catalogo, baixo.id, 5.0)
    assert pontas(obra.p.parede(baixo.id)) == [(0, 0), (5, 0)] and pontas(obra.p.parede(direita.id)) == [(5, 0), (5, 3)]
    assert pontas(obra.p.parede(cima.id)) == [(5, 3), (0, 3)]
    paredes.mudar_comprimento(obra.p, catalogo, baixo.id, 6.0, 0)
    assert pontas(obra.p.parede(baixo.id)) == [(-1, 0), (5, 0)]
    assert pontas(obra.p.parede(esquerda.id)) == [(-1, 3), (-1, 0)]


def test_comprimento_de_ponta_livre(obra, catalogo):
    w = nova(obra, (0, 0), (4, 0))
    e = obra.lancar("tomada", 2.0, 0.2)
    paredes.mudar_comprimento(obra.p, catalogo, w.id, 6.0, 0)
    assert pontas(obra.p.parede(w.id)) == [(-2, 0), (4, 0)] and lugar(obra.p.elemento(e.id)) == (2.0, 0.075)
    recusa(obra, lambda p: paredes.mudar_comprimento(p, catalogo, w.id, 1.5), "tomada")


@pytest.mark.parametrize("valor", [0.0, -2.0, float("nan"), float("inf"), 1e9])
def test_comprimento_impossivel_e_recusado(obra, catalogo, valor):
    w = nova(obra, (0, 0), (4, 0))
    recusa(obra, lambda p: paredes.mudar_comprimento(p, catalogo, w.id, valor), "omprimento|curta")


def test_ponta_em_t_nao_muda_de_comprimento_sozinha(obra, catalogo):
    nova(obra, (0, 0), (4, 0))
    ramo = nova(obra, (2, 0), (2, 3))
    recusa(obra, lambda p: paredes.mudar_comprimento(p, catalogo, ramo.id, 2.0, 0), "meio")


def test_eletrodutos_acompanham_os_pontos_movidos(obra, catalogo):
    lados = obra.sala(0, 0, 4, 3)
    obra.quadro(0.2, 1.5)
    tomada = obra.lancar("tomada", 3.8, 1.5, "C1")
    obra.lancar("caixa_passagem", 2.0, 1.5)
    ed.lancar_automatico(obra.p, catalogo)
    d = next(d for d in obra.p.eletrodutos if tomada.id in (d.origem, d.destino))
    antes = ed.comprimento(obra.p, d)
    paredes.deslocar(obra.p, catalogo, lados[1].id, -1.0)
    d = obra.p.eletroduto(d.id)
    fim = ed.pontos(obra.p, d)[-1 if d.destino == tomada.id else 0]
    assert math.dist(fim[:2], (4.925, 1.5)) < 1e-6 and ed.comprimento(obra.p, d) > antes + 0.5


@pytest.mark.parametrize("valor", [0.0, float("nan"), 500.0])
def test_distancia_impossivel_e_recusada(obra, catalogo, valor):
    w = nova(obra, (0, 0), (4, 0))
    recusa(obra, lambda p: paredes.deslocar(p, catalogo, w.id, valor), "istância")
