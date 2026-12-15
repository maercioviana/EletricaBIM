# SPDX-License-Identifier: GPL-3.0-or-later
"""Lançar e editar pilares e sapatas na tela."""
import pytest
from PySide6.QtWidgets import QToolButton

from eletricabim.interface import ferramentas
from eletricabim.modelo import estrutura
from test_interface import clicar, comando, janela, sala                       # noqa: F401 (fixture)
from test_interface_layout import botao_visivel, ir_para_aba
from test_interface_pranchas import passos, pronto


def pj(j):
    return j.doc.projeto


def digitar(j, chave, texto):
    w = j.propriedades.campos[chave]
    w.setText(texto)
    w.setModified(True)
    w.editingFinished.emit()


def lancar(janela, qapp, tipo, *pontos):                                          # noqa: F811
    comando(janela, tipo)
    for x, y in pontos:
        clicar(janela, x, y)
    pronto(qapp)


def test_lancar_pilar_clicando_e_a_ferramenta_continua(janela, qapp):             # noqa: F811
    antes = passos(janela)
    lancar(janela, qapp, "pilar", (2.0, 2.0), (5.0, 2.0))
    assert [(x.nome, x.x, x.y) for x in pj(janela).pilares] == [("P1", 2.0, 2.0), ("P2", 5.0, 2.0)]
    assert passos(janela) == antes + 2 and isinstance(janela.vista.ferramenta, ferramentas.LancarPeca)
    assert janela.barra_opcoes.isVisible() and janela.barra_opcoes.peca_largura.isVisible()
    assert not janela.barra_opcoes.peca_topo.isVisible() and not janela.barra_opcoes.largura.isVisible()
    comando(janela, "esc")
    assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar) and not janela.barra_opcoes.isVisible()


def test_a_barra_define_a_peca(janela, qapp):                                     # noqa: F811
    comando(janela, "pilar")
    b = janela.barra_opcoes
    b.peca_largura.setText("0,20")
    b.peca_comprimento.setText("0,40")
    b.peca_altura.setText("3")
    b.peca_rotacao.setText("90")
    b.insercao.setCurrentIndex(b.insercao.findData("canto_baixo_esquerda"))
    clicar(janela, 2.0, 2.0)
    (a,) = pj(janela).pilares
    assert (a.largura, a.comprimento, a.altura, a.angulo) == (0.20, 0.40, 3.0, 90.0)
    assert min(x for x, _ in estrutura.contorno(a)) == pytest.approx(1.6)
    assert min(y for _, y in estrutura.contorno(a)) == pytest.approx(2.0)
    b.forma.setCurrentIndex(b.forma.findData("circular"))
    assert not b.peca_comprimento.isVisible() and not b.insercao.isHidden()
    clicar(janela, 5.0, 2.0)
    assert pj(janela).pilares[1].forma == "circular"
    comando(janela, "esc")
    comando(janela, "sapata")
    assert b.peca_topo.isVisible() and not b.forma.isVisible() and b.peca_largura.text() == "0,80"
    b.peca_topo.setText("-1,5")
    clicar(janela, 6.0, 4.0)
    assert pj(janela).sapatas[0].topo == -1.5
    comando(janela, "esc")
    comando(janela, "pilar")                                      # cada tipo guarda o que foi digitado
    assert b.peca_largura.text() == "0,20" and b.peca_rotacao.text() == "90"


@pytest.mark.parametrize("campo, texto", [("peca_largura", "abc"), ("peca_largura", "0"), ("peca_comprimento", "-1"),
                                          ("peca_altura", "muito"), ("peca_rotacao", "x"), ("peca_largura", "99")])
def test_entrada_errada_na_barra_avisa_e_nao_lanca(janela, qapp, campo, texto):   # noqa: F811
    comando(janela, "pilar")
    getattr(janela.barra_opcoes, campo).setText(texto)
    janela.mensagem.setText("")
    antes = passos(janela)
    clicar(janela, 2.0, 2.0)
    assert not pj(janela).pilares and passos(janela) == antes and janela.mensagem.text()
    assert isinstance(janela.vista.ferramenta, ferramentas.LancarPeca)


def test_sapata_sobre_um_pilar_fica_centrada_nele(janela, qapp):                  # noqa: F811
    lancar(janela, qapp, "pilar", (2.0, 2.0))
    comando(janela, "esc")
    lancar(janela, qapp, "sapata", (2.05, 2.1))
    (s,) = pj(janela).sapatas
    assert (s.x, s.y) == (2.0, 2.0)


def test_painel_de_uma_e_de_varias(janela, qapp):                                 # noqa: F811
    lancar(janela, qapp, "pilar", (2.0, 2.0), (5.0, 2.0))
    comando(janela, "esc")
    a, b = pj(janela).pilares
    janela.vista.selecionar([a.id])
    pronto(qapp)
    c = janela.propriedades.campos
    assert {"nome", "forma", "largura", "comprimento", "altura", "base", "angulo", "espelharh"} - {"espelharh"} <= set(c)
    assert c["altura"].text() == "" and "pé-direito" in c["altura"].placeholderText()
    for chave, texto in (("nome", "PILAR A"), ("largura", "0,25"), ("altura", "3,1")):
        digitar(janela, chave, texto)
        pronto(qapp)
    x = pj(janela).pilar(a.id)
    assert (x.nome, x.largura, x.altura) == ("PILAR A", 0.25, 3.1)
    digitar(janela, "altura", "")
    assert pj(janela).pilar(a.id).altura is None
    digitar(janela, "largura", "zero")
    pronto(qapp)
    assert pj(janela).pilar(a.id).largura == 0.25 and janela.mensagem.text()
    assert janela.propriedades.campos["largura"].text() == "0,25"
    janela.vista.selecionar([a.id, b.id])
    pronto(qapp)
    c = janela.propriedades.campos
    assert "nome" not in c and c["largura"].text() == "" and c["largura"].placeholderText()
    assert c["base"].text() == "0"
    n = passos(janela)
    digitar(janela, "comprimento", "0,5")
    assert [x.comprimento for x in pj(janela).pilares] == [0.5, 0.5] and passos(janela) == n + 1
    assert [x.largura for x in pj(janela).pilares] == [0.25, 0.15]            # o que não foi digitado fica


def test_painel_da_sapata(janela, qapp):                                          # noqa: F811
    lancar(janela, qapp, "sapata", (2.0, 2.0))
    comando(janela, "esc")
    janela.vista.selecionar([pj(janela).sapatas[0].id])
    pronto(qapp)
    assert {"nome", "largura", "comprimento", "altura", "topo", "angulo"} <= set(janela.propriedades.campos)
    digitar(janela, "topo", "-2")
    assert pj(janela).sapatas[0].topo == -2.0


def test_selecionar_mover_espelhar_e_apagar_pela_tela(janela, qapp):              # noqa: F811
    lancar(janela, qapp, "pilar", (2.0, 2.0))
    comando(janela, "esc")
    clicar(janela, 2.0, 2.0)
    ident = pj(janela).pilares[0].id
    assert janela.vista.selecao == [ident]
    comando(janela, "mover")
    janela.vista.ferramenta.ponto((2.0, 2.0))
    janela.vista.ferramenta.ponto((4.0, 3.0))
    assert (pj(janela).pilar(ident).x, pj(janela).pilar(ident).y) == (4.0, 3.0)
    comando(janela, "desfazer")
    assert pj(janela).pilar(ident).x == 2.0
    janela.vista.selecionar([ident])
    comando(janela, "apagar")
    assert not pj(janela).pilares
    comando(janela, "desfazer")
    assert pj(janela).pilar(ident) is not None


def test_o_centro_do_pilar_serve_de_encaixe(janela, qapp):                        # noqa: F811
    lancar(janela, qapp, "pilar", (2.0, 2.0))
    comando(janela, "esc")
    comando(janela, "parede")
    ponto, modo = janela.vista.ajustar_ponto((2.03, 2.04), None)
    assert ponto == pytest.approx((2.0, 2.0)) and modo == "ponta"


def test_camadas_novas_no_painel_e_botoes_em_1366_por_690(janela, qapp):          # noqa: F811
    nomes = [janela.camadas.tabela.item(r, 0).text() for r in range(janela.camadas.tabela.rowCount())]
    assert {"Pilares", "Fundações"} <= {n.split("  ")[0] for n in nomes}
    janela.resize(1366, 690)
    ir_para_aba(janela, "Arquitetura", qapp)
    pagina = janela.faixa.widget(janela.faixa.abas().index("Arquitetura"))
    botoes = {b.defaultAction().text(): b for b in pagina.findChildren(QToolButton) if b.defaultAction()}
    for nome in ("Pilar", "Sapata"):
        assert botao_visivel(botoes[nome]), nome
    for tipo in ("pilar", "sapata"):
        comando(janela, tipo)
        pronto(qapp)
        janela.resize(1366, 690)
        pronto(qapp)
        assert janela.minimumSizeHint().height() <= 690 and janela.minimumSizeHint().width() <= 1366
        assert (janela.width(), janela.height()) == (1366, 690)
        b = janela.barra_opcoes
        for w in (b.peca_largura, b.peca_comprimento, b.peca_altura, b.peca_rotacao):
            assert botao_visivel(w), tipo
        comando(janela, "esc")
