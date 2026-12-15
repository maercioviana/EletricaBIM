# SPDX-License-Identifier: GPL-3.0-or-later
"""Os avisos do lançamento ficam à vista no painel Avisos até o projeto mudar."""
from test_interface import comando, janela                                     # noqa: F401 (fixture)
from test_interface_pranchas import pronto


def itens(j):
    return [j.avisos.lista.item(i).text() for i in range(j.avisos.lista.count())]


def montar(janela, qapp):                                                         # noqa: F811
    from obra import Obra

    def fn(p):
        o = Obra(p, janela.catalogo)
        o.sala(0, 0, 4, 4)
        o.quadro(0.2, 2.0)
        o.lancar("tomada", 2.0, 3.8, "C1")
    janela.doc.executar("cena", fn)
    comando(janela, "lancareletrodutos")
    pronto(qapp)


def test_o_painel_abre_com_os_avisos_do_lancamento(janela, qapp):                 # noqa: F811
    montar(janela, qapp)
    assert janela.doca_avisos.isVisible()
    (do_lancamento,) = [t for t in itens(janela) if "Lançamento:" in t]
    assert "sem caminho a partir do quadro" in do_lancamento
    assert janela.mensagem.text().endswith("1 aviso(s): veja o painel Avisos.")             # curta, sem corte
    linha = itens(janela).index(do_lancamento)
    janela.avisos.ir_para(linha)
    assert [janela.doc.projeto.elemento(i).tipo for i in janela.vista.selecao] == ["tomada"]


def test_somem_quando_o_projeto_muda_e_voltam_com_desfazer(janela, qapp):         # noqa: F811
    montar(janela, qapp)
    janela.doc.executar("x", lambda p: setattr(p, "nome", "outro"))
    janela.mostrar_avisos()
    pronto(qapp)
    assert not [t for t in itens(janela) if "Lançamento:" in t]
    janela.doc.desfazer()
    janela.mostrar_avisos()
    assert [t for t in itens(janela) if "Lançamento:" in t]


def test_projeto_novo_nao_herda_os_avisos(janela, qapp):                          # noqa: F811
    montar(janela, qapp)
    janela.novo()
    janela.mostrar_avisos()
    pronto(qapp)
    assert not [t for t in itens(janela) if "Lançamento:" in t]


def test_o_painel_nao_repete_o_que_o_lancamento_ja_disse(janela, qapp):           # noqa: F811
    montar(janela, qapp)
    tomada = next(e.id for e in janela.doc.projeto.elementos if e.tipo == "tomada")
    sobre_ela = [t for t in itens(janela) if f"({tomada})" in t]
    assert len(sobre_ela) == 1 and "Lançamento:" in sobre_ela[0], sobre_ela
