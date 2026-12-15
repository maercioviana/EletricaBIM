# SPDX-License-Identifier: GPL-3.0-or-later
"""Vista em perspectiva e comando Orbitar."""
import math

import pytest
from obra import Obra

from eletricabim.arquivos import ebim
from eletricabim.desenho import folha as desenho_folha
from eletricabim.desenho import isometrica
from eletricabim.desenho.ocultas import Perspectiva
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import vistas


class Face:
    def __init__(self, normal, aneis):
        self.normal, self.aneis = normal, aneis


@pytest.fixture
def casa(projeto, catalogo):
    obra = Obra(projeto, catalogo)
    for a, b in (((0, 0), (6, 0)), ((6, 0), (6, 4)), ((6, 4), (0, 4)), ((0, 4), (0, 0))):
        op.nova_parede(obra.p, obra.pav, a, b, 0.15, 2.8)
    return obra


def test_plano_da_face_da_a_profundidade_de_cada_ponto():
    cam = Perspectiva(225, 35, 50, (3, 2, 1.4), 4, 2.8)
    for face in (Face((0, -1, 0), [[(0, 0, 0), (6, 0, 0), (6, 0, 2.8), (0, 0, 2.8)]]),
                 Face((0, 0, 1), [[(0, 0, 2.8), (6, 0, 2.8), (6, 4, 2.8), (0, 4, 2.8)]])):
        a, b, c = cam.plano(face)
        assert cam.de_frente(face)
        for q in face.aneis[0]:
            u, v, d = cam.projetar(q)
            assert a * u + b * v + c == pytest.approx(d, abs=1e-9)
    perto, longe = cam.projetar((0, 0, 0)), cam.projetar((6, 4, 0))
    assert perto[2] > longe[2]


def test_o_que_esta_longe_aparece_menor(casa):
    v = vistas.nova(casa.p, "perspectiva", "")
    cam = isometrica.camera_da_vista(casa.p, v, casa.p.pavimentos, None)

    def altura(x, y):
        return math.dist(cam.projetar((x, y, 0))[:2], cam.projetar((x, y, 2.8))[:2])
    assert altura(0, 0) > altura(6, 4) * 1.1                    # giro 225: quem olha está a sudoeste


def test_perspectiva_desenha_salva_e_nao_tem_escala(casa, catalogo, tmp_path):
    v = vistas.nova(casa.p, "perspectiva", "")
    f = desenho_folha.folha_da_vista(casa.p, catalogo, v.id, lambda t, h, *a, **k: len(t) * h * 0.6, 50)
    assert f.alvo and f.largura > 0
    ebim.salvar(casa.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert vistas.vista(lido, v.id).tipo == "perspectiva"
    assert isometrica.texto_da_escala(v, 50) == "sem escala"


def test_valores_fora_da_faixa_sao_recusados(casa):
    v = vistas.nova(casa.p, "perspectiva", "")
    for ruim in ({"inclinacao": 5}, {"inclinacao": 91}, {"abertura": 10}, {"abertura": float("nan")}):
        with pytest.raises(ValueError):
            vistas.alterar(casa.p, v.id, opcoes=ruim)


def test_orbitar_gira_com_um_so_desfazer(qapp, tmp_path):
    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtTest import QTest

    from eletricabim.interface.janela import JanelaPrincipal
    j = JanelaPrincipal(pasta_dados=tmp_path / "d", pasta_local=tmp_path / "l")
    j.resize(1300, 800)
    j.show()
    for a, b in (((0, 0), (6, 0)), ((6, 0), (6, 4))):
        j.aplicar("p", lambda p: op.nova_parede(p, p.pavimento_ativo, a, b, 0.15, 2.8))
    assert not j.acoes["orbitar"].isEnabled()
    j.executar_comando("orbitar")                               # na planta: só avisa
    assert j.tela == "planta" and not j.vista_desenho.orbitando
    for criar in (j.vistas.nova_isometrica, j.vistas.nova_perspectiva):
        criar()
        qapp.processEvents()
        v = vistas.vista(j.doc.projeto, j.vista_aberta)
        antes = (vistas.opcao(v, "giro"), vistas.opcao(v, "inclinacao"))
        j.executar_comando("orbitar")
        assert j.acoes["orbitar"].isChecked() and j.vista_desenho.orbitando
        tela = j.vista_desenho
        QTest.mousePress(tela, Qt.LeftButton, Qt.NoModifier, QPoint(200, 200))
        for k in range(1, 6):
            QTest.mouseMove(tela, QPoint(200 + 20 * k, 200 + 10 * k))
            qapp.processEvents()
        assert vistas.opcao(vistas.vista(j.doc.projeto, v.id), "giro") == antes[0]      # só ao soltar
        QTest.mouseRelease(tela, Qt.LeftButton, Qt.NoModifier, QPoint(300, 250))
        v = vistas.vista(j.doc.projeto, v.id)
        assert vistas.opcao(v, "giro") == pytest.approx((antes[0] - 40) % 360)
        assert vistas.opcao(v, "inclinacao") == pytest.approx(antes[1] + 20, abs=0.1)
        j.a_desfazer.trigger()
        v = vistas.vista(j.doc.projeto, v.id)
        assert (vistas.opcao(v, "giro"), vistas.opcao(v, "inclinacao")) == antes
        j._esc()
        assert not j.acoes["orbitar"].isChecked() and not j.vista_desenho.orbitando and j.vista_aberta == v.id


def test_a_parede_da_frente_esconde_o_que_esta_atras():
    from eletricabim.desenho.ocultas import Anteparo
    cam = Perspectiva(270, 20, 50, (3, 2, 1.4), 4, 2.8)                                 # quem olha está ao sul
    frente = Face((0, -1, 0), [[(0, 0, 0), (6, 0, 0), (6, 0, 2.8), (0, 0, 2.8)]])
    a = Anteparo(cam, [frente])
    assert a.esconde((3, 1, 0.5)) and not a.esconde((3, -0.5, 0.5))
