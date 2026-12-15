# SPDX-License-Identifier: GPL-3.0-or-later
"""O que está na parede fica no lugar, e trechos alinhados contam como a mesma parede."""
import pytest

from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import regras
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def meio_da_abertura(p, ab):
    w = p.parede(ab.parede)
    ux, uy, _ = geo.eixo(w)
    return w.x1 + ux * ab.centro, w.y1 + uy * ab.centro


def cena(obra):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (8, 0))
    porta = op.nova_abertura(obra.p, w.id, "porta", 5.0, 0.9, 2.1, 0.0)
    return w, porta, obra.lancar("tomada", 6.0, 0.2)


def test_arrastar_a_ponta_inicial_nao_leva_porta_nem_ponto(obra):
    w, porta, tomada = cena(obra)
    op.mover_ponta(obra.p, w.id, 0, (1.0, 0.0))
    assert meio_da_abertura(obra.p, porta) == pytest.approx((5.0, 0.0))
    e = obra.p.elemento(tomada.id)
    assert (e.x, e.y) == pytest.approx((6.0, 0.075)) and e.t == pytest.approx(5.0)


def test_encurtar_sobre_porta_e_ponto_e_recusado_citando_os_dois(obra):
    w, porta, tomada = cena(obra)
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao) as erro:
        doc.executar("ponta", lambda p: op.mover_ponta(p, w.id, 1, (4.0, 0.0)))
    assert porta.id in str(erro.value) and tomada.id in str(erro.value) and obra.p.para_dict() == antes


def test_girar_pela_ponta_final_mantem_a_distancia_ao_inicio(obra):
    w, porta, tomada = cena(obra)
    op.mover_ponta(obra.p, w.id, 1, (0.0, 8.0))
    assert meio_da_abertura(obra.p, porta) == pytest.approx((0.0, 5.0))
    assert obra.p.elemento(tomada.id).t == pytest.approx(6.0)


def test_girar_pela_ponta_inicial_mantem_a_distancia_ao_fim(obra):
    w, porta, tomada = cena(obra)
    op.mover_ponta(obra.p, w.id, 0, (8.0, -8.0))
    assert meio_da_abertura(obra.p, porta) == pytest.approx((8.0, -3.0))      # a 3 m da ponta (8; 0)
    assert obra.p.elemento(tomada.id).y == pytest.approx(-2.0)


def test_inverter_o_sentido_na_mesma_reta_mantem_tudo_no_lugar(obra):
    w, porta, tomada = cena(obra)
    antes = (obra.p.elemento(tomada.id).x, obra.p.elemento(tomada.id).y)
    op.redefinir_pontas(obra.p, w.id, (8.0, 0.0), (0.0, 0.0))
    assert meio_da_abertura(obra.p, porta) == pytest.approx((5.0, 0.0))
    assert (porta.lado, porta.dobradica) == (-1, "fim")                       # a folha abre para onde abria
    e = obra.p.elemento(tomada.id)
    assert (e.x, e.y) == pytest.approx(antes) and e.lado == -1


def dois_trechos(obra, invertido=False, espessura=0.15, folga=0.0):
    a = op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0))
    pontas = ((8, 0), (4 + folga, 0)) if invertido else ((4 + folga, 0), (8, 0))
    b = op.nova_parede(obra.p, obra.pav, *pontas, espessura=espessura)
    return a, b, obra.lancar("tomada", 3.0, 0.2), obra.lancar("tomada", 5.0, 0.2)


@pytest.mark.parametrize("invertido", [False, True])
def test_trechos_alinhados_contam_como_a_mesma_parede(obra, invertido):
    a, b, t1, t2 = dois_trechos(obra, invertido)
    assert t1.parede == a.id and t2.parede == b.id
    s1, s2, vaos = geo.mesma_face(obra.p, t1, t2)
    assert abs(s2 - s1) == pytest.approx(2.0) and vaos == []
    assert regras.cota_livre(obra.p, t1, t2) is not None
    assert geo.mesma_face(obra.p, t1, t2, oposta=True) is None
    assert ed.rota_padrao(obra.p, obra.cat, t1, t2) == []                      # segue pela parede, sem subir


@pytest.mark.parametrize("invertido", [False, True])
def test_porta_num_dos_trechos_fecha_o_caminho_pela_parede(obra, invertido):
    a, b, t1, t2 = dois_trechos(obra, invertido)
    centro = 3.5 if invertido else 0.5                                         # em x = 4,5
    op.nova_abertura(obra.p, b.id, "porta", centro, 0.8, 2.1, 0.0)
    _, _, vaos = geo.mesma_face(obra.p, t1, t2)
    assert [v[0] for v in vaos] == ["porta"] and vaos[0][1] == pytest.approx(4.5)
    assert regras.cota_livre(obra.p, t1, t2) is None


@pytest.mark.parametrize("extra", [{"espessura": 0.25}, {"folga": 0.05}])
def test_espessura_diferente_ou_folga_separam_as_paredes(obra, extra):
    _, _, t1, t2 = dois_trechos(obra, **extra)
    assert geo.mesma_face(obra.p, t1, t2) is None


def test_faces_opostas_e_de_costas_atravessam_a_parede(obra):
    a = op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0))
    b = op.nova_parede(obra.p, obra.pav, (4, 0), (8, 0))
    de_dentro, de_fora = obra.lancar("tomada", 3.9, 0.2), obra.lancar("tomada", 4.1, -0.2)
    assert geo.mesma_face(obra.p, de_dentro, de_fora) is None
    assert regras.atraves_da_parede(obra.p, de_dentro, de_fora)
    assert not regras.atraves_da_parede(obra.p, de_dentro, obra.lancar("tomada", 6.0, -0.2))
