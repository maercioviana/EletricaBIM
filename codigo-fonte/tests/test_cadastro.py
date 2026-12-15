# SPDX-License-Identifier: GPL-3.0-or-later
"""Cadastro de peças: fábrica mais o arquivo do usuário, que guarda só o que mudou."""
import json

import pytest

from eletricabim.materiais import cadastro as cadmod
from eletricabim.materiais.cadastro import Cadastro, ErroCadastro, Peca, ler_preco


@pytest.fixture
def arquivo(tmp_path):
    return tmp_path / "pecas.json"


def carregar(arquivo):
    cad, avisos = Cadastro.carregar(arquivo)
    assert avisos == []
    return cad


def test_fabrica_nao_traz_codigo_nem_preco_nem_repete_id():
    cad = carregar(None)
    pecas = cad.pecas()
    assert len(pecas) >= 40 and len({x.id for x in pecas}) == len(pecas)
    assert all(x.codigo == "" and x.preco is None and x.grupo in cadmod.GRUPOS and x.unidade in cadmod.UNIDADES
               for x in pecas)
    assert not [w for w in ("tigre", "legrand", "amanco", "schneider", "siemens", "weg")
                if any(w in x.descricao.lower() for x in pecas)]


def test_so_o_que_mudou_vai_para_o_arquivo_do_usuario(arquivo):
    cad = carregar(arquivo)
    peca = cad.peca("caixa:4x2")
    cad.salvar_peca(Peca(peca.id, peca.grupo, peca.descricao, peca.unidade, "ABC-1", 2.5))
    cad.gravar()
    gravado = json.loads(arquivo.read_text(encoding="utf-8"))
    assert gravado["pecas"] == {"caixa:4x2": {"codigo": "ABC-1", "preco": 2.5}} and gravado["composicoes"] == {}
    lido = carregar(arquivo).peca("caixa:4x2")
    assert (lido.codigo, lido.preco, lido.descricao) == ("ABC-1", 2.5, peca.descricao)


def test_peca_nova_de_fabrica_aparece_mesmo_com_arquivo_do_usuario(arquivo, tmp_path, monkeypatch):
    cad = carregar(arquivo)
    cad.salvar_peca(Peca("minha", "Acessórios", "Minha peça", "un"))
    cad.gravar()
    fabrica = json.loads(cadmod.FABRICA.read_text(encoding="utf-8"))
    fabrica["pecas"].append({"id": "nova_de_fabrica", "grupo": "Caixas", "descricao": "Nova", "unidade": "un"})
    outra = tmp_path / "fabrica.json"
    outra.write_text(json.dumps(fabrica), encoding="utf-8")
    monkeypatch.setattr(cadmod, "FABRICA", outra)
    cad = carregar(arquivo)
    assert cad.peca("nova_de_fabrica") and cad.peca("minha").descricao == "Minha peça"


def test_restaurar_volta_ao_de_fabrica(arquivo):
    cad = carregar(arquivo)
    original = cad.peca("caixa:4x2")
    cad.salvar_peca(Peca("caixa:4x2", "Caixas", "Outra descrição", "un", "X", 1.0))
    cad.restaurar_peca("caixa:4x2")
    cad.gravar()
    assert carregar(arquivo).peca("caixa:4x2") == original


def test_excluir_so_peca_do_usuario_e_sem_uso(arquivo):
    cad = carregar(arquivo)
    with pytest.raises(ErroCadastro, match="fábrica"):
        cad.excluir_peca("caixa:4x2")
    cad.salvar_peca(Peca("minha", "Acessórios", "Minha", "un"))
    cad.definir_composicao("tomada", [{"peca": "minha", "qtd": 1}])
    with pytest.raises(ErroCadastro, match="uso"):
        cad.excluir_peca("minha")
    cad.restaurar_composicao("tomada")
    with pytest.raises(ErroCadastro, match="uso"):
        cad.excluir_peca("minha", extras_em_uso={"minha"})
    cad.excluir_peca("minha")
    assert cad.peca("minha") is None


def test_composicao_do_usuario_substitui_a_de_fabrica_e_se_restaura(arquivo):
    cad = carregar(arquivo)
    fabrica = cad.composicao("interruptor")
    assert fabrica and cad.composicao("tipo_que_nao_existe") is None
    cad.definir_composicao("interruptor", [{"peca": "caixa:4x2", "qtd": 2}])
    cad.gravar()
    assert carregar(arquivo).composicao("interruptor") == [{"peca": "caixa:4x2", "qtd": 2}]
    cad.restaurar_composicao("interruptor")
    assert cad.composicao("interruptor") == fabrica


@pytest.mark.parametrize("ruim", ['{"pecas": ', '{"pecas": {"x": {"preco": -1}}, "composicoes": {}}',
                                  '{"pecas": {"nova": {"descricao": "sem grupo"}}, "composicoes": {}}', '[1]'])
def test_arquivo_com_erro_usa_a_fabrica_e_nao_e_sobrescrito(arquivo, ruim):
    arquivo.write_text(ruim, encoding="utf-8")
    cad, avisos = Cadastro.carregar(arquivo)
    assert len(avisos) == 1 and "recusado" in avisos[0] and cad.peca("caixa:4x2")
    cad.salvar_peca(Peca("minha", "Acessórios", "Minha", "un"))
    with pytest.raises(ErroCadastro, match="não foi gravado"):
        cad.gravar()
    assert arquivo.read_text(encoding="utf-8") == ruim


def test_arquivo_ilegivel_tambem_e_recusado(tmp_path):
    pasta = tmp_path / "pecas.json"
    pasta.mkdir()                                    # no lugar do arquivo há uma pasta: leitura falha
    cad, avisos = Cadastro.carregar(pasta)
    assert avisos and cad.peca("caixa:4x2")
    with pytest.raises(ErroCadastro):
        cad.gravar()


@pytest.mark.parametrize("texto, valor", [("", None), ("  ", None), ("0", 0.0), ("2,5", 2.5), ("1.234,50", 1234.5),
                                          ("12.5", 12.5), ("R$ 3,10", 3.1)])
def test_preco_aceito(texto, valor):
    assert ler_preco(texto) == valor


@pytest.mark.parametrize("texto", ["-1", "abc", "inf", "nan", "1,2,3", "1e999"])
def test_preco_recusado(texto):
    with pytest.raises(ErroCadastro):
        ler_preco(texto)


@pytest.mark.parametrize("peca", [Peca("", "Caixas", "x", "un"), Peca("a", "Grupo inventado", "x", "un"),
                                  Peca("a", "Caixas", "", "un"), Peca("a", "Caixas", "x", "kg"),
                                  Peca("a", "Caixas", "x", "un", preco=-2.0)])
def test_peca_invalida_e_recusada(arquivo, peca):
    with pytest.raises(ErroCadastro):
        carregar(arquivo).salvar_peca(peca)
