# SPDX-License-Identifier: GPL-3.0-or-later
"""Portas e janelas já lançadas: espelhar ↔ e ↕ como se vê na planta, copiar, girar e as setas."""
import math

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton, QToolButton

from eletricabim.modelo import esquadrias
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from obra import Obra
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)
from test_interface_pranchas import passos, pronto

# paredes nos quatro sentidos: a imagem na tela é o que manda, não o sentido do desenho
SENTIDOS = {"leste": ((0, 0), (6, 0)), "oeste": ((6, 0), (0, 0)), "norte": ((0, 0), (0, 6)), "sul": ((0, 6), (0, 0))}
MODELOS = [(m.tipo, m.id) for m in esquadrias.MODELOS]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def lancar(obra, sentido, tipo, modelo, centro=2.0):
    w = op.nova_parede(obra.p, obra.pav, *SENTIDOS[sentido])
    m = esquadrias.modelo(tipo, modelo)
    ab = op.nova_abertura(obra.p, w.id, tipo, centro, m.largura, m.altura, m.peitoril, modelo=modelo)
    return w, ab


def nuvem(w, ab):
    """Os pontos do desenho, sem ordem: duas imagens iguais dão a mesma nuvem."""
    return sorted({(round(x, 4) + 0.0, round(y, 4) + 0.0) for linha, _ in esquadrias.desenho(w, ab) for x, y in linha})


def refletida(w, ab, eixo):
    """A nuvem espelhada em torno do meio do vão: «horizontal» troca esquerda e direita."""
    ux, uy = (w.x2 - w.x1), (w.y2 - w.y1)
    c = math.hypot(ux, uy)
    cx, cy = w.x1 + ux / c * ab.centro, w.y1 + uy / c * ab.centro
    return sorted((round(2 * cx - x, 4) + 0.0, y) if eixo == "horizontal" else (x, round(2 * cy - y, 4) + 0.0)
                  for x, y in nuvem(w, ab))


@pytest.mark.parametrize("eixo", ["horizontal", "vertical"])
@pytest.mark.parametrize("sentido", SENTIDOS)
@pytest.mark.parametrize("tipo, modelo", MODELOS)
def test_espelhar_e_o_que_se_ve_na_planta(obra, sentido, tipo, modelo, eixo):
    w, ab = lancar(obra, sentido, tipo, modelo)
    esperado, antes = refletida(w, ab, eixo), (ab.parede, ab.centro, ab.lado, ab.dobradica)
    m = esquadrias.modelo_de(ab)
    usa = {"dobradica": m.usa_dobradica, "lado": m.usa_lado}[esquadrias.o_que_inverte(w, eixo)]
    if not usa:
        with pytest.raises(op.ErroOperacao, match="igual dos dois lados"):
            paredes.espelhar_no_lugar(obra.p, obra.cat, [ab.id], eixo)
        assert (ab.parede, ab.centro, ab.lado, ab.dobradica) == antes
        return
    paredes.espelhar_no_lugar(obra.p, obra.cat, [ab.id], eixo)
    assert (ab.parede, ab.centro) == antes[:2] and nuvem(w, ab) == esperado
    paredes.espelhar_no_lugar(obra.p, obra.cat, [ab.id], eixo)
    assert (ab.parede, ab.centro, ab.lado, ab.dobradica) == antes


@pytest.mark.parametrize("fim, horizontal", [((4, 2), "dobradica"), ((2, 4), "lado"), ((3, 3), "dobradica")])
def test_parede_inclinada_vale_pelo_sentido_mais_proximo(obra, fim, horizontal):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), fim)
    outro = {"dobradica": "lado", "lado": "dobradica"}[horizontal]
    assert esquadrias.o_que_inverte(w, "horizontal") == horizontal
    assert esquadrias.o_que_inverte(w, "vertical") == outro


def test_uma_recusa_entre_varias_nao_muda_nenhuma(obra):
    _, a = lancar(obra, "leste", "porta", "1_folha")
    w2 = op.nova_parede(obra.p, obra.pav, (0, 3), (6, 3))
    vao = op.nova_abertura(obra.p, w2.id, "porta", 3.0, 1.0, 2.1, 0.0, modelo="vao")
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao):
        paredes.espelhar_no_lugar(obra.p, obra.cat, [a.id, vao.id], "horizontal")
    assert obra.p.para_dict() == antes


def test_parede_e_porta_selecionadas_vao_juntas_sem_inverter_duas_vezes(obra):
    s, l, n, o = obra.sala(0, 0, 6, 4)
    porta = op.nova_abertura(obra.p, s.id, "porta", 1.0, 0.9, 2.1, 0.0)
    tomada = obra.lancar("tomada", 5.0, 3.85)
    ids = [s.id, l.id, n.id, o.id, porta.id, tomada.id]
    paredes.espelhar_no_lugar(obra.p, obra.cat, ids, "horizontal")
    # espelhada no centro da seleção (x = 3): a porta que ia de 0,55 a 1,45 passa para 4,55 a 5,45
    pontos = [x for linha, _ in esquadrias.desenho(obra.p.parede(s.id), obra.p.abertura(porta.id)) for x, _ in linha]
    assert min(pontos) == pytest.approx(4.55, abs=0.01) and max(pontos) == pytest.approx(5.45, abs=0.01)
    assert obra.p.elemento(tomada.id).x == pytest.approx(1.0, abs=0.01) and len(obra.p.paredes) == 4


def test_porta_de_parede_fora_da_selecao_com_outros_itens_e_recusada(obra):
    _, porta = lancar(obra, "leste", "porta", "1_folha")
    ponto = obra.lancar("tomada", 5.0, 2.0)
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=porta.id):
        paredes.espelhar_no_lugar(obra.p, obra.cat, [porta.id, ponto.id], "vertical")
    assert obra.p.para_dict() == antes


def test_copiar_porta_para_outra_parede(obra):    # A28 revista
    _, porta = lancar(obra, "leste", "porta", "correr", centro=2.0)
    porta.lado, porta.dobradica = -1, "fim"
    w2 = op.nova_parede(obra.p, obra.pav, (0, 3), (6, 3))
    (nova,) = op.copiar(obra.p, obra.cat, [porta.id], 1.5, 3.1)
    c = obra.p.abertura(nova)
    # frente a frente: reflexo, com a dobradiça do mesmo lado e a folha para o outro
    assert (c.parede, c.tipo, c.modelo, c.lado, c.dobradica, c.largura) == (w2.id, "porta", "correr", 1, "fim", 2.0)
    assert c.centro == pytest.approx(3.5) and obra.p.abertura(porta.id).centro == 2.0


@pytest.mark.parametrize("dx, dy, parte", [(0.5, 0.0, "cabe"), (0.0, 2.0, "parede")])
def test_copia_sem_lugar_e_recusada(obra, dx, dy, parte):
    _, porta = lancar(obra, "leste", "porta", "1_folha")
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match=parte):
        op.copiar(obra.p, obra.cat, [porta.id], dx, dy)
    assert obra.p.para_dict() == antes


def test_girar_so_uma_porta_explica(obra):
    _, porta = lancar(obra, "leste", "porta", "1_folha")
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao, match="Espelhar"):
        op.girar(obra.p, obra.cat, [porta.id], (0, 0), 90.0)
    assert obra.p.para_dict() == antes


# -- na tela ----------------------------------------------------------------------------

def porta_na_tela(janela, qapp):                                                  # noqa: F811
    sala(janela)                                                                  # 8 × 6; a primeira parede é a do sul
    w = janela.doc.projeto.paredes[0]
    ident = []
    janela.doc.executar("porta", lambda p: ident.append(op.nova_abertura(p, w.id, "porta", 3.0, 0.9, 2.1, 0.0).id))
    janela.vista.selecionar(ident)
    pronto(qapp)
    return ident[0]


def test_botoes_na_faixa_e_no_painel(janela, qapp):                               # noqa: F811
    ident = porta_na_tela(janela, qapp)
    pagina = janela.faixa.widget(janela.faixa.abas().index("Editar"))
    nomes = {b.defaultAction().text() for b in pagina.findChildren(QToolButton) if b.defaultAction()}
    assert {"Espelhar ↔", "Espelhar ↕", "Espelhar"} <= nomes
    campos = janela.propriedades.campos
    for chave, campo, antes, depois in (("espelharh", "dobradica", "inicio", "fim"), ("espelharv", "lado", 1, -1)):
        assert getattr(janela.doc.projeto.abertura(ident), campo) == antes
        n = passos(janela)
        botao = janela.propriedades.campos[chave]
        assert isinstance(botao, QPushButton) and botao.text() in ("Espelhar ↔", "Espelhar ↕")
        botao.click()
        pronto(qapp)
        assert getattr(janela.doc.projeto.abertura(ident), campo) == depois and passos(janela) == n + 1
        assert janela.vista.selecao == [ident]
    assert campos is not None


def test_comando_espelhar_e_mensagem_de_recusa(janela, qapp):                     # noqa: F811
    ident = porta_na_tela(janela, qapp)
    comando(janela, "espelharh")
    assert janela.doc.projeto.abertura(ident).dobradica == "fim"
    janela.doc.executar("vão", lambda p: op.trocar_modelo(p, ident, "vao"))
    janela.vista.selecionar([ident])
    janela.mensagem.setText("")
    comando(janela, "espelharv")
    assert "igual dos dois lados" in janela.mensagem.text()
    janela.vista.selecionar([])
    comando(janela, "espelharh")
    assert "Selecione" in janela.mensagem.text()


@pytest.mark.parametrize("zoom", [90.0, 40.0, 20.0, 12.0])
def test_setas_sempre_a_vista_e_sem_se_sobrepor(janela, qapp, zoom):              # noqa: F811
    ident = porta_na_tela(janela, qapp)
    janela.vista.centralizar((4.0, 0.0), zoom)
    pronto(qapp)
    setas = dict(janela.vista.setas())
    assert set(setas) == {"lado", "dobradica"} and not setas["lado"].intersects(setas["dobradica"])
    QTest.mouseClick(janela.vista, Qt.LeftButton, Qt.NoModifier, setas["dobradica"].center().toPoint())
    assert janela.doc.projeto.abertura(ident).dobradica == "fim"


def test_copiar_porta_pela_tela(janela, qapp):                                    # noqa: F811
    ident = porta_na_tela(janela, qapp)
    comando(janela, "copiar")
    janela.vista.ferramenta.ponto((3.0, 0.0))
    janela.vista.ferramenta.ponto((5.5, 0.0))
    abertas = janela.doc.projeto.aberturas
    assert [a.centro for a in abertas] == pytest.approx([3.0, 5.5]) and janela.vista.selecao == [abertas[1].id]
    assert abertas[0].id == ident


# -- a cópia é o reflexo da original, como num espelho (decisão de 28/11/2026) -----------

def relativa(w, ab):
    """O desenho em torno do meio do vão: o que se compara entre a original e a cópia."""
    ux, uy = w.x2 - w.x1, w.y2 - w.y1
    c = math.hypot(ux, uy)
    cx, cy = w.x1 + ux / c * ab.centro, w.y1 + uy / c * ab.centro
    return [(x - cx, y - cy) for x, y in nuvem(w, ab)], (cx, cy)


def refletido(pontos, eixo_graus):
    c, s = math.cos(math.radians(2 * eixo_graus)), math.sin(math.radians(2 * eixo_graus))
    return sorted({(round(x * c + y * s, 3) + 0.0, round(x * s - y * c, 3) + 0.0) for x, y in pontos})


def arredondada(pontos):
    return sorted({(round(x, 3) + 0.0, round(y, 3) + 0.0) for x, y in pontos})


def mesmas(a, b):
    """Duas nuvens de pontos iguais, com 2 mm de folga."""
    for de, em in ((a, b), (b, a)):
        for q in de:
            assert min(math.dist(q, r) for r in em) < 0.002, q


def copiar_e_conferir(obra, w, porta, w2, onde, eixo_graus):
    antes, (cx, cy) = relativa(w, porta)
    (nova,) = op.copiar(obra.p, obra.cat, [porta.id], onde[0] - cx, onde[1] - cy)
    c = obra.p.abertura(nova)
    assert c.parede == w2.id and (c.modelo, c.largura, c.altura) == (porta.modelo, porta.largura, porta.altura)
    mesmas(relativa(w2, c)[0], refletido(antes, eixo_graus))


@pytest.mark.parametrize("dobradica", ["inicio", "fim"])
@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("modelo", ["1_folha", "correr", "2_folhas"])
@pytest.mark.parametrize("deitada", [True, False])
def test_copia_para_a_parede_oposta_e_o_reflexo(obra, deitada, invertida, modelo, dobradica):
    def q(x, y):
        return (x, y) if deitada else (y, x)
    w = op.nova_parede(obra.p, obra.pav, q(0, 0), q(6, 0))
    m = esquadrias.modelo("porta", modelo)
    porta = op.nova_abertura(obra.p, w.id, "porta", 2.0, m.largura, 2.1, 0.0, 1, dobradica, modelo)
    pontas = (q(6, 3), q(0, 3)) if invertida else (q(0, 3), q(6, 3))
    w2 = op.nova_parede(obra.p, obra.pav, *pontas)
    copiar_e_conferir(obra, w, porta, w2, q(2.4, 3.0), 0.0 if deitada else 90.0)


@pytest.mark.parametrize("dobradica", ["inicio", "fim"])
def test_copia_na_mesma_parede_troca_a_dobradica_de_lado(obra, dobradica):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (8, 0))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0, 1, dobradica, "1_folha")
    copiar_e_conferir(obra, w, porta, w, (5.0, 0.0), 90.0)
    assert obra.p.aberturas[-1].lado == 1


@pytest.mark.parametrize("invertida", [False, True])
@pytest.mark.parametrize("lado", [1, -1])
def test_copia_para_a_parede_do_canto_espelha_na_bissetriz(obra, lado, invertida):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (5, 0))
    porta = op.nova_abertura(obra.p, w.id, "porta", 1.5, 0.9, 2.1, 0.0, lado, "inicio", "1_folha")
    pontas = ((0, 5), (0, 0)) if invertida else ((0, 0), (0, 5))
    w2 = op.nova_parede(obra.p, obra.pav, *pontas)
    copiar_e_conferir(obra, w, porta, w2, (0.0, 1.5), 45.0)        # o canto está em (0, 0)

