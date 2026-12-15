# SPDX-License-Identifier: GPL-3.0-or-later
"""Excel e CSV: a lista de materiais para fora e o cadastro de peças de ida e volta."""
from dataclasses import replace

import openpyxl
import pytest

from eletricabim.arquivos import planilha
from eletricabim.arquivos.planilha import ErroPlanilha
from eletricabim.materiais import lista
from eletricabim.materiais.cadastro import Cadastro, Peca
from obra import Obra
from test_materiais_lista import casa

CABECALHO = ["identificador", "grupo", "descrição", "unidade", "código", "preço"]


@pytest.fixture
def cad():
    return Cadastro.carregar(None)[0]


@pytest.fixture
def obra(projeto, catalogo):
    return Obra(projeto, catalogo)


def linhas(aba):
    return [list(r) for r in aba.iter_rows(values_only=True)]


def gravar(caminho, *dados):
    wb = openpyxl.Workbook()
    for linha in dados:
        wb.active.append(list(linha))
    wb.save(caminho)
    return caminho


def foto(cad):
    return [(p.id, p.grupo, p.descricao, p.unidade, p.codigo, p.preco) for p in cad.pecas()]


def test_lista_em_xlsx_tem_numeros_como_numero_e_nao_calculado_vazio(tmp_path, obra, cad):
    casa(obra)
    cad.salvar_peca(replace(cad.peca("caixa:4x2"), codigo="0012", preco=2.5))
    l = lista.levantar(obra.p, obra.cat, cad)
    planilha.exportar_lista(l, obra.p, tmp_path / "m.xlsx")
    wb = openpyxl.load_workbook(tmp_path / "m.xlsx")
    assert wb.sheetnames == ["Materiais", "Premissas e avisos"]
    cabec, *corpo = linhas(wb["Materiais"])
    assert cabec[:8] == ["Grupo", "Peça", "Código", "Quantidade", "Unidade", "Origem", "Preço unitário",
                         "Preço total"]
    assert len(corpo) == len(l.itens)
    for item, linha in zip(l.itens, corpo):
        assert linha[1] == item.descricao and linha[3] == item.quantidade and linha[5] == item.origem
    (caixa,) = [x for x in corpo if x[1] == "Caixa de embutir 4x2"]
    assert (caixa[2], caixa[3], caixa[6], caixa[7]) == ("0012", 13, 2.5, 32.5)
    assert all(x[3] is None and x[7] is None for x in corpo if x[5] == "não calculado")
    texto = "\n".join(str(c) for r in linhas(wb["Premissas e avisos"]) for c in r if c is not None)
    for trecho in (obra.p.nome, "Data", "Sobra de cabos", "15 %", "Sobra de eletroduto", "10 %",
                   "flexível corrugado, PVC", "Bucha e arruela", "parcial", "sem preço", "NÃO VERIFICADA",
                   "14 posições", "não calculado"):
        assert trecho in texto, trecho


def test_csv_usa_ponto_e_virgula_e_virgula_decimal(obra, cad):
    casa(obra)
    cad.salvar_peca(replace(cad.peca("caixa:4x2"), preco=2.5))
    l = lista.levantar(obra.p, obra.cat, cad)
    texto = planilha.csv_lista(l, obra.p)
    assert "Grupo;Peça;Código;Quantidade;Unidade;Origem;Preço unitário;Preço total;Observação" in texto
    (caixa,) = [x for x in texto.splitlines() if ";Caixa de embutir 4x2;" in x]
    assert caixa.split(";")[3:8] == ["13", "un", "pontos", "2,50", "32,50"]
    assert "Sobra de eletroduto" in texto and "parcial" in texto and "NÃO VERIFICADA" in texto


def test_texto_com_igual_continua_texto(tmp_path, obra, cad):
    cad.salvar_peca(Peca("minha", "Acessórios", "=1+1", "un", "=cmd|x", 1.0))
    obra.lancar("tomada", 0, 0)
    cad.definir_composicao("tomada", [{"peca": "minha", "qtd": 1}])
    l = lista.levantar(obra.p, obra.cat, cad)
    planilha.exportar_lista(l, obra.p, tmp_path / "m.xlsx")
    planilha.exportar_pecas(cad, tmp_path / "p.xlsx")
    for nome in ("m.xlsx", "p.xlsx"):
        wb = openpyxl.load_workbook(tmp_path / nome)
        celulas = [c for aba in wb for r in aba.iter_rows() for c in r]
        assert [c for c in celulas if c.value == "=1+1"] and not [c for c in celulas if c.data_type == "f"]
    assert ";=1+1;" not in planilha.csv_lista(l, obra.p)          # no CSV o Excel executaria
    assert next(p for p in planilha.ler_pecas(tmp_path / "p.xlsx") if p.id == "minha").descricao == "=1+1"


def test_caractere_de_controle_nao_derruba_a_exportacao(tmp_path, cad):
    cad.salvar_peca(Peca("minha", "Acessórios", "peça\x07com sino", "un"))
    planilha.exportar_pecas(cad, tmp_path / "p.xlsx")
    assert next(p for p in planilha.ler_pecas(tmp_path / "p.xlsx") if p.id == "minha").descricao == "peçacom sino"


def test_ida_e_volta_sem_mudanca(tmp_path, cad):
    cad.salvar_peca(replace(cad.peca("caixa:4x2"), codigo="007", preco=2.5))
    cad.salvar_peca(Peca("minha", "Acessórios", "Minha peça", "cj"))
    planilha.exportar_pecas(cad, tmp_path / "p.xlsx")
    pecas = planilha.ler_pecas(tmp_path / "p.xlsx")
    assert linhas(openpyxl.load_workbook(tmp_path / "p.xlsx").active)[0] == CABECALHO
    assert len(pecas) == len(cad.pecas()) and planilha.previa(cad, pecas) == ([], [])


def test_importa_colunas_trocadas_linhas_vazias_e_preco_em_texto(tmp_path, cad):
    arq = gravar(tmp_path / "p.xlsx", ["Preço", "Código", "Observação minha", "Unidade", "Descricao", "Grupo",
                                      "Identificador"],
                 ["12,5", 123, "x", "un", "Caixa de embutir 4x2", "Caixas", "caixa:4x2"],
                 [None, None, None, None, None, None, None],
                 [3, None, None, "m", "Fita", "Acessórios", "fita"], ["", "", "", "", "", "", ""])
    pecas = planilha.ler_pecas(arq)
    assert [(p.id, p.codigo, p.preco) for p in pecas] == [("caixa:4x2", "123", 12.5), ("fita", "", 3.0)]
    mudam, novas = planilha.previa(cad, pecas)
    assert (mudam, novas) == (["caixa:4x2"], ["fita"])
    planilha.aplicar(cad, pecas)
    assert cad.peca("caixa:4x2").preco == 12.5 and cad.peca("fita").unidade == "m"
    assert cad.peca("caixa:4x4") is not None                     # o que não está na planilha não é excluído


@pytest.mark.parametrize("ruim, trecho", [
    (["a", "Acessórios", "A", "un", "", "-1"], "linha 3"),
    (["a", "Acessórios", "A", "un", "", "caro"], "linha 3"),
    (["a", "Grupo inventado", "A", "un", "", ""], "linha 3"),
    (["a", "Acessórios", "", "un", "", ""], "linha 3"),
    (["", "Acessórios", "A", "un", "", ""], "linha 3"),
    (["a", "Acessórios", "A", "kg", "", ""], "linha 3"),
    (["caixa:4x2", "Caixas", "A", "un", "", ""], "repetido"),
    (["a", "Acessórios", "A", "un", "", "=2*3"], "fórmula"),
])
def test_uma_linha_errada_recusa_o_arquivo_inteiro(tmp_path, cad, ruim, trecho):
    antes = foto(cad)
    arq = gravar(tmp_path / "p.xlsx", CABECALHO, ["caixa:4x2", "Caixas", "Mudada", "un", "", 9], ruim)
    with pytest.raises(ErroPlanilha, match=trecho):
        planilha.ler_pecas(arq)
    assert foto(cad) == antes


def test_coluna_ausente_e_arquivo_que_nao_e_planilha(tmp_path):
    arq = gravar(tmp_path / "p.xlsx", CABECALHO[:-1], ["a", "Acessórios", "A", "un", ""])
    with pytest.raises(ErroPlanilha, match="preço"):
        planilha.ler_pecas(arq)
    (tmp_path / "x.xlsx").write_text("isto não é uma planilha", encoding="utf-8")
    for caminho in (tmp_path / "x.xlsx", tmp_path / "nao_existe.xlsx"):
        with pytest.raises(ErroPlanilha):
            planilha.ler_pecas(caminho)
    with pytest.raises(ErroPlanilha):
        planilha.ler_pecas(gravar(tmp_path / "vazia.xlsx"))


def test_falha_ao_gravar_vira_erro_com_mensagem(tmp_path, obra, cad):
    l = lista.levantar(obra.p, obra.cat, cad)
    for chamada in (lambda: planilha.exportar_lista(l, obra.p, tmp_path), lambda: planilha.exportar_pecas(cad, tmp_path)):
        with pytest.raises(ErroPlanilha, match="gravar"):
            chamada()
