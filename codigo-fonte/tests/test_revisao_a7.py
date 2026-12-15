# SPDX-License-Identifier: GPL-3.0-or-later
"""Achados da revisão final da 0.2.0a7."""
import json

import openpyxl
import pytest

from eletricabim.arquivos import planilha
from eletricabim.interface import materiais_ui
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro, ErroCadastro, ler_preco
from test_interface import janela                                                      # noqa: F401 (fixture)
from test_interface_materiais import abrir_lista, cena, editar, linha_de, linhas       # noqa: F401


# -- 1: «1.500» não pode virar 1,50 calado --
@pytest.mark.parametrize("texto", ["1.500", "1.250", "R$ 12.500", "1,234.50", "1e3", "12_5", "+5", "1.23.4,5"])
def test_preco_ambiguo_ou_em_outro_formato_e_recusado(texto):
    with pytest.raises(ErroCadastro):
        ler_preco(texto)


@pytest.mark.parametrize("texto, valor", [("1.500,00", 1500.0), ("1500", 1500.0), ("1.234.567", 1234567.0),
                                          ("0.125", 0.125), ("1,500", 1.5), ("12.50", 12.5), (",5", 0.5),
                                          ("7,", 7.0)])
def test_preco_sem_ambiguidade_continua_aceito(texto, valor):
    assert ler_preco(texto) == valor


def test_preco_ambiguo_diz_como_escrever():
    with pytest.raises(ErroCadastro, match="vírgula"):
        ler_preco("1.500")


# -- 2: composição editada à mão não pode derrubar a lista --
@pytest.mark.parametrize("extra", [{"descricao": 5}, {"grupo": ["Caixas"]}, {"unidade": 1}])
def test_composicao_com_texto_que_nao_e_texto_recusa_o_arquivo(tmp_path, extra):
    arquivo = tmp_path / "pecas.json"
    arquivo.write_text(json.dumps({"pecas": {}, "composicoes": {"tomada": [dict({"peca": "x", "qtd": 1}, **extra)]}}),
                       encoding="utf-8")
    cad, avisos = Cadastro.carregar(arquivo)
    assert len(avisos) == 1 and "recusado" in avisos[0]
    assert cad.composicao("tomada") == Cadastro.carregar(None)[0].composicao("tomada")


# -- 3: cabos, disjuntores, DR e eletrodutos precisam aceitar código e preço pela tela --
def situacao(dialogo, ident):
    t = dialogo.pecas
    (r,) = [r for r in range(t.rowCount()) if t.item(r, 0).text() == ident]
    return t.item(r, materiais_ui.COLUNAS_CADASTRO.index("Situação")).text()


def test_pecas_calculadas_aparecem_no_cadastro_e_aceitam_preco(cena, qapp):
    painel = abrir_lista(cena, qapp)
    calculadas = {i.peca for i in painel.lista.itens if i.peca.startswith(("cabo:", "disjuntor:", "dr:", "eletroduto:"))}
    d = materiais_ui.DialogoCadastro(cena)
    na_tela = {d.pecas.item(r, 0).text() for r in range(d.pecas.rowCount())}
    assert calculadas and calculadas <= na_tela
    assert situacao(d, "disjuntor:1P:10A") == "do projeto, sem cadastro"
    assert not (cena.pasta_dados / "pecas.json").exists()            # só olhar não cadastra nada
    editar(d, "disjuntor:1P:10A", "Preço", "20")
    assert cena.erros == [] and situacao(d, "disjuntor:1P:10A") == "sua"
    x = linhas(painel)[linha_de(painel, "Disjuntor 1P 10 A")]
    assert (x[6], x[7]) == ("20,00", "40,00")
    assert Cadastro.carregar(cena.pasta_dados / "pecas.json")[0].peca("disjuntor:1P:10A").preco == 20


def test_descricao_cadastrada_do_cabo_e_do_eletroduto_nao_prende_o_tipo_do_projeto(cena, qapp):
    painel = abrir_lista(cena, qapp)
    cabo = next(i for i in painel.lista.itens if i.peca.startswith("cabo:2.5:fase"))
    d = materiais_ui.DialogoCadastro(cena)
    for ident in (cabo.peca, "eletroduto:20"):
        editar(d, ident, "Código", "X1")
    assert "PVC" not in cena.cadastro.peca(cabo.peca).descricao
    assert "PVC" not in cena.cadastro.peca("eletroduto:20").descricao
    for ident in (cabo.peca, "eletroduto:20"):                        # o tipo do projeto continua visível na lista
        assert all("PVC" in i.observacao for i in painel.lista.itens if i.peca == ident and i.origem == "traçado")


def test_peca_do_projeto_sem_cadastro_nao_tem_o_que_excluir_nem_restaurar(cena):
    d = materiais_ui.DialogoCadastro(cena)
    d.selecionar_peca("disjuntor:1P:10A")
    d.excluir()
    d.restaurar()
    assert len(cena.erros) == 2 and cena.cadastro.peca("disjuntor:1P:10A") is None


def test_preco_invalido_em_peca_do_projeto_nao_cadastra(cena):
    d = materiais_ui.DialogoCadastro(cena)
    editar(d, "disjuntor:1P:10A", "Preço", "caro")
    assert len(cena.erros) == 1 and cena.cadastro.peca("disjuntor:1P:10A") is None
    assert situacao(d, "disjuntor:1P:10A") == "do projeto, sem cadastro"


def test_excel_leva_as_pecas_do_projeto_e_so_cadastra_as_preenchidas(cena, tmp_path):
    d = materiais_ui.DialogoCadastro(cena)
    arquivo = tmp_path / "pecas.xlsx"
    cena.perguntar_salvar = lambda *a: str(arquivo)
    cena.perguntar_abrir_planilha = lambda: str(arquivo)
    d.exportar()
    assert "eletroduto:20" in {p.id for p in planilha.ler_pecas(arquivo)}
    d.importar()
    assert cena.perguntas == [] and cena.cadastro.peca("eletroduto:20") is None
    wb = openpyxl.load_workbook(arquivo)
    for linha in wb.active.iter_rows(min_row=2):
        if linha[0].value == "eletroduto:20":
            linha[5].value = 4.5
    wb.save(arquivo)
    d.importar()
    assert "cria 1 " in cena.perguntas[-1] and cena.cadastro.peca("eletroduto:20").preco == 4.5
    novas = [i for i in ("disjuntor:1P:10A", "dr:25A:30mA:2P") if cena.cadastro.peca(i) is not None]
    assert novas == [] and lista.levantar(cena.doc.projeto, cena.catalogo, cena.cadastro).total_com_preco > 0
