# SPDX-License-Identifier: GPL-3.0-or-later
"""A cena do isométrico: escala nos eixos, alturas, o que fica atrás das paredes e os modos."""
import math
import time

import pytest
from PySide6.QtPdf import QPdfDocument

from eletricabim.arquivos import pdf
from eletricabim.desenho import folha as fl
from eletricabim.desenho import isometrica, ocultas, pintor_qt, solidos
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.desenho.primitivas import Area, Linha, Texto
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra
from test_carimbo import medir
from test_folha import textos, todos
from test_pdf import escuro, imagem

PAREDES = "#374151"


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def iso(obra, pav=None, **opcoes):
    v = vistas.nova(obra.p, "isometrica", obra.pav if pav is None else pav)
    if opcoes:
        vistas.alterar(obra.p, v.id, opcoes=opcoes)
    return v


def cena(obra, v, escala=50, detalhe="médio"):
    return isometrica.cena(obra.p, obra.cat, v, escala, detalhe)


def do_item(tracos, ident, tipo=None):
    return [t for t in tracos if t.item == ident and (tipo is None or t.tipo == tipo)]


def tracejado(t):
    return bool(t.extra.get("tracejada"))


def comprimento(tracos):
    return sum(math.dist(a, b) for t in tracos if t.tipo == "linha" for a, b in zip(t.pontos, t.pontos[1:]))


def meio(tracos):
    qs = [q for t in tracos if t.tipo != "texto" for q in t.pontos]
    return ((min(x for x, _ in qs) + max(x for x, _ in qs)) / 2,
            (min(y for _, y in qs) + max(y for _, y in qs)) / 2)


def test_a_cena_da_vista_despacha_para_o_isometrico(obra):
    obra.paredes(((0, 0), (3, 0)))
    v = iso(obra)
    assert desenho_vistas.cena_da_vista(obra.p, obra.cat, v, 50) == cena(obra, v)


def test_medidas_nos_eixos_saem_na_escala_no_pdf(qapp, obra, tmp_path):
    """Aceitação 1: parede de 3 m mede 60 mm ao longo do eixo e o pé-direito de 2,80 mede 56 mm em 1:50."""
    obra.paredes(((0, 0), (3, 0)))
    v = iso(obra, paredes="inteiras")
    prancha = pr.nova_prancha(obra.p)
    pr.alterar(obra.p, prancha.id, com_carimbo=False, moldura=False)
    j = pr.nova_janela(obra.p, prancha.id, v.id, (20, 20, 200, 200))
    pr.alterar_janela(obra.p, j.id, escala=50, automatica=False, mostrar_titulo=False)
    folha = fl.compor(obra.p, obra.cat, prancha.id, pintor_qt.medir)
    segmentos = [(a, b) for i in todos(folha.itens) if isinstance(i, Linha) and i.cor == PAREDES
                 for a, b in zip(i.pontos, i.pontos[1:])]
    verticais = [math.dist(a, b) for a, b in segmentos if abs(a[0] - b[0]) < 0.01]
    assert max(verticais) == pytest.approx(56.0, abs=0.1)
    inclinados = [math.dist(a, b) for a, b in segmentos if abs(a[0] - b[0]) > 0.01]
    assert max(inclinados) == pytest.approx(60.0, abs=0.15)
    pdf.exportar([folha], obra.p.recursos, tmp_path / "a.pdf")
    d = QPdfDocument(None)
    d.load(str(tmp_path / "a.pdf"))
    img = imagem(d, 0, 420, 297)
    (a, b) = max(((a, b) for a, b in segmentos if abs(a[0] - b[0]) < 0.01), key=lambda s: math.dist(*s))
    assert all(escuro(img, a[0], a[1] + (b[1] - a[1]) * f) for f in (0.02, 0.5, 0.98))


def test_titulo_diz_nos_eixos(obra):
    obra.sala()
    v = iso(obra)
    prancha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, prancha.id, v.id, (20, 20, 300, 200))
    n = fl.escala_da_janela(obra.p, obra.cat, j)
    folha = fl.compor(obra.p, obra.cat, prancha.id, medir)
    assert f"1  ISOMÉTRICO – TÉRREO    esc. 1:{n} nos eixos" in textos(folha.itens)
    assert mc.valores(obra.p, prancha.id, [n])["conteudo"] == "ISOMÉTRICO – TÉRREO"


def test_pontos_saem_na_altura_de_instalacao(obra):
    obra.sala(0, 0, 6, 4)
    baixa = obra.lancar("tomada", 2.0, 0.1)
    alta = obra.lancar("tomada", 2.0, 0.1, altura=1.1)
    v = iso(obra, giro=90.0, hastes=False)                       # a face interna da parede sul olha para o norte
    t = cena(obra, v)
    a, b = meio(do_item(t, baixa.id)), meio(do_item(t, alta.id))
    assert b[1] - a[1] == pytest.approx(0.8, abs=0.01) and b[0] == pytest.approx(a[0], abs=0.01)
    obra.p.elemento(baixa.id).params["altura"] = 1.1
    t = cena(obra, v)
    assert meio(do_item(t, baixa.id))[1] == pytest.approx(b[1], abs=0.01)


def face_de_dentro_e_de_fora(obra):
    """Parede ao longo de x; um ponto na face sul (olha para quem está ao sul) e outro na face norte."""
    obra.paredes(((0, 0), (4, 0)))
    na_frente = obra.lancar("tomada", 1.0, -0.2, altura=1.0)
    atras = obra.lancar("tomada", 3.0, 0.2, altura=1.0)
    return na_frente, atras


@pytest.mark.parametrize("paredes", ["inteiras", "cortadas", "transparentes"])
@pytest.mark.parametrize("modo", ["tracejada", "escondida", "igual"])
def test_modos_de_parede_e_da_instalacao_escondida(obra, paredes, modo):
    na_frente, atras = face_de_dentro_e_de_fora(obra)
    v = iso(obra, giro=270.0, paredes=paredes, corte=1.5, ocultas=modo, hastes=False)
    t = cena(obra, v)
    frente, tras = do_item(t, na_frente.id), do_item(t, atras.id)
    assert frente and not any(map(tracejado, frente))
    if paredes == "transparentes":
        assert tras and not any(map(tracejado, tras)) and isometrica.escondidos(obra.p, obra.cat, v) == 0
        assert all(x.extra.get("clara") for x in t if x.camada == "Paredes" and x.tipo == "linha")
    elif modo == "tracejada":
        linhas = [x for x in tras if x.tipo != "texto"]
        assert linhas and all(map(tracejado, linhas)) and all(x.extra["largura"] < 0.2 for x in linhas)
        assert all(x.preencher is None for x in linhas)
    elif modo == "igual":
        assert tras and not any(map(tracejado, tras))
    else:
        assert tras == []
    if paredes != "transparentes":
        assert isometrica.escondidos(obra.p, obra.cat, v) == 1


def test_parede_cortada_baixa_deixa_ver_o_ponto_de_tras(obra):
    na_frente, atras = face_de_dentro_e_de_fora(obra)
    v = iso(obra, giro=270.0, corte=0.3, ocultas="escondida", hastes=False)
    assert do_item(cena(obra, v), atras.id) and isometrica.escondidos(obra.p, obra.cat, v) == 0


def test_corte_preenche_o_topo(obra):
    obra.sala()
    t = cena(obra, iso(obra))
    assert [x for x in t if x.preencher == "tampa"]
    t = cena(obra, iso(obra, paredes="inteiras"))
    assert not [x for x in t if x.preencher == "tampa"]


def casa_com_circuitos(obra):
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    chave = obra.lancar("interruptor", 5.8, 2.0)
    tomada = obra.lancar("tomada", 3.0, 0.1, "C2")
    obra.comando(luz, chave)
    ed.lancar_automatico(obra.p, obra.cat)
    return luz, chave, tomada


@pytest.mark.parametrize("giro", [225.0, 315.0, 45.0, 135.0])
def test_todo_eletroduto_aparece_por_inteiro(obra, giro):
    casa_com_circuitos(obra)
    v = iso(obra, giro=giro)
    t = cena(obra, v, detalhe="baixo")
    cam = ocultas.Camera(giro)
    assert obra.p.eletrodutos
    for d in obra.p.eletrodutos:
        pts = ed.pontos(obra.p, d)
        inteiro = sum(math.dist(cam.projetar(a)[:2], cam.projetar(b)[:2]) for a, b in zip(pts, pts[1:]))
        desenhado = comprimento(do_item(t, d.id, "linha"))
        assert desenhado == pytest.approx(inteiro, abs=0.15), (d.id, desenhado, inteiro)
    vistos = comprimento([x for d in obra.p.eletrodutos for x in do_item(t, d.id) if not tracejado(x)])
    assert vistos > 0
    sem = cena(obra, iso(obra, giro=giro, ocultas="escondida"), detalhe="baixo")
    assert comprimento([x for d in obra.p.eletrodutos for x in do_item(sem, d.id)]) == pytest.approx(vistos, abs=0.05)


def test_rotulos_de_circuito_altura_e_notacao(obra):
    luz, chave, tomada = casa_com_circuitos(obra)
    v = iso(obra)
    assert any(x.texto.startswith("-2-") for x in do_item(cena(obra, v), tomada.id, "texto"))
    assert any("h=0,30" in x.texto for x in do_item(cena(obra, v, detalhe="alto"), tomada.id, "texto"))
    notas = [x for x in cena(obra, v) if x.extra.get("fiacao")]
    assert notas and not [x for x in cena(obra, v, detalhe="baixo") if x.extra.get("fiacao")]


def test_simbolo_virado_para_quem_olha_com_o_mesmo_tamanho(obra):
    obra.sala()
    a = obra.lancar("tomada", 2.0, 0.1)
    b = obra.lancar("tomada", 7.9, 2.0)                       # noutra parede, com outro ângulo
    for escala in (20, 100):
        t = cena(obra, iso(obra, hastes=False), escala)
        medidas = []
        for e in (a, b):
            qs = [q for x in do_item(t, e.id) if x.tipo != "texto" for q in x.pontos]
            medidas.append((max(x for x, _ in qs) - min(x for x, _ in qs), max(y for _, y in qs) - min(y for _, y in qs)))
        assert medidas[0] == pytest.approx(medidas[1], abs=1e-6)
        assert 2.0 <= max(medidas[0]) * 1000 / escala <= 6.0


def test_haste_ate_o_piso_so_para_ponto_solto(obra):
    obra.sala()
    luz = obra.lancar("luz_teto", 4.0, 2.0)
    tomada = obra.lancar("tomada", 2.0, 0.1)

    def hastes(ligadas):
        t = cena(obra, iso(obra, hastes=ligadas))
        return [x for x in t if x.extra.get("haste")]
    achadas = hastes(True)
    assert achadas and {x.item for x in achadas} == {luz.id} and tomada.id not in {x.item for x in achadas}
    assert comprimento(achadas) == pytest.approx(2.8, abs=0.02)
    assert hastes(False) == []


def test_ponto_de_parede_acima_do_corte_ganha_haste_a_partir_do_corte(obra):
    """Visto na captura: a tomada a 2,20 m ficava solta no ar sobre a parede cortada a 1,20 m."""
    obra.sala()
    alta = obra.lancar("tomada", 2.0, 0.1, altura=2.2)
    obra.lancar("tomada", 4.0, 0.1, altura=1.1)

    def hastes(**opcoes):
        return [x for x in cena(obra, iso(obra, **opcoes)) if x.extra.get("haste")]
    achadas = hastes()
    assert {x.item for x in achadas} == {alta.id} and comprimento(achadas) == pytest.approx(1.0, abs=0.02)
    assert hastes(paredes="inteiras") == [] and hastes(paredes="transparentes") == [] and hastes(hastes=False) == []
    assert comprimento(hastes(corte=2.0)) == pytest.approx(0.2, abs=0.02) and hastes(corte=2.5) == []


def test_quadro_e_uma_caixa_com_as_medidas_do_projeto(obra):
    obra.sala()
    q = obra.quadro(0.2, 2.0)
    t = cena(obra, iso(obra, paredes="transparentes", hastes=False), detalhe="baixo")
    cam = ocultas.Camera(225.0)
    arestas = [math.dist(a, b) for x in do_item(t, q.id, "linha") for a, b in zip(x.pontos, x.pontos[1:])]
    assert len(arestas) == 9
    assert sorted(set(round(c, 2) for c in arestas)) == [0.12, 0.4, 0.5]


def test_disciplina_e_camadas(obra):
    obra.sala()
    tomada = obra.lancar("tomada", 2.0, 0.1)
    dados = obra.lancar("tomada_rj45", 4.0, 0.1)
    v = iso(obra)
    vistas.alterar(obra.p, v.id, disciplina="dados")
    t = cena(obra, v)
    assert do_item(t, dados.id) and not do_item(t, tomada.id)
    for c in obra.p.camadas:
        c.visivel = False                                      # a tela não manda na vista
    assert do_item(cena(obra, v), dados.id)
    vistas.alterar(obra.p, v.id, camadas={"Paredes": False})
    sem = cena(obra, v)
    assert not [x for x in sem if x.camada == "Paredes"] and do_item(sem, dados.id)
    assert not [x for x in do_item(sem, dados.id) if tracejado(x)]          # sem parede, nada se esconde


def test_nomes_dos_ambientes_so_se_pedidos(obra):
    obra.sala(0, 0, 6, 4)
    op.novo_ambiente(obra.p, obra.pav, 3.0, 2.0, "Sala", "seco")
    assert not any("Sala" in x.texto for x in cena(obra, iso(obra)) if x.tipo == "texto")
    assert any("Sala" in x.texto for x in cena(obra, iso(obra, nomes=True)) if x.tipo == "texto")
    assert [x for x in cena(obra, iso(obra, paredes="transparentes")) if x.extra.get("piso")]


def test_um_pavimento_ou_todos_empilhados(obra):
    obra.sala(0, 0, 4, 3)
    alto = op.novo_pavimento(obra.p, "Superior", 3.0)
    op.nova_parede(obra.p, alto.id, (0, 0), (4, 0))
    um = cena(obra, iso(obra, paredes="inteiras"))
    todos_ = cena(obra, iso(obra, "", paredes="inteiras"))
    so_alto = cena(obra, iso(obra, alto.id, paredes="inteiras"))

    def topo(t):
        return max(y for x in t if x.tipo == "linha" for _, y in x.pontos)

    def base(t):
        return min(y for x in t if x.tipo == "linha" for _, y in x.pontos)
    # no canto sudoeste a altura no desenho é 0,5·x + 0,5·y + z; o canto mais alto do andar de cima é (4; 0,075; 5,8)
    assert topo(todos_) == pytest.approx(2.0 + 0.0375 + 5.8, abs=0.01) and topo(todos_) > topo(um) + 1.0
    assert base(todos_) == pytest.approx(base(um), abs=0.01)
    assert topo(so_alto) == pytest.approx(topo(todos_), abs=0.01) and base(so_alto) > base(um) + 2.9


def test_sem_paredes_so_com_pontos_e_vista_vazia(obra):
    v = iso(obra)
    assert cena(obra, v) == []
    luz = obra.lancar("luz_teto", 1.0, 1.0)
    assert do_item(cena(obra, v), luz.id)
    obra.p.paineis = None
    assert isometrica.escondidos(obra.p, obra.cat, v) == 0


@pytest.mark.parametrize("giro", [0.0, 90.0, 180.0, 270.0])
def test_angulo_alinhado_com_as_paredes(obra, giro):
    casa_com_circuitos(obra)
    assert cena(obra, iso(obra, giro=giro))


def test_painel_solar_aparece_no_nivel_dele(obra):
    painel = obra.lancar("painel_fv", 2.0, 2.0, linhas=2, colunas=3)
    v = iso(obra)
    vistas.alterar(obra.p, v.id, disciplina="solar")
    assert len([x for x in do_item(cena(obra, v), painel.id) if x.tipo != "texto"]) >= 12


def test_norte_deitado_no_piso(obra):
    obra.sala()
    v = iso(obra)
    prancha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, prancha.id, v.id, (20, 20, 300, 200))
    pr.alterar_janela(obra.p, j.id, norte=True)

    def n():
        folha = fl.compor(obra.p, obra.cat, prancha.id, medir)
        t = next(i for i in folha.itens if isinstance(i, Texto) and i.texto == "N")
        circulo = next(i for i in folha.itens if isinstance(i, Linha) and i.fechada and len(i.pontos) == 24)
        xs, ys = [q[0] for q in circulo.pontos], [q[1] for q in circulo.pontos]
        assert (max(ys) - min(ys)) < 0.7 * (max(xs) - min(xs))          # elipse: está deitado
        return t.x + t.w / 2 - (min(xs) + max(xs)) / 2, t.y + t.h / 2 - (min(ys) + max(ys)) / 2
    dx, dy = n()                                                  # do sudoeste, o norte sobe para a esquerda
    assert dx < 0 and dy < 0
    mc.definir_norte(obra.p, 90.0)
    dx, dy = n()
    assert dx > 0 and dy < 0


def test_aviso_de_pontos_escondidos_so_na_tela(obra):
    _, atras = face_de_dentro_e_de_fora(obra)
    v = iso(obra, giro=270.0, ocultas="escondida", paredes="inteiras")
    prancha = pr.nova_prancha(obra.p)
    pr.nova_janela(obra.p, prancha.id, v.id, (20, 20, 300, 200))
    folha = fl.compor(obra.p, obra.cat, prancha.id, medir)
    (aviso,) = [a for a in folha.avisos if a.codigo == "pontos-escondidos"]
    assert "1 ponto" in aviso.texto
    vistas.alterar(obra.p, v.id, opcoes={"ocultas": "tracejada"})
    assert not [a for a in fl.compor(obra.p, obra.cat, prancha.id, medir).avisos if a.codigo == "pontos-escondidos"]


def test_a_geometria_e_calculada_uma_vez_por_janela(obra, monkeypatch):
    casa_com_circuitos(obra)
    v = iso(obra)
    prancha = pr.nova_prancha(obra.p)
    pr.nova_janela(obra.p, prancha.id, v.id, (20, 20, 300, 200))
    chamadas = []
    original = solidos.paredes
    monkeypatch.setattr(solidos, "paredes", lambda *a, **k: chamadas.append(1) or original(*a, **k))
    fl.compor(obra.p, obra.cat, prancha.id, medir)
    assert len(chamadas) == 1


def test_tres_ambientes_em_menos_de_dois_segundos(obra):
    obra.sala(0, 0, 9, 3)
    obra.paredes(((3, 0), (3, 3)), ((6, 0), (6, 3)))
    obra.quadro(0.2, 1.5)
    for k in range(3):
        luz = obra.lancar("luz_teto", 1.5 + 3 * k, 1.5, "C1")
        chave = obra.lancar("interruptor", 2.5 + 3 * k, 0.1)
        obra.comando(luz, chave)
        for x, y in ((0.8, 2.9), (2.2, 2.9), (1.5, 0.1)):
            obra.lancar("tomada", x + 3 * k, y, "C2")
    ed.lancar_automatico(obra.p, obra.cat)
    v = iso(obra)
    inicio = time.perf_counter()
    fl.folha_da_vista(obra.p, obra.cat, v.id, medir)
    assert time.perf_counter() - inicio < 2.0
