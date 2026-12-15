# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a9."""
import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from eletricabim.modelo import esquadrias, paredes
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo.documento import Documento
from obra import Obra
from test_interface import clicar, comando, janela, pixel                      # noqa: F401 (fixture)
from test_interface_esquadrias import ab, cena, porta_na_sala                  # noqa: F401 (fixture)


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


# -- 1: parede que continua quase reta não pode bloquear a parede inteira --
@pytest.mark.parametrize("graus", [0.07, 0.3, 1.0, 2.9, 8.0, 20.0, -2.9, -20.0])
@pytest.mark.parametrize("virada", [False, True])
def test_parede_que_continua_quase_reta_nao_bloqueia(obra, graus, virada):
    w = nova(obra, (4, 0), (0, 0)) if virada else nova(obra, (0, 0), (4, 0))
    nova(obra, (4, 0), (4 + 4 * math.cos(math.radians(graus)), 4 * math.sin(math.radians(graus))))
    s = 2.0
    antes, depois = esquadrias.distancias(obra.p, w.id, s, 0.9)
    # até 1 cm de desvio as duas contam como a mesma parede, e a distância segue até o fim da outra
    alinhadas = 4 * math.sin(math.radians(abs(graus))) <= geo.FOLGA_ALINHADO
    assert sorted((antes, depois)) == pytest.approx([1.55, 5.55 if alinhadas else 1.55], abs=0.02)
    assert esquadrias.cabe(obra.p, w.id, 3.4, 0.9) and esquadrias.cabe(obra.p, w.id, 0.6, 0.9)
    porta = op.nova_abertura(obra.p, w.id, "porta", s, 0.9, 2.1, 0.0)
    esquadrias.deslizar(obra.p, porta.id, w.id, 2.1)


def test_canto_de_verdade_continua_contando_ate_a_face(obra):
    w = nova(obra, (0, 0), (4, 0))
    nova(obra, (4, 0), (4, 3))
    assert esquadrias.distancias(obra.p, w.id, 2.0, 0.9)[1] == pytest.approx(4 - 0.075 - 2.45)


def test_parede_quase_alinhada_com_ponta_afastada_nao_conta(obra):
    w = nova(obra, (0, 0), (4, 0))
    nova(obra, (4.0, 0.03), (8, 0.06))
    assert esquadrias.distancias(obra.p, w.id, 2.0, 0.9) == pytest.approx((1.55, 1.55), abs=0.01)


# -- 2: a emenda de uma parede dividida não é obstáculo --
@pytest.mark.parametrize("virar_o_resto", [False, True])
def test_distancia_atravessa_a_emenda_e_enxerga_o_trecho_ao_lado(obra, catalogo, virar_o_resto):
    w = nova(obra, (0, 0), (8, 0))
    um, dois = paredes.dividir(obra.p, catalogo, w.id, (3.0, 0))
    if virar_o_resto:
        op.redefinir_pontas(obra.p, dois, (8, 0), (3, 0))
    resto = obra.p.parede(dois)
    janela_ao_lado = op.nova_abertura(obra.p, dois, "janela", abs(4.4 - resto.x1), 1.2, 1.0, 1.1)   # x 3,8 a 5,0
    porta = op.nova_abertura(obra.p, um, "porta", 2.0, 0.9, 2.1, 0.0)
    antes, depois = esquadrias.distancias(obra.p, um, 2.0, 0.9, porta.id)
    assert (antes, depois) == (pytest.approx(1.55), pytest.approx(3.8 - 2.45))
    assert janela_ao_lado.parede == dois


def test_distancia_que_leva_ao_trecho_ao_lado_passa_a_porta_para_ele(obra, catalogo):
    w = nova(obra, (0, 0), (8, 0))
    um, dois = paredes.dividir(obra.p, catalogo, w.id, (3.0, 0))
    op.redefinir_pontas(obra.p, dois, (8, 0), (3, 0))
    porta = op.nova_abertura(obra.p, um, "porta", 1.0, 0.9, 2.1, 0.0, lado=1, dobradica="inicio")

    def desenho():
        from eletricabim.desenho import planta
        return sorted((round(x, 4), round(y, 4)) for l in planta._esquadria(obra.p.parede(porta.parede), porta)
                      for x, y in l)
    antes = [(x + 3.5, y) for x, y in desenho()]
    esquadrias.mudar_distancia(obra.p, porta.id, "depois", 3.05)       # ombreira direita a 3,05 da ponta, x 4,95
    assert porta.parede == dois
    assert desenho() == [(round(x, 4), y) for x, y in antes]


def test_vao_em_cima_da_emenda_e_recusado(obra, catalogo):
    w = nova(obra, (0, 0), (8, 0))
    um, _ = paredes.dividir(obra.p, catalogo, w.id, (3.0, 0))
    porta = op.nova_abertura(obra.p, um, "porta", 1.0, 0.9, 2.1, 0.0)
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match="emenda"):
        doc.executar("x", lambda p: esquadrias.mudar_distancia(p, porta.id, "antes", 2.6))
    assert obra.p.para_dict() == antes


# -- 4: o aviso de interruptor não atravessa divisória --
@pytest.mark.parametrize("x, avisa", [(2.8, True), (3.2, False)])
def test_aviso_para_na_divisoria(obra, x, avisa):
    w = nova(obra, (0, 0), (6, 0))
    nova(obra, (3, 0), (3, 3), espessura=0.12)
    porta = op.nova_abertura(obra.p, w.id, "porta", 2.39, 0.9, 2.1, 0.0, dobradica="fim")     # ombreira 10 cm antes
    s = obra.lancar("interruptor", x if x > 3 else 2.9, 0.09)      # rente à parede da porta, não à divisória
    assert esquadrias.interruptores_atras(obra.p) == ([(s.id, porta.id)] if avisa else [])


# -- 3: o arrasto mostra como a porta vai ficar --
@pytest.mark.parametrize("y, lado", [(3.12, 1), (3.18, -1)])
def test_arrasto_mostra_o_lado_antes_de_soltar(cena, qapp, y, lado):               # noqa: F811
    ident = porta_na_sala(cena, qapp)
    QTest.mousePress(cena.vista, Qt.LeftButton, Qt.NoModifier, pixel(cena, 1.5, 0.0))
    QTest.mouseMove(cena.vista, pixel(cena, 1.5, y))
    previa = cena.vista.ferramenta.previa_vao()
    cena.vista.repaint()
    assert previa is not None and (previa["abertura"].lado, previa["cabe"]) == (lado, True)
    assert previa["abertura"].modelo == ab(cena, ident).modelo
    QTest.mouseMove(cena.vista, pixel(cena, 0.1, 0.0))
    assert cena.vista.ferramenta.previa_vao()["cabe"] is False
    QTest.mouseMove(cena.vista, pixel(cena, 1.5, y))
    QTest.mouseRelease(cena.vista, Qt.LeftButton, Qt.NoModifier, pixel(cena, 1.5, y))
    assert ab(cena, ident).lado == lado


# -- 5: as setas ficam dentro do vão; com ele pequeno na tela, continuam à vista sem pegar o clique no vão --
@pytest.mark.parametrize("zoom", [60.0, 70.0, 90.0, 110.0, 200.0])
@pytest.mark.parametrize("dobradica", ["inicio", "fim"])
def test_setas_dentro_do_vao_e_longe_da_folha(cena, qapp, zoom, dobradica):        # noqa: F811
    ident = porta_na_sala(cena, qapp)
    cena.doc.executar("d", lambda p: op.alterar_abertura(p, ident, dobradica=dobradica))
    cena.vista.selecionar([ident])
    cena.vista.centralizar((1.5, 0.5), zoom)
    esquerda, direita = (cena.vista.para_tela((x, 0)).x() for x in (1.05, 1.95))
    folha = esquerda if dobradica == "inicio" else direita
    caixas = [c for _, c in cena.vista.setas()]
    assert len(caixas) == 2 and not caixas[0].intersects(caixas[1])
    for c in caixas:
        assert esquerda <= c.left() and c.right() <= direita
        assert not c.left() - 1 <= folha <= c.right() + 1


@pytest.mark.parametrize("zoom", [12.0, 20.0, 40.0])
def test_vao_pequeno_na_tela_tem_setas_fora_do_vao(cena, qapp, zoom):               # noqa: F811
    ident = porta_na_sala(cena, qapp)
    cena.vista.centralizar((1.5, 0.5), zoom)
    caixas = [c for _, c in cena.vista.setas()]
    assert len(caixas) == 2 and not caixas[0].intersects(caixas[1])
    antes = (ab(cena, ident).lado, ab(cena, ident).dobradica)
    for x in (1.1, 1.5, 1.9):                                   # clicar no próprio vão não inverte nada
        assert not any(c.contains(cena.vista.para_tela((x, 0.0))) for c in caixas)
    QTest.mouseClick(cena.vista, Qt.LeftButton, Qt.NoModifier, pixel(cena, 1.5, 0.0))
    assert (ab(cena, ident).lado, ab(cena, ident).dobradica) == antes
