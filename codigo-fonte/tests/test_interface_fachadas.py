# SPDX-License-Identifier: GPL-3.0-or-later
"""Criar e ajustar fachadas e cortes na tela."""
from PySide6.QtWidgets import QToolButton

from eletricabim.interface import ferramentas
from eletricabim.modelo import vistas
from test_interface import clicar, comando, janela, sala                       # noqa: F401 (fixture)
from test_interface_elevacao import rotulos
from test_interface_layout import acao, botao_visivel, ir_para_aba, na_faixa
from test_interface_pranchas import itens_do_navegador, passos, pronto
from test_interface_vistas import campos, vista, vs

CHAVES = ("fachadas", "novo_corte")


def preparar(janela, qapp):                                                       # noqa: F811
    sala(janela)                                                                  # 8 × 6 pelos eixos
    pronto(qapp)


def tracar(janela, qapp, *pontos):                                                # noqa: F811
    acao(janela, "novo_corte").trigger()
    pronto(qapp)
    for q in pontos:
        clicar(janela, *q)
    pronto(qapp)


def test_comandos_na_faixa_apagados_ate_haver_paredes(janela, qapp):              # noqa: F811
    assert {acao(janela, c) for c in CHAVES} <= na_faixa(janela, "Vistas")
    assert not any(acao(janela, c).isEnabled() for c in CHAVES)
    preparar(janela, qapp)
    assert all(acao(janela, c).isEnabled() for c in CHAVES)


def test_botoes_a_vista_em_1366_por_690(janela, qapp):                            # noqa: F811
    preparar(janela, qapp)
    janela.resize(1366, 690)
    ir_para_aba(janela, "Vistas", qapp)
    pagina = janela.faixa.widget(janela.faixa.abas().index("Vistas"))
    botoes = {b.defaultAction(): b for b in pagina.findChildren(QToolButton) if b.defaultAction()}
    for chave in ("nova_isometrica", "nova_elevacao", *CHAVES):
        assert botao_visivel(botoes[acao(janela, chave)]), chave
    assert (janela.width(), janela.height()) == (1366, 690)


def test_fachadas_cria_as_quatro_num_passo_e_abre_a_da_frente(janela, qapp):      # noqa: F811
    preparar(janela, qapp)
    antes = passos(janela)
    acao(janela, "fachadas").trigger()
    pronto(qapp)
    assert len(vs(janela)) == 4 and passos(janela) == antes + 1
    assert janela.tela == "vista" and vista(janela, janela.vista_aberta).nome == "Fachada – Frente"
    assert not janela.vista_desenho.grab().isNull()
    nos = [i.text(0) for i in itens_do_navegador(janela)]
    assert "Fachadas" in nos and "Fachada – Direita" in nos
    comando(janela, "desfazer")
    pronto(qapp)
    assert not vs(janela) and janela.tela == "planta"


def test_painel_da_fachada_muda_o_lado_e_o_nome_acompanha(janela, qapp):          # noqa: F811
    preparar(janela, qapp)
    acao(janela, "fachadas").trigger()
    pronto(qapp)
    ident = janela.vista_aberta
    c = campos(janela)
    assert {"nome", "titulo", "disciplina", "detalhe", "lado_olhado", "giro"} <= set(c)
    assert not {"pav", "fundo", "paredes", "corte", "descidas"} & set(c)
    assert not any(janela.barra_tela.campos[n].isEnabled() for n in ("canto", "giro", "paredes", "corte", "ocultas"))
    c["lado_olhado"].setCurrentIndex(c["lado_olhado"].findData(90.0))
    c["lado_olhado"].activated.emit(c["lado_olhado"].currentIndex())
    pronto(qapp)
    assert vistas.opcao(vista(janela, ident), "giro") == 90.0
    c = campos(janela)
    c["giro"].setText("135")
    c["giro"].setModified(True)
    c["giro"].editingFinished.emit()
    pronto(qapp)
    assert vista(janela, ident).nome == "Fachada – 135°"


def test_corte_em_tres_cliques(janela, qapp):                                     # noqa: F811
    preparar(janela, qapp)
    antes = passos(janela)
    acao(janela, "novo_corte").trigger()
    pronto(qapp)
    assert janela.tela == "planta" and isinstance(janela.vista.ferramenta, ferramentas.CortePorCliques)
    clicar(janela, 4.0, -1.0)
    assert "fim" in janela.mensagem.text().lower()
    clicar(janela, 4.0, 7.0)
    assert "lado" in janela.mensagem.text().lower() and not vs(janela)
    clicar(janela, 1.0, 3.0)                                   # a oeste da linha, a 3 m
    pronto(qapp)
    (v,) = vs(janela)
    assert (vistas.opcao(v, "olha"), vistas.opcao(v, "alcance")) == (1, 3.0)
    assert passos(janela) == antes + 1 and janela.tela == "vista" and v.nome == "Corte A"
    assert "Cortes" in [i.text(0) for i in itens_do_navegador(janela)]


def test_painel_do_corte_inverte_o_alcance_e_traca_de_novo(janela, qapp):         # noqa: F811
    preparar(janela, qapp)
    tracar(janela, qapp, (4.0, -1.0), (4.0, 7.0), (1.0, 3.0))
    ident = janela.vista_aberta
    c = campos(janela)
    assert {"nome", "alcance", "inverter", "retracar"} <= set(c) and "pav" not in c
    c["inverter"].click()
    pronto(qapp)
    assert vistas.opcao(vista(janela, ident), "olha") == -1
    c = campos(janela)
    c["alcance"].setText("1,5")
    c["alcance"].setModified(True)
    c["alcance"].editingFinished.emit()
    pronto(qapp)
    assert vistas.opcao(vista(janela, ident), "alcance") == 1.5
    campos(janela)["retracar"].click()
    pronto(qapp)
    assert janela.tela == "planta" and isinstance(janela.vista.ferramenta, ferramentas.CortePorCliques)
    antes = passos(janela)
    for q in ((-1.0, 2.0), (9.0, 2.0), (4.0, 5.0)):
        clicar(janela, *q)
    pronto(qapp)
    (v,) = vs(janela)
    assert v.id == ident and (vistas.opcao(v, "y1"), vistas.opcao(v, "alcance")) == (2.0, 3.0)
    assert passos(janela) == antes + 1 and janela.vista_aberta == ident and vistas.opcao(v, "letra") == "A"


def test_corte_com_clique_ruim_avisa_e_esc_desiste(janela, qapp):                 # noqa: F811
    preparar(janela, qapp)
    tracar(janela, qapp, (4.0, -1.0), (4.0, -1.0))
    assert len(janela.vista.ferramenta.pontos) == 1
    clicar(janela, 4.0, 7.0)
    janela.mensagem.setText("")
    clicar(janela, 4.0, 3.0)                                   # em cima da linha
    assert not vs(janela) and "afastado" in janela.mensagem.text().lower()
    comando(janela, "esc")
    assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar) and not vs(janela)


def test_fachada_na_prancha_e_pdf_so_com_botoes(janela, qapp, tmp_path):          # noqa: F811
    preparar(janela, qapp)
    acao(janela, "fachadas").trigger()
    pronto(qapp)
    assert janela.vistas.colocar("nova")
    pronto(qapp)
    janela.perguntar_salvar = lambda *x: str(tmp_path / "f.pdf")
    janela.perguntar_confirmacao = lambda *x: True
    assert janela.pranchas.exportar("atual") and (tmp_path / "f.pdf").read_bytes()[:4] == b"%PDF"
