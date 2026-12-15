# SPDX-License-Identifier: GPL-3.0-or-later
"""Dividir, aparar/estender e unir."""
import pytest

from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes, regras
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


def pontas(p, ident):
    w = p.parede(ident)
    return sorted([(round(w.x1, 4), round(w.y1, 4)), (round(w.x2, 4), round(w.y2, 4))])


def no_mundo(p, item):
    """Lugar na planta de uma porta, janela ou ponto."""
    if item.id.startswith("a"):
        ab = p.abertura(item.id)
        w = p.parede(ab.parede)
        ux, uy, _ = geo.eixo(w)
        return round(w.x1 + ux * ab.centro, 4), round(w.y1 + uy * ab.centro, 4)
    e = p.elemento(item.id)
    return round(e.x, 4), round(e.y, 4)


def areas(obra):
    return sorted(round(s.area, 2) for s in geo.ambientes(obra.p.paredes_do(obra.pav), []))


def recusa(obra, fn, *trechos):
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao) as erro:
        doc.executar("x", fn)
    assert obra.p.para_dict() == antes
    for t in trechos:
        assert t in str(erro.value), str(erro.value)


# -- dividir -------------------------------------------------------------------

def cena_divisao(obra):
    w = nova(obra, (0, 0), (8, 0), tipo="tp15")
    itens = [op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0),
             op.nova_abertura(obra.p, w.id, "janela", 6.5, 1.2, 1.0, 1.1),
             obra.lancar("tomada", 3.0, 0.2, "C1"), obra.lancar("tomada", 5.0, 0.2, "C1")]
    return w, itens


def test_dividir_leva_cada_coisa_ao_seu_pedaco_no_mesmo_lugar(obra, catalogo):
    w, itens = cena_divisao(obra)
    lugares = [no_mundo(obra.p, i) for i in itens]
    um, dois = paredes.dividir(obra.p, catalogo, w.id, (4.0, 0.3))
    assert um == w.id and pontas(obra.p, um) == [(0, 0), (4, 0)] and pontas(obra.p, dois) == [(4, 0), (8, 0)]
    assert obra.p.parede(dois).tipo == "tp15" and obra.p.parede(dois).camada == "Paredes"
    assert [no_mundo(obra.p, i) for i in itens] == lugares
    assert [obra.p.item(i.id).parede for i in itens] == [um, dois, um, dois]


def test_eletroduto_pela_parede_nao_muda_ao_dividir_e_unir(obra, catalogo):
    w, itens = cena_divisao(obra)
    t1, t2 = itens[2], itens[3]
    d = obra.liga(t1, t2, "C1")
    assert d.via == "parede"
    medida, avisos = ed.comprimento(obra.p, d), regras.problemas(obra.p, catalogo, d)
    um, dois = paredes.dividir(obra.p, catalogo, w.id, (4.0, 0.0))
    d = obra.p.eletroduto(d.id)
    assert ed.comprimento(obra.p, d) == pytest.approx(medida) and regras.problemas(obra.p, catalogo, d) == avisos
    assert paredes.unir(obra.p, catalogo, um, (1.0, 0.0), dois, (7.0, 0.0)) == um
    d = obra.p.eletroduto(d.id)
    assert ed.comprimento(obra.p, d) == pytest.approx(medida) and regras.problemas(obra.p, catalogo, d) == avisos


@pytest.mark.parametrize("x, trecho", [(1.7, "a"), (0.02, "ponta"), (7.98, "ponta"), (9.0, "ponta")])
def test_divisao_impossivel_e_recusada(obra, catalogo, x, trecho):
    w, itens = cena_divisao(obra)
    recusa(obra, lambda p: paredes.dividir(p, catalogo, w.id, (x, 0.0)), itens[0].id if trecho == "a" else trecho)


def test_dividir_com_porta_em_camada_travada_recusa_tudo(obra, catalogo):
    w, _ = cena_divisao(obra)
    obra.p.camada("Esquadrias").travada = True
    recusa(obra, lambda p: paredes.dividir(p, catalogo, w.id, (4.0, 0.0)), "travada")


# -- aparar e estender ---------------------------------------------------------

@pytest.mark.parametrize("clique, esperado", [((1.0, 0.0), [(0, 0), (5, 0)]), ((7.0, 0.0), [(5, 0), (8, 0)])])
def test_aparar_mantem_o_lado_clicado(obra, catalogo, clique, esperado):
    w, ref = nova(obra, (0, 0), (8, 0)), nova(obra, (5, -1), (5, 3))
    paredes.aparar_estender(obra.p, catalogo, ref.id, w.id, clique)
    assert pontas(obra.p, w.id) == esperado


@pytest.mark.parametrize("invertida", [False, True])
def test_estender_fecha_o_t_e_aparece_o_ambiente(obra, catalogo, invertida):
    nova(obra, (0, 0), (0, 3)), nova(obra, (0, 3), (4, 3)), nova(obra, (4, 3), (4, 0))
    base = nova(obra, (4, 0), (1, 0)) if invertida else nova(obra, (1, 0), (4, 0))
    assert areas(obra) == []
    paredes.aparar_estender(obra.p, catalogo, obra.p.paredes[0].id, base.id, (2.0, 0.0))
    assert pontas(obra.p, base.id) == [(0, 0), (4, 0)] and areas(obra) == [round(3.85 * 2.85, 2)]


def test_estender_ate_um_eixo_mesmo_fora_do_trecho_desenhado(obra, catalogo):
    w, eixo = nova(obra, (0, 0), (3, 0)), op.novo_eixo(obra.p, (5, 2), (5, 4))
    paredes.aparar_estender(obra.p, catalogo, eixo.id, w.id, (1.0, 0.0))
    assert pontas(obra.p, w.id) == [(0, 0), (5, 0)]


def test_aparar_sobre_porta_e_ponto_recusa_citando(obra, catalogo):
    w, itens = cena_divisao(obra)
    ref = nova(obra, (4, -1), (4, 3))
    recusa(obra, lambda p: paredes.aparar_estender(p, catalogo, ref.id, w.id, (7.0, 0.0)), itens[0].id, itens[2].id)


@pytest.mark.parametrize("referencia, trecho", [(((0, 1), (8, 1)), "paralel"), (((9, 2), (9, 3)), "alcança"),
                                                (((8, -1), (8, 1)), "já termina")])
def test_aparar_sem_encontro_util_e_recusado(obra, catalogo, referencia, trecho):
    w, ref = nova(obra, (0, 0), (8, 0)), nova(obra, *referencia)
    recusa(obra, lambda p: paredes.aparar_estender(p, catalogo, ref.id, w.id, (1.0, 0.0)), trecho)


def test_a_propria_parede_nao_serve_de_referencia(obra, catalogo):
    w = nova(obra, (0, 0), (8, 0))
    recusa(obra, lambda p: paredes.aparar_estender(p, catalogo, w.id, w.id, (1.0, 0.0)), "referência")


# -- unir ------------------------------------------------------------------------

@pytest.mark.parametrize("a, b, clique_a, clique_b", [
    (((0, 0), (5, 0)), ((4, -1), (4, 3)), (1.0, 0.0), (4.0, 2.0)),          # cruzam-se: apara as sobras
    (((0, 0), (3, 0)), ((4, 1), (4, 3)), (1.0, 0.0), (4.0, 2.0)),           # não se tocam: prolonga
])
def test_unir_cantos(obra, catalogo, a, b, clique_a, clique_b):
    wa, wb = nova(obra, *a), nova(obra, *b)
    assert paredes.unir(obra.p, catalogo, wa.id, clique_a, wb.id, clique_b) is None
    assert pontas(obra.p, wa.id) == [(0, 0), (4, 0)] and pontas(obra.p, wb.id) == [(4, 0), (4, 3)]


@pytest.mark.parametrize("invertida", [False, True])
def test_unir_alinhadas_vira_uma_com_tudo_no_lugar(obra, catalogo, invertida):
    a = nova(obra, (0, 0), (4, 0), tipo="tp15")
    b = nova(obra, *(((8, 0), (4, 0)) if invertida else ((4, 0), (8, 0))), tipo="tp15")
    porta = op.nova_abertura(obra.p, b.id, "porta", 1.5, 0.9, 2.1, 0.0)
    itens = [porta, obra.lancar("tomada", 6.0, 0.2), obra.lancar("tomada", 2.0, -0.2)]
    lugares = [no_mundo(obra.p, i) for i in itens]
    desenho = [[(round(x, 4), round(y, 4)) for x, y in l] for l in __import__(
        "eletricabim.desenho.planta", fromlist=["_esquadria"])._esquadria(obra.p.parede(b.id), porta)]
    assert paredes.unir(obra.p, catalogo, a.id, (1.0, 0.0), b.id, (7.0, 0.0)) == a.id
    assert obra.p.parede(b.id) is None and pontas(obra.p, a.id) == [(0, 0), (8, 0)]
    assert obra.p.parede(a.id).tipo == "tp15" and [no_mundo(obra.p, i) for i in itens] == lugares
    from eletricabim.desenho import planta
    novo = [[(round(x, 4), round(y, 4)) for x, y in l]
            for l in planta._esquadria(obra.p.parede(a.id), obra.p.abertura(porta.id))]
    assert sorted(sum(novo, [])) == sorted(sum(desenho, []))


@pytest.mark.parametrize("b, extra, trecho", [(((0, 1), (4, 1)), {}, "paralel"), (((5, 0), (8, 0)), {}, "tocam"),
                                              (((4, 0), (8, 0)), {"espessura": 0.25}, "medidas")])
def test_unir_impossivel_e_recusado(obra, catalogo, b, extra, trecho):
    wa, wb = nova(obra, (0, 0), (4, 0)), nova(obra, *b, **extra)
    recusa(obra, lambda p: paredes.unir(p, catalogo, wa.id, (1.0, 0.0), wb.id, (b[1])), trecho)


def test_unir_com_ponto_travado_que_mudaria_de_parede_recusa(obra, catalogo):
    a, b = nova(obra, (0, 0), (4, 0)), nova(obra, (4, 0), (8, 0))
    obra.lancar("tomada", 6.0, 0.2)
    obra.p.camada("Elétrica").travada = True
    recusa(obra, lambda p: paredes.unir(p, catalogo, a.id, (1.0, 0.0), b.id, (7.0, 0.0)), "travada")
