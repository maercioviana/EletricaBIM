# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from eletricabim.modelo import operacoes as op
from eletricabim.modelo.documento import Documento
from eletricabim.modelo.projeto import Projeto


def pav(p):
    return p.pavimentos[0].id


def sala(p):
    """Quatro paredes de eixo 4 x 3 m."""
    cantos = [(0, 0), (4, 0), (4, 3), (0, 3), (0, 0)]
    return [op.nova_parede(p, pav(p), a, b).id for a, b in zip(cantos, cantos[1:])]


def test_ida_e_volta_do_dicionario(projeto, catalogo):
    ids = sala(projeto)
    op.nova_abertura(projeto, ids[0], "porta", 2.0, 0.9, 2.1, 0.0)
    op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    d = projeto.para_dict()
    assert Projeto.de_dict(d, {}).para_dict() == d


def test_desfazer_e_refazer_restauram_exatamente(projeto):
    doc = Documento(projeto)
    antes = projeto.para_dict()
    doc.executar("sala", sala)
    depois = projeto.para_dict()
    assert doc.modificado
    doc.desfazer()
    assert projeto.para_dict() == antes and not doc.modificado
    doc.refazer()
    assert projeto.para_dict() == depois


def test_salvo_e_desfeito_conta_como_modificado(projeto):
    doc = Documento(projeto)
    doc.executar("sala", sala)
    doc.marcar_salvo()
    assert not doc.modificado
    doc.desfazer()
    assert doc.modificado
    doc.refazer()
    assert not doc.modificado


def test_operacao_com_erro_nao_deixa_mudanca(projeto):
    doc = Documento(projeto)
    antes = projeto.para_dict()

    def quebrada(p):
        sala(p)
        raise RuntimeError("falhou")
    with pytest.raises(RuntimeError):
        doc.executar("x", quebrada)
    assert projeto.para_dict() == antes and not doc.pode_desfazer


def test_interruptor_encosta_na_parede_e_olha_para_o_lado_clicado(projeto, catalogo):
    sala(projeto)
    dentro = op.novo_elemento(projeto, catalogo, "interruptor", pav(projeto), 1.0, 0.3)
    fora = op.novo_elemento(projeto, catalogo, "interruptor", pav(projeto), 2.0, -0.3)
    assert (dentro.x, dentro.y, dentro.angulo) == pytest.approx((1.0, 0.075, 0.0))
    assert (fora.x, fora.y, fora.angulo % 360) == pytest.approx((2.0, -0.075, 180.0))
    assert dentro.params["altura"] == pytest.approx(1.10)


def test_elemento_de_teto_nao_gruda_na_parede(projeto, catalogo):
    sala(projeto)
    luz = op.novo_elemento(projeto, catalogo, "luz_teto", pav(projeto), 1.0, 0.3)
    assert (luz.x, luz.y, luz.parede) == (1.0, 0.3, None)


def test_girar_a_parede_leva_o_ponto_junto(projeto, catalogo):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    e = op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    op.girar(projeto, catalogo, [w.id], (0, 0), 90)
    assert (e.x, e.y, e.angulo % 360) == pytest.approx((-0.075, 1.0, 90.0), abs=1e-6)


def test_girar_parede_e_ponto_juntos_nao_gira_duas_vezes(projeto, catalogo):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    e = op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    op.mover(projeto, catalogo, [w.id, e.id], 2.0, 1.0)
    assert (e.x, e.y) == pytest.approx((3.0, 1.075))


def test_mover_o_ponto_para_longe_solta_e_para_perto_prende(projeto, catalogo):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    e = op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    op.mover(projeto, catalogo, [e.id], 0.0, 3.0)
    assert e.parede is None
    op.mover(projeto, catalogo, [e.id], 0.0, -2.9)
    assert e.parede == w.id and e.y == pytest.approx(0.075)


def test_excluir_parede_remove_aberturas_e_solta_elementos(projeto, catalogo):
    ids = sala(projeto)
    ab = op.nova_abertura(projeto, ids[0], "porta", 3.0, 0.9, 2.1, 0.0)
    e = op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    op.excluir(projeto, [ids[0]])
    assert projeto.abertura(ab.id) is None
    assert e.parede is None and (e.x, e.y) == pytest.approx((1.0, 0.075))


@pytest.mark.parametrize("centro,largura", [(0.2, 0.9), (3.9, 0.9), (2.0, 5.0)])
def test_abertura_fora_da_parede_e_recusada(projeto, centro, largura):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    with pytest.raises(op.ErroOperacao):
        op.nova_abertura(projeto, w.id, "porta", centro, largura, 2.1, 0.0)


def test_aberturas_sobrepostas_sao_recusadas(projeto):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    op.nova_abertura(projeto, w.id, "porta", 1.0, 0.9, 2.1, 0.0)
    with pytest.raises(op.ErroOperacao):
        op.nova_abertura(projeto, w.id, "janela", 1.5, 1.2, 1.0, 1.1)


def test_arrastar_ponta_que_corta_abertura_e_recusado(projeto):
    doc = Documento(projeto)
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    op.nova_abertura(projeto, w.id, "porta", 3.0, 0.9, 2.1, 0.0)
    with pytest.raises(op.ErroOperacao):
        doc.executar("ponta", lambda p: op.mover_ponta(p, w.id, 1, (2.0, 0.0)))
    assert projeto.parede(w.id).x2 == 4


def test_parede_de_comprimento_zero_e_recusada(projeto):
    with pytest.raises(op.ErroOperacao):
        op.nova_parede(projeto, pav(projeto), (1, 1), (1, 1.01))


def test_excluir_pavimento_remove_tudo_dele(projeto, catalogo):
    sup = op.novo_pavimento(projeto, "Superior", 2.9)
    op.nova_parede(projeto, sup.id, (0, 0), (4, 0))
    op.novo_elemento(projeto, catalogo, "tomada", sup.id, 1.0, 0.2)
    op.excluir_pavimento(projeto, sup.id)
    assert not projeto.paredes and not projeto.elementos


def test_ultimo_pavimento_nao_pode_ser_excluido(projeto):
    with pytest.raises(op.ErroOperacao):
        op.excluir_pavimento(projeto, pav(projeto))


def test_camada_em_uso_nao_pode_ser_excluida_e_renomear_leva_os_itens(projeto):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    with pytest.raises(op.ErroOperacao):
        op.excluir_camada(projeto, w.camada)
    op.renomear_camada(projeto, "Paredes", "Alvenaria")
    assert w.camada == "Alvenaria" and projeto.camada("Alvenaria")


def test_item_em_camada_travada_nao_muda(projeto, catalogo):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    projeto.camada("Paredes").travada = True
    for acao in (lambda: op.mover(projeto, catalogo, [w.id], 1, 0), lambda: op.excluir(projeto, [w.id]),
                 lambda: op.girar(projeto, catalogo, [w.id], (0, 0), 90),
                 lambda: op.mover_ponta(projeto, w.id, 1, (5, 0))):
        with pytest.raises(op.ErroOperacao):
            acao()
    assert (w.x1, w.x2) == (0, 4)


def test_camada_ativa_recebe_os_novos_itens(projeto, catalogo):
    assert op.novo_elemento(projeto, catalogo, "tomada_rj45", pav(projeto), 0, 0).camada == "Dados"
    op.nova_camada(projeto, "Provisória", "#ff0000")
    projeto.camada_ativa = "Provisória"
    assert op.novo_elemento(projeto, catalogo, "tomada_rj45", pav(projeto), 0, 0).camada == "Provisória"


def test_copiar_leva_aberturas_e_ancoragem_mas_nao_o_circuito(projeto, catalogo):
    w = op.nova_parede(projeto, pav(projeto), (0, 0), (4, 0))
    op.nova_abertura(projeto, w.id, "porta", 3.0, 0.9, 2.1, 0.0)
    e = op.novo_elemento(projeto, catalogo, "tomada", pav(projeto), 1.0, 0.2)
    e.params["circuito"] = "C1"
    novos = op.copiar(projeto, catalogo, [w.id, e.id], 0.0, 5.0)
    assert len(projeto.paredes) == 2 and len(projeto.aberturas) == 2
    copia = projeto.elemento(novos[1])
    assert copia.parede == novos[0] and copia.params["circuito"] == "" and copia.y == pytest.approx(5.075)
    assert e.params["circuito"] == "C1"
