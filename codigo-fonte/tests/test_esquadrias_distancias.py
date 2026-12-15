# SPDX-License-Identifier: GPL-3.0-or-later
"""Distâncias livres, colocar na medida, deslizar e inverter."""
import math

import pytest

from eletricabim.modelo import esquadrias
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


def sala_de_tres(obra, ao_contrario=False):
    """3,00 × 3,00 m livres com paredes de 15 cm; devolve a parede de baixo."""
    cantos = [(0, 0), (3.15, 0), (3.15, 3.15), (0, 3.15)]
    lados = [nova(obra, *((b, a) if ao_contrario else (a, b))) for a, b in zip(cantos, cantos[1:] + cantos[:1])]
    return lados[0]


def recusa(obra, fn, trecho=None):
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=trecho):
        doc.executar("x", fn)
    assert obra.p.para_dict() == antes


def ombreiras_em_x(obra, w, centro, largura):
    c = math.dist((w.x1, w.y1), (w.x2, w.y2))
    ux = (w.x2 - w.x1) / c
    return sorted(round(w.x1 + ux * s, 6) for s in (centro - largura / 2, centro + largura / 2))


@pytest.mark.parametrize("ao_contrario", [False, True])
@pytest.mark.parametrize("cursor_x, esperado", [(0.5, [0.225, 1.125]), (2.7, [2.025, 2.925])])
def test_distancia_digitada_conta_da_face_do_canto_mais_proximo_do_cursor(obra, ao_contrario, cursor_x, esperado):
    w = sala_de_tres(obra, ao_contrario)
    s = abs(cursor_x - w.x1)
    centro = esquadrias.centro_a_distancia(obra.p, w.id, s, 0.9, 0.15)
    assert ombreiras_em_x(obra, w, centro, 0.9) == esperado
    antes, depois = esquadrias.distancias(obra.p, w.id, centro, 0.9)
    assert sorted((round(antes, 6), round(depois, 6))) == [0.15, 1.95]


def test_ponta_livre_conta_ate_a_ponta(obra):
    w = nova(obra, (0, 0), (4, 0))
    assert esquadrias.distancias(obra.p, w.id, 1.0, 0.9) == (pytest.approx(0.55), pytest.approx(2.55))


@pytest.mark.parametrize("ramo", [((3, 0), (3, 2)), ((3, 0.075), (3, 2)), ((3, -2), (3, -0.075)),
                                  ((3, -2), (3, 0)), ((3, -1), (3, 1))])
@pytest.mark.parametrize("sentido", [((0, 0), (6, 0)), ((6, 0), (0, 0))])
def test_divisoria_que_chega_ou_cruza_limita_dos_dois_lados(obra, ramo, sentido):
    w = nova(obra, *sentido)
    nova(obra, *ramo, espessura=0.10)
    for x, livre_para_ela in ((1.5, 3 - 0.05 - 1.95), (4.5, 4.05 - 3 - 0.05 + 0.0)):
        s = abs(x - sentido[0][0])
        antes, depois = esquadrias.distancias(obra.p, w.id, s, 0.9)
        perto = depois if (x < 3) == (sentido[0] == (0, 0)) else antes
        assert perto == pytest.approx(abs(3 - x) - 0.45 - 0.05)


def test_parede_que_nao_alcanca_nao_conta(obra):
    w = nova(obra, (0, 0), (6, 0))
    nova(obra, (3, 0.6), (3, 2))
    nova(obra, (0, 1), (6, 1))
    assert esquadrias.distancias(obra.p, w.id, 1.5, 0.9) == (pytest.approx(1.05), pytest.approx(4.05))


def test_parede_inclinada_conta_ate_onde_a_face_dela_corta_o_eixo(obra):
    w = nova(obra, (0, 0), (6, 0))
    nova(obra, (3, 0), (4, math.sqrt(3)), espessura=0.20)            # 60 graus
    meia = 0.10 / math.sin(math.radians(60))
    antes, depois = esquadrias.distancias(obra.p, w.id, 1.5, 0.9)
    assert depois == pytest.approx(3 - meia - 1.95)


def test_outra_esquadria_e_obstaculo_e_a_propria_e_ignorada(obra):
    w = nova(obra, (0, 0), (6, 0))
    a = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.8, 2.1, 0.0)
    b = op.nova_abertura(obra.p, w.id, "janela", 4.0, 1.2, 1.0, 1.1)
    assert esquadrias.distancias(obra.p, w.id, b.centro, b.largura, b.id) == (pytest.approx(2.0), pytest.approx(1.4))
    assert esquadrias.distancias(obra.p, w.id, 2.2, 0.9)[0] == pytest.approx(0.35)
    esquadrias.mudar_distancia(obra.p, b.id, "antes", 0.6)
    assert b.centro == pytest.approx(2.6) and a.centro == 1.0
    esquadrias.mudar_distancia(obra.p, b.id, "depois", 0.5)
    assert b.centro == pytest.approx(4.9)


@pytest.mark.parametrize("valor", [0.0, -1.0, float("nan"), float("inf"), 900.0, 5.0])
def test_distancia_impossivel_e_recusada(obra, valor):
    w = sala_de_tres(obra)
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0)
    recusa(obra, lambda p: esquadrias.mudar_distancia(p, ab.id, "antes", valor))
    with pytest.raises(op.ErroOperacao):
        esquadrias.centro_a_distancia(obra.p, w.id, 0.5, 0.9, valor, ab.id)


def test_distancia_nao_atravessa_uma_divisoria(obra):
    w = nova(obra, (0, 0), (6, 0))
    nova(obra, (3, 0), (3, 2))
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0)
    recusa(obra, lambda p: esquadrias.mudar_distancia(p, ab.id, "antes", 2.5), "cabe")
    recusa(obra, lambda p: esquadrias.deslizar(p, ab.id, w.id, 3.0), "cabe")
    assert not esquadrias.cabe(obra.p, w.id, 3.0, 0.9) and esquadrias.cabe(obra.p, w.id, 4.0, 0.9)


def test_deslizar_na_mesma_parede_mantem_o_lado(obra):
    w = nova(obra, (0, 0), (6, 0))
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0, lado=-1)
    esquadrias.deslizar(obra.p, ab.id, w.id, 4.0, lado=1)
    assert (ab.centro, ab.lado) == (4.0, -1)


def test_deslizar_para_outra_parede_adota_o_lado_pedido(obra):
    w, outra = nova(obra, (0, 0), (6, 0)), nova(obra, (0, 3), (6, 3))
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0)
    esquadrias.deslizar(obra.p, ab.id, outra.id, 2.0, lado=-1)
    assert (ab.parede, ab.centro, ab.lado) == (outra.id, 2.0, -1)


@pytest.mark.parametrize("caso, trecho", [("curta", "cabe"), ("alem do fim", "cabe"), ("sobre outra", "sobrep"),
                                          ("outro pavimento", "pavimento"), ("travada", "travada"),
                                          ("baixa", "altura"), ("sumida", "parede")])
def test_deslizar_impossivel_nao_muda_nada(obra, caso, trecho):
    w = nova(obra, (0, 0), (6, 0))
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0)
    destino, centro = w.id, 3.0
    if caso == "curta":
        destino, centro = nova(obra, (0, 2), (0.5, 2)).id, 0.25
    elif caso == "alem do fim":
        centro = 5.8
    elif caso == "sobre outra":
        op.nova_abertura(obra.p, w.id, "janela", 3.0, 1.2, 1.0, 1.1)
    elif caso == "outro pavimento":
        andar = op.novo_pavimento(obra.p, "Superior", 3.0)
        destino = op.nova_parede(obra.p, andar.id, (0, 0), (6, 0)).id
    elif caso == "travada":
        obra.p.camada("Esquadrias").travada = True
    elif caso == "baixa":
        destino = nova(obra, (0, 2), (6, 2), altura=1.5).id
    else:
        destino = "w999"
    recusa(obra, lambda p: esquadrias.deslizar(p, ab.id, destino, centro), trecho)


def test_inverter_duas_vezes_volta_e_respeita_camada(obra):
    w = nova(obra, (0, 0), (6, 0))
    ab = op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.9, 2.1, 0.0)
    esquadrias.inverter(obra.p, ab.id, "lado")
    esquadrias.inverter(obra.p, ab.id, "dobradica")
    assert (ab.lado, ab.dobradica) == (-1, "fim")
    esquadrias.inverter(obra.p, ab.id, "lado")
    esquadrias.inverter(obra.p, ab.id, "dobradica")
    assert (ab.lado, ab.dobradica) == (1, "inicio")
    obra.p.camada("Esquadrias").travada = True
    recusa(obra, lambda p: esquadrias.inverter(p, ab.id, "lado"), "travada")
