# SPDX-License-Identifier: GPL-3.0-or-later
"""Pilares e sapatas no projeto: criar, editar, nomes, arquivo 10 e o que eles não mudam."""
import json
import math
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.interface.ferramentas_parede import categorias_da_selecao
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import estrutura
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def pilar(obra, x=1.0, y=1.0, **kw):
    return estrutura.novo_pilar(obra.p, obra.pav, (x, y), **kw)


def sapata(obra, x=1.0, y=1.0, **kw):
    return estrutura.nova_sapata(obra.p, obra.pav, (x, y), **kw)


def cantos(peca):
    c = estrutura.contorno(peca)
    return sorted((round(x, 4) + 0.0, round(y, 4) + 0.0) for x, y in c)


def caixa(peca):
    xs, ys = zip(*estrutura.contorno(peca))
    return pytest.approx((min(xs), min(ys), max(xs), max(ys)), abs=1e-6)


def test_medidas_iniciais(obra):
    a, s = pilar(obra), sapata(obra)
    assert (a.forma, a.largura, a.comprimento, a.base, a.altura, a.angulo, a.camada) == \
        ("retangular", 0.15, 0.30, 0.0, None, 0.0, "Pilares")
    assert (s.largura, s.comprimento, s.altura, s.topo, s.camada) == (0.80, 0.80, 0.30, -1.00, "Fundações")
    assert estrutura.faixa_vertical(obra.p, a) == (0.0, 2.8)
    assert estrutura.faixa_vertical(obra.p, s) == pytest.approx((-1.30, -1.00))
    assert obra.p.item(a.id) is a and obra.p.pilar(a.id) is a and obra.p.sapata(s.id) is s
    assert obra.p.pav_do_item(a) == obra.pav


def test_insercao_pelo_canto_no_cruzamento_e_girado(obra):
    a = estrutura.novo_pilar(obra.p, obra.pav, (2.0, 3.0), "canto_baixo_esquerda", largura=0.20, comprimento=0.40)
    assert (2.0, 3.0, 2.2, 3.4) == caixa(a)
    b = estrutura.novo_pilar(obra.p, obra.pav, (2.0, 3.0), "canto_baixo_esquerda", largura=0.20, comprimento=0.40,
                             angulo=90.0)
    assert (1.6, 3.0, 2.0, 3.2) == caixa(b)                      # o mesmo canto da peça continua no ponto


@pytest.mark.parametrize("nome", estrutura.INSERCOES)
@pytest.mark.parametrize("angulo", [0.0, 37.0])
def test_o_ponto_de_insercao_cai_onde_foi_clicado(obra, nome, angulo):
    a = estrutura.novo_pilar(obra.p, obra.pav, (5.0, 5.0), nome, largura=0.2, comprimento=0.4, angulo=angulo)
    mx, my = estrutura.INSERCOES[nome]
    t = math.radians(angulo)
    lx, ly = mx * 0.1, my * 0.2
    assert (a.x + lx * math.cos(t) - ly * math.sin(t), a.y + lx * math.sin(t) + ly * math.cos(t)) == \
        pytest.approx((5.0, 5.0))


def test_pilar_circular(obra):
    a = pilar(obra, forma="circular", largura=0.4)
    c = estrutura.contorno(a)
    assert len(c) == 32 and all(math.dist(q, (1.0, 1.0)) == pytest.approx(0.2) for q in c)


def test_nomes_nao_se_repetem_nem_sao_reaproveitados(obra):
    a, b = pilar(obra), pilar(obra, 2.0)
    s = sapata(obra)
    assert (a.nome, b.nome, s.nome) == ("P1", "P2", "S1")
    op.excluir(obra.p, [b.id])
    assert pilar(obra, 3.0).nome == "P3"
    estrutura.alterar(obra.p, [a.id], nome="P4")                 # a pessoa usa um número adiante
    assert pilar(obra, 4.0).nome == "P5"
    (novo,) = op.copiar(obra.p, obra.cat, [a.id], 0.0, 2.0)
    assert obra.p.pilar(novo).nome == "P6" and a.nome == "P4"


def test_alterar_uma_ou_varias(obra):
    a, b = pilar(obra), pilar(obra, 2.0)
    estrutura.alterar(obra.p, [a.id, b.id], largura=0.25, altura=3.2, base=-0.5, angulo=450.0)
    assert [(x.largura, x.altura, x.base, x.angulo) for x in (a, b)] == [(0.25, 3.2, -0.5, 90.0)] * 2
    estrutura.alterar(obra.p, [a.id], altura=None, base=0.0)
    assert a.altura is None
    s = sapata(obra)
    estrutura.alterar(obra.p, [s.id], topo=-1.5, altura=0.4)
    assert estrutura.faixa_vertical(obra.p, s) == pytest.approx((-1.9, -1.5))


@pytest.mark.parametrize("campos", [
    {"largura": 0.0}, {"largura": -1.0}, {"comprimento": float("nan")}, {"largura": "0,2"}, {"largura": True},
    {"altura": 0.0}, {"largura": 60.0}, {"angulo": float("inf")}, {"forma": "oval"}, {"nome": "  "}, {"base": 3.0},
    {"topo": -1.0}, {"cor": "x"}])
def test_pilar_com_medida_ruim_e_recusado_sem_mudar_nada(obra, campos):
    a, b = pilar(obra), pilar(obra, 2.0)
    antes = obra.p.para_dict()
    with pytest.raises(op.ErroOperacao):
        estrutura.alterar(obra.p, [a.id, b.id], **campos)
    assert obra.p.para_dict() == antes
    if "nome" not in campos:
        with pytest.raises(op.ErroOperacao):
            pilar(obra, **campos)
        assert obra.p.para_dict() == antes


def test_nome_so_com_uma_peca_e_tipos_diferentes_nao_misturam(obra):
    a, b, s = pilar(obra), pilar(obra, 2.0), sapata(obra)
    for ids, campos in (([a.id, b.id], {"nome": "X"}), ([a.id, s.id], {"largura": 0.5}), ([], {"largura": 0.5})):
        with pytest.raises(op.ErroOperacao):
            estrutura.alterar(obra.p, ids, **campos)


def test_mover_girar_e_copiar_levam_so_o_selecionado(obra):
    w = op.nova_parede(obra.p, obra.pav, (0, 0), (4, 0))
    a, fica, s = pilar(obra, 1.0, 0.0), pilar(obra, 3.0, 0.0), sapata(obra, 1.0, 0.0)
    op.mover(obra.p, obra.cat, [w.id, a.id, s.id], 0.0, 2.0)
    assert (a.x, a.y, s.x, s.y, fica.y, w.y1) == (1.0, 2.0, 1.0, 2.0, 0.0, 2.0)
    op.girar(obra.p, obra.cat, [w.id, a.id], (0.0, 2.0), 90.0)
    assert (a.x, a.y, a.angulo) == pytest.approx((0.0, 3.0, 90.0)) and (s.x, s.angulo) == (1.0, 0.0)
    novos = op.copiar(obra.p, obra.cat, [a.id, s.id], 5.0, 0.0)
    assert [type(obra.p.item(i)).__name__ for i in novos] == ["Pilar", "Sapata"]
    assert [obra.p.item(i).nome for i in novos] == ["P3", "S2"] and len(obra.p.pilares) == 3


def test_espelhar_com_e_sem_copia(obra):
    a = pilar(obra, 1.0, 0.0, angulo=30.0)
    (c,) = paredes.espelhar(obra.p, obra.cat, [a.id], (3.0, 0.0), (3.0, 1.0), manter=True)
    novo = obra.p.pilar(c)
    assert (novo.x, novo.y, novo.angulo) == pytest.approx((5.0, 0.0, 150.0)) and novo.nome == "P2"
    assert (a.x, a.angulo) == (1.0, 30.0)
    paredes.espelhar(obra.p, obra.cat, [a.id], (3.0, 0.0), (3.0, 1.0), manter=False)
    assert (a.x, a.angulo) == pytest.approx((5.0, 150.0)) and cantos(a) == cantos(novo)


def test_espelhar_na_horizontal_inclui_a_estrutura(obra):
    a, s = pilar(obra, 1.0, 1.0), sapata(obra, 3.0, 1.0)
    paredes.espelhar_no_lugar(obra.p, obra.cat, [a.id, s.id], "horizontal")
    assert (a.x, s.x) == pytest.approx((3.0, 1.0))


def test_excluir_filtro_e_pavimento(obra):
    a, s = pilar(obra), sapata(obra)
    assert categorias_da_selecao(obra.p, obra.cat, [a.id, s.id]) == {"Pilares": [a.id], "Sapatas": [s.id]}
    op.excluir(obra.p, [a.id])
    assert obra.p.pilares == [] and obra.p.sapatas == [s]
    novo = op.novo_pavimento(obra.p, "Superior", 3.0).id
    estrutura.novo_pilar(obra.p, novo, (0, 0))
    estrutura.nova_sapata(obra.p, novo, (0, 0))
    op.excluir_pavimento(obra.p, novo)
    assert [x.pav for x in obra.p.sapatas] == [obra.pav] and obra.p.pilares == []


def test_camada_travada_recusa(obra):
    a = pilar(obra)
    obra.p.camada("Pilares").travada = True
    antes = obra.p.para_dict()
    for fn in (lambda: pilar(obra, 2.0), lambda: estrutura.alterar(obra.p, [a.id], largura=0.3),
               lambda: op.mover(obra.p, obra.cat, [a.id], 1, 0), lambda: op.excluir(obra.p, [a.id])):
        with pytest.raises(op.ErroOperacao, match="travada"):
            fn()
    assert obra.p.para_dict() == antes


def test_um_desfazer_por_acao(obra):
    doc = Documento(obra.p)
    ident = doc.executar("pilar", lambda p: estrutura.novo_pilar(p, obra.pav, (1, 1)).id)
    doc.executar("mover", lambda p: op.mover(p, obra.cat, [ident], 1, 0))
    doc.desfazer()
    assert doc.projeto.pilar(ident).x == 1.0
    doc.desfazer()
    assert doc.projeto.pilares == [] and doc.projeto.numeracao == {}


def test_parede_nao_leva_nem_apaga_estrutura(obra):
    s_, *_ = obra.sala(0, 0, 4, 3)
    a, s = pilar(obra, 2.0, 0.0), sapata(obra, 2.0, 0.0)
    antes = [(x.x, x.y) for x in (a, s)]
    paredes.deslocar(obra.p, obra.cat, s_.id, -0.5)
    op.excluir(obra.p, [s_.id])
    assert [(x.x, x.y) for x in (a, s)] == antes


def test_estrutura_nao_muda_ambientes_eletrodutos_nem_materiais(obra):
    obra.sala(0, 0, 6, 4)
    obra.quadro(0.2, 2.0)
    obra.lancar("luz_teto", 3.0, 2.0, "C1")
    obra.lancar("tomada", 3.0, 3.8, "C2")

    def retrato():
        ed.lancar_automatico(obra.p, obra.cat)
        return ([round(s.area, 6) for s in geo.ambientes(obra.p.paredes, [])],
                sorted((d.circuito, d.origem, d.destino, str(d.curva)) for d in obra.p.eletrodutos),
                [(i.grupo, i.descricao, i.quantidade) for i in
                 lista.levantar(obra.p, obra.cat, Cadastro.carregar(None)[0]).itens])
    antes = retrato()
    pilar(obra, 3.0, 2.2)
    sapata(obra, 3.0, 2.2)
    assert retrato() == antes


def test_camadas_e_disciplinas(obra):
    assert {"Pilares", "Fundações"} <= {c.nome for c in obra.p.camadas}
    for nome in ("eletrica", "dados", "solar", "aterramento", "arquitetura"):
        assert "Pilares" in pr.DISCIPLINAS[nome][2] and "Fundações" not in pr.DISCIPLINAS[nome][2], nome
    assert pr.DISCIPLINAS["estrutura"][1:] == ("PLANTA DE ESTRUTURA", {"Paredes", "Eixos", "Pilares", "Vigas", "Lajes"})
    assert pr.DISCIPLINAS["fundacoes"][1:] == ("PLANTA DE FUNDAÇÕES", {"Eixos", "Pilares", "Fundações"})
    assert pr.DISCIPLINAS["tudo"][2] is None


def gravar(tmp_path, corpo, nome="x.ebim"):
    with zipfile.ZipFile(tmp_path / nome, "w") as z:
        z.writestr("projeto.json", json.dumps(corpo))
    return tmp_path / nome


def ler(caminho):
    with zipfile.ZipFile(caminho) as z:
        return json.loads(z.read("projeto.json"))


def test_arquivo_10(obra, tmp_path):
    pilar(obra, altura=3.0)
    sapata(obra)
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert ebim.VERSAO == 12 and lido.formato_origem == 12 and lido.para_dict() == obra.p.para_dict()
    assert estrutura.novo_pilar(lido, obra.pav, (0, 0)).nome == "P2"


def test_arquivo_9_abre_igual(obra, tmp_path):
    obra.sala()
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    corpo = ler(tmp_path / "a.ebim")
    for chave in ("pilares", "sapatas", "numeracao"):
        del corpo["projeto"][chave]
    lido = ebim.abrir(gravar(tmp_path, dict(corpo, versao=9)))
    assert lido.para_dict() == obra.p.para_dict() and lido.pilares == [] and lido.numeracao == {}


@pytest.mark.parametrize("lista_, campo, valor", [
    ("pilares", "largura", "larga"), ("pilares", "largura", 0), ("pilares", "x", None), ("pilares", "forma", 3),
    ("pilares", "angulo", [1]), ("pilares", "altura", -2), ("sapatas", "topo", "fundo"), ("sapatas", "altura", None),
    ("sapatas", "nome", 5), (None, "numeracao", [1]), (None, "numeracao", {"P": "um"})])
def test_arquivo_estragado_e_recusado_com_mensagem(obra, tmp_path, lista_, campo, valor):
    pilar(obra)
    sapata(obra)
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    corpo = ler(tmp_path / "a.ebim")
    if lista_ is None:
        corpo["projeto"][campo] = valor
    else:
        corpo["projeto"][lista_][0][campo] = valor
    with pytest.raises(ebim.ErroArquivo, match="x.ebim"):
        ebim.abrir(gravar(tmp_path, corpo))


def test_camada_ativa_nao_tira_a_peca_da_camada_dela(obra):
    """Com «Paredes» ativa, a sapata sumia da planta de fundações e aparecia no isométrico."""
    obra.p.camada_ativa = "Paredes"
    a, s = pilar(obra), sapata(obra)
    assert (a.camada, s.camada) == ("Pilares", "Fundações")
    estrutura.alterar(obra.p, [a.id], nome="P7")
    a.camada = "Elétrica"                                          # camada escolhida pela pessoa no painel
    (copia,) = op.copiar(obra.p, obra.cat, [a.id], 1.0, 0.0)
    assert obra.p.pilar(copia).camada == "Elétrica"                # a cópia fica na camada do original
    obra.p.camada("Fundações").travada = True
    with pytest.raises(op.ErroOperacao, match="travada"):
        sapata(obra, 2.0)
