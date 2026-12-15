# SPDX-License-Identifier: GPL-3.0-or-later
"""Vigas e lajes na planta, na prancha, no isométrico e nas elevações."""
import pytest

from eletricabim.arquivos import pdf
from eletricabim.desenho import folha as fl
from eletricabim.desenho import ocultas, pintor_qt, planta
from eletricabim.modelo import estrutura
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from test_estrutura_desenho import (cena, do_item, elevacao_sul, formas, limites, nomes, obra, vista)  # noqa: F401
from test_folha import textos, todos
from test_pdf import abrir, escuros_na_linha, imagem


def viga(obra, a, b, **kw):                                                        # noqa: F811
    return estrutura.nova_viga(obra.p, obra.pav, a, b, **kw)


def laje(obra, pontos=((0, 0), (3, 0), (3, 3), (0, 3)), **kw):                     # noqa: F811
    return estrutura.nova_laje(obra.p, obra.pav, pontos, **kw)


def planta_(obra):                                                                 # noqa: F811
    return planta.cena(obra.p, obra.cat, obra.pav, 50, "médio")


def test_planta_viga_em_duas_linhas_tracejadas_com_nome_e_secao(obra):             # noqa: F811
    v = viga(obra, (0, 0), (3, 0))
    tracos = planta_(obra)
    linhas = formas(tracos, v.id)
    assert len(linhas) == 2 and all(t.tipo == "linha" and t.extra.get("tracejada") and not t.fechado for t in linhas)
    assert sorted(round(t.pontos[0][1], 4) for t in linhas) == [-0.075, 0.075]
    assert limites(linhas) == pytest.approx((0.0, -0.075, 3.0, 0.075))
    assert nomes(tracos, v.id) == ["V1 15×40"]
    estrutura.alterar(obra.p, [v.id], largura=0.125)
    assert nomes(planta_(obra), v.id) == ["V1 12,5×40"]


def test_planta_laje_so_o_contorno_com_nome_e_espessura(obra):                     # noqa: F811
    obra.sala(0, 0, 3, 3)
    l = laje(obra)
    tracos = planta_(obra)
    (linha,) = formas(tracos, l.id)
    assert linha.tipo == "linha" and linha.preencher is None and linha.pontos[0] == linha.pontos[-1]
    assert limites([linha]) == pytest.approx((0.0, 0.0, 3.0, 3.0))
    assert nomes(tracos, l.id) == ["L1 h=12"]


def test_rotulo_de_laje_em_L_cai_dentro_dela(obra):                                # noqa: F811
    from shapely.geometry import Point, Polygon
    l = laje(obra, ((0, 0), (4, 0), (4, 0.6), (0.6, 0.6), (0.6, 4), (0, 4)))
    (texto,) = [t for t in do_item(planta_(obra), l.id) if t.tipo == "texto"]
    assert Polygon(estrutura.contorno(l)).contains(Point(texto.pontos[0]))


@pytest.mark.parametrize("disciplina, tem", [("estrutura", True), ("tudo", True), ("arquitetura", False),
                                             ("eletrica", False), ("fundacoes", False)])
def test_disciplinas_da_planta(obra, disciplina, tem):                             # noqa: F811
    v, l = viga(obra, (0, 0), (3, 0)), laje(obra)
    tracos = cena(obra, vista(obra, disciplina=disciplina))
    assert (bool(do_item(tracos, v.id)), bool(do_item(tracos, l.id))) == (tem, tem)


def test_escolher_pela_planta_sem_roubar_a_parede_nem_o_comodo(obra):              # noqa: F811
    obra.sala(0, 0, 4, 3)
    parede = obra.p.paredes[0]
    v = viga(obra, (0, 0), (4, 0))                                                 # sobre a parede de baixo
    l = laje(obra, ((0.3, 0.3), (3.7, 0.3), (3.7, 2.7), (0.3, 2.7)))

    def em(x, y):
        return planta.escolher(obra.p, obra.cat, obra.pav, (x, y), 0.07, 50)
    assert em(2.0, 0.0) == parede.id                  # no meio, a parede
    assert em(2.0, 0.075) == v.id                     # na linha tracejada, a viga
    assert em(2.0, 0.3) == l.id                       # no contorno, a laje
    assert em(2.0, 1.5) not in (l.id, v.id)           # o miolo da laje não é dela


def test_em_1_50_a_viga_de_3_m_mede_60_mm_no_pdf(qapp, obra, tmp_path):            # noqa: F811
    viga(obra, (0, 0), (3, 0), largura=0.4)
    v = vista(obra, disciplina="estrutura")
    folha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, folha.id, v.id, (30, 30, 100, 80))
    pr.alterar_janela(obra.p, j.id, escala=50, automatica=False)
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    linhas = [i for i in todos(composta.itens) if getattr(i, "tracejada", False)
              and abs(abs(i.pontos[-1][0] - i.pontos[0][0]) - 60.0) < 0.05]
    assert len(linhas) == 2 and "V1 40×40" in textos(composta.itens)
    pdf.exportar([composta], obra.p.recursos, tmp_path / "v.pdf")
    y = linhas[0].pontos[0][1]
    x0, x1 = sorted(q[0] for q in linhas[0].pontos)
    img = imagem(abrir(tmp_path / "v.pdf"), 0, *pr.tamanho(folha))
    xs = [x for x in escuros_na_linha(img, y) if x0 - 3 < x < x1 + 3]
    assert max(xs) - min(xs) == pytest.approx(60.0, abs=3.0)                       # tracejada: o último vão falta


# -- isométrico ------------------------------------------------------------------------

def alturas(obra, v, peca):                                                        # noqa: F811
    """(menor, maior) z das arestas desenhadas, comparando com a projeção dos cantos no nível 0."""
    camera = ocultas.Camera(vistas.opcao(v, "giro"))
    base = [camera.projetar((x, y, 0.0)) for x, y in estrutura.contorno(peca)]
    zs = [(w - bv) / (camera.cima[2] * ocultas.AMPLIACAO) for t in formas(cena(obra, v), peca.id)
          for u, w in t.pontos for bu, bv, _ in base if abs(bu - u) < 1e-4]
    return min(zs), max(zs)


def test_isometrico_viga_em_volume_respeitando_o_corte(obra):                      # noqa: F811
    v_ = viga(obra, (0, 1), (3, 1), largura=0.3)
    iso = vista(obra, "isometrica", "eletrica")
    assert not do_item(cena(obra, iso), v_.id)                                     # toda acima do corte de 1,20
    vistas.alterar(obra.p, iso.id, opcoes={"paredes": "inteiras"})
    assert alturas(obra, iso, v_) == pytest.approx((2.4, 2.8), abs=0.02)
    vistas.alterar(obra.p, iso.id, camadas={"Vigas": False})
    assert not do_item(cena(obra, iso), v_.id)


def test_isometrico_laje_comeca_desligada_em_qualquer_disciplina(obra):            # noqa: F811
    l = laje(obra, posicao="piso")
    for disciplina in ("eletrica", "tudo", "estrutura"):
        iso = vista(obra, "isometrica", disciplina)
        assert not do_item(cena(obra, iso), l.id), disciplina
    vistas.alterar(obra.p, iso.id, camadas={"Lajes": True})
    assert formas(cena(obra, iso), l.id)


def test_isometrico_laje_ligada_esconde_como_um_volume(obra):                      # noqa: F811
    (w,) = obra.paredes(((0, 1.5), (3, 1.5)))
    iso = vista(obra, "isometrica", "eletrica", opcoes={"paredes": "inteiras"})
    laje(obra, ((-1, -1), (4, -1), (4, 4), (-1, 4)))

    def das_paredes():
        return sum(len(t.pontos) for t in cena(obra, iso) if t.camada == "Paredes" and t.tipo == "linha")
    antes = das_paredes()
    vistas.alterar(obra.p, iso.id, camadas={"Lajes": True})
    assert das_paredes() < antes


# -- elevação interna ------------------------------------------------------------------

def test_elevacao_viga_rente_ou_saliente_aparece_como_faixa(obra):                 # noqa: F811
    iso = elevacao_sul(obra)                                                       # face em y = 0,075
    rente = viga(obra, (0.0, 0.0), (4.0, 0.0))                                     # mesma largura da parede
    saliente = viga(obra, (1.0, 0.1), (3.0, 0.1), largura=0.2, topo=2.0, altura=0.3)
    solta = viga(obra, (0.0, 1.5), (4.0, 1.5))
    do_outro_lado = viga(obra, (0.0, -0.3), (4.0, -0.3))
    de_costas = viga(obra, (0.0, -0.05), (4.0, -0.05), largura=0.05)               # embutida, longe da face
    tracos = cena(obra, iso)
    assert limites(formas(tracos, rente.id)) == pytest.approx((0.0, 2.4, 3.85, 2.8), abs=0.006)
    assert limites(formas(tracos, saliente.id)) == pytest.approx((0.925, 1.7, 2.925, 2.0), abs=0.006)
    assert nomes(tracos, rente.id) == ["V1"]
    for peca in (solta, do_outro_lado, de_costas):
        assert not do_item(tracos, peca.id), peca.nome


def test_elevacao_nao_mostra_laje(obra):                                           # noqa: F811
    iso = elevacao_sul(obra)
    l = laje(obra, posicao="nivel", nivel=1.0)
    vistas.alterar(obra.p, iso.id, camadas={"Lajes": True})
    assert not do_item(cena(obra, iso), l.id)


def test_excluir_atualiza_a_prancha(obra):                                         # noqa: F811
    v_, l = viga(obra, (0, 0), (3, 0)), laje(obra)
    folha = pr.nova_prancha(obra.p)
    pr.nova_janela(obra.p, folha.id, vista(obra, disciplina="estrutura").id, (30, 30, 150, 110))

    def tem():
        t = " ".join(textos(fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir).itens))
        return "V1" in t, "L1" in t
    assert tem() == (True, True)
    op.excluir(obra.p, [v_.id, l.id])
    assert tem() == (False, False)
