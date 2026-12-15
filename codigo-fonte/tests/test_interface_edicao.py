# SPDX-License-Identifier: GPL-3.0-or-later
"""Tela de edição da arquitetura: comandos por clique, cotas temporárias, arrasto, medir e filtrar."""
import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QToolButton

from eletricabim.interface import comandos, cotas_temporarias
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from obra import Obra
from test_interface import clicar, comando, janela, pixel                       # noqa: F401 (fixture)
from test_interface_arquitetura import areas, mouse, paredes


@pytest.fixture
def cena(janela, qapp):                                                          # noqa: F811
    """Três ambientes de 9 m², com a vista enquadrando tudo. Ids na ordem: baixo, direita, cima, esquerda, d1, d2."""
    def montar(p):
        Obra(p, janela.catalogo).paredes(((0, 0), (9.45, 0)), ((9.45, 0), (9.45, 3.15)), ((9.45, 3.15), (0, 3.15)),
                                         ((0, 3.15), (0, 0)), ((3.15, 0), (3.15, 3.15)), ((6.3, 0), (6.3, 3.15)))
    janela.doc.executar("cena", montar)
    janela.vista.centralizar((4.7, 1.6), 80.0)
    janela.ids = [w.id for w in janela.doc.projeto.paredes]
    qapp.processEvents()
    return janela


def parede(j, k):
    return j.doc.projeto.parede(j.ids[k])


def selecionar(j, qapp, *k):
    j.vista.selecionar([j.ids[i] for i in k])
    qapp.processEvents()


def indice(j, tipo, lado=None):
    lista = cotas_temporarias.cotas(j.doc.projeto, j.vista.selecao[0])
    return next(i for i, c in enumerate(lista) if c.tipo == tipo and (lado is None or c.lado == lado))


def botoes_da_aba(janela, aba):                                                   # noqa: F811
    pagina = janela.faixa.widget(janela.faixa.abas().index(aba))
    return pagina, {b.text() for b in pagina.findChildren(QToolButton)}


def test_abas_arquitetura_e_editar_agrupadas_e_atalhos_novos(janela):                        # noqa: F811
    for texto, nome in (("rec", "retangulo"), ("ex", "eixo"), ("tr", "aparar"), ("un", "unir"), ("al", "alinhar"),
                        ("pr", "paralela"), ("dv", "dividir"), ("es", "espelhar"), ("md", "medir"),
                        ("fi", "filtrar"), ("e", "apagar"), ("pa", "parede")):
        assert comandos.resolver(texto) == nome
    pagina, botoes = botoes_da_aba(janela, "Arquitetura")
    assert {r.text() for r in pagina.findChildren(QLabel)} >= {"Desenhar", "Esquadrias"}
    assert botoes >= {"Parede", "Retângulo", "Eixo", "Tipos de parede", "Porta", "Janela", "Ambiente"}
    edicao = {"Desfazer", "Refazer", "Selecionar", "Filtrar seleção", "Mover", "Copiar", "Girar", "Espelhar",
              "Espelhar ↔", "Espelhar ↕", "Apagar", "Aparar/estender", "Unir cantos", "Alinhar", "Paralela", "Dividir",
              "Dividir caixa", "Apagar automáticos", "Medir"}
    assert botoes_da_aba(janela, "Editar")[1] >= edicao
    for aba in janela.faixa.abas():                                # transferidos, não repetidos
        assert aba == "Editar" or not botoes_da_aba(janela, aba)[1] & edicao, aba


@pytest.mark.parametrize("rotulo", ["Aparar/estender", "Unir cantos", "Alinhar", "Paralela", "Dividir", "Medir"])
def test_cada_botao_abre_a_ferramenta_com_dica(janela, qapp, rotulo):             # noqa: F811
    pagina = janela.faixa.widget(janela.faixa.abas().index("Editar"))
    (b,) = [b for b in pagina.findChildren(QToolButton) if b.text() == rotulo]
    b.click()
    assert type(janela.vista.ferramenta).__name__ != "Selecionar"
    assert janela.mensagem.text() == janela.vista.ferramenta.dica and "Esc" in janela.mensagem.text()
    comando(janela, "esc")
    assert type(janela.vista.ferramenta).__name__ == "Selecionar"


def test_aparar_em_sequencia_ate_o_esc(cena):
    cena.doc.executar("sobras", lambda p: Obra(p, cena.catalogo).paredes(((1, 1.5), (4.5, 1.5)), ((1, 2.2), (4.5, 2.2))))
    comando(cena, "tr")
    clicar(cena, 3.15, 0.6)                                      # referência: a primeira interna
    clicar(cena, 2.0, 1.5)                                       # fica o trecho da esquerda
    clicar(cena, 2.0, 2.2)
    assert paredes(cena)[-2:] == [((1, 1.5), (3.15, 1.5)), ((1, 2.2), (3.15, 2.2))]
    comando(cena, "esc")
    assert type(cena.vista.ferramenta).__name__ == "Selecionar"


def test_aparar_recusado_mostra_a_mensagem_e_a_ferramenta_continua(cena):
    cena.doc.executar("ponto", lambda p: Obra(p, cena.catalogo).lancar("tomada", 7.0, 0.2))
    comando(cena, "tr")
    clicar(cena, 6.3, 1.0)
    clicar(cena, 2.0, 0.0)                                       # apararia o trecho onde está o ponto
    assert "tomada" in cena.mensagem.text() and len(cena.doc.projeto.paredes) == 6
    assert type(cena.vista.ferramenta).__name__ == "Aparar"


def test_unir_cantos_por_dois_cliques(cena):
    cena.doc.executar("cruz", lambda p: Obra(p, cena.catalogo).paredes(((1, 1.5), (2.5, 1.5)), ((2.0, 2.0), (2.0, 2.8))))
    comando(cena, "un")
    clicar(cena, 1.3, 1.5)
    clicar(cena, 2.0, 2.4)
    assert paredes(cena)[-2:] == [((1, 1.5), (2, 1.5)), ((2, 1.5), (2, 2.8))]


def test_alinhar_face_com_face(cena):
    cena.doc.executar("solta", lambda p: Obra(p, cena.catalogo).paredes(((1, 1.8), (2.5, 1.8))))
    comando(cena, "al")
    clicar(cena, 4.0, 3.075)                                     # face de dentro da parede de cima
    clicar(cena, 1.5, 1.875)                                     # face de cima da parede solta
    assert cena.doc.projeto.paredes[-1].y1 == pytest.approx(3.0)


def test_paralela_pede_distancia_parede_e_lado(cena):
    comando(cena, "pr")
    clicar(cena, 3.15, 1.0)
    assert "distância" in cena.mensagem.text().lower() and len(cena.doc.projeto.paredes) == 6
    comando(cena, "1")
    clicar(cena, 3.15, 1.0)
    clicar(cena, 4.5, 1.0)
    assert paredes(cena)[-1] == ((4.3, 0), (4.3, 3.15))
    cena.barra_opcoes.medidas.setCurrentIndex(cena.barra_opcoes.medidas.findData("eixo"))
    clicar(cena, 3.15, 1.0)
    clicar(cena, 2.0, 1.0)
    assert paredes(cena)[-1] == ((2.15, 0), (2.15, 3.15))


@pytest.mark.parametrize("texto", ["abc", "0", "-1", "1e9", "900"])
def test_paralela_com_distancia_errada(cena, texto):
    comando(cena, "pr")
    comando(cena, texto)
    assert cena.mensagem.text() and type(cena.vista.ferramenta).__name__ == "Paralela"
    comando(cena, "1")
    clicar(cena, 3.15, 1.0)
    clicar(cena, 4.5, 1.0)
    assert len(cena.doc.projeto.paredes) == 7


def test_dividir_por_clique(cena):
    comando(cena, "dv")
    clicar(cena, 2.2, 0.0)
    assert len(cena.doc.projeto.paredes) == 7 and parede(cena, 0).x2 == pytest.approx(2.2)
    comando(cena, "desfazer")
    assert len(cena.doc.projeto.paredes) == 6


def test_espelhar_a_selecao(cena, qapp):
    comando(cena, "es")
    assert "Selecione" in cena.mensagem.text()
    selecionar(cena, qapp, 3)
    comando(cena, "es")
    qapp.processEvents()
    assert cena.barra_opcoes.isVisible() and cena.barra_opcoes.manter.isChecked()
    comando(cena, "-1;0")
    comando(cena, "@0;1")
    assert len(cena.doc.projeto.paredes) == 7 and paredes(cena)[-1] == ((-2, 3.15), (-2, 0))
    assert cena.vista.selecao == [cena.doc.projeto.paredes[-1].id]
    selecionar(cena, qapp, 3)
    comando(cena, "es")
    cena.barra_opcoes.manter.setChecked(False)
    comando(cena, "0;-1")
    comando(cena, "@1;0")
    assert len(cena.doc.projeto.paredes) == 7 and parede(cena, 3).y1 == pytest.approx(-5.15)


def test_medir_nao_muda_o_projeto(cena):
    revisao = cena.doc.revisao
    comando(cena, "md")
    comando(cena, "0;0")
    comando(cena, "3;4")
    assert "5,00 m" in cena.mensagem.text() and "3,00" in cena.mensagem.text() and "53" in cena.mensagem.text()
    assert cena.doc.revisao == revisao and type(cena.vista.ferramenta).__name__ == "Medir"


# -- cotas temporárias -----------------------------------------------------------

def test_cotas_da_parede_selecionada(cena):
    lista = cotas_temporarias.cotas(cena.doc.projeto, cena.ids[4])
    assert sorted((c.tipo, c.lado, round(c.valor, 3)) for c in lista) == [
        ("comprimento", 0, 3.15), ("vao", -1, 3.0), ("vao", 1, 3.0)]
    for c in lista:
        if c.tipo == "vao":
            assert abs(((c.a[0] - c.b[0]) ** 2 + (c.a[1] - c.b[1]) ** 2) ** 0.5 - 3.0) < 1e-6


def test_vao_digitado_da_7_50_10_50_e_9(cena, qapp):
    selecionar(cena, qapp, 4)
    assert cena.vista.editar_cota(indice(cena, "vao", 1), "2,50")
    assert areas(cena) == [7.5, 9.0, 10.5] and cena.vista.selecao == [cena.ids[4]]
    comando(cena, "desfazer")
    assert areas(cena) == [9.0, 9.0, 9.0]


def test_comprimento_digitado_move_a_ponta_final_ou_a_clicada(cena, qapp):
    cena.doc.executar("solta", lambda p: Obra(p, cena.catalogo).paredes(((1, 1.5), (2, 1.5))))
    ident = cena.doc.projeto.paredes[-1].id
    cena.vista.selecionar([ident])
    qapp.processEvents()
    assert cena.vista.editar_cota(indice(cena, "comprimento"), "1,5")
    assert paredes(cena)[-1] == ((1, 1.5), (2.5, 1.5))
    clicar(cena, 1.0, 1.5)                                       # clica na ponta inicial
    assert cena.vista.editar_cota(indice(cena, "comprimento"), "2")
    assert paredes(cena)[-1] == ((0.5, 1.5), (2.5, 1.5))


@pytest.mark.parametrize("texto", ["", "abc", "0", "-2", "1e9", "99"])
def test_cota_com_valor_errado_avisa_e_nao_muda(cena, qapp, texto):
    selecionar(cena, qapp, 4)
    revisao = cena.doc.revisao
    assert not cena.vista.editar_cota(indice(cena, "vao", 1), texto)
    assert cena.doc.revisao == revisao and cena.mensagem.text()
    assert cena.vista.editar_cota(indice(cena, "vao", 1), "2,50")


def test_clicar_no_numero_abre_o_campo_e_enter_aplica(cena, qapp):
    selecionar(cena, qapp, 4)
    i = indice(cena, "vao", 1)
    centro = cena.vista.retangulo_cota(i).center().toPoint()
    QTest.mouseClick(cena.vista, Qt.LeftButton, Qt.NoModifier, centro)
    campo = cena.vista.campo_cota
    assert campo is not None and campo.isVisible() and campo.text() == "3,00"
    campo.setText("2,50")
    QTest.keyClick(campo, Qt.Key_Return)
    qapp.processEvents()
    assert areas(cena) == [7.5, 9.0, 10.5] and cena.vista.campo_cota is None
    QTest.mouseClick(cena.vista, Qt.LeftButton, Qt.NoModifier,
                     cena.vista.retangulo_cota(i).center().toPoint())
    QTest.keyClick(cena.vista.campo_cota, Qt.Key_Escape)
    qapp.processEvents()
    assert cena.vista.campo_cota is None and cena.vista.selecao == [cena.ids[4]]


def test_cotas_so_com_uma_parede_selecionada(cena, qapp):
    selecionar(cena, qapp, 4, 5)
    assert cena.vista.cotas() == []
    selecionar(cena, qapp, 4)
    assert len(cena.vista.cotas()) == 3
    comando(cena, "md")
    assert cena.vista.cotas() == []


def arrastar(j, de, ate):
    QTest.mousePress(j.vista, Qt.LeftButton, Qt.NoModifier, pixel(j, *de))
    QTest.mouseMove(j.vista, pixel(j, *ate))
    QTest.mouseRelease(j.vista, Qt.LeftButton, Qt.NoModifier, pixel(j, *ate))


def test_arrastar_pelo_meio_desloca_com_um_so_desfazer(cena, qapp):
    selecionar(cena, qapp, 4)
    arrastar(cena, (3.15, 1.0), (2.65, 1.05))
    assert parede(cena, 4).x1 == pytest.approx(2.65) and areas(cena) == [7.5, 9.0, 10.5]
    comando(cena, "desfazer")
    assert parede(cena, 4).x1 == pytest.approx(3.15)


def test_clique_simples_na_parede_selecionada_nao_move(cena, qapp):
    selecionar(cena, qapp, 4)
    revisao = cena.doc.revisao
    clicar(cena, 3.15, 1.0)
    assert cena.doc.revisao == revisao and cena.vista.selecao == [cena.ids[4]]


# -- filtro ------------------------------------------------------------------------

def test_filtrar_a_selecao_por_categoria(cena, qapp):
    cena.doc.executar("itens", lambda p: (
        op.nova_abertura(p, cena.ids[0], "porta", 1.5, 0.9, 2.1, 0.0),
        Obra(p, cena.catalogo).lancar("tomada", 1.0, 0.2), Obra(p, cena.catalogo).lancar("luz_teto", 1.5, 1.5),
        op.novo_eixo(p, (1, 0), (1, 3))))
    pj = cena.doc.projeto
    todos = [i.id for i in pj.paredes + pj.aberturas + pj.elementos + pj.eixos]
    pedidos = []
    cena.perguntar_filtro = lambda contagem: pedidos.append(contagem) or {"Paredes", "Pontos: Iluminação"}
    comando(cena, "fi")
    assert "Selecione" in cena.mensagem.text() and not pedidos
    cena.vista.selecionar(todos)
    comando(cena, "fi")
    assert pedidos[0] == {"Paredes": 6, "Portas e janelas": 1, "Pontos: Tomadas": 1, "Pontos: Iluminação": 1,
                          "Eixos": 1}
    assert set(cena.vista.selecao) == {w.id for w in pj.paredes} | {pj.elementos[1].id}
    cena.perguntar_filtro = lambda contagem: None
    antes = list(cena.vista.selecao)
    comando(cena, "fi")
    assert cena.vista.selecao == antes


def test_dialogo_do_filtro_devolve_o_que_ficou_marcado(janela):                   # noqa: F811
    from eletricabim.interface.ferramentas_parede import DialogoFiltro
    d = DialogoFiltro({"Paredes": 6, "Eixos": 1}, janela)
    assert d.marcados() == {"Paredes", "Eixos"}
    d.caixas["Eixos"].setChecked(False)
    assert d.marcados() == {"Paredes"}
