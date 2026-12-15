# SPDX-License-Identifier: GPL-3.0-or-later
"""A prancha inteira em milímetros: janela de planta em escala, título, norte, escala gráfica e avisos."""
import math

import pytest

from eletricabim.desenho import folha as fl
from eletricabim.desenho import planta
from eletricabim.desenho.primitivas import Area, Figura, Grupo, Linha, Texto
from eletricabim.modelo import carimbo as mc
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra, vista_de
from test_carimbo import medir, png


def todos(itens):
    for i in itens:
        yield i
        if isinstance(i, Grupo):
            yield from todos(i.itens)


def textos(itens):
    return [i.texto for i in todos(itens) if isinstance(i, Texto)]


def pontos(item):
    if isinstance(item, Linha):
        return item.pontos
    if isinstance(item, Area):
        return [q for anel in item.aneis for q in anel]
    return []


def caixa(itens):
    qs = [q for i in todos(itens) for q in pontos(i)]
    return (min(x for x, _ in qs), min(y for _, y in qs), max(x for x, _ in qs), max(y for _, y in qs))


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def montar(obra, disciplina="eletrica", retangulo=(20, 20, 200, 150), **campos):
    prancha = pr.nova_prancha(obra.p)
    j = pr.janela_de_planta(obra.p, prancha.id, obra.pav, disciplina, retangulo)
    if campos:
        pr.alterar_janela(obra.p, j.id, **campos)
    return prancha, j


def compor(obra, prancha):
    return fl.compor(obra.p, obra.cat, prancha.id, medir)


def plantas(folha):
    return [i for i in folha.itens if isinstance(i, Grupo)]


def codigos(folha):
    return [a.codigo for a in folha.avisos]


def test_parede_de_3_m_em_1_50_mede_60_mm(obra):
    obra.paredes(((0, 0), (3, 0)))
    prancha, j = montar(obra, "arquitetura", escala=50, automatica=False)
    folha = compor(obra, prancha)
    assert (folha.largura, folha.altura) == (420, 297)
    (grupo,) = plantas(folha)
    assert grupo.recorte == (20, 20, 200, 150)
    x0, y0, x1, y1 = caixa(grupo.itens)
    assert x1 - x0 == pytest.approx(60.0, abs=0.05) and y1 - y0 == pytest.approx(3.0, abs=0.05)
    assert (x0 + x1) / 2 == pytest.approx(120, abs=0.05) and (y0 + y1) / 2 == pytest.approx(95, abs=0.05)


def test_ida_e_volta_entre_papel_e_modelo(obra):
    _, j = montar(obra)
    q = fl.para_papel(j, 50, (2.0, 1.0), (3.0, 2.0))
    assert q == pytest.approx((140.0, 75.0))                      # y do modelo para cima, do papel para baixo
    assert fl.para_modelo(j, 50, (2.0, 1.0), q) == pytest.approx((3.0, 2.0))


@pytest.mark.parametrize("escala", [20, 200])
def test_simbolo_tem_o_mesmo_tamanho_no_papel_em_qualquer_escala(obra, escala):
    obra.lancar("luz_teto", 0.0, 0.0)
    prancha, _ = montar(obra, escala=escala, automatica=False)
    (grupo,) = plantas(compor(obra, prancha))
    circulo = max((i for i in grupo.itens if isinstance(i, (Area, Linha))), key=lambda i: caixa([i])[2] - caixa([i])[0])
    x0, y0, x1, y1 = caixa([circulo])
    assert 2.0 <= x1 - x0 <= planta.SIMBOLO_MM * 1.05


def test_escala_automatica_e_o_menor_denominador_que_cabe(obra):
    obra.sala(0, 0, 8, 4)
    _, j = montar(obra, "arquitetura", (20, 20, 200, 150))
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 50          # 8,15 m: 1:25 pediria 326 mm; 1:50 pede 163
    j.w = 100
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 100
    j.w, j.h = 340, 220
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 25
    j.w, j.automatica, j.escala = 100, False, 20
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 20


def test_o_que_nao_cabe_gera_aviso(obra):
    obra.sala(0, 0, 8, 4)
    prancha, j = montar(obra, "arquitetura", escala=20, automatica=False)
    folha = compor(obra, prancha)
    assert [(a.codigo, a.janela) for a in folha.avisos if a.codigo == "nao-cabe"] == [("nao-cabe", j.id)]
    pr.alterar_janela(obra.p, j.id, automatica=True)
    assert "nao-cabe" not in codigos(compor(obra, prancha))
    pr.alterar_janela(obra.p, j.id, cx=20.0, cy=0.0)               # enquadrado para fora do desenho
    assert "nao-cabe" in codigos(compor(obra, prancha))
    pr.alterar_janela(obra.p, j.id, cx=None, cy=None, w=20.0, h=20.0)
    obra.paredes(((0, 100), (3, 100)), ((300, 100), (303, 100)))   # nem 1:1000 mostra tudo em 20 mm
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 1000 and "nao-cabe" in codigos(compor(obra, prancha))


def test_cada_janela_mostra_as_suas_camadas_sem_depender_da_tela(obra):
    obra.sala(0, 0, 6, 4)
    obra.lancar("tomada", 3.0, 0.1)
    obra.lancar("tomada_rj45", 3.0, 3.9)
    for c in obra.p.camadas:
        c.visivel = False
    prancha, j = montar(obra, "eletrica", (20, 20, 180, 150))
    pr.janela_de_planta(obra.p, prancha.id, obra.pav, "dados", (210, 20, 180, 150))
    ele, dados = plantas(compor(obra, prancha))
    cor = {c.nome: c.cor for c in obra.p.camadas}

    def cores(g):
        return {i.cor if isinstance(i, (Linha, Texto)) else i.contorno for i in todos(g.itens) if not isinstance(i, Grupo)}
    assert cor["Elétrica"] in cores(ele) and cor["Dados"] not in cores(ele)
    assert cor["Dados"] in cores(dados) and cor["Elétrica"] not in cores(dados)
    assert not [i for i in todos(ele.itens) if isinstance(i, Area) and i.contorno is None]   # ambientes sem fundo


def test_planta_cena_aceita_um_conjunto_de_camadas(obra):
    obra.sala(0, 0, 6, 4)
    obra.lancar("tomada", 3.0, 0.1)
    for c in obra.p.camadas:
        c.visivel = False
    assert planta.cena(obra.p, obra.cat, obra.pav) == []
    camadas = {t.camada for t in planta.cena(obra.p, obra.cat, obra.pav, camadas={"Elétrica"})}
    assert camadas == {"Elétrica"}


def test_contorno_so_na_tela_salvo_se_pedido(obra):
    obra.sala()
    prancha, j = montar(obra)
    folha = compor(obra, prancha)

    def contornos(itens):
        return [i for i in itens if isinstance(i, Linha) and i.fechada
                and caixa([i]) == pytest.approx((20, 20, 220, 170))]
    assert len(contornos(folha.so_tela)) == 1 and contornos(folha.so_tela)[0].tracejada
    assert contornos(folha.itens) == []
    pr.alterar_janela(obra.p, j.id, contorno=True)
    folha = compor(obra, prancha)
    assert len(contornos(folha.itens)) == 1 and not contornos(folha.itens)[0].tracejada


def test_titulo_numero_escala_e_legenda_dos_fios(obra):
    obra.sala(0, 0, 6, 4)
    quadro = obra.quadro(0.2, 2.0)
    luz = obra.lancar("luz_teto", 3.0, 2.0, "C1")
    chave = obra.lancar("interruptor", 5.8, 2.0)
    obra.comando(luz, chave)
    prancha, j = montar(obra)
    assert planta.LEGENDA_OMITIDOS not in textos(compor(obra, prancha).itens)      # sem eletrodutos não há notação
    ed.lancar_automatico(obra.p, obra.cat)
    folha = compor(obra, prancha)
    n = fl.escala_da_janela(obra.p, obra.cat, j)
    titulo = next(i for i in folha.itens if isinstance(i, Texto) and "PLANTA DE PONTOS" in i.texto)
    assert titulo.texto == f"1  PLANTA DE PONTOS E ELETRODUTOS – TÉRREO    esc. 1:{n}" and titulo.y >= 170
    assert {planta.LEGENDA_OMITIDOS, "fase", "neutro", "retorno", "terra (PE)"} <= set(textos(folha.itens))
    vistas.alterar(obra.p, j.vista, titulo="Minha planta")
    assert any(t.startswith("1  Minha planta    esc.") for t in textos(compor(obra, prancha).itens))
    pr.alterar_janela(obra.p, j.id, mostrar_titulo=False)
    assert not any("Minha planta    esc." in t for t in textos(compor(obra, prancha).itens))


def test_norte_gira_e_fica_dentro_da_janela(obra):
    obra.sala()
    prancha, j = montar(obra)
    assert "N" not in textos(compor(obra, prancha).itens)
    pr.alterar_janela(obra.p, j.id, norte=True)

    def seta():
        folha = compor(obra, prancha)
        n = next(i for i in folha.itens if isinstance(i, Texto) and i.texto == "N")
        assert 20 <= n.x and n.x + n.w <= 220 and 20 <= n.y and n.y + n.h <= 170
        return n.x + n.w / 2, n.y + n.h / 2
    cima = seta()
    mc.definir_norte(obra.p, 90)
    direita = seta()
    assert direita[0] > cima[0] and direita[1] > cima[1]


def test_escala_grafica_tem_comprimento_redondo(obra):
    obra.sala()
    prancha, j = montar(obra, escala=50, automatica=False, escala_grafica=True)
    ts = textos(compor(obra, prancha).itens)
    assert "0" in ts and "2 m" in ts                              # 1/3 de 200 mm = 66,7 mm = 3,33 m → 2 m
    pr.alterar_janela(obra.p, j.id, escala=500)
    assert "20 m" in textos(compor(obra, prancha).itens)


def test_pavimento_excluido_vazio_e_longe_da_origem(obra):
    prancha, j = montar(obra)
    folha = compor(obra, prancha)
    assert codigos(folha).count("janela-vazia") == 1 and plantas(folha) == []
    assert fl.escala_da_janela(obra.p, obra.cat, j) == 50          # sem nada, fica a escala gravada
    vista_de(obra.p, j).pav = "sumiu"
    folha = compor(obra, prancha)
    assert "pavimento-removido" in codigos(folha) and "Pavimento excluído" in textos(folha.itens)
    vista_de(obra.p, j).pav = obra.pav
    obra.paredes(((100000.0, 100000.0), (100006.0, 100000.0)))
    folha = compor(obra, prancha)
    x0, _, x1, _ = caixa(plantas(folha))
    assert 20 <= x0 and x1 <= 220 and "nao-cabe" not in codigos(folha)


def test_excluir_o_pavimento_da_janela(obra):
    obra.sala()
    prancha, j = montar(obra)
    outro = op.novo_pavimento(obra.p, "Superior", 3.0)
    vistas.alterar(obra.p, j.vista, pav=outro.id)
    op.excluir_pavimento(obra.p, outro.id)
    assert "pavimento-removido" in codigos(compor(obra, prancha))


def test_fundo_so_sai_se_ligado_na_janela(obra):
    from eletricabim.modelo.projeto import Fundo
    obra.sala()
    obra.p.recursos["f.png"] = png(80, 40)
    obra.p.fundos.append(Fundo("f1", obra.pav, "imagem", "planta", "f.png", x=1.0, y=1.0, escala=0.05,
                               largura_px=80, altura_px=40, opacidade=0.4))
    prancha, j = montar(obra, escala=50, automatica=False, cx=4.0, cy=2.0)
    assert not [i for i in todos(compor(obra, prancha).itens) if isinstance(i, Figura)]
    vistas.alterar(obra.p, j.vista, fundo=True)
    (fig,) = [i for i in todos(compor(obra, prancha).itens) if isinstance(i, Figura)]
    a, b, c, d, e, f = fig.matriz
    assert (a, d) == pytest.approx((1.0, 1.0)) and (b, c) == pytest.approx((0.0, 0.0)) and fig.opacidade == 0.4
    assert (e, f) == pytest.approx(fl.para_papel(j, 50, (4.0, 2.0), (1.0, 3.0)))       # canto de cima da imagem


def test_janela_fora_da_margem_ou_sobre_o_carimbo(obra):
    obra.sala()
    prancha, j = montar(obra)
    assert "fora-da-margem" not in codigos(compor(obra, prancha))
    for mudanca in ({"x": 2.0}, {"x": 20.0, "y": 135.0}, {"x": 250.0, "y": 130.0, "w": 150.0, "h": 120.0}):
        pr.alterar_janela(obra.p, j.id, **mudanca)
        assert "fora-da-margem" in codigos(compor(obra, prancha)), mudanca


@pytest.mark.parametrize("campos", [
    {}, {"com_carimbo": False}, {"formato": "A5", "paisagem": False}, {"moldura": False},
    {"margem_inf": 0.0, "margem_esq": 0.0, "margem_dir": 0.0},
    {"formato": "A5", "paisagem": False, "margem_inf": 0.0, "margem_esq": 0.0, "margem_dir": 0.0},
    {"margem_inf": 0.0, "com_carimbo": False},
])
def test_toda_folha_leva_o_aviso_de_previa_fora_do_carimbo(obra, campos):
    from eletricabim.desenho import carimbo
    prancha = pr.nova_prancha(obra.p)
    if campos:
        pr.alterar(obra.p, prancha.id, **campos)
    folha = compor(obra, prancha)
    (aviso,) = [i for i in folha.itens if isinstance(i, Texto) and i.texto == fl.AVISO_PREVIA]
    assert fl.AVISO_PREVIA == "PRÉVIA — parte elétrica incompleta. Não usar para obra."
    assert aviso.x >= 0 and aviso.y >= 0 and aviso.x + aviso.w <= folha.largura + 0.01
    assert aviso.y + aviso.h <= folha.altura + 0.01 and aviso.altura >= 1.2
    _, ret, _ = carimbo.desenhar(obra.p, prancha, [], medir)
    if ret:
        x, y, w, h = ret
        assert (aviso.x + aviso.w <= x + 0.01 or aviso.x >= x + w - 0.01 or aviso.y + aviso.h <= y + 0.01
                or aviso.y >= y + h - 0.01)


def test_moldura_opcional_e_avisos_do_carimbo(obra):
    prancha = pr.nova_prancha(obra.p)
    def moldura(f):
        return [i for i in f.itens if isinstance(i, Linha) and i.fechada
                and caixa([i]) == pytest.approx((10, 10, 410, 287))]
    assert len(moldura(compor(obra, prancha))) == 1
    pr.alterar(obra.p, prancha.id, moldura=False)
    assert moldura(compor(obra, prancha)) == []
    mc.definir(obra.p, "obra", "x" * 600)
    assert "texto-nao-cabe" in codigos(compor(obra, prancha))


def test_mudar_o_projeto_muda_a_janela_sem_outro_comando(obra):
    obra.sala()
    prancha, _ = montar(obra, "arquitetura")
    antes = caixa(plantas(compor(obra, prancha)))
    obra.paredes(((8.0, 0.0), (10.0, 0.0)))
    assert caixa(plantas(compor(obra, prancha))) != antes


def test_carimbo_indica_indicada_com_escalas_diferentes(obra):
    obra.sala()
    prancha, _ = montar(obra, escala=50, automatica=False)
    j = pr.janela_de_planta(obra.p, prancha.id, obra.pav, "arquitetura", (230, 20, 100, 100))
    pr.alterar_janela(obra.p, j.id, escala=100, automatica=False)
    assert "indicada" in textos(compor(obra, prancha).itens)
