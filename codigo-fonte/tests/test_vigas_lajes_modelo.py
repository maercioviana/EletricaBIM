# SPDX-License-Identifier: GPL-3.0-or-later
"""Vigas e lajes no projeto: criar, editar, nomes, arquivo 10 e o que elas não mudam."""
import json
import math
import zipfile

import pytest

from eletricabim.arquivos import ebim
from eletricabim.interface.ferramentas_parede import categorias_da_selecao
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import estrutura
from eletricabim.modelo import geometria as geo
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import paredes
from eletricabim.modelo.documento import Documento
from obra import Obra


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def viga(obra, a=(0.0, 0.0), b=(3.0, 0.0), linha="eixo", **kw):
    return estrutura.nova_viga(obra.p, obra.pav, a, b, linha, **kw)


def laje(obra, pontos=((0, 0), (3, 0), (3, 3), (0, 3)), **kw):
    return estrutura.nova_laje(obra.p, obra.pav, pontos, **kw)


def pontas(v):
    return pytest.approx((v.x1, v.y1, v.x2, v.y2), abs=1e-9)


def test_medidas_iniciais_nomes_e_camadas(obra):
    v, l = viga(obra), laje(obra)
    assert (v.largura, v.altura, v.topo, v.nome, v.camada) == (0.15, 0.40, None, "V1", "Vigas")
    assert (l.espessura, l.posicao, l.nome, l.camada) == (0.12, "teto", "L1", "Lajes")
    assert estrutura.faixa_vertical(obra.p, v) == pytest.approx((2.40, 2.80))
    assert estrutura.faixa_vertical(obra.p, l) == pytest.approx((2.80, 2.92))
    assert obra.p.item(v.id) is v and obra.p.item(l.id) is l
    assert obra.p.viga(v.id) is v and obra.p.laje(l.id) is l and obra.p.pav_do_item(l) == obra.pav


def test_niveis_da_viga_e_da_laje(obra):
    assert estrutura.faixa_vertical(obra.p, viga(obra, topo=2.5, altura=0.5)) == pytest.approx((2.0, 2.5))
    assert estrutura.faixa_vertical(obra.p, laje(obra, posicao="piso")) == pytest.approx((-0.12, 0.0))
    assert estrutura.faixa_vertical(obra.p, laje(obra, posicao="nivel", nivel=1.5)) == pytest.approx((1.38, 1.5))


def test_linha_de_desenho_pela_face(obra):
    esquerda = viga(obra, (0, 0), (3, 0), "esquerda", largura=0.2)      # a linha clicada é a face da esquerda
    assert (0.0, -0.1, 3.0, -0.1) == pontas(esquerda)
    direita = viga(obra, (0, 0), (3, 0), "direita", largura=0.2)
    assert (0.0, 0.1, 3.0, 0.1) == pontas(direita)


def test_viga_curta_ou_medida_ruim_e_recusada_sem_gastar_numero(obra):
    for kw in ({"b": (0.0, 0.0)}, {"largura": 0}, {"altura": -1}, {"topo": float("nan")}, {"nome": "  "}):
        with pytest.raises(op.ErroOperacao):
            viga(obra, **kw)
    with pytest.raises(op.ErroOperacao):
        viga(obra, linha="meio")
    assert not obra.p.vigas and viga(obra).nome == "V1"


@pytest.mark.parametrize("pontos", [
    ((0, 0), (2, 2), (2, 0), (0, 2)),                  # cruzado
    ((0, 0), (1, 0), (2, 0)),                          # área nula
    ((0, 0), (1, 0)),                                  # dois pontos
    ((0, 0), (1, 0), (float("inf"), 1)),
    ((0, 0), (2, 0), (2, 2), (1, 0), (0, 2)),          # encosta nele mesmo
])
def test_contorno_ruim_e_recusado_e_nada_muda(obra, pontos):
    with pytest.raises(op.ErroOperacao):
        laje(obra, pontos)
    assert not obra.p.lajes and laje(obra).nome == "L1"


def test_pontos_repetidos_e_fechamento_clicado_saem_do_contorno(obra):
    l = laje(obra, ((0, 0), (3, 0), (3, 0), (3, 3), (0, 3), (0, 0)))
    assert len(l.pontos) == 4 and estrutura.area(l) == pytest.approx(9.0)


def test_laje_pelo_clique_num_comodo_copia_o_contorno_interno(obra):
    obra.sala(0, 0, 3.15, 3.15)                         # 3,00 × 3,00 por dentro
    l = estrutura.laje_no_ambiente(obra.p, obra.pav, (1.5, 1.5))
    assert estrutura.area(l) == pytest.approx(9.0, abs=0.001)
    antes = [list(q) for q in l.pontos]
    op.mover(obra.p, obra.cat, [obra.p.paredes[0].id], 0, -1.0)
    assert l.pontos == antes                            # não acompanha as paredes
    with pytest.raises(op.ErroOperacao):
        estrutura.laje_no_ambiente(obra.p, obra.pav, (20.0, 20.0))


def test_laje_de_comodo_em_L(obra):
    pontos = [(0, 0), (4, 0), (4, 2), (2, 2), (2, 4), (0, 4)]
    for a, b in zip(pontos, pontos[1:] + pontos[:1]):
        op.nova_parede(obra.p, obra.pav, a, b, 0.15, 2.8)
    l = estrutura.laje_no_ambiente(obra.p, obra.pav, (1.0, 1.0))
    sala = geo.ambientes(obra.p.paredes_do(obra.pav), [])[0]
    assert len(l.pontos) == 6 and estrutura.area(l) == pytest.approx(sala.area, abs=0.001)


def test_alterar_varias_e_tudo_ou_nada(obra):
    a, b = viga(obra), viga(obra, (0, 1), (3, 1))
    estrutura.alterar(obra.p, [a.id, b.id], altura=0.6, topo=2.5)
    assert (a.altura, b.altura, a.topo, b.topo) == (0.6, 0.6, 2.5, 2.5)
    with pytest.raises(op.ErroOperacao):
        estrutura.alterar(obra.p, [a.id, b.id], largura=0)
    with pytest.raises(op.ErroOperacao):
        estrutura.alterar(obra.p, [a.id, laje(obra).id], altura=0.5)
    assert a.largura == b.largura == 0.15
    l = obra.p.lajes[0]
    estrutura.alterar(obra.p, [l.id], espessura=0.2, posicao="piso")
    assert estrutura.faixa_vertical(obra.p, l) == pytest.approx((-0.2, 0.0))


def test_mover_ponta_da_viga_e_vertice_da_laje(obra):
    v, l = viga(obra), laje(obra)
    estrutura.mover_ponta_viga(obra.p, v.id, 1, (3.0, 2.0))
    assert (0.0, 0.0, 3.0, 2.0) == pontas(v)
    estrutura.mover_vertice(obra.p, l.id, 2, (4.0, 4.0))
    assert l.pontos[2] == [4.0, 4.0]
    with pytest.raises(op.ErroOperacao):
        estrutura.mover_ponta_viga(obra.p, v.id, 1, (0.0, 0.0))
    with pytest.raises(op.ErroOperacao):
        estrutura.mover_vertice(obra.p, l.id, 2, (-1.0, 1.0))          # cruzaria o lado esquerdo
    assert (0.0, 0.0, 3.0, 2.0) == pontas(v) and l.pontos[2] == [4.0, 4.0]


def test_mover_girar_copiar_espelhar_e_apagar(obra):
    v, l = viga(obra), laje(obra, ((0, 0), (2, 0), (2, 1), (0, 1)))
    ids = [v.id, l.id]
    op.mover(obra.p, obra.cat, ids, 1.0, 1.0)
    assert (1.0, 1.0, 4.0, 1.0) == pontas(v) and l.pontos[2] == pytest.approx([3.0, 2.0])
    op.girar(obra.p, obra.cat, ids, (1.0, 1.0), 90)
    assert (1.0, 1.0, 1.0, 4.0) == pontas(v) and l.pontos[2] == pytest.approx([0.0, 3.0])
    novos = op.copiar(obra.p, obra.cat, ids, 5.0, 0.0)
    assert [obra.p.item(i).nome for i in novos] == ["V2", "L2"]
    assert obra.p.item(novos[0]).x1 == pytest.approx(6.0)
    assert [q[0] for q in obra.p.item(novos[1]).pontos] == pytest.approx([q[0] + 5.0 for q in l.pontos])
    reflexos = paredes.espelhar(obra.p, obra.cat, ids, (0.0, 0.0), (0.0, 1.0))
    assert [obra.p.item(i).nome for i in reflexos] == ["V3", "L3"]
    assert obra.p.item(reflexos[0]).x1 == pytest.approx(-1.0)
    paredes.espelhar_no_lugar(obra.p, obra.cat, [l.id], "horizontal")
    assert sorted(q[0] for q in l.pontos) == pytest.approx([0.0, 0.0, 1.0, 1.0])
    op.excluir(obra.p, ids)
    assert [x.nome for x in (*obra.p.vigas, *obra.p.lajes)] == ["V2", "V3", "L2", "L3"]
    assert viga(obra).nome == "V4" and laje(obra).nome == "L4"          # número apagado não volta


def test_camada_travada_recusa_e_um_desfazer_por_acao(obra):
    doc = Documento(obra.p)
    feito = {}
    doc.executar("viga", lambda p: feito.setdefault("v", estrutura.nova_viga(p, obra.pav, (0, 0), (3, 0)).id))
    obra.p.camada("Vigas").travada = True
    for fn in (lambda: estrutura.alterar(obra.p, [feito["v"]], altura=0.5),
               lambda: estrutura.mover_ponta_viga(obra.p, feito["v"], 0, (1, 0)),
               lambda: viga(obra), lambda: op.excluir(obra.p, [feito["v"]])):
        with pytest.raises(op.ErroOperacao):
            fn()
    obra.p.camada("Vigas").travada = False
    doc.desfazer()
    assert not obra.p.vigas


def test_paredes_pavimento_camada_e_filtro(obra):
    obra.sala(0, 0, 4, 3)
    v, l = viga(obra, (0, 0), (4, 0)), laje(obra)
    antes = (list(v.__dict__.values()), [list(q) for q in l.pontos])
    op.excluir(obra.p, [w.id for w in obra.p.paredes])
    assert (list(v.__dict__.values()), l.pontos) == antes
    assert categorias_da_selecao(obra.p, obra.cat, [v.id, l.id]) == {"Vigas": [v.id], "Lajes": [l.id]}
    op.renomear_camada(obra.p, "Vigas", "Vigamento")
    assert v.camada == "Vigamento"
    with pytest.raises(op.ErroOperacao):
        op.excluir_camada(obra.p, "Vigamento")
    outro = op.novo_pavimento(obra.p, "Superior", 3.0)
    de_cima = estrutura.nova_viga(obra.p, outro.id, (0, 0), (1, 0))
    op.excluir_pavimento(obra.p, outro.id)
    assert de_cima.id not in [x.id for x in obra.p.vigas] and obra.p.vigas


def test_nao_muda_ambientes_nem_materiais(obra):
    obra.sala(0, 0, 4, 3)
    obra.lancar("tomada", 2.0, 0.15, "C1")

    def retrato():
        return ([(s.nome, round(s.area, 4)) for s in geo.ambientes(obra.p.paredes_do(obra.pav), obra.p.ambientes)],
                [(i.grupo, i.descricao, i.quantidade) for i in
                 lista.levantar(obra.p, obra.cat, Cadastro.carregar(None)[0]).itens])
    antes = retrato()
    viga(obra, (0, 0), (4, 0))
    estrutura.laje_no_ambiente(obra.p, obra.pav, (2.0, 1.5))
    assert retrato() == antes


def test_salvar_e_reabrir_no_formato_10(obra, tmp_path):
    v, l = viga(obra, topo=2.5), laje(obra, posicao="nivel", nivel=1.0)
    caminho = tmp_path / "x.ebim"
    ebim.salvar(obra.p, caminho)
    with zipfile.ZipFile(caminho) as z:
        assert json.loads(z.read("projeto.json"))["versao"] == 12
    lido = ebim.abrir(caminho)
    assert lido.vigas == [v] and lido.lajes == [l] and lido.numeracao == {"V": 1, "L": 1}


@pytest.mark.parametrize("chave, campo, valor", [
    ("lajes", "pontos", [[0, 0], [1, "a"], [1, 1]]), ("lajes", "pontos", None), ("lajes", "posicao", "lado"),
    ("lajes", "pontos", [[0, 0], [2, 2], [2, 0], [0, 2]]), ("vigas", "x2", "3"), ("vigas", "largura", None),
    ("vigas", "pav", "p999"),
])
def test_arquivo_estragado_e_recusado_com_mensagem(obra, tmp_path, chave, campo, valor):
    viga(obra), laje(obra)
    setattr(getattr(obra.p, chave)[0], campo, valor)
    caminho = tmp_path / "x.ebim"
    ebim.salvar(obra.p, caminho)
    with pytest.raises(ebim.ErroArquivo):
        ebim.abrir(caminho)
