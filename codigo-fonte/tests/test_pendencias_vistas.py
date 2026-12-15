# SPDX-License-Identifier: GPL-3.0-or-later
"""Pendências do isométrico, das elevações e do desempenho (itens V1 a V8 e D1)."""
import math

import pytest
from shapely.geometry import LineString, Polygon, box

from eletricabim.desenho import elevacao, isometrica, ocultas
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import faces
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def cena(obra, v, detalhe="médio", escala=50):
    return desenho_vistas.cena_da_vista(obra.p, obra.cat, v, escala, detalhe)


def caixa_do_texto(t):
    (x, y), = t.pontos
    meia = len(t.texto) * t.altura * 0.3
    return box(x - meia, y - t.altura * 0.5, x + meia, y + t.altura * 0.5)


def sobrepostos(caixas):
    return [(i, j) for i in range(len(caixas)) for j in range(i + 1, len(caixas))
            if caixas[i].intersection(caixas[j]).area > 1e-4]


def elevacao_da(obra, ponto, normal):
    (item,) = [x for x in faces.faces_do_ambiente(obra.p, obra.pav, ponto)
               if faces.face(obra.p, *x).normal[0] * normal[0] + faces.face(obra.p, *x).normal[1] * normal[1] > 0.99]
    return vistas.nova(obra.p, "elevacao", obra.pav, opcoes=dict(zip(("parede", "lado", "t"), item)))


# V1
def test_v1_a_caixa_do_quadro_esconde_o_que_passa_atras(obra):
    (w,) = obra.paredes(((0, 4), (6, 4)))
    v = vistas.nova(obra.p, "isometrica", obra.pav, opcoes={"giro": 270.0, "paredes": "inteiras"})

    def comprimento_da_parede():
        return sum(math.dist(a, b) for t in cena(obra, v) if t.camada == "Paredes" and t.tipo == "linha"
                   for a, b in zip(t.pontos, t.pontos[1:]))
    antes = comprimento_da_parede()
    obra.lancar("quadro", 3.0, 1.0, nome_qd="QD-1", largura=1.2, altura_q=1.4, altura=2.2)   # solto, à frente
    assert comprimento_da_parede() < antes - 0.2


# V2
@pytest.mark.parametrize("detalhe", ["médio", "alto"])
def test_v2_no_isometrico_o_rotulo_nao_passa_sobre_o_simbolo(obra, detalhe):
    obra.sala(0, 0, 4, 3)
    e = obra.lancar("tomada", 2.0, 0.15, "C10")
    v = vistas.nova(obra.p, "isometrica", obra.pav)
    meus = [t for t in cena(obra, v, detalhe) if t.item == e.id and not t.extra.get("haste")]
    xs = [x for t in meus if t.tipo != "texto" for x, _ in t.pontos]
    (rotulo,) = [t for t in meus if t.tipo == "texto"]
    assert caixa_do_texto(rotulo).bounds[0] >= max(xs) - 1e-6


# V3
def test_v3_escondida_a_anotacao_fica_sobre_um_trecho_que_aparece(obra):
    obra.sala(0, 0, 6, 4)
    t = obra.lancar("tomada", 3.0, 0.15, "C1")
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    obra.liga(obra.quadro(0.15, 2.0), luz, "C1")
    d = obra.liga(luz, t, "C1")
    op.nova_parede(obra.p, obra.pav, (1.0, -1.2), (4.5, -1.2), 0.15, 4.6)    # alta, na frente: tapa o meio
    v = vistas.nova(obra.p, "isometrica", obra.pav,
                    opcoes={"ocultas": "escondida", "paredes": "inteiras", "giro": 270.0})
    tracos = cena(obra, v)
    for duto in (d,):
        linhas = [LineString(x.pontos) for x in tracos if x.item == duto.id and x.tipo == "linha"]
        for rotulo in [x for x in tracos if x.item == duto.id and x.tipo == "texto"]:
            (x, y), = rotulo.pontos
            from shapely.geometry import Point
            assert min(l.distance(Point(x, y)) for l in linhas) <= rotulo.altura * 2.0


# V4
def test_v4_rotulos_de_tomadas_a_30_cm_nao_se_sobrepoem_em_1_50(obra):
    obra.sala(0, 0, 4, 3)
    for x in (1.0, 1.3, 1.6, 1.9):
        obra.lancar("tomada", x, 0.15, "C1", altura=1.10)
    v = elevacao_da(obra, (2, 1.5), (0, 1))
    tracos = cena(obra, v)
    textos = [caixa_do_texto(t) for t in tracos if t.tipo == "texto" and not t.extra.get("cota")]
    assert not sobrepostos(textos)
    simbolos = [Polygon(t.pontos) for t in tracos if t.tipo == "poligono" and t.camada == "Elétrica"
                and len(t.pontos) >= 3]
    assert sum(c.intersection(s).area for c in textos for s in simbolos) < 1e-3


# V5
def test_v5_anotacao_entre_o_vao_e_o_canto_nao_fica_sobre_o_lado_do_vao(obra):
    s, *_ = obra.sala(0, 0, 4, 3)
    op.nova_abertura(obra.p, s.id, "porta", 2.725, 1.9, 2.1, 0.0)            # na face: de u 0,25 a 2,15
    t = obra.lancar("tomada", 3.80, 0.15, "C1", altura=0.30)                 # u = 0,125, entre o canto e o vão
    luz = obra.lancar("luz_teto", 2.0, 1.5, "C1")
    obra.liga(obra.quadro(0.15, 1.5), luz, "C1")
    obra.liga(luz, t, "C1")
    v = elevacao_da(obra, (2, 1.5), (0, 1))
    tracos = cena(obra, v)
    bordas = []
    for x in tracos:
        if x.tipo == "poligono" and x.camada == "Esquadrias":
            bordas.append(LineString(x.pontos + x.pontos[:1]))
    bordas += [LineString([(0, 0), (0, 2.8)]), LineString([(3.85, 0), (3.85, 2.8)])]
    for rotulo in [x for x in tracos if x.extra.get("fiacao")]:
        assert not [b for b in bordas if caixa_do_texto(rotulo).intersects(b)], rotulo.pontos


# V6
def test_v6_o_nome_automatico_acompanha_o_ambiente_e_a_letra(obra):
    obra.sala(0, 0, 4, 3)
    op.novo_ambiente(obra.p, obra.pav, 2, 1.5, "Sala", "seco")
    v = elevacao_da(obra, (2, 1.5), (0, 1))
    manual = elevacao_da(obra, (2, 1.5), (0, -1))
    vistas.alterar(obra.p, manual.id, nome="Parede da TV")
    assert v.nome == "Elevação – Sala – C"
    doc = Documento(obra.p)
    doc.ajustes.append(vistas.atualizar_nomes)
    doc.executar("nome", lambda p: p.ambientes[0].__setattr__("nome", "Estar"))
    assert doc.projeto.vistas[0].nome == "Elevação – Estar – C" and doc.projeto.vistas[1].nome == "Parede da TV"
    doc.executar("girar", lambda p: op.girar(p, obra.cat, [w.id for w in p.paredes] + [p.ambientes[0].id],
                                             (2, 1.5), 90.0))
    assert doc.projeto.vistas[0].nome != "Elevação – Estar – C"
    doc.desfazer()
    assert doc.projeto.vistas[0].nome == "Elevação – Estar – C"


# V7
def test_v7_a_face_externa_vai_ate_o_canto_de_fora(obra):
    s, *_ = obra.sala(0, 0, 8, 3)
    lado = next(l for l in (1, -1) if faces.face(obra.p, s.id, l).normal[1] < -0.99)
    f = faces.face(obra.p, s.id, lado)
    assert f.largura == pytest.approx(8.15, abs=0.003) and f.letra == "" and f.ambiente == ""
    e = obra.lancar("tomada", 8.04, -0.15, "C1")                               # a 3,5 cm do canto de fora
    assert e.id in [x.id for x, _, _ in elevacao.pontos_da_face(obra.p, f)]


def test_v7_ilha_dentro_do_ambiente_entra_nas_elevacoes_dele(obra):
    obra.sala(0, 0, 6, 5)
    obra.paredes(((2.5, 2.5), (3.5, 2.5)))                                     # um tabique solto no meio
    achadas = [faces.face(obra.p, *x) for x in faces.faces_do_ambiente(obra.p, obra.pav, (1, 1))]
    longas = [f for f in achadas if abs(f.largura - 1.0) < 0.01]
    assert len(achadas) >= 6 and len(longas) == 2 and {round(f.normal[1]) for f in longas} == {1, -1}


# V8
def test_v8_eletrodutos_da_mesma_caixa_sobem_em_linhas_separadas(obra):
    obra.sala(0, 0, 4, 3)
    t = obra.lancar("tomada", 2.0, 0.15, "C1", altura=0.30)
    luzes = [obra.lancar("luz_teto", x, 1.5, "C1") for x in (1.0, 2.0, 3.0)]
    obra.liga(obra.quadro(0.15, 1.5), luzes[0], "C1")
    for luz in luzes:
        obra.liga(luz, t, "C1")
    v = elevacao_da(obra, (2, 1.5), (0, 1))
    subidas = [x.pontos for x in cena(obra, v) if x.tipo == "linha" and not x.extra.get("condutor") and x.item and x.item.startswith("d")]
    us = sorted(round(max(u for u, _ in pontos), 3) for pontos in subidas)
    assert len(us) == 3 and len(set(us)) == 3 and us[-1] - us[0] <= 0.2


# D1
def test_d1_os_ambientes_nao_sao_recalculados_a_cada_elevacao(obra, monkeypatch):
    obra.sala(0, 0, 8, 3)
    obra.paredes(((4, 0), (4, 3)))
    from eletricabim.modelo import geometria as geo
    chamadas = []
    original = geo.ambientes
    monkeypatch.setattr(geo, "ambientes", lambda *a: chamadas.append(1) or original(*a))
    itens = faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))
    for item in itens * 3:
        faces.face(obra.p, *item)
    assert len(chamadas) == 1
    obra.paredes(((6, 0), (6, 3)))                                             # mudou: recalcula
    faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))
    assert len(chamadas) == 2


def test_v8_anotacoes_das_subidas_juntas_nao_se_cobrem_nem_riscam_as_vizinhas(obra):
    obra.sala(0, 0, 4, 3)
    quadro = obra.quadro(3.0, 0.15, fases="Trifásico")
    for k in range(1, 6):
        obra.liga(quadro, obra.lancar("luz_teto", 0.5 + 0.5 * k, 1.5, f"C{k}"), f"C{k}")
    v = elevacao_da(obra, (2, 1.5), (0, 1))
    tracos = cena(obra, v, escala=25)
    textos = [caixa_do_texto(x) for x in tracos if x.extra.get("fiacao")]
    linhas = [LineString(x.pontos) for x in tracos if x.tipo == "linha" and not x.extra.get("condutor")
              and x.item and x.item.startswith("d")]
    assert len(textos) == 5 and len(linhas) == 5 and not sobrepostos(textos)
    assert not [1 for c in textos for l in linhas if l.intersects(c)]

