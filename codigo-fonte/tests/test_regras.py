# SPDX-License-Identifier: GPL-3.0-or-later
"""Regras de ligação da seção 3 do documento dos eletrodutos."""
import pytest

from eletricabim.modelo import eletrico as el
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import regras
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def cena(obra):
    """Sala 8x4, quadro, duas luzes (C1 e C2), tomada de cada circuito na parede de baixo, arandela de C1."""
    obra.sala()
    o = dict(qd=obra.quadro(),
             l1=obra.lancar("luz_teto", 2, 2, "C1"), l2=obra.lancar("luz_teto", 6, 2, "C2"),
             t1=obra.lancar("tomada", 1.0, 0.2, "C1"), t2=obra.lancar("tomada", 5.0, 0.2, "C2"),
             t1b=obra.lancar("tomada", 2.5, 0.2, "C1"), ar=obra.lancar("arandela", 4.0, 0.2, "C1"))
    return o


def codigos(obra, d):
    return {x.codigo for x in regras.problemas(obra.p, obra.cat, d)}


def recusa(obra, a, b, circuito, trecho_do_texto):
    n = len(obra.p.eletrodutos)
    with pytest.raises(op.ErroOperacao, match=trecho_do_texto):
        obra.liga(a, b, circuito)
    assert len(obra.p.eletrodutos) == n


def test_papeis(obra):
    o = cena(obra)
    solta = obra.lancar("caixa_passagem", 4, 2)
    colada = obra.lancar("caixa_passagem", 7, 3.9)
    assert solta.params["local"] == "teto" and solta.params["altura"] == pytest.approx(2.8) and solta.parede is None
    assert colada.params["local"] == "parede" and colada.parede
    papeis = [regras.papel(obra.p, obra.cat, e) for e in (o["qd"], o["l1"], solta, colada, o["t1"], o["ar"])]
    assert papeis == ["quadro", "passagem_teto", "passagem_teto", "caixa_parede", "parede", "arandela"]
    assert ed.eh_teto(obra.cat, solta) and not ed.eh_teto(obra.cat, colada)
    solta.params.pop("local")                       # arquivo antigo: solta na altura do pé-direito
    assert regras.papel(obra.p, obra.cat, solta) == "passagem_teto"


def test_interruptor_pertence_aos_circuitos_de_todos_os_seus_comandos(obra):
    o = cena(obra)
    s = obra.lancar("interruptor", 3.2, 0.2)
    obra.comando(o["l1"], s)
    assert regras.circuitos_do_ponto(obra.p, obra.cat, s) == {"C1"}
    obra.comando(o["l2"], s)
    assert regras.circuitos_do_ponto(obra.p, obra.cat, s) == {"C1", "C2"}


def test_cria_com_circuito_curva_e_via(obra):
    o = cena(obra)
    laje = obra.liga(o["qd"], o["l1"], "C1")
    parede = obra.liga(o["t1"], o["t1b"])                      # circuito certo pelas pontas
    assert (laje.circuito, laje.via, laje.tipo, laje.vertices) == ("C1", "laje", "circuito", [])
    assert laje.curva == [[pytest.approx(1 / 3), pytest.approx(0.15)], [pytest.approx(2 / 3), pytest.approx(0.15)]]
    assert (parede.circuito, parede.via) == ("C1", "parede") and abs(parede.curva[0][1]) == pytest.approx(0.10)
    plano = ed.pontos_em_planta(obra.p, parede)
    assert max(y for _, y in plano) > o["t1"].y + 0.05        # o arco sai para o lado do ponto (dentro da sala)
    assert ed.comprimento_horizontal(obra.p, parede) <= 1.02 * abs(o["t1b"].x - o["t1"].x)


def test_sem_circuito_certo_exige_escolha(obra):
    o = cena(obra)
    with pytest.raises(op.ErroOperacao, match="circuito"):
        obra.liga(o["qd"], o["l1"])                             # luz de teto pode ser só passagem
    assert regras.circuito_sugerido(obra.p, obra.cat, o["qd"], o["l1"]) == ("C1", False)
    assert regras.circuito_sugerido(obra.p, obra.cat, o["l1"], o["l2"]) == ("C2", False)
    assert regras.circuito_sugerido(obra.p, obra.cat, o["l2"], o["t1"]) == ("C1", True)
    assert regras.circuito_sugerido(obra.p, obra.cat, o["t1"], o["l2"]) == ("C1", True)


def test_um_eletroduto_por_circuito_entre_as_mesmas_caixas(obra):
    o = cena(obra)
    obra.liga(o["l1"], o["l2"], "C1")
    obra.liga(o["l1"], o["l2"], "C2")
    recusa(obra, o["l2"], o["l1"], "C1", "já estão ligadas")


def test_recusas(obra):
    o = cena(obra)
    recusa(obra, o["l2"], o["t2"], "C1", "outro circuito")
    obra.liga(o["qd"], o["l1"], "C1")
    recusa(obra, o["qd"], o["l2"], "C1", "uma saída")
    obra.liga(o["l1"], o["ar"], "C1")
    recusa(obra, o["t1b"], o["ar"], "C1", "fim de linha")
    obra.quadro(7.8, 2.0, "QD-2")
    recusa(obra, obra.p.elementos[-1], o["l1"], "C1", "outro quadro")


def test_trecho_de_parede_evita_janela_e_porta_e_ignora_a_ordem(obra):
    w = obra.sala()[0]
    tom = obra.lancar("tomada", 1.0, 0.2, "C1", altura=0.3)
    ar = obra.lancar("arandela", 5.0, 0.2, "C1", altura=2.0)
    assert regras.trecho_parede(obra.p, obra.cat, tom, ar) == pytest.approx(0.3)
    janela = op.nova_abertura(obra.p, w.id, "janela", 3.0, 1.0, 1.0, 1.0)      # de 1,0 a 2,0 m
    assert regras.trecho_parede(obra.p, obra.cat, tom, ar) == pytest.approx(0.3)
    op.excluir(obra.p, [janela.id])
    baixa = op.nova_abertura(obra.p, w.id, "janela", 3.0, 1.0, 1.0, 0.0)       # tapa a altura de baixo
    assert regras.trecho_parede(obra.p, obra.cat, ar, tom) == pytest.approx(2.0)
    op.excluir(obra.p, [baixa.id])
    op.nova_abertura(obra.p, w.id, "porta", 3.0, 0.8, 2.1, 0.0)
    assert regras.trecho_parede(obra.p, obra.cat, tom, ar) is None
    assert regras.trecho_parede(obra.p, obra.cat, ar, tom) is None
    d = obra.liga(tom, ar)
    assert d.via == "laje" and "laje-outro-comodo" in codigos(obra, d)


@pytest.mark.parametrize("caso", ["outra parede", "outra face", "duas arandelas", "luz de teto"])
def test_trecho_de_parede_nao_permitido(obra, caso):
    obra.sala()
    a = obra.lancar("tomada", 1.0, 0.2, "C1")
    if caso == "outra parede":
        b = obra.lancar("tomada", 7.8, 2.0, "C1")
    elif caso == "outra face":
        b = obra.lancar("tomada", 2.0, -0.2, "C1")
    elif caso == "duas arandelas":
        a = obra.lancar("arandela", 3.0, 0.2, "C1")
        b = obra.lancar("arandela", 4.0, 0.2, "C1")
    else:
        b = obra.lancar("luz_teto", 2.0, 2.0, "C1")
    assert regras.trecho_parede(obra.p, obra.cat, a, b) is None


def test_avisos_no_trecho_que_ficou_proibido(obra):
    o = cena(obra)
    d = obra.liga(o["t1"], o["t1b"])
    assert codigos(obra, d) == set()
    op.nova_abertura(obra.p, o["t1"].parede, "porta", 1.75, 0.8, 2.1, 0.0)
    assert codigos(obra, d) == {"parede-proibida"}
    el.atribuir(obra.p, obra.cat, [o["t1b"].id], "C2")
    assert "ponto-de-outro-circuito" in codigos(obra, d)


def test_avisos_de_anel_e_de_teto_de_outro_circuito(obra):
    o = cena(obra)
    cam = obra.lancar("ap_wifi", 4, 3)
    assert regras.tipo_de_trecho(obra.cat, o["l1"], cam) == "outro"
    a = obra.liga(o["qd"], o["l1"], "C1")
    obra.liga(o["l1"], o["l2"], "C1")
    c = obra.liga(o["l2"], o["qd"], "C2")
    assert "anel" not in codigos(obra, a) and codigos(obra, c) == set()
    caixa = obra.lancar("caixa_passagem", 4, 1)
    obra.liga(o["l1"], caixa, "C1")
    d = obra.liga(caixa, o["l2"], "C1")
    assert "anel" in codigos(obra, d)


def test_alimentador_e_dados_sem_circuito(obra):
    o = cena(obra)
    qd2 = obra.quadro(7.8, 2.0, "QD-2")
    d = obra.liga(o["qd"], qd2)
    assert (d.tipo, d.circuito) == ("alimentador", "") and d.curva
    dados = obra.lancar("tomada_rj45", 6.0, 3.8)
    e = obra.liga(o["l2"], dados)
    assert (e.tipo, e.circuito) == ("outro", "") and regras.problemas(obra.p, obra.cat, e) == []


def test_trocar_circuito_valida_e_mover_controle_marca_manual(obra):
    o = cena(obra)
    d = obra.liga(o["l1"], o["l2"], "C1", automatico=True)
    ed.definir_circuito(obra.p, obra.cat, d.id, "C2")
    assert obra.p.eletroduto(d.id).circuito == "C2" and not obra.p.eletroduto(d.id).automatico
    t = obra.liga(o["l1"], o["t1"])
    with pytest.raises(op.ErroOperacao):
        ed.definir_circuito(obra.p, obra.cat, t.id, "C2")
    assert obra.p.eletroduto(t.id).circuito == "C1"
    antes = ed.comprimento(obra.p, obra.p.eletroduto(d.id))
    ed.mover_controle(obra.p, d.id, 0, (3.0, 3.8))
    d = obra.p.eletroduto(d.id)
    assert ed.curva_em_planta(obra.p, d)[1] == pytest.approx((3.0, 3.8)) and ed.comprimento(obra.p, d) > antes


def test_fiacao_manual_so_do_circuito_do_trecho(obra):
    o = cena(obra)
    d = obra.liga(o["l1"], o["l2"], "C1")
    with pytest.raises(op.ErroOperacao, match="circuito"):
        ed.definir_fiacao(obra.p, d.id, [["C2", "fase"]])
    ed.definir_fiacao(obra.p, d.id, [["C1", "fase"], ["C1", "PE"]])


def test_converter_trecho_antigo_em_curva(obra):
    o = cena(obra)
    d = ed.trecho_antigo(obra.p, obra.cat, o["l1"].id, o["l2"].id, [(3.0, 3.0, 2.8)])
    assert d.curva is None and d.circuito == ""
    with pytest.raises(op.ErroOperacao, match="um circuito"):
        ed.converter_em_curva(obra.p, obra.cat, d.id)
    d.circuito = "C1"
    ed.converter_em_curva(obra.p, obra.cat, d.id)
    d = obra.p.eletroduto(d.id)
    assert d.curva and d.vertices == [] and not d.automatico


def test_trecho_de_parede_nao_passa_para_o_outro_comodo(obra):
    obra.paredes(((0, 0), (8, 0)), ((8, 0), (8, 4)), ((8, 4), (0, 4)), ((0, 4), (0, 0)), ((4, 0), (4, 4)))
    a = obra.lancar("tomada", 3.0, 0.2, "C1")
    b = obra.lancar("tomada", 5.0, 0.2, "C1")
    assert a.parede == b.parede and regras.trecho_parede(obra.p, obra.cat, a, b) is None
