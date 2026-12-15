# SPDX-License-Identifier: GPL-3.0-or-later
"""A janela tem de caber numa tela de 1366 × 768 com qualquer painel aberto. Descontadas a barra do Windows e a
barra de título, sobram cerca de 690 px de altura."""
import pytest

from test_interface import comando, janela, sala                               # noqa: F401 (fixture)
from test_interface_layout import botao_visivel
from test_interface_pranchas import pronto

ALTURA = 690
PAINEIS = ("materiais", "cabos", "avisos", "circuitos")
TELAS = ("planta", "ferramenta", "prancha", "vista")
CAMINHO = (r"PDF gravado: C:\Users\Fulano de Tal\Documents\Projetos de clientes\Residência da praça São João"
           r"\Entrega final\Casa de três ambientes - Prancha 01 isométrico.pdf. Para a escala valer, imprima em "
           r"100 % (sem ajustar à página).")


def preparar(janela, qapp, tela):                                                 # noqa: F811
    sala(janela)
    janela.vistas.nova_isometrica()
    janela.vistas.colocar("nova")
    if tela == "planta":
        janela.pranchas.voltar_a_planta()
    elif tela == "ferramenta":
        janela.pranchas.voltar_a_planta()
        comando(janela, "parede")                    # com a barra de opções à vista
    elif tela == "vista":
        janela.vistas.abrir(janela.doc.projeto.vistas[0].id)
    pronto(qapp)


def abrir(janela, qapp, painel):                                                  # noqa: F811
    getattr(janela, f"mostrar_{painel}")()
    pronto(qapp)


def cabe(janela, qapp):                                                           # noqa: F811
    janela.resize(1366, ALTURA)
    pronto(qapp)
    assert janela.minimumSizeHint().height() <= ALTURA, f"exige {janela.minimumSizeHint().height()} px"
    assert (janela.width(), janela.height()) == (1366, ALTURA), (janela.width(), janela.height())


def desenho(janela):                                                              # noqa: F811
    return janela.pilha.currentWidget()


@pytest.mark.parametrize("tela", TELAS)
@pytest.mark.parametrize("painel", PAINEIS)
def test_cabe_com_o_painel_de_baixo_aberto(janela, qapp, tela, painel):           # noqa: F811
    preparar(janela, qapp, tela)
    abrir(janela, qapp, painel)
    cabe(janela, qapp)
    assert getattr(janela, f"doca_{painel}").isVisible()
    assert desenho(janela).height() >= 60, "sobrou pouco desenho"
    if tela in ("prancha", "vista"):
        for acao, botao in janela.barra_tela.botoes_atuais().items():
            assert botao_visivel(botao), acao.text()
    if tela == "vista":
        for nome, campo in janela.barra_tela.campos.items():
            assert botao_visivel(campo), nome


@pytest.mark.parametrize("tela", TELAS)
def test_mensagem_longa_nao_empurra_a_janela(janela, qapp, tela):                 # noqa: F811
    preparar(janela, qapp, tela)
    abrir(janela, qapp, "materiais")
    cabe(janela, qapp)
    antes = janela.minimumSizeHint().height()
    janela.mensagem.setText(CAMINHO * 3)
    cabe(janela, qapp)
    assert janela.minimumSizeHint().height() <= antes + 20                        # no máximo mais uma linha
    assert janela.mensagem.text() == CAMINHO * 3                                  # o texto não se perde:
    assert janela.mensagem.toolTip() == CAMINHO * 3                               # inteiro ao parar o mouse
    janela.mensagem.setText("Curta.")
    pronto(qapp)
    assert janela.mensagem.toolTip() == "Curta."


def test_com_todos_os_paineis_abertos_juntos(janela, qapp):                       # noqa: F811
    preparar(janela, qapp, "vista")
    for painel in PAINEIS:
        abrir(janela, qapp, painel)
    cabe(janela, qapp)


def test_com_tela_alta_o_desenho_usa_o_espaco(janela, qapp):                      # noqa: F811
    preparar(janela, qapp, "planta")
    janela.resize(1900, 1000)
    pronto(qapp)
    assert desenho(janela).height() > 500


@pytest.mark.parametrize("tela", ("prancha", "vista"))
def test_em_area_baixa_a_folha_nao_vira_miniatura(janela, qapp, tela):            # noqa: F811
    """Visto na captura: com um painel aberto, a borda fixa de 24 px deixava a folha com uns 20 px de altura."""
    preparar(janela, qapp, tela)
    abrir(janela, qapp, "materiais")
    cabe(janela, qapp)
    papel = desenho(janela)
    papel.enquadrar()
    folha = papel.folha()
    alto = folha.altura * papel.zoom
    assert alto >= 0.75 * papel.height() or folha.largura * papel.zoom >= 0.9 * papel.width(), \
        (round(alto), papel.height())
    topo = papel.para_tela((0, 0)).y()
    assert topo >= 0 and topo + alto <= papel.height()


def test_em_area_alta_a_borda_continua_a_mesma(janela, qapp):                     # noqa: F811
    preparar(janela, qapp, "vista")
    janela.resize(1900, 1000)
    pronto(qapp)
    papel = desenho(janela)
    papel.enquadrar()
    folha = papel.folha()
    folga = min(papel.width() - folha.largura * papel.zoom, papel.height() - folha.altura * papel.zoom)
    assert folga == pytest.approx(48, abs=1)
