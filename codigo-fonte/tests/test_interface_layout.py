# SPDX-License-Identifier: GPL-3.0-or-later
"""Comandos à vista no layout do programa: faixa, barra da tela, botões apagados com dica, botão direito e 1366×768."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QToolButton

from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)
from test_interface_pranchas import passos, pronto
from test_interface_vistas import criar_iso, vista


def aba(j) -> str:
    return j.faixa.tabText(j.faixa.currentIndex())


def ir_para_aba(j, nome, qapp):
    j.faixa.setCurrentIndex(j.faixa.abas().index(nome))
    pronto(qapp)


def acao(j, chave):
    return j.acoes[chave]


def na_faixa(j, aba_):
    pagina = j.faixa.widget(j.faixa.abas().index(aba_))
    return {b.defaultAction() for b in pagina.findChildren(QToolButton) if b.defaultAction()}


def na_barra(j):
    return set(j.barra_tela.botoes_atuais())


# -- a faixa acompanha a tela -------------------------------------------------------------------------
def test_a_faixa_troca_de_aba_sozinha_e_devolve_a_anterior(janela, qapp):         # noqa: F811
    assert janela.faixa.abas().index("Vistas") < janela.faixa.abas().index("Pranchas")
    ir_para_aba(janela, "Elétrica", qapp)
    janela.vistas.nova_isometrica()
    pronto(qapp)
    assert aba(janela) == "Vistas"
    janela.pranchas.nova()
    assert aba(janela) == "Pranchas"
    janela.abas_vista.setCurrentIndex(0)
    pronto(qapp)
    assert aba(janela) == "Elétrica"


def test_aba_escolhida_na_prancha_continua_escolhida(janela, qapp):                # noqa: F811
    ir_para_aba(janela, "Elétrica", qapp)
    janela.pranchas.nova()
    ir_para_aba(janela, "Arquitetura", qapp)
    janela.doc.executar("x", lambda p: setattr(p, "nome", "outro"))                # atualizar não puxa de volta
    assert aba(janela) == "Arquitetura"
    comando(janela, "parede")
    assert janela.tela == "planta" and aba(janela) == "Arquitetura"


def test_grupos_das_abas_vistas_e_pranchas(janela):                                # noqa: F811
    nomes = {a.text() for a in na_faixa(janela, "Vistas")}
    assert {"Isométrico", "Planta", "Duplicar vista", "Renomear vista", "Excluir vista", "Fechar aba",
            "Colocar na prancha", "PDF da vista"} <= nomes
    assert "Inserir vista" in {a.text() for a in na_faixa(janela, "Pranchas")}


# -- botões apagados, com dica do que falta ------------------------------------------------------------
DA_VISTA = ("duplicar_vista", "renomear_vista", "excluir_vista", "fechar_vista", "colocar_vista", "pdf_vista")
DA_JANELA = ("enquadrar_janela", "duplicar_janela", "excluir_janela", "abrir_vista")
DA_PRANCHA = ("duplicar_prancha", "renomear_prancha", "prancha_antes", "prancha_depois", "excluir_prancha",
              "janela_de_planta", "inserir_vista", "editar_carimbo", "pdf_desta")


def apagadas(j, chaves, parte):
    for c in chaves:
        a = acao(j, c)
        assert not a.isEnabled() and parte.lower() in a.toolTip().lower(), (c, a.isEnabled(), a.toolTip())


def acesas(j, chaves):
    assert [c for c in chaves if not acao(j, c).isEnabled()] == []


def test_o_que_nao_vale_fica_apagado_com_dica(janela, qapp):                       # noqa: F811
    apagadas(janela, DA_VISTA, "abra uma vista")
    apagadas(janela, DA_PRANCHA, "abra uma prancha")
    apagadas(janela, DA_JANELA, "selecione uma janela")
    apagadas(janela, ("pdf_algumas", "pdf_todas"), "crie uma prancha")
    acesas(janela, ("nova_isometrica", "nova_planta", "nova_prancha"))
    janela.pranchas.nova()
    acesas(janela, [c for c in DA_PRANCHA if c != "inserir_vista"] + ["pdf_algumas", "pdf_todas"])
    apagadas(janela, ("inserir_vista",), "crie uma vista")
    apagadas(janela, DA_JANELA, "selecione uma janela")
    apagadas(janela, DA_VISTA, "abra uma vista")
    k = janela.pranchas.nova_janela()
    acesas(janela, DA_JANELA + ("inserir_vista",))
    janela.vista_prancha.selecionar("")
    apagadas(janela, DA_JANELA, "selecione uma janela")
    janela.vista_prancha.selecionar(k)
    janela.vistas.abrir(pr.janela(janela.doc.projeto, k).vista)
    acesas(janela, DA_VISTA)
    apagadas(janela, DA_PRANCHA, "abra uma prancha")
    assert "(" not in acao(janela, "pdf_vista").toolTip() or "abra" not in acao(janela, "pdf_vista").toolTip().lower()


# -- a barra sobre a vista e a prancha -----------------------------------------------------------------
def test_a_barra_muda_com_a_tela(janela, qapp):                                    # noqa: F811
    assert not janela.barra_tela.isVisible()
    janela.vistas.nova_isometrica()
    pronto(qapp)
    assert janela.barra_tela.isVisible() and janela.barra_tela.controles_da_vista.isVisible()
    assert {acao(janela, c) for c in ("ver_tudo", "aproximar", "afastar", "colocar_vista", "pdf_vista")} \
        <= na_barra(janela)
    janela.pranchas.nova()
    pronto(qapp)
    assert janela.barra_tela.isVisible() and not janela.barra_tela.controles_da_vista.isVisible()
    assert {acao(janela, c) for c in ("inserir_vista", "janela_de_planta", "enquadrar_janela", "duplicar_janela",
                                      "excluir_janela", "abrir_vista", "editar_carimbo", "ver_tudo", "aproximar",
                                      "afastar", "pdf_desta")} <= na_barra(janela)
    janela.pranchas.voltar_a_planta()
    pronto(qapp)
    assert not janela.barra_tela.isVisible()


def escolher_na_barra(j, nome, texto):
    w = j.barra_tela.campos[nome]
    i = w.findText(texto)
    assert i >= 0, (nome, texto)
    w.setCurrentIndex(i)
    w.activated.emit(i)


def test_controles_da_barra_mudam_a_vista_e_acompanham_o_desfazer(janela, qapp):  # noqa: F811
    ident = criar_iso(janela, qapp)
    escolher_na_barra(janela, "canto", "Sudeste")
    escolher_na_barra(janela, "paredes", "Inteiras")
    assert not janela.barra_tela.campos["corte"].isEnabled()
    escolher_na_barra(janela, "paredes", "Cortadas")
    escolher_na_barra(janela, "ocultas", "Igual à visível")
    escolher_na_barra(janela, "detalhe", "alto")
    for nome, texto in (("corte", "0,9"), ("giro", "20")):
        campo = janela.barra_tela.campos[nome]
        campo.setText(texto)
        campo.editingFinished.emit()
    v = vista(janela, ident)
    assert (vistas.opcao(v, "giro"), vistas.opcao(v, "paredes"), vistas.opcao(v, "corte"), vistas.opcao(v, "ocultas"),
            v.detalhe) == (20.0, "cortadas", 0.9, "igual", "alto")
    assert janela.barra_tela.campos["canto"].currentText() == "Outro ângulo"
    assert janela.painel_vista.campos["corte"].text() == "0,9"
    comando(janela, "desfazer")
    assert janela.barra_tela.campos["giro"].text() == "315"
    janela.mensagem.setText("")
    campo = janela.barra_tela.campos["corte"]
    campo.setText("abc")
    campo.editingFinished.emit()
    assert janela.mensagem.text() and campo.text() == "0,9"


def test_barra_numa_vista_de_planta_apaga_os_controles_do_isometrico(janela, qapp):  # noqa: F811
    sala(janela)
    janela.vistas.nova_planta()
    campos = janela.barra_tela.campos
    assert not any(campos[c].isEnabled() for c in ("canto", "giro", "paredes", "corte", "ocultas"))
    assert campos["detalhe"].isEnabled()


def test_texto_digitado_na_barra_nao_se_perde(janela, qapp):                       # noqa: F811
    ident = criar_iso(janela, qapp)
    campo = janela.barra_tela.campos["corte"]
    campo.setFocus()
    campo.selectAll()
    QTest.keyClicks(campo, "0,7")
    janela.pranchas.nova()
    assert vistas.opcao(vista(janela, ident), "corte") == 0.7


def test_botoes_de_zoom_e_enquadrar_a_janela(janela, qapp):                        # noqa: F811
    criar_iso(janela, qapp)
    v = janela.vista_desenho
    v.grab()
    z = v.zoom
    acao(janela, "aproximar").trigger()
    assert v.zoom > z * 1.2
    acao(janela, "afastar").trigger()
    acao(janela, "ver_tudo").trigger()
    assert v.zoom == pytest.approx(z)
    janela.vistas.colocar("nova")
    k = janela.vista_prancha.selecionada
    acao(janela, "enquadrar_janela").trigger()
    assert janela.vista_prancha.enquadrando == k
    acao(janela, "enquadrar_janela").trigger()
    assert janela.vista_prancha.enquadrando == ""
    z = janela.vista_prancha.zoom
    acao(janela, "aproximar").trigger()
    assert janela.vista_prancha.zoom > z


def test_pdf_da_vista_leva_titulo_escala_e_aviso_de_previa(janela, qapp, tmp_path):  # noqa: F811
    criar_iso(janela, qapp)
    pedidas = []
    janela.perguntar_escala = lambda atual: pedidas.append(atual) or 50
    janela.perguntar_salvar = lambda *a: str(tmp_path / "v.pdf")
    assert janela.vistas.exportar_pdf()
    d = QPdfDocument(None)
    d.load(str(tmp_path / "v.pdf"))
    texto = d.getAllText(0).text()
    assert d.pageCount() == 1 and "ISOMÉTRICO – TÉRREO" in texto and "esc. 1:50 nos eixos" in texto
    assert "PRÉVIA" in texto and pedidas == [50]
    janela.perguntar_escala = lambda atual: None
    assert not janela.vistas.exportar_pdf()
    janela.perguntar_escala = lambda atual: 100
    janela.perguntar_salvar = lambda *a: ""
    assert not janela.vistas.exportar_pdf()


def test_pdf_de_vista_vazia_avisa(janela, qapp, tmp_path):                         # noqa: F811
    janela.vistas.nova_isometrica()
    janela.perguntar_escala = lambda atual: 50
    janela.perguntar_salvar = lambda *a: str(tmp_path / "v.pdf")
    janela.mensagem.setText("")
    assert not janela.vistas.exportar_pdf() and janela.mensagem.text() and not (tmp_path / "v.pdf").exists()


# -- botão direito -------------------------------------------------------------------------------------
def test_o_botao_direito_so_repete_o_que_esta_a_vista(janela, qapp):               # noqa: F811
    criar_iso(janela, qapp)
    menu = janela.menu_de(("vista",))
    assert acao(janela, "colocar_vista") in menu
    assert set(menu) <= na_faixa(janela, "Vistas") | na_barra(janela)
    janela.vistas.colocar("nova")
    k = janela.vista_prancha.selecionada
    for alvo in (("janela", k), ("folha",)):
        menu = janela.menu_de(alvo)
        assert menu and set(menu) <= na_faixa(janela, "Pranchas") | na_barra(janela)
    assert acao(janela, "excluir_janela") in janela.menu_de(("janela", k))
    assert acao(janela, "inserir_vista") in janela.menu_de(("folha",))


def test_botao_direito_na_folha_e_no_navegador(janela, qapp):                      # noqa: F811
    ident = criar_iso(janela, qapp)
    janela.vistas.colocar("nova")
    folha = janela.prancha_ativa
    k = janela.vista_prancha.selecionada
    mostrados = []
    janela.mostrar_menu = lambda alvo, onde: mostrados.append((alvo, janela.menu_de(alvo)))
    v = janela.vista_prancha
    v.grab()
    v.selecionar("")
    j = pr.janela(janela.doc.projeto, k)
    meio = v.para_tela((j.x + j.w / 2, j.y + j.h / 2)).toPoint()
    v.menu_no_ponto(meio)
    assert mostrados[-1][0] == ("janela", k) and v.selecionada == k
    v.menu_no_ponto(v.para_tela((2, 2)).toPoint())
    assert mostrados[-1][0] == ("folha",)
    janela.navegador.menu_do_item(("vista", ident), QPoint(0, 0))
    assert janela.vista_aberta == ident and mostrados[-1][0] == ("vista",)
    janela.navegador.menu_do_item(("prancha", folha), QPoint(0, 0))
    assert janela.prancha_ativa == folha and mostrados[-1][0] == ("prancha", folha)
    assert acao(janela, "excluir_prancha") in mostrados[-1][1]


# -- 1366 × 768 ----------------------------------------------------------------------------------------
def caber(janela, qapp):                                                          # noqa: F811
    janela.resize(1366, 768)
    pronto(qapp)
    assert (janela.width(), janela.height()) == (1366, 768), "a janela não aceita 1366 × 768"


def botao_visivel(botao) -> bool:
    return botao.isVisible() and not botao.visibleRegion().isEmpty() \
        and botao.visibleRegion().boundingRect().width() >= botao.width() - 1


def acionar(janela, qapp, chave):                                                  # noqa: F811
    """Só por um botão que a pessoa vê: na faixa, na barra ou no menu «mais» deles."""
    a = acao(janela, chave)
    assert a.isEnabled(), (chave, a.toolTip())
    botoes = janela.barra_tela.botoes_atuais() if janela.barra_tela.isVisible() else {}
    if a in botoes:
        assert botao_visivel(botoes[a]), chave
        QTest.mouseClick(botoes[a], Qt.LeftButton)
        return "barra"
    for nome in ("Vistas", "Pranchas"):
        if a in na_faixa(janela, nome):
            ir_para_aba(janela, nome, qapp)
            pagina = janela.faixa.widget(janela.faixa.abas().index(nome))
            botao = next(b for b in pagina.findChildren(QToolButton) if b.defaultAction() is a)
            if botao_visivel(botao):
                QTest.mouseClick(botao, Qt.LeftButton)
                return "faixa"
            assert janela.faixa.botao_mais.isVisible() and a in janela.faixa.fora_da_vista(), chave
            a.trigger()
            return "mais da faixa"
    raise AssertionError(f"{chave} não está à vista")


def test_do_isometrico_ao_pdf_so_com_botoes_em_1366(janela, qapp, tmp_path):       # noqa: F811
    sala(janela)
    caber(janela, qapp)
    acionar(janela, qapp, "nova_isometrica")
    pronto(qapp)
    ident = janela.vista_aberta
    assert ident and janela.barra_tela.campos["canto"].isVisible()
    for nome in ("canto", "paredes", "ocultas", "detalhe", "corte", "giro"):
        assert botao_visivel(janela.barra_tela.campos[nome]), nome
    escolher_na_barra(janela, "canto", "Nordeste")
    janela.perguntar_prancha_destino = lambda: "nova"
    acionar(janela, qapp, "colocar_vista")
    pronto(qapp)
    assert janela.tela == "prancha" and vistas.opcao(vista(janela, ident), "giro") == 45.0
    acionar(janela, qapp, "enquadrar_janela")
    assert janela.vista_prancha.enquadrando
    destino = tmp_path / "p.pdf"
    janela.perguntar_salvar = lambda *a: str(destino)
    janela.perguntar_confirmacao = lambda *a: True
    acionar(janela, qapp, "pdf_desta")
    assert destino.read_bytes()[:4] == b"%PDF"


@pytest.mark.parametrize("nome", ["Vistas", "Pranchas"])
def test_toda_acao_da_aba_e_alcancavel_em_1366(janela, qapp, nome):                # noqa: F811
    caber(janela, qapp)
    ir_para_aba(janela, nome, qapp)
    todas = {a.text() for a in na_faixa(janela, nome)}
    assert todas <= janela.faixa.alcancaveis(nome), todas - janela.faixa.alcancaveis(nome)


def test_botao_mais_so_aparece_quando_nao_cabe(janela, qapp):                      # noqa: F811
    janela.resize(1900, 900)
    ir_para_aba(janela, "Propriedades", qapp)
    assert not janela.faixa.botao_mais.isVisible()
    caber(janela, qapp)
    ir_para_aba(janela, "Pranchas", qapp)
    assert janela.faixa.botao_mais.isVisible() and janela.faixa.fora_da_vista()
    menu = janela.faixa.botao_mais.menu()
    menu.aboutToShow.emit()
    assert [a.text() for a in menu.actions()] == [a.text() for a in janela.faixa.fora_da_vista()]


def test_toda_acao_das_barras_aparece_inteira_em_1366(janela, qapp):               # noqa: F811
    caber(janela, qapp)
    criar_iso(janela, qapp)
    for preparar in (lambda: None, lambda: janela.vistas.colocar("nova")):
        preparar()
        pronto(qapp)
        botoes = janela.barra_tela.botoes_atuais()
        assert botoes
        for a, botao in botoes.items():
            assert botao_visivel(botao) and botao.defaultAction() is a, a.text()
