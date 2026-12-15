# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a8."""
import pytest

from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo.documento import Documento
from obra import Obra
from test_interface import comando, janela                                      # noqa: F401 (fixture)


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def nova(obra, a, b, **kw):
    return op.nova_parede(obra.p, obra.pav, a, b, **kw)


def areas(obra):
    return sorted(round(s.area, 2) for s in geo.ambientes(obra.p.paredes_do(obra.pav), []))


def recusa(obra, fn, trecho):
    doc, antes = Documento(obra.p), obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=trecho):
        doc.executar("x", fn)
    assert obra.p.para_dict() == antes


# -- 1: afinar uma parede não pode soltar a divisória que encosta na face dela --
def casa_com_divisoria_na_face(obra):
    lados = [nova(obra, a, b, espessura=0.25, tipo="tp25") for a, b in
             (((0, 0), (9, 0)), ((9, 0), (9, 4)), ((9, 4), (0, 4)), ((0, 4), (0, 0)))]
    divisoria = nova(obra, (3, 0.125), (3, 3.875), espessura=0.10)
    assert len(areas(obra)) == 2
    return lados, divisoria


@pytest.mark.parametrize("mudanca", ["tipo", "uma_parede", "outro_tipo"])
def test_afinar_a_parede_leva_junto_a_divisoria_que_encosta_na_face(obra, mudanca):
    lados, divisoria = casa_com_divisoria_na_face(obra)
    if mudanca == "tipo":
        op.alterar_tipo(obra.p, "tp25", espessura=0.15)
        extremos = (0.075, 3.925)
    elif mudanca == "uma_parede":
        op.alterar_parede(obra.p, lados[0].id, espessura=0.15)
        extremos = (0.075, 3.875)
    else:
        op.definir_tipo_parede(obra.p, [lados[0].id], "tp10")
        extremos = (0.05, 3.875)
    assert len(areas(obra)) == 2, areas(obra)
    d = obra.p.parede(divisoria.id)
    assert sorted((d.y1, d.y2)) == pytest.approx(extremos)


def test_engrossar_nao_mexe_na_divisoria_e_os_ambientes_continuam(obra):
    _, divisoria = casa_com_divisoria_na_face(obra)
    op.alterar_tipo(obra.p, "tp25", espessura=0.35)
    d = obra.p.parede(divisoria.id)
    assert (d.y1, d.y2) == pytest.approx((0.125, 3.875)) and len(areas(obra)) == 2


def test_divisoria_travada_impede_afinar(obra):
    lados, divisoria = casa_com_divisoria_na_face(obra)
    op.nova_camada(obra.p, "Fixa")
    obra.p.parede(divisoria.id).camada = "Fixa"
    obra.p.camada("Fixa").travada = True
    recusa(obra, lambda p: op.alterar_parede(p, lados[0].id, espessura=0.15), "travada")


# -- 2: encurtar um lado não pode deixar uma divisória pendurada para fora --
def sala_dividida(obra):
    lados = obra.sala(0, 0, 6, 4)
    divisoria = nova(obra, (4, 0), (4, 4))
    assert len(areas(obra)) == 2
    return lados, divisoria


@pytest.mark.parametrize("como", ["deslocar", "comprimento"])
def test_encurtar_alem_de_uma_divisoria_e_recusado(obra, catalogo, como):
    (baixo, direita, _, _), divisoria = sala_dividida(obra)
    if como == "deslocar":
        recusa(obra, lambda p: paredes.deslocar(p, catalogo, direita.id, 3.0), divisoria.id)
    else:
        recusa(obra, lambda p: paredes.mudar_comprimento(p, catalogo, baixo.id, 3.0), divisoria.id)


def test_encurtar_sem_passar_da_divisoria_continua_valendo(obra, catalogo):
    (_, direita, _, _), _ = sala_dividida(obra)
    paredes.deslocar(obra.p, catalogo, direita.id, 1.0)
    assert len(areas(obra)) == 2


# -- 3: ponto em camada travada não pode ser movido pela troca de espessura --
@pytest.mark.parametrize("como", ["tipo", "parede"])
def test_mudar_a_espessura_com_ponto_travado_e_recusado(obra, como):
    w = nova(obra, (0, 0), (4, 0), tipo="tp15")
    obra.lancar("tomada", 2.0, 0.2)
    obra.p.camada("Elétrica").travada = True
    if como == "tipo":
        recusa(obra, lambda p: op.alterar_tipo(p, "tp15", espessura=0.30), "travada")
    else:
        recusa(obra, lambda p: op.alterar_parede(p, w.id, espessura=0.30), "travada")
    op.alterar_parede(obra.p, w.id, altura=3.0)                  # a altura não move o ponto em planta
    assert obra.p.parede(w.id).altura == 3.0


# -- 4: espelhar no eixo de uma parede não pode duplicá-la --
def test_espelhar_pelo_eixo_de_um_lado_nao_duplica_a_parede(obra, catalogo):
    lados = obra.sala(0, 0, 4, 3)
    tomada = obra.lancar("tomada", 3.8, 1.5)
    ids = [w.id for w in lados] + [tomada.id]
    novos = paredes.espelhar(obra.p, catalogo, ids, (4, 0), (4, 3))
    assert len(obra.p.paredes) == 7 and areas(obra) == [round(3.85 * 2.85, 2)] * 2
    assert len(novos) == 4                                        # três paredes novas e a tomada
    copia = obra.p.elemento(novos[-1])
    assert (copia.x, copia.y) == pytest.approx((4.075, 1.5)) and copia.parede == lados[1].id
    paredes.deslocar(obra.p, catalogo, lados[1].id, 0.2)          # sem parede escondida atrapalhando
    assert len(areas(obra)) == 2


# -- 6: depois de escolher na barra, o que se digita vai para a linha de comando --
@pytest.mark.parametrize("campo", ["tipos", "linhas", "medidas"])
def test_escolher_na_barra_devolve_o_foco_a_linha_de_comando(janela, campo):       # noqa: F811
    pedidos = []
    janela.linha.setFocus = lambda *a: pedidos.append(True)
    comando(janela, "pr" if campo == "medidas" else "parede")
    getattr(janela.barra_opcoes, campo).activated.emit(0)
    assert pedidos


# -- 7: medida enorme é recusada --
@pytest.mark.parametrize("ferramenta, texto", [("rec", "@1000000;3"), ("parede", "@999999;0")])
def test_parede_enorme_e_recusada(janela, ferramenta, texto):                      # noqa: F811
    comando(janela, ferramenta)
    comando(janela, "0;0")
    comando(janela, texto)
    assert janela.doc.projeto.paredes == [] and "200" in janela.mensagem.text()
