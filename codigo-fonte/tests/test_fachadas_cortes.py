# SPDX-License-Identifier: GPL-3.0-or-later
"""Fachadas e cortes: o que se vê, o que sai cortado, a linha na planta, o arquivo e a prancha."""
import json
import zipfile

import pytest

from eletricabim.arquivos import ebim, pdf
from eletricabim.desenho import folha as fl
from eletricabim.desenho import pintor_qt, planta
from eletricabim.desenho import vistas as desenho_vistas
from eletricabim.modelo import estrutura
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from obra import Obra
from test_folha import textos, todos
from test_pdf import abrir, escuros_na_linha, imagem


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def casa(obra):
    """6 × 4 pelos eixos, paredes de 15 cm; porta ao sul (x = 1,5), janela ao norte (x = 4) e a leste (y = 2)."""
    sul, leste, norte, oeste = obra.sala(0, 0, 6, 4)
    porta = op.nova_abertura(obra.p, sul.id, "porta", 1.5, 0.9, 2.1, 0.0)
    ao_norte = op.nova_abertura(obra.p, norte.id, "janela", 2.0, 1.2, 1.0, 1.0)
    a_leste = op.nova_abertura(obra.p, leste.id, "janela", 2.0, 1.2, 1.0, 1.0)
    return porta, ao_norte, a_leste


def fachada(obra, giro=270.0, **kw):
    return vistas.nova(obra.p, "fachada", "", opcoes={"giro": giro}, **kw)


def corte(obra, a=(3.0, -1.0), b=(3.0, 5.0), olha=1, alcance=10.0):
    return vistas.nova(obra.p, "corte", "", opcoes={"x1": a[0], "y1": a[1], "x2": b[0], "y2": b[1],
                                                     "olha": olha, "alcance": alcance})


def cena(obra, v, escala=50):
    return desenho_vistas.cena_da_vista(obra.p, obra.cat, v, escala, "médio")


def do_item(tracos, ident):
    return [t for t in tracos if t.item == ident]


def limites(tracos):
    xs = [x for t in tracos for x, _ in t.pontos]
    ys = [y for t in tracos for _, y in t.pontos]
    return min(xs), min(ys), max(xs), max(ys)


def cortados(tracos):
    """Os retângulos preenchidos do que o plano atravessa: [(u0, z0, u1, z1)]."""
    return sorted(tuple(round(c, 3) + 0.0 for c in limites([t])) for t in tracos if t.extra.get("cortado"))


# -- modelo ----------------------------------------------------------------------------

def test_as_quatro_fachadas_de_uma_vez_com_nomes_e_titulos(obra):
    casa(obra)
    ids = vistas.fachadas(obra.p)
    quatro = [vistas.vista(obra.p, i) for i in ids]
    assert [v.nome for v in quatro] == [f"Fachada – {x}" for x in ("Frente", "Fundos", "Esquerda", "Direita")]
    assert [vistas.opcao(v, "giro") for v in quatro] == [270.0, 90.0, 180.0, 0.0]
    assert [vistas.titulo_sugerido(obra.p, v) for v in quatro][0] == "FACHADA – FRENTE"
    assert all(v.pav == "" and not vistas.motivo_sem_base(obra.p, v) for v in quatro)


def test_angulo_digitado_muda_o_nome_ate_a_pessoa_renomear(obra):
    v = vistas.vista(obra.p, vistas.fachadas(obra.p)[0])
    vistas.alterar(obra.p, v.id, opcoes={"giro": 300})
    vistas.atualizar_nomes(obra.p)
    assert v.nome == "Fachada – 300°"
    vistas.alterar(obra.p, v.id, nome="Rua")
    vistas.alterar(obra.p, v.id, opcoes={"giro": 90})
    vistas.atualizar_nomes(obra.p)
    assert v.nome == "Rua"


def test_cortes_ganham_letras_em_ordem(obra):
    a, b = corte(obra), corte(obra, (-1, 2), (7, 2))
    assert (a.nome, b.nome) == ("Corte A", "Corte B")
    assert vistas.titulo_sugerido(obra.p, b) == "CORTE B–B"
    vistas.excluir(obra.p, a.id)
    assert corte(obra).nome == "Corte A"                    # a letra que ficou livre volta a ser usada


def test_corte_pelos_tres_cliques(obra):
    v = vistas.novo_corte(obra.p, (3.0, -1.0), (3.0, 5.0), (0.5, 2.0))
    assert (vistas.opcao(v, "olha"), vistas.opcao(v, "alcance")) == (1, 2.5)
    w = vistas.novo_corte(obra.p, (3.0, -1.0), (3.0, 5.0), (4.0, 0.0))
    assert (vistas.opcao(w, "olha"), vistas.opcao(w, "alcance")) == (-1, 1.0)


@pytest.mark.parametrize("opcoes", [
    {"x2": 3.0, "y2": -1.0}, {"alcance": 0}, {"alcance": float("nan")}, {"olha": 0}, {"x1": "a"}, {"letra": ""},
])
def test_corte_ruim_e_recusado_e_nada_muda(obra, opcoes):
    v = corte(obra)
    antes = dict(v.opcoes)
    with pytest.raises(op.ErroOperacao):
        vistas.alterar(obra.p, v.id, opcoes=opcoes)
    assert v.opcoes == antes


def test_corte_sem_comprimento_nao_nasce(obra):
    with pytest.raises(op.ErroOperacao):
        corte(obra, (1, 1), (1, 1))
    with pytest.raises(op.ErroOperacao):
        vistas.novo_corte(obra.p, (0, 0), (4, 0), (2, 0))      # terceiro clique em cima da linha
    assert not obra.p.vistas


def test_salvar_reabrir_e_arquivo_estragado(obra, tmp_path):
    casa(obra)
    vistas.fachadas(obra.p)
    v = corte(obra)
    caminho = tmp_path / "x.ebim"
    ebim.salvar(obra.p, caminho)
    with zipfile.ZipFile(caminho) as z:
        assert json.loads(z.read("projeto.json"))["versao"] == 12
    assert ebim.abrir(caminho).vistas == obra.p.vistas
    v.opcoes["alcance"] = "muito"
    ebim.salvar(obra.p, caminho)
    with pytest.raises(ebim.ErroArquivo):
        ebim.abrir(caminho)


# -- fachada ---------------------------------------------------------------------------

def test_fachada_da_frente_mostra_a_porta_no_lugar_e_nada_do_fundo(obra):
    porta, ao_norte, a_leste = casa(obra)
    tracos = cena(obra, fachada(obra, 270.0))
    assert limites(do_item(tracos, porta.id)) == pytest.approx((1.05, 0.0, 1.95, 2.1), abs=0.01)
    assert not do_item(tracos, ao_norte.id) and not do_item(tracos, a_leste.id)
    paredes = [t for t in tracos if t.camada == "Paredes" and t.tipo == "linha" and not t.extra.get("nivel")]
    assert limites(paredes) == pytest.approx((-0.075, 0.0, 6.075, 2.8), abs=0.01)


@pytest.mark.parametrize("giro, qual, caixa", [
    (90.0, 1, (-4.6, 1.0, -3.4, 2.0)),                       # fundos: o leste fica à esquerda de quem olha
    (0.0, 2, (1.4, 1.0, 2.6, 2.0)),                          # direita
])
def test_as_outras_fachadas_mostram_cada_vao_no_lugar(obra, giro, qual, caixa):
    vaos = casa(obra)
    tracos = cena(obra, fachada(obra, giro))
    assert limites(do_item(tracos, vaos[qual].id)) == pytest.approx(caixa, abs=0.01)
    assert not [1 for k, ab in enumerate(vaos) if k != qual and do_item(tracos, ab.id)]


def test_fachada_da_esquerda_e_cega_e_nao_se_ve_pelo_vao(obra):
    vaos = casa(obra)
    tracos = cena(obra, fachada(obra, 180.0))
    assert not [1 for ab in vaos if do_item(tracos, ab.id)]


def test_fachada_so_mostra_pontos_de_fora_e_a_vista(obra):
    casa(obra)
    fora = obra.lancar("tomada", 3.0, -0.2, "C1", altura=1.2)
    dentro = obra.lancar("tomada", 1.5, 3.85, "C1", altura=0.3)    # na parede norte, por dentro, em frente à porta
    atras = obra.lancar("tomada", 3.0, 4.2, "C1", altura=1.2)      # por fora, mas do outro lado
    tracos = cena(obra, fachada(obra, 270.0))
    assert do_item(tracos, fora.id) and not do_item(tracos, dentro.id) and not do_item(tracos, atras.id)
    xs = [x for t in do_item(tracos, fora.id) if t.tipo != "texto" for x, _ in t.pontos]
    assert (min(xs) + max(xs)) / 2 == pytest.approx(3.0, abs=0.05)


def test_fachada_empilha_pavimentos_com_linhas_de_piso_e_pe_direito(obra):
    casa(obra)
    de_cima = op.novo_pavimento(obra.p, "Superior", 3.0)
    op.nova_parede(obra.p, de_cima.id, (0, 0), (6, 0), 0.15, 2.8)
    tracos = cena(obra, fachada(obra))
    niveis = sorted(round(t.pontos[0][1], 2) for t in tracos if t.extra.get("nivel"))
    assert niveis == [0.0, 2.8, 3.0, 5.8]
    assert {"Térreo  0,00", "Superior  3,00"} <= {t.texto for t in tracos if t.tipo == "texto"}
    assert limites([t for t in tracos if t.camada == "Paredes" and t.tipo == "linha"
                    and not t.extra.get("nivel")])[3] == pytest.approx(5.8, abs=0.01)


def test_fachada_mostra_pilar_viga_laje_e_sapata(obra):
    casa(obra)
    a = estrutura.novo_pilar(obra.p, obra.pav, (0.0, -0.2), largura=0.3, comprimento=0.3)
    v_ = estrutura.nova_viga(obra.p, obra.pav, (0, -0.15), (6, -0.15), topo=3.2)
    l = estrutura.nova_laje(obra.p, obra.pav, [(-0.5, -0.5), (6.5, -0.5), (6.5, 4.5), (-0.5, 4.5)],
                            posicao="nivel", nivel=3.5)
    s = estrutura.nova_sapata(obra.p, obra.pav, (2.0, 0.0))
    tracos = cena(obra, fachada(obra))
    for peca, caixa in ((a, (-0.15, 0.0, 0.15, 2.8)), (l, (-0.5, 3.38, 6.5, 3.5)), (s, (1.6, -1.3, 2.4, -1.0))):
        assert limites(do_item(tracos, peca.id)) == pytest.approx(caixa, abs=0.01), peca.nome
    assert do_item(tracos, v_.id)


def test_fachada_de_projeto_vazio_ou_de_uma_parede_so(qapp, obra):
    v = fachada(obra)
    assert cena(obra, v) == []
    aba = fl.folha_da_vista(obra.p, obra.cat, v.id, pintor_qt.medir)
    assert [a.codigo for a in aba.avisos] == ["janela-vazia"]
    obra.paredes(((0, 0), (3, 0)))
    assert limites([t for t in cena(obra, v) if not t.extra.get("nivel") and t.tipo == "linha"]) == \
        pytest.approx((0.0, 0.0, 3.0, 2.8), abs=0.01)
    assert cena(obra, fachada(obra, 0.0, nome="De ponta"))      # vista de ponta: só a espessura


# -- corte -----------------------------------------------------------------------------

def test_corte_preenche_as_paredes_cortadas_e_mostra_o_que_esta_alem(obra):
    porta, ao_norte, a_leste = casa(obra)
    tracos = cena(obra, corte(obra))                          # em x = 3, olhando para oeste; u = y
    assert cortados(tracos) == [(-0.075, 0.0, 0.075, 2.8), (3.925, 0.0, 4.075, 2.8)]
    assert not do_item(tracos, a_leste.id)                    # atrás de quem olha
    assert any(t.camada == "Paredes" and not t.extra.get("cortado") and not t.extra.get("nivel") for t in tracos)


def test_corte_por_um_vao_deixa_o_vao_aberto(obra):
    porta, ao_norte, a_leste = casa(obra)
    tracos = cena(obra, corte(obra, (4.0, -1.0), (4.0, 5.0)))
    assert cortados(tracos) == [(-0.075, 0.0, 0.075, 2.8), (3.925, 0.0, 4.075, 1.0), (3.925, 2.0, 4.075, 2.8)]


def test_corte_para_o_outro_lado_e_com_pouco_alcance(obra):
    porta, ao_norte, a_leste = casa(obra)
    para_leste = cena(obra, corte(obra, olha=-1))
    assert do_item(para_leste, a_leste.id)
    assert limites(do_item(para_leste, a_leste.id)) == pytest.approx((-2.6, 1.0, -1.4, 2.0), abs=0.01)
    curto = cena(obra, corte(obra, olha=-1, alcance=1.0))
    assert not do_item(curto, a_leste.id) and cortados(curto) == [(-4.075, 0.0, -3.925, 2.8), (-0.075, 0.0, 0.075, 2.8)]


def test_corte_rente_a_face_nao_pinta_a_parede_e_ao_longo_do_eixo_pinta_inteira(obra):
    obra.sala(0, 0, 6, 4)
    rente = cena(obra, corte(obra, (-1.0, 0.075), (7.0, 0.075)))        # olhando para o norte; u = x
    assert cortados(rente) == [(-0.075, 0.0, 0.075, 2.8), (5.925, 0.0, 6.075, 2.8)]
    no_eixo = cena(obra, corte(obra, (-1.0, 0.0), (7.0, 0.0)))
    assert cortados(no_eixo) == [(-0.075, 0.0, 6.075, 2.8)]


def test_corte_por_pilar_viga_e_laje(obra):
    obra.sala(0, 0, 6, 4)
    estrutura.novo_pilar(obra.p, obra.pav, (3.0, 2.0), largura=0.3, comprimento=0.3, altura=2.0)
    estrutura.nova_viga(obra.p, obra.pav, (0, 1.0), (6, 1.0), topo=2.8, altura=0.4)
    estrutura.nova_laje(obra.p, obra.pav, [(1, 0.5), (5, 0.5), (5, 3.5), (1, 3.5)])
    achados = cortados(cena(obra, corte(obra)))
    for caixa in ((0.925, 2.4, 1.075, 2.8), (1.85, 0.0, 2.15, 2.0), (0.5, 2.8, 3.5, 2.92)):
        assert caixa in achados, achados


def test_mover_a_linha_muda_a_vista_e_a_prancha(qapp, obra):
    casa(obra)
    v = corte(obra)
    folha = pr.nova_prancha(obra.p)
    pr.nova_janela(obra.p, folha.id, v.id, (30, 30, 200, 120))
    antes = cortados(cena(obra, v))
    vistas.alterar(obra.p, v.id, opcoes={"x1": 4.0, "x2": 4.0})
    assert cortados(cena(obra, v)) != antes and len(cortados(cena(obra, v))) == 3
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    assert "CORTE A–A" in " ".join(textos(composta.itens))


def test_corte_mostra_a_instalacao_alem_dele_e_nao_a_de_tras(obra):
    casa(obra)
    alem = obra.lancar("tomada", 0.15, 2.0, "C1", altura=0.3)       # na parede oeste
    tras = obra.lancar("tomada", 5.85, 3.0, "C1", altura=0.3)       # na parede leste
    tracos = cena(obra, corte(obra))
    assert do_item(tracos, alem.id) and not do_item(tracos, tras.id)


def test_em_1_50_a_parede_cortada_mede_3_mm_no_pdf(qapp, obra, tmp_path):
    casa(obra)
    v = corte(obra)
    folha = pr.nova_prancha(obra.p)
    j = pr.nova_janela(obra.p, folha.id, v.id, (30, 30, 200, 120))
    pr.alterar_janela(obra.p, j.id, escala=50, automatica=False)
    composta = fl.compor(obra.p, obra.cat, folha.id, pintor_qt.medir)
    cheias = [i for i in todos(composta.itens) if getattr(i, "aneis", None) and i.preencher
              and abs((max(x for x, _ in i.aneis[0]) - min(x for x, _ in i.aneis[0])) - 3.0) < 0.05]
    assert len(cheias) == 2
    alturas = [max(y for _, y in i.aneis[0]) - min(y for _, y in i.aneis[0]) for i in cheias]
    assert alturas == pytest.approx([56.0, 56.0], abs=0.1)
    pdf.exportar([composta], obra.p.recursos, tmp_path / "c.pdf")
    assert (tmp_path / "c.pdf").read_bytes()[:4] == b"%PDF"


# -- a linha na planta -------------------------------------------------------------------

def test_a_linha_de_corte_aparece_com_a_letra_na_planta_e_nas_janelas(obra):
    casa(obra)
    corte(obra)

    def letras(tracos):
        return [t.texto for t in tracos if t.extra.get("linha_de_corte") and t.tipo == "texto"]
    na_tela = planta.cena(obra.p, obra.cat, obra.pav, 50, "médio")
    assert letras(na_tela) == ["A", "A"]
    linhas = [t for t in na_tela if t.extra.get("linha_de_corte") and t.tipo == "linha"]
    assert limites(linhas)[1] == pytest.approx(-1.0) and limites(linhas)[3] == pytest.approx(5.0)
    assert limites(linhas)[0] < 3.0                            # as setas apontam para o lado que se olha
    for disciplina in ("arquitetura", "eletrica", "estrutura"):
        v = vistas.nova(obra.p, "planta", obra.pav, disciplina=disciplina)
        assert letras(cena(obra, v)) == ["A", "A"], disciplina
    sem = vistas.nova(obra.p, "planta", obra.pav, camadas={"Eixos": False})
    assert not letras(cena(obra, sem))
    vistas.excluir(obra.p, obra.p.vistas[0].id)
    assert not letras(planta.cena(obra.p, obra.cat, obra.pav, 50, "médio"))
