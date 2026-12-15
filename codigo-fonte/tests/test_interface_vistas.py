# SPDX-License-Identifier: GPL-3.0-or-later
"""Vistas na tela: abas, navegador, propriedades e colocação nas pranchas."""
import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from eletricabim.modelo import operacoes as op
from eletricabim.modelo import pranchas as pr
from eletricabim.modelo import vistas
from eletricabim.modelo.projeto import Projeto
from test_interface import comando, janela, sala                               # noqa: F401 (fixture)
from test_interface_pranchas import digitar as _digitar_prancha                 # noqa: F401
from test_interface_pranchas import itens_do_navegador, passos, pronto


def vs(j):
    return j.doc.projeto.vistas


def vista(j, ident):
    return vistas.vista(j.doc.projeto, ident)


def abas(j):
    return [(j.abas_vista.tabText(i), j.abas_vista.tabData(i)) for i in range(j.abas_vista.count())]


def campos(j):
    return j.painel_vista.campos


def digitar(j, chave, texto):
    w = campos(j)[chave]
    w.setText(texto)
    w.editingFinished.emit()


def escolher(j, chave, texto, painel=None):
    w = (painel or j.painel_vista).campos[chave]
    i = w.findText(texto)
    assert i >= 0, (chave, texto, [w.itemText(n) for n in range(w.count())])
    w.setCurrentIndex(i)
    w.activated.emit(i)


def marcar(j, chave, sim):
    w = campos(j)[chave]
    if w.isChecked() != sim:
        w.click()


def criar_iso(janela, qapp):                                                      # noqa: F811
    sala(janela)
    ident = janela.vistas.nova_isometrica()
    pronto(qapp)
    return ident


def test_criar_isometrico_abre_a_aba_e_mostra_o_desenho(janela, qapp):            # noqa: F811
    assert janela.tela == "planta"
    ident = criar_iso(janela, qapp)
    assert janela.tela == "vista" and janela.vista_aberta == ident and janela.prancha_ativa is None
    assert janela.pilha.currentWidget() is janela.vista_desenho
    assert janela.pilha_propriedades.currentWidget() is janela.painel_vista
    assert abas(janela)[-1] == ("Isométrico – Térreo", ("vista", ident))
    assert janela.abas_vista.tabData(janela.abas_vista.currentIndex()) == ("vista", ident)
    assert not janela.controle_planta.isVisible() and not janela.barra_opcoes.isVisible()
    folha = janela.vista_desenho.folha()
    assert folha.largura > 100 and len(folha.itens) > 0 and not janela.vista_desenho.grab().isNull()
    assert "vista" in janela.mensagem.text().lower()


def test_fechar_a_aba_e_reabrir_pelo_navegador(janela, qapp):                     # noqa: F811
    ident = criar_iso(janela, qapp)
    from PySide6.QtWidgets import QTabBar
    botao = janela.abas_vista.tabButton(janela.abas_vista.count() - 1, QTabBar.RightSide)
    assert botao is not None and janela.abas_vista.tabButton(0, QTabBar.RightSide) is None
    botao.click()
    pronto(qapp)
    assert janela.tela == "planta" and len(abas(janela)) == 1 and vs(janela)       # a vista continua no projeto
    item = next(i for i in itens_do_navegador(janela) if i.data(0, Qt.UserRole) == ("vista", ident))
    assert item.parent().text(0) == "Isométricos" and item.parent().parent().text(0) == "Vistas"
    janela.navegador._clicou(item, 0)
    pronto(qapp)
    assert janela.vista_aberta == ident and len(abas(janela)) == 2


def test_abas_trocam_entre_planta_prancha_e_vista(janela, qapp):                  # noqa: F811
    v = criar_iso(janela, qapp)
    folha = janela.pranchas.nova()
    assert janela.tela == "prancha" and janela.vista_aberta is None
    planta_ = janela.vistas.nova_planta()
    assert [a[1][0] for a in abas(janela)] == ["pavimento", "prancha", "vista", "vista"]
    for i, esperado in ((0, ("planta", None)), (1, ("prancha", folha)), (2, ("vista", v)), (3, ("vista", planta_))):
        janela.abas_vista.setCurrentIndex(i)
        pronto(qapp)
        assert janela.tela == esperado[0]
        assert (janela.prancha_ativa or janela.vista_aberta) == esperado[1]


def test_painel_do_isometrico_muda_a_vista(janela, qapp):                         # noqa: F811
    ident = criar_iso(janela, qapp)
    escolher(janela, "canto", "Nordeste")
    assert vistas.opcao(vista(janela, ident), "giro") == 45.0
    digitar(janela, "giro", "10,5")
    assert vistas.opcao(vista(janela, ident), "giro") == 10.5
    assert campos(janela)["canto"].currentText() == "Outro ângulo"
    escolher(janela, "paredes", "Inteiras")
    assert not campos(janela)["corte"].isEnabled()
    escolher(janela, "paredes", "Cortadas")
    digitar(janela, "corte", "0,8")
    escolher(janela, "ocultas", "Escondida")
    marcar(janela, "nomes", True)
    marcar(janela, "hastes", False)
    escolher(janela, "disciplina", "Dados")
    escolher(janela, "detalhe", "alto")
    marcar(janela, "camada:Paredes", False)
    digitar(janela, "titulo", "Meu isométrico")
    digitar(janela, "nome", "Iso 1")
    v = vista(janela, ident)
    assert (vistas.opcao(v, "paredes"), vistas.opcao(v, "corte"), vistas.opcao(v, "ocultas"), vistas.opcao(v, "nomes"),
            vistas.opcao(v, "hastes")) == ("cortadas", 0.8, "escondida", True, False)
    assert (v.disciplina, v.detalhe, v.camadas, v.titulo, v.nome) == \
           ("dados", "alto", {"Paredes": False}, "Meu isométrico", "Iso 1")
    assert abas(janela)[-1][0] == "Iso 1"
    janela.doc.executar("pav", lambda p: op.novo_pavimento(p, "Superior", 3.0))
    pronto(qapp)
    escolher(janela, "pav", "Todos")
    assert vista(janela, ident).pav == ""
    escolher(janela, "pav", "Superior")
    assert janela.doc.projeto.pavimento(vista(janela, ident).pav).nome == "Superior"


def test_painel_da_planta_nao_tem_opcoes_do_isometrico(janela, qapp):             # noqa: F811
    sala(janela)
    janela.vistas.nova_planta()
    assert not {"canto", "giro", "paredes", "corte", "ocultas", "hastes"} & set(campos(janela))
    assert campos(janela)["pav"].findText("Todos") < 0


@pytest.mark.parametrize("chave, texto", [("giro", "norte"), ("giro", ""), ("corte", "0"), ("corte", "900"),
                                          ("corte", "nan"), ("nome", "  ")])
def test_valor_absurdo_avisa_e_volta(janela, qapp, chave, texto):                 # noqa: F811
    ident = criar_iso(janela, qapp)
    antes = janela.doc.projeto.para_dict()
    janela.mensagem.setText("")
    digitar(janela, chave, texto)
    pronto(qapp)
    assert janela.doc.projeto.para_dict() == antes and janela.mensagem.text()
    assert vista(janela, ident)


def test_duplicar_renomear_e_excluir_em_uso(janela, qapp):                        # noqa: F811
    ident = criar_iso(janela, qapp)
    copia = janela.vistas.duplicar()
    assert janela.vista_aberta == copia and len(vs(janela)) == 2
    assert janela.vistas.renomear("Detalhe da cozinha")
    assert vista(janela, copia).nome == "Detalhe da cozinha"
    janela.vistas.colocar("nova", ident)
    janela.vistas.colocar("nova", ident)
    perguntas = []
    janela.perguntar_confirmacao = lambda t, texto: perguntas.append(texto) or False
    janela.vistas.excluir(ident)
    assert len(vs(janela)) == 2 and "Prancha 01" in perguntas[0] and "Prancha 02" in perguntas[0]
    antes = janela.doc.projeto.para_dict()
    janela.perguntar_confirmacao = lambda *a: True
    janela.vistas.abrir(ident)
    janela.vistas.excluir()
    assert [v.id for v in vs(janela)] == [copia] and janela.doc.projeto.janelas == []
    assert janela.tela == "planta" and ident not in janela.vistas_abertas
    comando(janela, "desfazer")
    assert janela.doc.projeto.para_dict() == antes
    for acao in (janela.vistas.duplicar, janela.vistas.excluir, janela.vistas.renomear, janela.vistas.colocar):
        janela.mensagem.setText("")
        acao()
        assert janela.mensagem.text()


def test_colocar_em_prancha_existente_nova_e_perguntando(janela, qapp):           # noqa: F811
    ident = criar_iso(janela, qapp)
    j1 = janela.vistas.colocar("nova")
    assert janela.tela == "prancha" and janela.vista_prancha.selecionada == j1
    primeira = janela.prancha_ativa
    janela.vistas.abrir(ident)
    janela.perguntar_prancha_destino = lambda: primeira
    j2 = janela.vistas.colocar()
    p = janela.doc.projeto
    assert [x.vista for x in p.janelas] == [ident, ident] and janela.vista_prancha.selecionada == j2
    um, dois = (pr.janela(p, k) for k in (j1, j2))
    assert dois.w < um.w and "fora-da-margem" not in [a.codigo for a in janela.vista_prancha.folha().avisos
                                                      if a.janela == j1]
    janela.vistas.abrir(ident)
    janela.perguntar_prancha_destino = lambda: None
    antes = passos(janela)
    assert janela.vistas.colocar() is None and passos(janela) == antes and janela.tela == "vista"


def test_colocar_numa_prancha_nova_e_um_passo_so(janela, qapp):                   # noqa: F811
    criar_iso(janela, qapp)
    antes = passos(janela)
    janela.vistas.colocar("nova")
    assert passos(janela) == antes + 1
    comando(janela, "desfazer")
    assert janela.doc.projeto.pranchas == [] and janela.doc.projeto.janelas == []


def test_inserir_na_prancha_aberta(janela, qapp):                                 # noqa: F811
    ident = criar_iso(janela, qapp)
    janela.pranchas.nova()
    janela.perguntar_vista = lambda: ident
    k = janela.vistas.inserir()
    assert pr.janela(janela.doc.projeto, k).vista == ident and janela.vista_prancha.selecionada == k
    janela.perguntar_vista = lambda: None
    assert janela.vistas.inserir() is None and len(janela.doc.projeto.janelas) == 1
    janela.pranchas.voltar_a_planta()
    janela.mensagem.setText("")
    assert janela.vistas.inserir(ident) is None and janela.mensagem.text()


def test_inserir_sem_vista_avisa(janela, qapp):                                   # noqa: F811
    janela.pranchas.nova()
    janela.mensagem.setText("")
    assert janela.vistas.inserir() is None and "vista" in janela.mensagem.text().lower()


def test_painel_da_janela_troca_a_vista_e_abre(janela, qapp):                     # noqa: F811
    iso = criar_iso(janela, qapp)
    planta_ = janela.vistas.nova_planta()
    janela.pranchas.nova()
    k = janela.vistas.inserir(iso)
    pronto(qapp)
    assert not {"disciplina", "detalhe", "titulo", "fundo", "pav"} & set(janela.painel_prancha.campos)
    escolher(janela, "vista", vista(janela, planta_).nome, janela.painel_prancha)
    assert pr.janela(janela.doc.projeto, k).vista == planta_
    janela.painel_prancha.campos["abrir_vista"].click()
    pronto(qapp)
    assert janela.vista_aberta == planta_


def test_a_vista_aberta_e_a_prancha_acompanham_o_projeto(janela, qapp):           # noqa: F811
    ident = criar_iso(janela, qapp)
    antes = janela.vista_desenho.folha().largura
    janela.doc.executar("parede", lambda p: op.nova_parede(p, p.pavimento_ativo, (8, 0), (12, 0)))
    assert janela.vista_desenho.folha().largura > antes
    janela.vistas.colocar("nova", ident)
    a = [i for i in janela.vista_prancha.folha().itens]
    janela.doc.executar("canto", lambda p: vistas.alterar(p, ident, opcoes={"giro": 45.0}))
    assert janela.vista_prancha.folha().itens != a


def test_desfazer_que_apaga_a_vista_aberta_e_excluir_o_pavimento(janela, qapp):   # noqa: F811
    criar_iso(janela, qapp)
    comando(janela, "desfazer")
    pronto(qapp)
    assert janela.tela == "planta" and janela.vistas_abertas == [] and vs(janela) == []
    comando(janela, "refazer")
    assert vs(janela) and janela.tela == "planta"
    outro = []
    janela.doc.executar("pav", lambda p: outro.append(op.novo_pavimento(p, "Superior", 3.0).id))
    janela.vistas.abrir(vs(janela)[0].id)
    janela.doc.executar("v", lambda p: vistas.alterar(p, p.vistas[0].id, pav=outro[0]))
    janela.doc.executar("del", lambda p: op.excluir_pavimento(p, outro[0]))
    pronto(qapp)
    assert janela.tela == "vista" and "Pavimento excluído" in [getattr(i, "texto", "")
                                                              for i in janela.vista_desenho.folha().itens]
    janela.vista_desenho.grab()
    assert "excluído" in janela.painel_vista.campos["pav"].currentText()


def test_comandos_da_planta_voltam_a_planta_e_apagar_nao_apaga(janela, qapp):     # noqa: F811
    criar_iso(janela, qapp)
    janela.vista.selecao = [janela.doc.projeto.paredes[0].id]
    paredes = len(janela.doc.projeto.paredes)
    janela.executar_comando("apagar")
    assert len(janela.doc.projeto.paredes) == paredes and janela.tela == "vista" and vs(janela)
    antes = janela.doc.projeto.para_dict()
    comando(janela, "3;3")
    assert janela.doc.projeto.para_dict() == antes and janela.mensagem.text()
    janela.executar_comando("enquadrar")
    assert janela.tela == "vista"
    janela.paletas.clicar(next(i for i in janela.paleta.grupos("Tomadas")[0][1]).id)
    assert janela.tela == "planta" and type(janela.vista.ferramenta).__name__ == "LancarElemento"


def test_abrir_outro_projeto_limpa_as_vistas_abertas(janela, qapp):               # noqa: F811
    criar_iso(janela, qapp)
    janela._trocar_documento(Projeto.novo())
    assert janela.tela == "planta" and janela.vistas_abertas == [] and len(abas(janela)) == 1


def escrever(janela, chave, texto):                                               # noqa: F811
    campo = janela.painel_vista.campos[chave]
    campo.setFocus()
    campo.selectAll()
    QTest.keyClicks(campo, texto)


@pytest.mark.parametrize("sair", ["planta", "prancha", "colocar", "salvar", "outra_vista", "fechar"])
def test_texto_digitado_na_vista_nao_se_perde(janela, qapp, tmp_path, sair):      # noqa: F811
    from eletricabim.arquivos import ebim
    ident = criar_iso(janela, qapp)
    outra = janela.vistas.nova_planta()
    folha = janela.pranchas.nova()
    janela.vistas.abrir(ident)
    pronto(qapp)
    escrever(janela, "titulo", "Guardado")
    if sair == "planta":
        janela.abas_vista.setCurrentIndex(0)
    elif sair == "prancha":
        janela.pranchas.ativar(folha)
    elif sair == "colocar":
        janela.vistas.colocar(folha)
    elif sair == "salvar":
        janela.doc.caminho = tmp_path / "a.ebim"
        janela.executar_comando("salvar")
        assert ebim.abrir(tmp_path / "a.ebim").vistas[0].titulo == "Guardado"
    elif sair == "outra_vista":
        janela.vistas.abrir(outra)
    else:
        janela.vistas.fechar()
    pronto(qapp)
    assert vista(janela, ident).titulo == "Guardado" and vista(janela, outra).titulo == ""


def test_aviso_de_pontos_escondidos_no_painel(janela, qapp):                      # noqa: F811
    ident = criar_iso(janela, qapp)
    janela.doc.executar("t", lambda p: op.novo_elemento(p, janela.catalogo, "tomada", p.pavimento_ativo, 4.0, 0.2, {}))
    janela.doc.executar("o", lambda p: vistas.alterar(p, ident, opcoes={"ocultas": "escondida", "paredes": "inteiras"}))
    pronto(qapp)
    assert "1 ponto" in janela.painel_vista.avisos.text()
