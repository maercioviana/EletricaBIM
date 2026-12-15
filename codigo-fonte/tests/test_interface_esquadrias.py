# SPDX-License-Identifier: GPL-3.0-or-later
"""Tela de portas e janelas: colocar na medida."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from eletricabim.modelo import esquadrias
from eletricabim.modelo import operacoes as op
from obra import Obra
from test_interface import clicar, comando, janela, pixel                      # noqa: F401 (fixture)
from test_interface_arquitetura import mouse


@pytest.fixture
def cena(janela, qapp):                                                          # noqa: F811
    """Sala de 3,00 × 3,00 m livres, paredes de 15 cm: baixo, direita, cima, esquerda."""
    janela.doc.executar("cena", lambda p: Obra(p, janela.catalogo).paredes(
        ((0, 0), (3.15, 0)), ((3.15, 0), (3.15, 3.15)), ((3.15, 3.15), (0, 3.15)), ((0, 3.15), (0, 0))))
    janela.vista.centralizar((2.0, 1.6), 110.0)
    janela.ids = [w.id for w in janela.doc.projeto.paredes]
    qapp.processEvents()
    return janela


def aberturas(j):
    return j.doc.projeto.aberturas


@pytest.mark.parametrize("tipo, ident", [(m.tipo, m.id) for m in esquadrias.MODELOS if m.lancavel])
def test_cada_modelo_e_lancado_pela_barra(cena, qapp, tipo, ident):
    comando(cena, tipo)
    cena.barra_opcoes.definir_esquadria(modelo=ident)
    m = esquadrias.modelo(tipo, ident)
    assert cena.barra_opcoes.esquadria() == (ident, m.largura, m.altura, m.peitoril)
    if m.largura > 1.9:
        cena.barra_opcoes.definir_esquadria(largura="1,80")
    clicar(cena, 1.575, 0.02)
    (a,) = aberturas(cena)
    assert (a.tipo, a.modelo, a.altura, a.peitoril) == (tipo, ident, m.altura, m.peitoril)
    assert a.parede == cena.ids[0] and a.centro == pytest.approx(1.575, abs=0.05)


def test_barra_da_porta_esconde_o_peitoril(cena, qapp):
    barra = cena.barra_opcoes
    comando(cena, "porta")
    qapp.processEvents()
    assert barra.isVisible() and barra.modelos.isVisible() and not barra.peitoril.isVisible()
    assert barra.modelos.currentData() == "1_folha" and barra.largura.text() == "0,90"
    comando(cena, "janela")
    qapp.processEvents()
    assert barra.peitoril.isVisible() and barra.modelos.currentData() == "correr"
    assert [barra.modelos.itemData(i) for i in range(barra.modelos.count())] == ["correr", "basculante", "maxim_ar"]
    comando(cena, "parede")
    qapp.processEvents()
    assert not barra.modelos.isVisible()


@pytest.mark.parametrize("y, lado", [(0.05, 1), (-0.05, -1)])
@pytest.mark.parametrize("invertida", [False, True])
def test_abre_para_o_lado_do_cursor_em_qualquer_sentido_da_parede(cena, y, lado, invertida):
    if invertida:
        cena.doc.executar("virar", lambda p: op.redefinir_pontas(p, cena.ids[0], (3.15, 0), (0, 0)))
    comando(cena, "porta")
    clicar(cena, 1.5, y)
    (a,) = aberturas(cena)
    assert a.lado == (-lado if invertida else lado)


def test_tab_troca_a_dobradica_com_o_foco_na_planta_ou_na_linha(cena, qapp):
    comando(cena, "porta")
    mouse(cena, 1.5, 0.05)
    QTest.keyClick(cena.vista, Qt.Key_Tab)
    assert cena.vista.ferramenta.previa()["dobradica"] == "fim"
    QTest.keyClick(cena.linha, Qt.Key_Tab)
    assert cena.vista.ferramenta.previa()["dobradica"] == "inicio"
    QTest.keyClick(cena.linha, Qt.Key_Tab)
    clicar(cena, 1.5, 0.05)
    assert aberturas(cena)[0].dobradica == "fim"
    comando(cena, "se")
    QTest.keyClick(cena.vista, Qt.Key_Tab)
    assert aberturas(cena)[0].dobradica == "fim"


def test_previa_mostra_as_distancias_livres(cena):
    comando(cena, "porta")
    mouse(cena, 0.675, 0.05)
    v = cena.vista.ferramenta.previa()
    assert v["parede"] == cena.ids[0] and v["antes"] == pytest.approx(0.15, abs=0.05)
    assert v["antes"] + v["depois"] == pytest.approx(3.0 - 0.9)
    mouse(cena, 1.5, 1.5)
    assert cena.vista.ferramenta.previa() is None


@pytest.mark.parametrize("x, ombreiras", [(0.6, (0.225, 1.125)), (2.6, (2.025, 2.925))])
def test_distancia_digitada_perto_do_canto(cena, x, ombreiras):
    comando(cena, "porta")
    mouse(cena, x, 0.05)
    comando(cena, "0,15")
    (a,) = aberturas(cena)
    assert (a.centro - 0.45, a.centro + 0.45) == pytest.approx(ombreiras)
    comando(cena, "desfazer")
    assert not aberturas(cena)


@pytest.mark.parametrize("texto", ["abc", "0", "-1", "900", "2,5", "1e9"])
def test_distancia_errada_avisa_nao_muda_e_a_ferramenta_continua(cena, texto):
    comando(cena, "porta")
    mouse(cena, 0.6, 0.05)
    revisao = cena.doc.revisao
    comando(cena, texto)
    assert cena.doc.revisao == revisao and cena.mensagem.text()
    assert type(cena.vista.ferramenta).__name__ == "InserirAbertura"
    clicar(cena, 1.5, 0.02)
    assert len(aberturas(cena)) == 1


def test_distancia_com_o_cursor_fora_de_parede(cena):
    comando(cena, "porta")
    mouse(cena, 1.5, 1.5)
    comando(cena, "0,15")
    assert not aberturas(cena) and "parede" in cena.mensagem.text()


@pytest.mark.parametrize("campo, texto", [("largura", "abc"), ("largura", "0"), ("largura", "-1"),
                                          ("altura", "900"), ("altura", ""), ("largura", "5")])
def test_barra_com_medida_errada(cena, campo, texto):
    comando(cena, "porta")
    cena.barra_opcoes.definir_esquadria(**{campo: texto})
    clicar(cena, 1.5, 0.02)
    assert not aberturas(cena) and cena.mensagem.text()
    assert type(cena.vista.ferramenta).__name__ == "InserirAbertura"
    cena.barra_opcoes.definir_esquadria(modelo="vao")
    clicar(cena, 1.5, 0.02)
    assert len(aberturas(cena)) == 1


def test_as_medidas_ficam_ate_trocar_de_modelo(cena):
    barra = cena.barra_opcoes
    comando(cena, "porta")
    barra.definir_esquadria(largura="0,80")
    clicar(cena, 0.8, 0.02)
    comando(cena, "janela")
    barra.definir_esquadria(peitoril="1,30")
    comando(cena, "porta")
    assert barra.largura.text() == "0,80"
    comando(cena, "janela")
    assert barra.peitoril.text() == "1,30"
    barra.definir_esquadria(modelo="basculante")
    assert (barra.largura.text(), barra.peitoril.text()) == ("0,60", "1,60")


def test_sobre_outra_esquadria_ou_divisoria_nao_lanca(cena):
    cena.doc.executar("ramo", lambda p: Obra(p, cena.catalogo).paredes(((1.575, 0), (1.575, 1.0))))
    comando(cena, "porta")
    clicar(cena, 1.5, 0.02)
    assert not aberturas(cena) and "cabe" in cena.mensagem.text()
    cena.barra_opcoes.definir_esquadria(largura="0,80")
    clicar(cena, 0.7, 0.02)
    assert len(aberturas(cena)) == 1
    clicar(cena, 0.9, 0.02)
    assert len(aberturas(cena)) == 1


# -- corrigir na planta ------------------------------------------------------------

def porta_na_sala(j, qapp, modelo="1_folha", largura=0.9, centro=1.5, tipo="porta"):
    feita = []
    j.doc.executar("porta", lambda p: feita.append(op.nova_abertura(
        p, j.ids[0], tipo, centro, largura, 2.1 if tipo == "porta" else 0.6, 0.0 if tipo == "porta" else 1.5,
        modelo=modelo).id))
    j.vista.selecionar(feita)
    qapp.processEvents()
    return feita[0]


def ab(j, ident):
    return j.doc.projeto.abertura(ident)


def indice(j, tipo):
    return next(i for i, c in enumerate(j.vista.cotas()) if c.tipo == tipo)


def test_cotas_da_porta_selecionada(cena, qapp):
    porta_na_sala(cena, qapp)
    assert {c.tipo: round(c.valor, 3) for c in cena.vista.cotas()} == {"antes": 0.975, "depois": 1.125,
                                                                      "largura": 0.9}
    caixas = [cena.vista.retangulo_cota(i) for i in range(3)]
    assert not any(a.intersects(b) for k, a in enumerate(caixas) for b in caixas[k + 1:])


@pytest.mark.parametrize("tipo, centro", [("antes", 1.125), ("depois", 2.025)])
def test_distancia_digitada_desliza(cena, qapp, tipo, centro):
    ident = porta_na_sala(cena, qapp)
    assert cena.vista.editar_cota(indice(cena, tipo), "0,60")
    assert ab(cena, ident).centro == pytest.approx(centro) and ab(cena, ident).largura == 0.9
    assert cena.vista.selecao == [ident]
    comando(cena, "desfazer")
    assert ab(cena, ident).centro == 1.5


def test_largura_digitada_mantem_o_centro(cena, qapp):
    ident = porta_na_sala(cena, qapp)
    assert cena.vista.editar_cota(indice(cena, "largura"), "1,20")
    assert (ab(cena, ident).largura, ab(cena, ident).centro) == (1.2, 1.5)


@pytest.mark.parametrize("tipo", ["antes", "largura"])
@pytest.mark.parametrize("texto", ["", "abc", "0", "-1", "1e9", "2,9"])
def test_cota_da_porta_com_valor_errado(cena, qapp, tipo, texto):
    porta_na_sala(cena, qapp)
    revisao = cena.doc.revisao
    assert not cena.vista.editar_cota(indice(cena, tipo), texto)
    assert cena.doc.revisao == revisao and cena.mensagem.text()
    assert cena.vista.editar_cota(indice(cena, "antes"), "0,60")


@pytest.mark.parametrize("modelo, tipo, esperadas", [
    ("1_folha", "porta", ["lado", "dobradica"]), ("2_folhas", "porta", ["lado"]),
    ("correr", "porta", ["lado", "dobradica"]), ("vao", "porta", []), ("correr", "janela", []),
    ("basculante", "janela", ["lado"]), ("maxim_ar", "janela", ["lado"])])
def test_setas_conforme_o_modelo(cena, qapp, modelo, tipo, esperadas):
    porta_na_sala(cena, qapp, modelo, 0.9, tipo=tipo)
    assert [k for k, _ in cena.vista.setas()] == esperadas
    caixas = [r for _, r in cena.vista.setas()] + [cena.vista.retangulo_cota(i) for i in range(len(cena.vista.cotas()))]
    assert not any(a.intersects(b) for k, a in enumerate(caixas) for b in caixas[k + 1:])


@pytest.mark.parametrize("qual, campo, depois", [("lado", "lado", -1), ("dobradica", "dobradica", "fim")])
def test_seta_inverte_por_clique_com_um_desfazer(cena, qapp, qual, campo, depois):
    ident = porta_na_sala(cena, qapp)
    antes = getattr(ab(cena, ident), campo)
    caixa = dict(cena.vista.setas())[qual]
    QTest.mouseClick(cena.vista, Qt.LeftButton, Qt.NoModifier, caixa.center().toPoint())
    assert getattr(ab(cena, ident), campo) == depois and cena.vista.selecao == [ident]
    comando(cena, "desfazer")
    assert getattr(ab(cena, ident), campo) == antes


def arrastar(j, de, ate):
    QTest.mousePress(j.vista, Qt.LeftButton, Qt.NoModifier, pixel(j, *de))
    QTest.mouseMove(j.vista, pixel(j, *ate))
    QTest.mouseRelease(j.vista, Qt.LeftButton, Qt.NoModifier, pixel(j, *ate))


def test_arrastar_na_mesma_parede_desliza_sem_pular(cena, qapp):
    ident = porta_na_sala(cena, qapp)
    arrastar(cena, (1.7, 0.0), (2.2, 0.0))
    assert ab(cena, ident).centro == pytest.approx(2.0, abs=0.03) and ab(cena, ident).parede == cena.ids[0]
    comando(cena, "desfazer")
    assert ab(cena, ident).centro == 1.5


@pytest.mark.parametrize("y, lado", [(3.12, 1), (3.18, -1)])
def test_arrastar_para_outra_parede_abre_para_onde_foi_solta(cena, qapp, y, lado):
    ident = porta_na_sala(cena, qapp)
    arrastar(cena, (1.5, 0.0), (1.5, y))                       # parede de cima, desenhada para a esquerda
    a = ab(cena, ident)
    assert a.parede == cena.ids[2] and a.lado == lado and a.centro == pytest.approx(1.65, abs=0.03)


@pytest.mark.parametrize("destino", [(1.5, 1.6), (0.15, 0.0), (3.15, 3.1)])
def test_arrastar_para_o_vazio_ou_onde_nao_cabe_nao_muda(cena, qapp, destino):
    ident = porta_na_sala(cena, qapp)
    revisao = cena.doc.revisao
    arrastar(cena, (1.5, 0.0), destino)
    assert cena.doc.revisao == revisao and cena.mensagem.text() and ab(cena, ident).centro == 1.5


def test_clique_simples_na_porta_selecionada_nao_move(cena, qapp):
    ident = porta_na_sala(cena, qapp)
    revisao = cena.doc.revisao
    clicar(cena, 1.5, 0.0)
    assert cena.doc.revisao == revisao and cena.vista.selecao == [ident]


@pytest.mark.parametrize("o_que", ["desfazer", "novo projeto", "ferramenta", "roda", "apagar"])
def test_campo_de_cota_aberto_nao_aplica_em_item_que_mudou(cena, qapp, o_que):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent
    ident = porta_na_sala(cena, qapp)
    cena.vista.abrir_campo_cota(indice(cena, "antes"))
    if o_que == "desfazer":
        comando(cena, "desfazer")
    elif o_que == "novo projeto":
        cena.novo()
    elif o_que == "ferramenta":
        comando(cena, "parede")
    elif o_que == "apagar":
        cena.doc.executar("apagar", lambda p: op.excluir(p, [ident]))
    else:
        cena.vista.wheelEvent(QWheelEvent(QPointF(50, 50), QPointF(50, 50), QPoint(0, 0), QPoint(0, 120),
                                          Qt.NoButton, Qt.NoModifier, Qt.NoScrollPhase, False))
    qapp.processEvents()
    assert cena.vista.campo_cota is None
    cena.vista.editar_cota(0, "0,60")                          # sem erro, haja ou não o que editar
    cena.vista.repaint()


def test_modelo_nas_propriedades(cena, qapp):
    ident = porta_na_sala(cena, qapp)
    campo = cena.propriedades.campos["modelo"]
    assert [campo.itemData(i) for i in range(campo.count())] == ["1_folha", "2_folhas", "correr", "vao"]
    campo.setCurrentIndex(campo.findData("correr"))
    qapp.processEvents()
    assert ab(cena, ident).modelo == "correr"
    janela_velha = porta_na_sala(cena, qapp, "", 0.6, 2.6, tipo="janela")
    campo = cena.propriedades.campos["modelo"]
    assert campo.currentData() == "simples" and campo.count() == 4
    campo.setCurrentIndex(campo.findData("basculante"))
    qapp.processEvents()
    assert ab(cena, janela_velha).modelo == "basculante"
    campo = cena.propriedades.campos["modelo"]
    assert campo.findData("simples") < 0


def test_previa_avisa_quando_nao_cabe(cena):
    comando(cena, "porta")
    mouse(cena, 0.1, 0.05)                                     # em cima do canto
    assert cena.vista.ferramenta.previa()["cabe"] is False
    mouse(cena, 1.5, 0.05)
    assert cena.vista.ferramenta.previa()["cabe"] is True
