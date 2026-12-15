# SPDX-License-Identifier: GPL-3.0-or-later
"""Tabelas do projeto: conteúdo, divisão em partes, inserção em prancha e a janela «Tabelas»."""
import pytest
from obra import Obra
from PySide6.QtCore import Qt
from test_entrada import casa
from test_interface import janela                                               # noqa: F401 (fixture)

from eletricabim.arquivos import ebim
from eletricabim.calculo import quadro_cargas as qc
from eletricabim.desenho import folha as fl
from eletricabim.desenho import pintor_qt, tabela_folha, tabelas
from eletricabim.desenho.primitivas import Texto
from eletricabim.interface import tabelas_ui
from eletricabim.materiais.cadastro import Cadastro
from eletricabim.modelo import eletrodutos as ed
from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr

medir = pintor_qt.medir


@pytest.fixture
def obra(qapp, projeto, catalogo):
    o = Obra(projeto, catalogo)
    casa(o)
    ed.lancar_automatico(o.p, o.cat)
    return o


def nova(p):
    return pr.nova_prancha(p).id


def textos(folha):
    return " ".join(i.texto for i in folha.itens if isinstance(i, Texto))


def por(o, chaves, prancha=None, cad=None):
    return [pr.janela(o.p, i) for i in tabela_folha.colocar(o.p, o.cat, cad, medir, prancha, chaves, nova)]


def test_quadro_de_cargas_leva_os_mesmos_numeros_do_calculo(obra):
    t = tabelas.Fonte(obra.p, obra.cat).tabela("cargas:QD-1")
    q, = qc.montar(obra.p, obra.cat).quadros
    total, = [l for l in t.linhas if l.estilo == "total"]
    assert total.celulas[6] == "9500" == f"{q.va:.0f}"
    assert [l.celulas[0] for l in t.linhas if l.estilo in ("", "erro")] == ["C1", "C2", "C3", "C4"]
    assert all(len(l.celulas) == len(t.colunas) for l in t.linhas if l.estilo not in ("nota", "grupo"))


def test_toda_tabela_tem_linhas_ou_diz_por_que_nao(obra, catalogo):
    f = tabelas.Fonte(obra.p, obra.cat)
    vazias = {c for c, _ in tabelas.disponiveis(obra.p) if not f.tabela(c).linhas}
    assert vazias == {"demanda"} and "não foi preenchida" in f.tabela("demanda").vazia
    for c, _ in tabelas.disponiveis(obra.p):
        for l in f.tabela(c).linhas:
            assert len(l.celulas) == (1 if l.estilo in ("nota", "grupo") else len(f.tabela(c).colunas)), c


def test_simbologia_tem_todos_os_pontos_uma_vez_e_marca_os_fora_da_norma(obra):
    obra.lancar("tomada", 5, 0.1, "C2", acessorio="USB")
    t = tabelas.Fonte(obra.p, obra.cat).tabela("simbologia")
    pontos = [l for l in t.linhas if isinstance(l.celulas[0], tabelas.Desenho) and l.celulas[3].isdigit()]
    assert sum(int(l.celulas[3]) for l in pontos) == len(obra.p.elementos)
    descricoes = [l.celulas[1] for l in pontos]
    assert "Tomada baixa 2P+T" in descricoes and "Tomada baixa 2P+T, com USB *" in descricoes
    assert "Ponto de força: chuveiro (CH) *" in descricoes
    assert t.linhas[-1].estilo == "nota" and "NBR 5444" in t.linhas[-1].celulas[0]
    assert any("Condutor neutro" in str(l.celulas[-3]) for l in t.linhas if len(l.celulas) == 4)


def test_todo_ponto_do_catalogo_tem_simbolo_e_descricao(projeto, catalogo, qapp):
    for tipo in [e["id"] for c in catalogo.categorias for e in catalogo.elementos if e["categoria"] == c]:
        projeto.elementos.clear()
        op.novo_elemento(projeto, catalogo, tipo, projeto.pavimento_ativo, 1, 1, {})
        linha = tabelas.Fonte(projeto, catalogo).tabela("simbologia").linhas[0]
        assert linha.celulas[0].tracos and linha.celulas[1], tipo


def test_orcamento_soma_so_o_que_tem_preco_e_avisa(obra, tmp_path):
    cad = Cadastro.carregar(tmp_path / "pecas.json")[0]
    sem = tabelas.Fonte(obra.p, obra.cat, cad).tabela("orcamento")
    assert [l.celulas[5] for l in sem.linhas if l.celulas[0] == "TOTAL DOS MATERIAIS"] == ["—"]
    import dataclasses
    item = next(i for i in tabelas.Fonte(obra.p, obra.cat, cad).lista.itens if i.peca and cad.peca(i.peca) and i.quantidade)
    cad.salvar_peca(dataclasses.replace(cad.peca(item.peca), preco=1234.5))
    t = tabelas.Fonte(obra.p, obra.cat, cad).tabela("orcamento")
    esperado = f"{1234.5 * item.quantidade:,.2f}".translate(str.maketrans(",.", ".,"))
    assert [l.celulas[5] for l in t.linhas if l.celulas[0] == "TOTAL DOS MATERIAIS"] == [esperado]
    assert any(l.estilo == "nota" and "sem preço" in l.celulas[0] for l in t.linhas)


def test_tabela_grande_continua_sem_perder_nem_repetir_linha(obra):
    f = pr.nova_prancha(obra.p, "A4")
    partes = por(obra, ["materiais"], f.id)
    assert len(partes) > 1 and partes[1].continua == partes[0].id
    planos = tabela_folha.Planos(obra.p, obra.cat, None, medir)
    fim = 0
    for j in partes:
        assert planos.inicio(j) == fim
        fim = tabela_folha.ate_onde(planos.plano(j.tabela, j.w), fim, j.h)[0]
    assert fim == len(planos.fonte.tabela("materiais").linhas)
    for x in obra.p.pranchas:
        assert not fl.compor(obra.p, obra.cat, x.id, medir).avisos


def test_inserir_nao_cobre_janela_nem_carimbo(obra):
    feitas = por(obra, [c for c, _ in tabelas.disponiveis(obra.p) if c != "demanda"])
    assert len(feitas) >= 11
    for x in obra.p.pranchas:
        f = fl.compor(obra.p, obra.cat, x.id, medir)
        assert not [a for a in f.avisos if a.codigo in ("fora-da-margem", "tabela-cortada")]
        js = pr.janelas_de(obra.p, x.id)
        for k, a in enumerate(js):
            for b in js[k + 1:]:
                assert not fl._sobrepoe((a.x, a.y, a.w, a.h), (b.x, b.y, b.w, b.h))


def test_prancha_ocupada_manda_a_tabela_para_outra(obra):
    cheia = pr.nova_prancha(obra.p)
    pr.janela_de_planta(obra.p, cheia.id, obra.p.pavimento_ativo, reserva_inferior=80)
    j, = por(obra, ["simbologia"], cheia.id)
    assert j.prancha != cheia.id and len(obra.p.pranchas) == 2


def test_tabela_cortada_avisa_e_continuar_resolve(obra):
    j, = por(obra, ["materiais"])
    pr.alterar_janela(obra.p, j.id, h=60)
    assert [a.codigo for a in fl.compor(obra.p, obra.cat, j.prancha, medir).avisos] == ["tabela-cortada"]
    resto = tabela_folha.colocar(obra.p, obra.cat, None, medir, j.prancha, ["materiais"], nova, j.id)
    assert pr.janela(obra.p, resto[0]).continua == j.id
    assert "tabela-cortada" not in [a.codigo for a in fl.compor(obra.p, obra.cat, j.prancha, medir).avisos]


def test_excluir_uma_parte_religa_a_seguinte(obra):
    f = pr.nova_prancha(obra.p, "A5")
    a, b = (pr.nova_tabela(obra.p, f.id, "materiais", (10, 10, 120, 40)) for _ in range(2))
    c = pr.nova_tabela(obra.p, nova(obra.p), "materiais", (10, 10, 120, 40), b.id)
    b.continua = a.id
    pr.excluir_janela(obra.p, b.id)
    assert c.continua == a.id
    pr.excluir(obra.p, a.prancha)
    assert c.continua == ""


def test_coluna_estreita_quebra_o_texto_sem_perder_letra(obra):
    t = tabelas.Fonte(obra.p, obra.cat).tabela("cargas:QD-1")
    plano = tabela_folha.planejar(t, 60.0, medir)
    itens, fim, _ = tabela_folha.desenhar(plano, 0, 0, 0, 5000)
    assert fim == len(t.linhas) and sum(plano.larguras) == pytest.approx(60)
    escrito = "".join(i.texto for i in itens if isinstance(i, Texto)).replace(" ", "")
    assert "Iluminação" in escrito and all(medir(i.texto, i.altura, i.negrito) <= i.w + 0.6 for i in itens
                                           if isinstance(i, Texto) and i.altura < 3 and len(i.texto) > 1)


def test_renomear_o_quadro_leva_a_tabela_junto_e_o_arquivo_guarda(obra, tmp_path):
    j, = por(obra, ["cargas:QD-1"])
    q = next(e for e in obra.p.elementos if e.tipo == "quadro")
    op.alterar_params(obra.p, obra.cat, [q.id], {"nome_qd": "QDL"})
    assert j.tabela == "cargas:QDL"
    ebim.salvar(obra.p, tmp_path / "a.ebim")
    lido = ebim.abrir(tmp_path / "a.ebim")
    assert pr.janela(lido, j.id) == j and "QUADRO DE CARGAS – QDL" in textos(fl.compor(lido, obra.cat, j.prancha, medir))


def test_tabela_nao_muda_o_numero_da_vista_e_aparece_no_carimbo(obra):
    j, = por(obra, ["simbologia"])
    v = pr.janela_de_planta(obra.p, j.prancha, obra.p.pavimento_ativo)
    assert pr.numero(obra.p, v) == 1
    assert "SIMBOLOGIA; PLANTA" in textos(fl.compor(obra.p, obra.cat, j.prancha, medir))


def test_janela_de_tabelas_insere_e_desfaz_de_uma_vez(janela, qapp):              # noqa: F811
    o = Obra(janela.doc.projeto, janela.catalogo)
    casa(o)
    janela.atualizar_tudo()
    assert "Tabelas" in janela.faixa.abas()
    d = tabelas_ui.DialogoTabelas(janela, "simbologia")
    assert d.marcadas() == ["simbologia"] and d.previa.folhas
    d._marcar(Qt.Checked)
    assert "demanda" not in d.marcadas()
    feitas = d.inserir_marcadas()
    assert feitas and janela.prancha_ativa and not d.marcadas()
    assert janela.painel_prancha.campos["tabela"].currentData() == "cargas:QD-1"
    janela.pranchas.enquadrar_janela()
    assert not janela.vista_prancha.enquadrando
    janela.executar_comando("desfazer")
    assert not janela.doc.projeto.janelas and not janela.doc.projeto.pranchas


def test_prancha_acompanha_o_projeto(janela, qapp):                               # noqa: F811
    o = Obra(janela.doc.projeto, janela.catalogo)
    casa(o)
    janela.atualizar_tudo()
    tabelas_ui.colocar(janela, tabelas_ui.NOVA, ["cargas:QD-1"])
    assert "9500" in textos(janela.vista_prancha.folha())
    luz = next(e for e in janela.doc.projeto.elementos if e.tipo == "luz_teto")
    janela.aplicar("x", lambda p: op.alterar_params(p, janela.catalogo, [luz.id], {"potencia": 700}))
    assert "9600" in textos(janela.vista_prancha.folha())


def test_passos_do_assistente_tem_comando_na_aba(janela, qapp):                  # noqa: F811
    from eletricabim.interface import assistente
    textos = {n: {b.defaultAction().text() for b in janela.faixa._botoes(janela.faixa.widget(i))}
              for i, n in enumerate(janela.faixa.abas())}
    assert "Conferir quadro de cargas e unifilar" in textos["Circuitos"] and "Levantar materiais" in textos["Materiais"]
    janela.assistente.fazer_passo("materiais")
    assert "materiais" in janela.assistente.marcados and not janela.doca_materiais.isHidden()
    assert all(x.aba in textos for x in assistente.PASSOS if x.aba)
