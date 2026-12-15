# SPDX-License-Identifier: GPL-3.0-or-later
"""Aba Materiais: lista, cadastro de peças, composições e regras do projeto."""
import openpyxl
import pytest

from eletricabim.interface import materiais_ui
from eletricabim.interface.janela import JanelaPrincipal
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro, Peca
from obra import Obra
from test_interface import janela                                                      # noqa: F401 (fixture)
from test_materiais_lista import casa


@pytest.fixture
def cena(janela, qapp):                                                                # noqa: F811
    janela.doc.executar("cena", lambda p: casa(Obra(p, janela.catalogo)))
    janela.erros, janela.perguntas = [], []
    janela.mostrar_erro = janela.erros.append
    janela.resposta = True
    janela.perguntar_confirmacao = lambda titulo, texto: janela.perguntas.append(texto) or janela.resposta
    qapp.processEvents()
    return janela


def abrir_lista(j, qapp):
    j.mostrar_materiais()
    qapp.processEvents()
    return j.materiais


def linhas(painel):
    t = painel.tabela
    return [[t.item(r, c).text() for c in range(t.columnCount())] for r in range(t.rowCount())]


def linha_de(painel, descricao):
    (n,) = [k for k, x in enumerate(linhas(painel)) if x[1] == descricao]
    return n


def editar(dialogo, ident, coluna, texto):
    t = dialogo.pecas
    (r,) = [r for r in range(t.rowCount()) if t.item(r, 0).text() == ident]
    t.item(r, materiais_ui.COLUNAS_CADASTRO.index(coluna)).setText(texto)


def test_a_faixa_tem_a_aba_materiais(cena):
    assert "Materiais" in cena.faixa.abas()


def test_painel_mostra_a_lista_com_rodape_parcial_e_avisos(cena, qapp):
    painel = abrir_lista(cena, qapp)
    assert painel.isVisible() and [painel.tabela.horizontalHeaderItem(c).text() for c in range(8)] == [
        "Grupo", "Peça", "Código", "Quantidade", "Unidade", "Origem", "Preço unitário", "Preço total"]
    assert len(linhas(painel)) == len(painel.lista.itens) > 20
    assert linhas(painel)[linha_de(painel, "Caixa de embutir 4x2")][3:6] == ["13", "un", "pontos"]
    nao = [x for x in linhas(painel) if x[5] == "não calculado"]
    assert nao and all(x[3] == "" for x in nao)
    assert "parcial" in painel.rodape.text() and "sem preço" in painel.rodape.text()
    assert "14 posições" in painel.avisos.toPlainText() and "NÃO VERIFICADA" in painel.avisos.toPlainText()


def test_painel_acompanha_o_desenho(cena, qapp):
    painel = abrir_lista(cena, qapp)
    cena.doc.executar("mais uma", lambda p: Obra(p, cena.catalogo).lancar("tomada", 4.0, 3.0, "C2"))
    assert linhas(painel)[linha_de(painel, "Caixa de embutir 4x2")][3] == "14"
    cena.doc.desfazer()
    assert linhas(painel)[linha_de(painel, "Caixa de embutir 4x2")][3] == "13"


def test_clicar_numa_linha_de_pontos_seleciona_na_planta(cena, qapp):
    painel = abrir_lista(cena, qapp)
    n = linha_de(painel, "Módulo de interruptor simples")
    painel.tabela.itemClicked.emit(painel.tabela.item(n, 1))
    qapp.processEvents()
    esperados = {e.id for e in cena.doc.projeto.elementos if e.tipo == "interruptor"}
    assert set(cena.vista.selecao) == esperados
    n = next(k for k, x in enumerate(linhas(painel)) if x[5] == "não calculado")
    painel.tabela.itemClicked.emit(painel.tabela.item(n, 1))
    qapp.processEvents()
    assert set(cena.vista.selecao) == esperados                 # linha sem pontos não mexe na seleção


def test_preco_digitado_vai_para_o_total_e_persiste(cena, qapp, tmp_path):
    painel = abrir_lista(cena, qapp)
    d = materiais_ui.DialogoCadastro(cena)
    editar(d, "caixa:4x2", "Preço", "12,50")
    editar(d, "caixa:4x2", "Código", "007")
    assert cena.erros == []
    x = linhas(painel)[linha_de(painel, "Caixa de embutir 4x2")]
    assert (x[2], x[6], x[7]) == ("007", "12,50", "162,50") and "162,50" in painel.rodape.text()
    outra = JanelaPrincipal(pasta_dados=cena.pasta_dados, pasta_local=tmp_path / "local2")
    assert (outra.cadastro.peca("caixa:4x2").preco, outra.cadastro.peca("caixa:4x2").codigo) == (12.5, "007")
    outra.fechar_sessao()


@pytest.mark.parametrize("texto", ["-3", "caro"])
def test_preco_invalido_avisa_e_nao_grava(cena, texto):
    d = materiais_ui.DialogoCadastro(cena)
    editar(d, "caixa:4x2", "Preço", texto)
    assert len(cena.erros) == 1 and "Preço" in cena.erros[0]
    assert cena.cadastro.peca("caixa:4x2").preco is None and not (cena.pasta_dados / "pecas.json").exists()
    t = d.pecas
    (r,) = [r for r in range(t.rowCount()) if t.item(r, 0).text() == "caixa:4x2"]
    assert t.item(r, materiais_ui.COLUNAS_CADASTRO.index("Preço")).text() == ""


def test_nova_peca_excluir_e_restaurar(cena):
    d = materiais_ui.DialogoCadastro(cena)
    cena.perguntar_nova_peca = lambda: Peca("minha", "Acessórios", "Minha peça", "un")
    d.nova()
    assert cena.cadastro.peca("minha") and not cena.erros
    d.nova()                                                       # identificador repetido
    assert len(cena.erros) == 1
    lista_regras = lista.config(cena.doc.projeto)["regras"] + [{"peca": "minha", "base": "circuito", "fator": 1}]
    cena.doc.executar("regra", lambda p: lista.definir_config(p, regras=lista_regras))
    d.selecionar_peca("minha")
    d.excluir()
    assert cena.cadastro.peca("minha") and "uso" in cena.erros[-1]
    cena.doc.desfazer()
    d.selecionar_peca("minha")
    d.excluir()
    assert cena.cadastro.peca("minha") is None
    editar(d, "caixa:4x2", "Descrição", "Outra")
    d.selecionar_peca("caixa:4x2")
    d.restaurar()
    assert cena.cadastro.peca("caixa:4x2").descricao == "Caixa de embutir 4x2"
    assert Cadastro.carregar(cena.pasta_dados / "pecas.json")[0].peca("caixa:4x2").descricao == "Caixa de embutir 4x2"


def test_exportar_e_importar_o_cadastro_pede_confirmacao(cena, tmp_path):
    d = materiais_ui.DialogoCadastro(cena)
    arquivo = tmp_path / "pecas.xlsx"
    cena.perguntar_salvar = lambda *a: str(arquivo)
    cena.perguntar_abrir_planilha = lambda: str(arquivo)
    d.exportar()
    d.importar()
    assert cena.perguntas == []                                   # nada muda: não há o que confirmar
    wb = openpyxl.load_workbook(arquivo)
    for linha in wb.active.iter_rows(min_row=2):
        if linha[0].value == "caixa:4x2":
            linha[5].value = 3.0
    wb.active.append(["fita", "Acessórios", "Fita isolante", "un", "", 4])
    wb.save(arquivo)
    cena.resposta = False
    d.importar()
    assert "1" in cena.perguntas[-1] and cena.cadastro.peca("fita") is None
    assert cena.cadastro.peca("caixa:4x2").preco is None
    cena.resposta = True
    d.importar()
    assert cena.cadastro.peca("fita").preco == 4 and cena.cadastro.peca("caixa:4x2").preco == 3
    wb.active.append(["ruim", "Grupo inventado", "x", "un", "", ""])
    wb.save(arquivo)
    n = len(cena.perguntas)
    d.importar()
    assert "linha" in cena.erros[-1] and len(cena.perguntas) == n and cena.cadastro.peca("ruim") is None


def test_editar_a_composicao_muda_a_lista(cena, qapp):
    painel = abrir_lista(cena, qapp)
    d = materiais_ui.DialogoCadastro(cena)
    d.escolher_tipo("interruptor")
    antes = d.linhas_da_composicao()
    assert antes == cena.cadastro.composicao("interruptor")        # a tela não perde nada
    d.adicionar_linha()
    r = d.composicao.rowCount() - 1
    d.definir_celula(r, "Peça", "acess:conector_emenda")
    d.definir_celula(r, "Quantidade", "2")
    d.salvar_composicao()
    assert cena.erros == [] and "Conector" in "".join(x[1] for x in linhas(painel))
    d.restaurar_composicao()
    assert d.linhas_da_composicao() == antes and "Conector" not in "".join(x[1] for x in linhas(painel))


def test_todas_as_composicoes_passam_pela_tela_sem_mudar(cena):
    d = materiais_ui.DialogoCadastro(cena)
    for ficha in cena.catalogo.elementos:
        d.escolher_tipo(ficha["id"])
        assert d.linhas_da_composicao() == cena.cadastro.composicao(ficha["id"]), ficha["id"]
        d.salvar_composicao()
        assert not cena.cadastro.composicao_mudada(ficha["id"]), ficha["id"]
    assert cena.erros == []


@pytest.mark.parametrize("coluna, texto", [("Peça", "nao_existe"), ("Quantidade", "muitas"), ("Quantidade", "0"),
                                           ("Multiplica pela opção", "opcao_inventada"), ("Só quando", "caixa 4x2")])
def test_composicao_com_erro_nao_e_salva(cena, coluna, texto):
    d = materiais_ui.DialogoCadastro(cena)
    d.escolher_tipo("tomada")
    d.definir_celula(0, coluna, texto)
    d.salvar_composicao()
    assert len(cena.erros) == 1 and not cena.cadastro.composicao_mudada("tomada")


def test_trocar_de_tipo_com_edicao_nao_salva_pergunta_antes(cena):
    d = materiais_ui.DialogoCadastro(cena)
    d.escolher_tipo("tomada")
    d.definir_celula(0, "Quantidade", "3")
    cena.resposta = False                                          # não quer descartar
    d.escolher_tipo("interruptor")
    assert d.tipo_atual() == "tomada" and len(cena.perguntas) == 1
    cena.resposta = True
    d.escolher_tipo("interruptor")
    assert d.tipo_atual() == "interruptor" and not cena.cadastro.composicao_mudada("tomada")


def test_regras_do_projeto_gravam_com_desfazer(cena, qapp):
    painel = abrir_lista(cena, qapp)
    d = materiais_ui.DialogoRegras(cena)
    d.sobra.setValue(50)
    d.tipo.setText("rígido, PVC")
    d.definir_fator("acess:bucha_arruela", "2")
    assert d.gravar() and cena.erros == []
    cfg = lista.config(cena.doc.projeto)
    assert cfg["sobra_eletroduto"] == 0.5 and cfg["tipo_eletroduto"] == "rígido, PVC"
    assert linhas(painel)[linha_de(painel, "Bucha e arruela para eletroduto")][3] == "8"
    cena.doc.desfazer()
    assert lista.config(cena.doc.projeto)["sobra_eletroduto"] == 0.1
    assert linhas(painel)[linha_de(painel, "Bucha e arruela para eletroduto")][3] == "4"


def test_regra_invalida_nao_grava(cena):
    d = materiais_ui.DialogoRegras(cena)
    d.definir_fator("acess:bucha_arruela", "-1")
    assert not d.gravar() and len(cena.erros) == 1 and "materiais" not in cena.doc.projeto.eletrica


def test_abrir_regras_e_aceitar_sem_mudar_nao_suja_o_projeto(cena):
    revisao = cena.doc.revisao
    assert materiais_ui.DialogoRegras(cena).gravar()
    assert cena.doc.revisao == revisao


@pytest.mark.parametrize("formato", ["xlsx", "csv"])
def test_exportar_a_lista(cena, qapp, tmp_path, formato):
    painel = abrir_lista(cena, qapp)
    sugestoes = []
    destino = tmp_path / f"lista.{formato}"
    cena.perguntar_salvar = lambda titulo, nome, filtro: sugestoes.append(nome) or str(destino)
    painel.exportar(formato)
    assert destino.exists() and sugestoes[0].endswith(f".{formato}") and cena.erros == []
    cena.perguntar_salvar = lambda *a: str(tmp_path)               # não dá para gravar numa pasta
    painel.exportar(formato)
    assert len(cena.erros) == 1


def test_cadastro_com_arquivo_quebrado_avisa_e_nao_grava(qapp, tmp_path):
    (tmp_path / "dados").mkdir()
    arquivo = tmp_path / "dados" / "pecas.json"
    arquivo.write_text('{"pecas": ', encoding="utf-8")
    j = JanelaPrincipal(pasta_dados=tmp_path / "dados", pasta_local=tmp_path / "local")
    erros = []
    j.mostrar_erro = erros.append
    assert any("recusado" in a for a in j.avisos_iniciais)
    d = materiais_ui.DialogoCadastro(j)
    editar(d, "caixa:4x2", "Preço", "2")
    assert "não foi gravado" in erros[-1] and arquivo.read_text(encoding="utf-8") == '{"pecas": '
    assert j.cadastro.peca("caixa:4x2").preco is None             # a tela não finge que gravou
    j.fechar_sessao()


def test_propriedades_de_ponto_antigo_mostram_o_padrao_da_opcao_nova(cena, qapp):
    tomada = next(e for e in cena.doc.projeto.elementos if e.tipo == "tomada")
    del tomada.params["modulo"]
    cena.vista.selecionar([tomada.id])
    qapp.processEvents()
    assert cena.propriedades.campos["modulo"].currentData() == "10 A"
