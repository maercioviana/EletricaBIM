# SPDX-License-Identifier: GPL-3.0-or-later
"""A elevação continua na mesma face quando a parede dela é espelhada, unida, dividida ou tem a ponta movida."""
import pytest

from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.modelo import faces
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes as ed_paredes
from eletricabim.modelo import vistas
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def elevacao_no_ambiente(obra, parede, ponto):
    (item,) = [x for x in faces.faces_do_ambiente(obra.p, obra.pav, ponto) if x[0] == parede.id]
    w, lado, t = item
    return vistas.nova(obra.p, "elevacao", obra.pav, opcoes={"parede": w, "lado": lado, "t": t})


def lugar(obra, v):
    """(canto esquerdo, largura, normal) da face que a vista mostra, na planta."""
    f = vistas.face_da_vista(obra.p, v)
    assert f is not None, vistas.motivo_sem_base(obra.p, v)
    return [round(x, 2) + 0.0 for x in (*f.origem, f.largura, *f.normal)]


SALA_B = [7.92, 0.08, 3.85, 0.0, 1.0]          # face sul do ambiente de leste: canto esquerdo em (7,925; 0,075)


def dois_ambientes(obra, sul):
    """Ambientes de x 0..4 e 4..8; ``sul``: os trechos da parede sul."""
    pedacos = obra.paredes(*sul)
    obra.paredes(((8, 0), (8, 3)), ((8, 3), (0, 3)), ((0, 3), (0, 0)), ((4, 0), (4, 3)))
    return pedacos


def test_dividir_a_parede_corrida_leva_a_elevacao_junto(obra):
    (sul,) = dois_ambientes(obra, [((0, 0), (8, 0))])
    v = elevacao_no_ambiente(obra, sul, (6, 1.5))
    antes = lugar(obra, v)
    assert antes == pytest.approx(SALA_B, abs=0.011)
    _, resto = ed_paredes.dividir(obra.p, obra.cat, sul.id, (3, 0))
    assert lugar(obra, v) == antes and vistas.opcao(v, "parede") == resto


@pytest.mark.parametrize("primeira", [0, 1])
@pytest.mark.parametrize("invertida", [False, True])
def test_unir_em_qualquer_ordem_mantem_a_elevacao(obra, primeira, invertida):
    segundo = ((8, 0), (3, 0)) if invertida else ((3, 0), (8, 0))
    pedacos = dois_ambientes(obra, [((0, 0), (3, 0)), segundo])
    v = elevacao_no_ambiente(obra, pedacos[1], (6, 1.5))
    antes = lugar(obra, v)
    a, b = pedacos[primeira], pedacos[1 - primeira]
    ed_paredes.unir(obra.p, obra.cat, a.id, (1, 0), b.id, (5, 0))
    assert vistas.motivo_sem_base(obra.p, v) == "" and vistas.opcao(v, "parede") == a.id
    assert lugar(obra, v) == antes


def test_espelhar_no_lugar_leva_a_elevacao_para_a_face_refletida(obra):
    s, l, n, o = obra.sala(0, 0, 4, 3)
    tomada = obra.lancar("tomada", 1.0, 2.85, "C1", altura=0.3)
    v = elevacao_no_ambiente(obra, n, (2, 1.5))
    ed_paredes.espelhar(obra.p, obra.cat, [s.id, l.id, n.id, o.id, tomada.id], (0, -5), (1, -5), manter=False)
    f = vistas.face_da_vista(obra.p, v)
    assert f.largura == pytest.approx(3.85, abs=0.01) and f.letra                  # continua dentro do ambiente
    assert tomada.id in [t.item for t in desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50)]


@pytest.mark.parametrize("ponta, destino", [(0, (-3.0, 0.0)), (1, (11.0, 0.0))])
def test_mover_uma_ponta_da_parede_nao_troca_de_ambiente(obra, ponta, destino):
    (sul,) = dois_ambientes(obra, [((0, 0), (8, 0))])
    v = elevacao_no_ambiente(obra, sul, (6, 1.5))
    antes = lugar(obra, v)
    op.mover_ponta(obra.p, sul.id, ponta, destino)
    assert lugar(obra, v) == antes


def test_deslocar_a_parede_leva_a_elevacao(obra):
    (sul,) = dois_ambientes(obra, [((0, 0), (8, 0))])
    v = elevacao_no_ambiente(obra, sul, (6, 1.5))
    ed_paredes.deslocar(obra.p, obra.cat, sul.id, -0.5)
    assert lugar(obra, v) == pytest.approx([7.92, -0.42, 3.85, 0.0, 1.0], abs=0.011)


@pytest.mark.parametrize("ruim", ["meio", [1], True, float("inf")])
def test_posicao_estragada_no_arquivo_nao_derruba_o_desenho(obra, ruim):
    s, *_ = obra.sala(0, 0, 4, 3)
    v = elevacao_no_ambiente(obra, s, (2, 1.5))
    v.opcoes["t"] = ruim                                    # como viria de um arquivo mexido à mão
    assert vistas.face_da_vista(obra.p, v).largura == pytest.approx(3.85, abs=0.01)
    assert desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50) and vistas.titulo_sugerido(obra.p, v)
