# SPDX-License-Identifier: GPL-3.0-or-later
"""Pilares e sapatas na planta, na prancha, no isométrico e nas elevações."""
import math

import pytest

from eletricabim.arquivos import pdf
from eletricabim.desenho import folha as fl
from eletricabim.desenho import ocultas, pintor_qt, planta
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.desenho.primitivas import Texto
from eletricabim.modelo import estrutura, faces
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra
from test_carimbo import medir
from test_folha import textos, todos
from test_pdf import abrir, escuros_na_linha, imagem


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def pilar(obra, x, y, **kw):
    return estrutura.novo_pilar(obra.p, obra.pav, (x, y), **kw)


def sapata(obra, x, y, **kw):
    return estrutura.nova_sapata(obra.p, obra.pav, (x, y), **kw)


def do_item(tracos, ident):
    return [t for t in tracos if t.item == ident]


def limites(tracos):
    xs = [x for t in tracos for x, _ in t.pontos]
    ys = [y for t in tracos for _, y in t.pontos]
    return min(xs), min(ys), max(xs), max(ys)


def formas(tracos, ident):
    return [t for t in do_item(tracos, ident) if t.tipo != "texto"]


def nomes(tracos, ident):
    return [t.texto for t in do_item(tracos, ident) if t.tipo == "texto"]


def vista(obra, tipo="planta", disciplina="tudo", **kw):
    return vistas.nova(obra.p, tipo, obra.pav, disciplina=disciplina, **kw)


def cena(obra, v):
    return desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50, "médio")


def test_planta_pilar_cheio_sobre_a_parede_e_sapata_tracejada(obra):
    obra.sala(0, 0, 4, 3)
    a, s = pilar(obra, 0.0, 0.0, largura=0.2, comprimento=0.4), sapata(obra, 0.0, 0.0)
    tracos = planta.cena(obra.p, obra.cat, obra.pav, 50, "médio")
    (cheio,) = formas(tracos, a.id)
    assert cheio.preencher == "parede" and cheio.fechado and cheio.camada == "Pilares"
    assert limites([cheio]) == pytest.approx((-0.1, -0.2, 0.1, 0.2))
    (linha,) = formas(tracos, s.id)
    assert linha.extra.get("tracejada") and linha.camada == "Fundações" and linha.pontos[0] == linha.pontos[-1]
    assert limites([linha]) == pytest.approx((-0.4, -0.4, 0.4, 0.4))
    assert nomes(tracos, a.id) == ["P1"] and nomes(tracos, s.id) == ["S1"]
    paredes_ate = max(i for i, t in enumerate(tracos) if t.preencher == "parede" and t.camada == "Paredes")
    assert tracos.index(cheio) > paredes_ate


@pytest.mark.parametrize("disciplina, tem_pilar, tem_sapata", [
    ("eletrica", True, False), ("arquitetura", True, False), ("estrutura", True, False), ("fundacoes", True, True),
    ("tudo", True, True)])
def test_cada_disciplina_mostra_o_que_deve(obra, disciplina, tem_pilar, tem_sapata):
    a, s = pilar(obra, 1.0, 1.0), sapata(obra, 3.0, 1.0)
    tracos = cena(obra, vista(obra, disciplina=disciplina))
    assert (bool(do_item(tracos, a.id)), bool(do_item(tracos, s.id))) == (tem_pilar, tem_sapata)


def test_escolher_pela_planta(obra):
    s_, *_ = obra.sala(0, 0, 4, 3)
    a, s = pilar(obra, 2.0, 0.0, largura=0.3, comprimento=0.3), sapata(obra, 2.0, 0.0)
    def em(x, y):
        return planta.escolher(obra.p, obra.cat, obra.pav, (x, y), 0.03, 50)
    assert em(2.0, 0.0) == a.id                       # o pilar vem antes da parede
    assert em(1.0, 0.0) == s_.id                      # a parede, antes da sapata
    assert em(2.3, 0.3) == s.id                       # dentro da sapata, longe do resto
    obra.p.camada("Fundações").visivel = False
    assert em(2.3, 0.3) is None


def test_em_1_50_o_lado_de_40_cm_mede_8_mm_no_pdf(qapp, obra, tmp_path):
    a = pilar(obra, 1.0, 1.0, largura=0.40, comprimento=0.40)
    v = vista(obra, disciplina="estrutura")
    folha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, folha.id, v.id, (30, 30, 100, 80))
    pr.alterar_janela(obra.p, j.id, escala=50, automatica=False)
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    (area,) = [i for i in todos(composta.itens) if getattr(i, "aneis", None) and
               abs((max(x for x, _ in i.aneis[0]) - min(x for x, _ in i.aneis[0])) - 8.0) < 0.05]
    pdf.exportar([composta], obra.p.recursos, tmp_path / "e.pdf")
    xs0, ys0 = zip(*area.aneis[0])
    img = imagem(abrir(tmp_path / "e.pdf"), 0, *pr.tamanho(folha))
    xs = [x for x in escuros_na_linha(img, min(ys0)) if min(xs0) - 3 < x < max(xs0) + 3]
    assert max(xs) - min(xs) == pytest.approx(8.0, abs=0.8) and "P1" in textos(composta.itens) and a.id


def test_nenhum_nome_cortado_na_aba_da_vista(qapp, obra):
    pilar(obra, 0.0, 0.0)
    sapata(obra, 4.0, 3.0, nome="SAPATA DO CANTO")
    v = vista(obra, disciplina="fundacoes")
    aba = fl.folha_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir)
    rotulos = [i for i in todos(aba.itens) if isinstance(i, Texto)]
    assert {"P1", "SAPATA DO CANTO"} <= {i.texto for i in rotulos}
    for i in rotulos:
        x0, y0, x1, y1 = fl._caixa_do_texto(i, pintor_qt.medir)
        assert x0 >= -0.01 and y0 >= -0.01 and x1 <= aba.largura + 0.01 and y1 <= aba.altura + 0.01, i.texto


# -- isométrico ------------------------------------------------------------------------

def alturas_no_desenho(obra, v, peca):
    """(menor, maior) z desenhado nas arestas verticais da peça, desfazendo a projeção."""
    camera = ocultas.Camera(vistas.opcao(v, "giro"))
    base = [camera.projetar((x, y, 0.0)) for x, y in estrutura.contorno(peca)]
    zs = []
    for t in formas(cena(obra, v), peca.id):
        for u, w in t.pontos:
            for bu, bv, _ in base:
                if abs(bu - u) < 1e-4:
                    zs.append((w - bv) / (camera.cima[2] * ocultas.AMPLIACAO))
    return min(zs), max(zs)


def test_isometrico_mostra_o_pilar_cortado_como_as_paredes(obra):
    a = pilar(obra, 2.0, 2.0, largura=0.3, comprimento=0.5)
    v = vista(obra, "isometrica", "eletrica")
    assert alturas_no_desenho(obra, v, a)[1] == pytest.approx(1.2, abs=0.02)      # corte padrão
    vistas.alterar(obra.p, v.id, opcoes={"paredes": "inteiras"})
    assert alturas_no_desenho(obra, v, a) == pytest.approx((0.0, 2.8), abs=0.02)
    assert formas(cena(obra, v), a.id)
    vistas.alterar(obra.p, v.id, camadas={"Pilares": False})
    assert not do_item(cena(obra, v), a.id)


def test_isometrico_o_pilar_esconde_o_que_esta_atras(obra):
    (w,) = obra.paredes(((0, 4), (6, 4)))
    v = vista(obra, "isometrica", "eletrica", opcoes={"giro": 270.0, "paredes": "inteiras"})   # olha do sul

    def comprimento_da_parede():
        return sum(math.dist(a, b) for t in cena(obra, v) if t.camada == "Paredes" and t.tipo == "linha"
                   for a, b in zip(t.pontos, t.pontos[1:]))
    antes = comprimento_da_parede()
    pilar(obra, 3.0, 1.0, largura=1.5, comprimento=0.3, altura=4.0)
    assert comprimento_da_parede() < antes - 0.5


def test_isometrico_sapata_so_com_a_camada_ligada(obra):
    s = sapata(obra, 2.0, 2.0, comprimento=0.5)      # quadrada, dois cantos cairiam na mesma coluna
    v = vista(obra, "isometrica", "eletrica")
    assert not do_item(cena(obra, v), s.id)
    vistas.alterar(obra.p, v.id, camadas={"Fundações": True})
    assert formas(cena(obra, v), s.id)
    assert alturas_no_desenho(obra, v, s) == pytest.approx((-1.30, -1.00), abs=0.02)   # o corte não a atinge


def test_isometrico_so_com_pecas_nao_fica_vazio(qapp, obra):
    pilar(obra, 2.0, 2.0)
    v = vista(obra, "isometrica", "eletrica")
    aba = fl.folha_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir)
    assert not [a for a in aba.avisos if a.codigo == "janela-vazia"]


# -- elevação interna ------------------------------------------------------------------

def elevacao_sul(obra):
    """Sala 4 × 3 pelos eixos; a face sul tem o canto esquerdo em x = 3,925 e olha para o norte."""
    obra.sala(0, 0, 4, 3)
    (item,) = [x for x in faces.faces_do_ambiente(obra.p, obra.pav, (2, 1.5))
               if faces.face(obra.p, *x).normal[1] > 0.99]
    w, lado, t = item
    return vista(obra, "elevacao", "eletrica", opcoes={"parede": w, "lado": lado, "t": t})


def test_elevacao_mostra_o_pilar_que_salta_da_face(obra):
    v = elevacao_sul(obra)
    saliente = pilar(obra, 2.925, 0.15, largura=0.30, comprimento=0.30)       # face da parede em y = 0,075
    embutido = pilar(obra, 1.0, 0.0, largura=0.15, comprimento=0.15)
    solto = pilar(obra, 2.0, 1.5)
    do_outro_lado = pilar(obra, 1.5, -0.2, largura=0.3, comprimento=0.3)
    tracos = cena(obra, v)
    assert limites(formas(tracos, saliente.id)) == pytest.approx((0.85, 0.0, 1.15, 2.8), abs=0.006)
    assert nomes(tracos, saliente.id) == ["P1"]
    for peca in (embutido, solto, do_outro_lado):
        assert not do_item(tracos, peca.id), peca.nome
    vistas.alterar(obra.p, v.id, camadas={"Pilares": False})
    assert not do_item(cena(obra, v), saliente.id)


def test_elevacao_o_ponto_atras_do_pilar_continua(obra):
    v = elevacao_sul(obra)
    tomada = obra.lancar("tomada", 2.925, 0.15, "C1", altura=0.30)
    pilar(obra, 2.925, 0.15, largura=0.30, comprimento=0.30)
    tracos = cena(obra, v)
    assert do_item(tracos, tomada.id)
    primeiro_do_ponto = min(i for i, t in enumerate(tracos) if t.item == tomada.id)
    assert primeiro_do_ponto > max(i for i, t in enumerate(tracos) if t.item == obra.p.pilares[0].id)


def test_pe_direito_mudado_depois(obra):
    v = elevacao_sul(obra)
    sem_altura = pilar(obra, 2.925, 0.15, largura=0.3, comprimento=0.3)
    com_altura = pilar(obra, 1.0, 0.15, largura=0.3, comprimento=0.3, altura=2.2)
    obra.p.pavimento(obra.pav).pe_direito = 3.4
    tracos = cena(obra, v)
    assert limites(formas(tracos, sem_altura.id))[3] == pytest.approx(3.4)
    assert limites(formas(tracos, com_altura.id))[3] == pytest.approx(2.2)


def test_excluir_pilar_atualiza_prancha_isometrico_e_elevacao(obra):
    v = elevacao_sul(obra)
    a = pilar(obra, 2.925, 0.15, largura=0.3, comprimento=0.3)
    iso = vista(obra, "isometrica", "eletrica")
    folha = pr.nova_prancha(obra.p)
    for k, alvo in enumerate((v, iso)):
        pr.nova_janela(obra.p, folha.id, alvo.id, (20 + 130 * k, 30, 120, 100))
    assert textos(fl.compor(obra.p, obra.cat, folha.id, medir).itens).count("P1") == 1       # o isométrico não nomeia
    op.excluir(obra.p, [a.id])
    assert "P1" not in textos(fl.compor(obra.p, obra.cat, folha.id, medir).itens)
    assert not do_item(cena(obra, v), a.id) and not do_item(cena(obra, iso), a.id)


def test_elevacao_pilar_estreito_no_canto_leva_o_nome_ao_lado(qapp, obra):
    v = elevacao_sul(obra)
    cantos_ = [pilar(obra, x, 0.0, largura=0.20, comprimento=0.20) for x in (4.0, 0.0)]    # salta 2,5 cm
    tracos = cena(obra, v)
    for peca in cantos_:
        x0, _, x1, _ = limites(formas(tracos, peca.id))
        (rotulo,) = [t for t in do_item(tracos, peca.id) if t.tipo == "texto"]
        meia = len(rotulo.texto) * rotulo.altura * 0.3
        u = rotulo.pontos[0][0]
        assert u - meia >= x1 if x0 < 0.01 else u + meia <= x0, (peca.nome, x0, x1, u)


def test_isometrico_sem_tracos_das_paredes_dentro_do_topo_do_pilar(obra):
    obra.sala(0, 0, 4, 3)
    cantos_ = [pilar(obra, x, y, largura=0.20, comprimento=0.20) for x, y in ((0, 0), (4, 0), (4, 3), (0, 3))]
    v = vista(obra, "isometrica", "eletrica", opcoes={"paredes": "inteiras"})
    camera = ocultas.Camera(vistas.opcao(v, "giro"))
    from shapely.geometry import LineString, Polygon
    das_paredes = [LineString(t.pontos) for t in cena(obra, v) if t.camada == "Paredes" and t.tipo == "linha"]
    for peca in cantos_:
        topo = Polygon([camera.projetar((x, y, 2.8))[:2] for x, y in estrutura.contorno(peca)]).buffer(-0.01)
        assert sum(linha.intersection(topo).length for linha in das_paredes) < 0.002, peca.nome
