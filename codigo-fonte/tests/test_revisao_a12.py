# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a12."""
import numpy as np
import pytest
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

from eletricabim.desenho import folha as fl
from eletricabim.desenho import ocultas, pintor_qt, solidos
from eletricabim.desenho.primitivas import Figura, Grupo, Texto
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from eletricabim.modelo.projeto import Fundo
from obra import Obra
from test_carimbo import medir, png
from test_folha import textos, todos
from test_interface import janela, sala                                        # noqa: F401 (fixture)
from test_interface_pranchas import pronto
from test_interface_vistas import criar_iso


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def iso(obra, **opcoes):
    v = vistas.nova(obra.p, "isometrica", obra.pav)
    if opcoes:
        vistas.alterar(obra.p, v.id, opcoes=opcoes)
    return v


def na_prancha(obra, v, retangulo=(20, 20, 300, 200)):
    folha = pr.nova_prancha(obra.p)
    return folha, pr.nova_janela(obra.p, folha.id, v.id, retangulo)


# -- 1: fora dos quatro cantos, os eixos x e y não estão na escala --
@pytest.mark.parametrize("giro, nos_eixos", [(225.0, True), (315.0, True), (45.0, True), (135.0, True),
                                             (0.0, False), (10.0, False), (90.0, False), (200.0, False),
                                             (226.0, False)])
def test_o_titulo_so_diz_nos_eixos_quando_e_verdade(obra, giro, nos_eixos):
    obra.sala()
    v = iso(obra, giro=giro)
    folha, j = na_prancha(obra, v)
    composta = fl.compor(obra.p, obra.cat, folha.id, medir)
    (titulo,) = [t for t in textos(composta.itens) if t.startswith("1  ISOMÉTRICO")]
    pagina = fl.pagina_da_vista(obra.p, obra.cat, v.id, medir, 50)
    (do_pdf,) = [t for t in textos(pagina.itens) if t.startswith("ISOMÉTRICO")]
    esperado = "nos eixos" if nos_eixos else "nas verticais"
    assert titulo.endswith(esperado) and do_pdf.endswith(esperado)
    assert ("escala-parcial" in [a.codigo for a in composta.avisos]) is (not nos_eixos)
    camera = ocultas.Camera(giro)
    x = np.linalg.norm(np.subtract(camera.projetar((1, 0, 0))[:2], camera.projetar((0, 0, 0))[:2]))
    assert bool(abs(x - 1.0) < 1e-6) is nos_eixos                # o título diz o que a geometria faz


def test_o_painel_explica_a_escala_fora_dos_cantos(janela, qapp):                 # noqa: F811
    ident = criar_iso(janela, qapp)
    assert "verticais" not in janela.painel_vista.avisos.text()
    janela.doc.executar("giro", lambda p: vistas.alterar(p, ident, opcoes={"giro": 20.0}))
    pronto(qapp)
    assert "verticais" in janela.painel_vista.avisos.text()


# -- 2: parede mais baixa não pode abrir sulco na mais alta --
def lados_inclinados(faces):
    return [f for f in faces if abs(f.normal[0]) > 0.05 and abs(f.normal[1]) > 0.05]


def parede_alta_inteira(faces, y, x0, x1, z0, z1, normal):
    """A face da parede alta, no trecho acima da baixa, cobre tudo sem falha."""
    partes = [Polygon([(q[0], q[2]) for q in f.aneis[0]], [[(q[0], q[2]) for q in a] for a in f.aneis[1:]])
              for f in faces if np.allclose(f.normal, normal, atol=1e-3) and abs(f.aneis[0][0][1] - y) < 0.001]
    alvo = box(x0, z0, x1, z1)
    return alvo.difference(unary_union(partes).buffer(0.002)).area < 1e-4


@pytest.mark.parametrize("corte", [None, 1.2, 2.0])
def test_mureta_em_t_nao_abre_sulco(obra, corte):
    obra.paredes(((0, 0), (5, 0)))
    op.nova_parede(obra.p, obra.pav, (2.5, 0), (2.5, 2), 0.15, 1.1)
    faces, arestas = solidos.paredes(obra.p, obra.pav, corte)
    assert lados_inclinados(faces) == []
    topo = 2.8 if corte is None else corte
    if topo > 1.1:
        for y, normal in ((0.075, (0, 1, 0)), (-0.075, (0, -1, 0))):
            assert parede_alta_inteira(faces, y, 0.0, 5.0, 1.101, topo, normal), (corte, y)
        assert not [1 for a, b in arestas if abs(a[0] - 2.5) < 0.1 and abs(b[0] - 2.5) < 0.001 and
                    abs(a[1] - 0.075) < 0.001 and abs(b[1]) < 0.001 and a[2] > 1.2]
    if corte is not None:
        tampa = unary_union([Polygon([(q[0], q[1]) for q in f.aneis[0]]) for f in faces if f.tampa])
        assert tampa.buffer(0.001).covers(box(0.01, -0.074, 4.99, 0.074))


def test_alturas_diferentes_no_canto_nao_deixam_ponta_em_esquadria(obra):
    obra.paredes(((0, 0), (4, 0)))
    op.nova_parede(obra.p, obra.pav, (4, 0), (4, 3), 0.15, 1.0)
    faces, _ = solidos.paredes(obra.p, obra.pav, None)
    altas = [f for f in lados_inclinados(faces) if max(q[2] for q in f.aneis[0]) > 1.05]
    assert altas == []


# -- 3: o fundo importado não sai deitado em planta sobre o isométrico --
def com_fundo(obra):
    obra.sala()
    obra.p.recursos["f.png"] = png(80, 40)
    obra.p.fundos.append(Fundo("f1", obra.pav, "imagem", "planta", "f.png", x=1.0, y=1.0, escala=0.05,
                               largura_px=80, altura_px=40, opacidade=0.4))


def test_fundo_ligado_nao_aparece_no_isometrico(obra):
    com_fundo(obra)
    v = iso(obra)
    vistas.alterar(obra.p, v.id, fundo=True)
    folha, _ = na_prancha(obra, v)
    for composta in (fl.compor(obra.p, obra.cat, folha.id, medir), fl.folha_da_vista(obra.p, obra.cat, v.id, medir),
                     fl.pagina_da_vista(obra.p, obra.cat, v.id, medir, 50)):
        assert [i for i in todos(composta.itens) if isinstance(i, Figura)] == []


def test_painel_e_barra_do_isometrico_nao_oferecem_o_fundo(janela, qapp):          # noqa: F811
    criar_iso(janela, qapp)
    assert "fundo" not in janela.painel_vista.campos
    janela.vistas.nova_planta()
    assert "fundo" in janela.painel_vista.campos


# -- 4: nenhum rótulo cortado ao meio --
def casa_rotulada(obra):
    obra.sala(0, 0, 6, 4)
    for x, y in ((0.1, 2.0), (5.9, 2.0), (3.0, 0.1), (3.0, 3.9), (5.9, 0.4), (0.4, 3.9)):
        obra.lancar("tomada", x, y, "C12")
    obra.lancar("luz_teto", 3.0, 2.0, "C1")


def caixa_real(t):
    """Onde as letras caem, pela largura medida e o alinhamento."""
    largura = pintor_qt.medir(t.texto, t.altura, t.negrito)
    x = t.x if t.alinhamento == "e" else t.x + t.w - largura if t.alinhamento == "d" else t.x + (t.w - largura) / 2
    return x, t.y, x + largura, t.y + t.h


@pytest.mark.parametrize("tipo, giro", [("isometrica", 225.0), ("isometrica", 45.0), ("isometrica", 315.0),
                                        ("planta", 0.0)])
def test_rotulos_inteiros_na_aba_e_no_pdf_da_vista(qapp, obra, tipo, giro):
    casa_rotulada(obra)
    v = vistas.nova(obra.p, tipo, obra.pav, detalhe="alto")
    if tipo == "isometrica":
        vistas.alterar(obra.p, v.id, opcoes={"giro": giro})
    for composta in (fl.folha_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir),
                     fl.pagina_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir, 100)):
        rotulos = [t for t in todos(composta.itens) if isinstance(t, Texto)]
        assert any("h=" in t.texto for t in rotulos)
        for t in rotulos:
            x0, y0, x1, y1 = caixa_real(t)
            assert x0 >= -0.05 and y0 >= -0.05 and x1 <= composta.largura + 0.05 and y1 <= composta.altura + 0.05, t.texto
        for g in (i for i in composta.itens if isinstance(i, Grupo)):
            gx, gy, gw, gh = g.recorte
            for t in (i for i in g.itens if isinstance(i, Texto)):
                x0, y0, x1, y1 = caixa_real(t)
                assert x0 >= gx - 0.05 and x1 <= gx + gw + 0.05 and y0 >= gy - 0.05 and y1 <= gy + gh + 0.05, t.texto


def test_na_janela_o_rotulo_sai_inteiro_ou_nao_sai(qapp, obra):
    casa_rotulada(obra)
    obra.lancar("luz_teto", 5.3, 3.0, "C12")                  # solta da parede: o rótulo vai para a direita
    v = vistas.nova(obra.p, "planta", obra.pav, detalhe="alto")
    folha, j = na_prancha(obra, v, (30, 30, 128, 90))
    pr.alterar_janela(obra.p, j.id, escala=50, automatica=False, mostrar_titulo=False)
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    (grupo,) = [i for i in composta.itens if isinstance(i, Grupo)]
    for t in (i for i in grupo.itens if isinstance(i, Texto)):        # o que fica no recorte está todo dentro
        x0, y0, x1, y1 = caixa_real(t)
        assert x0 >= 29.95 and x1 <= 158.05 and y0 >= 29.95 and y1 <= 120.05, t.texto
    soltos = [i for i in composta.itens if isinstance(i, Texto) and "-12-" in i.texto]
    assert soltos, "o rótulo da borda deveria sair inteiro, fora do recorte"
    for t in soltos:
        cx, cy = t.x + t.w / 2, t.y + t.h / 2
        assert 30 <= cx <= 158 and 30 <= cy <= 120
    pr.alterar_janela(obra.p, j.id, cx=30.0, cy=30.0)                    # enquadrado longe: nada vaza
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    assert not [i for i in composta.itens if isinstance(i, Texto) and "-12-" in i.texto]
