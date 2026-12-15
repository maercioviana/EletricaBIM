# SPDX-License-Identifier: GPL-3.0-or-later
"""«Dividir caixa» na tela: o programa pede, a pessoa clica o lugar e marca os eletrodutos."""
from PySide6.QtCore import Qt

from eletricabim.interface import dividir_ui, ferramentas
from eletricabim.modelo import dividir_caixa as dc
from eletricabim.modelo import vagas
from test_interface import clicar, comando, janela                             # noqa: F401 (fixture)
from test_interface_pranchas import passos, pronto


def montar(janela, qapp, lancar=True):                                            # noqa: F811
    from obra import Obra
    luz = []

    def fn(p):
        o = Obra(p, janela.catalogo)
        o.sala(0, 0, 4, 4)
        o.quadro(0.2, 2.0, fases="Trifásico")
        luz.append(o.lancar("luz_teto", 2, 2, "C1").id)
        for k in range(2, 9):
            o.lancar("tomada", 0.4 * k, 3.8, f"C{k}")
    janela.doc.executar("cena", fn)
    if lancar:
        comando(janela, "lancareletrodutos")
    pronto(qapp)
    return luz[0]


def test_depois_de_lancar_o_programa_destaca_a_cheia_e_pede_o_lugar(janela, qapp):  # noqa: F811
    luz = montar(janela, qapp)
    f = janela.vista.ferramenta
    assert isinstance(f, ferramentas.DividirCaixa) and f.caixa == luz and janela.vista.selecao == [luz]
    texto = janela.mensagem.text()
    assert luz in texto and "clique onde quer a caixa nova" in texto.lower() and "Esc" in texto


def test_na_hora_de_clicar_a_planta_fica_grande_e_a_caixa_a_vista(janela, qapp):  # noqa: F811
    janela.resize(1366, 690)
    janela.vista.centralizar((40.0, 40.0), 90.0)                  # a caixa fora da tela
    luz = montar(janela, qapp)
    assert not janela.doca_avisos.isVisible() and janela.vista.height() >= 300
    e = janela.doc.projeto.elemento(luz)
    q = janela.vista.para_tela((e.x, e.y))
    assert janela.vista.rect().adjusted(40, 40, -40, -40).contains(q.toPoint())
    assert "painel Avisos" in janela.mensagem.text()
    janela.mostrar_avisos()                                        # continuam lá para quem quiser ler
    pronto(qapp)
    assert any("Dividir caixa" in janela.avisos.lista.item(i).text() for i in range(janela.avisos.lista.count()))


def test_clicar_marcar_e_confirmar(janela, qapp):                                 # noqa: F811
    luz = montar(janela, qapp)
    vistos = []

    def escolher(caixa, onde):
        lista = dc.ligacoes(janela.doc.projeto, janela.catalogo, caixa)
        vistos.append((caixa, onde))
        return [x.duto for x in lista][:4]
    janela.perguntar_divisao = escolher
    antes, n_antes = passos(janela), len(janela.doc.projeto.elementos)
    clicar(janela, 2.0, 3.0)
    pronto(qapp)
    assert vistos[0][0] == luz and len(janela.doc.projeto.elementos) == n_antes + 1 and passos(janela) == antes + 1
    nova = janela.doc.projeto.elementos[-1]
    n = vagas.entradas(janela.doc.projeto)
    assert f"{n[nova.id]}" in janela.mensagem.text() and nova.id in janela.mensagem.text()
    if dc.cheias(janela.doc.projeto, janela.catalogo):            # ainda sobrou cheia: oferece a próxima
        assert isinstance(janela.vista.ferramenta, ferramentas.DividirCaixa)
    else:
        assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar)
    comando(janela, "desfazer")
    assert len(janela.doc.projeto.elementos) == n_antes


def test_cancelar_a_lista_nao_muda_nada_e_esc_encerra(janela, qapp):              # noqa: F811
    montar(janela, qapp)
    janela.perguntar_divisao = lambda *a: None
    antes = janela.doc.projeto.para_dict()
    clicar(janela, 2.0, 3.0)
    assert janela.doc.projeto.para_dict() == antes and isinstance(janela.vista.ferramenta, ferramentas.DividirCaixa)
    comando(janela, "esc")
    assert isinstance(janela.vista.ferramenta, ferramentas.Selecionar) and janela.doc.projeto.para_dict() == antes


def test_recusa_vira_mensagem_e_a_ferramenta_continua(janela, qapp):              # noqa: F811
    montar(janela, qapp)
    janela.perguntar_divisao = lambda *a: []
    janela.mensagem.setText("")
    clicar(janela, 2.0, 3.0)
    assert "ao menos um" in janela.mensagem.text()
    assert isinstance(janela.vista.ferramenta, ferramentas.DividirCaixa)


def test_o_comando_vale_para_a_caixa_selecionada(janela, qapp):                   # noqa: F811
    luz = montar(janela, qapp)
    comando(janela, "esc")
    janela.vista.selecionar([])
    comando(janela, "dividircaixa")                              # sem seleção: a mais cheia
    assert janela.vista.ferramenta.caixa == luz
    comando(janela, "esc")
    janela.doc.executar("limite", lambda p: p.eletrica.__setitem__("max_eletrodutos_caixa", 16))
    janela.vista.selecionar([])
    comando(janela, "dividircaixa")
    assert "Selecione" in janela.mensagem.text()
    janela.vista.selecionar([next(e.id for e in janela.doc.projeto.elementos if e.tipo == "tomada")])
    comando(janela, "dividircaixa")
    assert "teto" in janela.mensagem.text() and not isinstance(janela.vista.ferramenta, ferramentas.DividirCaixa)
    janela.vista.selecionar([luz])
    comando(janela, "dividircaixa")
    assert janela.vista.ferramenta.caixa == luz


def test_a_lista_conta_ao_vivo(janela, qapp):                                     # noqa: F811
    luz = montar(janela, qapp, lancar=True)
    d = dividir_ui.DialogoDividir(janela, luz)
    lista = dc.ligacoes(janela.doc.projeto, janela.catalogo, luz)
    assert d.lista.count() == len(lista) and d.marcados() == []
    assert not d.confirmar.isEnabled()
    for i in range(3):
        d.lista.item(i).setCheckState(Qt.Checked)
    previsto = dc.previsao(janela.doc.projeto, janela.catalogo, luz, d.marcados())
    assert len(d.marcados()) == 3 and d.confirmar.isEnabled()
    assert f"Na caixa atual: {previsto.na_cheia} (limite 6)" in d.contagem.text()
    assert f"Na caixa nova: {previsto.na_nova}" in d.contagem.text()
    for nome in previsto.ligacoes:
        assert nome in d.contagem.text()
    d.resize(640, 480)
    d.show()
    pronto(qapp)
    assert d.height() <= 690 and d.confirmar.isVisible()
    d.close()
    d.deleteLater()
