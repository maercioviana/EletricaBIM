# SPDX-License-Identifier: GPL-3.0-or-later
"""Lançar e editar vigas e lajes na tela."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from eletricabim.interface import ferramentas
from eletricabim.modelo import estrutura
from test_interface import clicar, comando, janela, pixel, sala                # noqa: F401 (fixture)
from test_interface_estrutura import digitar, pj
from test_interface_layout import botao_visivel, ir_para_aba
from test_interface_pranchas import passos, pronto

QUADRADO = ((1.0, 1.0), (4.0, 1.0), (4.0, 4.0), (1.0, 4.0))


def arrastar(janela, de, ate):                                                    # noqa: F811
    v = janela.vista
    QTest.mousePress(v, Qt.LeftButton, Qt.NoModifier, pixel(janela, *de))
    QTest.mouseMove(v, pixel(janela, *ate))
    QTest.mouseRelease(v, Qt.LeftButton, Qt.NoModifier, pixel(janela, *ate))


def lancar_viga(janela, a=(1.0, 2.0), b=(4.0, 2.0)):                              # noqa: F811
    comando(janela, "viga")
    clicar(janela, *a)
    clicar(janela, *b)
    comando(janela, "esc")
    return pj(janela).vigas[-1]


def lancar_laje(janela, pontos=QUADRADO):                                         # noqa: F811
    comando(janela, "laje")
    for q in pontos:
        clicar(janela, *q)
    clicar(janela, *pontos[0])
    comando(janela, "esc")
    return pj(janela).lajes[-1]


def test_viga_em_sequencia_ate_esc(janela, qapp):                                 # noqa: F811
    antes = passos(janela)
    comando(janela, "viga")
    for q in ((1.0, 1.0), (4.0, 1.0), (4.0, 3.0)):
        clicar(janela, *q)
    assert [(v.x1, v.y1, v.x2, v.y2) for v in pj(janela).vigas] == [(1, 1, 4, 1), (4, 1, 4, 3)]
    assert passos(janela) == antes + 2 and isinstance(janela.vista.ferramenta, ferramentas.LancarViga)
    b = janela.barra_opcoes
    assert b.isVisible() and b.peca_largura.isVisible() and b.linha_viga.isVisible() and b.peca_topo.isVisible()
    assert not b.peca_comprimento.isVisible() and not b.forma.isVisible() and not b.peca_espessura.isVisible()
    comando(janela, "esc")
    assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar) and not b.isVisible()


def test_barra_da_viga_e_comprimento_digitado(janela, qapp):                      # noqa: F811
    comando(janela, "viga")
    b = janela.barra_opcoes
    assert (b.peca_largura.text(), b.peca_altura.text(), b.peca_topo.text()) == ("0,15", "0,40", "")
    b.peca_largura.setText("0,20")
    b.peca_topo.setText("2,5")
    b.linha_viga.setCurrentIndex(b.linha_viga.findData("esquerda"))
    comando(janela, "1;1")
    comando(janela, "@3;0")
    (v,) = pj(janela).vigas
    assert (v.largura, v.topo) == (0.2, 2.5) and (v.x2 - v.x1, v.y1) == pytest.approx((3.0, 0.9))
    comando(janela, "esc")
    comando(janela, "pilar")
    assert b.peca_largura.text() == "0,15" and b.peca_comprimento.text() == "0,30"    # cada peça guarda o seu
    assert b.peca_altura.placeholderText() == "pé-direito"
    comando(janela, "esc")
    comando(janela, "viga")
    assert b.peca_largura.text() == "0,20" and b.peca_topo.placeholderText() == "pé-direito"


def test_viga_de_comprimento_zero_avisa_e_nao_lanca(janela, qapp):                # noqa: F811
    comando(janela, "viga")
    janela.vista.ferramenta.ponto((1.0, 1.0))
    janela.mensagem.setText("")
    janela.vista.ferramenta.ponto((1.0, 1.0))
    assert not pj(janela).vigas and "curta" in janela.mensagem.text().lower()


def test_laje_pelo_contorno_fecha_no_primeiro_ponto(janela, qapp):                # noqa: F811
    antes = passos(janela)
    l = lancar_laje(janela)
    assert l.pontos == [list(q) for q in QUADRADO] and passos(janela) == antes + 1


def test_laje_fecha_com_enter_volta_ponto_e_recusa_contorno_cruzado(janela, qapp):  # noqa: F811
    comando(janela, "laje")
    for q in ((1, 1), (3, 3), (3, 1), (1, 3)):
        clicar(janela, *q)
    janela.mensagem.setText("")
    QTest.keyClick(janela.vista, Qt.Key_Return)
    assert not pj(janela).lajes and "cruza" in janela.mensagem.text()
    assert len(janela.vista.ferramenta.pontos) == 4                # os pontos ficam, para corrigir
    QTest.keyClick(janela.vista, Qt.Key_Backspace)
    QTest.keyClick(janela.vista, Qt.Key_Return)
    assert len(pj(janela).lajes) == 1 and len(pj(janela).lajes[0].pontos) == 3
    assert isinstance(janela.vista.ferramenta, ferramentas.DesenharLaje) and not janela.vista.ferramenta.pontos


def test_laje_no_comodo_com_um_clique(janela, qapp):                              # noqa: F811
    sala(janela)
    comando(janela, "lajecomodo")
    b = janela.barra_opcoes
    assert b.como_laje.isVisible() and b.como_laje.currentData() == "lajecomodo"
    for como, classe in (("laje", ferramentas.DesenharLaje), ("lajecomodo", ferramentas.LajeNoComodo)):
        b.como_laje.setCurrentIndex(b.como_laje.findData(como))
        b.como_laje.activated.emit(b.como_laje.currentIndex())
        assert isinstance(janela.vista.ferramenta, classe) and b.como_laje.currentData() == como
    assert b.peca_espessura.isVisible() and b.posicao.isVisible() and not b.peca_nivel.isVisible()
    b.peca_espessura.setText("0,10")
    clicar(janela, 4.0, 3.0)
    (l,) = pj(janela).lajes
    assert l.espessura == 0.10 and estrutura.area(l) == pytest.approx(7.85 * 5.85, abs=0.01)
    janela.mensagem.setText("")
    clicar(janela, 9.5, 3.0)
    assert len(pj(janela).lajes) == 1 and janela.mensagem.text()
    b.posicao.setCurrentIndex(b.posicao.findData("nivel"))
    assert b.peca_nivel.isVisible()


def test_arrastar_a_ponta_da_viga_e_o_canto_da_laje(janela, qapp):                # noqa: F811
    v, l = lancar_viga(janela), None
    janela.vista.selecionar([v.id])
    n = passos(janela)
    arrastar(janela, (4.0, 2.0), (5.0, 2.0))
    assert pj(janela).viga(v.id).x2 == pytest.approx(5.0) and passos(janela) == n + 1
    comando(janela, "desfazer")
    assert pj(janela).viga(v.id).x2 == pytest.approx(4.0)
    comando(janela, "apagar") if janela.vista.selecao else None
    l = lancar_laje(janela)
    janela.vista.selecionar([l.id])
    n = passos(janela)
    arrastar(janela, (4.0, 4.0), (5.0, 5.0))
    assert pj(janela).laje(l.id).pontos[2] == pytest.approx([5.0, 5.0]) and passos(janela) == n + 1
    janela.mensagem.setText("")
    arrastar(janela, (5.0, 5.0), (0.0, 2.0))                      # cruzaria o lado esquerdo
    assert pj(janela).laje(l.id).pontos[2] == pytest.approx([5.0, 5.0]) and janela.mensagem.text()


def test_selecionar_mover_copiar_e_apagar_pela_tela(janela, qapp):                # noqa: F811
    v = lancar_viga(janela)
    clicar(janela, 2.0, 2.075)                                    # na linha tracejada de cima
    assert janela.vista.selecao == [v.id]
    comando(janela, "copiar")
    janela.vista.ferramenta.ponto((1.0, 2.0))
    janela.vista.ferramenta.ponto((1.0, 4.0))
    assert [x.nome for x in pj(janela).vigas] == ["V1", "V2"]
    comando(janela, "esc")
    janela.vista.selecionar([v.id])
    comando(janela, "apagar")
    assert [x.nome for x in pj(janela).vigas] == ["V2"]


def test_painel_da_viga_e_de_varias(janela, qapp):                                # noqa: F811
    a, b = lancar_viga(janela), lancar_viga(janela, (1.0, 4.0), (4.0, 4.0))
    janela.vista.selecionar([a.id])
    pronto(qapp)
    c = janela.propriedades.campos
    assert {"nome", "largura", "altura", "topo"} <= set(c) and "angulo" not in c
    assert c["topo"].text() == "" and "pé-direito" in c["topo"].placeholderText()
    digitar(janela, "topo", "2,6")
    assert pj(janela).viga(a.id).topo == 2.6
    digitar(janela, "topo", "")
    assert pj(janela).viga(a.id).topo is None
    janela.vista.selecionar([a.id, b.id])
    pronto(qapp)
    n = passos(janela)
    digitar(janela, "altura", "0,6")
    assert [x.altura for x in pj(janela).vigas] == [0.6, 0.6] and passos(janela) == n + 1


def test_painel_da_laje(janela, qapp):                                            # noqa: F811
    l = lancar_laje(janela)
    janela.vista.selecionar([l.id])
    pronto(qapp)
    c = janela.propriedades.campos
    assert {"nome", "espessura", "posicao"} <= set(c) and "nivel" not in c
    digitar(janela, "espessura", "0,15")
    c = janela.propriedades.campos
    c["posicao"].setCurrentIndex(c["posicao"].findData("nivel"))
    c["posicao"].activated.emit(c["posicao"].currentIndex())
    pronto(qapp)
    digitar(janela, "nivel", "1,4")
    x = pj(janela).laje(l.id)
    assert (x.espessura, x.posicao, x.nivel) == (0.15, "nivel", 1.4)


def test_pontas_e_eixo_da_viga_encaixam(janela, qapp):                            # noqa: F811
    lancar_viga(janela)
    comando(janela, "viga")
    ponto, modo = janela.vista.ajustar_ponto((4.03, 2.03), None)
    assert ponto == pytest.approx((4.0, 2.0)) and modo == "ponta"


def test_camadas_e_botoes_em_1366_por_690(janela, qapp):                          # noqa: F811
    nomes = [janela.camadas.tabela.item(r, 0).text() for r in range(janela.camadas.tabela.rowCount())]
    assert {"Vigas", "Lajes"} <= {n.split("  ")[0] for n in nomes}
    janela.resize(1366, 690)
    ir_para_aba(janela, "Arquitetura", qapp)
    pagina = janela.faixa.widget(janela.faixa.abas().index("Arquitetura"))
    botoes = {b.defaultAction().text(): b for b in pagina.findChildren(QToolButton) if b.defaultAction()}
    for nome in ("Pilar", "Viga", "Laje", "Sapata"):
        assert botao_visivel(botoes[nome]), nome
    for tipo in ("viga", "laje"):
        comando(janela, tipo)
        pronto(qapp)
        janela.resize(1366, 690)
        pronto(qapp)
        assert janela.minimumSizeHint().height() <= 690 and janela.minimumSizeHint().width() <= 1366
        assert (janela.width(), janela.height()) == (1366, 690)
        comando(janela, "esc")
