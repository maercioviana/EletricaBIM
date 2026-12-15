# SPDX-License-Identifier: GPL-3.0-or-later
"""Pranchas na tela."""
import datetime

import pytest
from PySide6.QtCore import QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtPdf import QPdfDocument
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from eletricabim.desenho import folha as fl
from eletricabim.interface.painel_prancha import DialogoCarimbo, DialogoPranchas
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo.projeto import Projeto
from eletricabim.modelo import vistas
from obra import vista_de
from test_carimbo import png
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)


def pronto(qapp):
    qapp.processEvents()
    qapp.processEvents()


def pranchas(j):
    return j.doc.projeto.pranchas


def abas(j):
    return [(j.abas_vista.tabText(i), j.abas_vista.tabData(i)) for i in range(j.abas_vista.count())]


def na_folha(j):
    return j.pilha.currentWidget() is j.vista_prancha


def itens_do_navegador(j):
    def andar(item):
        yield item
        for k in range(item.childCount()):
            yield from andar(item.child(k))
    return list(andar(j.navegador.topLevelItem(0)))


def test_criar_mostra_a_folha_e_a_aba(janela, qapp):                              # noqa: F811
    assert not na_folha(janela) and janela.prancha_ativa is None
    assert "Pranchas" in janela.faixa.abas()
    ident = janela.pranchas.nova()
    pronto(qapp)
    assert janela.prancha_ativa == ident and na_folha(janela)
    assert (pranchas(janela)[0].formato, pranchas(janela)[0].paisagem) == ("A3", True)
    assert abas(janela)[-1] == ("Prancha 01", ("prancha", ident))
    assert janela.abas_vista.tabData(janela.abas_vista.currentIndex()) == ("prancha", ident)
    assert not janela.controle_planta.isVisible() and not janela.barra_opcoes.isVisible()
    assert mc.valor(janela.doc.projeto, "data") == datetime.date.today().strftime("%d/%m/%Y")
    folha = janela.vista_prancha.folha()
    assert (folha.largura, folha.altura) == (420, 297)
    assert not janela.vista_prancha.grab().isNull()


def test_a_segunda_prancha_repete_o_formato_e_nao_mexe_na_data(janela, qapp):    # noqa: F811
    janela.pranchas.nova("A1", False)
    janela.doc.executar("data", lambda p: mc.definir(p, "data", "01/01/2000"))
    janela.pranchas.nova()
    assert [(x.formato, x.paisagem) for x in pranchas(janela)] == [("A1", False)] * 2
    assert mc.valor(janela.doc.projeto, "data") == "01/01/2000"


def test_folha_cabe_na_tela_e_a_roda_aproxima(janela, qapp):                      # noqa: F811
    janela.pranchas.nova()
    pronto(qapp)
    v = janela.vista_prancha
    v.grab()
    a, b = v.para_tela((0, 0)), v.para_tela((420, 297))
    assert 0 <= a.x() < b.x() <= v.width() and 0 <= a.y() < b.y() <= v.height()
    assert v.para_papel(v.para_tela((100, 50))) == pytest.approx((100, 50))
    largura = b.x() - a.x()
    v.aproximar(v.para_tela((100, 50)), 2.0)
    assert v.para_tela((420, 297)).x() - v.para_tela((0, 0)).x() == pytest.approx(2 * largura)
    assert v.para_papel(v.para_tela((100, 50))) == pytest.approx((100, 50))
    janela.executar_comando("enquadrar")
    assert na_folha(janela) and v.para_tela((420, 297)).x() - v.para_tela((0, 0)).x() == pytest.approx(largura)


def test_abas_e_navegador_trocam_entre_planta_e_folha(janela, qapp):              # noqa: F811
    ident = janela.pranchas.nova()
    pronto(qapp)
    janela.abas_vista.setCurrentIndex(0)
    pronto(qapp)
    assert janela.prancha_ativa is None and not na_folha(janela) and janela.controle_planta.isVisible()
    janela.abas_vista.setCurrentIndex(1)
    pronto(qapp)
    assert janela.prancha_ativa == ident and na_folha(janela)
    pavimento = next(i for i in itens_do_navegador(janela) if (i.data(0, Qt.UserRole) or ("",))[0] == "pavimento")
    janela.navegador._clicou(pavimento, 0)                  # o mesmo pavimento também volta à planta
    pronto(qapp)
    assert janela.prancha_ativa is None
    folha = next(i for i in itens_do_navegador(janela) if i.data(0, Qt.UserRole) == ("prancha", ident))
    assert folha.text(0) == "01  Prancha 01" and folha.parent().text(0) == "Pranchas"
    janela.navegador._clicou(folha, 0)
    pronto(qapp)
    assert janela.prancha_ativa == ident
    janela.c_pav.currentIndexChanged.emit(0)
    pronto(qapp)
    assert janela.prancha_ativa is None


def test_duplicar_reordenar_renomear_e_excluir(janela, qapp):                     # noqa: F811
    a = janela.pranchas.nova()
    b = janela.pranchas.duplicar()
    assert [x.id for x in pranchas(janela)] == [a, b] and janela.prancha_ativa == b
    janela.pranchas.mover(-1)
    assert [x.id for x in pranchas(janela)] == [b, a]
    assert mc.valores(janela.doc.projeto, b, [])["prancha"] == "01/02"
    assert any(getattr(i, "texto", "") == "01/02" for i in janela.vista_prancha.folha().itens)
    assert janela.pranchas.renomear("Planta baixa")
    assert abas(janela)[1][0] == "Planta baixa"
    erros = []
    janela.mensagem.setText("")
    assert not janela.pranchas.renomear("   ")
    assert janela.mensagem.text() and pranchas(janela)[0].nome == "Planta baixa"
    janela.perguntar_confirmacao = lambda *a: False
    janela.pranchas.excluir()
    assert len(pranchas(janela)) == 2
    janela.perguntar_confirmacao = lambda *a: True
    janela.pranchas.excluir()
    assert [x.id for x in pranchas(janela)] == [a] and janela.prancha_ativa == a      # vai para a vizinha
    janela.pranchas.excluir()
    assert pranchas(janela) == [] and janela.prancha_ativa is None and not na_folha(janela)
    for acao in (janela.pranchas.duplicar, janela.pranchas.excluir, lambda: janela.pranchas.mover(1)):
        acao()
        assert janela.mensagem.text()


def test_lancar_ou_desenhar_na_prancha_volta_a_planta(janela, qapp):              # noqa: F811
    janela.pranchas.nova()
    janela.paletas.clicar(next(i for i in janela.paleta.grupos("Tomadas")[0][1]).id)
    assert janela.prancha_ativa is None and type(janela.vista.ferramenta).__name__ == "LancarElemento"
    janela.pranchas.ativar(pranchas(janela)[0].id)
    assert type(janela.vista.ferramenta).__name__ != "LancarElemento"        # a ferramenta fica na planta
    comando(janela, "parede")
    assert janela.prancha_ativa is None and type(janela.vista.ferramenta).__name__ == "DesenharParede"


def test_pontos_digitados_na_prancha_nao_desenham_nada(janela, qapp):             # noqa: F811
    comando(janela, "parede")
    janela.pranchas.nova()
    antes = janela.doc.projeto.para_dict()
    for texto in ("0;0", "@3;0"):
        comando(janela, texto)
    assert janela.doc.projeto.para_dict() == antes and janela.mensagem.text()


def test_desfazer_e_refazer_na_prancha(janela, qapp):                             # noqa: F811
    sala(janela)
    janela.pranchas.nova()
    janela.pranchas.nova()
    comando(janela, "desfazer")
    pronto(qapp)
    assert len(pranchas(janela)) == 1 and janela.prancha_ativa is None and not na_folha(janela)
    comando(janela, "refazer")
    assert len(pranchas(janela)) == 2
    janela.pranchas.ativar(pranchas(janela)[0].id)
    comando(janela, "refazer")
    comando(janela, "desfazer")                                # desfaz a segunda; a primeira continua na tela
    assert janela.prancha_ativa == pranchas(janela)[0].id and na_folha(janela)
    janela.vista_prancha.grab()


def test_abrir_outro_projeto_sai_da_prancha(janela, qapp):                        # noqa: F811
    janela.pranchas.nova()
    janela._trocar_documento(Projeto.novo())
    assert janela.prancha_ativa is None and not na_folha(janela) and len(abas(janela)) == 1


def test_a_folha_acompanha_o_projeto(janela, qapp):                               # noqa: F811
    from eletricabim.desenho.primitivas import Grupo
    from eletricabim.modelo import pranchas as pr
    sala(janela)
    ident = janela.pranchas.nova()
    janela.doc.executar("janela", lambda p: pr.janela_de_planta(p, ident, p.pavimento_ativo, "arquitetura"))
    antes = [i for i in janela.vista_prancha.folha().itens if isinstance(i, Grupo)]
    def mudar(p):
        vistas.alterar(p, p.janelas[0].vista, disciplina="eletrica")
        pr.alterar_janela(p, p.janelas[0].id, escala=200, automatica=False)
    janela.doc.executar("camada", mudar)
    depois = [i for i in janela.vista_prancha.folha().itens if isinstance(i, Grupo)]
    assert antes and depois and antes != depois
    assert not janela.vista_prancha.grab().isNull()


def test_pavimento_novo_na_prancha_volta_para_ele(janela, qapp):                  # noqa: F811
    janela.pranchas.nova()
    assert janela.criar_pavimento("Superior", 3.0)
    assert janela.prancha_ativa is None and not na_folha(janela)


# -- janelas na folha: mouse e teclado --------------------------------------------------------------------------
def folha_com_janela(janela, qapp, retangulo=(50, 50, 120, 80)):                   # noqa: F811
    sala(janela)
    ident = janela.pranchas.nova()
    feita = []
    janela.doc.executar("janela", lambda p: feita.append(
        pr.janela_de_planta(p, ident, p.pavimento_ativo, "arquitetura", retangulo).id))
    pronto(qapp)
    janela.vista_prancha.grab()
    return ident, feita[0]


def janela_de(j, chave):
    return next(x for x in j.doc.projeto.janelas if x.id == chave)


def vista_da(j, chave):
    return vista_de(j.doc.projeto, janela_de(j, chave))


def mouse(v, tipo, mm, modificador=Qt.NoModifier, botao=Qt.LeftButton):
    q = v.para_tela(mm)
    apertados = Qt.NoButton if tipo == QEvent.MouseButtonRelease else botao
    ev = QMouseEvent(tipo, q, QPointF(v.mapToGlobal(q.toPoint())), botao if tipo != QEvent.MouseMove else Qt.NoButton,
                     apertados, modificador)
    QApplication.sendEvent(v, ev)


def arrastar(v, de, ate, modificador=Qt.NoModifier, soltar=True):
    mouse(v, QEvent.MouseButtonPress, de, modificador)
    mouse(v, QEvent.MouseMove, ((de[0] + ate[0]) / 2, (de[1] + ate[1]) / 2), modificador)
    mouse(v, QEvent.MouseMove, ate, modificador)
    if soltar:
        mouse(v, QEvent.MouseButtonRelease, ate, modificador)


def retangulo(j, chave):
    x = janela_de(j, chave)
    return x.x, x.y, x.w, x.h


def passos(j):
    return len(j.doc._desfazer)


def test_clicar_seleciona_e_clicar_fora_solta(janela, qapp):                      # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    antes = passos(janela)
    arrastar(v, (100, 90), (100, 90))
    assert v.selecionada == k and passos(janela) == antes
    arrastar(v, (300, 200), (300, 200))
    assert v.selecionada == ""


def test_arrastar_move_num_passo_so_e_encaixa(janela, qapp):                      # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    antes = passos(janela)
    arrastar(v, (100, 90), (130, 110))
    assert retangulo(janela, k) == pytest.approx((80, 70, 120, 80), abs=0.4) and passos(janela) == antes + 1
    arrastar(v, (130, 110), (61, 110))                         # a borda esquerda cai a ~1 mm da margem
    assert janela_de(janela, k).x == 10
    arrastar(v, (60, 110), (75, 110))
    arrastar(v, (75, 110), (61.2, 110), Qt.AltModifier)       # com Alt não encaixa
    assert janela_de(janela, k).x == pytest.approx(11.2, abs=0.4)


def test_alcas_redimensionam_com_minimo(janela, qapp):                            # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    arrastar(v, (100, 90), (100, 90))
    antes = passos(janela)
    arrastar(v, (170, 130), (200, 150))                        # canto de baixo, à direita
    assert retangulo(janela, k) == pytest.approx((50, 50, 150, 100), abs=0.4) and passos(janela) == antes + 1
    arrastar(v, (50, 100), (70, 100))                          # lado esquerdo
    assert retangulo(janela, k) == pytest.approx((70, 50, 130, 100), abs=0.4)
    arrastar(v, (135, 50), (135, 280))                         # o lado de cima passa do de baixo
    x, y, w, h = retangulo(janela, k)
    assert h == pytest.approx(20) and y + h == pytest.approx(150, abs=0.4)


def test_enquadrar_move_o_desenho_sem_mudar_escala_nem_a_janela(janela, qapp):    # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    p, cat = janela.doc.projeto, janela.catalogo
    escala = fl.escala_da_janela(p, cat, janela_de(janela, k))
    centro = fl.centro_da_janela(p, cat, janela_de(janela, k), escala)
    mouse(v, QEvent.MouseButtonDblClick, (100, 90))
    mouse(v, QEvent.MouseButtonRelease, (100, 90))
    assert v.enquadrando == k
    antes = passos(janela)
    arrastar(v, (100, 90), (120, 80))                          # desenho 20 mm para a direita e 10 para cima
    x = janela_de(janela, k)
    assert (x.cx, x.cy) == pytest.approx((centro[0] - 20 * escala / 1000, centro[1] - 10 * escala / 1000), abs=0.05)
    assert retangulo(janela, k) == (50, 50, 120, 80) and x.automatica and passos(janela) == antes + 1
    janela._esc()
    assert v.enquadrando == "" and v.selecionada == k
    janela._esc()
    assert v.selecionada == ""


def test_teclado_apaga_e_move(janela, qapp):                                      # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    paredes = len(janela.doc.projeto.paredes)
    janela.vista.selecao = [janela.doc.projeto.paredes[0].id]       # seleção esquecida na planta
    QTest.keyClick(v, Qt.Key_Delete)
    assert len(janela.doc.projeto.paredes) == paredes and janela.doc.projeto.janelas
    v.selecionar(k)
    QTest.keyClick(v, Qt.Key_Right)
    QTest.keyClick(v, Qt.Key_Down, Qt.ShiftModifier)
    assert retangulo(janela, k) == (51, 60, 120, 80)
    janela.executar_comando("apagar")
    assert janela.doc.projeto.janelas == [] and len(janela.doc.projeto.paredes) == paredes and v.selecionada == ""
    assert janela.prancha_ativa


def test_desfazer_durante_o_arrasto_nao_recria_nem_quebra(janela, qapp):          # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    v = janela.vista_prancha
    arrastar(v, (100, 90), (130, 90), soltar=False)
    comando(janela, "desfazer")                                # desfaz a criação da janela
    mouse(v, QEvent.MouseMove, (150, 90))
    mouse(v, QEvent.MouseButtonRelease, (150, 90))
    v.grab()
    assert janela.doc.projeto.janelas == [] and v.selecionada == ""
    comando(janela, "desfazer")                                # desfaz a prancha, com ela aberta
    mouse(v, QEvent.MouseButtonRelease, (150, 90))
    assert janela.prancha_ativa is None


def test_nova_janela_pela_faixa(janela, qapp):                                    # noqa: F811
    sala(janela)
    janela.pranchas.nova()
    primeira = janela.pranchas.nova_janela()
    x = janela_de(janela, primeira)
    assert janela.vista_prancha.selecionada == primeira and (x.x, x.y, x.w) == (10, 10, 400)
    assert "fora-da-margem" not in [a.codigo for a in janela.vista_prancha.folha().avisos]
    segunda = janela.pranchas.nova_janela()
    y = janela_de(janela, segunda)
    assert y.w < x.w and y.h < x.h
    terceira = janela.pranchas.duplicar_janela()
    assert len(janela.doc.projeto.janelas) == 3 and janela.vista_prancha.selecionada == terceira
    janela.pranchas.excluir_janela()
    assert len(janela.doc.projeto.janelas) == 2


# -- painel de propriedades ---------------------------------------------------------------------------------------
def digitar(j, chave, texto):
    w = j.painel_prancha.campos[chave]
    w.setText(texto)
    w.editingFinished.emit()


def escolher(j, chave, texto):
    w = j.painel_prancha.campos[chave]
    i = w.findText(texto)
    assert i >= 0, (chave, texto, [w.itemText(n) for n in range(w.count())])
    w.setCurrentIndex(i)
    w.activated.emit(i)


def marcar(j, chave, sim):
    w = j.painel_prancha.campos[chave]
    if w.isChecked() != sim:
        w.click()


def test_painel_da_janela(janela, qapp):                                          # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    janela.vista_prancha.selecionar(k)
    pronto(qapp)
    assert janela.pilha_propriedades.currentWidget() is janela.painel_prancha
    for chave, valor in (("x", "20"), ("y", "30,5"), ("w", "200"), ("h", "100")):
        digitar(janela, chave, valor)
    assert retangulo(janela, k) == (20, 30.5, 200, 100)
    escolher(janela, "escala", "1:100")
    x = janela_de(janela, k)
    assert (x.escala, x.automatica) == (100, False)
    campo = janela.painel_prancha.campos["escala"]
    campo.setEditText("1:60")
    campo.lineEdit().editingFinished.emit()
    assert janela_de(janela, k).escala == 60
    campo = janela.painel_prancha.campos["escala"]
    campo.setCurrentIndex(0)
    campo.activated.emit(0)
    assert janela_de(janela, k).automatica
    for chave in ("contorno", "norte", "escala_grafica"):
        marcar(janela, chave, True)
    marcar(janela, "mostrar_titulo", False)
    x = janela_de(janela, k)
    assert x.contorno and x.norte and x.escala_grafica and not x.mostrar_titulo
    janela.doc.executar("c", lambda p: pr.alterar_janela(p, k, cx=1.0, cy=1.0))
    janela.painel_prancha.campos["centralizar"].click()
    assert janela_de(janela, k).cx is None
    outro = []
    janela.doc.executar("pav", lambda p: outro.append(op.novo_pavimento(p, "Superior", 3.0).id))
    janela.doc.executar("v", lambda p: vistas.alterar(p, janela_de(janela, k).vista, pav=outro[0]))
    pronto(qapp)
    assert "não tem nada para mostrar" in janela.painel_prancha.avisos.text()


@pytest.mark.parametrize("chave, texto", [("w", "0"), ("h", "abc"), ("x", "nan"), ("w", "1e9"), ("y", "")])
def test_valor_absurdo_na_janela_avisa_e_volta(janela, qapp, chave, texto):       # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    janela.vista_prancha.selecionar(k)
    antes = retangulo(janela, k)
    janela.mensagem.setText("")
    digitar(janela, chave, texto)
    pronto(qapp)
    assert retangulo(janela, k) == antes and janela.mensagem.text()
    assert float(janela.painel_prancha.campos[chave].text().replace(",", ".")) == pytest.approx(
        getattr(janela_de(janela, k), chave))


def test_escala_digitada_errada_avisa(janela, qapp):                              # noqa: F811
    _, k = folha_com_janela(janela, qapp)
    janela.vista_prancha.selecionar(k)
    for texto in ("abc", "1:0", "1:999999", "-5", ""):
        janela.mensagem.setText("")
        campo = janela.painel_prancha.campos["escala"]
        campo.setEditText(texto)
        campo.lineEdit().editingFinished.emit()
        assert janela.mensagem.text() and janela_de(janela, k).automatica, texto


def test_painel_da_prancha_e_ajustar_a_folha(janela, qapp):                       # noqa: F811
    ident, k = folha_com_janela(janela, qapp, (200, 150, 200, 120))
    pronto(qapp)
    assert "ajustar" not in janela.painel_prancha.campos
    escolher(janela, "formato", "A4")
    escolher(janela, "orientacao", "Retrato")
    x = pr.prancha(janela.doc.projeto, ident)
    assert (x.formato, x.paisagem) == ("A4", False) and retangulo(janela, k) == (200, 150, 200, 120)
    janela.painel_prancha.campos["ajustar"].click()
    a = janela_de(janela, k)
    assert a.x >= 10 and a.y >= 10 and a.x + a.w <= 200 and a.y + a.h + 10 <= 287
    assert not janela.painel_prancha.campos["largura"].isEnabled()
    escolher(janela, "formato", pr.PERSONALIZADO)
    digitar(janela, "largura", "600")
    digitar(janela, "altura", "400")
    digitar(janela, "margem_esq", "25")
    digitar(janela, "nome", "Detalhes")
    digitar(janela, "conteudo", "Detalhe geral")
    marcar(janela, "moldura", False)
    marcar(janela, "com_carimbo", False)
    x = pr.prancha(janela.doc.projeto, ident)
    assert (pr.tamanho(x), x.margem_esq, x.nome, x.conteudo) == ((600, 400), 25, "Detalhes", "Detalhe geral")
    assert not x.moldura and not x.com_carimbo
    janela.mensagem.setText("")
    digitar(janela, "margem_dir", "500")
    assert janela.mensagem.text() and pr.prancha(janela.doc.projeto, ident).margem_dir == 10


def test_avisos_da_folha_aparecem_no_painel(janela, qapp):                        # noqa: F811
    folha_com_janela(janela, qapp)
    janela.doc.executar("obra", lambda p: mc.definir(p, "obra", "x" * 600))
    pronto(qapp)
    assert "não cabe no carimbo" in janela.painel_prancha.avisos.text()
    janela.pranchas.voltar_a_planta()
    assert janela.pilha_propriedades.currentWidget() is janela.propriedades


# -- carimbo ------------------------------------------------------------------------------------------------------
def test_dialogo_do_carimbo_aplica_tudo_num_passo(janela, qapp, tmp_path):        # noqa: F811
    ident = janela.pranchas.nova()
    outra = janela.pranchas.nova()
    janela.pranchas.ativar(ident)
    logo = tmp_path / "logo.png"
    logo.write_bytes(png(60, 30))

    def preencher(d):
        d.valores["obra"].setText("Casa da praça")
        d.rotulos["cliente"].setText("Contratante")
        d.ocultos["crea"].setChecked(True)
        d.acrescentar_campo("Contrato")
        d.valores["extra:1"].setText("CT-1")
        assert d.valores["obra"].text() == "Casa da praça"       # remontar o formulário não perde o digitado
        d.escolher_logo(str(logo))
        d.norte.setText("45")
        d.nova_revisao["descricao"].setText("Emissão")
        d.nova_revisao["por"].setText("MV")
        d.todas.setChecked(True)
        d.acrescentar_revisao()
    antes_dict, antes = janela.doc.projeto.para_dict(), passos(janela)
    janela.executar_dialogo = lambda d: preencher(d) or False                      # Cancelar
    janela.pranchas.editar_carimbo()
    assert janela.doc.projeto.para_dict() == antes_dict and passos(janela) == antes
    janela.executar_dialogo = lambda d: preencher(d) or True
    janela.pranchas.editar_carimbo()
    p = janela.doc.projeto
    assert passos(janela) == antes + 1
    assert mc.valor(p, "obra") == "Casa da praça" and mc.rotulo(p, "cliente") == "Contratante"
    assert mc.oculto(p, "crea") and mc.valor(p, "extra:1") == "CT-1" and mc.norte(p) == 45
    assert p.carimbo["logo"] in p.recursos
    assert [[r["descricao"] for r in x.revisoes] for x in p.pranchas] == [["Emissão"], ["Emissão"]]
    com_tudo = p.para_dict()
    comando(janela, "desfazer")
    assert janela.doc.projeto.para_dict() == antes_dict
    comando(janela, "refazer")
    assert janela.doc.projeto.para_dict() == com_tudo
    d = DialogoCarimbo(janela, ident)
    d.revisoes.selectRow(0)
    d.remover_revisao()
    d.retirar_logo()
    d.remover_campo("extra:1")
    janela.doc.executar("carimbo", d.aplicar_em)
    p = janela.doc.projeto
    assert pr.prancha(p, ident).revisoes == [] and len(pr.prancha(p, outra).revisoes) == 1
    assert not p.carimbo.get("logo") and mc.extras(p) == []


def test_abrir_e_confirmar_o_carimbo_sem_mudar_nada_nao_cria_passo(janela, qapp):  # noqa: F811
    janela.pranchas.nova()
    antes = passos(janela)
    janela.executar_dialogo = lambda d: True
    janela.pranchas.editar_carimbo()
    assert passos(janela) == antes


def test_dialogo_recusa_logotipo_e_norte_errados(janela, qapp, tmp_path):         # noqa: F811
    d = DialogoCarimbo(janela, janela.pranchas.nova())
    erros = []
    janela.mostrar_erro = erros.append
    ruim = tmp_path / "x.png"
    ruim.write_bytes(b"lixo")
    d.escolher_logo(str(ruim))
    d.escolher_logo(str(tmp_path / "nao-existe.png"))
    assert len(erros) == 2
    d.norte.setText("abc")
    assert not d.conferir() and len(erros) == 3
    d.norte.setText("0")
    assert d.conferir()


# -- exportação -----------------------------------------------------------------------------------------------------
def paginas(caminho):
    d = QPdfDocument(None)
    d.load(str(caminho))
    return [d.getAllText(i).text() for i in range(d.pageCount())]


def test_exportar_atual_algumas_e_todas(janela, qapp, tmp_path):                  # noqa: F811
    sala(janela)
    ids = []
    for nome in ("Um", "Dois", "Três"):
        ids.append(janela.pranchas.nova())
        janela.pranchas.renomear(nome)
        janela.pranchas.nova_janela()
    pedidos = []
    janela.perguntar_confirmacao = lambda *a: pedidos.append(a) or True
    for quais, numeros in (("atual", ["03/03"]), ("todas", ["01/03", "02/03", "03/03"]),
                           ([ids[2], ids[0]], ["01/03", "03/03"])):
        destino = tmp_path / f"{len(numeros)}.pdf"
        janela.perguntar_salvar = lambda *a, d=destino: str(d)
        assert janela.pranchas.exportar(quais)
        textos = paginas(destino)
        assert len(textos) == len(numeros) and all(n in t for n, t in zip(numeros, textos))
    assert pedidos == []
    janela.perguntar_pranchas = lambda: [ids[1]]
    janela.perguntar_salvar = lambda *a: str(tmp_path / "sem-extensao")
    assert janela.pranchas.exportar_algumas()
    assert len(paginas(tmp_path / "sem-extensao.pdf")) == 1
    janela.perguntar_pranchas = lambda: None
    assert not janela.pranchas.exportar_algumas()


def test_exportar_sem_prancha_cancelado_com_aviso_ou_com_erro(janela, qapp, tmp_path):  # noqa: F811
    janela.mensagem.setText("")
    assert not janela.pranchas.exportar("todas") and janela.mensagem.text()
    janela.pranchas.nova()
    janela.perguntar_salvar = lambda *a: ""
    assert not janela.pranchas.exportar("atual")
    janela.doc.executar("obra", lambda p: mc.definir(p, "obra", "x" * 600))
    pedidos = []
    janela.perguntar_confirmacao = lambda t, texto: pedidos.append(texto) or False
    janela.perguntar_salvar = lambda *a: str(tmp_path / "a.pdf")
    assert not janela.pranchas.exportar("atual")
    assert pedidos and "Prancha 01" in pedidos[0] and not (tmp_path / "a.pdf").exists()
    erros = []
    janela.mostrar_erro = erros.append
    janela.perguntar_confirmacao = lambda *a: True
    janela.perguntar_salvar = lambda *a: str(tmp_path / "pasta-que-nao-existe" / "a.pdf")
    assert not janela.pranchas.exportar("atual") and len(erros) == 1


def test_lista_para_escolher_algumas_pranchas(janela, qapp):                      # noqa: F811
    a = janela.pranchas.nova()
    b = janela.pranchas.nova()
    d = DialogoPranchas(janela.doc.projeto, b, janela)
    assert d.marcadas() == [b]
    d.lista.item(0).setCheckState(Qt.Checked)
    assert d.marcadas() == [a, b]


def test_botoes_da_aba_pranchas(janela, qapp):                                    # noqa: F811
    from PySide6.QtWidgets import QToolButton
    pagina = janela.faixa.widget(janela.faixa.abas().index("Pranchas"))
    textos = {b.text() for b in pagina.findChildren(QToolButton)}
    assert {"Nova prancha", "Duplicar", "Renomear", "Excluir", "Janela de planta", "Duplicar janela",
            "Excluir janela", "Editar carimbo", "PDF desta", "PDF de algumas", "PDF de todas"} <= textos


def test_a_linha_de_ajuda_acompanha_a_vista(janela, qapp):                       # noqa: F811
    na_planta = janela.mensagem.text()
    assert "parede" in na_planta.lower()
    janela.pranchas.nova()
    assert "janela" in janela.mensagem.text().lower() and "parede" not in janela.mensagem.text().lower()
    janela.abas_vista.setCurrentIndex(0)
    pronto(qapp)
    assert janela.mensagem.text() == na_planta
