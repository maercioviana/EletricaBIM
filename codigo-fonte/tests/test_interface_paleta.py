# SPDX-License-Identifier: GPL-3.0-or-later
"""A paleta na tela: lançar, buscar, grupos, favoritos, recentes e itens salvos."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from eletricabim.interface import paleta as tela
from eletricabim.interface.janela import JanelaPrincipal
from test_interface import clicar, comando, janela                             # noqa: F401 (fixture)


def itens(j):
    return {i.id: i for aba in j.paleta.abas() for _, grupo in j.paleta.grupos(aba) for i in grupo}


def ident(j, nome):
    (i,) = [i for i in itens(j).values() if i.nome == nome]
    return i.id


def pronto(qapp):
    qapp.processEvents()
    qapp.processEvents()


def test_abas_da_paleta_sao_as_do_catalogo(janela):                              # noqa: F811
    assert janela.paletas.abas() == janela.catalogo.categorias


def test_cada_item_de_fabrica_lanca_o_tipo_com_as_opcoes_dele(janela, qapp):     # noqa: F811
    todos = itens(janela)
    assert len(todos) == 85
    for k, (chave, item) in enumerate(todos.items()):
        janela.paletas.clicar(chave)
        ferramenta = janela.vista.ferramenta
        assert type(ferramenta).__name__ == "LancarElemento", item.nome
        assert ferramenta.tipo == item.tipo
        assert all(ferramenta.params[a] == v for a, v in item.params.items()), item.nome
        ferramenta.ponto((1.0 + (k % 10) * 0.7, 1.0 + (k // 10) * 0.7))
        feito = janela.doc.projeto.elementos[-1]
        assert feito.tipo == item.tipo and all(feito.params[a] == v for a, v in item.params.items()
                                               if a != "altura" or item.tipo != "caixa_passagem"), item.nome
    pronto(qapp)
    janela.vista.repaint()


def test_clique_do_mouse_num_item_lanca(janela, qapp):                           # noqa: F811
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    chave = ident(janela, "Tomada dupla 10 A")
    grade, linha = janela.paletas.achar(chave)
    QTest.mouseClick(grade.viewport(), Qt.LeftButton, Qt.NoModifier,
                     grade.visualItemRect(grade.item(linha)).center())
    pronto(qapp)
    assert janela.vista.ferramenta.params["postos"] == 2
    clicar(janela, 2.0, 2.0)
    assert janela.doc.projeto.elementos[-1].params["postos"] == 2


def test_grades_mostram_todos_os_itens_sem_barra_propria(janela, qapp):          # noqa: F811
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    for grade in janela.paletas.grades_da_aba():
        ultimo = grade.visualItemRect(grade.item(grade.count() - 1))
        assert ultimo.bottom() <= grade.height() and ultimo.top() >= 0


def test_busca_mostra_resultados_de_todas_as_abas_lanca_e_o_esc_volta(janela, qapp):  # noqa: F811
    janela.paletas.abrir_aba("Solar")
    janela.paletas.busca.setText("chuveiro")
    pronto(qapp)
    assert janela.paletas.itens_visiveis() == [ident(janela, "Chuveiro")]
    QTest.keyClick(janela.paletas.busca, Qt.Key_Return)
    assert janela.vista.ferramenta.tipo == "ponto_forca"
    janela.paletas.busca.setFocus()
    QTest.keyClick(janela.paletas.busca, Qt.Key_Escape)
    assert janela.paletas.busca.text() == "" and ident(janela, "Chuveiro") not in janela.paletas.itens_visiveis()


@pytest.mark.parametrize("texto", ["xyzzy", "((", "   "])
def test_busca_sem_resultado_nao_quebra(janela, qapp, texto):                    # noqa: F811
    janela.paletas.busca.setText(texto)
    pronto(qapp)
    if texto.strip():
        assert janela.paletas.itens_visiveis() == [] and janela.paletas.vazio.isVisibleTo(janela.paletas)
    else:
        assert janela.paletas.itens_visiveis()
    QTest.keyClick(janela.paletas.busca, Qt.Key_Return)


def test_favorito_vai_para_o_alto_de_todas_as_abas_e_persiste(janela, qapp, tmp_path):  # noqa: F811
    chave = ident(janela, "Chuveiro")
    janela.paletas.alternar_favorito(chave)
    for aba in ("Tomadas", "Dados"):
        janela.paletas.abrir_aba(aba)
        pronto(qapp)
        assert janela.paletas.titulos_da_aba()[0] == "Favoritos"
        assert janela.paletas.itens_visiveis()[0] == chave
    outra = JanelaPrincipal(pasta_dados=janela.pasta_dados, pasta_local=tmp_path / "local2")
    assert [i.id for i in outra.paleta.favoritos()] == [chave]
    outra.fechar_sessao()
    janela.paletas.alternar_favorito(chave)
    pronto(qapp)
    assert "Favoritos" not in janela.paletas.titulos_da_aba()


def test_recentes_aparecem_depois_de_usar(janela, qapp):                         # noqa: F811
    janela.paletas.abrir_aba("Iluminação")
    pronto(qapp)
    assert "Recentes" not in janela.paletas.titulos_da_aba()
    janela.paletas.clicar(ident(janela, "Spot embutido"))
    pronto(qapp)
    janela.paletas.abrir_aba("Dados")                  # os recentes entram quando a vista muda
    janela.paletas.abrir_aba("Iluminação")
    pronto(qapp)
    assert janela.paletas.titulos_da_aba()[0] == "Recentes"
    assert janela.paletas.itens_visiveis()[0] == ident(janela, "Spot embutido")
    assert janela.paletas.abas()[janela.paletas.guias.currentIndex()] == "Iluminação"


def test_grupo_fecha_abre_e_continua_fechado_depois_de_atualizar(janela, qapp):  # noqa: F811
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    chave = ident(janela, "Geladeira")
    assert chave in janela.paletas.itens_visiveis()
    janela.paletas.alternar_grupo("Tomadas", "Aparelhos")
    pronto(qapp)
    assert chave not in janela.paletas.itens_visiveis()
    janela.paletas.atualizar()
    pronto(qapp)
    assert chave not in janela.paletas.itens_visiveis()
    janela.paletas.alternar_grupo("Tomadas", "Aparelhos")
    pronto(qapp)
    assert chave in janela.paletas.itens_visiveis()


def test_dica_traz_descricao_e_pecas(janela):                                    # noqa: F811
    dica = janela.paletas.dica(ident(janela, "Tomada com USB"))
    assert "Tomada com USB" in dica and "USB" in dica and "Caixa de embutir 4x2" in dica


def test_selo_distingue_variacoes_com_o_mesmo_simbolo(janela):                   # noqa: F811
    todos = itens(janela)
    nomes = ("Tomada simples 10 A", "Tomada dupla 10 A", "Tomada simples 20 A", "Chuveiro", "Cooktop",
             "Geladeira", "Interruptor simples 1 tecla", "Interruptor paralelo 1 tecla", "Dimmer")
    desenhos = [(janela.catalogo[todos[ident(janela, n)].tipo]["simbolo"], tela.selo(todos[ident(janela, n)]))
                for n in nomes]                                  # símbolo igual pede selo diferente
    assert len(set(desenhos)) == len(desenhos), desenhos


def test_salvar_o_ponto_selecionado_como_item_e_remover(janela, qapp, tmp_path):  # noqa: F811
    janela.paletas.clicar(ident(janela, "Tomada média dupla"))
    clicar(janela, 2.0, 2.0)
    comando(janela, "esc")
    e = janela.doc.projeto.elementos[-1]
    janela.doc.executar("a", lambda p: setattr(p.elemento(e.id), "params",
                                               dict(p.elemento(e.id).params, altura=1.2, circuito="C7")))
    janela.vista.selecionar([e.id])
    pronto(qapp)
    pedidos = []
    janela.perguntar_nome_item = lambda sugestao: pedidos.append(sugestao) or "Bancada"
    botao = janela.propriedades.campos["salvar_item"]
    assert isinstance(botao, QPushButton)
    botao.click()
    pronto(qapp)
    chave = ident(janela, "Bancada")
    assert pedidos and janela.paleta.item(chave).params["altura"] == 1.2
    assert "circuito" not in janela.paleta.item(chave).params
    janela.paletas.abrir_aba("Tomadas")
    pronto(qapp)
    assert "Meus itens" in janela.paletas.titulos_da_aba() and chave in janela.paletas.itens_visiveis()
    outra = JanelaPrincipal(pasta_dados=janela.pasta_dados, pasta_local=tmp_path / "local2")
    assert outra.paleta.item(chave) is not None
    outra.fechar_sessao()
    janela.paletas.remover(chave)
    pronto(qapp)
    assert janela.paleta.item(chave) is None and chave not in janela.paletas.itens_visiveis()


def test_cancelar_o_nome_nao_salva(janela, qapp):                                # noqa: F811
    janela.paletas.clicar(ident(janela, "Chuveiro"))
    clicar(janela, 2.0, 2.0)
    comando(janela, "esc")
    janela.vista.selecionar([janela.doc.projeto.elementos[-1].id])
    pronto(qapp)
    janela.perguntar_nome_item = lambda sugestao: None
    antes = len(itens(janela))
    janela.propriedades.campos["salvar_item"].click()
    pronto(qapp)
    assert len(itens(janela)) == antes


def test_arquivo_danificado_avisa_funciona_e_nao_e_sobrescrito(qapp, tmp_path):
    (tmp_path / "dados").mkdir()
    arquivo = tmp_path / "dados" / "paleta.json"
    arquivo.write_text("{", encoding="utf-8")
    j = JanelaPrincipal(pasta_dados=tmp_path / "dados", pasta_local=tmp_path / "local")
    assert any("paleta" in a.lower() for a in j.avisos_iniciais)
    erros = []
    j.mostrar_erro = erros.append
    chave = ident(j, "Chuveiro")
    j.paletas.clicar(chave)                                    # usar continua funcionando, sem janela de erro
    assert j.vista.ferramenta.tipo == "ponto_forca" and erros == []
    j.paletas.alternar_favorito(chave)
    assert len(erros) == 1 and "não foi grava" in erros[0] and j.paleta.favoritos() == []
    assert arquivo.read_text(encoding="utf-8") == "{"
    j.fechar_sessao()


def test_botoes_da_faixa_eletrica_abrem_a_aba_certa(janela, qapp):               # noqa: F811
    from PySide6.QtWidgets import QToolButton
    janela.paletas.busca.setText("tomada")
    pagina = janela.faixa.widget(janela.faixa.abas().index("Elétrica"))
    (b,) = [b for b in pagina.findChildren(QToolButton) if b.text() == "Comandos"]
    b.click()
    pronto(qapp)
    assert janela.paletas.busca.text() == ""
    assert janela.paletas.abas()[janela.paletas.guias.currentIndex()] == "Comandos"


def test_so_a_aba_aberta_e_montada_e_a_dica_so_ao_passar_o_mouse(janela, qapp, monkeypatch):  # noqa: F811
    from eletricabim.materiais import pontos
    contagem = []
    original = pontos.levantar
    monkeypatch.setattr(pontos, "levantar", lambda *a, **k: contagem.append(1) or original(*a, **k))
    janela.paletas.abrir_aba("Tomadas")
    janela.paletas.atualizar()
    pronto(qapp)
    assert contagem == []                                      # nenhuma dica calculada só por montar
    assert janela.paletas.abas_montadas() == ["Tomadas"]
    janela.paletas.abrir_aba("Dados")
    pronto(qapp)
    assert sorted(janela.paletas.abas_montadas()) == ["Dados", "Tomadas"]
    from PySide6.QtCore import QEvent
    from PySide6.QtGui import QHelpEvent
    grade = janela.paletas.grades_da_aba()[-1]
    centro = grade.visualItemRect(grade.item(0)).center()
    qapp.sendEvent(grade.viewport(), QHelpEvent(QEvent.ToolTip, centro, grade.viewport().mapToGlobal(centro)))
    assert len(contagem) == 1
