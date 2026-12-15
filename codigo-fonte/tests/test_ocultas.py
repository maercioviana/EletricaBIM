# SPDX-License-Identifier: GPL-3.0-or-later
"""Paredes como sólidos, câmera isométrica e o que fica escondido, com conferência independente por raios."""
import math

import numpy as np
import pytest
from shapely.geometry import Point, Polygon

from eletricabim.desenho import ocultas, solidos
from eletricabim.modelo import operacoes as op
from obra import Obra

CANTOS = (225.0, 315.0, 45.0, 135.0)


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def paredes(obra, corte=None):
    return solidos.paredes(obra.p, obra.pav, corte)


def laterais(faces, normal):
    return [f for f in faces if np.allclose(f.normal, normal, atol=1e-3)]


def area_no_plano(face):
    """Área do polígono no próprio plano (aqui: faces com normal num dos eixos)."""
    eixo = int(np.argmax(np.abs(face.normal)))
    resto = [i for i in range(3) if i != eixo]
    aneis = [[(q[resto[0]], q[resto[1]]) for q in anel] for anel in face.aneis]
    return Polygon(aneis[0], aneis[1:]).area


def zs(faces):
    return [q[2] for f in faces for anel in f.aneis for q in anel]


# -- câmera --------------------------------------------------------------------------------------------
@pytest.mark.parametrize("giro", CANTOS)
def test_medidas_nos_eixos_saem_inteiras(giro):
    cam = ocultas.Camera(giro)
    origem = np.array(cam.projetar((0, 0, 0))[:2])
    for passo in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
        assert np.linalg.norm(np.array(cam.projetar(passo)[:2]) - origem) == pytest.approx(1.0)
    cima = cam.projetar((0, 0, 1))
    assert cima[0] == pytest.approx(0.0) and cima[1] == pytest.approx(1.0)


def test_do_sudoeste_o_x_vai_para_a_direita_e_o_perto_e_o_sudoeste():
    cam = ocultas.Camera(225.0)
    assert cam.projetar((1, 0, 0))[0] > 0 and cam.projetar((0, 1, 0))[0] < 0
    assert cam.projetar((1, 0, 0))[1] > 0                          # os dois eixos sobem para o fundo
    assert cam.projetar((-1, -1, 0))[2] > cam.projetar((1, 1, 0))[2]
    assert cam.projetar((0, 0, 5))[2] > cam.projetar((0, 0, 0))[2]


# -- sólidos -------------------------------------------------------------------------------------------
def test_parede_isolada_tem_cinco_faces_e_doze_arestas(obra):
    obra.paredes(((0, 0), (3, 0)))
    faces, arestas = paredes(obra)
    assert len(faces) == 5 and len(arestas) == 12 and not any(f.tampa for f in faces)
    (frente,) = laterais(faces, (0, -1, 0))
    assert area_no_plano(frente) == pytest.approx(3 * 2.8, abs=1e-3)
    assert min(zs(faces)) == pytest.approx(0) and max(zs(faces)) == pytest.approx(2.8)


def test_cota_do_pavimento_entra_na_altura(obra):
    alto = op.novo_pavimento(obra.p, "Superior", 3.0)
    op.nova_parede(obra.p, alto.id, (0, 0), (3, 0))
    faces, _ = solidos.paredes(obra.p, alto.id, None)
    assert min(zs(faces)) == pytest.approx(3.0) and max(zs(faces)) == pytest.approx(5.8)


def test_porta_e_janela_abrem_vaos_na_altura_certa(obra):
    (w,) = obra.paredes(((0, 0), (4, 0)))
    op.nova_abertura(obra.p, w.id, "porta", 1.0, 0.8, 2.1, 0.0)
    op.nova_abertura(obra.p, w.id, "janela", 2.9, 1.2, 1.0, 1.0)
    faces, _ = paredes(obra)
    frente = laterais(faces, (0, -1, 0))
    assert sum(map(area_no_plano, frente)) == pytest.approx(4 * 2.8 - 0.8 * 2.1 - 1.2 * 1.0, abs=0.03)
    peitoris = [f for f in laterais(faces, (0, 0, 1)) if max(zs([f])) == pytest.approx(1.0)]
    assert len(peitoris) == 1


def test_porta_ate_o_topo_parte_a_parede(obra):
    (w,) = obra.paredes(((0, 0), (4, 0)))
    op.nova_abertura(obra.p, w.id, "porta", 2.0, 0.8, 2.8, 0.0)
    faces, _ = paredes(obra)
    assert len(laterais(faces, (0, -1, 0))) == 2 and len(laterais(faces, (0, 0, 1))) == 2


def test_corte_gera_tampa_e_nada_acima(obra):
    (w,) = obra.paredes(((0, 0), (4, 0)))
    op.nova_abertura(obra.p, w.id, "janela", 2.0, 1.2, 1.0, 1.5)            # peitoril acima do corte
    faces, _ = paredes(obra, 1.2)
    assert max(zs(faces)) == pytest.approx(1.2) and [f.tampa for f in faces].count(True) == 1
    assert sum(map(area_no_plano, laterais(faces, (0, -1, 0)))) == pytest.approx(4 * 1.2, abs=0.01)
    faces, _ = paredes(obra, 5.0)                                          # corte acima da parede
    assert max(zs(faces)) == pytest.approx(2.8) and not any(f.tampa for f in faces)


def test_alturas_diferentes_so_cortam_as_mais_altas(obra):
    obra.paredes(((0, 0), (3, 0)))
    op.nova_parede(obra.p, obra.pav, (5, 0), (8, 0), 0.15, 1.0)
    faces, _ = paredes(obra, 1.2)
    tampas = [f for f in faces if f.tampa]
    assert len(tampas) == 1 and max(zs(tampas)) == pytest.approx(1.2)
    assert any(max(zs([f])) == pytest.approx(1.0) for f in laterais(faces, (0, 0, 1)))


@pytest.mark.parametrize("trechos", [
    [((0, 0), (4, 0)), ((4, 0), (4, 3))], [((0, 0), (4, 0)), ((2, 0), (2, 3))],
    [((0, 0), (4, 0)), ((2, -2), (2, 2))], [((0, 0), (4, 0)), ((4, 0), (8, 0.3))],
])
def test_encontros_sem_face_dentro_da_parede(obra, trechos):
    ws = obra.paredes(*trechos)
    from eletricabim.modelo import juncoes
    solido = juncoes.unir(juncoes.poligonos(ws).values())
    faces, _ = paredes(obra)
    for f in faces:
        if abs(f.normal[2]) > 0.5:
            continue
        qs = f.aneis[0]
        meio = np.mean([q[:2] for q in qs], axis=0)
        fora = Point(meio[0] + f.normal[0] * 0.003, meio[1] + f.normal[1] * 0.003)
        assert not solido.buffer(-0.001).contains(fora), f.normal


def test_sem_paredes(obra):
    assert paredes(obra) == ([], [])
    assert solidos.paredes(obra.p, "nada", 1.2) == ([], [])


# -- oclusão -------------------------------------------------------------------------------------------
def separar(anteparo, arestas):
    visiveis, escondidos = [], []
    for a, b in arestas:
        v, e = anteparo.dividir(a, b)
        visiveis += [(a, b, s) for s in v]
        escondidos += [(a, b, s) for s in e]
    return visiveis, escondidos


def test_cubo_mostra_nove_arestas_e_esconde_tres(obra):
    op.nova_parede(obra.p, obra.pav, (0, 0), (1, 0), 1.0, 1.0)
    faces, arestas = paredes(obra)
    cam = ocultas.Camera(225.0)
    visiveis, escondidos = separar(ocultas.Anteparo(cam, faces), arestas)
    assert len(visiveis) == 9 and len(escondidos) == 3


def comprimento(segmentos):
    return sum(math.dist(*s) for s in segmentos)


def test_atras_na_frente_e_atravessando(obra):
    op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0), 0.15, 2.8)
    faces, _ = paredes(obra)
    cam = ocultas.Camera(270.0)                                   # olhando do sul
    a = ocultas.Anteparo(cam, faces)
    atras = a.dividir((1.0, 1.0, 0.5), (3.0, 1.0, 0.5))
    assert atras[0] == [] and comprimento(atras[1]) > 1.9
    frente = a.dividir((1.0, -1.0, 0.5), (3.0, -1.0, 0.5))
    assert frente[1] == [] and comprimento(frente[0]) > 1.9
    v, e = a.dividir((3.0, 1.0, 0.5), (6.0, 1.0, 0.5))            # sai de trás da parede em x ≈ 4,0
    assert len(v) == 1 and len(e) == 1
    assert comprimento(e) == pytest.approx(comprimento(v) / 2, abs=0.05)
    assert a.esconde((2.0, 1.0, 0.5)) and not a.esconde((2.0, -1.0, 0.5)) and not a.esconde((9.0, 1.0, 0.5))
    assert not a.esconde((2.0, -0.075, 0.5))                      # sobre a própria face que olha para cá


def test_face_de_perfil_nao_esconde_nada(obra):
    op.nova_parede(obra.p, obra.pav, (0, 0), (0, 4), 0.15, 2.8)
    faces, arestas = paredes(obra)
    for giro in (0.0, 90.0, 180.0, 270.0):
        a = ocultas.Anteparo(ocultas.Camera(giro), faces)
        separar(a, arestas)                                       # não quebra


def test_area_visivel_da_face_de_tras(obra):
    op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0), 0.15, 1.0)
    op.nova_parede(obra.p, obra.pav, (0, 1), (4, 1), 0.15, 1.0)
    faces, _ = paredes(obra)
    cam = ocultas.Camera(270.0)
    a = ocultas.Anteparo(cam, faces)
    frentes = sorted((f for f in faces if np.allclose(f.normal, (0, -1, 0), atol=1e-3)),
                     key=lambda f: f.aneis[0][0][1])
    perto, longe = frentes[0], frentes[-1]
    assert a.area_visivel(perto).area == pytest.approx(a.projecao(perto).area, rel=1e-6)
    assert 0 < a.area_visivel(longe).area < 0.95 * a.projecao(longe).area


# -- conferência independente: um raio até quem olha ----------------------------------------------------
def casa(obra):
    ws = obra.sala(0, 0, 9, 3)
    obra.paredes(((3, 0), (3, 3)), ((6, 0), (6, 3)), ((0, 3), (2.5, 5.2)))
    op.nova_abertura(obra.p, ws[0].id, "porta", 1.2, 0.9, 2.1, 0.0)
    op.nova_abertura(obra.p, ws[0].id, "janela", 4.5, 1.4, 1.0, 1.1)
    op.nova_abertura(obra.p, ws[2].id, "janela", 2.0, 1.2, 1.0, 1.1)
    return obra


def _plano(face):
    eixo = int(np.argmax(np.abs(face.normal)))
    return [i for i in range(3) if i != eixo]


def preparar(faces, folga):
    saida = []
    for f in faces:
        resto = _plano(f)
        aneis = [[(q[resto[0]], q[resto[1]]) for q in anel] for anel in f.aneis]
        saida.append((np.array(f.normal), np.array(f.aneis[0][0]), resto, Polygon(aneis[0], aneis[1:]).buffer(folga)))
    return saida


def bate(preparadas, origem, direcao):
    """O raio de ``origem`` em direção a quem olha encontra alguma face?"""
    for normal, ponto, resto, poligono in preparadas:
        nd = float(normal @ direcao)
        if abs(nd) < 1e-9:
            continue
        t = float(normal @ (ponto - origem)) / nd
        if t <= 0.003 or poligono.is_empty:
            continue
        q = origem + t * direcao
        if poligono.contains(Point(q[resto[0]], q[resto[1]])):
            return True
    return False


@pytest.mark.parametrize("giro", CANTOS + (10.0, 90.0, 200.0))
@pytest.mark.parametrize("corte", [None, 1.2])
def test_conferencia_por_raios(obra, giro, corte):
    casa(obra)
    faces, arestas = paredes(obra, corte)
    cam = ocultas.Camera(giro)
    visiveis, escondidos = separar(ocultas.Anteparo(cam, faces), arestas)
    assert len(visiveis) > 20 and escondidos
    miolo, cheias = preparar(faces, -0.003), preparar(faces, 0.004)
    direcao = np.array(cam.direcao)
    erros = []
    for lista, esperado, conjunto in ((visiveis, False, miolo), (escondidos, True, cheias)):
        for a, b, (s0, s1) in lista:
            pa, pb = np.array(cam.projetar(a)[:2]), np.array(cam.projetar(b)[:2])
            eixo = pb - pa
            if math.dist(s0, s1) < 0.02:
                continue
            for fracao in (0.15, 0.5, 0.85):
                q2 = np.array(s0) + (np.array(s1) - np.array(s0)) * fracao
                t = float((q2 - pa) @ eixo / (eixo @ eixo))
                origem = np.array(a) + (np.array(b) - np.array(a)) * t
                if bate(conjunto, origem, direcao) != esperado:
                    erros.append((esperado, tuple(np.round(origem, 3))))
    assert not erros, (len(erros), erros[:6])


def test_cada_aresta_e_dividida_sem_sobra_nem_falta(obra):
    casa(obra)
    faces, arestas = paredes(obra, 1.2)
    cam = ocultas.Camera(225.0)
    a = ocultas.Anteparo(cam, faces)
    for p0, p1 in arestas:
        v, e = a.dividir(p0, p1)
        inteiro = math.dist(cam.projetar(p0)[:2], cam.projetar(p1)[:2])
        assert comprimento(v) + comprimento(e) == pytest.approx(inteiro, abs=0.009)   # sobras de até 3 mm
